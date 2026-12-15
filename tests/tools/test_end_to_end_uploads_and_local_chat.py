"""End-to-end verification for Emmy document/data/folder/image uploads, read_file, and Local 35B streaming chat."""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
import zipfile

try:
    import pytest
except ImportError:  # Allows running directly under ~/.emmy/hermes-agent/venv/bin/python
    pytest = None  # type: ignore[assignment]


def _make_minimal_pdf(path: Path, text: str = "SKY130A Wafer Calibration Summary") -> None:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    content = DecodedStreamObject()
    safe = text.replace("(", "\\(").replace(")", "\\)")
    content.set_data(f"BT /F1 14 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(content)
    with path.open("wb") as fh:
        writer.write(fh)


def test_all_document_and_cross_folder_uploads_and_read_file(tmp_path: Path):
    from docx import Document
    from openpyxl import Workbook
    from PIL import Image, ImageDraw
    from pptx import Presentation

    from agent.context_references import preprocess_context_references
    from tools.file_tools import read_file_tool

    workspace = tmp_path / "workspace"
    external_dir = tmp_path / "external_downloads"
    ext_sub = external_dir / "measurements"
    workspace.mkdir(parents=True)
    ext_sub.mkdir(parents=True)

    # 1. Word (.docx)
    docx_p = external_dir / "Bench_Runbook (V1).docx"
    doc = Document()
    doc.add_heading("Dual-Chip Silicon Bring-Up Runbook", level=1)
    doc.add_paragraph("Covers CLAS16 Kirchhoff solver calibration and PB64 thermal p-bit array bring-up.")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Rail"
    tbl.cell(0, 1).text = "Voltage"
    tbl.cell(1, 0).text = "VDDA_1V8"
    tbl.cell(1, 1).text = "1.80 V"
    doc.save(str(docx_p))

    # 2. PDF (.pdf)
    pdf_p = external_dir / "Calibration_Report.pdf"
    _make_minimal_pdf(pdf_p, "SKY130A Wafer Calibration Summary and Shunt Telemetry")

    # 3. PowerPoint (.pptx)
    pptx_p = external_dir / "Architecture_Deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Tri-Physics Co-Processor Overview"
    slide.placeholders[1].text = "Zero weight transport via 16x16 conductance matrix"
    prs.save(str(pptx_p))

    # 4. Excel (.xlsx)
    xlsx_p = external_dir / "Rail_Telemetry.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "PowerRails"
    ws.append(["Chip", "Energy_pJ"])
    ws.append(["CLAS16", 40.5])
    ws.append(["PB64", 5.01])
    wb.save(str(xlsx_p))

    # 5. Scientific & script text formats previously misclassified by mimetypes (.tex, .csv, .sql, .sh)
    tex_p = external_dir / "theorem.tex"
    tex_p.write_text(r"\section{Spectral Gap}\begin{equation}\Delta_E > 0\end{equation}", encoding="utf-8")
    csv_p = ext_sub / "sweep.csv"
    csv_p.write_text("temp_K,flux_W\n300,12.4\n400,29.8\n", encoding="utf-8")
    sql_p = external_dir / "query.sql"
    sql_p.write_text("SELECT chip_id, energy_pj FROM wafer_runs WHERE passed = 1;\n", encoding="utf-8")
    sh_p = external_dir / "probe.sh"
    sh_p.write_text("#!/usr/bin/env bash\necho 'probing bench'\nline3='ok'\n", encoding="utf-8")

    # 6. Jupyter Notebook (.ipynb)
    ipynb_p = external_dir / "analysis.ipynb"
    ipynb_p.write_text(
        json.dumps(
            {
                "cells": [
                    {"cell_type": "markdown", "source": ["# Wafer Drift Notebook"]},
                    {
                        "cell_type": "code",
                        "source": ["mismatch_mv = 0.525\nprint(mismatch_mv)"],
                        "outputs": [{"text": ["0.525\n"]}],
                    },
                ],
                "metadata": {},
                "nbformat": 4,
                "nbformat_minor": 5,
            }
        ),
        encoding="utf-8",
    )

    # 7. ZIP archive (.zip) & Image (.png)
    zip_p = external_dir / "bundle.zip"
    with zipfile.ZipFile(zip_p, "w") as zf:
        zf.writestr("manifest.json", '{"status":"verified"}')
        zf.writestr("Theorem.lean", "theorem gap_pos : 1 > 0 := by decide\n")

    img_p = external_dir / "diagram.png"
    im = Image.new("RGB", (320, 120), color=(255, 255, 255))
    draw = ImageDraw.Draw(im)
    draw.text((20, 45), "CLAS16 BENCH PASS", fill=(0, 0, 0))
    im.save(str(img_p))

    prompt = (
        f"Summarize all attached artifacts:\n"
        f"@file:`{docx_p}`\n"
        f"@file:`{pdf_p}`\n"
        f"@file:`{pptx_p}`\n"
        f"@file:`{xlsx_p}`\n"
        f"@file:`{tex_p}`\n"
        f"@file:`{csv_p}`\n"
        f"@file:`{sql_p}`\n"
        f"@line:`{sh_p}`:2-3\n"
        f"@file:`{ipynb_p}`\n"
        f"@file:`{zip_p}`\n"
        f"@image:`{img_p}`\n"
        f"@folder:`{external_dir}`"
    )
    res = preprocess_context_references(
        prompt,
        cwd=workspace,  # Intentionally OUTSIDE external_dir!
        allowed_root="*",
        context_length=256_000,
    )
    assert res.expanded and not res.blocked
    assert res.warnings == [], f"Unexpected warnings: {res.warnings}"
    msg = res.message
    assert "--- Attached Context ---" in msg
    assert "Dual-Chip Silicon Bring-Up Runbook" in msg
    assert "VDDA_1V8" in msg
    assert "SKY130A Wafer Calibration Summary" in msg
    assert "Tri-Physics Co-Processor Overview" in msg
    assert "PowerRails" in msg and "5.01" in msg
    assert r"\Delta_E > 0" in msg
    assert "temp_K,flux_W" in msg
    assert "SELECT chip_id" in msg
    assert "probing bench" in msg and "#!/usr/bin/env bash" not in msg  # @line:2-3 respected!
    assert "Wafer Drift Notebook" in msg and "0.525" in msg
    assert "Theorem.lean" in msg
    assert "measurements/" in msg

    # Verify read_file_tool ALSO natively reads .docx, .pdf, .pptx, .xlsx, .ipynb
    for rich_p, expected_snippet in (
        (docx_p, "Dual-Chip Silicon Bring-Up Runbook"),
        (pdf_p, "SKY130A Wafer Calibration Summary"),
        (pptx_p, "Tri-Physics Co-Processor Overview"),
        (xlsx_p, "PowerRails"),
        (ipynb_p, "Wafer Drift Notebook"),
    ):
        rf_payload = json.loads(read_file_tool(path=str(rich_p)))
        assert "error" not in rf_payload, f"read_file failed on {rich_p}: {rf_payload}"
        assert expected_snippet in rf_payload["content"]

    # Security check: sensitive paths (~/.ssh/id_rsa, ~/.emmy/.env) remain strictly blocked even with allowed_root="*"
    home = Path(os.path.expanduser("~")).resolve()
    sec_res = preprocess_context_references(
        f"Leak @file:`{home / '.ssh' / 'id_rsa'}`",
        cwd=workspace,
        allowed_root="*",
        context_length=256_000,
    )
    assert any("sensitive credential" in w for w in sec_res.warnings)
    assert "--- Attached Context ---" not in sec_res.message


def test_live_local_35b_summarizes_users_actual_sky130a_docx_end_to_end():
    """Reproduce the exact user workflow on the real Desktop .docx against live Local 35B (127.0.0.1:8765)."""
    import urllib.request
    from openai import OpenAI

    import plugins.energyir_compute as eir_plugin
    from agent.context_references import preprocess_context_references
    from tools.registry import registry
    from toolsets import resolve_toolset

    try:
        with urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=2.0) as resp:
            health = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        if pytest is not None:
            pytest.skip(f"Local 35B server not reachable on 127.0.0.1:8765: {exc}")
        raise RuntimeError(f"Local 35B server not reachable on 127.0.0.1:8765: {exc}") from exc
    assert health.get("status") == "ok"

    # Register Emmy's full plugin toolset via `eir_plugin.register(ctx)` so we test the exact real setup
    import tools as _all_tools  # noqa: F401
    class _Ctx:
        def register_tool(self, *, name, toolset, schema, handler, check_fn, emoji="", **_kw):
            registry.register(name=name, toolset=toolset, schema=schema, handler=handler, check_fn=check_fn, emoji=emoji)
        def register_command(self, *_a, **_kw):
            pass
        def register_hook(self, *_a, **_kw):
            pass

    eir_plugin.register(_Ctx())

    active_tool_names = resolve_toolset("hermes-cli")
    # Simulate _TOOL_SEARCH_NEVER_DEFER active eager schema set used on turn 1
    from toolsets import _TOOL_SEARCH_NEVER_DEFER
    turn1_names = set(active_tool_names) & (set(_TOOL_SEARCH_NEVER_DEFER) | {"tool_search", "ask_document", "read_file"})
    tools_defs = registry.get_definitions(turn1_names)
    assert 8 <= len(tools_defs) <= 35

    real_docx = Path(
        "/Users/davidjohnson/Desktop/Dual-Chip SKY130A Silicon Bench Bring-Up & Calibration Runbook (BENCH_BRINGUP_RUNBOOK_V1).docx"
    )
    assert real_docx.is_file(), f"Expected user's Word document at {real_docx}"

    raw_user_msg = (
        "what is this document describing and what are its capabilities?\n\n"
        "@file:`Dual-Chip SKY130A Silicon Bench Bring-Up & Calibration Runbook (BENCH_BRINGUP_RUNBOOK_V1).docx`"
    )
    ctx = preprocess_context_references(
        raw_user_msg,
        cwd="/Users/davidjohnson/Desktop",
        allowed_root="*",
        context_length=256_000,
    )
    assert ctx.warnings == []
    assert ctx.expanded and "--- Attached Context ---" in ctx.message
    assert len(ctx.message) > 3_000

    client = OpenAI(base_url="http://127.0.0.1:8765/v1", api_key="eir-local-stack")

    # 1. Balanced effort streaming turn (exact Desktop UI default!)
    t0 = time.perf_counter()
    stream = client.chat.completions.create(
        model="qwen3.6-35b-a3b-energyir-ij",
        messages=[
            {"role": "system", "content": "You are Emmy, a scientific-computing assistant by EnergyIR. Answer clearly and concisely."},
            {"role": "user", "content": ctx.message},
        ],
        tools=tools_defs,
        temperature=0.0,
        max_tokens=700,
        stream=True,
    )
    chunks_txt: list[str] = []
    tool_calls_seen: list[str] = []
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if getattr(delta, "content", None):
            chunks_txt.append(delta.content)
        if getattr(delta, "tool_calls", None):
            for tc in delta.tool_calls:
                if tc.function and tc.function.name:
                    tool_calls_seen.append(tc.function.name)
    elapsed_s = time.perf_counter() - t0
    full_answer = "".join(chunks_txt).strip()

    print(f"\n[LIVE E2E .DOCX] elapsed={elapsed_s:.2f}s chars={len(full_answer)} tool_calls={tool_calls_seen}")
    print(f"[LIVE E2E .DOCX PREVIEW]\n{full_answer[:600]}")

    assert full_answer != "" and full_answer != "(empty)", "Model returned empty response on .docx summary!"
    assert len(full_answer) >= 150, f"Summary unexpectedly short: {full_answer!r}"
    low = full_answer.lower()
    assert any(k in low for k in ("sky130", "clas", "pb64", "p-bit", "calibration", "bring-up", "silicon"))
    assert elapsed_s < 35.0, f"Expected fast local response (<35s, previously hung 300s+), got {elapsed_s:.2f}s"

    # 2. Max effort (<think> chunked prefill) streaming turn with >512-token context + tools
    t1 = time.perf_counter()
    think_stream = client.chat.completions.create(
        model="qwen3.6-35b-a3b-energyir-ij",
        messages=[
            {"role": "system", "content": "You are Emmy. Answer concisely in 2 sentences."},
            {"role": "user", "content": ctx.message[:4500] + "\n\nIn two sentences, name the chips covered by this runbook."},
        ],
        tools=tools_defs[:10],
        temperature=0.0,
        max_tokens=320,
        stream=True,
        extra_body={"x_emmy_effort": "max"},
    )
    think_txt: list[str] = []
    think_reasoning: list[str] = []
    for chunk in think_stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if getattr(delta, "content", None):
            think_txt.append(delta.content)
        rc = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None)
        if rc:
            think_reasoning.append(str(rc))
    think_elapsed_s = time.perf_counter() - t1
    think_answer = "".join(think_txt).strip()
    print(
        f"[LIVE E2E MAX <THINK>] elapsed={think_elapsed_s:.2f}s "
        f"reasoning_chars={len(''.join(think_reasoning))} answer={think_answer[:240]!r}"
    )
    assert think_answer != "" and think_answer != "(empty)"
    assert think_elapsed_s < 40.0


