"""Wave 24 — Dormant-by-Default `/persistent-swarm` Slash-Command Controller & Emmy UI REST Backend.

Strictly dormant (`0` threads, `0` subprocesses, `$0.00` spend) until explicitly invoked by the user
via `/persistent-swarm` (or `/persistant-swarm` / `/persistent swarm ...`) or the Emmy Desktop Observatory.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional



def _read_emmy_env_value(var_name: str) -> str:
    val = os.environ.get(var_name, "").strip()
    if val:
        return val
    try:
        from robin.config import load_env

        env_map = load_env() or {}
        return str(env_map.get(var_name) or "").strip()
    except Exception:
        return ""


def _save_emmy_env_value(var_name: str, value: str) -> None:
    from robin.config import remove_env_value, save_env_value

    clean_v = (value or "").strip()
    if "\n" in clean_v or "\r" in clean_v:
        raise ValueError("Architect settings must be single-line values")
    if clean_v:
        save_env_value(var_name, clean_v)
        os.environ[var_name] = clean_v
    else:
        remove_env_value(var_name)
        os.environ.pop(var_name, None)


def _build_architect_client() -> Any:
    from energy.products.energyir_ij.frontier_architect import FrontierArchitectClient

    key = _read_emmy_env_value("FRONTIER_ARCHITECT_API_KEY")
    bu = _read_emmy_env_value("FRONTIER_ARCHITECT_BASE_URL")
    mod = _read_emmy_env_value("FRONTIER_ARCHITECT_MODEL_OVERRIDE")
    return FrontierArchitectClient(
        api_key=key if key else None,
        base_url=bu,
        manual_model_override=mod,
    )


def _campaigns_root() -> Path:
    env_r = os.environ.get("EMMY_CAMPAIGNS_ROOT", "").strip()
    return Path(env_r) if env_r else (Path.home() / "code" / "EmmyCampaigns")


def _build_daemon() -> Any:
    from energy.products.energyir_ij.mathlib_premise_graph import MathlibPremiseGraph
    from energy.products.energyir_ij.persistent_theory_daemon import PersistentTheoryDaemon

    return PersistentTheoryDaemon(
        campaigns_root=_campaigns_root(),
        architect_client=_build_architect_client(),
        premise_graph=MathlibPremiseGraph(),
    )


def _default_cross_scale_nodes_for_goal(campaign_id: str, goal: str) -> List[Any]:
    """Synthesize an executable Cross-Scale Discovery DAG (`Microscope -> Defs -> Certificate -> Main Proof`)
    tailored to the user's natural-language scientific/mathematical goal."""
    from energy.products.energyir_ij.persistent_theory_daemon import (
        CrossScaleBlueprintNode,
        CrossScaleNodeKind,
    )

    g_low = (goal or "").lower()
    if g_low.startswith("science "):
        import json
        raw=goal.split(maxsplit=1)[1]
        if raw.startswith("{"):
            request=json.loads(raw)
        else:
            family,k,beta=raw.split()
            request=dict(family=family,k=k,beta=beta)
        if request.get("family") not in ("ring","polynomial"):
            raise ValueError("Specify science ring k beta or a JSON science model")
        return [CrossScaleBlueprintNode(node_id="model", title="Discover and replay specified conservation law",
            kind=CrossScaleNodeKind.RAW_DATA_LAW_DISCOVERY, payload={"scientific_inquiry": request})]
    is_quantum = any(k in g_low for k in ("quantum", "hubbard", "superconduct", "spin", "2-rdm", "fermion"))
    is_battery_or_mat = any(k in g_low for k in ("battery", "dft", "crystal", "silicon", "turbine", "alloy"))
    is_aero = any(k in g_low for k in ("wing", "onera", "cfd", "airfoil", "amr", "aerodynamic", "shock"))

    nodes: List[Any] = [
        CrossScaleBlueprintNode(
            node_id="n1_microscope",
            title=f"Numerical Microscope Parameter-Corner Sweep ({campaign_id})",
            kind=CrossScaleNodeKind.RAW_DATA_LAW_DISCOVERY,
            payload={
                "sweep_mode": "hamiltonian_lattice" if is_quantum else ("reaction_diffusion" if is_battery_or_mat else "viscous_burgers"),
            },
        ),
    ]

    if is_quantum:
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n2_quantum_2rdm",
                title="Frustrated 2D Quantum 2-RDM Semidefinite Bootstrap",
                kind=CrossScaleNodeKind.QUANTUM_ATOMISTIC_SYNTHESIS,
                depends_on=("n1_microscope",),
                payload={"mode": "hubbard_2rdm", "lx": 2, "ly": 2, "u_onsite": "4"},
            )
        )
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n3_lean_cert",
                title="Compile 2-RDM Dual Energy Bracket into Pure Lean 4.33.1",
                kind=CrossScaleNodeKind.CERT_COMPILED_LEMMA_MODULE,
                depends_on=("n2_quantum_2rdm",),
                lean_module_name="Theory.QuantumBracket",
                payload={"cert_type": "quantum_2rdm", "lx": 2, "ly": 2, "u_onsite": "4", "theorem_short_name": "hubbard_ground_bracket"},
            )
        )
    elif is_battery_or_mat:
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n2_atoms_device",
                title="3D Plane-Wave DFT + G0W0 + Certified MLIP MD -> 3D Continuum Device",
                kind=CrossScaleNodeKind.QUANTUM_ATOMISTIC_SYNTHESIS,
                depends_on=("n1_microscope",),
                payload={"mode": "atoms_to_device", "device_mode": "solid_state_battery_pack", "md_steps": 12},
            )
        )
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n3_lean_cert",
                title="Compile Thermal-Reaction Dissipation Stability into Pure Lean 4.33.1",
                kind=CrossScaleNodeKind.CERT_COMPILED_LEMMA_MODULE,
                depends_on=("n2_atoms_device",),
                lean_module_name="Theory.ThermalLyapunov",
                payload={"cert_type": "lyapunov", "alpha_rational": "1/20", "theorem_short_name": "thermal_monotone_decay"},
            )
        )
    elif is_aero:
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n2_cfd3d_amr",
                title="3D STEP CAD + Prism BL + Hanging-Face 2:1 AMR Compressible CFD",
                kind=CrossScaleNodeKind.CONTINUUM_3D_INVERSE_DESIGN,
                depends_on=("n1_microscope",),
                payload={"mode": "cfd3d_amr", "aoa_deg": 3.06},
            )
        )
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n3_lean_cert",
                title="Compile Viscous Dissipation Bound into Pure Lean 4.33.1",
                kind=CrossScaleNodeKind.CERT_COMPILED_LEMMA_MODULE,
                depends_on=("n2_cfd3d_amr",),
                lean_module_name="Theory.AeroLyapunov",
                payload={"cert_type": "lyapunov", "alpha_rational": "2/25", "theorem_short_name": "viscous_decay_bound"},
            )
        )
    else:
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n2_defs",
                title="Spec-Crucible Audited Core Definitions",
                kind=CrossScaleNodeKind.LEAN4_DEFINITION_MODULE,
                depends_on=("n1_microscope",),
                lean_module_name="Theory.CoreDefs",
                formal_spec={
                    "spec_id": f"{campaign_id}_spec",
                    "smt2_declarations": "(declare-const e Real)\n(declare-const nu Real)\n(declare-const d Real)",
                    "smt2_hypotheses": ["(>= e 0.0)", "(>= nu 0.01)", "(>= d 0.0)"],
                    "smt2_conclusion": "(<= (- e (* nu d)) e)",
                    "known_valid_witness": {"e": "1.0", "nu": "0.1", "d": "2.0"},
                    "known_violation_witness": {"e": "1.0", "nu": "-1.0", "d": "2.0"},
                },
                lean_source=(
                    "import Mathlib.Data.Real.Basic\n"
                    "noncomputable section\n"
                    "namespace Theory.CoreDefs\n"
                    "def energyNext (e nu d : ℝ) : ℝ := e - nu * d\n"
                    "end Theory.CoreDefs\n"
                ),
            )
        )
        nodes.append(
            CrossScaleBlueprintNode(
                node_id="n3_lean_cert",
                title="Compiled Multi-Clique SOS & Viscous Lyapunov Certificate",
                kind=CrossScaleNodeKind.CERT_COMPILED_LEMMA_MODULE,
                depends_on=("n2_defs",),
                lean_module_name="Theory.LyapunovCert",
                payload={"cert_type": "lyapunov", "alpha_rational": "2/25", "theorem_short_name": "viscous_lyapunov_monotone"},
            )
        )

    return nodes


