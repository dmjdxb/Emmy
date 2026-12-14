"""First-Class Office, Presentation, Spreadsheet, PDF, Markdown & Interactive HTML Artifact Builder for Emmy.

Registers `create_document` so Emmy can natively produce polished, ready-to-open deliverables:
  - `.pptx` (PowerPoint Widescreen 16:9 Slide Decks with embedded screenshots/charts, bullets, tables & speaker notes)
  - `.docx` (Word Documents with headings, paragraphs, bullets, tables & embedded figures)
  - `.xlsx` (Excel Workbooks with multi-sheet tables, live `=SUM(...)` formulas, styled frozen headers & auto-width columns)
  - `.pdf`  (Formatted Multi-Page PDF Reports with headings, tables & embedded figures)
  - `.html` (Self-Contained Interactive HTML Slide Decks / Dashboards with inline base64 images)
  - `.md`   (Clean Structured Markdown Documents)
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
    docs = Path.home() / "Documents"
    base = (docs / "Emmy_Artifacts") if docs.is_dir() else (Path.home() / "Emmy_Artifacts")
    base.mkdir(parents=True, exist_ok=True)
    return base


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
    for folder in (Path.cwd(), Path.home() / "Desktop", Path.home() / "Downloads", Path.home() / "Documents"):
        alt = folder / raw
        if alt.is_file():
            return alt.resolve()
    return None


def _build_pptx(out_path: Path, title: str, subtitle: str, slides: List[Dict[str, Any]], theme: str) -> Dict[str, Any]:
    from PIL import Image  # type: ignore
    from pptx import Presentation  # type: ignore
    from pptx.dml.color import RGBColor  # type: ignore
    from pptx.enum.shapes import MSO_SHAPE  # type: ignore
    from pptx.util import Inches, Pt  # type: ignore

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    is_dark = (theme or "dark").strip().lower() == "dark"
    bg_rgb = RGBColor(15, 23, 42) if is_dark else RGBColor(248, 250, 252)
    fg_rgb = RGBColor(248, 250, 252) if is_dark else RGBColor(15, 23, 42)
    sub_rgb = RGBColor(148, 163, 184) if is_dark else RGBColor(71, 85, 105)
    accent_rgb = RGBColor(56, 189, 248) if is_dark else RGBColor(14, 116, 144)

    def _paint_bg(slide: Any) -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_rgb
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_rgb
        bar.line.fill.background()

    # 1. Title Slide
    s0 = prs.slides.add_slide(blank_layout)
    _paint_bg(s0)
    tb0 = s0.shapes.add_textbox(Inches(0.9), Inches(2.2), Inches(11.5), Inches(2.8))
    tf0 = tb0.text_frame
    tf0.word_wrap = True
    p0 = tf0.paragraphs[0]
    p0.text = title or "Presentation"
    p0.font.size = Pt(42)
    p0.font.bold = True
    p0.font.color.rgb = fg_rgb
    if subtitle:
        ps = tf0.add_paragraph()
        ps.text = subtitle
        ps.space_before = Pt(16)
        ps.font.size = Pt(20)
        ps.font.color.rgb = sub_rgb

    embedded_images = 0
    # 2. Content Slides
    for idx, sc in enumerate(slides, start=1):
        sl = prs.slides.add_slide(blank_layout)
        _paint_bg(sl)

        stitle = str(sc.get("title") or f"Slide {idx}").strip()
        ssub = str(sc.get("subtitle") or "").strip()
        bullets = [str(b).strip() for b in (sc.get("bullets") or []) if str(b).strip()]
        body_txt = str(sc.get("body") or sc.get("content") or "").strip()
        if body_txt and not bullets:
            bullets = [ln.strip("•-* \t") for ln in body_txt.splitlines() if ln.strip()]
        img_p = _resolve_existing_image(sc.get("image_path") or sc.get("image"))
        tbl_data = sc.get("table") if isinstance(sc.get("table"), list) else None

        # Header
        th = sl.shapes.add_textbox(Inches(0.75), Inches(0.42), Inches(11.8), Inches(1.0))
        tfh = th.text_frame
        tfh.word_wrap = True
        ph = tfh.paragraphs[0]
        ph.text = stitle
        ph.font.size = Pt(28)
        ph.font.bold = True
        ph.font.color.rgb = fg_rgb
        if ssub:
            psh = tfh.add_paragraph()
            psh.text = ssub
            psh.font.size = Pt(15)
            psh.font.color.rgb = accent_rgb

        has_text = bool(bullets or tbl_data)
        text_width = Inches(6.0) if (img_p and has_text) else Inches(11.8)

        if bullets:
            tb = sl.shapes.add_textbox(Inches(0.75), Inches(1.55), text_width, Inches(5.3))
            tfb = tb.text_frame
            tfb.word_wrap = True
            for b_i, b_txt in enumerate(bullets):
                pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                pb.text = f"•  {b_txt}"
                pb.space_after = Pt(12)
                pb.font.size = Pt(18 if len(bullets) <= 6 else 15)
                pb.font.color.rgb = fg_rgb

        if tbl_data and len(tbl_data) >= 1 and isinstance(tbl_data[0], list) and len(tbl_data[0]) >= 1:
            n_r = min(len(tbl_data), 12)
            n_c = max(len(r) for r in tbl_data[:n_r] if isinstance(r, list))
            top_y = Inches(4.1) if bullets else Inches(1.65)
            t_shape = sl.shapes.add_table(n_r, n_c, Inches(0.75), top_y, text_width, Inches(min(0.42 * n_r, 4.8)))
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

        if img_p is not None:
            try:
                with Image.open(img_p) as im:
                    iw, ih = im.size
                max_w = 5.65 if has_text else 11.2
                max_h = 5.15
                scale = min(max_w / max(iw, 1), max_h / max(ih, 1))
                disp_w = iw * scale
                disp_h = ih * scale
                left_x = (7.05 + (5.65 - disp_w) / 2.0) if has_text else ((13.333 - disp_w) / 2.0)
                top_y = 1.60 + (max_h - disp_h) / 2.0
                sl.shapes.add_picture(str(img_p), Inches(left_x), Inches(top_y), width=Inches(disp_w), height=Inches(disp_h))
                embedded_images += 1
            except Exception:
                pass

        notes_txt = str(sc.get("notes") or "").strip()
        if notes_txt:
            sl.notes_slide.notes_text_frame.text = notes_txt

    prs.save(str(out_path))
    return {"slides_created": 1 + len(slides), "embedded_images": embedded_images}


def _build_docx(out_path: Path, title: str, subtitle: str, sections: List[Dict[str, Any]]) -> Dict[str, Any]:
    from docx import Document  # type: ignore
    from docx.shared import Inches  # type: ignore

    doc = Document()
    if title:
        doc.add_heading(title, level=0)
    if subtitle:
        p_sub = doc.add_paragraph(subtitle)
        if p_sub.runs:
            p_sub.runs[0].italic = True

    embedded_images = 0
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

        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("image"))
        if img_p is not None:
            try:
                doc.add_picture(str(img_p), width=Inches(5.8))
                embedded_images += 1
            except Exception:
                pass

    doc.save(str(out_path))
    return {"sections_created": len(sections), "embedded_images": embedded_images}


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
        start_row = 1
        if headers:
            ws.append([str(h) for h in headers])
            for col_idx in range(1, len(headers) + 1):
                c = ws.cell(row=1, column=col_idx)
                c.fill = header_fill
                c.font = header_font
                c.alignment = Alignment(horizontal="center", vertical="center")
            ws.freeze_panes = "A2"
            start_row = 2

        for r in rows:
            if isinstance(r, list):
                ws.append([_coerce_excel_value(v) for v in r])
                total_rows += 1

        # Auto-fit column widths
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max((len(str(cell.value or "")) for cell in col), default=10)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 48)

    wb.save(str(out_path))
    return {"sheets_created": len(eff_sheets), "rows_written": total_rows}


def _build_pdf(out_path: Path, title: str, subtitle: str, sections: List[Dict[str, Any]]) -> Dict[str, Any]:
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
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ])
            )
            story.append(Spacer(1, 6))
            story.append(rt)
            story.append(Spacer(1, 10))
        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("image"))
        if img_p is not None:
            try:
                with PILImage.open(img_p) as im:
                    iw, ih = im.size
                max_w = 6.4 * inch
                max_h = 4.2 * inch
                sc = min(max_w / max(iw, 1), max_h / max(ih, 1))
                story.append(Spacer(1, 6))
                story.append(RLImage(str(img_p), width=iw * sc, height=ih * sc))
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
        mime = mimetypes.guess_type(str(img_p))[0] or "image/png"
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
        txt = raw_html.strip()
        if "<html" not in txt.lower():
            txt = f"<!doctype html>\n<html lang='en'><head><meta charset='utf-8'><title>{_html_escape(title or 'Emmy Artifact')}</title></head><body>\n{txt}\n</body></html>"
        out_path.write_text(txt, encoding="utf-8")
        return {"custom_html": True, "bytes": len(txt.encode("utf-8"))}

    is_dark = (theme or "dark").strip().lower() == "dark"
    bg = "#0f172a" if is_dark else "#f8fafc"
    card = "#1e293b" if is_dark else "#ffffff"
    fg = "#f8fafc" if is_dark else "#0f172a"
    muted = "#94a3b8" if is_dark else "#475569"
    accent = "#38bdf8" if is_dark else "#0284c7"

    cards_html: List[str] = []
    embedded = 0
    for idx, it in enumerate(items, start=1):
        hd = _html_escape(str(it.get("title") or it.get("heading") or f"Section {idx}"))
        body = str(it.get("body") or it.get("content") or "").strip()
        paras = list(it.get("paragraphs") or ([] if not body else [p for p in body.split("\n\n") if p.strip()]))
        bullets = [str(b).strip() for b in (it.get("bullets") or []) if str(b).strip()]
        tbl = it.get("table") if isinstance(it.get("table"), list) else None
        img_p = _resolve_existing_image(it.get("image_path") or it.get("image"))

        parts = [f"<section class='card' data-slide='{idx}'><h2>{hd}</h2><div class='grid'><div>"]
        for p in paras:
            parts.append(f"<p>{_html_escape(str(p))}</p>")
        if bullets:
            parts.append("<ul>" + "".join(f"<li>{_html_escape(b)}</li>" for b in bullets) + "</ul>")
        if tbl:
            rows_h = []
            for r_i, row in enumerate(tbl):
                if not isinstance(row, list):
                    continue
                tag = "th" if r_i == 0 else "td"
                rows_h.append("<tr>" + "".join(f"<{tag}>{_html_escape(str(c))}</{tag}>" for c in row) + "</tr>")
            parts.append("<table>" + "".join(rows_h) + "</table>")
        parts.append("</div>")
        if img_p is not None:
            uri = _img_to_data_uri(img_p)
            if uri:
                parts.append(f"<figure><img src='{uri}' alt='{hd}'/></figure>")
                embedded += 1
        parts.append("</div></section>")
        cards_html.append("".join(parts))

    doc_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{_html_escape(title or "Emmy Interactive Artifact")}</title>
<style>
  :root {{ --bg:{bg}; --card:{card}; --fg:{fg}; --muted:{muted}; --accent:{accent}; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif; background:var(--bg); color:var(--fg); line-height:1.6; padding:2.5rem 1.5rem 4rem; }}
  header {{ max-width:1120px; margin:0 auto 2rem; border-bottom:2px solid var(--accent); padding-bottom:1.25rem; display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:1rem; }}
  h1 {{ margin:0; font-size:2.1rem; letter-spacing:-0.02em; }}
  .sub {{ color:var(--muted); margin:0.4rem 0 0; font-size:1.05rem; }}
  .toolbar button {{ background:var(--card); color:var(--fg); border:1px solid var(--accent); border-radius:8px; padding:0.45rem 0.9rem; cursor:pointer; font-weight:600; }}
  main {{ max-width:1120px; margin:0 auto; display:grid; gap:1.5rem; }}
  .card {{ background:var(--card); border-radius:14px; padding:1.75rem 2rem; box-shadow:0 10px 28px rgba(0,0,0,0.18); border:1px solid rgba(148,163,184,0.18); }}
  .card h2 {{ margin-top:0; color:var(--accent); font-size:1.45rem; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:1.5rem; align-items:center; }}
  ul {{ padding-left:1.25rem; }}
  li {{ margin-bottom:0.5rem; }}
  figure {{ margin:0; text-align:center; }}
  img {{ max-width:100%; max-height:420px; border-radius:10px; border:1px solid rgba(148,163,184,0.25); }}
  table {{ width:100%; border-collapse:collapse; margin-top:0.75rem; font-size:0.94rem; }}
  th,td {{ border:1px solid rgba(148,163,184,0.28); padding:0.55rem 0.75rem; text-align:left; }}
  th {{ background:rgba(56,189,248,0.14); }}
  body.deck-mode .card {{ display:none; min-height:62vh; }}
  body.deck-mode .card.active {{ display:block; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>{_html_escape(title or "Emmy Artifact")}</h1>
    {f"<p class='sub'>{_html_escape(subtitle)}</p>" if subtitle else ""}
  </div>
  <div class="toolbar">
    <button onclick="toggleMode()" id="modeBtn">Slide Deck View</button>
    <button onclick="step(-1)">← Prev</button>
    <button onclick="step(1)">Next →</button>
  </div>
</header>
<main id="cards">
{"".join(cards_html)}
</main>
<script>
  let idx = 0;
  const cards = () => Array.from(document.querySelectorAll('.card'));
  function paint() {{ cards().forEach((c, i) => c.classList.toggle('active', i === idx)); }}
  function toggleMode() {{
    const deck = document.body.classList.toggle('deck-mode');
    document.getElementById('modeBtn').textContent = deck ? 'Scroll Report View' : 'Slide Deck View';
    paint();
  }}
  function step(d) {{
    if (!document.body.classList.contains('deck-mode')) toggleMode();
    const n = cards().length;
    if (n) {{ idx = (idx + d + n) % n; paint(); }}
  }}
  document.addEventListener('keydown', e => {{
    if (e.key === 'ArrowRight') step(1);
    if (e.key === 'ArrowLeft') step(-1);
  }});
</script>
</body>
</html>"""
    out_path.write_text(doc_html, encoding="utf-8")
    return {"sections_created": len(items), "embedded_images": embedded}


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
        tbl = sec.get("table")
        if isinstance(tbl, list) and tbl and isinstance(tbl[0], list):
            hdr = [str(c) for c in tbl[0]]
            lines.append("| " + " | ".join(hdr) + " |")
            lines.append("| " + " | ".join("---" for _ in hdr) + " |")
            for row in tbl[1:]:
                if isinstance(row, list):
                    lines.append("| " + " | ".join(str(c) for c in row) + " |")
            lines.append("")
        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("image"))
        if img_p is not None:
            lines.append(f"![{hd or img_p.name}](file://{img_p})\n")
    out_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return {"sections_created": len(items)}