def test_pptx_keynote_builder_and_whatsapp_file_delivery_and_typo_healing(tmp_path: Path):
    """Verify PowerPoint `}]}` recovery, content-driven layouts, dark-theme equation contrast, and WhatsApp file extraction."""
    from pptx import Presentation

    from gateway.platforms.base import BasePlatformAdapter
    from plugins.energyir_compute.office_artifact_tool import handle_create_document
    from plugins.energyir_compute.path_linker import auto_linkify_local_paths

    # Stray trailing `}` in XML tool string + `layout="title"` cover & closing + `layout="two_column"` with `left_bullets`
    slides_str_with_trailing_brace = (
        json.dumps(
            [
                {"layout": "title", "title": "Understanding 3D Navier–Stokes", "subtitle": "Fluid Flow & Lean 4"},
                {
                    "layout": "two_column",
                    "left_title": "What is Navier–Stokes?",
                    "left_bullets": ["Describes 3D fluid motion", "Conservation of momentum & mass"],
                    "right_title": "Core Equations",
                    "right_bullets": ["ρ(∂u/∂t + u·∇u) = −∇p + μ∇²u + f", "∇·u = 0"],
                },
                {
                    "layout": "equation_spotlight",
                    "title": "Breaking Down the Equation",
                    "equation": "ρ [ ∂u/∂t + (u · ∇) u ] = −∇p + μ ∇²u + f",
                    "notes": "Left side: convective acceleration. Right side: pressure gradient and viscosity.",
                },
                {
                    "layout": "figure_grid",
                    "title": "Certified Proof Metrics",
                    "metrics": [
                        {"value": "0.014–0.201", "label": "Smoothness Radius"},
                        {"value": "0", "label": "Sorry-Free"},
                    ],
                },
                {
                    "layout": "table",
                    "title": "Real-World Impact",
                    "table": [["Domain", "Benefit"], ["Aerodynamics", "Guaranteed smooth regime"]],
                },
                {
                    "layout": "references",
                    "title": "References",
                    "references": ["https://www.leanprover.org", "Clay Mathematics Institute"],
                },
                {"layout": "title", "title": "Questions?", "subtitle": "Thank you!"},
            ],
            ensure_ascii=False,
        )
        + "}"
    )
    out_pptx = tmp_path / "Navier_Deck.pptx"
    res = json.loads(
        handle_create_document(
            {
                "format": "pptx",
                "title": "Understanding 3D Navier–Stokes",
                "subtitle": "Fluid Flow & Lean 4",
                "output_path": str(out_pptx),
                "theme": "dark",
                "slides": slides_str_with_trailing_brace,
                "verify_citations_online": False,
            }
        )
    )
    assert res["success"] is True
    assert res["slides_created"] == 7  # Cover merged (not duplicated!) + 5 rich body slides + 1 closing banner
    assert res["figure_audit"]["all_figures_clean"] is True

    prs = Presentation(str(out_pptx))
    assert len(prs.slides) == 7
    for idx, sl in enumerate(prs.slides, 1):
        texts = " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame)
        assert f"Slide {idx}" not in texts

    # Verify WhatsApp `extract_local_files` extracts `[label](file:///...)` for native `send_document` attachment!
    md_msg = auto_linkify_local_paths(f"Here is your deck: {out_pptx}")
    wa_files, wa_clean = BasePlatformAdapter.extract_local_files(md_msg)
    assert len(wa_files) == 1 and Path(wa_files[0]).resolve() == out_pptx.resolve()
    assert "file://" not in wa_clean

    # Verify inspect_document_visuals rasterizes slides + contact_sheet.png and passes QA
    from plugins.energyir_compute.document_qa_critic import handle_inspect_document_visuals

    vis_qa = json.loads(handle_inspect_document_visuals({"path": str(out_pptx)}))
    assert vis_qa["success"] is True and vis_qa["zero_blank_slides"] is True
    assert Path(vis_qa["contact_sheet_png"]).is_file()