# ---------------------------------------------------------------------------
# REST / JSON-RPC Helpers for Emmy Desktop (`Settings -> Providers` & `Observatory`)
# ---------------------------------------------------------------------------


def get_frontier_architect_ui_status() -> Dict[str, Any]:
    from energy.products.energyir_ij.frontier_architect import detect_architect_provider

    client = _build_architect_client()
    key = client.current_api_key()
    bu = client.current_base_url()
    mod_ov = client.current_manual_model()
    budget = client.ledger.summary()
    if not key:
        return {
            "ok": True,
            "configured": False,
            "key_is_set": False,
            "key_redacted": None,
            "base_url": bu,
            "manual_model_override": mod_ov,
            "provider": None,
            "resolved_model": None,
            "budget": budget,
        }
    prof = detect_architect_provider(key, base_url=bu)
    # Read cached resolution without making any unsolicited network calls!
    ckey = client.resolver._cache_key(prof, key, mod_ov)
    cached_res = client.resolver._read_cache(ckey)
    return {
        "ok": True,
        "configured": client.is_configured(),
        "key_is_set": True,
        "key_redacted": prof.key_redacted,
        "base_url": bu,
        "manual_model_override": mod_ov,
        "provider": {
            "provider_id": prof.provider_id,
            "display_name": prof.display_name,
            "base_url": prof.base_url,
            "wire_protocol": prof.wire_protocol,
        },
        "resolved_model": (
            {
                "model_id": cached_res.model_id,
                "negotiated_reasoning_mode": cached_res.negotiated_reasoning_mode,
                "pricing_source": cached_res.pricing.pricing_source,
                "input_usd_per_1m": cached_res.pricing.input_usd_per_1m,
                "output_usd_per_1m": cached_res.pricing.output_usd_per_1m,
                "stepped_down_from": list(cached_res.stepped_down_from),
            }
            if cached_res is not None and cached_res.handshake_verified
            else None
        ),
        "budget": budget,
    }


