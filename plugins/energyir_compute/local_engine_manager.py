"""Self-Contained Local/Cloud Compute Router & 1-Click Local Model Manager for Emmy (`v1.2.40+`).

Gives every Emmy desktop customer on macOS, Windows, and Linux:
  1. Seamless `local` | `cloud` | `auto` switching (`/compute-local`, `/compute-cloud`, `/compute-auto`, `/compute-status`).
  2. Non-blocking `< 10 ms` startup checks so `setup.runtime_check` never times out while a local model warms up.
  3. 1-command `/compute-download [auto|lite|pro]` SHA-256 verified local model download from EnergyIR's
     Cloudflare R2 CDN (`models.veritabledatabase.com`) with Hugging Face mirror failover into `~/.energyir/models/`.
  4. Automatic delegation to the developer 35B `emmy_local_stack_server` (`127.0.0.1:8765/v1`) whenever available,
     or open-source `mlx_lm.server` (Apple Silicon) / `llama-server` (Windows/Linux) on `127.0.0.1:8789/v1`.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import urllib.request

DEFAULT_DEV_LOCAL_URL = "http://127.0.0.1:8765/v1"
DEFAULT_CUSTOMER_LOCAL_URL = "http://127.0.0.1:8789/v1"
DEFAULT_CLOUD_URL = "https://api.energyir.io/v1"
PRIMARY_MANIFEST_URL = "https://models.veritabledatabase.com/energyir-mtw/v1/models_manifest.json"
FALLBACK_MANIFEST_URL = "https://huggingface.co/Dmjdxb/energyir-mtw-local-models/resolve/main/models_manifest.json"
MODELS_ROOT = Path.home() / ".energyir" / "models"

_LOCAL_ROUTE_CACHE: Dict[Tuple[str, str, str], Tuple[float, Tuple[str, str, Optional[Dict[str, Any]]]]] = {}
_LOCAL_ROUTE_TTL_S = 5.0


def _tcp_endpoint_is_listening(base_url: str, timeout_s: float = 0.12) -> bool:
    try:
        parsed = urlparse(base_url if "://" in base_url else f"http://{base_url}")
        host = parsed.hostname or "127.0.0.1"
        port = int(parsed.port or 8765)
        with socket.create_connection((host, port), timeout=timeout_s):
            return True
    except Exception:
        return False


def _emmy_home() -> Path:
    env_h = os.environ.get("HERMES_HOME", "").strip()
    if env_h:
        return Path(env_h).expanduser()
    for name in (".emmy", ".robin", ".hermes"):
        cand = Path.home() / name
        if cand.is_dir():
            return cand
    return Path.home() / ".emmy"


def _detect_ram_gb() -> float:
    sys_name = platform.system().lower()
    if sys_name == "darwin":
        try:
            out = subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], text=True, timeout=2.0).strip()
            return round(int(out) / float(1024 ** 3), 1)
        except Exception:
            return 16.0
    if sys_name == "linux":
        try:
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if ln.startswith("MemTotal:"):
                    return round(int(ln.split()[1]) / float(1024 ** 2), 1)
        except Exception:
            return 16.0
    if sys_name == "windows":
        try:
            import ctypes

            class _MEMSTAT(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_uint32),
                    ("dwMemoryLoad", ctypes.c_uint32),
                    ("ullTotalPhys", ctypes.c_uint64),
                    ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64),
                    ("ullAvailPageFile", ctypes.c_uint64),
                    ("ullTotalVirtual", ctypes.c_uint64),
                    ("ullAvailVirtual", ctypes.c_uint64),
                    ("ullAvailExtendedVirtual", ctypes.c_uint64),
                ]

            ms = _MEMSTAT()
            ms.dwLength = ctypes.sizeof(_MEMSTAT)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):  # type: ignore[attr-defined]
                return round(ms.ullTotalPhys / float(1024 ** 3), 1)
        except Exception:
            return 16.0
    return 16.0


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def probe_local_url(base_url: str, timeout_s: float = 0.25) -> Optional[Dict[str, Any]]:
    base = str(base_url or "").strip().rstrip("/")
    if not base:
        return None
    root = base[:-3] if base.endswith("/v1") else base
    for suffix in ("/health", "/v1/models"):
        try:
            req = urllib.request.Request(f"{root}{suffix}", method="GET")
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                if int(getattr(resp, "status", 200)) < 400:
                    raw = resp.read().decode("utf-8", errors="replace")
                    try:
                        data = json.loads(raw)
                        return data if isinstance(data, dict) else {"status": "ok"}
                    except Exception:
                        return {"status": "ok"}
        except Exception:
            continue
    return None


def installed_customer_tiers(models_dir: Optional[Path] = None) -> List[str]:
    root = Path(models_dir) if models_dir is not None else MODELS_ROOT
    found: List[str] = []
    for t in ("pro", "lite"):
        td = root / t
        if td.is_dir() and (any(td.glob("*.safetensors")) or any(td.glob("*.gguf"))):
            found.append(t)
    return found


def _find_customer_local_command(port: int = 8789) -> Optional[Tuple[str, List[str]]]:
    tiers = installed_customer_tiers()
    if not tiers:
        return None
    chosen = tiers[0]
    tier_dir = MODELS_ROOT / chosen
    p_str = str(int(port))
    if any(tier_dir.glob("*.safetensors")):
        mlx_srv = shutil.which("mlx_lm.server")
        if mlx_srv:
            return chosen, [mlx_srv, "--model", str(tier_dir), "--host", "127.0.0.1", "--port", p_str]
        for py_cand in (
            str(Path.home() / ".energyir" / "mlx_venv" / "bin" / "python"),
            shutil.which("python3") or "",
            sys.executable,
        ):
            if not py_cand or not Path(py_cand).exists():
                continue
            try:
                r = subprocess.run([py_cand, "-c", "import mlx_lm"], capture_output=True, timeout=3.0)
                if r.returncode == 0:
                    return chosen, [py_cand, "-m", "mlx_lm", "server", "--model", str(tier_dir), "--host", "127.0.0.1", "--port", p_str]
            except Exception:
                continue
    ggufs = sorted(tier_dir.glob("*.gguf"))
    if ggufs:
        llama_bin = shutil.which("llama-server") or shutil.which("llama-server.exe")
        if llama_bin:
            return chosen, [llama_bin, "-m", str(ggufs[0]), "--host", "127.0.0.1", "--port", p_str, "-ngl", "99"]
    return None


def ensure_any_local_engine_running(wait_timeout_s: float = 0.0) -> Dict[str, Any]:
    """Ensure either the developer 35B stack (`:8765`) or customer local worker (`:8789`) is running."""
    # 1. Delegate to full developer `emmy_compute_router` if `EnergyIR-edb` is on sys.path
    try:
        from energy.products.energyir_mtw.emmy_compute_router import (
            ensure_local_emmy_stack_running,
            local_crystal_weights_present,
        )

        if local_crystal_weights_present():
            return ensure_local_emmy_stack_running(wait_timeout_s=wait_timeout_s)
    except Exception:
        pass

    # 2. Probe already-running local servers
    for candidate_url in (DEFAULT_DEV_LOCAL_URL, DEFAULT_CUSTOMER_LOCAL_URL):
        if not _tcp_endpoint_is_listening(candidate_url, timeout_s=0.10):
            continue
        h = probe_local_url(candidate_url, timeout_s=0.25) or {"status": "ok", "busy_or_warming": True}
        return {"running": True, "spawned": False, "base_url": candidate_url, "health": h}

    # 3. Check if a customer worker is already warming up
    emmy_dir = _emmy_home()
    pid_path = emmy_dir / "energyir_local_worker.pid"
    if pid_path.is_file():
        try:
            wpid = int(pid_path.read_text(encoding="utf-8").strip())
        except Exception:
            wpid = 0
        if _pid_is_alive(wpid):
            return {"running": False, "warming": True, "pid": wpid, "base_url": DEFAULT_CUSTOMER_LOCAL_URL}

    # 4. Launch customer `mlx_lm` / `llama-server` worker if weights are downloaded in `~/.energyir/models/`
    found_cmd = _find_customer_local_command(port=8789)
    if found_cmd is None:
        return {
            "running": False,
            "spawned": False,
            "base_url": DEFAULT_CUSTOMER_LOCAL_URL,
            "reason": "no_local_weights_installed",
        }

    chosen_tier, cmd = found_cmd
    logs_dir = emmy_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "energyir_local_worker.log"
    with log_path.open("ab") as lf:
        proc = subprocess.Popen(
            cmd,
            stdout=lf,
            stderr=lf,
            stdin=subprocess.DEVNULL,
            start_new_session=(os.name != "nt"),
        )
    pid_path.write_text(str(proc.pid), encoding="utf-8")
    if wait_timeout_s <= 0.0:
        return {
            "running": False,
            "warming": True,
            "spawned": True,
            "tier": chosen_tier,
            "pid": proc.pid,
            "base_url": DEFAULT_CUSTOMER_LOCAL_URL,
        }

    deadline = time.time() + float(wait_timeout_s)
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        h = probe_local_url(DEFAULT_CUSTOMER_LOCAL_URL, timeout_s=0.4)
        if h is not None:
            return {"running": True, "spawned": True, "tier": chosen_tier, "pid": proc.pid, "base_url": DEFAULT_CUSTOMER_LOCAL_URL, "health": h}
        time.sleep(0.4)
    return {"running": False, "warming": proc.poll() is None, "spawned": True, "pid": proc.pid, "base_url": DEFAULT_CUSTOMER_LOCAL_URL}


def resolve_effective_base_url(
    config: Dict[str, Any],
    *,
    auto_boot_local: bool = False,
    boot_wait_s: float = 0.0,
) -> Tuple[str, str, Optional[Dict[str, Any]]]:
    eir_cfg = config.get("energyir") if isinstance(config.get("energyir"), dict) else {}
    mode = str(eir_cfg.get("compute_mode") or "auto").strip().lower()
    cloud_url = str(eir_cfg.get("cloud_base_url") or DEFAULT_CLOUD_URL).strip()
    configured_local = str(eir_cfg.get("local_base_url") or "").strip()

    if mode == "cloud":
        return cloud_url, "cloud", None

    cache_key = (mode, configured_local, cloud_url)
    cached = _LOCAL_ROUTE_CACHE.get(cache_key)
    if cached is not None and (time.time() - cached[0]) < _LOCAL_ROUTE_TTL_S:
        return cached[1]

    try:
        from energy.products.energyir_mtw.emmy_compute_router import (
            local_crystal_weights_present,
            resolve_effective_emmy_base_url,
        )

        if local_crystal_weights_present() or _tcp_endpoint_is_listening(DEFAULT_DEV_LOCAL_URL, timeout_s=0.10):
            res = resolve_effective_emmy_base_url(config, auto_boot_local=auto_boot_local, boot_wait_s=boot_wait_s)
            _LOCAL_ROUTE_CACHE[cache_key] = (time.time(), res)
            return res
    except Exception:
        pass

    probe_candidates = [u for u in (configured_local, DEFAULT_DEV_LOCAL_URL, DEFAULT_CUSTOMER_LOCAL_URL) if u]
    for cand in dict.fromkeys(probe_candidates):
        if not _tcp_endpoint_is_listening(cand, timeout_s=0.10):
            continue
        h = probe_local_url(cand, timeout_s=0.25) or {"status": "ok", "busy_or_warming": True}
        res = (cand, "local", h)
        _LOCAL_ROUTE_CACHE[cache_key] = (time.time(), res)
        return res

    if auto_boot_local and (mode == "local" or installed_customer_tiers()):
        boot = ensure_any_local_engine_running(wait_timeout_s=boot_wait_s)
        b_url = str(boot.get("base_url") or configured_local or DEFAULT_CUSTOMER_LOCAL_URL)
        if boot.get("running"):
            return b_url, "local", boot.get("health")
        if boot.get("warming"):
            return b_url, "local_warming", None

    if mode == "local":
        return (configured_local or DEFAULT_CUSTOMER_LOCAL_URL), "local_offline", None

    return cloud_url, "cloud_fallback", None


def get_compute_status() -> Dict[str, Any]:
    try:
        from energy.products.energyir_mtw.emmy_compute_router import (
            get_emmy_compute_status,
            local_crystal_weights_present,
        )

        if local_crystal_weights_present() or probe_local_url(DEFAULT_DEV_LOCAL_URL, timeout_s=0.2) is not None:
            return get_emmy_compute_status()
    except Exception:
        pass

    import yaml

    cfg_p = _emmy_home() / "config.yaml"
    raw_cfg: Dict[str, Any] = {}
    if cfg_p.is_file():
        raw_cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    eff_url, lane, health = resolve_effective_base_url(raw_cfg, auto_boot_local=False)
    eir_cfg = raw_cfg.get("energyir") if isinstance(raw_cfg.get("energyir"), dict) else {}
    ctx_cfg = raw_cfg.get("context") if isinstance(raw_cfg.get("context"), dict) else {}
    return {
        "compute_mode": str(eir_cfg.get("compute_mode") or "auto"),
        "active_lane": lane,
        "effective_base_url": eff_url,
        "local_stack_healthy": health is not None,
        "local_health": health or {},
        "installed_local_tiers": installed_customer_tiers(),
        "system_ram_gb": _detect_ram_gb(),
        "context_engine": str(ctx_cfg.get("engine") or "energyir_wave"),
        "mcp_servers": list((raw_cfg.get("mcp_servers") or {}).keys()),
    }


def set_compute_mode(mode: str, *, boot_if_local: bool = True) -> Dict[str, Any]:
    clean_mode = str(mode or "").strip().lower()
    if clean_mode not in ("local", "cloud", "auto"):
        raise ValueError(f"Mode must be 'local', 'cloud', or 'auto' (got {mode!r})")

    try:
        from energy.products.energyir_mtw.emmy_compute_router import (
            local_crystal_weights_present,
            set_emmy_compute_mode,
        )

        if local_crystal_weights_present() or probe_local_url(DEFAULT_DEV_LOCAL_URL, timeout_s=0.2) is not None:
            return set_emmy_compute_mode(clean_mode, boot_if_local=boot_if_local)
    except Exception:
        pass

    import yaml

    cfg_p = _emmy_home() / "config.yaml"
    raw_cfg: Dict[str, Any] = {}
    if cfg_p.is_file():
        raw_cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8")) or {}

    boot_info: Optional[Dict[str, Any]] = None
    if boot_if_local and (clean_mode == "local" or (clean_mode == "auto" and installed_customer_tiers())):
        boot_info = ensure_any_local_engine_running(wait_timeout_s=15.0)

    local_target = str((boot_info or {}).get("base_url") or DEFAULT_CUSTOMER_LOCAL_URL)
    eir_block = dict(raw_cfg.get("energyir") or {})
    eir_block["compute_mode"] = clean_mode
    eir_block["local_base_url"] = local_target
    eir_block.setdefault("cloud_base_url", DEFAULT_CLOUD_URL)
    raw_cfg["energyir"] = eir_block

    eff_url, lane, health = resolve_effective_base_url(raw_cfg, auto_boot_local=False)
    model_block = dict(raw_cfg.get("model") or {})
    model_block["base_url"] = eff_url
    raw_cfg["model"] = model_block
    cfg_p.parent.mkdir(parents=True, exist_ok=True)
    cfg_p.write_text(yaml.safe_dump(raw_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return {
        "compute_mode": clean_mode,
        "active_lane": lane,
        "effective_base_url": eff_url,
        "local_stack_healthy": health is not None,
        "boot_info": boot_info,
        "installed_local_tiers": installed_customer_tiers(),
    }


def download_local_model_bundle(tier: str = "auto") -> Dict[str, Any]:
    """Download SHA-256 verified EnergyIR IJ local model tier (`lite` or `pro` + `.spin`) from R2 / HF."""
    ram_gb = _detect_ram_gb()
    req_tier = str(tier or "auto").strip().lower()
    if req_tier == "auto":
        req_tier = "pro" if ram_gb >= 24.0 else "lite"
    if req_tier not in ("lite", "pro"):
        raise ValueError("Tier must be 'auto', 'lite', or 'pro'.")

    manifest: Optional[Dict[str, Any]] = None
    for m_url in (PRIMARY_MANIFEST_URL, FALLBACK_MANIFEST_URL):
        try:
            req = urllib.request.Request(m_url, headers={"User-Agent": "Emmy-EnergyIR/1.2.40"})
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                if int(getattr(resp, "status", 200)) < 400:
                    manifest = json.loads(resp.read().decode("utf-8"))
                    break
        except Exception:
            continue
    if not manifest:
        raise RuntimeError("Could not reach models.veritabledatabase.com or Hugging Face mirror.")

    is_apple_silicon = platform.system().lower() == "darwin" and platform.machine().lower() in ("arm64", "aarch64")
    fmt_key = "darwin_arm64" if is_apple_silicon else "gguf"
    tier_spec = ((manifest.get("tiers") or {}).get(req_tier) or {})
    fmt_spec = ((tier_spec.get("formats") or {}).get(fmt_key) or {})
    files = list(fmt_spec.get("files") or [])
    if not files:
        raise RuntimeError(f"No files listed in manifest for tier={req_tier} format={fmt_key}.")

    dest_dir = MODELS_ROOT / req_tier
    dest_dir.mkdir(parents=True, exist_ok=True)
    downloaded: List[str] = []
    for f_entry in files:
        rel_name = str(f_entry["name"])
        out_fp = dest_dir / rel_name
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        expected_sz = int(f_entry.get("size_bytes") or 0)
        expected_sha = str(f_entry.get("sha256") or "").strip().lower()

        if out_fp.is_file() and (expected_sz <= 0 or out_fp.stat().st_size == expected_sz):
            downloaded.append(rel_name)
            continue

        part_fp = out_fp.with_suffix(out_fp.suffix + ".part")
        cur_sz = int(part_fp.stat().st_size) if part_fp.is_file() else 0
        ok = False
        for u in list(f_entry.get("urls") or []):
            try:
                headers = {"User-Agent": "Emmy-EnergyIR/1.2.40"}
                if cur_sz > 0:
                    headers["Range"] = f"bytes={cur_sz}-"
                req = urllib.request.Request(str(u), headers=headers)
                with urllib.request.urlopen(req, timeout=60.0) as resp:
                    status = int(getattr(resp, "status", 200))
                    mode = "ab" if (cur_sz > 0 and status == 206) else "wb"
                    with part_fp.open(mode) as wf:
                        while True:
                            chunk = resp.read(1024 * 1024)
                            if not chunk:
                                break
                            wf.write(chunk)
                ok = True
                break
            except Exception:
                continue
        if not ok:
            raise RuntimeError(f"Failed downloading {rel_name}")

        if expected_sha:
            h = hashlib.sha256()
            with part_fp.open("rb") as rf:
                while True:
                    chunk = rf.read(1024 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
            if h.hexdigest().lower() != expected_sha:
                part_fp.unlink(missing_ok=True)
                raise RuntimeError(f"SHA-256 mismatch on {rel_name}")
        part_fp.replace(out_fp)
        downloaded.append(rel_name)

    return {
        "tier": req_tier,
        "format": fmt_key,
        "dest_dir": str(dest_dir),
        "files_ready": len(downloaded),
    }
