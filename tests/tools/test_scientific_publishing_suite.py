"""End-to-end verification of Emmy v1.2.43 Scientific Publishing Suite, Offline RapidOCR Vision & Cover Art."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_ROOT / "plugins" / "energyir_compute"
for _p in (str(REPO_ROOT), str(PLUGIN_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def test_vector_figure_studio_all_modes(tmp_path: Path) -> None:
    from scientific_figure_studio import create_scientific_figure_files

    # 1. Line + CI
    res_line = create_scientific_figure_files(
        {
            "figure_type": "line_ci",
            "title": "Blackbody Spectral Radiance",
            "journal_style": "aps",
            "x_label": "Reduced Frequency $x = h\\nu / k_B T$",
            "y_label": "Dimensionless Radiance $I(x)$",
            "output_path": str(tmp_path / "planck_curve"),
            "series": [
                {
                    "x": [0.5, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0],
                    "expression": "x**3 / (exp(x) - 1)",
                    "y_err": [0.03, 0.04, 0.05, 0.05, 0.04, 0.02, 0.01],
                    "label": "Planck Quantum Law",
                }
            ],
            "thresholds": [{"axis": "x", "value": 2.821, "label": "Wien Peak"}],
        }
    )
    assert res_line["success"] is True
    for ext in ("png", "svg", "pdf"):
        assert Path(res_line["files"][ext]).is_file()
        assert Path(res_line["files"][ext]).stat().st_size > 1500
    assert res_line["visual_audit"]["ok"] is True

    # 2. Multi-panel (a)(b) combining scatter_fit + pareto_front
    res_mp = create_scientific_figure_files(
        {
            "figure_type": "multi_panel",
            "title": "Scaling & Pareto Trade-Off",
            "output_path": str(tmp_path / "multi_panel_fig"),
            "panels": [
                {
                    "figure_type": "scatter_fit",
                    "title": "Energy vs Batch Size",
                    "x": [1, 2, 4, 8, 16],
                    "y": [2.1, 3.9, 8.2, 15.8, 32.1],
                    "fit": "linear",
                },
                {
                    "figure_type": "pareto_front",
                    "title": "Latency vs Joules",
                    "points": [
                        {"x": 12.0, "y": 90.0, "label": "Cand-A"},
                        {"x": 25.0, "y": 40.0, "label": "Cand-B"},
                        {"x": 45.0, "y": 120.0, "label": "Dominated"},
                    ],
                },
            ],
        }
    )
    assert res_mp["success"] is True
    assert Path(res_mp["files"]["svg"]).is_file()

    # 3. Circuit schematic (Schemdraw) + Architecture Diagram + Phase Portrait
    res_circ = create_scientific_figure_files(
        {
            "figure_type": "circuit_schematic",
            "title": "Adiabatic Resonant Tank",
            "output_path": str(tmp_path / "rlc_tank"),
        }
    )
    assert res_circ["success"] is True
    assert Path(res_circ["files"]["svg"]).is_file()

    res_arch = create_scientific_figure_files(
        {
            "figure_type": "architecture_diagram",
            "title": "Triad Verification Pipeline",
            "output_path": str(tmp_path / "triad_arch"),
        }
    )
    assert res_arch["success"] is True
    assert Path(res_arch["files"]["png"]).is_file()

    res_phase = create_scientific_figure_files(
        {
            "figure_type": "phase_portrait",
            "title": "Damped Nonlinear Oscillator",
            "output_path": str(tmp_path / "oscillator_phase"),
            "dx_dt": "y",
            "dy_dt": "-sin(x) - 0.3*y",
            "initial_conditions": [[2.0, 0.0]],
        }
    )
    assert res_phase["success"] is True
    assert Path(res_phase["files"]["pdf"]).is_file()


def test_citation_verifier_flags_hallucinated_refs(tmp_path: Path) -> None:
    from citation_verifier import resolve_verified_bibliography

    bib_out = tmp_path / "refs.bib"
    res = resolve_verified_bibliography(
        [
            {"title": "Fabricated Quantum Gravity Miracle", "authors": ["J. Doe"], "year": "2099"},
        ],
        verify_online=False,
        output_bib_path=str(bib_out),
    )
    assert res["success"] is True
    assert res["unverified_count"] == 1
    assert res["entries"][0]["status"] == "unverified_warning"
    assert bib_out.is_file()
    assert "@article{" in bib_out.read_text(encoding="utf-8")


def test_scientific_paper_typst_and_arxiv_bundle(tmp_path: Path) -> None:
    from pypdf import PdfReader
    from scientific_figure_studio import create_scientific_figure_files
    from scientific_paper_compiler import compile_scientific_paper

    fig = create_scientific_figure_files(
        {
            "figure_type": "line_ci",
            "title": "Spectral Energy Decay",
            "output_path": str(tmp_path / "decay_fig"),
            "expression": "exp(-0.4*x)*cos(2*x)",
            "x_range": [0, 10],
        }
    )

    paper_res = compile_scientific_paper(
        {
            "title": "Adiabatic Wave Memory & Ultraviolet Regularization",
            "subtitle": "A Formally Verified Derivation",
            "template": "arxiv_two_column",
            "output_path": str(tmp_path / "wave_manuscript.pdf"),
            "authors": [{"name": "David Johnson", "affiliation": "EnergyIR Research"}],
            "abstract": "We establish ultraviolet finiteness and $O(1)$ wave memory bounds.",
            "keywords": ["Thermodynamic Computing", "Planck Law", "Lean 4"],
            "verification_badges": ["Lean 4.33.1 Verified", "PhysIR SI Units OK"],
            "verify_citations_online": False,
            "sections": [
                {
                    "heading": "Quantum Oscillator Partition Function",
                    "paragraphs": [
                        "Quantizing energy levels as $E_n = n \\hbar \\omega$ eliminates the classical equipartition divergence."
                    ],
                    "equations": [r"I(\nu, T) = \frac{2 h \nu^3}{c^2} \frac{1}{e^{h\nu / (k_B T)} - 1}"],
                    "theorems": [
                        {
                            "kind": "Theorem",
                            "title": "Ultraviolet Convergence",
                            "statement": "Total integrated energy density $u(T) = \\int_0^\\infty I(\\nu, T)\\,d\\nu$ is finite and scales as $T^4$.",
                            "proof": "Follows by substituting $x = h\\nu / (k_B T)$ and evaluating $\\int_0^\\infty x^3/(e^x - 1)\\,dx = \\pi^4 / 15$.",
                        }
                    ],
                    "table": [["Regime", "Scaling", "Status"], ["Rayleigh-Jeans", "$\\nu^2 T$", "Divergent"], ["Planck", "$\\nu^3 e^{-h\\nu/k_B T}$", "Convergent"]],
                    "figure_path": fig["files"]["svg"],
                    "figure_caption": "Damped wave envelope across dimensionless time.",
                }
            ],
            "references": [{"title": "On the Law of Distribution of Energy in the Normal Spectrum", "authors": ["Max Planck"], "year": "1901"}],
        }
    )

    assert paper_res["success"] is True
    pdf_p = Path(paper_res["pdf_path"])
    assert pdf_p.is_file() and pdf_p.read_bytes().startswith(b"%PDF-")
    reader = PdfReader(str(pdf_p))
    assert len(reader.pages) >= 1
    extracted = "\n".join(pg.extract_text() or "" for pg in reader.pages)
    assert "Ultraviolet" in extracted
    assert Path(paper_res["latex_path"]).is_file()
    assert Path(paper_res["bib_path"]).is_file()


def test_keynote_pptx_layouts_overflow_split_and_docx_html(tmp_path: Path) -> None:
    from office_artifact_tool import handle_create_document

    # 1. PPTX with KPI metrics, Equation Spotlight, Comparison, and an 11-bullet slide triggering auto-split
    raw_pptx = handle_create_document(
        {
            "format": "pptx",
            "title": "Frontier Physics Results",
            "subtitle": "Keynote Briefing",
            "theme": "oxford_navy",
            "output_path": str(tmp_path / "keynote_deck.pptx"),
            "verify_citations_online": False,
            "slides": [
                {
                    "layout": "kpi_metrics",
                    "title": "Measured Hardware Gains",
                    "verification_badge": "Lean 4 Verified",
                    "metrics": [
                        {"value": "195×", "label": "Energy Reduction", "delta": "vs FP16 Baseline"},
                        {"value": "0", "label": "Hallucinations", "delta": "100% Judge Gated"},
                        {"value": "15 ms", "label": "Typst Compile", "delta": "Offline Vector PDF"},
                    ],
                    "bullets": ["All measurements reproducible from included manifest."],
                },
                {
                    "layout": "equation_spotlight",
                    "title": "Stefan-Boltzmann Integral",
                    "equation": r"\int_0^\infty \frac{x^3}{e^x - 1}\,dx = \frac{\pi^4}{15}",
                    "bullets": ["Exact analytical identity closing the UV catastrophe."],
                },
                {
                    "layout": "comparison",
                    "title": "Classical vs Quantum Equipartition",
                    "left_title": "Rayleigh-Jeans (Classical)",
                    "left_bullets": ["Assigns $k_B T$ to every mode", "Diverges as $\\nu \\to \\infty$"],
                    "right_title": "Planck (Quantized)",
                    "right_bullets": ["Discrete quanta $h\\nu$", "Exponentially suppressed at high $\\nu$"],
                },
                {
                    "title": "Dense Experimental Checklist",
                    "bullets": [f"Experimental verification step #{i} confirming boundary stability across thermal sweeps." for i in range(1, 11)],
                },
            ],
            "references": [{"title": "Quantum Theory of Radiation", "authors": ["M. Planck"], "year": "1901"}],
        }
    )
    pptx_res = json.loads(raw_pptx)
    assert pptx_res["success"] is True
    assert Path(pptx_res["output_path"]).is_file()
    assert pptx_res["layout_audit"]["overflow_splits_applied"] >= 1
    assert pptx_res["layout_audit"]["wcag_aa_contrast_pass"] is True

    # 2. Word (.docx) with embedded rendered equation
    raw_docx = handle_create_document(
        {
            "format": "docx",
            "title": "Colleague Technical Memo",
            "output_path": str(tmp_path / "memo.docx"),
            "verify_citations_online": False,
            "sections": [
                {
                    "heading": "Governing Equation",
                    "paragraphs": ["The exact dispersion relation is embedded below:"],
                    "equation": r"\omega(k) = \sqrt{c^2 k^2 + \omega_p^2}",
                }
            ],
        }
    )
    docx_res = json.loads(raw_docx)
    assert docx_res["success"] is True
    assert docx_res["embedded_images"] >= 1

    # 3. Interactive HTML5 Deck
    raw_html = handle_create_document(
        {
            "format": "html",
            "title": "Interactive Research Deck",
            "output_path": str(tmp_path / "deck.html"),
            "slides": [
                {
                    "title": "Wave Dispersion",
                    "equation": r"E = \hbar \omega",
                    "bullets": ["Use arrow keys to navigate slides."],
                    "notes": "Remind audience about group velocity.",
                }
            ],
        }
    )
    html_res = json.loads(raw_html)
    assert html_res["success"] is True
    assert "ArrowRight" in Path(html_res["output_path"]).read_text(encoding="utf-8")


def test_reproducibility_pack_cover_art_and_rapidocr(tmp_path: Path) -> None:
    from local_vision_helper import _portable_ocr_fallback
    from plugins.image_gen.energyir_visual.provider import EnergyIRVisualImageGenProvider
    from reproducibility_pack import build_reproducibility_pack

    # 1. Offline 3D Scientific Cover Art
    prov = EnergyIRVisualImageGenProvider()
    art_res = prov.generate("3D quantum wave interference manifold cover art", aspect_ratio="landscape")
    assert art_res["success"] is True
    art_path = Path(art_res["image"])
    assert art_path.is_file() and art_path.stat().st_size > 10_000

    # 2. Reproducibility .zip Pack (PDF + PPTX + Executed .ipynb + CSV + SHA-256 Manifest)
    pack = build_reproducibility_pack(
        {
            "title": "Planck Regularization Study",
            "summary": "Complete colleague reproducibility bundle.",
            "output_path": str(tmp_path / "planck_pack.zip"),
            "verification_badges": ["Lean 4.33.1 Verified", "PhysIR SI Units OK"],
            "paper": {
                "abstract": "Short reproducible study.",
                "verify_citations_online": False,
                "sections": [{"heading": "Result", "paragraphs": ["Verified $\\pi^4 / 15$ integral."], "equations": [r"\pi^4 / 15 \approx 6.4939"]}],
            },
            "deck": {
                "slides": [{"title": "Summary", "bullets": ["Verified offline in 15 ms."]}],
                "verify_citations_online": False,
            },
            "notebook_cells": [
                {"type": "markdown", "source": "# Numerical Verification"},
                {"type": "code", "source": "import math\nval = (math.pi ** 4) / 15\nprint(f'INTEGRAL={val:.6f}')"},
            ],
            "datasets": [{"name": "spectrum.csv", "headers": ["x", "I_x"], "rows": [[1.0, 0.5819], [2.0, 1.252]]}],
            "include_files": [str(art_path)],
        }
    )
    assert pack["success"] is True
    zp = Path(pack["zip_path"])
    assert zp.is_file()
    with zipfile.ZipFile(zp, "r") as zf:
        names = zf.namelist()
        assert any(n.endswith("manuscript.pdf") for n in names)
        assert any(n.endswith("main.tex") for n in names)
        assert any(n.endswith("presentation.pptx") for n in names)
        assert any(n.endswith("reproducible_analysis.ipynb") for n in names)
        assert any(n.endswith("data/spectrum.csv") for n in names)
        assert any(n.endswith("VERIFICATION_MANIFEST.json") for n in names)

    # 3. Direct Cross-Platform RapidOCR ONNX CPU Test (Windows / Linux offline vision path)
    from PIL import Image, ImageDraw

    ocr_img = tmp_path / "ocr_banner.png"
    im = Image.new("RGB", (640, 140), color=(255, 255, 255))
    dr = ImageDraw.Draw(im)
    dr.text((30, 50), "EMMY OFFLINE VISION READY 2026", fill=(0, 0, 0))
    im.save(ocr_img)
    lines, engine_name = _portable_ocr_fallback(ocr_img)
    assert engine_name in {"rapidocr_onnxruntime_cpu", "tesseract_cli"}
    assert any("EMMY" in ln.upper() or "VISION" in ln.upper() for ln in lines)
