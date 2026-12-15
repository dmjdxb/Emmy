"""Progress-Heartbeat & Process-Tree CPU Liveness Watchdog for Deep Physics & Lean 4 Proofs.

Replaces blind fixed wall-clock timeouts (e.g. `timeout=120.0`) with active forward-progress
monitoring:
  1. Never kills legitimate long-running 3D PDE, multi-grid, 1,000-agent swarm, or Lean 4.33.1
     kernel verification runs while either stage heartbeats (`EIR_HEARTBEAT_FILE`) OR child-tree
     OS CPU time (`python` / `lean` / `z3`) are actively advancing.
  2. Fails fast immediately (`< 1.5s`) if a numerical solver signals `diverged=True` (`NaN`/`Inf`)
     or gets trapped emitting identical repeated loop states.
  3. Terminates deadlocked / frozen subprocess trees cleanly if BOTH stage heartbeats AND total
     process-tree CPU ticks remain completely idle for `stall_timeout_s` (default 90s).
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
from typing import Mapping, Sequence


class SubprocessLivenessError(RuntimeError):
    """Raised when a watched physics/prover subprocess stalls, diverges, or exceeds hard safety cap."""


def _parse_ps_cputime(raw: str) -> float:
    """Parse POSIX `ps` cputime formats (`MM:SS.xx`, `HH:MM:SS`, `D-HH:MM:SS`) into seconds."""
    s = raw.strip()
    if not s:
        return 0.0
    days = 0
    if "-" in s:
        d_part, s = s.split("-", 1)
        try:
            days = int(d_part)
        except ValueError:
            days = 0
    parts = s.split(":")
    try:
        if len(parts) == 3:
            return days * 86400.0 + int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
        if len(parts) == 2:
            return days * 86400.0 + int(parts[0]) * 60.0 + float(parts[1])
        return float(s)
    except ValueError:
        return 0.0


def sample_process_tree_cpu_seconds(root_pid: int) -> float | None:
    """Return total user+sys CPU seconds summed across `root_pid` and all descendants (POSIX)."""
    if os.name == "nt" or root_pid <= 0:
        return None
    try:
        out = subprocess.check_output(
            ["/bin/ps", "-axo", "pid=,ppid=,cputime="],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2.0,
        )
    except Exception:
        return None

    children_by_ppid: dict[int, list[int]] = {}
    cpu_by_pid: dict[int, float] = {}
    for line in out.splitlines():
        toks = line.split()
        if len(toks) < 3:
            continue
        try:
            pid = int(toks[0])
            ppid = int(toks[1])
        except ValueError:
            continue
        cpu_by_pid[pid] = _parse_ps_cputime(toks[2])
        children_by_ppid.setdefault(ppid, []).append(pid)

    if root_pid not in cpu_by_pid and root_pid not in children_by_ppid:
        return None

    total = 0.0
    stack = [root_pid]
    seen: set[int] = set()
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        total += cpu_by_pid.get(cur, 0.0)
        stack.extend(children_by_ppid.get(cur, ()))
    return total


def _terminate_process_tree(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name != "nt":
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
    else:
        try:
            proc.terminate()
        except Exception:
            pass
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.1)
    if os.name != "nt":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
            return
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


@dataclass(frozen=True)
class WatchedProcessResult:
    returncode: int
    stdout: str
    stderr: str
    wall_seconds: float
    cpu_seconds: float
    last_stage: str


def run_with_liveness_watchdog(
    cmd: Sequence[str],
    *,
    input_text: str | None = None,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    stall_timeout_s: float = 90.0,
    hard_cap_s: float = 3600.0,
    poll_interval_s: float = 1.5,
    cpu_progress_epsilon_s: float = 0.02,
    max_identical_heartbeats: int = 40,
) -> WatchedProcessResult:
    """Run `cmd` without arbitrary short wall-clock cutoffs, aborting only on stall/divergence."""
    fd, hb_raw = tempfile.mkstemp(prefix="eir_liveness_hb_", suffix=".json")
    os.close(fd)
    hb_path = Path(hb_raw)

    merged_env = dict(os.environ if env is None else env)
    merged_env["EIR_HEARTBEAT_FILE"] = str(hb_path)

    popen_kwargs: dict = {
        "stdin": subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "env": merged_env,
        "cwd": str(cwd) if cwd is not None else None,
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True

    t0 = time.monotonic()
    proc = subprocess.Popen(list(cmd), **popen_kwargs)

    out_chunks: list[str] = []
    err_chunks: list[str] = []

    def _feed_stdin() -> None:
        if input_text is not None and proc.stdin is not None:
            try:
                proc.stdin.write(input_text)
            except BrokenPipeError:
                pass
            finally:
                try:
                    proc.stdin.close()
                except Exception:
                    pass

    def _drain(pipe, sink: list[str]) -> None:
        if pipe is None:
            return
        try:
            data = pipe.read()
            if data:
                sink.append(data)
        finally:
            try:
                pipe.close()
            except Exception:
                pass

    t_in = threading.Thread(target=_feed_stdin, daemon=True)
    t_out = threading.Thread(target=_drain, args=(proc.stdout, out_chunks), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, err_chunks), daemon=True)
    t_in.start()
    t_out.start()
    t_err.start()

    last_activity_ts = t0
    best_cpu_s = 0.0
    last_hb_mtime = 0.0
    last_hb_sig: tuple | None = None
    identical_hb_repeats = 0
    last_stage = "starting"

    try:
        while proc.poll() is None:
            time.sleep(max(0.05, float(poll_interval_s)))
            now = time.monotonic()

            # 1. Inspect solver/prover stage heartbeat file if updated:
            try:
                if hb_path.is_file() and hb_path.stat().st_size > 0:
                    mtime = hb_path.stat().st_mtime
                    if mtime > last_hb_mtime:
                        last_hb_mtime = mtime
                        doc = json.loads(hb_path.read_text(encoding="utf-8"))
                        last_stage = str(doc.get("stage") or last_stage)
                        if bool(doc.get("diverged")):
                            _terminate_process_tree(proc)
                            raise SubprocessLivenessError(
                                f"Solver reported numerical divergence at stage={last_stage!r} "
                                f"after {now - t0:.1f}s."
                            )
                        sig = (last_stage, doc.get("step"), doc.get("metric"))
                        if sig == last_hb_sig:
                            identical_hb_repeats += 1
                            if identical_hb_repeats >= max_identical_heartbeats:
                                _terminate_process_tree(proc)
                                raise SubprocessLivenessError(
                                    f"Broken loop detected: identical state {sig!r} repeated "
                                    f"{identical_hb_repeats} times without progress."
                                )
                        else:
                            last_hb_sig = sig
                            identical_hb_repeats = 0
                            last_activity_ts = now
            except SubprocessLivenessError:
                raise
            except Exception:
                pass

            # 2. Inspect OS process-tree CPU advancement (`python` + `lean` + `z3` children):
            cpu_now = sample_process_tree_cpu_seconds(proc.pid)
            if cpu_now is not None:
                if cpu_now >= best_cpu_s + cpu_progress_epsilon_s:
                    best_cpu_s = cpu_now
                    last_activity_ts = now
            elif os.name == "nt":
                # On Windows without POSIX `ps`, rely on heartbeats + hard safety ceiling
                last_activity_ts = now

            if proc.poll() is not None:
                break

            idle_s = now - last_activity_ts
            if idle_s > stall_timeout_s:
                _terminate_process_tree(proc)
                raise SubprocessLivenessError(
                    f"Process stalled with zero CPU/heartbeat progress for {idle_s:.1f}s "
                    f"(limit {stall_timeout_s:.1f}s) at stage={last_stage!r} (cpu={best_cpu_s:.2f}s)."
                )

            if (now - t0) > hard_cap_s:
                _terminate_process_tree(proc)
                raise SubprocessLivenessError(
                    f"Process exceeded maximum safety ceiling ({hard_cap_s:.0f}s) at stage={last_stage!r}."
                )

        t_in.join(timeout=2.0)
        t_out.join(timeout=5.0)
        t_err.join(timeout=5.0)
        return WatchedProcessResult(
            returncode=int(proc.returncode or 0),
            stdout="".join(out_chunks),
            stderr="".join(err_chunks),
            wall_seconds=round(time.monotonic() - t0, 3),
            cpu_seconds=round(best_cpu_s, 3),
            last_stage=last_stage,
        )
    finally:
        if proc.poll() is None:
            _terminate_process_tree(proc)
        try:
            hb_path.unlink(missing_ok=True)
        except OSError:
            pass
