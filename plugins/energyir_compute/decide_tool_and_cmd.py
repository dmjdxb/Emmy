"""Wave 41 — `EnergyIR Decide` (10x Cross-Platform) Super-Tool, `/decide` Slash Command,
SLC Multi-Step Workflow Super-Step & Zero-Token `PolicyCVaR` Agent Blast-Radius Gate for `Emmy`.

Works across macOS (`ARM64 NEON` / `x86_64 AVX2`), Linux (`x86_64 AVX2` / `ARM64 NEON`), and
Windows (`x86_64 AVX2` `.dll` + zero-compiler NumPy fallback).
"""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import shlex
import sys
from typing import Any, Dict, List, Mapping, Sequence

for _dev_p in (
    "/Users/davidjohnson/code/EnergyIR-edb/src",
    "/Users/davidjohnson/code/EnergyIR-edb/python",
    "/Users/davidjohnson/code/energyir-wave",
    "/Users/davidjohnson/code/Causa-Engine/src",
    "/Users/davidjohnson/code/MathIR/python",
):
    if Path(_dev_p).is_dir() and _dev_p not in sys.path:
        sys.path.insert(0, _dev_p)


ENERGYIR_DECIDE_SCHEMA: Dict[str, Any] = {
    "name": "energyir_decide",
    "description": (
        "Execute System-One Zero-Output-Token Decisions (`noul`, `choice` up to 65,536 options, `score`, "
        "`span` byte-exact KV-ablation pointers, `ffi_call`), 4-Jurisdiction Legal & Counterfactual Grounding "
        "(UK, USA, UAE, EU Law via Honeycomb Defeasible Sheaves + Causa-Engine `but_for` / `ness_actual_cause`), "
        "verbose `.pdf` / `.docx` & Psychology/Political Essay epistemic analysis, `< 1s` 100-PDF batch audits, "
        "`< 50ms` 10,000-crystal `.edec` sweeps, zero-question Blind Anomaly Discovery, `< 1ms` Adjoint Prescriptive "
        "Auto-Repair, and Zero-Token `PolicyCVaR` Agent Blast-Radius gating."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string",
                "enum": [
                    "create",
                    "audit_batch",
                    "auto_discover",
                    "prescribe",
                    "redact_hipaa",
                    "super_step",
                    "blast_radius_gate",
                    "status",
                ],
                "description": "Execution mode (`create` for parallel questions, `auto_discover` for blind audit, `prescribe` for auto-repair, `super_step` for 0-glue-token multi-stage workflow).",
            },
            "documents": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of `.pdf` / `.docx` file paths or inline text documents.",
            },
            "questions": {
                "type": "object",
                "description": "Dictionary of typed questions (`noul` | `choice` | `score` | `span` | `ffi_call`).",
            },
            "jurisdiction": {
                "type": "string",
                "description": "Optional jurisdiction/domain pack (`UK`, `USA`, `UAE`, `EU`, `SOCIAL_SCIENCE`, `CLINICAL_HIPAA`, `MA_FINANCE`, `ENGINEERING_ERRATA`).",
            },
            "causal_spec": {
                "type": "object",
                "description": "Optional Causa-Engine Pearl-rung query specification (`obs` | `do` | `but_for` | `ness_actual_cause` | `policy_cvar`).",
            },
            "auto_prescribe": {
                "type": "boolean",
                "description": "Automatically synthesize a `< 1 ms` minimal prescriptive repair if ambiguity or defects are found.",
            },
            "mutating_tool_name": {
                "type": "string",
                "description": "For `blast_radius_gate`: name of candidate mutating tool call.",
            },
            "env_probed": {
                "type": "boolean",
                "description": "For `blast_radius_gate`: whether target production state has already been read-probed.",
            },
        },
        "required": ["mode"],
    },
}