CREATE_DOCUMENT_SCHEMA: Dict[str, Any] = {
    "name": "create_document",
    "description": (
        "Create a finished, ready-to-open presentation, Office document, spreadsheet, PDF, Markdown doc, "
        "or interactive HTML artifact on disk (appears automatically in Emmy's Artifacts panel with 1-click "
        "open links). Supported formats:\n"
        "- 'pptx': Widescreen 16:9 PowerPoint presentation (`slides`: list of {title, subtitle, bullets, table, image_path, notes})\n"
        "- 'docx': Microsoft Word document (`sections`: list of {heading, level, paragraphs, bullets, table, image_path})\n"
        "- 'xlsx': Microsoft Excel workbook (`sheets`: list of {name, headers, rows} — cells starting with '=' become live Excel formulas)\n"
        "- 'pdf':  Formatted multi-page PDF report (`sections`: list of {heading, paragraphs, bullets, table, image_path})\n"
        "- 'html': Self-contained interactive HTML slide-deck / report artifact (`sections`/`slides` with inline images, OR custom `html_content`)\n"
        "- 'md':   Structured Markdown file (`sections` OR `markdown_content`)"
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "format": {
                "type": "string",
                "enum": ["pptx", "docx", "xlsx", "pdf", "html", "md"],
                "description": "Target file format to build.",
            },
            "title": {
                "type": "string",
                "description": "Document, presentation, or workbook title.",
            },
            "subtitle": {
                "type": "string",
                "description": "Optional subtitle or author/date line.",
            },
            "output_path": {
                "type": "string",
                "description": "Optional destination path (defaults to ~/Documents/Emmy_Artifacts/<slug>.<format>).",
            },
            "theme": {
                "type": "string",
                "enum": ["dark", "light"],
                "description": "Visual theme for pptx / html deliverables (default 'dark').",
            },
            "slides": {
                "type": "array",
                "description": "Slides for 'pptx' (or 'html' deck): [{title, subtitle, bullets, body, table, image_path, notes}].",
                "items": {"type": "object"},
            },
            "sections": {
                "type": "array",
                "description": "Sections for 'docx', 'pdf', 'html', or 'md': [{heading, level, paragraphs, bullets, body, table, image_path}].",
                "items": {"type": "object"},
            },
            "sheets": {
                "type": "array",
                "description": "Worksheets for 'xlsx': [{name, headers: [...], rows: [[...], ...]}]. Strings starting with '=' are live Excel formulas.",
                "items": {"type": "object"},
            },
            "html_content": {
                "type": "string",
                "description": "Optional full custom HTML when format='html'.",
            },
            "markdown_content": {
                "type": "string",
                "description": "Optional full custom Markdown when format='md'.",
            },
        },
        "required": ["format", "title"],
    },
}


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

    title = str(args.get("title") or "Emmy Deliverable").strip()
    subtitle = str(args.get("subtitle") or "").strip()
    theme = str(args.get("theme") or "dark").strip().lower()
    out_path = _resolve_output_path(args.get("output_path"), title, fmt)
    slides = [s for s in (args.get("slides") or []) if isinstance(s, dict)]
    sections = [s for s in (args.get("sections") or []) if isinstance(s, dict)]
    items = slides or sections
    sheets = [s for s in (args.get("sheets") or []) if isinstance(s, dict)]

    try:
        if fmt == "pptx":
            meta = _build_pptx(out_path, title, subtitle, items, theme=theme)
        elif fmt == "docx":
            meta = _build_docx(out_path, title, subtitle, items)
        elif fmt == "xlsx":
            meta = _build_xlsx(out_path, title, sheets)
        elif fmt == "pdf":
            meta = _build_pdf(out_path, title, subtitle, items)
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
                "clickable_link": auto_linkify_local_paths(str(out_path)) or f"[{out_path.name}]({file_uri}) ([Open Folder]({folder_uri}))",
                "size_bytes": size_bytes,
                **meta,
            },
            indent=2,
            ensure_ascii=False,
        )
    except Exception as exc:
        return json.dumps({"success": False, "format": fmt, "error": f"{type(exc).__name__}: {exc}"})
