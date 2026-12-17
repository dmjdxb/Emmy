"""Local document review, provenance and deny-by-default action gating."""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import sys
import time
from typing import Any, Dict, List
import urllib.request

ENERGYIR_DECIDE_SCHEMA: Dict[str, Any] = {
    "name": "energyir_decide",
    "description": "Local document retrieval, uncalibrated decision scores, joint consistency and review. No action authorization or legal certification.",
    "parameters": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string",
                "enum": [
                    "create",
                    "chat_digest",
                    "audit_batch",
                    "auto_discover",
                    "prescribe",
                    "redact_hipaa",
                    "super_step",
                    "blast_radius_gate",
                    "status", "engineering","policy",
                ],
                "description": "Execution mode (`create` for parallel questions, `chat_digest` for universal wild/bloated document & image chat analysis, `auto_discover` for blind audit, `prescribe` for auto-repair, `super_step` for 0-glue-token multi-stage workflow).",
            },
            "user_query": {
                "type": "string",
                "description": "Natural-language question or search target for `chat_digest` mode.",
            },
            "documents": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of `.pdf` / `.docx` / `.pptx` / `.ppt` / `.csv` / `.xlsx` / `.html` / `.png` / `.gif` file paths or inline text documents.",
            },
            "questions": {
                "type": "object",
                "description": "Dictionary of typed questions (`noul` | `choice` | `score` | `span` | `ffi_call`).",
            },
            "jurisdiction": {
                "type": "string",
                "description": "Optional jurisdiction/domain pack (`UK`, `USA`, `UAE`, `EU`, `SOCIAL_SCIENCE`, `CLINICAL_HIPAA`, `MA_FINANCE`, `ENGINEERING_ERRATA`).",
            },
            "policy":{"type":"object","description":"Normalized rational weights, obligations and alternatives with per-world loss and checks. Checks may be Boolean assumptions, exact comparisons, engineering documents or geometry models. Optional weight_bounds or tail_mass for CVaR. For fixed weights, probes map names to cost and likelihoods by observation across worlds."},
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


