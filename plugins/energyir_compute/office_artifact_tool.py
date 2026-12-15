"""First-Class Keynote Presentation, Scientific Office, Spreadsheet, Typst PDF, Markdown & Interactive HTML Builder for Emmy.

Registers `create_document` so Emmy natively produces publication- and colleague-grade deliverables:
  - `.pptx`: Widescreen 16:9 Keynote/Academic Slide Decks with 8 specialized layouts (`title`, `two_column`,
    `equation_spotlight`, `figure_grid`, `kpi_metrics`, `table`, `comparison`, `references`), embedded 600-DPI
    rendered LaTeX equations, verification badges, speaker notes, citation footers, and automatic overflow splitting.
  - `.docx`: Microsoft Word Manuscripts with headings, paragraphs, bullets, booktabs tables, embedded figures,
    600-DPI rendered LaTeX equations, and verified bibliography.
  - `.xlsx`: Microsoft Excel Workbooks with multi-sheet tables, live `=SUM(...)` formulas, styled frozen headers & auto-width columns.
  - `.pdf` / `.tex` / `.typ`: Typeset scientific PDFs (automatically using `Typst` 15 ms two-column vector typesetting when
    equations, theorems, or references are present, or clean `ReportLab` layout for general business reports).
  - `.html`: Self-contained interactive widescreen HTML5 academic presentation / dashboard (arrow-key navigation,
    speaker-notes toggle `N`, overview grid `O`, print-to-PDF CSS, inline base64 figures & equations).
  - `.md`: Clean structured Markdown manuscripts.
"""

from __future__ import annotations

import base64
from html import escape as _html_escape
import json
import mimetypes
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional


def _default_artifacts_dir() -> Path:
    override = os.environ.get("EMMY_ARTIFACTS_DIR", "").strip()
    candidates = ([Path(override).expanduser()] if override else []) + [
        Path.home() / "Documents" / "Emmy_Artifacts",
        Path(os.environ.get("HERMES_HOME") or (Path.home() / ".emmy")) / "artifacts",
    ]
    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            if os.access(cand, os.W_OK):
                return cand.resolve()
        except OSError:
            continue
    fb = Path("/tmp/emmy_artifacts")
    fb.mkdir(parents=True, exist_ok=True)
    return fb


def _slugify(title: str, fallback: str = "emmy_artifact") -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", (title or "").strip()).strip("_").lower()
    return s[:64] or fallback


def _resolve_output_path(output_path: Optional[str], title: str, ext: str) -> Path:
    clean_ext = "." + ext.lstrip(".").lower()
    if output_path and str(output_path).strip():
        raw = str(output_path).strip()
        if raw.startswith("file://"):
            raw = raw[len("file://") :]
        p = Path(os.path.expanduser(raw))
        if not p.is_absolute():
            p = _default_artifacts_dir() / p
        if p.suffix.lower() != clean_ext:
            p = p.with_suffix(clean_ext)
    else:
        p = _default_artifacts_dir() / f"{_slugify(title)}{clean_ext}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def _resolve_existing_image(img_ref: Optional[str]) -> Optional[Path]:
    if not img_ref or not str(img_ref).strip():
        return None
    raw = str(img_ref).strip()
    if raw.startswith("file://"):
        raw = raw[len("file://") :]
    cand = Path(os.path.expanduser(raw))
    if cand.is_file():
        return cand.resolve()
    for folder in (
        Path.cwd(),
        _default_artifacts_dir(),
        _default_artifacts_dir() / "figures",
        Path.home() / "Desktop",
        Path.home() / "Downloads",
        Path.home() / "Documents",
    ):
        alt = folder / raw
        try:
            if alt.is_file():
                return alt.resolve()
        except OSError:
            continue
    return None


def _render_slide_equation_png(eq_latex: str, cache_dir: Path, idx: int, theme_key: str) -> Optional[Path]:
    try:
        from scientific_figure_studio import render_equation_to_images

        cache_dir.mkdir(parents=True, exist_ok=True)
        stem = cache_dir / f"eq_render_{idx}"
        res = render_equation_to_images(eq_latex, stem, theme=theme_key, fontsize=22, dpi=600)
        p = Path(res["png"])
        return p if p.is_file() else None
    except Exception:
        return None


def _fit_picture(slide: Any, img_p: Path, box_left: float, box_top: float, box_w: float, box_h: float) -> bool:
    from PIL import Image  # type: ignore
    from pptx.util import Inches  # type: ignore

    try:
        # PowerPoint prefers PNG/JPG over SVG; if an .svg was passed and sibling .png exists, use the 600-DPI .png
        target = img_p
        if target.suffix.lower() == ".svg" and target.with_suffix(".png").is_file():
            target = target.with_suffix(".png")
        with Image.open(target) as im:
            iw, ih = im.size
        scale = min(box_w / max(iw, 1), box_h / max(ih, 1))
        disp_w = iw * scale
        disp_h = ih * scale
        lx = box_left + (box_w - disp_w) / 2.0
        ty = box_top + (box_h - disp_h) / 2.0
        slide.shapes.add_picture(str(target), Inches(lx), Inches(ty), width=Inches(disp_w), height=Inches(disp_h))
        return True
    except Exception:
        return False