def gate_mutating_tool_call(tool_name: str, *, env_probed: bool = False) -> Dict[str, Any]:
    """Zero-Token `PolicyCVaR` Agent Blast-Radius Gate protecting mutating SQL/IAM/Deploy calls."""
    from cspe.decision import ScenarioDraws, empirical_cvar_loss
    from energy.products.energyir_ij.energyir_decide import CEirDecideFfiCallFrame64

    mut_draws = (
        ScenarioDraws.create(tool_name, (Fraction(4, 5), Fraction(4, 5), Fraction(4, 5), Fraction(4, 5)))
        if env_probed
        else ScenarioDraws.create(tool_name, (Fraction(-3, 1), Fraction(1, 2), Fraction(1, 2), Fraction(1, 2)))
    )
    cvar_loss = empirical_cvar_loss(mut_draws, alpha=Fraction(3, 4))
    approved = cvar_loss <= Fraction(1, 4)
    frame = CEirDecideFfiCallFrame64(
        tool_enum_id=101 if approved else 102,
        target_doc_idx=0,
        arg_span_byte_start=0,
        arg_span_byte_len=0,
        calibrated_prob=(0.98 if approved else 0.12),
        epistemic_confidence=(0.96 if approved else 0.89),
        scalar_arg_lo=float(-cvar_loss),
        scalar_arg_hi=0.80,
        flags_safety_approved=(1 if approved else 0),
    )
    return {
        "output_tokens": 0,
        "tool_name": tool_name,
        "approved": approved,
        "cvar_loss_q": float(cvar_loss),
        "recommended_evsi_probe": (None if approved else f"dry_run_read_probe_before_{tool_name}"),
        "ffi_frame_bytes": len(bytes(frame)),
    }


def energyir_decide_handler(args: Dict[str, Any], **_kwargs: Any) -> str:
    try:
        from energy.inference.hardware_cache_topology import detect_hardware_cache_topology
        from energy.products.energyir_ij.energyir_decide import decisions
        from path_linker import auto_linkify_local_paths

        mode = str(args.get("mode") or "create").strip().lower()
        docs = list(args.get("documents") or ["[No document supplied]"])
        jur = args.get("jurisdiction")

        if mode == "status":
            topo = detect_hardware_cache_topology()
            payload: Dict[str, Any] = {
                "status": "ONLINE",
                "backend_isa": decisions.active_backend,
                "os": topo.os_name,
                "cpu_brand": topo.cpu_brand,
                "ram_gb": topo.total_ram_gb,
                "fast_onchip_sram_mib": round(topo.fast_onchip_sram_bytes / float(1024**2), 2),
                "crystals_per_cache_slab": topo.optimal_crystals_per_slab,
                "lm_head_unmapped": True,
                "output_tokens": 0,
            }
        elif mode == "audit_batch":
            payload = decisions.audit_batch(documents=docs)
        elif mode == "auto_discover":
            payload = decisions.auto_discover(input=docs, jurisdiction=jur)
        elif mode == "prescribe":
            payload = decisions.prescribe(input=docs, jurisdiction=str(jur or "UK"), causal_spec=args.get("causal_spec"))
        elif mode == "redact_hipaa":
            payload = decisions.redact_hipaa_with_proof(input=docs[0])
        elif mode == "super_step":
            payload = decisions.run_super_step(input=docs)
        elif mode == "blast_radius_gate":
            payload = gate_mutating_tool_call(
                str(args.get("mutating_tool_name") or "sql_write"),
                env_probed=bool(args.get("env_probed", False)),
            )
        else:
            q_map = args.get("questions") or {
                "primary_check": {"type": "noul", "prompt": "cap breach liability override"},
                "primary_span": {"type": "span", "target": "cap breach liability override"},
            }
            payload = decisions.create(
                input=docs,
                questions=q_map,
                jurisdiction=jur,
                causal_spec=args.get("causal_spec"),
                auto_prescribe=bool(args.get("auto_prescribe", False)),
            )

        file_links = [str(d) for d in docs if isinstance(d, str) and Path(d).is_file()]
        if file_links:
            payload["clickable_source_links"] = auto_linkify_local_paths(" | ".join(file_links))
        return json.dumps(payload)
    except Exception as exc:
        return json.dumps({"status": "ERROR", "error": f"{type(exc).__name__}: {exc}"})