def configure_frontier_architect_ui(payload: Dict[str, Any]) -> Dict[str, Any]:
    from energy.products.energyir_ij.frontier_architect import ArchitectBudgetPolicy

    if "api_key" in payload and payload["api_key"] is not None:
        _save_emmy_env_value("FRONTIER_ARCHITECT_API_KEY", str(payload["api_key"]))
    if "base_url" in payload and payload["base_url"] is not None:
        _save_emmy_env_value("FRONTIER_ARCHITECT_BASE_URL", str(payload["base_url"]))
    if "manual_model_override" in payload and payload["manual_model_override"] is not None:
        _save_emmy_env_value("FRONTIER_ARCHITECT_MODEL_OVERRIDE", str(payload["manual_model_override"]))

    client = _build_architect_client()
    cur = client.ledger.get_policy()
    new_pol = ArchitectBudgetPolicy(
        max_usd_per_campaign=float(payload.get("max_usd_per_campaign", cur.max_usd_per_campaign)),
        max_usd_per_day=float(payload.get("max_usd_per_day", cur.max_usd_per_day)),
        max_calls_per_hour=int(payload.get("max_calls_per_hour", cur.max_calls_per_hour)),
        max_tokens_per_call=int(payload.get("max_tokens_per_call", cur.max_tokens_per_call)),
        local_only_locked=bool(payload.get("local_only_locked", cur.local_only_locked)),
    )
    client.ledger.update_policy(new_pol)
    return get_frontier_architect_ui_status()


def probe_frontier_architect_ui(*, run_live_handshake: bool = True) -> Dict[str, Any]:
    client = _build_architect_client()
    res = client.probe_and_resolve(force_refresh=True, run_live_handshake=run_live_handshake)
    out = get_frontier_architect_ui_status()
    out["probe_result"] = res
    if res.get("resolved_model"):
        out["resolved_model"] = res["resolved_model"]
    return out