def _build_pptx(
    out_path: Path,
    title: str,
    subtitle: str,
    slides: List[Dict[str, Any]],
    theme: str,
    references: Optional[List[Any]] = None,
    verify_citations_online: bool = True,
) -> Dict[str, Any]:
    from pptx import Presentation  # type: ignore
    from pptx.dml.color import RGBColor  # type: ignore
    from pptx.enum.shapes import MSO_SHAPE  # type: ignore
    from pptx.enum.text import PP_ALIGN  # type: ignore
    from pptx.util import Inches, Pt  # type: ignore

    from citation_verifier import resolve_verified_bibliography
    from visual_layout_auditor import audit_and_normalize_slides, audit_embedded_figures, resolve_theme

    t_key, pal = resolve_theme(theme)
    working_slides = [dict(s) for s in slides]
    bib_entries: List[Dict[str, Any]] = []
    if references:
        bib_res = resolve_verified_bibliography(references, verify_online=verify_citations_online)
        bib_entries = bib_res["entries"]
        if bib_entries and not any(str(s.get("layout") or "").lower() == "references" for s in working_slides):
            working_slides.append(
                {
                    "layout": "references",
                    "title": "References & Verified Sources",
                    "bullets": [e["formatted"] for e in bib_entries[:10]],
                }
            )

    norm_slides, layout_audit = audit_and_normalize_slides(working_slides, theme_name=t_key)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    bg_rgb = RGBColor(*pal["bg"])
    card_rgb = RGBColor(*pal["card"])
    stroke_rgb = RGBColor(*pal["stroke"])
    fg_rgb = RGBColor(*pal["fg"])
    sub_rgb = RGBColor(*pal["sub"])
    accent_rgb = RGBColor(*pal["accent"])
    badge_bg_rgb = RGBColor(*pal["badge_bg"])
    badge_fg_rgb = RGBColor(*pal["badge_fg"])

    total_slides = 1 + len(norm_slides)
    eq_cache_dir = out_path.parent / ".emmy_eq_cache" / out_path.stem

    def _paint_chrome(slide: Any, slide_num: int, citation_note: str = "") -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_rgb
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.09))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_rgb
        bar.line.fill.background()

        if slide_num > 1:
            ft = slide.shapes.add_textbox(Inches(0.75), Inches(7.02), Inches(11.83), Inches(0.35))
            tff = ft.text_frame
            pf = tff.paragraphs[0]
            left_txt = citation_note.strip() if citation_note else (title[:68] if title else "Emmy Scientific Presentation")
            pf.text = f"{left_txt}    ·    {slide_num} / {total_slides}"
            pf.font.size = Pt(10)
            pf.font.color.rgb = sub_rgb
            pf.alignment = PP_ALIGN.RIGHT

    # 1. Hero Title Slide
    s0 = prs.slides.add_slide(blank_layout)
    _paint_chrome(s0, 1)
    side_pill = s0.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.85), Inches(2.05), Inches(0.12), Inches(2.9))
    side_pill.fill.solid()
    side_pill.fill.fore_color.rgb = accent_rgb
    side_pill.line.fill.background()

    tb0 = s0.shapes.add_textbox(Inches(1.18), Inches(2.0), Inches(11.1), Inches(3.6))
    tf0 = tb0.text_frame
    tf0.word_wrap = True
    p0 = tf0.paragraphs[0]
    p0.text = title or "Scientific Presentation"
    p0.font.size = Pt(40)
    p0.font.bold = True
    p0.font.color.rgb = fg_rgb
    if subtitle:
        ps = tf0.add_paragraph()
        ps.text = subtitle
        ps.space_before = Pt(16)
        ps.font.size = Pt(19)
        ps.font.color.rgb = sub_rgb

    embedded_images = 0
    audited_paths: List[Path] = []
    layouts_used: List[str] = ["title"]

    # 2. Rich Content Slides
    for idx, sc in enumerate(norm_slides, start=1):
        sl = prs.slides.add_slide(blank_layout)
        cit_footer = str(sc.get("citation") or sc.get("footer") or "").strip()
        _paint_chrome(sl, idx + 1, citation_note=cit_footer)

        stitle = str(sc.get("title") or f"Slide {idx}").strip()
        ssub = str(sc.get("subtitle") or sc.get("kicker") or "").strip()
        badge = str(sc.get("verification_badge") or sc.get("badge") or "").strip()
        eq_latex = str(sc.get("equation") or sc.get("latex") or "").strip()
        bullets = [str(b).strip() for b in (sc.get("bullets") or []) if str(b).strip()]
        body_txt = str(sc.get("body") or sc.get("content") or "").strip()
        if body_txt and not bullets:
            bullets = [ln.strip("•-* \t") for ln in body_txt.splitlines() if ln.strip()]

        img_p = _resolve_existing_image(sc.get("image_path") or sc.get("figure_path") or sc.get("image"))
        multi_imgs = [
            p
            for p in (_resolve_existing_image(r) for r in (sc.get("images") or sc.get("figures") or []))
            if p is not None
        ]
        tbl_data = sc.get("table") if isinstance(sc.get("table"), list) else None
        metrics = sc.get("metrics") if isinstance(sc.get("metrics"), list) else None

        # Auto-infer best layout when caller omits `layout`
        raw_layout = str(sc.get("layout") or "").strip().lower()
        if not raw_layout:
            if metrics:
                raw_layout = "kpi_metrics"
            elif len(multi_imgs) >= 2:
                raw_layout = "figure_grid"
            elif eq_latex and not img_p and len(bullets) <= 3:
                raw_layout = "equation_spotlight"
            elif sc.get("left_bullets") or sc.get("right_bullets"):
                raw_layout = "comparison"
            elif tbl_data and not bullets and not img_p:
                raw_layout = "table"
            else:
                raw_layout = "two_column"
        layouts_used.append(raw_layout)

        # Slide Header + Optional Formal Verification Pill
        th = sl.shapes.add_textbox(Inches(0.75), Inches(0.38), Inches(9.5 if badge else 11.8), Inches(1.02))
        tfh = th.text_frame
        tfh.word_wrap = True
        ph = tfh.paragraphs[0]
        ph.text = stitle
        ph.font.size = Pt(27)
        ph.font.bold = True
        ph.font.color.rgb = fg_rgb
        if ssub:
            psh = tfh.add_paragraph()
            psh.text = ssub
            psh.font.size = Pt(14)
            psh.font.color.rgb = accent_rgb

        if badge:
            b_shape = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.35), Inches(0.45), Inches(2.25), Inches(0.42))
            b_shape.fill.solid()
            b_shape.fill.fore_color.rgb = badge_bg_rgb
            b_shape.line.color.rgb = accent_rgb
            bp = b_shape.text_frame.paragraphs[0]
            bp.text = f"✓ {badge}"
            bp.font.size = Pt(10.5)
            bp.font.bold = True
            bp.font.color.rgb = badge_fg_rgb
            bp.alignment = PP_ALIGN.CENTER

        # Render equation PNG if slide specifies `equation` / `latex`
        eq_img: Optional[Path] = None
        if eq_latex:
            eq_img = _render_slide_equation_png(eq_latex, eq_cache_dir, idx, t_key)
            if eq_img is not None:
                audited_paths.append(eq_img)

        if raw_layout == "kpi_metrics" and metrics:
            n_m = min(len(metrics), 4)
            gap = 0.28
            card_w = (11.83 - gap * (n_m - 1)) / max(1, n_m)
            for m_i, m_item in enumerate(metrics[:n_m]):
                cx = 0.75 + m_i * (card_w + gap)
                c_box = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(1.65), Inches(card_w), Inches(2.35))
                c_box.fill.solid()
                c_box.fill.fore_color.rgb = card_rgb
                c_box.line.color.rgb = stroke_rgb
                ctf = c_box.text_frame
                ctf.word_wrap = True
                p_val = ctf.paragraphs[0]
                p_val.text = str(m_item.get("value") or "—")
                p_val.font.size = Pt(34)
                p_val.font.bold = True
                p_val.font.color.rgb = accent_rgb
                p_val.alignment = PP_ALIGN.CENTER

                p_lbl = ctf.add_paragraph()
                p_lbl.text = str(m_item.get("label") or "")
                p_lbl.space_before = Pt(8)
                p_lbl.font.size = Pt(13.5)
                p_lbl.font.bold = True
                p_lbl.font.color.rgb = fg_rgb
                p_lbl.alignment = PP_ALIGN.CENTER

                if m_item.get("delta"):
                    p_d = ctf.add_paragraph()
                    p_d.text = str(m_item["delta"])
                    p_d.space_before = Pt(4)
                    p_d.font.size = Pt(11.5)
                    p_d.font.color.rgb = sub_rgb
                    p_d.alignment = PP_ALIGN.CENTER

            if bullets:
                tb = sl.shapes.add_textbox(Inches(0.75), Inches(4.30), Inches(11.8), Inches(2.5))
                tfb = tb.text_frame
                tfb.word_wrap = True
                for b_i, b_txt in enumerate(bullets):
                    pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                    pb.text = f"•  {b_txt}"
                    pb.space_after = Pt(8)
                    pb.font.size = Pt(16)
                    pb.font.color.rgb = fg_rgb

        elif raw_layout == "equation_spotlight" and eq_img is not None:
            card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.05), Inches(1.60), Inches(11.23), Inches(2.35))
            card.fill.solid()
            card.fill.fore_color.rgb = card_rgb
            card.line.color.rgb = accent_rgb
            if _fit_picture(sl, eq_img, 1.45, 1.80, 10.43, 1.95):
                embedded_images += 1
            if bullets:
                tb = sl.shapes.add_textbox(Inches(1.05), Inches(4.20), Inches(11.23), Inches(2.6))
                tfb = tb.text_frame
                tfb.word_wrap = True
                for b_i, b_txt in enumerate(bullets):
                    pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                    pb.text = f"•  {b_txt}"
                    pb.space_after = Pt(10)
                    pb.font.size = Pt(16.5)
                    pb.font.color.rgb = fg_rgb

        elif raw_layout == "figure_grid" and len(multi_imgs) >= 2:
            imgs = multi_imgs[:4]
            if len(imgs) == 2:
                boxes = [(0.75, 1.60, 5.75, 5.05), (6.83, 1.60, 5.75, 5.05)]
            else:
                boxes = [
                    (0.75, 1.55, 5.75, 2.50),
                    (6.83, 1.55, 5.75, 2.50),
                    (0.75, 4.25, 5.75, 2.50),
                    (6.83, 4.25, 5.75, 2.50),
                ]
            captions = list(sc.get("captions") or [])
            for g_i, g_img in enumerate(imgs):
                bx, by, bw, bh = boxes[g_i]
                audited_paths.append(g_img)
                if _fit_picture(sl, g_img, bx, by, bw, bh - 0.32):
                    embedded_images += 1
                cap_lbl = f"({chr(ord('a') + g_i)}) " + (str(captions[g_i]) if g_i < len(captions) else g_img.stem)
                ctb = sl.shapes.add_textbox(Inches(bx), Inches(by + bh - 0.30), Inches(bw), Inches(0.30))
                cp = ctb.text_frame.paragraphs[0]
                cp.text = cap_lbl
                cp.font.size = Pt(11)
                cp.font.color.rgb = sub_rgb
                cp.alignment = PP_ALIGN.CENTER

        elif raw_layout == "comparison":
            l_title = str(sc.get("left_title") or "Baseline").strip()
            r_title = str(sc.get("right_title") or "Proposed Method").strip()
            l_bullets = [str(b).strip() for b in (sc.get("left_bullets") or bullets[: len(bullets) // 2])]
            r_bullets = [str(b).strip() for b in (sc.get("right_bullets") or bullets[len(bullets) // 2 :])]
            for col_i, (c_title, c_list, is_prop) in enumerate(((l_title, l_bullets, False), (r_title, r_bullets, True))):
                cx = 0.75 + col_i * 6.08
                c_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(1.60), Inches(5.75), Inches(5.15))
                c_card.fill.solid()
                c_card.fill.fore_color.rgb = card_rgb
                c_card.line.color.rgb = accent_rgb if is_prop else stroke_rgb

                ctb = sl.shapes.add_textbox(Inches(cx + 0.25), Inches(1.80), Inches(5.25), Inches(4.75))
                ctf = ctb.text_frame
                ctf.word_wrap = True
                ph_c = ctf.paragraphs[0]
                ph_c.text = c_title
                ph_c.font.size = Pt(20)
                ph_c.font.bold = True
                ph_c.font.color.rgb = accent_rgb if is_prop else fg_rgb
                ph_c.space_after = Pt(12)
                for b_txt in c_list[:6]:
                    pb = ctf.add_paragraph()
                    pb.text = f"•  {b_txt}"
                    pb.space_after = Pt(10)
                    pb.font.size = Pt(15.5)
                    pb.font.color.rgb = fg_rgb

        else:
            # Standard / Two-Column / Table / References layout
            right_visual = img_p or eq_img
            has_text = bool(bullets or tbl_data)
            text_width = Inches(5.95) if (right_visual and has_text) else Inches(11.8)

            if bullets:
                is_refs = raw_layout == "references"
                tb = sl.shapes.add_textbox(Inches(0.75), Inches(1.55), text_width, Inches(5.25))
                tfb = tb.text_frame
                tfb.word_wrap = True
                for b_i, b_txt in enumerate(bullets):
                    pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                    pb.text = f"[{b_i + 1}]  {b_txt}" if is_refs else f"•  {b_txt}"
                    pb.space_after = Pt(8 if is_refs else 12)
                    pb.font.size = Pt(12.5 if is_refs else (17.5 if len(bullets) <= 5 else 15))
                    pb.font.color.rgb = sub_rgb if is_refs else fg_rgb

            if tbl_data and len(tbl_data) >= 1 and isinstance(tbl_data[0], list) and len(tbl_data[0]) >= 1:
                n_r = min(len(tbl_data), 12)
                n_c = max(len(r) for r in tbl_data[:n_r] if isinstance(r, list))
                top_y = Inches(4.05) if bullets else Inches(1.65)
                t_shape = sl.shapes.add_table(n_r, n_c, Inches(0.75), top_y, text_width, Inches(min(0.42 * n_r, 4.9)))
                table = t_shape.table
                for r_i in range(n_r):
                    row_vals = tbl_data[r_i] if isinstance(tbl_data[r_i], list) else [tbl_data[r_i]]
                    for c_i in range(n_c):
                        cell = table.cell(r_i, c_i)
                        val = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                        cell.text = val
                        for p_cell in cell.text_frame.paragraphs:
                            p_cell.font.size = Pt(13)
                            p_cell.font.bold = r_i == 0

            if right_visual is not None:
                audited_paths.append(right_visual)
                box_l = 7.00 if has_text else 1.05
                box_w = 5.65 if has_text else 11.23
                if img_p is not None and eq_img is not None:
                    # Stack equation card above figure on the right column!
                    if _fit_picture(sl, eq_img, box_l, 1.55, box_w, 1.35):
                        embedded_images += 1
                    if _fit_picture(sl, img_p, box_l, 3.05, box_w, 3.70):
                        embedded_images += 1
                else:
                    if _fit_picture(sl, right_visual, box_l, 1.60, box_w, 5.10):
                        embedded_images += 1

        notes_txt = str(sc.get("notes") or "").strip()
        if notes_txt:
            sl.notes_slide.notes_text_frame.text = notes_txt

    prs.save(str(out_path))
    fig_audit = audit_embedded_figures(audited_paths)
    return {
        "slides_created": total_slides,
        "embedded_images": embedded_images,
        "layouts_used": layouts_used,
        "verified_references_added": len(bib_entries),
        "layout_audit": layout_audit,
        "figure_audit": fig_audit,
    }


def _build_docx(
    out_path: Path,
    title: str,
    subtitle: str,
    sections: List[Dict[str, Any]],
    references: Optional[List[Any]] = None,
    verify_citations_online: bool = True,
) -> Dict[str, Any]:
    from docx import Document  # type: ignore
    from docx.shared import Inches  # type: ignore

    from citation_verifier import resolve_verified_bibliography

    doc = Document()
    if title:
        doc.add_heading(title, level=0)
    if subtitle:
        p_sub = doc.add_paragraph(subtitle)
        if p_sub.runs:
            p_sub.runs[0].italic = True

    eq_cache_dir = out_path.parent / ".emmy_eq_cache" / out_path.stem
    embedded_images = 0
    eq_idx = 0

    for sec in sections:
        heading = str(sec.get("heading") or sec.get("title") or "").strip()
        lvl = max(1, min(4, int(sec.get("level") or 1)))
        if heading:
            doc.add_heading(heading, level=lvl)

        body = str(sec.get("body") or sec.get("content") or "").strip()
        paragraphs = list(sec.get("paragraphs") or ([] if not body else [p for p in body.split("\n\n") if p.strip()]))
        for para in paragraphs:
            if str(para).strip():
                doc.add_paragraph(str(para).strip())

        for b in sec.get("bullets") or []:
            if str(b).strip():
                doc.add_paragraph(str(b).strip(), style="List Bullet")

        eq_list = list(sec.get("equations") or [])
        if sec.get("equation") or sec.get("latex"):
            eq_list.insert(0, sec.get("equation") or sec.get("latex"))
        for eq_raw in eq_list:
            eq_idx += 1
            eq_png = _render_slide_equation_png(str(eq_raw), eq_cache_dir, eq_idx, "light")
            if eq_png is not None:
                try:
                    doc.add_picture(str(eq_png), width=Inches(4.2))
                    embedded_images += 1
                except Exception:
                    doc.add_paragraph(str(eq_raw))

        tbl = sec.get("table")
        if isinstance(tbl, list) and tbl and isinstance(tbl[0], list) and tbl[0]:
            n_c = max(len(r) for r in tbl if isinstance(r, list))
            dt = doc.add_table(rows=len(tbl), cols=n_c)
            dt.style = "Table Grid"
            for r_i, row in enumerate(tbl):
                if not isinstance(row, list):
                    continue
                for c_i, val in enumerate(row[:n_c]):
                    cell = dt.cell(r_i, c_i)
                    cell.text = str(val)
                    if r_i == 0 and cell.paragraphs and cell.paragraphs[0].runs:
                        cell.paragraphs[0].runs[0].bold = True

        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("figure_path") or sec.get("image"))
        if img_p is not None:
            target = img_p.with_suffix(".png") if img_p.suffix.lower() == ".svg" and img_p.with_suffix(".png").is_file() else img_p
            try:
                doc.add_picture(str(target), width=Inches(5.8))
                embedded_images += 1
            except Exception:
                pass

    bib_cnt = 0
    if references:
        bib_res = resolve_verified_bibliography(references, verify_online=verify_citations_online)
        if bib_res["entries"]:
            doc.add_heading("References", level=1)
            for b_e in bib_res["entries"]:
                doc.add_paragraph(f"[{b_e['index']}] {b_e['formatted']}")
            bib_cnt = len(bib_res["entries"])

    doc.save(str(out_path))
    return {"sections_created": len(sections), "embedded_images": embedded_images, "verified_references": bib_cnt}


def _coerce_excel_value(val: Any) -> Any:
    if isinstance(val, (int, float, bool)) or val is None:
        return val
    s = str(val)
    if s.startswith("="):
        return s
    if re.fullmatch(r"-?\d+", s.strip()):
        try:
            return int(s.strip())
        except Exception:
            return s
    if re.fullmatch(r"-?\d+\.\d+", s.strip()):
        try:
            return float(s.strip())
        except Exception:
            return s
    return s


def _build_xlsx(out_path: Path, title: str, sheets: List[Dict[str, Any]]) -> Dict[str, Any]:
    import openpyxl  # type: ignore
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore
    from openpyxl.utils import get_column_letter  # type: ignore

    wb = openpyxl.Workbook()
    default_ws = wb.active
    eff_sheets = sheets or [{"name": (title or "Sheet1")[:31], "headers": ["Item", "Value"], "rows": []}]

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    total_rows = 0
    for idx, sh in enumerate(eff_sheets):
        ws = default_ws if idx == 0 else wb.create_sheet()
        raw_name = re.sub(r"[:\\/?*\[\]]", "_", str(sh.get("name") or sh.get("title") or f"Sheet{idx + 1}")).strip()
        ws.title = (raw_name or f"Sheet{idx + 1}")[:31]

        headers = list(sh.get("headers") or [])
        rows = list(sh.get("rows") or [])
        if headers:
            ws.append([str(h) for h in headers])
            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=1, column=col_idx)
                c.fill = header_fill
                c.font = header_font
                c.alignment = Alignment(horizontal="center", vertical="center")
            ws.freeze_panes = "A2"

        for r in rows:
            if isinstance(r, list):
                ws.append([_coerce_excel_value(v) for v in r])
                total_rows += 1

        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max((len(str(cell.value or "")) for cell in col), default=10)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 48)

    wb.save(str(out_path))
    return {"sheets_created": len(eff_sheets), "rows_written": total_rows}


def _build_pdf(
    out_path: Path,
    title: str,
    subtitle: str,
    sections: List[Dict[str, Any]],
    raw_args: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Use Typst scientific typesetting automatically when equations, theorems, templates, or references exist."""
    raw_args = raw_args or {}
    needs_scientific_typesetter = bool(
        raw_args.get("template")
        or raw_args.get("abstract")
        or raw_args.get("references")
        or raw_args.get("verification_badges")
        or any(
            sec.get("equation") or sec.get("equations") or sec.get("latex") or sec.get("theorems")
            for sec in sections
        )
    )
    if needs_scientific_typesetter:
        try:
            from scientific_paper_compiler import compile_scientific_paper

            paper_args = {
                **raw_args,
                "title": title,
                "subtitle": subtitle,
                "output_path": str(out_path),
                "sections": sections,
            }
            return compile_scientific_paper(paper_args)
        except Exception:
            pass

    from PIL import Image as PILImage  # type: ignore
    from reportlab.lib import colors  # type: ignore
    from reportlab.lib.pagesizes import LETTER  # type: ignore
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore
    from reportlab.lib.units import inch  # type: ignore
    from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # type: ignore

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=title or "Emmy Report",
    )
    styles = getSampleStyleSheet()
    sub_style = ParagraphStyle("EmmySub", parent=styles["Normal"], fontSize=12, textColor=colors.HexColor("#475569"), spaceAfter=16)

    story: List[Any] = []
    if title:
        story.append(Paragraph(_html_escape(title), styles["Title"]))
    if subtitle:
        story.append(Paragraph(_html_escape(subtitle), sub_style))

    embedded_images = 0
    for sec in sections:
        h = str(sec.get("heading") or sec.get("title") or "").strip()
        if h:
            story.append(Paragraph(_html_escape(h), styles["Heading2"]))
        body = str(sec.get("body") or sec.get("content") or "").strip()
        paragraphs = list(sec.get("paragraphs") or ([] if not body else [p for p in body.split("\n\n") if p.strip()]))
        for p in paragraphs:
            if str(p).strip():
                story.append(Paragraph(_html_escape(str(p).strip()), styles["BodyText"]))
                story.append(Spacer(1, 8))
        for b in sec.get("bullets") or []:
            if str(b).strip():
                story.append(Paragraph(f"• {_html_escape(str(b).strip())}", styles["BodyText"]))
                story.append(Spacer(1, 4))
        tbl = sec.get("table")
        if isinstance(tbl, list) and tbl and isinstance(tbl[0], list):
            rt = Table([[str(c) for c in row] for row in tbl if isinstance(row, list)])
            rt.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(Spacer(1, 6))
            story.append(rt)
            story.append(Spacer(1, 10))
        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("figure_path") or sec.get("image"))
        if img_p is not None:
            target = img_p.with_suffix(".png") if img_p.suffix.lower() == ".svg" and img_p.with_suffix(".png").is_file() else img_p
            try:
                with PILImage.open(target) as im:
                    iw, ih = im.size
                max_w = 6.4 * inch
                max_h = 4.2 * inch
                sc = min(max_w / max(iw, 1), max_h / max(ih, 1))
                story.append(Spacer(1, 6))
                story.append(RLImage(str(target), width=iw * sc, height=ih * sc))
                story.append(Spacer(1, 10))
                embedded_images += 1
            except Exception:
                pass

    if not story:
        story.append(Paragraph(_html_escape(title or "Emmy Document"), styles["BodyText"]))
    doc.build(story)
    return {"sections_created": len(sections), "embedded_images": embedded_images}


def _img_to_data_uri(img_p: Path) -> Optional[str]:
    try:
        mime, _ = mimetypes.guess_type(str(img_p))
        mime = mime or ("image/svg+xml" if img_p.suffix.lower() == ".svg" else "image/png")
        b64 = base64.b64encode(img_p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception:
        return None


def _build_html_artifact(
    out_path: Path,
    title: str,
    subtitle: str,
    items: List[Dict[str, Any]],
    raw_html: Optional[str],
    theme: str,
) -> Dict[str, Any]:
    if raw_html and raw_html.strip():
        out_path.write_text(raw_html, encoding="utf-8")
        return {"custom_html": True}

    from visual_layout_auditor import audit_and_normalize_slides, resolve_theme

    t_key, pal = resolve_theme(theme)
    norm_items, layout_audit = audit_and_normalize_slides(items, theme_name=t_key)

    def _css_rgb(rgb: tuple[int, int, int]) -> str:
        return f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"

    bg = _css_rgb(pal["bg"])
    card = _css_rgb(pal["card"])
    fg = _css_rgb(pal["fg"])
    sub = _css_rgb(pal["sub"])
    accent = _css_rgb(pal["accent"])
    border = _css_rgb(pal["stroke"])

    eq_cache_dir = out_path.parent / ".emmy_eq_cache" / out_path.stem
    cards_html: List[str] = []
    embedded = 0

    for idx, sec in enumerate(norm_items, start=1):
        st = _html_escape(str(sec.get("title") or sec.get("heading") or f"Slide {idx}"))
        ss = _html_escape(str(sec.get("subtitle") or ""))
        badge = _html_escape(str(sec.get("verification_badge") or sec.get("badge") or ""))
        body = str(sec.get("body") or sec.get("content") or "").strip()
        paras = [str(p).strip() for p in (sec.get("paragraphs") or ([] if not body else [body])) if str(p).strip()]
        bullets = [str(b).strip() for b in (sec.get("bullets") or []) if str(b).strip()]
        metrics = sec.get("metrics") if isinstance(sec.get("metrics"), list) else []
        notes = _html_escape(str(sec.get("notes") or ""))

        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("figure_path") or sec.get("image"))
        eq_latex = str(sec.get("equation") or sec.get("latex") or "").strip()
        eq_uri: Optional[str] = None
        if eq_latex:
            eq_png = _render_slide_equation_png(eq_latex, eq_cache_dir, idx, t_key)
            if eq_png is not None:
                eq_uri = _img_to_data_uri(eq_png)
                embedded += 1

        inner: List[str] = [
            '<div class="slide-hdr">',
            f"<div><h2>{st}</h2>" + (f'<div class="sub">{ss}</div>' if ss else "") + "</div>",
            (f'<span class="v-badge">✓ {badge}</span>' if badge else ""),
            "</div>",
        ]

        if metrics:
            m_cards = "".join(
                f'<div class="kpi"><div class="kpi-val">{_html_escape(str(m.get("value") or ""))}</div>'
                f'<div class="kpi-lbl">{_html_escape(str(m.get("label") or ""))}</div>'
                + (f'<div class="kpi-delta">{_html_escape(str(m["delta"]))}</div>' if m.get("delta") else "")
                + "</div>"
                for m in metrics[:4]
            )
            inner.append(f'<div class="kpi-grid">{m_cards}</div>')

        if eq_uri:
            inner.append(f'<div class="eq-box"><img src="{eq_uri}" alt="Equation" /></div>')

        col_left: List[str] = []
        for p in paras:
            col_left.append(f"<p>{_html_escape(p)}</p>")
        if bullets:
            lis = "".join(f"<li>{_html_escape(b)}</li>" for b in bullets)
            col_left.append(f"<ul>{lis}</ul>")

        tbl = sec.get("table")
        if isinstance(tbl, list) and tbl and isinstance(tbl[0], list):
            rows_h: List[str] = []
            for r_i, row in enumerate(tbl):
                if not isinstance(row, list):
                    continue
                tag = "th" if r_i == 0 else "td"
                rows_h.append("<tr>" + "".join(f"<{tag}>{_html_escape(str(c))}</{tag}>" for c in row) + "</tr>")
            col_left.append(f"<table>{''.join(rows_h)}</table>")

        img_html = ""
        if img_p is not None:
            svg_pref = img_p.with_suffix(".svg") if img_p.with_suffix(".svg").is_file() else img_p
            uri = _img_to_data_uri(svg_pref)
            if uri:
                img_html = f'<div class="fig-col"><img src="{uri}" alt="{st}" /></div>'
                embedded += 1

        if img_html and col_left:
            inner.append(f'<div class="two-col"><div>{"".join(col_left)}</div>{img_html}</div>')
        else:
            inner.extend(col_left)
            if img_html:
                inner.append(img_html)

        if notes:
            inner.append(f'<aside class="notes"><strong>Speaker Notes:</strong> {notes}</aside>')

        cards_html.append(f'<section class="card" id="slide-{idx}">\n' + "\n".join(inner) + "\n</section>")

    doc_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_html_escape(title)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: {bg}; color: {fg}; line-height: 1.6; }}
  header {{ max-width: 1120px; margin: 0 auto; padding: 40px 24px 16px; display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }}
  h1 {{ font-size: 2.3rem; margin: 0 0 6px; letter-spacing: -0.02em; }}
  .hero-sub {{ color: {sub}; font-size: 1.08rem; margin: 0; }}
  .toolbar {{ display: flex; gap: 8px; }}
  button {{ background: {card}; color: {fg}; border: 1px solid {border}; padding: 8px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; }}
  button:hover {{ border-color: {accent}; }}
  main {{ max-width: 1120px; margin: 0 auto; padding: 12px 24px 72px; display: flex; flex-direction: column; gap: 26px; }}
  .card {{ background: {card}; border: 1px solid {border}; border-top: 4px solid {accent}; border-radius: 16px; padding: 28px 34px; box-shadow: 0 10px 30px rgba(0,0,0,0.12); }}
  .slide-hdr {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }}
  .card h2 {{ margin: 0 0 4px; font-size: 1.55rem; }}
  .card .sub {{ color: {accent}; font-weight: 600; font-size: 0.95rem; }}
  .v-badge {{ background: rgba(16, 185, 129, 0.16); color: #10B981; border: 1px solid #10B981; border-radius: 999px; padding: 4px 12px; font-size: 0.78rem; font-weight: 700; white-space: nowrap; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin: 16px 0; }}
  .kpi {{ border: 1px solid {border}; border-radius: 12px; padding: 16px; text-align: center; }}
  .kpi-val {{ font-size: 2.0rem; font-weight: 800; color: {accent}; }}
  .kpi-lbl {{ font-size: 0.92rem; font-weight: 600; margin-top: 4px; }}
  .kpi-delta {{ font-size: 0.8rem; color: {sub}; margin-top: 2px; }}
  .eq-box {{ text-align: center; margin: 16px 0; padding: 14px; border-radius: 12px; border: 1px solid {border}; }}
  .eq-box img {{ max-height: 92px; max-width: 100%; }}
  .two-col {{ display: grid; grid-template-columns: 1.1fr 1fr; gap: 24px; align-items: center; }}
  @media (max-width: 820px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  ul {{ padding-left: 22px; }}
  li {{ margin-bottom: 8px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 14px 0; }}
  th, td {{ border: 1px solid {border}; padding: 10px 12px; text-align: left; }}
  th {{ background: rgba(56, 189, 248, 0.14); }}
  .fig-col img {{ max-width: 100%; border-radius: 10px; border: 1px solid {border}; display: block; margin: 0 auto; }}
  .notes {{ display: none; margin-top: 16px; padding: 12px 14px; border-left: 3px solid {accent}; color: {sub}; font-size: 0.88rem; }}
  body.show-notes .notes {{ display: block; }}
  body.deck-mode main {{ height: calc(100vh - 130px); justify-content: center; }}
  body.deck-mode .card {{ display: none; }}
  body.deck-mode .card.active {{ display: block; }}
  @media print {{ .toolbar {{ display: none; }} .card {{ break-inside: avoid; page-break-after: always; box-shadow: none; }} }}
</style>
</head>
<body>
<header>
  <div>
    <h1>{_html_escape(title)}</h1>
    {f'<p class="hero-sub">{_html_escape(subtitle)}</p>' if subtitle else ''}
  </div>
  <div class="toolbar">
    <button onclick="toggleDeck()" id="modeBtn">Slide Mode (← / →)</button>
    <button onclick="document.body.classList.toggle('show-notes')">Notes (N)</button>
    <button onclick="prevSlide()">← Prev</button>
    <button onclick="nextSlide()">Next →</button>
  </div>
</header>
<main>
{"".join(cards_html)}
</main>
<script>
  let cur = 0;
  const slides = Array.from(document.querySelectorAll('.card'));
  function show(i) {{
    if (!slides.length) return;
    cur = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach((s, idx) => s.classList.toggle('active', idx === cur));
  }}
  function toggleDeck() {{ document.body.classList.toggle('deck-mode'); show(cur); }}
  function prevSlide() {{ if (!document.body.classList.contains('deck-mode')) toggleDeck(); show(cur - 1); }}
  function nextSlide() {{ if (!document.body.classList.contains('deck-mode')) toggleDeck(); show(cur + 1); }}
  window.addEventListener('keydown', e => {{
    if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') nextSlide();
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') prevSlide();
    if (e.key.toLowerCase() === 'n') document.body.classList.toggle('show-notes');
  }});
  show(0);
</script>
</body>
</html>"""
    out_path.write_text(doc_html, encoding="utf-8")
    return {"sections_created": len(norm_items), "embedded_images": embedded, "layout_audit": layout_audit}


def _build_markdown(out_path: Path, title: str, subtitle: str, items: List[Dict[str, Any]], raw_md: Optional[str]) -> Dict[str, Any]:
    if raw_md and raw_md.strip():
        out_path.write_text(raw_md.strip() + "\n", encoding="utf-8")
        return {"custom_markdown": True}
    lines: List[str] = []
    if title:
        lines.append(f"# {title}\n")
    if subtitle:
        lines.append(f"*{subtitle}*\n")
    for sec in items:
        hd = str(sec.get("heading") or sec.get("title") or "").strip()
        lvl = max(1, min(4, int(sec.get("level") or 2)))
        if hd:
            lines.append(f"{'#' * lvl} {hd}\n")
        body = str(sec.get("body") or sec.get("content") or "").strip()
        for p in (sec.get("paragraphs") or ([] if not body else [body])):
            if str(p).strip():
                lines.append(f"{str(p).strip()}\n")
        for b in sec.get("bullets") or []:
            if str(b).strip():
                lines.append(f"- {str(b).strip()}")
        if sec.get("bullets"):
            lines.append("")
        for eq in (sec.get("equations") or ([sec["equation"]] if sec.get("equation") else [])):
            lines.append(f"$$\n{str(eq).strip('$ ')}\n$$\n")
        tbl = sec.get("table")
        if isinstance(tbl, list) and tbl and isinstance(tbl[0], list):
            hdr = [str(c) for c in tbl[0]]
            lines.append("| " + " | ".join(hdr) + " |")
            lines.append("| " + " | ".join("---" for _ in hdr) + " |")
            for row in tbl[1:]:
                if isinstance(row, list):
                    lines.append("| " + " | ".join(str(c) for c in row) + " |")
            lines.append("")
        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("figure_path") or sec.get("image"))
        if img_p is not None:
            lines.append(f"![{hd or img_p.name}](file://{img_p})\n")
    out_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return {"sections_created": len(items)}


CREATE_DOCUMENT_SCHEMA: Dict[str, Any] = {
    "name": "create_document",
    "description": (
        "Create a publication- or colleague-grade presentation, Office document, spreadsheet, typeset PDF, LaTeX/Typst "
        "manuscript, Markdown file, or interactive HTML5 slide deck (appears automatically in Emmy's Artifacts panel "
        "with 1-click open links and visual self-critique layout protection). Supported formats:\n"
        "- 'pptx': Widescreen 16:9 Keynote/PowerPoint deck (`slides`: supports `layout` in ['two_column', 'equation_spotlight', "
        "  'figure_grid', 'kpi_metrics', 'table', 'comparison', 'references'], LaTeX `equation`, `image_path`, `images`, "
        "  `metrics`, `verification_badge`, `citation`, `notes`, plus top-level `references`)\n"
        "- 'docx': Microsoft Word document (`sections`: {heading, level, paragraphs, bullets, equation, table, image_path} + `references`)\n"
        "- 'xlsx': Microsoft Excel workbook (`sheets`: {name, headers, rows} — '=' cells become live Excel formulas)\n"
        "- 'pdf':  Typeset scientific PDF (auto-uses Typst two-column vector typesetting when equations/theorems/references are present)\n"
        "- 'html': Interactive HTML5 widescreen slide deck / dashboard (keyboard arrows, speaker notes `N`, inline figures & equations)\n"
        "- 'md':   Structured Markdown document"
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "format": {
                "type": "string",
                "enum": ["pptx", "docx", "xlsx", "pdf", "html", "md"],
                "description": "Target file format to build.",
            },
            "title": {"type": "string", "description": "Document, presentation, or workbook title."},
            "subtitle": {"type": "string", "description": "Optional subtitle, authors, or institution/date line."},
            "output_path": {"type": "string", "description": "Optional destination path."},
            "theme": {
                "type": "string",
                "enum": ["dark", "light", "nature_ivory", "oxford_navy"],
                "description": "Visual theme for pptx / html deliverables (default 'dark').",
            },
            "template": {
                "type": "string",
                "enum": ["arxiv_two_column", "nature_brief", "ieee_conference", "aps_revtex"],
                "description": "Optional scientific journal template when format='pdf'.",
            },
            "abstract": {"type": "string", "description": "Optional abstract when format='pdf'."},
            "slides": {
                "type": "array",
                "description": (
                    "Slides for 'pptx' or 'html': [{layout?, title, subtitle?, bullets?, equation?, image_path?, "
                    "images?: [path...], captions?: [str...], metrics?: [{value, label, delta?}], "
                    "left_title?, left_bullets?, right_title?, right_bullets?, table?, verification_badge?, citation?, notes?}]."
                ),
                "items": {"type": "object"},
            },
            "sections": {
                "type": "array",
                "description": "Sections for 'docx', 'pdf', 'html', or 'md': [{heading, level?, paragraphs?, bullets?, equation?, equations?, theorems?, table?, image_path?}].",
                "items": {"type": "object"},
            },
            "references": {
                "type": "array",
                "description": "Optional DOIs, arXiv IDs, PMIDs, or citation objects (auto-verified and appended as a References slide/section).",
                "items": {},
            },
            "verify_citations_online": {"type": "boolean"},
            "sheets": {
                "type": "array",
                "description": "Worksheets for 'xlsx': [{name, headers: [...], rows: [[...], ...]}].",
                "items": {"type": "object"},
            },
            "html_content": {"type": "string"},
            "markdown_content": {"type": "string"},
        },
        "required": ["format"],
    },
}


_LATEX_JSON_BACKSLASH_RE = re.compile(
    r'\\(?:'
    r'(?=(?:nabla|nu|neq|neg|notin|ni|natural|beta|binom|bar|bf|big|Big|cdot|chi|cos|Delta|delta|div|dots|'
    r'epsilon|eta|exists|forall|frac|Gamma|gamma|geq|grad|hbar|infty|int|kappa|Lambda|lambda|langle|lceil|'
    r'left|leq|lfloor|lim|ln|log|mathbf|mathcal|mathrm|mathbb|mu|omega|Omega|oplus|otimes|partial|perp|'
    r'Phi|phi|Pi|pi|pm|prod|Psi|psi|quad|qquad|rangle|rceil|rfloor|rho|rightarrow|Rightarrow|right|'
    r'sigma|Sigma|sin|sqrt|subset|subseteq|sum|tan|tau|theta|Theta|times|to|text|tilde|uparrow|upsilon|'
    r'varepsilon|varphi|varpi|varrho|varsigma|vartheta|vec|wedge|xi|Xi|zeta)\b)'
    r'|(?=[^"\\/bfnrtu])'
    r')'
)


def _coerce_json_list(raw_val: Any, *, dicts_only: bool = False) -> List[Any]:
    """Coerce list, dict, or JSON-encoded string (even containing unescaped LaTeX backslashes) to a list."""
    if raw_val is None:
        return []
    parsed: Any = raw_val
    if isinstance(raw_val, str):
        st = raw_val.strip()
        if not st:
            return []
        for candidate in (st, _LATEX_JSON_BACKSLASH_RE.sub(r"\\\\", st)):
            try:
                parsed = json.loads(candidate)
                break
            except Exception:
                continue
        else:
            try:
                import ast

                parsed = ast.literal_eval(_LATEX_JSON_BACKSLASH_RE.sub(r"\\\\", st))
            except Exception:
                return [] if dicts_only else [st]
    if isinstance(parsed, dict):
        parsed = [parsed]
    if not isinstance(parsed, list):
        return []
    if dicts_only:
        out_dicts: List[Dict[str, Any]] = []
        for item in parsed:
            if isinstance(item, dict):
                norm_item = dict(item)
                for nested_k in ("metrics", "bullets", "left_bullets", "right_bullets", "paragraphs", "equations", "images", "captions", "table", "headers", "rows"):
                    if isinstance(norm_item.get(nested_k), str) and norm_item[nested_k].strip().startswith("["):
                        norm_item[nested_k] = _coerce_json_list(norm_item[nested_k], dicts_only=(nested_k == "metrics"))
                out_dicts.append(norm_item)
        return out_dicts
    return list(parsed)


def handle_create_document(args: Dict[str, Any], **kwargs: Any) -> str:
    from path_linker import _to_file_uri, auto_linkify_local_paths

    fmt = str(args.get("format") or "").strip().lower().lstrip(".")
    if fmt in ("ppt", "powerpoint"):
        fmt = "pptx"
    elif fmt in ("doc", "word"):
        fmt = "docx"
    elif fmt in ("xls", "excel"):
        fmt = "xlsx"
    elif fmt in ("markdown",):
        fmt = "md"

    if fmt not in {"pptx", "docx", "xlsx", "pdf", "html", "md"}:
        return json.dumps({"success": False, "error": f"Unsupported format '{fmt}'. Choose pptx, docx, xlsx, pdf, html, or md."})

    slides = _coerce_json_list(args.get("slides"), dicts_only=True)
    sections = _coerce_json_list(args.get("sections"), dicts_only=True)
    items = slides or sections
    sheets = _coerce_json_list(args.get("sheets"), dicts_only=True)
    references = _coerce_json_list(args.get("references"), dicts_only=False)

    raw_title = str(args.get("title") or "").strip()
    if not raw_title:
        if slides and str(slides[0].get("title") or "").strip():
            raw_title = str(slides[0]["title"]).strip()
        elif sections and str(sections[0].get("heading") or sections[0].get("title") or "").strip():
            raw_title = str(sections[0].get("heading") or sections[0].get("title")).strip()
        elif args.get("output_path"):
            raw_title = Path(str(args["output_path"])).stem.replace("_", " ").strip()
    title = raw_title or "Emmy Deliverable"
    subtitle = str(args.get("subtitle") or "").strip()
    theme = str(args.get("theme") or "dark").strip().lower()
    out_path = _resolve_output_path(args.get("output_path"), title, fmt)
    verify_online = bool(args.get("verify_citations_online", True))

    try:
        if fmt == "pptx":
            meta = _build_pptx(
                out_path,
                title,
                subtitle,
                items,
                theme=theme,
                references=references or None,
                verify_citations_online=verify_online,
            )
        elif fmt == "docx":
            meta = _build_docx(
                out_path,
                title,
                subtitle,
                items,
                references=references or None,
                verify_citations_online=verify_online,
            )
        elif fmt == "xlsx":
            meta = _build_xlsx(out_path, title, sheets)
        elif fmt == "pdf":
            meta = _build_pdf(out_path, title, subtitle, items, raw_args=args)
        elif fmt == "html":
            meta = _build_html_artifact(out_path, title, subtitle, items, args.get("html_content"), theme=theme)
        else:
            meta = _build_markdown(out_path, title, subtitle, items, args.get("markdown_content"))

        size_bytes = out_path.stat().st_size if out_path.is_file() else 0
        file_uri = _to_file_uri(out_path)
        folder_uri = _to_file_uri(out_path.parent)
        return json.dumps(
            {
                "success": True,
                "format": fmt,
                "title": title,
                "output_path": str(out_path),
                "file_url": file_uri,
                "clickable_link": auto_linkify_local_paths(str(out_path))
                or f"[{out_path.name}]({file_uri}) ([Open Folder]({folder_uri}))",
                "size_bytes": size_bytes,
                **meta,
            },
            indent=2,
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps({"success": False, "format": fmt, "error": f"{type(exc).__name__}: {exc}"})