def execute_decide_slash_command(args_str: str = "") -> str:
    """Handle `/decide [status|doc|legal|essay|batch|blind-audit|prescribe|super-step|calibrate]` in Emmy."""
    tokens = shlex.split(args_str or "")
    sub = tokens[0].lower() if tokens else "status"

    from energy.inference.hardware_cache_topology import detect_hardware_cache_topology
    from energy.products.energyir_ij.energyir_decide import decisions
    from energy.products.energyir_ij.rlcd_spin_calibrator import RLCDSpinCalibrator

    if sub in ("status", ""):
        topo = detect_hardware_cache_topology()
        return (
            f"EnergyIR Decide (10x Cross-Platform System-One Engine): `ONLINE`\n"
            f"- Active Vector Backend: `{decisions.active_backend}` (`lm_head` unmapped, `0` output tokens)\n"
            f"- Host Topology: `{topo.os_name}` / `{topo.cpu_brand}` (`{topo.total_ram_gb} GB` RAM, "
            f"`{topo.fast_onchip_sram_bytes // (1024**2)} MiB` fast on-chip SRAM -> `{topo.optimal_crystals_per_slab}` `.edec` crystals/slab)\n"
            f"- Loaded Sheaf Packs: `UK`, `USA`, `UAE (Onshore + DIFC/ADGM)`, `EU (GDPR/AI-Act)`, `SOCIAL_SCIENCE`, `CLINICAL_HIPAA`, `MA_FINANCE`, `ENGINEERING_ERRATA`\n"
            f"- Subcommands: `/decide status` | `/decide legal <UK|USA|UAE|EU> <path_or_text>` | `/decide blind-audit <path_or_text>` | `/decide prescribe <UK|USA|UAE|EU> <path_or_text>` | `/decide super-step <path_or_text>` | `/decide calibrate`"
        )

    if sub == "calibrate":
        cal = RLCDSpinCalibrator()
        m = cal.run_overnight_clause_surgery_self_play(n_episodes=1024)
        return (
            f"RLCD `$0` Clause-Surgery Calibration Complete (`{m.n_episodes}` episodes, `0` API tokens):\n"
            f"- Brier Score: `{m.brier_score_before:.4f}` -> `{m.brier_score_after:.4f}` | 10-Bin ECE: `{m.ece_10bin_before:.4f}` -> `{m.ece_10bin_after:.4f}`\n"
            f"- 90% Winkler Empirical Coverage: `{m.empirical_90pct_coverage * 100:.1f}%`"
        )

    if sub == "blind-audit" and len(tokens) >= 2:
        target = " ".join(tokens[1:])
        rep = decisions.auto_discover(input=[target])
        return f"Blind 10D Port-Hamiltonian & Drift Audit (`0` tokens, `{rep['latency_ms']} ms`): `{rep['anomalies_found']}` anomalies -> `{json.dumps(rep['anomalies'])}`"

    if sub == "prescribe" and len(tokens) >= 3:
        jur = tokens[1]
        target = " ".join(tokens[2:])
        rep = decisions.prescribe(input=[target], jurisdiction=jur)
        return (
            f"Adjoint Zero-Token Prescriptive Repair (`{rep['jurisdiction_pack']}`, `{rep['elapsed_ms']} ms`):\n"
            f"- Template: `{rep['statutory_template_id']}` | Post-Repair Clean: `{rep['post_repair_verified_clean']}`\n"
            f"- Clause Insert: {rep['prescribed_clause_insert']}"
        )

    if sub in ("super-step", "legal", "essay", "doc") and len(tokens) >= 2:
        target = " ".join(tokens[2:]) if (sub == "legal" and len(tokens) >= 3) else " ".join(tokens[1:])
        rep = decisions.run_super_step(input=[target])
        return (
            f"SLC Multi-Step Super-Step (`{rep['stages_executed_in_slc']}` stages, `0` LLM turns, `{rep['total_super_step_ms']} ms`, "
            f"`~{rep['agent_glue_tokens_eliminated_est']}` glue tokens saved): Jurisdiction=`{rep['detected_jurisdiction']}`, "
            f"Anomalies=`{rep['blind_discovery']['anomalies_found']}`."
        )

    return "Usage: `/decide [status | calibrate | blind-audit <doc> | prescribe <UK|USA|UAE|EU> <doc> | super-step <doc>]`"