def get_persistent_swarm_ui_status(campaign_id: str = "") -> Dict[str, Any]:
    daemon = _build_daemon()
    root = daemon.campaigns_root
    campaigns: List[Dict[str, Any]] = []
    if root.is_dir():
        for mp in sorted(root.glob("*/campaign_manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            cid = mp.parent.name
            campaigns.append(daemon.get_status(cid))

    selected = None
    if campaign_id:
        selected = daemon.get_status(campaign_id)
    elif campaigns:
        selected = campaigns[0]

    any_active = any(c.get("state") in ("RUNNING", "CREATED") for c in campaigns)
    any_paused = any(str(c.get("state", "")).startswith(("CLEAN_PAUSED", "PAUSED")) for c in campaigns)
    return {
        "ok": True,
        "dormant": len(campaigns) == 0 or (not any_active and not any_paused),
        "any_running": any_active,
        "any_paused": any_paused,
        "active_campaign": selected,
        "campaigns": campaigns[:12],
        "architect": get_frontier_architect_ui_status(),
    }


def control_persistent_swarm_ui(payload: Dict[str, Any]) -> Dict[str, Any]:
    action = str(payload.get("action") or "status").strip().lower()
    cid = str(payload.get("campaign_id") or "").strip()
    daemon = _build_daemon()

    if action == "start":
        goal = str(payload.get("goal") or "").strip()
        if not goal:
            raise ValueError("A scientific or mathematical `goal` is required to start `/persistent-swarm`.")
        if not cid:
            slug = re.sub(r"[^a-z0-9]+", "_", goal.lower()).strip("_")[:28] or "campaign"
            cid = f"{slug}_{int(time.time()) % 100000}"
        title = str(payload.get("title") or goal[:72])
        if daemon.get_status(cid).get("exists",True):
            raise ValueError("Campaign exists. Use resume or choose a new campaign ID.")
        nodes = _default_cross_scale_nodes_for_goal(cid, goal)
        daemon.create_campaign(campaign_id=cid, title=title, north_star_goal=goal, nodes=nodes)
        if payload.get("background", False):
            py_exe = sys.executable
            code = (
                "import sys; "
                f"sys.path[:0]={[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[2])]!r}; "
                "import persistent_swarm_cmd as m; "
                f"m._build_daemon().run_campaign({cid!r})"
            )
            subprocess.Popen([py_exe, "-P", "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            daemon.run_campaign(cid)
        return get_persistent_swarm_ui_status(cid)

    if not cid:
        st = get_persistent_swarm_ui_status()
        if st.get("active_campaign"):
            cid = str(st["active_campaign"]["campaign_id"])
        else:
            raise ValueError("No existing campaign found; specify `campaign_id` or start one first.")

    if action == "pause":
        daemon.request_pause(cid)
    elif action == "stop":
        daemon.request_stop(cid)
    elif action == "resume":
        daemon.resume(cid)
    elif action == "push":
        repo = str(payload.get("remote_repo") or "").strip()
        from energy.products.energyir_ij.persistent_theory_daemon import TwoTierCampaignVault

        vault = TwoTierCampaignVault(daemon.campaign_dir(cid), min_host_free_gib=1.0)
        push_res = vault.push_verified_milestone(repo, allow_public=bool(payload.get("allow_public", False)))
        st = get_persistent_swarm_ui_status(cid)
        st["push_result"] = push_res
        return st

    return get_persistent_swarm_ui_status(cid)


# ---------------------------------------------------------------------------
# Slash Command Entrypoint (`/persistent-swarm` | `/persistant-swarm`)
# ---------------------------------------------------------------------------


def execute_persistent_swarm_command(args_str: str = "") -> str:
    """Execute `/persistent-swarm <subcommand>` while staying 100% dormant unless explicitly started."""
    raw = (args_str or "").strip()
    if raw.lower().startswith("swarm"):
        raw = raw[5:].strip()
    try:
        tokens = shlex.split(raw) if raw else ["status"]
    except ValueError:
        tokens = raw.split() if raw else ["status"]

    sub = tokens[0].lower() if tokens else "status"
    rest = tokens[1:]

    if sub in ("status", "watch"):
        cid = rest[0] if rest else ""
        st = get_persistent_swarm_ui_status(cid)
        arch = st["architect"]
        pol = arch["budget"]["policy"]
        arch_line = (
            f"Frontier Architect: `{'LOCKED_LOCAL ($0)' if pol['local_only_locked'] else (('READY (' if arch.get('resolved_model') else 'KEY SAVED, UNVERIFIED (') + arch['provider']['display_name'] + ')' if arch['key_is_set'] else 'OFF (100% Local $0)')}`"
        )
        if arch.get("resolved_model"):
            rm = arch["resolved_model"]
            arch_line += f" · Auto-Model: `{rm['model_id']}` (`{rm['negotiated_reasoning_mode']}`)"
        arch_line += (
            f" · Spend: `${arch['budget']['daily_spent_usd']:.2f} / ${pol['max_usd_per_day']:.2f}` day "
            f"(`$${pol['max_usd_per_campaign']:.2f}`/campaign cap)"
        ).replace("$$", "$")

        active = st.get("active_campaign")
        if not active or not active.get("total_nodes"):
            return (
                "Persistent Swarm Status: `OFF (Dormant — 0 background threads, $0.00 spend)`\n"
                f"{arch_line}\n"
                "Commands: `/persistent-swarm start \"<goal>\"` | `/persistent-swarm budget <campaign_usd> <daily_usd>` | "
                "`/persistent-swarm key <api_key>` | `/persistent-swarm probe` | `/persistent-swarm self-play`"
            )

        vc = active.get("verdict_counts") or {}
        proved = vc.get("PROVED_OR_CERTIFIED", 0)
        lines = [
            f"Persistent Swarm Campaign: `{active['campaign_id']}` — State: `{active['state']}` (`{active.get('campaign_verdict', 'IN_PROGRESS')}`)",
            f"Progress: `{proved}/{active['total_nodes']}` nodes certified · `{active.get('total_verified_lean_lines', 0)}` Lean lines (`0 sorry`) · "
            f"Tombstones: `{active.get('tombstones_remembered', 0)}` · Disk: `{active.get('disk_mib', 0.0):.2f} / 150.0 MiB`",
            arch_line,
            f"Blueprint: `{active['campaign_dir']}/BLUEPRINT.md`",
        ]
        for nd in (active.get("nodes") or [])[:8]:
            lines.append(f"  - [{nd['verdict']}] `{nd['node_id']}` ({nd['kind']}): {nd.get('summary') or nd['title']}")
        return "\n".join(lines)

    if sub == "start":
        # Parse flags `--budget-usd`, `--daily-usd`, `--id`, `--background`
        goal_parts: List[str] = []
        cid = ""
        bg = False
        i = 0
        while i < len(rest):
            tok = rest[i]
            if tok == "--budget-usd" and i + 1 < len(rest):
                configure_frontier_architect_ui({"max_usd_per_campaign": float(rest[i + 1])})
                i += 2
            elif tok == "--daily-usd" and i + 1 < len(rest):
                configure_frontier_architect_ui({"max_usd_per_day": float(rest[i + 1])})
                i += 2
            elif tok == "--id" and i + 1 < len(rest):
                cid = rest[i + 1]
                i += 2
            elif tok == "--background":
                bg = True
                i += 1
            else:
                goal_parts.append(tok)
                i += 1
        goal_str = " ".join(goal_parts).strip()
        if not goal_str:
            return "Usage: `/persistent-swarm start \"<scientific or mathematical goal>\" [--budget-usd 5.0] [--background]`"
        st = control_persistent_swarm_ui({"action": "start", "goal": goal_str, "campaign_id": cid, "background": bg})
        ac = st["active_campaign"]
        return (
            f"Persistent Swarm Campaign `{ac['campaign_id']}` -> `{ac['state']}` (`{ac['campaign_verdict']}`)\n"
            f"Blueprint and campaign evidence in local Git vault: `{ac['campaign_dir']}/BLUEPRINT.md` "
            f"(Disk: `{ac.get('disk_mib', 0.0):.2f} MiB`, WORM chain verified: `{ac.get('worm_chain_verified')}`)."
        )

    if sub in ("pause", "stop", "resume"):
        cid = rest[0] if rest else ""
        st = control_persistent_swarm_ui({"action": sub, "campaign_id": cid})
        ac = st["active_campaign"]
        return f"Persistent Swarm `{ac['campaign_id']}` -> `{ac['state']}` (inspect the campaign manifest for checkpoint details)."

    if sub == "budget":
        if not rest:
            b = get_frontier_architect_ui_status()["budget"]
            p = b["policy"]
            return (
                f"Frontier Architect Budget: Campaign `${p['max_usd_per_campaign']:.2f}` | "
                f"Daily `${b['daily_spent_usd']:.2f} / ${p['max_usd_per_day']:.2f}` | "
                f"Calls/hr `{b['calls_last_hour']}/{p['max_calls_per_hour']}` | "
                f"Local-Only Lock: `{p['local_only_locked']}`"
            )
        if rest[0].lower() in ("lock", "zero", "0", "off"):
            configure_frontier_architect_ui({"local_only_locked": True})
            return "Locked Frontier Architect to `$0.00` Local-Only mode."
        if rest[0].lower() == "unlock":
            configure_frontier_architect_ui({"local_only_locked": False})
            return "Unlocked Frontier Architect budget gate."
        camp_u = float(rest[0])
        day_u = float(rest[1]) if len(rest) > 1 else max(camp_u, camp_u * 2.0)
        configure_frontier_architect_ui({"max_usd_per_campaign": camp_u, "max_usd_per_day": day_u, "local_only_locked": False})
        return f"Updated Hard Architect Budget Caps: `${camp_u:.2f}`/campaign, `${day_u:.2f}`/day."

    if sub == "key":
        if not rest:
            st = get_frontier_architect_ui_status()
            return f"Frontier Architect Key Set: `{st['key_is_set']}` (`{st.get('key_redacted') or 'none'}`)"
        if rest[0].lower() in ("clear", "delete", "remove"):
            configure_frontier_architect_ui({"api_key": ""})
            return "Removed Frontier Architect API key (100% local $0 mode active)."
        bu = rest[1] if len(rest) > 1 else ""
        res = configure_frontier_architect_ui({"api_key": rest[0], "base_url": bu})
        prov = (res.get("provider") or {}).get("display_name", "Unknown")
        return f"Saved Frontier Architect key (`{res.get('key_redacted')}`, auto-detected provider: `{prov}`). Run `/persistent-swarm probe` to auto-detect the newest Extra-High reasoning flagship."

    if sub == "probe":
        pr = probe_frontier_architect_ui(run_live_handshake=True)
        rm = pr.get("resolved_model") or {}
        if not rm:
            return "No Frontier Architect API key configured. Paste any key in **Settings → Providers** or via `/persistent-swarm key <key>`."
        return (
            f"Auto-Detected Highest Reasoning Model: `{rm.get('model_id')}` "
            f"(Reasoning Mode: `{rm.get('negotiated_reasoning_mode')}`, Pricing Source: `{rm.get('pricing_source')}`)."
        )

    if sub == "self-play":
        dom = rest[0] if rest else "pde_regularity"
        from energy.products.energyir_ij.self_play_spin_evolver import SelfPlaySpinEvolver

        rec = SelfPlaySpinEvolver().evolve_domain_cartridge(dom, n_train=4, n_val=3)
        return (
            f"Self-Play `.spin` Evolution (`{rec.domain}`): Promoted=`{rec.promoted}` · "
            f"Size=`{rec.disk_bytes / 1e6:.2f} MB` · Out-of-cone drift=`{rec.out_of_cone_max_abs_delta}` · "
            f"Held-out MCTS expansion speedup=`{rec.expansion_reduction_x}x` (`{rec.active_spin_path}`)."
        )

    if sub == "push":
        if not rest:
            return "Usage: `/persistent-swarm push <private-owner/repo> [campaign_id]`"
        repo = rest[0]
        cid = rest[1] if len(rest) > 1 else ""
        st = control_persistent_swarm_ui({"action": "push", "remote_repo": repo, "campaign_id": cid})
        return f"Pushed verified milestone commits to private GitHub repo `{repo}` (`{st.get('push_result')}`)."

    if sub == "gauntlet":
        from energy.products.energyir_ij.grand_science_gauntlet import run_grand_science_gauntlet

        rep = run_grand_science_gauntlet()
        return (
            f"12-Challenge Laptop Grand-Science Gauntlet: `{rep['challenges_passed']}/{rep['total_challenges']}` PASSED · "
            f"Verified DAG Nodes: `{rep['total_verified_dag_nodes']}` (`{rep['complexity_multiplier_vs_single_shot_x']}x` vs single-shot) · "
            f"Cold WORM Audit: `{rep['all_worm_chains_verified']}`."
        )

    return (
        "Usage: `/persistent-swarm [status | start \"<goal>\" | pause | resume | stop | budget | key | probe | self-play | gauntlet | push]`"
    )