def _save_decide_receipt(mode: str, payload: Dict[str, Any], *, record_for_turn: bool = True) -> Path:
    """Persist an inspectable `.json` decision receipt with macOS TCC / sandbox fallback."""
    import tempfile

    slug = re.sub(r"[^A-Za-z0-9_]+", "_", mode or "decide").strip("_") or "decide"
    fname = f"decide_{slug}_{time.time_ns()}.json"
    body_txt = json.dumps(payload, indent=2, ensure_ascii=False)
    rpath: Path | None = None
    for cand_dir in (
        Path(os.environ.get("EMMY_HOME",Path.home()/".emmy")) / "decide_receipts",
        Path.home() / "Documents" / "Emmy_Artifacts" / "decide_receipts",
        Path.home() / ".energyir" / "decide_receipts",
        Path(tempfile.gettempdir()) / "energyir_decide_receipts",
    ):
        try:
            cand_dir.mkdir(parents=True, exist_ok=True)
            cand_p = cand_dir / fname
            with os.fdopen(os.open(cand_p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as file:
                file.write(body_txt)
            rpath = cand_p
            break
        except Exception:
            continue
    if rpath is None:
        raise OSError("could not persist receipt")
    if record_for_turn:
        try:
            from path_linker import record_created_artifact

            record_created_artifact(rpath)
        except Exception:
            pass
    return rpath


def gate_mutating_tool_call(tool_name: str, *, env_probed: bool = False, policy=None) -> Dict[str, Any]:
    """Compute conditional policy advice. Authority remains with the host permission system."""
    result = dict(approved=False, tool_name=tool_name, env_probed=env_probed,
                  status="EXTERNAL_AUTHORIZATION_REQUIRED", recommended_evsi_probe=None,
                  reason="No independently authorized action")
    if policy is not None:
        from energy.products.energyir_ij.energyir_decide import decisions
        evaluation = decisions.evaluate_policy(policy)
        result["policy_evaluation"] = evaluation
        result["policy_recommends_action"] = evaluation["optimal"] == [tool_name]
        candidates = evaluation.get("recommended_probes", [])
        if not env_probed and len(candidates) == 1:
            result["recommended_evsi_probe"] = candidates[0]
    return result


def _public_document_text(value):
    """Public edition offsets refer to the extracted UTF-8 text."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty document or text")
    if "\n" in value or len(value.encode()) > 4096:
        return value
    path = Path(value).expanduser()
    ext = path.suffix.lower()
    if not (path.is_absolute() or value.startswith(("./", "../")) or
            ext in {".txt", ".md", ".docx", ".pdf", ".xlsx", ".pptx", ".doc",
                    ".rtf", ".jpg", ".png", ".svg", ".gif", ".jpeg"}):
        return value
    if not path.is_file():
        raise ValueError("Missing exhibit")
    if ext in (".txt", ".md"):
        return path.read_bytes().decode("utf-8")
    if ext == ".docx":
        from docx import Document
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    raise ValueError("Unsupported exhibit format")


def _standalone_decide_fallback(args):
    """Return evidence only. Never infer a verdict from a file name or keyword."""
    spans = []
    try:
        for i, document in enumerate(args.get("documents", ())):
            text = _public_document_text(document)
            if not text.strip():
                raise ValueError("No extractable text")
            offset = 0
            for line in text.splitlines(keepends=True):
                end = offset + len(line.encode("utf-8"))
                if line.strip():
                    spans.append(dict(document=i, utf8_bytes=[offset, end], verbatim_slice=line))
                offset = end
    except Exception as exc:
        return dict(status="UNAVAILABLE", verified=False, answers={}, reason=str(exc))
    return dict(status="EXTRACTED_ONLY" if spans else "INSUFFICIENT_EVIDENCE",
                verified=False, answers={}, spans=spans, offset_basis="extracted_utf8",
                jurisdiction=args.get("jurisdiction"))


def resident_scientific_tool(route, payload):
    """Use the resident loopback service only. Never start another worker or follow redirects."""
    from http.client import HTTPConnection, HTTPException

    if route not in ("decide", "geometric_wave_reason"):
        raise ValueError("unsupported route")

    def request(method, endpoint, body=None):
        conn = HTTPConnection("127.0.0.1", 8765, timeout=1 if method == "GET" else 120)
        try:
            conn.request(method, endpoint, body=body, headers={"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                return None
            data = json.loads(response.read())
            return data if isinstance(data, dict) else None
        finally:
            conn.close()

    try:
        health = request("GET", "/health") or {}
        if (health.get("engine") != "energyir_emmy_local_mtw_ij_wave_swarm_v1"
                or health.get("status") != "ok"
                or health.get("crystal") != "qwen36_v12_winner_crystal"
                or health.get("scientific_tools_protocol") != 2):
            return None
        result = request("POST", "/v1/" + route, json.dumps(payload, allow_nan=False).encode())
        if not result:
            return None
        if route == "geometric_wave_reason":
            if (result.get("backend") != "checked_v1_http"
                    or result.get("task_kind") != payload["mode"].strip().lower()
                    or result.get("verified") is not result.get("passed")):
                return None
        elif payload.get("mode", "create") == "create" and (
                result.get("verified") is not False or result.get("status") != "MODEL_ESTIMATE"
                or result.get("manifest", {}).get("version") != 2):
            return None
        return result
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError):
        return None


def _execute_decide_core(args: Dict[str, Any]) -> Dict[str, Any]:
    """Run EnergyIR Decide via (A) in-process C11 SIMD, (B) local `:8765/v1/decide`, or (C) standalone fallback."""
    mode = str(args.get("mode") or "create").strip().lower()
    if mode == "blast_radius_gate":
        return gate_mutating_tool_call(
            str(args.get("mutating_tool_name") or "sql_write"),
            env_probed=bool(args.get("env_probed", False)), policy=args.get("policy"),
        )

    # Tier A: Direct in-process compiled C11 NEON / AVX2 `energyir_decide`
    try:
        from energy.inference.hardware_cache_topology import detect_hardware_cache_topology
        from energy.products.energyir_ij.energyir_decide import decisions

        if not isinstance(args.get("documents",[]),(list,tuple)): raise ValueError("expected document array")
        if mode=="policy": return decisions.evaluate_policy(args["policy"])
        docs = list(args.get("documents") or [])
        if mode not in ("status","calibrate") and (not docs or any(isinstance(d,str) and
                (d.startswith(("/", "~/")) or d.lower().endswith((".pdf",".docx",".txt",".xlsx",".pptx",".png",".jpg")))
                and not Path(d).is_file() for d in docs)):
            return dict(status="INSUFFICIENT_EVIDENCE",answers={},verified=False)
        jur = args.get("jurisdiction")
        if mode == "status":
            topo = detect_hardware_cache_topology()
            return {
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
        if mode=="engineering":
            from physir.decide.spec_errata_decide import screen_engineering_spec_and_errata
            return screen_engineering_spec_and_errata(docs)
        if mode == "chat_digest":
            return decisions.chat_portfolio_digest(
                docs,
                user_query=str(args.get("user_query") or ""),
                max_context_chars=int(args.get("max_context_chars") or 48_000),
            )
        if mode == "audit_batch":
            return decisions.audit_batch(documents=docs)
        if mode == "redact_hipaa" and len(docs)!=1:
            return dict(status="UNSUPPORTED",reason="one document required")
        if mode=="prescribe" and not jur: return dict(status="JURISDICTION_REQUIRED")
        if mode == "auto_discover":
            return decisions.auto_discover(input=docs, jurisdiction=jur)
        if mode == "prescribe":
            return decisions.prescribe(input=docs, jurisdiction=str(jur or "UK"), causal_spec=args.get("causal_spec"))
        if mode == "redact_hipaa":
            return decisions.redact_hipaa_with_proof(input=docs[0])
        if mode == "super_step":
            return decisions.run_super_step(input=docs, jurisdiction=jur)
        if mode!="create": return dict(status="UNSUPPORTED",verified=False)
        q_map = args.get("questions") or {
            "primary_check": {"type": "noul", "prompt": "override"},
            "primary_span": {"type": "span", "target": "cap breach liability override"},
        }
        return decisions.create(
            input=docs,
            questions=q_map,
            jurisdiction=jur,
            causal_spec=args.get("causal_spec"),
            auto_prescribe=bool(args.get("auto_prescribe", False)),
        )
    except (ImportError, OSError) as exc:
        if isinstance(exc, ImportError):
            remote = resident_scientific_tool("decide", dict(args, mode=mode))
            if remote is not None:
                return remote
            if mode in ("create", "super_step"):
                return _standalone_decide_fallback(args)
        return dict(status="UNAVAILABLE", verified=False, answers={}, reason=str(exc))
    except Exception as exc:
        return dict(status="UNAVAILABLE",verified=False,answers={},reason=f"{type(exc).__name__}: {exc}")


def energyir_decide_handler(args: Dict[str, Any], **_kwargs: Any) -> str:
    try:
        from path_linker import auto_linkify_local_paths

        mode = str(args.get("mode") or "create").strip().lower()
        if not isinstance(args.get("documents",[]),(list,tuple)): raise ValueError("expected document array")
        docs = list(args.get("documents") or [])
        payload = _execute_decide_core(args)

        if mode != "status":
            rpath = _save_decide_receipt(mode, payload)
            payload["receipt_path"] = str(rpath)
            payload["clickable_receipt"] = auto_linkify_local_paths(str(rpath))

        file_links = [str(d) for d in docs if isinstance(d, str) and len(d.encode())<255 and Path(d).is_file()]
        if file_links:
            payload["clickable_source_links"] = auto_linkify_local_paths(" | ".join(file_links))
        return json.dumps(payload, ensure_ascii=False)
    except Exception as exc:
        return json.dumps({"status": "ERROR", "error": f"{type(exc).__name__}: {exc}"})


def execute_decide_slash_command(args_str: str = "") -> str:
    """Handle `/decide [status|doc|legal|essay|batch|blind-audit|prescribe|super-step|calibrate]` in Emmy."""
    from path_linker import auto_linkify_local_paths

    tokens = shlex.split(args_str or "")
    sub = tokens[0].lower() if tokens else "status"

    if sub in ("status", ""):
        st = _execute_decide_core({"mode": "status"})
        if st.get("status") != "ONLINE":
            return "Decide can extract document text. Advanced decisions require the scientific engine."
        sram_txt = (
            f", `{st.get('fast_onchip_sram_mib')} MiB` fast on-chip SRAM -> `{st.get('crystals_per_cache_slab')}` `.edec` crystals/slab"
            if st.get("fast_onchip_sram_mib") is not None
            else ""
        )
        return (
            f"EnergyIR Decide (local model, human review required): `{st.get('status', 'ONLINE')}`\n"
            f"- Active Vector Backend: `{st.get('backend_isa')}` (`lm_head` unmapped, `0` output tokens)\n"
            f"- Host Topology: `{st.get('os')}` / `{st.get('cpu_brand')}` (`{st.get('ram_gb', 'ready')} GB` RAM{sram_txt})\n"
            f"- Loaded Sheaf Packs: `UK`, `USA`, `UAE (Onshore + DIFC/ADGM)`, `EU (GDPR/AI-Act)`, `SOCIAL_SCIENCE`, `CLINICAL_HIPAA`, `MA_FINANCE`, `ENGINEERING_ERRATA`\n"
            f"- Subcommands: `/decide status` | `/decide legal <UK|USA|UAE|EU> <path_or_text>` | `/decide blind-audit <path_or_text>` | `/decide prescribe <UK|USA|UAE|EU> <path_or_text>` | `/decide super-step <path_or_text>` | `/decide calibrate`"
        )

    if sub == "calibrate":
        try:
            from energy.products.energyir_ij.rlcd_spin_calibrator import RLCDSpinCalibrator
        except ImportError:
            return "Calibration requires the scientific engine."

        cal = RLCDSpinCalibrator()
        m = cal.run_overnight_clause_surgery_self_play(n_episodes=1024)
        rep_cal = {
            "mode": "calibrate",
            "n_episodes": m.n_episodes,
            "brier_score_before": m.brier_score_before,
            "brier_score_after": m.brier_score_after,
            "ece_10bin_before": m.ece_10bin_before,
            "ece_10bin_after": m.ece_10bin_after,
            "empirical_90pct_coverage": m.empirical_90pct_coverage,
        }
        rpath = _save_decide_receipt("calibrate", rep_cal, record_for_turn=False)
        return auto_linkify_local_paths(
            f"RLCD `$0` Clause-Surgery Calibration Complete (`{m.n_episodes}` episodes, `0` API tokens):\n"
            f"- Brier Score: `{m.brier_score_before:.4f}` -> `{m.brier_score_after:.4f}` | 10-Bin ECE: `{m.ece_10bin_before:.4f}` -> `{m.ece_10bin_after:.4f}`\n"
            f"- 90% Winkler Empirical Coverage: `{m.empirical_90pct_coverage * 100:.1f}%`\n"
            f"- Receipt: {rpath}"
        )

    if sub in ("blind-audit", "discover") and len(tokens) >= 2:
        target = " ".join(tokens[1:])
        rep = _execute_decide_core({"mode": "auto_discover", "documents": [target]})
        if rep.get("status") == "UNAVAILABLE":
            return "Blind audit requires the scientific engine."
        rpath = _save_decide_receipt("blind_audit", rep, record_for_turn=False)
        return auto_linkify_local_paths(
            f"Blind 10D Port-Hamiltonian & Drift Audit (`0` tokens, `{rep.get('latency_ms')} ms`): "
            f"`{rep.get('anomalies_found')}` anomalies -> `{json.dumps(rep.get('anomalies'))}`\n"
            f"- Receipt: {rpath}"
        )

    if sub == "digest" and len(tokens) >= 2:
        target = tokens[1]
        uq = " ".join(tokens[2:]) if len(tokens) > 2 else ""
        rep = _execute_decide_core({"mode": "chat_digest", "documents": [target], "user_query": uq})
        rpath = _save_decide_receipt(
            "chat_digest",
            {k: v for k, v in rep.items() if k != "combined_context_block"},
            record_for_turn=False,
        )
        return auto_linkify_local_paths(f"{rep.get('decide_header_block', json.dumps(rep))}\n- Receipt: {rpath}")

    if sub == "prescribe" and len(tokens) >= 3:
        jur = tokens[1]
        target = " ".join(tokens[2:])
        rep = _execute_decide_core({"mode": "prescribe", "jurisdiction": jur, "documents": [target]})
        if rep.get("status") == "UNAVAILABLE":
            return "Drafting requires the scientific engine."
        rpath = _save_decide_receipt("prescribe", rep, record_for_turn=False)
        return auto_linkify_local_paths(
            f"Proposed draft for review (`{rep.get('jurisdiction_pack', jur)}`, `{rep.get('elapsed_ms', rep.get('latency_ms'))} ms`):\n"
            f"- Template: `{rep.get('statutory_template_id')}` | Post-Repair Clean: `{rep.get('post_repair_verified_clean')}`\n"
            f"- Clause Insert: {rep.get('prescribed_clause_insert')}\n"
            f"- Receipt: {rpath}"
        )

    if sub in ("super-step", "legal", "essay", "doc") and len(tokens) >= 2:
        target = " ".join(tokens[2:]) if (sub == "legal" and len(tokens) >= 3) else " ".join(tokens[1:])
        rep = _execute_decide_core({"mode": "super_step", "jurisdiction": tokens[1].upper() if sub=="legal" else None, "documents": [target]})
        rpath = _save_decide_receipt(sub.replace("-", "_"), rep, record_for_turn=False)
        return auto_linkify_local_paths(
            f"Document review {rep.get('status')} {rep.get('reason','')} | Jurisdiction {rep.get('detected_jurisdiction') or rep.get('jurisdiction') or 'unspecified'}\n"
            f"- Receipt: {rpath}"
        )

    return "Usage: `/decide [status | digest <file> [query] | calibrate | blind-audit <doc> | prescribe <UK|USA|UAE|EU> <doc> | super-step <doc>]`"


def run_decide_chat_attachment_digest(
    path: Path | str,
    *,
    user_query: str = "",
    max_context_chars: int = 48_000,
) -> Dict[str, Any]:
    """Never-fail direct bridge from Emmy chat attachments/drag-and-drop into `EnergyIR Decide`."""
    return _execute_decide_core(
        {
            "mode": "chat_digest",
            "documents": [str(path)],
            "user_query": user_query,
            "max_context_chars": int(max_context_chars),
        }
    )
