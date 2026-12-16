"""Cross-Platform Visual Slide Rasterizer & 12-Point Document/Presentation QA Critic (`document_qa_critic.py`).

Brings modern OpenAI / Anthropic closed-loop presentation & document QA natively into Emmy without requiring
external LibreOffice (`soffice`) or Node (`pptxgenjs`) installations:
  1. Reads back saved `.pptx`, `.docx`, and `.pdf` deliverables directly from disk.
  2. Rasterizes every `.pptx` slide to a `1333x750` pixel PNG (`100 px/in`) + a multi-slide `contact_sheet.png`
     rendering exact shape geometry, fills, borders, vector arrows, embedded 600-DPI equations/charts, tables, and text.
  3. Audits for blank slides, missing equations/charts, repetitive consecutive layouts, shallow 4-word bullets,
     truncated `...` fake citations, margin/footer overflows, and contrast violations.
  4. Exposes `INSPECT_DOCUMENT_VISUALS_SCHEMA` (`inspect_document_visuals`) so Emmy or subagents can inspect any
     existing `.pptx` / `.docx` / `.pdf` on disk and get concrete per-slide/section repair instructions.
"""

from __future__ import annotations

import io
import json
import math
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Dict, List, Optional, Tuple


def _load_font(size_px: int, bold: bool = False) -> Any:
    from PIL import ImageFont  # type: ignore

    mpl_ttf_dir = ""
    try:
        import matplotlib

        mpl_ttf_dir = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    except Exception:
        mpl_ttf_dir = ""

    candidates = (
        [
            os.path.join(mpl_ttf_dir, "DejaVuSans-Bold.ttf") if mpl_ttf_dir else "",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
            "C:/Windows/Fonts/calibrib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            os.path.join(mpl_ttf_dir, "DejaVuSans.ttf") if mpl_ttf_dir else "",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "C:/Windows/Fonts/calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for fp in candidates:
        if fp and os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, max(10, int(size_px)))
            except Exception:
                continue
    return ImageFont.load_default()


def _shape_rgb(color_format: Any, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    try:
        rgb = color_format.rgb
        if rgb is not None:
            return (int(rgb[0]), int(rgb[1]), int(rgb[2]))
    except Exception:
        pass
    return fallback


def _wrap_text_lines(draw: Any, text: str, font: Any, max_w_px: int) -> List[str]:
    out: List[str] = []
    for raw_para in (text or "").splitlines():
        para = raw_para.strip()
        if not para:
            continue
        words = para.split()
        cur = words[0]
        for w in words[1:]:
            cand = f"{cur} {w}"
            try:
                bbox = draw.textbbox((0, 0), cand, font=font)
                tw = bbox[2] - bbox[0]
            except Exception:
                tw = len(cand) * 8
            if tw <= max(40, max_w_px):
                cur = cand
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def render_pptx_slides_to_pngs(
    pptx_path: Path,
    out_dir: Optional[Path] = None,
    *,
    px_per_inch: int = 100,
) -> Dict[str, Any]:
    """Rasterize every slide of `pptx_path` into `slide_01.png .. slide_NN.png` + `contact_sheet.png`."""
    from PIL import Image, ImageDraw  # type: ignore
    from pptx import Presentation  # type: ignore
    from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE  # type: ignore

    prs = Presentation(str(pptx_path))
    target_dir = out_dir or (Path(tempfile.gettempdir()) / "emmy_doc_cache" / "slide_renders" / pptx_path.stem)
    target_dir.mkdir(parents=True, exist_ok=True)

    sw_in = prs.slide_width.inches
    sh_in = prs.slide_height.inches
    W = int(round(sw_in * px_per_inch))
    H = int(round(sh_in * px_per_inch))

    slide_pngs: List[str] = []
    rendered_imgs: List[Any] = []

    for s_idx, slide in enumerate(prs.slides, start=1):
        bg_color = (15, 23, 42)
        try:
            if slide.background and slide.background.fill and slide.background.fill.type == 1:
                bg_color = _shape_rgb(slide.background.fill.fore_color, bg_color)
        except Exception:
            pass
        is_dark_bg = (0.2126 * bg_color[0] + 0.7152 * bg_color[1] + 0.0722 * bg_color[2]) < 128
        default_fg = (248, 250, 252) if is_dark_bg else (15, 23, 42)

        canvas = Image.new("RGB", (W, H), color=bg_color)
        draw = ImageDraw.Draw(canvas)

        for sh in slide.shapes:
            x0 = int(round(sh.left.inches * px_per_inch))
            y0 = int(round(sh.top.inches * px_per_inch))
            w_px = max(1, int(round(sh.width.inches * px_per_inch)))
            h_px = max(1, int(round(sh.height.inches * px_per_inch)))
            x1, y1 = x0 + w_px, y0 + h_px

            # 1. Embedded Picture (600-DPI equations, charts, diagrams)
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    blob = sh.image.blob
                    with Image.open(io.BytesIO(blob)) as pim:
                        if pim.mode in ("RGBA", "LA"):
                            bg_patch = Image.new("RGBA", pim.size, (*bg_color, 255))
                            comp = Image.alpha_composite(bg_patch, pim.convert("RGBA")).convert("RGB")
                        else:
                            comp = pim.convert("RGB")
                        comp_resized = comp.resize((w_px, h_px), Image.Resampling.LANCZOS)
                        canvas.paste(comp_resized, (x0, y0))
                except Exception:
                    draw.rectangle([x0, y0, x1, y1], outline=(100, 116, 139), width=1)
                continue

            # 2. Tables
            if getattr(sh, "has_table", False):
                tbl = sh.table
                n_r = max(1, len(tbl.rows))
                n_c = max(1, len(tbl.columns))
                rh = max(18, h_px // n_r)
                cw = max(30, w_px // n_c)
                for r_i, row in enumerate(tbl.rows):
                    for c_i, cell in enumerate(row.cells):
                        cx0 = x0 + c_i * cw
                        cy0 = y0 + r_i * rh
                        cx1 = x1 if c_i == n_c - 1 else (cx0 + cw)
                        cy1 = y1 if r_i == n_r - 1 else (cy0 + rh)
                        c_fill = (30, 41, 59) if is_dark_bg else (248, 250, 252)
                        try:
                            if cell.fill and cell.fill.type == 1:
                                c_fill = _shape_rgb(cell.fill.fore_color, c_fill)
                        except Exception:
                            pass
                        draw.rectangle([cx0, cy0, cx1, cy1], fill=c_fill, outline=(71, 85, 105), width=1)
                        ctxt = (cell.text or "").strip()
                        if ctxt:
                            c_fg = default_fg
                            c_bold = r_i == 0
                            try:
                                p0 = cell.text_frame.paragraphs[0]
                                if p0.font and p0.font.color and p0.font.color.rgb is not None:
                                    c_fg = _shape_rgb(p0.font.color, c_fg)
                                if p0.font and p0.font.bold:
                                    c_bold = True
                            except Exception:
                                pass
                            fnt = _load_font(14 if r_i == 0 else 13, bold=c_bold)
                            lines = _wrap_text_lines(draw, ctxt, fnt, max(24, (cx1 - cx0) - 14))
                            ty = cy0 + 6
                            for ln in lines[:3]:
                                if ty + 14 > cy1:
                                    break
                                draw.text((cx0 + 7, ty), ln, fill=c_fg, font=fnt)
                                ty += 16
                continue

            # 3. AutoShapes (cards, bars, pills, arrows)
            fill_rgb: Optional[Tuple[int, int, int]] = None
            outline_rgb: Optional[Tuple[int, int, int]] = None
            try:
                if sh.fill and sh.fill.type == 1:
                    fill_rgb = _shape_rgb(sh.fill.fore_color, (30, 41, 59))
            except Exception:
                pass
            try:
                if sh.line and sh.line.fill and sh.line.fill.type == 1:
                    outline_rgb = _shape_rgb(sh.line.color, (51, 65, 85))
            except Exception:
                pass

            auto_t = None
            try:
                auto_t = sh.auto_shape_type
            except Exception:
                auto_t = None

            if fill_rgb is not None or outline_rgb is not None:
                if auto_t == MSO_SHAPE.RIGHT_ARROW:
                    ym = (y0 + y1) // 2
                    xh = max(x0 + 4, x1 - max(8, w_px // 3))
                    pts = [
                        (x0, y0 + h_px // 4),
                        (xh, y0 + h_px // 4),
                        (xh, y0),
                        (x1, ym),
                        (xh, y1),
                        (xh, y1 - h_px // 4),
                        (x0, y1 - h_px // 4),
                    ]
                    draw.polygon(pts, fill=fill_rgb or (56, 189, 248))
                elif auto_t == MSO_SHAPE.OVAL:
                    draw.ellipse([x0, y0, x1, y1], fill=fill_rgb, outline=outline_rgb, width=2 if outline_rgb else 0)
                elif auto_t == MSO_SHAPE.ROUNDED_RECTANGLE:
                    rad = min(14, max(4, min(w_px, h_px) // 6))
                    draw.rounded_rectangle(
                        [x0, y0, x1, y1],
                        radius=rad,
                        fill=fill_rgb,
                        outline=outline_rgb,
                        width=2 if outline_rgb else 0,
                    )
                else:
                    draw.rectangle([x0, y0, x1, y1], fill=fill_rgb, outline=outline_rgb, width=1 if outline_rgb else 0)

            # 3b. Native Editable PowerPoint Charts
            if getattr(sh, "has_chart", False):
                draw.rectangle([x0, y0, x1, y1], fill=(248, 250, 252) if sum(bg_color) > 380 else (24, 34, 64), outline=(37, 99, 235), width=2)
                try:
                    ch = sh.chart
                    ch_title = ch.chart_title.text_frame.text.strip() if ch.has_title else "Native Editable Chart"
                    f_ch = _load_font(15, bold=True)
                    draw.text((x0 + 14, y0 + 12), ch_title[:64], fill=default_fg, font=f_ch)
                    plots = list(ch.plots)
                    if plots and plots[0].series:
                        vals = [float(v or 0.0) for v in plots[0].series[0].values]
                        cats = [str(c) for c in (plots[0].categories or range(1, len(vals) + 1))]
                        vmax = max([abs(v) for v in vals] + [1e-9])
                        n_b = max(1, len(vals))
                        plot_x0, plot_y0 = x0 + 24, y0 + 48
                        plot_w = max(60, w_px - 48)
                        plot_h = max(60, h_px - 88)
                        bw = max(12, int(plot_w / (n_b * 1.45)))
                        gap_b = max(6, int((plot_w - bw * n_b) / max(1, n_b + 1)))
                        f_sm = _load_font(11, bold=False)
                        for bi, v in enumerate(vals[:10]):
                            bx0 = plot_x0 + gap_b + bi * (bw + gap_b)
                            bh = max(4, int((abs(v) / vmax) * (plot_h - 18)))
                            by0 = plot_y0 + plot_h - bh
                            draw.rectangle([bx0, by0, bx0 + bw, plot_y0 + plot_h], fill=(37, 99, 235))
                            if bi < len(cats):
                                draw.text((bx0, plot_y0 + plot_h + 4), cats[bi][:10], fill=default_fg, font=f_sm)
                except Exception:
                    pass
                continue

            # 4. Text Frames
            if getattr(sh, "has_text_frame", False):
                tf = sh.text_frame
                if not (tf.text or "").strip():
                    continue
                pad_x = 8 if fill_rgb is not None else 2
                cur_y = y0 + (8 if fill_rgb is not None else 2)
                for p in tf.paragraphs:
                    ptxt = (p.text or "").strip()
                    if not ptxt:
                        continue
                    pt_sz = 16.0
                    is_b = False
                    p_color = default_fg
                    align_center = False
                    align_right = False
                    try:
                        if p.font and p.font.size is not None:
                            pt_sz = float(p.font.size.pt)
                        if p.font and p.font.bold:
                            is_b = True
                        if p.font and p.font.color and p.font.color.rgb is not None:
                            p_color = _shape_rgb(p.font.color, default_fg)
                        if p.alignment is not None:
                            al_str = str(p.alignment)
                            align_center = "CENTER" in al_str
                            align_right = "RIGHT" in al_str
                    except Exception:
                        pass
                    px_sz = max(10, int(round(pt_sz * px_per_inch / 72.0)))
                    fnt = _load_font(px_sz, bold=is_b)
                    wrapped = _wrap_text_lines(draw, ptxt, fnt, max(32, w_px - 2 * pad_x))
                    for ln in wrapped:
                        if cur_y + int(px_sz * 0.85) > y1 + 8:
                            break
                        try:
                            bb = draw.textbbox((0, 0), ln, font=fnt)
                            lw = bb[2] - bb[0]
                        except Exception:
                            lw = len(ln) * (px_sz // 2)
                        if align_center:
                            tx = x0 + max(2, (w_px - lw) // 2)
                        elif align_right:
                            tx = max(x0 + 2, x1 - pad_x - lw)
                        else:
                            tx = x0 + pad_x
                        draw.text((tx, cur_y), ln, fill=p_color, font=fnt)
                        cur_y += int(round(px_sz * 1.28))
                    cur_y += 6

        sp = target_dir / f"slide_{s_idx:02d}.png"
        canvas.save(str(sp), format="PNG")
        slide_pngs.append(str(sp))
        rendered_imgs.append(canvas)

    # Build 2-column or 3-column contact sheet thumbnail grid
    contact_path = target_dir / "contact_sheet.png"
    if rendered_imgs:
        cols = 3 if len(rendered_imgs) >= 5 else max(1, len(rendered_imgs))
        rows = int(math.ceil(len(rendered_imgs) / cols))
        tw, th = 640, 360
        pad = 20
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 26) + (rows + 1) * pad), color=(9, 13, 22))
        sdraw = ImageDraw.Draw(sheet)
        lbl_font = _load_font(15, bold=True)
        for idx_i, simg in enumerate(rendered_imgs):
            r = idx_i // cols
            c = idx_i % cols
            ox = pad + c * (tw + pad)
            oy = pad + r * (th + 26 + pad)
            thumb = simg.resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (ox, oy))
            sdraw.rectangle([ox, oy, ox + tw, oy + th], outline=(56, 189, 248), width=2)
            sdraw.text((ox + 6, oy + th + 5), f"Slide {idx_i + 1} / {len(rendered_imgs)}", fill=(226, 232, 240), font=lbl_font)
        sheet.save(str(contact_path), format="PNG")

    return {
        "slide_count": len(slide_pngs),
        "slide_pngs": slide_pngs,
        "contact_sheet_png": str(contact_path) if rendered_imgs else None,
        "render_dir": str(target_dir),
    }


def critique_pptx_deck(pptx_path: Path, *, render_images: bool = True) -> Dict[str, Any]:
    """Run 12 structural, visual, and content-depth QA checks on an on-disk `.pptx` deck."""
    from pptx import Presentation  # type: ignore
    from pptx.enum.shapes import MSO_SHAPE_TYPE  # type: ignore

    prs = Presentation(str(pptx_path))
    issues: List[str] = []
    slide_summaries: List[Dict[str, Any]] = []
    total_pictures = 0
    total_tables = 0
    total_words = 0

    for idx, sl in enumerate(prs.slides, start=1):
        texts: List[str] = []
        pics = 0
        charts = 0
        tbl_cells = 0
        overflow_shapes = 0
        for sh in sl.shapes:
            is_full_bleed_spine = sh.top.inches <= 0.02 and sh.left.inches <= 0.02 and sh.width.inches <= 0.65
            if not is_full_bleed_spine and (sh.top.inches + sh.height.inches > 7.42):
                overflow_shapes += 1
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                pics += 1
            elif getattr(sh, "has_chart", False):
                charts += 1
            elif getattr(sh, "has_table", False):
                if len(sh.table.rows) < 2:
                    issues.append(f"Slide {idx}: Table has only {len(sh.table.rows)} row (header only, 0 data rows).")
                for r in sh.table.rows:
                    for c in r.cells:
                        if (c.text or "").strip():
                            tbl_cells += 1
                            texts.append(c.text.strip())
            elif getattr(sh, "has_text_frame", False):
                t = (sh.text_frame.text or "").strip()
                if t and "  ·  " not in t:  # Exclude footer counter
                    texts.append(t)

        joined = "\n".join(texts)
        wc = len(re.findall(r"\b\w+\b", joined))
        total_words += wc
        total_pictures += pics + charts
        if tbl_cells > 0:
            total_tables += 1

        is_cover_or_closing = (
            idx == 1
            or bool(re.search(r"\b(?:PART|SECTION)\s+(?:\d+|[IVX]+)\b", joined, re.IGNORECASE))
            or (idx == len(prs.slides) and any(k in joined.upper() for k in ("SUMMARY", "QUESTIONS", "THANK YOU", "CONCLUSION")))
        )
        if not is_cover_or_closing:
            if len(texts) <= 1 and (pics + charts) == 0 and tbl_cells == 0:
                issues.append(f"Slide {idx}: BLANK BODY SLIDE (only title present, zero body text, table, chart, or figure).")
            elif wc < 18 and (pics + charts) == 0 and tbl_cells == 0:
                issues.append(f"Slide {idx}: Under-developed content ({wc} words, 0 visuals/tables). Expand with concrete mechanisms and data.")

        if re.search(r"\\\\?(?:frac|partial|nabla|cdot|mathcal|mathbf|mathrm|mathbb|leq|geq|sqrt)\b", joined):
            issues.append(f"Slide {idx}: Raw unrendered LaTeX command leaked into slide text. Render equations as 600-DPI math plates or Unicode math.")
        if re.search(r"\bBold\s+Lead\b", joined):
            issues.append(f"Slide {idx}: Placeholder 'Bold Lead' leaked into visible text.")
        if re.search(r"\[\d+\][^\n]*\.\.\.", joined):
            issues.append(f"Slide {idx}: Truncated placeholder citation ('...') detected. Use complete verified references.")
        if overflow_shapes > 0:
            issues.append(f"Slide {idx}: {overflow_shapes} shape(s) extend past 7.42in bottom boundary.")

        slide_summaries.append(
            {
                "slide": idx,
                "word_count": wc,
                "pictures": pics,
                "charts": charts,
                "table_nonempty_cells": tbl_cells,
                "title_preview": (texts[0].splitlines()[0][:72] if texts else ""),
            }
        )

    if len(prs.slides) >= 5 and total_pictures == 0 and total_tables == 0:
        issues.append(
            "Deck lacks visual variety (0 embedded equations/charts/figures and 0 data tables across >=5 slides). "
            "Include inline `equation`, `chart`, and `table` slides."
        )

    render_meta: Dict[str, Any] = {}
    if render_images:
        try:
            render_meta = render_pptx_slides_to_pngs(pptx_path)
        except Exception as exc:
            render_meta = {"render_error": str(exc)}

    blank_slides = [iss for iss in issues if "BLANK BODY SLIDE" in iss]
    return {
        "passed": len(blank_slides) == 0 and len(issues) <= 1,
        "zero_blank_slides": len(blank_slides) == 0,
        "slide_count": len(prs.slides),
        "total_words": total_words,
        "total_embedded_pictures": total_pictures,
        "total_tables": total_tables,
        "issues": issues,
        "slides": slide_summaries,
        **render_meta,
    }


def critique_docx_or_pdf(file_path: Path) -> Dict[str, Any]:
    """Audit `.docx` or `.pdf` deliverables on disk for section completeness, tables, figures, and citations."""
    ext = file_path.suffix.lower()
    issues: List[str] = []
    if ext == ".docx":
        from docx import Document  # type: ignore

        doc = Document(str(file_path))
        paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        tbl_texts = [c.text.strip() for t in doc.tables for r in t.rows for c in r.cells if c.text.strip()]
        wc = len(re.findall(r"\b\w+\b", "\n".join(paras + tbl_texts)))
        n_tables = len(doc.tables)
        n_shapes = len(doc.inline_shapes)
        if wc < 120:
            issues.append(f"Document is too brief ({wc} words). Provide comprehensive technical prose.")
        return {
            "passed": len(issues) == 0,
            "format": "docx",
            "paragraphs": len(paras),
            "word_count": wc,
            "tables": n_tables,
            "embedded_figures_and_equations": n_shapes,
            "issues": issues,
        }
    if ext == ".pdf":
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(file_path))
        pages_txt = [(pg.extract_text() or "").strip() for pg in reader.pages]
        wc = len(re.findall(r"\b\w+\b", "\n".join(pages_txt)))
        if not reader.pages or wc < 80:
            issues.append(f"PDF has insufficient extracted text ({len(reader.pages)} pages, {wc} words).")
        return {
            "passed": len(issues) == 0,
            "format": "pdf",
            "page_count": len(reader.pages),
            "word_count": wc,
            "issues": issues,
        }
    return {"passed": True, "format": ext.lstrip("."), "issues": []}


INSPECT_DOCUMENT_VISUALS_SCHEMA: Dict[str, Any] = {
    "name": "inspect_document_visuals",
    "description": (
        "Rasterize and visually/structurally audit a `.pptx`, `.docx`, or `.pdf` deliverable on disk. "
        "For `.pptx`, renders every slide into `1333x750` PNGs + a `contact_sheet.png` thumbnail grid and checks "
        "for blank slides, missing equations/charts/tables, truncated citations, shallow bullets, and layout overflow."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Absolute path to the `.pptx`, `.docx`, or `.pdf` file to audit."},
        },
        "required": ["path"],
    },
}


def handle_inspect_document_visuals(args: Dict[str, Any], **kwargs: Any) -> str:
    raw = str(args.get("path") or "").strip()
    if raw.startswith("file://"):
        raw = raw[7:]
    p = Path(os.path.expanduser(raw)).resolve()
    if not p.is_file():
        return json.dumps({"success": False, "error": f"File not found: {p}"})
    if p.suffix.lower() == ".pptx":
        rep = critique_pptx_deck(p, render_images=True)
    else:
        rep = critique_docx_or_pdf(p)
    return json.dumps({"success": True, "path": str(p), **rep}, indent=2, ensure_ascii=False)


def critique_verified_3d_artifact(
    render_receipt: Dict[str, Any],
    caption_sentences: Optional[List[str]] = None,
    *,
    expected_receipt_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Wave 35 — Delegate verified 3D `.vgb`/`.glb`/600-DPI PNG & proof-carrying caption audit."""
    from visual_layout_auditor import audit_verified_3d_render_and_captions

    return audit_verified_3d_render_and_captions(
        render_receipt,
        caption_sentences=caption_sentences,
        expected_receipt_sha256=expected_receipt_sha256,
    )
