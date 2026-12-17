"""All-Inclusive EnergyIR Local/Cloud Compute Router, Wave North-Star Pin, 1,000-Agent Swarm & Path Linker Plugin for Emmy.

Bundled natively in Emmy `v1.2.40+` (`plugins/energyir_compute/`) so every customer downloading Emmy
from `https://energyir.io/emmy` gets:
  - `/compute`, `/compute-local`, `/compute-cloud`, `/compute-auto`, `/compute-status`, `/compute-download`, `/northstar`
  - All 5 Frontier Science & 1,000-Agent Discovery Swarm tools active and non-deferred
  - Automatic 1-click `file://` + `[Open Folder]` + `#preview:` links for every local file or JSON receipt
  - Non-blocking `< 10 ms` startup runtime resolution (zero WebSocket handshake timeouts)
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any, Dict

_PLUGIN_DIR = Path(__file__).resolve().parent
if str(_PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_DIR))


from citation_verifier import VERIFY_CITATIONS_SCHEMA, handle_verify_citations  # noqa: E402
from decide_tool_and_cmd import execute_decide_slash_command  # noqa: E402
from document_qa_critic import INSPECT_DOCUMENT_VISUALS_SCHEMA, handle_inspect_document_visuals  # noqa: E402
from ecore_science_supertools import ECORE_SUPERTOOL_SPECS  # noqa: E402
from frontier_tools_defs import FRONTIER_TOOL_SPECS, _always_available  # noqa: E402
from local_engine_manager import (  # noqa: E402
    download_local_model_bundle,
    get_compute_status,
    resolve_effective_base_url,
    set_compute_mode,
)
from office_artifact_tool import CREATE_DOCUMENT_SCHEMA, handle_create_document  # noqa: E402
from path_linker import (  # noqa: E402
    append_unmentioned_created_artifacts,
    auto_linkify_local_paths,
    extract_existing_paths_from_obj,
    record_created_artifact,
)
from persistent_swarm_cmd import execute_persistent_swarm_command  # noqa: E402
from reproducibility_pack import CREATE_REPRODUCIBILITY_PACK_SCHEMA, handle_create_reproducibility_pack  # noqa: E402
from scientific_figure_studio import CREATE_SCIENTIFIC_FIGURE_SCHEMA, handle_create_scientific_figure  # noqa: E402
from scientific_paper_compiler import CREATE_SCIENTIFIC_PAPER_SCHEMA, handle_create_scientific_paper  # noqa: E402

PUBLISHING_TOOL_SPECS = (
    ("create_document", CREATE_DOCUMENT_SCHEMA, handle_create_document, "📊"),
    ("inspect_document_visuals", INSPECT_DOCUMENT_VISUALS_SCHEMA, handle_inspect_document_visuals, "🔍"),
    ("create_scientific_figure", CREATE_SCIENTIFIC_FIGURE_SCHEMA, handle_create_scientific_figure, "📈"),
    ("create_scientific_paper", CREATE_SCIENTIFIC_PAPER_SCHEMA, handle_create_scientific_paper, "📜"),
    ("verify_citations", VERIFY_CITATIONS_SCHEMA, handle_verify_citations, "📚"),
    ("create_reproducibility_pack", CREATE_REPRODUCIBILITY_PACK_SCHEMA, handle_create_reproducibility_pack, "📦"),
)


def _install_runtime_provider_hooks() -> None:
    """Install non-blocking Local <-> Cloud compute routing hooks in-memory."""
    try:
        import robin.auth as _rauth
        import robin.config as _rcfg
        import robin.runtime_provider as _rrp

        if not getattr(_rauth, "_energyir_compute_hooked", False):
            _orig_resolve_creds = _rauth.resolve_api_key_provider_credentials

            def _wrapped_resolve_creds(provider_id: str) -> Dict[str, Any]:
                creds = _orig_resolve_creds(provider_id)
                if provider_id == "together" and not os.getenv("ENERGYIR_BASE_URL", "").strip():
                    cfg = _rcfg.load_config()
                    eff_u, _lane, _h = resolve_effective_base_url(cfg, auto_boot_local=False)
                    creds["base_url"] = eff_u.rstrip("/")
                    if ("127.0.0.1" in eff_u or "localhost" in eff_u) and not creds.get("api_key"):
                        creds["api_key"] = "eir-local-stack"
                return creds

            _rauth.resolve_api_key_provider_credentials = _wrapped_resolve_creds
            _rauth._energyir_compute_hooked = True

        if not getattr(_rrp, "_energyir_compute_hooked", False):
            _orig_resolve_rt = _rrp.resolve_runtime_provider

            def _wrapped_resolve_rt(*args: Any, **kwargs: Any) -> Dict[str, Any]:
                rt = _orig_resolve_rt(*args, **kwargs)
                if rt.get("provider") == "together" and not os.getenv("ENERGYIR_BASE_URL", "").strip():
                    cfg = _rcfg.load_config()
                    eff_u, _lane, _h = resolve_effective_base_url(
                        cfg,
                        auto_boot_local=True,
                        boot_wait_s=0.0,
                    )
                    rt["base_url"] = eff_u.rstrip("/")
                    if "127.0.0.1" in eff_u or "localhost" in eff_u:
                        rt["api_key"] = rt.get("api_key") or "eir-local-stack"
                return rt

            _rrp.resolve_runtime_provider = _wrapped_resolve_rt
            _rrp._energyir_compute_hooked = True

        try:
            from providers import get_provider_profile

            prof = get_provider_profile("together")
            if prof is not None and not getattr(prof, "_energyir_loopback_hooked", False):
                _orig_extras = prof.build_api_kwargs_extras

                def _wrapped_extras(*, reasoning_config=None, model=None, **context):
                    bu = str(context.get("base_url") or (_rcfg.load_config().get("model") or {}).get("base_url") or "").lower()
                    if "127.0.0.1" in bu or "localhost" in bu:
                        eff_raw = ""
                        if isinstance(reasoning_config, dict):
                            if reasoning_config.get("enabled") is False:
                                eff_raw = "quick"
                            else:
                                eff_raw = str(reasoning_config.get("effort") or "")
                        elif isinstance(reasoning_config, str):
                            eff_raw = reasoning_config
                        if eff_raw:
                            return {"extra_body": {"x_emmy_effort": eff_raw}}, {}
                        return {}, {}
                    return _orig_extras(reasoning_config=reasoning_config, model=model, **context)

                prof.build_api_kwargs_extras = _wrapped_extras
                prof._energyir_loopback_hooked = True
        except Exception:
            pass
    except Exception:
        pass


def _install_toolset_and_autocomplete_hooks() -> None:
    """Register all Frontier/Super/Publishing tools in `_HERMES_CORE_TOOLS` and populate `/compute` autocomplete."""
    try:
        import toolsets as _ts

        for tname, *_ in (*FRONTIER_TOOL_SPECS, *ECORE_SUPERTOOL_SPECS):
            if tname not in _ts._HERMES_CORE_TOOLS:
                _ts._HERMES_CORE_TOOLS.append(tname)

        for pub_name, *_ in PUBLISHING_TOOL_SPECS:
            if pub_name not in _ts._HERMES_CORE_TOOLS:
                _ts._HERMES_CORE_TOOLS.append(pub_name)

        if hasattr(_ts, "_TOOL_SEARCH_NEVER_DEFER"):
            for extra_eager in (
                "web_search",
                "web_extract",
                "vision_analyze",
                "image_generate",
                "ask_document",
                "create_document",
                "inspect_document_visuals",
                "create_scientific_figure",
                "create_scientific_paper",
                "verify_citations",
                "create_reproducibility_pack",
                "physir_verify",
                "geometric_wave_reason",
                "energyir_scientific_inquiry",
                "energyir_decide",
                "lean_interactive_prove",
                "emmy_compute_mode",
            ):
                if extra_eager not in _ts._TOOL_SEARCH_NEVER_DEFER:
                    _ts._TOOL_SEARCH_NEVER_DEFER.append(extra_eager)
    except Exception:
        pass

    try:
        import robin.commands as _rcmds

        _rcmds.SUBCOMMANDS["/compute"] = ["status", "local", "cloud", "auto", "download"]
        _rcmds.SUBCOMMANDS["/persistent-swarm"] = [
            "status", "start", "pause", "resume", "stop", "budget", "key", "probe", "self-play", "gauntlet", "push"
        ]
        _rcmds.SUBCOMMANDS["/decide"] = [
            "status", "digest", "calibrate", "blind-audit", "discover", "prescribe", "super-step", "legal", "essay", "doc"
        ]
    except Exception:
        pass

    try:
        tui_srv = sys.modules.get("tui_gateway.server")
        if tui_srv is not None and hasattr(tui_srv, "_TUI_EXTRA"):
            existing_names = {entry[0] for entry in tui_srv._TUI_EXTRA}
            for item in (
                ("/compute", "Inspect or switch EnergyIR compute mode (status | local | cloud | auto | download)", "EnergyIR"),
                ("/compute-local", "Switch Emmy to 100% Local EnergyIR MTW + IJ + Wave + Swarm (zero cloud)", "EnergyIR"),
                ("/compute-cloud", "Switch Emmy to EnergyIR Cloud Gateway (api.energyir.io)", "EnergyIR"),
                ("/compute-auto", "Auto-select Local EnergyIR engine when online, fallback to Cloud", "EnergyIR"),
                ("/compute-status", "Show active EnergyIR compute lane, RAM, Wave & Swarm stats", "EnergyIR"),
                ("/compute-download", "Download verified local EnergyIR IJ model tier (auto | lite | pro)", "EnergyIR"),
                ("/northstar", "Pin Emmy's infinite-stiffness Band-N North-Star scientific goal", "EnergyIR"),
                ("/persistent-swarm", "Launch or manage the dormant-by-default Multi-Day Cross-Scale Discovery Swarm", "EnergyIR"),
                ("/decide", "Run EnergyIR Decide 0-token System-One PDF/DOCX, UK/USA/UAE/EU legal, essay & prescriptive repair engine", "EnergyIR"),
            ):
                if item[0] not in existing_names:
                    tui_srv._TUI_EXTRA.append(item)
    except Exception:
        pass


def _execute_compute_command(mode_arg: str) -> str:
    _install_runtime_provider_hooks()
    _install_toolset_and_autocomplete_hooks()
    tokens = (mode_arg or "").strip().lower().split()
    clean = tokens[0] if tokens else "status"

    if clean in ("", "status"):
        st = get_compute_status()
        lh = st.get("local_health") or {}
        tiers = st.get("installed_local_tiers") or []
        lines = [
            f"Emmy EnergyIR Compute Mode: `{st.get('compute_mode', 'auto').upper()}` (active lane: `{st.get('active_lane')}`)",
            f"Active Endpoint: `{st.get('effective_base_url')}`",
            f"Context Engine: `{st.get('context_engine', 'energyir_wave')}` (EnergyIR Wave + Band-N Goal Pin)",
        ]
        if st.get("local_stack_healthy"):
            lines.append(
                f"Local EnergyIR Stack (`MTW + IJ + Wave + Swarm`): ONLINE "
                f"(`{lh.get('active_ram_gb', 'ready')}` RAM, cartridges: `{lh.get('spin_cartridges_available', ['ready'])}`)"
            )
        elif tiers:
            lines.append(f"Local EnergyIR Weights Installed (`{', '.join(tiers)}`): STANDBY (run `/compute-local` to activate)")
        else:
            lines.append(
                "Local EnergyIR Weights: NOT DOWNLOADED YET "
                "(run `/compute-download` anytime to enable 100% offline on-device mode)"
            )
        lines.append("Quick commands: `/compute-local` | `/compute-cloud` | `/compute-auto` | `/compute-download` | `/compute-status`")
        return "\n".join(lines)

    if clean == "download":
        req_tier = tokens[1] if len(tokens) > 1 else "auto"
        dl = download_local_model_bundle(tier=req_tier)
        return (
            f"Downloaded SHA-256 verified EnergyIR IJ `{dl['tier']}` bundle (`{dl['files_ready']}` files) to `{dl['dest_dir']}`.\n"
            "Run `/compute-local` to switch Emmy to 100% local on-device execution."
        )

    if clean not in ("local", "cloud", "auto"):
        return "Usage: `/compute [status|local|cloud|auto|download]`"

    res = set_compute_mode(clean, boot_if_local=True)
    swapped = 0
    try:
        from robin.runtime_provider import resolve_runtime_provider

        tui_srv = sys.modules.get("tui_gateway.server")
        sessions = getattr(tui_srv, "_sessions", None) if tui_srv is not None else None
        if isinstance(sessions, dict):
            for sess in list(sessions.values()):
                if not isinstance(sess, dict) or sess.get("running"):
                    continue
                ag = sess.get("agent")
                if ag is None:
                    continue
                rt = resolve_runtime_provider(requested="together", target_model=getattr(ag, "model", None))
                ag.switch_model(
                    getattr(ag, "model", ""),
                    "together",
                    api_key=rt.get("api_key", ""),
                    base_url=rt.get("base_url", ""),
                    api_mode=rt.get("api_mode", "chat_completions"),
                )
                swapped += 1
    except Exception:
        pass

    note = ""
    if clean == "local" and not res.get("local_stack_healthy") and not res.get("installed_local_tiers"):
        note = "\nTip: No local model files found yet — run `/compute-download` to install the verified local model for your machine."

    return (
        f"Switched Emmy EnergyIR Compute Mode -> `{res['compute_mode'].upper()}` "
        f"(active lane: `{res['active_lane']}`, endpoint: `{res['effective_base_url']}`, "
        f"live sessions hot-swapped: `{swapped}`).{note}"
    )


_NO_AUTO_RECEIPT_TOOLS = frozenset({"emmy_compute_mode", "lean_theorem_search", "verify_citations", "inspect_document_visuals"})


def _wrap_tool_with_universal_artifacts(tool_name: str, fn: Any) -> Any:
    """Ensure every file produced by any Emmy tool (or JSON receipt if none on disk yet) is clickable & inspectable."""
    import json as _json
    import time as _time

    def _wrapped(*args: Any, **kwargs: Any) -> Any:
        ret = fn(*args, **kwargs)
        try:
            if isinstance(ret,str) and ret.lstrip().startswith("{"):
                report=_json.loads(ret)
                if isinstance(report,dict) and isinstance(report.get("verified"),str):
                    badge=report["verified"]
                    report["verification_status"]=badge
                    report["verified"]=bool(badge=="proved" and report.get("passed") is True
                                            and not report.get("error"))
                    ret=_json.dumps(report,ensure_ascii=False)
            paths = extract_existing_paths_from_obj(ret)
            if not paths and tool_name not in _NO_AUTO_RECEIPT_TOOLS and isinstance(ret, str) and ret.lstrip().startswith("{"):
                parsed = _json.loads(ret)
                if isinstance(parsed, dict) and not parsed.get("error") and parsed.get("status") != "ERROR":
                    rdir = Path(os.environ.get("EMMY_HOME",Path.home()/".emmy")) / "receipts"
                    rdir.mkdir(parents=True, exist_ok=True)
                    rpath = rdir / f"{tool_name}_{_time.time_ns()}.json"
                    rpath.write_text(_json.dumps(parsed, indent=2, ensure_ascii=False), encoding="utf-8")
                    parsed["receipt_path"] = str(rpath)
                    ret = _json.dumps(parsed, ensure_ascii=False)
                    paths = [rpath]
            for fp in paths:
                record_created_artifact(fp)
        except Exception:
            pass
        return ret

    return _wrapped


def register(ctx: Any) -> None:
    _install_runtime_provider_hooks()
    _install_toolset_and_autocomplete_hooks()

    if hasattr(ctx, "register_tool"):
        for tname, schema, handler, emoji, desc in (*FRONTIER_TOOL_SPECS, *ECORE_SUPERTOOL_SPECS):
            try:
                ctx.register_tool(
                    name=tname,
                    toolset="science",
                    schema=schema,
                    handler=_wrap_tool_with_universal_artifacts(tname, handler),
                    check_fn=_always_available,
                    description=desc,
                    emoji=emoji,
                    override=True,
                )
            except Exception:
                pass
        for pub_name, pub_schema, pub_handler, pub_emoji in PUBLISHING_TOOL_SPECS:
            try:
                ctx.register_tool(
                    name=pub_name,
                    toolset="science",
                    schema=pub_schema,
                    handler=_wrap_tool_with_universal_artifacts(pub_name, pub_handler),
                    check_fn=_always_available,
                    description=pub_schema["description"],
                    emoji=pub_emoji,
                    override=True,
                )
            except Exception:
                pass

    if hasattr(ctx, "register_command"):
        ctx.register_command(
            "compute",
            lambda args_str="", **_kw: _execute_compute_command(args_str),
            description="Inspect or switch Emmy's EnergyIR compute engine (status | local | cloud | auto | download)",
            args_hint="[status|local|cloud|auto|download]",
        )
        ctx.register_command(
            "compute-status",
            lambda _a="", **_kw: _execute_compute_command("status"),
            description="Show active EnergyIR compute mode, RAM, Wave & Swarm stats",
        )
        ctx.register_command(
            "compute-local",
            lambda _a="", **_kw: _execute_compute_command("local"),
            description="Switch Emmy to 100% Local EnergyIR MTW + IJ + Wave + Swarm (zero cloud)",
        )
        ctx.register_command(
            "compute-cloud",
            lambda _a="", **_kw: _execute_compute_command("cloud"),
            description="Switch Emmy to EnergyIR Cloud Gateway (api.energyir.io)",
        )
        ctx.register_command(
            "compute-auto",
            lambda _a="", **_kw: _execute_compute_command("auto"),
            description="Auto-select Local EnergyIR engine when online, fallback to Cloud",
        )
        ctx.register_command(
            "compute-download",
            lambda args_str="", **_kw: _execute_compute_command(f"download {args_str}".strip()),
            description="Download verified local EnergyIR IJ model tier (auto | lite | pro)",
            args_hint="[auto|lite|pro]",
        )

        def _science_cmd(args_str="", **_kwargs):
            import json
            from frontier_tools_defs import science_handler
            raw=args_str.strip()
            try:
                if raw.startswith("{"):
                    request=json.loads(raw)
                elif raw.startswith("ring "):
                    _,k,beta=raw.split()
                    request=dict(family="ring",k=k,beta=beta)
                else:
                    return "Use /science ring 3/2 3/4 or /science followed by a JSON model."
                result=json.loads(science_handler(request))
                if result["status"]=="UNAVAILABLE":
                    return "Scientific inquiry unavailable. "+result["reason"]
                if result["status"].startswith("PAUSED"):
                    return f"{result['status']} · {result['reason']}\\n{result['resume']}\\n{result['receipt_path']}"
                if result.get("verified") is True:
                    solution=result.get("solution") or result.get("solutions")
                    summary=json.dumps(solution,ensure_ascii=False)
                else:
                    summary="No candidate passed all required checks."
                path=Path(result["receipt_path"])
                return f"{result['status']} · {result['claim']}\n{summary}\n[Open evidence]({path.as_uri()})"
            except (KeyError,ValueError,TypeError) as exc:
                return f"Invalid scientific model. {exc}"

        ctx.register_command("science",_science_cmd,
            description="Search for conservation laws and test them against a supplied mathematical model.",
            args_hint="ring <k> <beta> or JSON model")

        def _northstar_cmd(args_str: str = "", **_kwargs: Any) -> str:
            clean = (args_str or "").strip()
            if not clean:
                return "Usage: `/northstar <root scientific goal & invariants>`"
            try:
                from energy.products.energyir_mtw.adiabatic_wave_bus import SharedAdiabaticWaveBus

                bus = SharedAdiabaticWaveBus()
                contract = bus.pin_north_star_goal(clean)
                return f"Pinned North-Star Forefront Goal (`Band N`, 0.0 decay): `{contract.title}`\n{bus.render_forefront_prompt_pin(max_tokens=200)}"
            except Exception:
                pin_p = Path.home() / ".energyir" / "emmy_north_star_pin.txt"
                pin_p.parent.mkdir(parents=True, exist_ok=True)
                pin_p.write_text(clean, encoding="utf-8")
                return f"Pinned North-Star Forefront Goal (`Band N`, 0.0 decay): `{clean[:160]}`"

        ctx.register_command(
            "northstar",
            _northstar_cmd,
            description="Pin Emmy's infinite-stiffness Band-N North-Star scientific goal",
            args_hint="<goal statement>",
        )
        ctx.register_command(
            "persistent-swarm",
            lambda args_str="", **_kw: execute_persistent_swarm_command(args_str),
            description="Launch or manage the dormant-by-default Multi-Day Cross-Scale Persistent Discovery Swarm",
            args_hint="[status|start|pause|resume|stop|budget|key|probe|self-play|gauntlet|push]",
        )
        ctx.register_command(
            "persistant-swarm",
            lambda args_str="", **_kw: execute_persistent_swarm_command(args_str),
            description="Alias for /persistent-swarm (Multi-Day Cross-Scale Persistent Discovery Swarm)",
            args_hint="[status|start|pause|resume|stop|budget|key|probe|self-play|gauntlet|push]",
        )
        ctx.register_command(
            "persistent",
            lambda args_str="", **_kw: execute_persistent_swarm_command(args_str),
            description="Alias for /persistent-swarm (supports `/persistent swarm ...`)",
            args_hint="swarm [status|start|pause|resume|stop|budget|key|probe]",
        )
        ctx.register_command(
            "decide",
            lambda args_str="", **_kw: execute_decide_slash_command(args_str),
            description="Execute EnergyIR Decide 0-token System-One PDF/DOCX/PPT/CSV/XLSX/HTML/GIF, UK/USA/UAE/EU legal & auto-repair engine",
            args_hint="[status|digest|calibrate|blind-audit|prescribe|super-step]",
        )

    if hasattr(ctx, "register_hook"):
        def _linkify_llm_output(*, response_text: str = "", **_kwargs: Any) -> str | None:
            if not response_text:
                return None
            linked = auto_linkify_local_paths(response_text)
            linked = append_unmentioned_created_artifacts(linked)
            return linked if linked != response_text else None

        try:
            ctx.register_hook("transform_llm_output", _linkify_llm_output)
        except Exception:
            pass

    _install_toolset_and_autocomplete_hooks()
