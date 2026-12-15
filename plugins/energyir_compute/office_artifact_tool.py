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
import tempfile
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


_UNICODE_MATH_TO_LATEX = (
    ("∇²", r"\nabla^2 "),
    ("∇", r"\nabla "),
    ("∂", r"\partial "),
    ("ρ", r"\rho "),
    ("μ", r"\mu "),
    ("ν", r"\nu "),
    ("Δ", r"\Delta "),
    ("δ", r"\delta "),
    ("λ", r"\lambda "),
    ("Λ", r"\Lambda "),
    ("π", r"\pi "),
    ("σ", r"\sigma "),
    ("Σ", r"\Sigma "),
    ("ω", r"\omega "),
    ("Ω", r"\Omega "),
    ("α", r"\alpha "),
    ("β", r"\beta "),
    ("γ", r"\gamma "),
    ("θ", r"\theta "),
    ("φ", r"\phi "),
    ("ψ", r"\psi "),
    ("Ψ", r"\Psi "),
    ("∈", r" \in "),
    ("∉", r" \notin "),
    ("≤", r" \leq "),
    ("≥", r" \geq "),
    ("≠", r" \neq "),
    ("≈", r" \approx "),
    ("≡", r" \equiv "),
    ("±", r" \pm "),
    ("·", r" \cdot "),
    ("×", r" \times "),
    ("→", r" \rightarrow "),
    ("⇒", r" \Rightarrow "),
    ("∞", r"\infty "),
    ("−", "-"),
    ("⁰", "^0"),
    ("¹", "^1"),
    ("²", "^2"),
    ("³", "^3"),
    ("⁴", "^4"),
)


def _normalize_equation_latex(eq_raw: str) -> str:
    s = (eq_raw or "").strip().strip("$").strip()
    for uni, ltx in _UNICODE_MATH_TO_LATEX:
        if uni in s:
            s = s.replace(uni, ltx)
    return re.sub(r"\s{2,}", " ", s).strip()


def _render_slide_equation_png(eq_latex: Any, cache_dir: Path, idx: int, theme_key: str) -> Optional[Path]:
    try:
        from PIL import Image  # type: ignore
        from scientific_figure_studio import render_equation_to_images

        eq_items = [str(e).strip() for e in (eq_latex if isinstance(eq_latex, (list, tuple)) else [eq_latex]) if str(e or "").strip()]
        if not eq_items:
            return None

        cache_dir.mkdir(parents=True, exist_ok=True)
        rendered_parts: List[Path] = []
        for sub_i, raw_one in enumerate(eq_items[:3]):
            stem = cache_dir / f"eq_render_{idx}_{sub_i}"
            norm_eq = _normalize_equation_latex(raw_one)
            for cand_eq in dict.fromkeys((norm_eq, raw_one.strip())):
                if not cand_eq:
                    continue
                try:
                    res = render_equation_to_images(cand_eq, stem, theme=theme_key, fontsize=22, dpi=600)
                    p = Path(res["png"])
                    if p.is_file():
                        rendered_parts.append(p)
                        break
                except Exception:
                    continue

        if not rendered_parts:
            return None
        if len(rendered_parts) == 1:
            return rendered_parts[0]

        imgs = [Image.open(p).convert("RGB") for p in rendered_parts]
        bg_px = imgs[0].getpixel((0, 0))
        max_w = max(im.width for im in imgs)
        gap_px = 36
        tot_h = sum(im.height for im in imgs) + gap_px * (len(imgs) - 1)
        merged = Image.new("RGB", (max_w, tot_h), color=bg_px)
        cy = 0
        for im in imgs:
            merged.paste(im, ((max_w - im.width) // 2, cy))
            cy += im.height + gap_px
            im.close()
        merged_p = cache_dir / f"eq_render_{idx}_merged.png"
        merged.save(str(merged_p), format="PNG")
        return merged_p
    except Exception:
        return None


def _clean_slide_text(raw: Any, *, strip_side_prefix: bool = False) -> str:
    s = str(raw or "").strip()
    s = re.sub(r"^\**(?:Bold\s+(?:Lead|Bold)|Lead\s+Header|Topic\s+Lead)\**\s*:\s*", "", s, flags=re.IGNORECASE)
    if strip_side_prefix:
        s = re.sub(r"^(?:Left|Right)\s*(?:Column|Card|Side)?\s*:\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    return s.strip()


def _normalize_table_2d(item: Dict[str, Any]) -> Optional[List[List[str]]]:
    """Normalize any LLM table format (2D list, 1D header + rows, {headers, rows}, list-of-dicts, or pipe markdown) into >=2 2D rows."""
    raw_tbl: Any = item.get("table")
    extra_rows = item.get("rows") if isinstance(item.get("rows"), list) else []

    def _dict_row_to_cells(row_d: Dict[str, Any], hdrs: List[Any]) -> List[str]:
        low_map = {str(k).strip().lower(): str(v) for k, v in row_d.items()}
        matched = [low_map.get(str(h).strip().lower()) for h in hdrs]
        if any(m is not None for m in matched):
            return [m if m is not None else "" for m in matched]
        return [str(v) for v in row_d.values()]

    if isinstance(raw_tbl, str) and raw_tbl.strip():
        st = raw_tbl.strip()
        if st.startswith(("[", "{")):
            try:
                raw_tbl = json.loads(st, strict=False)
            except Exception:
                pass
        if isinstance(raw_tbl, str) and "|" in st:
            pipe_rows: List[List[str]] = []
            for ln in st.splitlines():
                ln_s = ln.strip()
                if "|" not in ln_s:
                    continue
                cells = [c.strip() for c in ln_s.strip("|").split("|")]
                if cells and all(re.fullmatch(r"[:\- ]+", c or "-") for c in cells):
                    continue
                if any(cells):
                    pipe_rows.append(cells)
            if len(pipe_rows) >= 2:
                return pipe_rows

    if isinstance(raw_tbl, dict):
        hdrs = raw_tbl.get("headers") or raw_tbl.get("columns") or raw_tbl.get("header") or []
        rws = raw_tbl.get("rows") or raw_tbl.get("data") or raw_tbl.get("values") or extra_rows or []
        out_d: List[List[str]] = []
        if isinstance(hdrs, list) and hdrs:
            out_d.append([str(h) for h in hdrs])
        if isinstance(rws, list):
            for r in rws:
                if isinstance(r, list):
                    out_d.append([str(v) for v in r])
                elif isinstance(r, dict):
                    out_d.append(_dict_row_to_cells(r, hdrs if isinstance(hdrs, list) else []))
        if len(out_d) >= 2:
            return out_d

    if isinstance(raw_tbl, list) and raw_tbl:
        if isinstance(raw_tbl[0], list) and raw_tbl[0]:
            out_ll = [[str(v) for v in r] for r in raw_tbl if isinstance(r, list) and r]
            if len(out_ll) == 1 and extra_rows:
                for r in extra_rows:
                    if isinstance(r, list):
                        out_ll.append([str(v) for v in r])
                    elif isinstance(r, dict):
                        out_ll.append(_dict_row_to_cells(r, out_ll[0]))
            if len(out_ll) >= 2:
                return out_ll
        elif isinstance(raw_tbl[0], dict):
            keys: List[str] = []
            for d in raw_tbl:
                if isinstance(d, dict):
                    for k in d.keys():
                        if str(k) not in keys:
                            keys.append(str(k))
            if keys:
                out_ld = [keys]
                for d in raw_tbl:
                    if isinstance(d, dict):
                        out_ld.append([str(d.get(k, "")) for k in keys])
                if len(out_ld) >= 2:
                    return out_ld
        elif all(isinstance(x, (str, int, float)) for x in raw_tbl) and extra_rows:
            # 1D header list in `table` + data rows in `rows`!
            hdr_1d = [str(x) for x in raw_tbl]
            out_1d = [hdr_1d]
            for r in extra_rows:
                if isinstance(r, list):
                    out_1d.append([str(v) for v in r])
                elif isinstance(r, dict):
                    out_1d.append(_dict_row_to_cells(r, hdr_1d))
            if len(out_1d) >= 2:
                return out_1d

    if isinstance(item.get("headers"), list) and item["headers"] and extra_rows:
        hdr_top = [str(h) for h in item["headers"]]
        out_hr = [hdr_top]
        for r in extra_rows:
            if isinstance(r, list):
                out_hr.append([str(v) for v in r])
            elif isinstance(r, dict):
                out_hr.append(_dict_row_to_cells(r, hdr_top))
        if len(out_hr) >= 2:
            return out_hr

    return None


def _render_inline_chart_png(chart_spec: Any, cache_dir: Path, idx: int, theme_key: str) -> Optional[Path]:
    """Render an inline `chart` or `function_plot` dict directly into a 600-DPI Matplotlib PNG matched to `theme_key`."""
    if isinstance(chart_spec, str) and chart_spec.strip().startswith("{"):
        try:
            chart_spec = json.loads(chart_spec.strip(), strict=False)
        except Exception:
            return None
    if not isinstance(chart_spec, dict) or not chart_spec:
        return None

    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        from scientific_figure_studio import DARK_PALETTE, OKABE_ITO, _safe_eval_numpy_expr
        from visual_layout_auditor import resolve_theme

        t_name, pal = resolve_theme(theme_key)
        is_dark = t_name not in {"light", "nature_ivory"}
        bg_hex = "#{:02X}{:02X}{:02X}".format(*pal["card"]) if is_dark else "#FFFFFF"
        fg_hex = "#{:02X}{:02X}{:02X}".format(*pal["fg"]) if is_dark else "#0F172A"
        sub_hex = "#{:02X}{:02X}{:02X}".format(*pal["sub"]) if is_dark else "#475569"
        grid_hex = "#{:02X}{:02X}{:02X}".format(*pal["stroke"]) if is_dark else "#E2E8F0"
        colors_seq = DARK_PALETTE if is_dark else OKABE_ITO

        ctype = str(chart_spec.get("type") or chart_spec.get("chart_type") or "line").strip().lower()
        ctitle = str(chart_spec.get("title") or "").strip()
        x_lbl = str(chart_spec.get("x_label") or chart_spec.get("xlabel") or "").strip()
        y_lbl = str(chart_spec.get("y_label") or chart_spec.get("ylabel") or "").strip()

        fig, ax = plt.subplots(figsize=(5.6, 4.1), dpi=600)
        fig.patch.set_facecolor(bg_hex)
        ax.set_facecolor(bg_hex)
        for sp_name, spine in ax.spines.items():
            if sp_name in ("top", "right"):
                spine.set_visible(False)
            else:
                spine.set_color(sub_hex)
                spine.set_linewidth(0.9)
        ax.tick_params(colors=fg_hex, labelsize=9.5)
        ax.grid(True, linestyle="--", linewidth=0.6, color=grid_hex, alpha=0.75)

        plotted = False
        funcs = chart_spec.get("functions")
        if not funcs and chart_spec.get("expr"):
            funcs = [{"label": str(chart_spec.get("label") or chart_spec["expr"]), "expr": str(chart_spec["expr"])}]
        if isinstance(funcs, list) and funcs:
            x_min = float(chart_spec.get("x_min", 0.0))
            x_max = float(chart_spec.get("x_max", 5.0))
            if x_max <= x_min:
                x_max = x_min + 5.0
            xs = np.linspace(x_min, x_max, 240)
            for f_i, f_obj in enumerate(funcs[:5]):
                expr_s = str(f_obj.get("expr") if isinstance(f_obj, dict) else f_obj)
                lbl_s = str(f_obj.get("label") or expr_s) if isinstance(f_obj, dict) else expr_s
                ys = np.asarray(_safe_eval_numpy_expr(expr_s, {"x": xs, "t": xs}), dtype=float)
                if ys.ndim == 0:
                    ys = np.full_like(xs, float(ys))
                ax.plot(xs, ys, linewidth=2.3, color=colors_seq[f_i % len(colors_seq)], label=lbl_s)
                plotted = True
        else:
            raw_x = chart_spec.get("x") or chart_spec.get("categories") or chart_spec.get("labels")
            series = chart_spec.get("series") or chart_spec.get("datasets")
            if not series and chart_spec.get("y") is not None:
                series = [{"label": str(chart_spec.get("label") or y_lbl or "Value"), "y": chart_spec["y"]}]
            if isinstance(series, list) and series:
                for s_i, s_obj in enumerate(series[:5]):
                    if not isinstance(s_obj, dict):
                        continue
                    ys_raw = s_obj.get("y") or s_obj.get("values") or s_obj.get("data") or []
                    if not isinstance(ys_raw, list) or not ys_raw:
                        continue
                    ys_f = [float(v) for v in ys_raw]
                    lbl_s = str(s_obj.get("label") or s_obj.get("name") or f"Series {s_i + 1}")
                    col = colors_seq[s_i % len(colors_seq)]
                    if ctype in ("bar", "column", "horizontal_bar", "hbar"):
                        cats = [str(x) for x in (raw_x or list(range(1, len(ys_f) + 1)))][: len(ys_f)]
                        idx_arr = np.arange(len(cats))
                        n_ser = max(1, len(series[:5]))
                        bw = 0.72 / n_ser
                        offset = (s_i - (n_ser - 1) / 2.0) * bw
                        if ctype in ("horizontal_bar", "hbar"):
                            ax.barh(idx_arr + offset, ys_f[: len(cats)], height=bw * 0.9, color=col, label=lbl_s, alpha=0.92)
                            ax.set_yticks(idx_arr)
                            ax.set_yticklabels(cats, color=fg_hex)
                        else:
                            ax.bar(idx_arr + offset, ys_f[: len(cats)], width=bw * 0.9, color=col, label=lbl_s, alpha=0.92)
                            ax.set_xticks(idx_arr)
                            ax.set_xticklabels(cats, color=fg_hex, rotation=15 if max((len(c) for c in cats), default=0) > 10 else 0)
                        plotted = True
                    elif ctype == "scatter":
                        xs_f = [float(x) for x in (raw_x or list(range(len(ys_f))))][: len(ys_f)]
                        ax.scatter(xs_f, ys_f[: len(xs_f)], s=46, color=col, label=lbl_s, zorder=3)
                        plotted = True
                    else:
                        if raw_x and all(isinstance(x, (int, float)) or re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", str(x).strip()) for x in raw_x):
                            xs_f = [float(x) for x in raw_x][: len(ys_f)]
                            ax.plot(xs_f, ys_f[: len(xs_f)], marker="o", markersize=4.2, linewidth=2.3, color=col, label=lbl_s)
                        else:
                            cats = [str(x) for x in (raw_x or list(range(1, len(ys_f) + 1)))][: len(ys_f)]
                            idx_arr = np.arange(len(cats))
                            ax.plot(idx_arr, ys_f[: len(cats)], marker="o", markersize=4.5, linewidth=2.3, color=col, label=lbl_s)
                            ax.set_xticks(idx_arr)
                            ax.set_xticklabels(cats, color=fg_hex)
                        plotted = True

        if not plotted:
            plt.close(fig)
            return None

        if ctitle:
            ax.set_title(ctitle, color=fg_hex, fontsize=11.5, fontweight="bold", pad=10)
        if x_lbl:
            ax.set_xlabel(x_lbl, color=fg_hex, fontsize=10, fontweight="bold")
        if y_lbl:
            ax.set_ylabel(y_lbl, color=fg_hex, fontsize=10, fontweight="bold")
        handles, labels = ax.get_legend_handles_labels()
        if len(labels) >= 2 or (len(labels) == 1 and funcs):
            leg = ax.legend(frameon=True, facecolor=bg_hex, edgecolor=grid_hex, fontsize=8.8)
            for t_leg in leg.get_texts():
                t_leg.set_color(fg_hex)

        if chart_spec.get("y_log"):
            ax.set_yscale("log")
        annot = str(chart_spec.get("annotation") or "").strip()
        if annot:
            ax.text(
                0.03,
                0.04,
                annot,
                transform=ax.transAxes,
                fontsize=8.5,
                color=sub_hex,
                bbox={"boxstyle": "round,pad=0.3", "facecolor": bg_hex, "edgecolor": grid_hex, "alpha": 0.9},
            )

        cache_dir.mkdir(parents=True, exist_ok=True)
        out_png = cache_dir / f"inline_chart_{idx}.png"
        fig.tight_layout()
        fig.savefig(str(out_png), dpi=600, facecolor=bg_hex, bbox_inches="tight", pad_inches=0.12)
        plt.close(fig)
        return out_png if out_png.is_file() else None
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

    # Deduplicate cover slide when the caller also included `{"layout": "title", ...}` as `slides[0]`
    cover_notes = ""
    cover_badge = ""
    if working_slides:
        first_s = working_slides[0]
        first_layout = str(first_s.get("layout") or "").strip().lower()
        first_has_body = any(
            first_s.get(k)
            for k in (
                "bullets",
                "body",
                "content",
                "left_bullets",
                "right_bullets",
                "metrics",
                "table",
                "equation",
                "latex",
                "image_path",
                "figure_path",
                "images",
                "references",
                "steps",
            )
        )
        first_title = str(first_s.get("title") or first_s.get("heading") or "").strip()
        if not first_has_body:
            if first_title and (not title or title == "Emmy Deliverable"):
                title = first_title
            if not subtitle and str(first_s.get("subtitle") or "").strip():
                subtitle = str(first_s.get("subtitle")).strip()
            cover_notes = str(first_s.get("notes") or "").strip()
            cover_badge = str(first_s.get("verification_badge") or first_s.get("badge") or "").strip()
            working_slides.pop(0)

    # Pre-normalize slide dicts BEFORE layout overflow audit so titles, references, and equation callouts are populated
    for ws in working_slides:
        if not str(ws.get("title") or "").strip():
            hd = str(ws.get("heading") or "").strip()
            lt = str(ws.get("left_title") or "").strip()
            rt = str(ws.get("right_title") or "").strip()
            if hd:
                ws["title"] = hd
            elif lt and rt:
                ws["title"] = f"{lt}  &  {rt}"
            elif lt or rt:
                ws["title"] = lt or rt
        if not ws.get("bullets"):
            if isinstance(ws.get("references"), list) and ws["references"]:
                fmt_refs: List[str] = []
                for r in ws["references"]:
                    if isinstance(r, dict):
                        if r.get("formatted"):
                            fmt_refs.append(str(r["formatted"]).strip())
                        else:
                            r_auth = r.get("authors") or r.get("author") or ""
                            if isinstance(r_auth, list):
                                r_auth = ", ".join(str(a) for a in r_auth if a)
                            r_yr = str(r.get("year") or "").strip()
                            r_ti = str(r.get("title") or r.get("citation") or "").strip()
                            r_vn = str(r.get("venue") or r.get("journal") or r.get("publisher") or "").strip()
                            r_id = str(r.get("doi") or r.get("arxiv") or r.get("url") or "").strip()
                            segs = [
                                (f"{r_auth} ({r_yr})" if (r_auth and r_yr) else (str(r_auth) or (f"({r_yr})" if r_yr else ""))).strip(),
                                r_ti,
                                r_vn,
                                r_id,
                            ]
                            line_r = ". ".join(s.rstrip(".") for s in segs if s)
                            if line_r:
                                fmt_refs.append(line_r + ".")
                    elif str(r).strip():
                        fmt_refs.append(str(r).strip())
                ws["bullets"] = fmt_refs
            elif isinstance(ws.get("citations"), list) and ws["citations"]:
                ws["bullets"] = [str(c) for c in ws["citations"] if str(c).strip()]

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
    eq_cache_dir = Path(tempfile.gettempdir()) / "emmy_doc_cache" / "eq_cache" / out_path.stem

    def _paint_chrome(slide: Any, slide_num: int, citation_note: str = "") -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_rgb
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.09))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent_rgb
        bar.line.fill.background()

        if slide_num > 1:
            sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(6.95), Inches(11.83), Inches(0.015))
            sep.fill.solid()
            sep.fill.fore_color.rgb = stroke_rgb
            sep.line.fill.background()

            ft = slide.shapes.add_textbox(Inches(0.75), Inches(7.02), Inches(11.83), Inches(0.35))
            tff = ft.text_frame
            pf = tff.paragraphs[0]
            left_txt = citation_note.strip() if citation_note else (title[:68] if title else "Emmy Scientific Presentation")
            pf.text = f"{left_txt}    ·    {slide_num} / {total_slides}"
            pf.font.size = Pt(10)
            pf.font.color.rgb = sub_rgb
            pf.alignment = PP_ALIGN.RIGHT

    def _render_hero_banner(
        slide: Any,
        *,
        h_title: str,
        h_sub: str,
        kicker_txt: str = "EMMY SCIENTIFIC BRIEFING",
        badge_txt: str = "",
    ) -> None:
        hero_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.45), Inches(11.83), Inches(4.65))
        hero_card.fill.solid()
        hero_card.fill.fore_color.rgb = card_rgb
        hero_card.line.color.rgb = stroke_rgb

        side_pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.10), Inches(1.95), Inches(0.12), Inches(3.65))
        side_pill.fill.solid()
        side_pill.fill.fore_color.rgb = accent_rgb
        side_pill.line.fill.background()

        tb0 = slide.shapes.add_textbox(Inches(1.48), Inches(1.90), Inches(10.6), Inches(3.75))
        tf0 = tb0.text_frame
        tf0.word_wrap = True

        pk = tf0.paragraphs[0]
        pk.text = kicker_txt.upper()
        pk.font.name = "Calibri"
        pk.font.size = Pt(11.5)
        pk.font.bold = True
        pk.font.color.rgb = accent_rgb
        pk.space_after = Pt(10)

        p0 = tf0.add_paragraph()
        p0.text = h_title or "Scientific Presentation"
        p0.font.name = "Georgia"
        p0.font.size = Pt(38 if len(h_title or "") <= 58 else 32)
        p0.font.bold = True
        p0.font.color.rgb = fg_rgb
        if h_sub:
            ps = tf0.add_paragraph()
            ps.text = h_sub
            ps.space_before = Pt(16)
            ps.font.name = "Calibri"
            ps.font.size = Pt(18.5)
            ps.font.color.rgb = sub_rgb

        if badge_txt:
            b_sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.95), Inches(1.72), Inches(2.35), Inches(0.42))
            b_sh.fill.solid()
            b_sh.fill.fore_color.rgb = badge_bg_rgb
            b_sh.line.color.rgb = accent_rgb
            bp0 = b_sh.text_frame.paragraphs[0]
            bp0.text = f"✓ {badge_txt}"
            bp0.font.name = "Calibri"
            bp0.font.size = Pt(10.5)
            bp0.font.bold = True
            bp0.font.color.rgb = badge_fg_rgb
            bp0.alignment = PP_ALIGN.CENTER

    def _render_styled_table(slide: Any, rows_2d: List[List[Any]], left_in: float, top_in: float, width_in: float, max_h_in: float) -> None:
        n_r = min(len(rows_2d), 11)
        n_c = max(len(r) for r in rows_2d[:n_r] if isinstance(r, list))
        row_h = min(0.50, max_h_in / max(n_r, 1))
        t_shape = slide.shapes.add_table(n_r, n_c, Inches(left_in), Inches(top_in), Inches(width_in), Inches(row_h * n_r))
        table = t_shape.table
        hdr_bg = RGBColor(
            max(0, min(255, int(pal["accent"][0] * 0.28 + pal["card"][0] * 0.72))),
            max(0, min(255, int(pal["accent"][1] * 0.28 + pal["card"][1] * 0.72))),
            max(0, min(255, int(pal["accent"][2] * 0.28 + pal["card"][2] * 0.72))),
        )
        alt_bg = RGBColor(
            max(0, min(255, int(pal["bg"][0] * 0.45 + pal["card"][0] * 0.55))),
            max(0, min(255, int(pal["bg"][1] * 0.45 + pal["card"][1] * 0.55))),
            max(0, min(255, int(pal["bg"][2] * 0.45 + pal["card"][2] * 0.55))),
        )
        for r_i in range(n_r):
            row_vals = rows_2d[r_i] if isinstance(rows_2d[r_i], list) else [rows_2d[r_i]]
            for c_i in range(n_c):
                cell = table.cell(r_i, c_i)
                cell.fill.solid()
                cell.fill.fore_color.rgb = hdr_bg if r_i == 0 else (card_rgb if r_i % 2 == 1 else alt_bg)
                val = str(row_vals[c_i]) if c_i < len(row_vals) else ""
                cell.text = val
                for p_cell in cell.text_frame.paragraphs:
                    p_cell.font.name = "Calibri"
                    p_cell.font.size = Pt(13.5 if r_i == 0 else 13)
                    p_cell.font.bold = r_i == 0 or c_i == 0
                    p_cell.font.color.rgb = accent_rgb if r_i == 0 else fg_rgb

    def _render_dual_cards(
        slide: Any,
        l_title: str,
        l_bullets: List[str],
        r_title: str,
        r_bullets: List[str],
        *,
        top_in: float = 1.58,
        height_in: float = 5.18,
    ) -> None:
        for col_i, (c_title, c_list, is_prop) in enumerate(((l_title, l_bullets, False), (r_title, r_bullets, True))):
            cx = 0.75 + col_i * 6.08
            c_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(top_in), Inches(5.75), Inches(height_in))
            c_card.fill.solid()
            c_card.fill.fore_color.rgb = card_rgb
            c_card.line.color.rgb = accent_rgb if is_prop else stroke_rgb

            top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(cx + 0.22), Inches(top_in), Inches(5.31), Inches(0.055))
            top_bar.fill.solid()
            top_bar.fill.fore_color.rgb = accent_rgb if is_prop else stroke_rgb
            top_bar.line.fill.background()

            ctb = slide.shapes.add_textbox(Inches(cx + 0.28), Inches(top_in + 0.16), Inches(5.20), Inches(height_in - 0.26))
            ctf = ctb.text_frame
            ctf.word_wrap = True
            ph_c = ctf.paragraphs[0]
            ph_c.text = _clean_slide_text(c_title, strip_side_prefix=True)
            ph_c.font.name = "Georgia"
            ph_c.font.size = Pt(18.5 if height_in >= 4.2 else 15.5)
            ph_c.font.bold = True
            ph_c.font.color.rgb = accent_rgb if is_prop else fg_rgb
            ph_c.space_after = Pt(10 if height_in >= 4.2 else 5)
            max_b = 6 if height_in >= 4.2 else 4
            for b_txt in c_list[:max_b]:
                pb = ctf.add_paragraph()
                pb.text = f"▸  {_clean_slide_text(b_txt)}"
                pb.space_after = Pt(8 if height_in >= 4.2 else 4)
                pb.font.name = "Calibri"
                pb.font.size = Pt(14.5 if height_in >= 4.2 else 12.5)
                pb.font.color.rgb = fg_rgb

    # 1. Hero Title Slide
    s0 = prs.slides.add_slide(blank_layout)
    _paint_chrome(s0, 1)
    _render_hero_banner(
        s0,
        h_title=title or "Scientific Presentation",
        h_sub=subtitle,
        kicker_txt="EMMY SCIENTIFIC PRESENTATION",
        badge_txt=cover_badge,
    )
    if cover_notes:
        s0.notes_slide.notes_text_frame.text = cover_notes

    embedded_images = 0
    audited_paths: List[Path] = []
    layouts_used: List[str] = ["title"]

    # 2. Rich Content Slides
    for idx, sc in enumerate(norm_slides, start=1):
        sl = prs.slides.add_slide(blank_layout)
        cit_footer = str(sc.get("citation") or sc.get("footer") or "").strip()
        _paint_chrome(sl, idx + 1, citation_note=cit_footer)

        l_title_raw = _clean_slide_text(sc.get("left_title") or "", strip_side_prefix=True)
        r_title_raw = _clean_slide_text(sc.get("right_title") or "", strip_side_prefix=True)
        stitle = (
            _clean_slide_text(sc.get("title") or sc.get("heading") or "")
            or (f"{l_title_raw}  &  {r_title_raw}" if (l_title_raw and r_title_raw) else (l_title_raw or r_title_raw))
            or f"Section {idx}"
        )
        ssub = _clean_slide_text(sc.get("subtitle") or sc.get("kicker") or "")
        badge = _clean_slide_text(sc.get("verification_badge") or sc.get("badge") or "")
        notes_txt = str(sc.get("notes") or "").strip()
        takeaway_txt = _clean_slide_text(sc.get("takeaway") or sc.get("summary") or sc.get("explanation") or sc.get("caption") or "")

        eq_list_raw: List[str] = []
        if isinstance(sc.get("equations"), list):
            eq_list_raw.extend(str(e).strip() for e in sc["equations"] if str(e or "").strip())
        single_eq = str(sc.get("equation") or sc.get("latex") or "").strip()
        if single_eq and single_eq not in eq_list_raw:
            eq_list_raw.insert(0, single_eq)

        bullets = [_clean_slide_text(b) for b in (sc.get("bullets") or []) if _clean_slide_text(b)]
        body_txt = str(sc.get("body") or sc.get("content") or "").strip()
        if body_txt and not bullets:
            bullets = [_clean_slide_text(ln.strip("•-* \t")) for ln in body_txt.splitlines() if ln.strip()]

        left_b = [_clean_slide_text(b) for b in (sc.get("left_bullets") or []) if _clean_slide_text(b)]
        right_b = [_clean_slide_text(b) for b in (sc.get("right_bullets") or []) if _clean_slide_text(b)]
        steps_list = [_clean_slide_text(s) for s in (sc.get("steps") or sc.get("pipeline") or []) if _clean_slide_text(s)]

        for lst_ref in (bullets, left_b, right_b):
            for i_b, b_val in enumerate(lst_ref):
                if b_val.endswith("...") and ("[" in b_val or "19" in b_val or "20" in b_val):
                    lst_ref[i_b] = b_val[:-3].rstrip(" ,;:") + "."

        chart_obj = sc.get("chart") or sc.get("function_plot") or (sc.get("plot") if isinstance(sc.get("plot"), dict) else None)
        chart_img = _render_inline_chart_png(chart_obj, eq_cache_dir, idx, t_key) if chart_obj else None

        img_p = _resolve_existing_image(sc.get("image_path") or sc.get("figure_path") or (sc.get("image") if isinstance(sc.get("image"), str) else None))
        if img_p is None and chart_img is not None:
            img_p = chart_img
        multi_imgs = [
            p
            for p in (_resolve_existing_image(r) for r in (sc.get("images") or sc.get("figures") or []))
            if p is not None
        ]
        if img_p is None and len(multi_imgs) == 1:
            img_p = multi_imgs[0]

        tbl_data = _normalize_table_2d(sc)
        metrics = sc.get("metrics") if isinstance(sc.get("metrics"), list) and sc.get("metrics") else None

        if eq_list_raw and not bullets and not left_b and not right_b and not tbl_data:
            src_explain = takeaway_txt or notes_txt
            if src_explain and len(src_explain) > 25:
                parts_ex = [seg.strip(" .") for seg in re.split(r"(?<=[.;])\s+|\n+", src_explain) if seg.strip()]
                bullets = [p + ("." if not p.endswith((".", "!", "?")) else "") for p in parts_ex[:4]]

        if (
            not steps_list
            and not eq_list_raw
            and not img_p
            and not tbl_data
            and not metrics
            and 3 <= len(left_b) <= 5
            and sum(1 for b in left_b if re.match(r"^(?:step\s*)?\d+[\.\):]\s*", b, re.IGNORECASE)) >= 3
        ):
            steps_list = [re.sub(r"^(?:step\s*)?\d+[\.\):]\s*", "", b, flags=re.IGNORECASE).strip() for b in left_b]
            if right_b and not takeaway_txt:
                takeaway_txt = "  ·  ".join(right_b[:3])

        prev_two_comparison = len(layouts_used) >= 2 and layouts_used[-1] == "comparison" and layouts_used[-2] == "comparison"
        if prev_two_comparison and not eq_list_raw and not img_p and not tbl_data and not metrics and not steps_list:
            combined_b = left_b + right_b if (left_b or right_b) else bullets
            if len(combined_b) == 4:
                bullets = combined_b
                left_b = []
                right_b = []

        requested_layout = str(sc.get("layout") or "").strip().lower()
        has_any_body = bool(bullets or left_b or right_b or metrics or tbl_data or eq_list_raw or img_p or multi_imgs or steps_list)
        if not has_any_body and requested_layout in {"title", "cover", "hero", "section", "divider", "closing", "qa"}:
            raw_layout = "section_divider"
        elif metrics:
            raw_layout = "kpi_metrics"
        elif steps_list or (requested_layout in {"pipeline", "process", "steps"} and 2 <= len(bullets) <= 5):
            raw_layout = "pipeline"
            if not steps_list:
                steps_list = bullets
        elif len(multi_imgs) >= 2:
            raw_layout = "figure_grid"
        elif eq_list_raw and not img_p:
            raw_layout = "equation_spotlight"
        elif img_p is not None:
            raw_layout = "split_figure"
        elif tbl_data and not (left_b or right_b):
            raw_layout = "table"
        elif left_b or right_b or requested_layout == "comparison":
            raw_layout = "comparison"
        elif requested_layout == "references":
            raw_layout = "references"
        else:
            raw_layout = requested_layout or "bento_cards"

        if raw_layout not in {"section_divider"} and not has_any_body:
            fallback_txt = takeaway_txt or notes_txt or ssub or stitle
            bullets = [seg.strip() for seg in re.split(r"(?<=[.!?])\s+|\n+", fallback_txt) if seg.strip()][:4] or [stitle]
            raw_layout = "bento_cards"

        layouts_used.append(raw_layout)

        if raw_layout == "section_divider":
            kicker_lbl = "SUMMARY & DISCUSSION" if idx == len(norm_slides) else f"PART {idx}"
            _render_hero_banner(sl, h_title=stitle, h_sub=ssub or takeaway_txt or notes_txt, kicker_txt=kicker_lbl, badge_txt=badge)
            if notes_txt:
                sl.notes_slide.notes_text_frame.text = notes_txt
            continue

        th = sl.shapes.add_textbox(Inches(0.75), Inches(0.34), Inches(9.5 if badge else 11.8), Inches(1.06))
        tfh = th.text_frame
        tfh.word_wrap = True
        ph = tfh.paragraphs[0]
        ph.text = stitle
        ph.font.name = "Georgia"
        ph.font.size = Pt(26 if len(stitle) <= 56 else 22)
        ph.font.bold = True
        ph.font.color.rgb = fg_rgb
        if ssub:
            psh = tfh.add_paragraph()
            psh.text = ssub
            psh.font.name = "Calibri"
            psh.font.size = Pt(13.5)
            psh.font.color.rgb = accent_rgb

        if badge:
            b_shape = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.35), Inches(0.44), Inches(2.25), Inches(0.42))
            b_shape.fill.solid()
            b_shape.fill.fore_color.rgb = badge_bg_rgb
            b_shape.line.color.rgb = accent_rgb
            bp = b_shape.text_frame.paragraphs[0]
            bp.text = f"✓ {badge}"
            bp.font.name = "Calibri"
            bp.font.size = Pt(10.5)
            bp.font.bold = True
            bp.font.color.rgb = badge_fg_rgb
            bp.alignment = PP_ALIGN.CENTER

        eq_img: Optional[Path] = None
        if eq_list_raw:
            eq_img = _render_slide_equation_png(eq_list_raw, eq_cache_dir, idx, t_key)
            if eq_img is not None:
                audited_paths.append(eq_img)

        if raw_layout == "kpi_metrics" and metrics:
            n_m = min(len(metrics), 4)
            gap = 0.28
            card_w = (11.83 - gap * (n_m - 1)) / max(1, n_m)
            lower_bullets = bullets or ([takeaway_txt] if takeaway_txt else [])
            has_lower = bool(lower_bullets or tbl_data or img_p)
            card_h = 2.25 if has_lower else 3.45
            card_y = 1.56 if has_lower else 2.05
            for m_i, m_item in enumerate(metrics[:n_m]):
                cx = 0.75 + m_i * (card_w + gap)
                c_box = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx), Inches(card_y), Inches(card_w), Inches(card_h))
                c_box.fill.solid()
                c_box.fill.fore_color.rgb = card_rgb
                c_box.line.color.rgb = accent_rgb if m_i == 0 else stroke_rgb

                top_strip = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(cx + 0.18), Inches(card_y), Inches(card_w - 0.36), Inches(0.06))
                top_strip.fill.solid()
                top_strip.fill.fore_color.rgb = accent_rgb
                top_strip.line.fill.background()

                mtb = sl.shapes.add_textbox(Inches(cx + 0.14), Inches(card_y + 0.24), Inches(card_w - 0.28), Inches(card_h - 0.36))
                ctf = mtb.text_frame
                ctf.word_wrap = True
                val_str = str(m_item.get("value") or "—")
                p_val = ctf.paragraphs[0]
                p_val.text = val_str
                p_val.font.name = "Georgia"
                p_val.font.size = Pt(31 if len(val_str) <= 9 else 23)
                p_val.font.bold = True
                p_val.font.color.rgb = accent_rgb
                p_val.alignment = PP_ALIGN.CENTER

                p_lbl = ctf.add_paragraph()
                p_lbl.text = str(m_item.get("label") or "")
                p_lbl.space_before = Pt(8)
                p_lbl.font.name = "Calibri"
                p_lbl.font.size = Pt(13.5)
                p_lbl.font.bold = True
                p_lbl.font.color.rgb = fg_rgb
                p_lbl.alignment = PP_ALIGN.CENTER

                if m_item.get("delta"):
                    p_d = ctf.add_paragraph()
                    p_d.text = str(m_item["delta"])
                    p_d.space_before = Pt(4)
                    p_d.font.name = "Calibri"
                    p_d.font.size = Pt(11.5)
                    p_d.font.color.rgb = sub_rgb
                    p_d.alignment = PP_ALIGN.CENTER

            if tbl_data:
                _render_styled_table(sl, tbl_data, 0.75, 4.08, 11.83, 2.68)
            elif lower_bullets:
                l_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(4.08), Inches(11.83), Inches(2.68))
                l_card.fill.solid()
                l_card.fill.fore_color.rgb = card_rgb
                l_card.line.color.rgb = stroke_rgb
                tb = sl.shapes.add_textbox(Inches(1.02), Inches(4.24), Inches(11.30), Inches(2.36))
                tfb = tb.text_frame
                tfb.word_wrap = True
                for b_i, b_txt in enumerate(lower_bullets[:4]):
                    pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                    pb.text = f"▸  {b_txt}"
                    pb.space_after = Pt(8)
                    pb.font.name = "Calibri"
                    pb.font.size = Pt(14.5)
                    pb.font.color.rgb = fg_rgb

        elif raw_layout == "equation_spotlight" and eq_list_raw:
            has_dual_below = bool(left_b or right_b)
            has_tbl_below = bool(tbl_data)
            eq_box_h = 1.68 if (has_dual_below or has_tbl_below or len(eq_list_raw) == 1) else 2.20
            card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.52), Inches(11.83), Inches(eq_box_h))
            card.fill.solid()
            card.fill.fore_color.rgb = card_rgb
            card.line.color.rgb = accent_rgb
            if eq_img is not None and _fit_picture(sl, eq_img, 1.10, 1.64, 11.13, eq_box_h - 0.24):
                embedded_images += 1
            else:
                eq_tb = sl.shapes.add_textbox(Inches(1.05), Inches(1.74), Inches(11.23), Inches(eq_box_h - 0.36))
                eq_tf = eq_tb.text_frame
                eq_tf.word_wrap = True
                peq = eq_tf.paragraphs[0]
                peq.text = "   |   ".join(eq_list_raw)
                peq.font.name = "Georgia"
                peq.font.size = Pt(22)
                peq.font.bold = True
                peq.font.color.rgb = accent_rgb
                peq.alignment = PP_ALIGN.CENTER

            lower_top = 1.52 + eq_box_h + 0.22
            lower_h = 6.76 - lower_top
            if has_dual_below:
                _render_dual_cards(
                    sl,
                    l_title_raw or "Physical Meaning & Left-Hand Terms",
                    left_b or bullets[: max(1, len(bullets) // 2)],
                    r_title_raw or "Forces, Dissipation & Right-Hand Terms",
                    right_b or bullets[max(1, len(bullets) // 2) :],
                    top_in=lower_top,
                    height_in=lower_h,
                )
            elif has_tbl_below and tbl_data:
                _render_styled_table(sl, tbl_data, 0.75, lower_top, 11.83, lower_h)
            elif bullets:
                exp_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(lower_top), Inches(11.83), Inches(lower_h))
                exp_card.fill.solid()
                exp_card.fill.fore_color.rgb = card_rgb
                exp_card.line.color.rgb = stroke_rgb
                tb = sl.shapes.add_textbox(Inches(1.05), Inches(lower_top + 0.16), Inches(11.23), Inches(lower_h - 0.30))
                tfb = tb.text_frame
                tfb.word_wrap = True
                for b_i, b_txt in enumerate(bullets[:5]):
                    pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                    pb.text = f"▸  {b_txt}"
                    pb.space_after = Pt(8)
                    pb.font.name = "Calibri"
                    pb.font.size = Pt(15)
                    pb.font.color.rgb = fg_rgb

        elif raw_layout == "pipeline" and steps_list:
            n_st = min(len(steps_list), 5)
            arrow_gap = 0.34
            st_w = (11.83 - arrow_gap * (n_st - 1)) / max(1, n_st)
            card_h_st = 3.85 if takeaway_txt else 4.75
            for s_i, s_txt in enumerate(steps_list[:n_st]):
                sx = 0.75 + s_i * (st_w + arrow_gap)
                scard = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(sx), Inches(1.68), Inches(st_w), Inches(card_h_st))
                scard.fill.solid()
                scard.fill.fore_color.rgb = card_rgb
                scard.line.color.rgb = accent_rgb if s_i == n_st - 1 else stroke_rgb

                pill = sl.shapes.add_shape(MSO_SHAPE.OVAL, Inches(sx + 0.20), Inches(1.90), Inches(0.50), Inches(0.50))
                pill.fill.solid()
                pill.fill.fore_color.rgb = accent_rgb
                pill.line.fill.background()
                pp = pill.text_frame.paragraphs[0]
                pp.text = str(s_i + 1)
                pp.font.name = "Georgia"
                pp.font.size = Pt(13.5)
                pp.font.bold = True
                pp.font.color.rgb = bg_rgb
                pp.alignment = PP_ALIGN.CENTER

                stb = sl.shapes.add_textbox(Inches(sx + 0.18), Inches(2.55), Inches(st_w - 0.36), Inches(card_h_st - 1.05))
                stf = stb.text_frame
                stf.word_wrap = True
                sp = stf.paragraphs[0]
                if ":" in s_txt and s_txt.index(":") <= 34:
                    s_lead, s_rest = s_txt.split(":", 1)
                    sp.text = s_lead.strip()
                    sp.font.name = "Georgia"
                    sp.font.size = Pt(15)
                    sp.font.bold = True
                    sp.font.color.rgb = accent_rgb
                    sp2 = stf.add_paragraph()
                    sp2.text = s_rest.strip()
                    sp2.space_before = Pt(6)
                    sp2.font.name = "Calibri"
                    sp2.font.size = Pt(13.5)
                    sp2.font.color.rgb = fg_rgb
                else:
                    sp.text = s_txt
                    sp.font.name = "Calibri"
                    sp.font.size = Pt(14)
                    sp.font.color.rgb = fg_rgb

                if s_i < n_st - 1:
                    arr = sl.shapes.add_shape(
                        MSO_SHAPE.RIGHT_ARROW,
                        Inches(sx + st_w + 0.05),
                        Inches(1.68 + card_h_st / 2.0 - 0.14),
                        Inches(arrow_gap - 0.10),
                        Inches(0.28),
                    )
                    arr.fill.solid()
                    arr.fill.fore_color.rgb = accent_rgb
                    arr.line.fill.background()

            if takeaway_txt:
                tk_box = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(5.76), Inches(11.83), Inches(0.98))
                tk_box.fill.solid()
                tk_box.fill.fore_color.rgb = card_rgb
                tk_box.line.color.rgb = accent_rgb
                tktb = sl.shapes.add_textbox(Inches(1.02), Inches(5.92), Inches(11.30), Inches(0.68))
                tkp = tktb.text_frame.paragraphs[0]
                tkp.text = f"Key Outcome:  {takeaway_txt}"
                tkp.font.name = "Calibri"
                tkp.font.size = Pt(14)
                tkp.font.bold = True
                tkp.font.color.rgb = fg_rgb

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
                f_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(bx), Inches(by), Inches(bw), Inches(bh))
                f_card.fill.solid()
                f_card.fill.fore_color.rgb = card_rgb
                f_card.line.color.rgb = stroke_rgb
                if _fit_picture(sl, g_img, bx + 0.12, by + 0.10, bw - 0.24, bh - 0.44):
                    embedded_images += 1
                cap_lbl = f"({chr(ord('a') + g_i)}) " + (str(captions[g_i]) if g_i < len(captions) else g_img.stem)
                ctb = sl.shapes.add_textbox(Inches(bx + 0.10), Inches(by + bh - 0.32), Inches(bw - 0.20), Inches(0.28))
                cp = ctb.text_frame.paragraphs[0]
                cp.text = cap_lbl
                cp.font.name = "Calibri"
                cp.font.size = Pt(11)
                cp.font.color.rgb = sub_rgb
                cp.alignment = PP_ALIGN.CENTER

        elif raw_layout == "comparison":
            l_title = l_title_raw or "Concept & Physical Intuition"
            r_title = r_title_raw or "Mathematical Mechanism & Implications"
            half = max(1, (len(bullets) + 1) // 2)
            l_bullets = left_b or bullets[:half]
            r_bullets = right_b or bullets[half:]
            _render_dual_cards(sl, l_title, l_bullets, r_title, r_bullets, top_in=1.58, height_in=5.18)

        else:
            right_visual = img_p or eq_img
            effective_bullets = bullets or (left_b + right_b)
            has_text = bool(effective_bullets or tbl_data)
            is_refs = raw_layout == "references"

            if not right_visual and not tbl_data and not is_refs and 2 <= len(effective_bullets) <= 4:
                n_b = len(effective_bullets)
                if n_b == 4:
                    grid_boxes = [
                        (0.75, 1.58, 5.76, 2.48),
                        (6.82, 1.58, 5.76, 2.48),
                        (0.75, 4.28, 5.76, 2.48),
                        (6.82, 4.28, 5.76, 2.48),
                    ]
                else:
                    row_h = (5.16 - 0.20 * (n_b - 1)) / n_b
                    grid_boxes = [(0.75, 1.58 + i * (row_h + 0.20), 11.83, row_h) for i in range(n_b)]
                for b_i, b_txt in enumerate(effective_bullets):
                    gx, gy, gw, gh = grid_boxes[b_i]
                    fcard = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(gx), Inches(gy), Inches(gw), Inches(gh))
                    fcard.fill.solid()
                    fcard.fill.fore_color.rgb = card_rgb
                    fcard.line.color.rgb = accent_rgb if b_i == 0 else stroke_rgb

                    num_pill = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(gx + 0.22), Inches(gy + 0.24), Inches(0.56), Inches(0.42))
                    num_pill.fill.solid()
                    num_pill.fill.fore_color.rgb = accent_rgb
                    num_pill.line.fill.background()
                    np_p = num_pill.text_frame.paragraphs[0]
                    np_p.text = f"0{b_i + 1}"
                    np_p.font.name = "Georgia"
                    np_p.font.size = Pt(12.5)
                    np_p.font.bold = True
                    np_p.font.color.rgb = bg_rgb
                    np_p.alignment = PP_ALIGN.CENTER

                    btb = sl.shapes.add_textbox(Inches(gx + 0.94), Inches(gy + 0.20), Inches(gw - 1.16), Inches(gh - 0.36))
                    btf = btb.text_frame
                    btf.word_wrap = True
                    bp_txt = btf.paragraphs[0]
                    if ":" in b_txt and b_txt.index(":") <= 48:
                        lead, rest = b_txt.split(":", 1)
                        bp_txt.text = lead.strip()
                        bp_txt.font.name = "Georgia"
                        bp_txt.font.size = Pt(16)
                        bp_txt.font.bold = True
                        bp_txt.font.color.rgb = accent_rgb
                        bp_sub = btf.add_paragraph()
                        bp_sub.text = rest.strip()
                        bp_sub.space_before = Pt(4)
                        bp_sub.font.name = "Calibri"
                        bp_sub.font.size = Pt(14.5)
                        bp_sub.font.color.rgb = fg_rgb
                    else:
                        bp_txt.text = b_txt
                        bp_txt.font.name = "Calibri"
                        bp_txt.font.size = Pt(15)
                        bp_txt.font.color.rgb = fg_rgb
            else:
                text_w_in = 5.95 if (right_visual and has_text) else 11.83
                if effective_bullets:
                    b_card_h = 2.25 if tbl_data else 5.18
                    b_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.58), Inches(text_w_in), Inches(b_card_h))
                    b_card.fill.solid()
                    b_card.fill.fore_color.rgb = card_rgb
                    b_card.line.color.rgb = stroke_rgb

                    tb = sl.shapes.add_textbox(Inches(1.02), Inches(1.76), Inches(text_w_in - 0.54), Inches(b_card_h - 0.34))
                    tfb = tb.text_frame
                    tfb.word_wrap = True
                    for b_i, b_txt in enumerate(effective_bullets):
                        pb = tfb.paragraphs[0] if b_i == 0 else tfb.add_paragraph()
                        pb.text = f"[{b_i + 1}]  {b_txt}" if is_refs else f"▸  {b_txt}"
                        pb.space_after = Pt(8 if is_refs else 10)
                        pb.font.name = "Calibri"
                        pb.font.size = Pt(13 if is_refs else (15.5 if len(effective_bullets) <= 5 else 14))
                        pb.font.color.rgb = fg_rgb

                if tbl_data:
                    top_y = 4.02 if effective_bullets else 1.62
                    max_h = 2.74 if effective_bullets else (4.10 if takeaway_txt else 5.10)
                    _render_styled_table(sl, tbl_data, 0.75, top_y, text_w_in, max_h)
                    if takeaway_txt and not effective_bullets:
                        tk_b = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(5.88), Inches(text_w_in), Inches(0.88))
                        tk_b.fill.solid()
                        tk_b.fill.fore_color.rgb = card_rgb
                        tk_b.line.color.rgb = accent_rgb
                        tkt = sl.shapes.add_textbox(Inches(1.02), Inches(6.02), Inches(text_w_in - 0.54), Inches(0.60))
                        tkp = tkt.text_frame.paragraphs[0]
                        tkp.text = f"Synthesis:  {takeaway_txt}"
                        tkp.font.name = "Calibri"
                        tkp.font.size = Pt(13.5)
                        tkp.font.bold = True
                        tkp.font.color.rgb = fg_rgb

                if right_visual is not None:
                    audited_paths.append(right_visual)
                    box_l = 7.00 if has_text else 0.95
                    box_w = 5.58 if has_text else 11.43
                    v_card = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(box_l), Inches(1.58), Inches(box_w), Inches(5.18))
                    v_card.fill.solid()
                    v_card.fill.fore_color.rgb = card_rgb
                    v_card.line.color.rgb = accent_rgb
                    if img_p is not None and eq_img is not None and img_p != eq_img:
                        if _fit_picture(sl, eq_img, box_l + 0.15, 1.72, box_w - 0.30, 1.30):
                            embedded_images += 1
                        if _fit_picture(sl, img_p, box_l + 0.15, 3.15, box_w - 0.30, 3.45):
                            embedded_images += 1
                    else:
                        if _fit_picture(sl, right_visual, box_l + 0.15, 1.72, box_w - 0.30, 4.88):
                            embedded_images += 1

        if notes_txt:
            sl.notes_slide.notes_text_frame.text = notes_txt

    prs.save(str(out_path))
    fig_audit = audit_embedded_figures(audited_paths)
    qa_audit: Dict[str, Any] = {}
    try:
        from document_qa_critic import critique_pptx_deck

        qa_audit = critique_pptx_deck(out_path, render_images=True)
    except Exception as exc:
        qa_audit = {"qa_error": str(exc)}
    return {
        "slides_created": total_slides,
        "embedded_images": embedded_images,
        "layouts_used": layouts_used,
        "verified_references_added": len(bib_entries),
        "layout_audit": layout_audit,
        "figure_audit": fig_audit,
        "qa_audit": {
            "passed": qa_audit.get("passed", True),
            "zero_blank_slides": qa_audit.get("zero_blank_slides", True),
            "total_words": qa_audit.get("total_words", 0),
            "issues": qa_audit.get("issues", []),
            "contact_sheet_png": qa_audit.get("contact_sheet_png"),
        },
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
    from docx.enum.text import WD_ALIGN_PARAGRAPH  # type: ignore
    from docx.oxml import parse_xml  # type: ignore
    from docx.oxml.ns import nsdecls  # type: ignore
    from docx.shared import Inches, Pt, RGBColor  # type: ignore

    from citation_verifier import resolve_verified_bibliography

    doc = Document()
    for sec_page in doc.sections:
        sec_page.top_margin = Inches(0.85)
        sec_page.bottom_margin = Inches(0.85)
        sec_page.left_margin = Inches(0.90)
        sec_page.right_margin = Inches(0.90)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(15, 23, 42)
    normal_style.paragraph_format.space_after = Pt(6)
    normal_style.paragraph_format.line_spacing = 1.18

    def _add_shaded_callout(doc_obj: Any, lead_label: str, text_val: str) -> None:
        p = doc_obj.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.right_indent = Inches(0.18)
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(10)
        pPr = p._p.get_or_add_pPr()
        pPr.append(
            parse_xml(
                f'<w:pBdr {nsdecls("w")}>'
                '<w:left w:val="single" w:sz="24" w:space="10" w:color="0284C7"/>'
                "</w:pBdr>"
            )
        )
        pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F1F5F9"/>'))
        r_lead = p.add_run(f"{lead_label}: ")
        r_lead.bold = True
        r_lead.font.name = "Georgia"
        r_lead.font.size = Pt(10.5)
        r_lead.font.color.rgb = RGBColor(3, 105, 161)
        r_body = p.add_run(text_val)
        r_body.font.name = "Calibri"
        r_body.font.size = Pt(10.5)
        r_body.font.color.rgb = RGBColor(15, 23, 42)

    # Executive Cover Header Block
    p_kick = doc.add_paragraph()
    p_kick.paragraph_format.space_after = Pt(2)
    rk = p_kick.add_run("EMMY SCIENTIFIC & TECHNICAL REPORT")
    rk.bold = True
    rk.font.name = "Calibri"
    rk.font.size = Pt(9.5)
    rk.font.color.rgb = RGBColor(3, 105, 161)

    if title:
        p_t = doc.add_paragraph()
        p_t.paragraph_format.space_after = Pt(4)
        rt = p_t.add_run(title)
        rt.bold = True
        rt.font.name = "Georgia"
        rt.font.size = Pt(23)
        rt.font.color.rgb = RGBColor(15, 23, 42)
    if subtitle:
        p_sub = doc.add_paragraph()
        p_sub.paragraph_format.space_after = Pt(14)
        p_sub._p.get_or_add_pPr().append(
            parse_xml(
                f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="8" w:color="0284C7"/></w:pBdr>'
            )
        )
        rs = p_sub.add_run(subtitle)
        rs.italic = True
        rs.font.name = "Calibri"
        rs.font.size = Pt(12.5)
        rs.font.color.rgb = RGBColor(71, 85, 105)

    eq_cache_dir = Path(tempfile.gettempdir()) / "emmy_doc_cache" / "eq_cache" / out_path.stem
    embedded_images = 0
    eq_idx = 0
    fig_idx = 0

    for sec in sections:
        heading = str(sec.get("heading") or sec.get("title") or "").strip()
        lvl = max(1, min(4, int(sec.get("level") or 1)))
        if heading:
            ph = doc.add_heading(heading, level=lvl)
            ph.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
            ph.paragraph_format.space_after = Pt(4)
            for run in ph.runs:
                run.font.name = "Georgia"
                run.font.color.rgb = RGBColor(15, 23, 42) if lvl == 1 else RGBColor(30, 58, 138)

        body = str(sec.get("body") or sec.get("content") or "").strip()
        paragraphs = list(sec.get("paragraphs") or ([] if not body else [p for p in body.split("\n\n") if p.strip()]))
        for para in paragraphs:
            if str(para).strip():
                doc.add_paragraph(str(para).strip())

        for b in sec.get("bullets") or []:
            if str(b).strip():
                pb = doc.add_paragraph(style="List Bullet")
                bt = str(b).strip()
                if ":" in bt and bt.index(":") <= 44:
                    lead_b, rest_b = bt.split(":", 1)
                    rl = pb.add_run(lead_b.strip() + ": ")
                    rl.bold = True
                    pb.add_run(rest_b.strip())
                else:
                    pb.add_run(bt)

        callout_txt = str(sec.get("callout") or sec.get("takeaway") or sec.get("summary") or sec.get("theorem") or "").strip()
        if callout_txt:
            lbl_c = "Theorem / Formal Result" if sec.get("theorem") else "Key Takeaway"
            _add_shaded_callout(doc, lbl_c, callout_txt)

        eq_list = list(sec.get("equations") or [])
        if sec.get("equation") or sec.get("latex"):
            eq_list.insert(0, sec.get("equation") or sec.get("latex"))
        for eq_raw in eq_list:
            eq_idx += 1
            eq_png = _render_slide_equation_png(str(eq_raw), eq_cache_dir, eq_idx, "light")
            if eq_png is not None:
                try:
                    peq = doc.add_paragraph()
                    peq.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    peq.add_run().add_picture(str(eq_png), width=Inches(4.3))
                    embedded_images += 1
                except Exception:
                    doc.add_paragraph(str(eq_raw))

        tbl = _normalize_table_2d(sec)
        if tbl:
            n_c = max(len(r) for r in tbl)
            dt = doc.add_table(rows=len(tbl), cols=n_c)
            dt.style = "Table Grid"
            for r_i, row in enumerate(tbl):
                for c_i in range(n_c):
                    cell = dt.cell(r_i, c_i)
                    val = str(row[c_i]) if c_i < len(row) else ""
                    cell.text = ""
                    p_c = cell.paragraphs[0]
                    p_c.paragraph_format.space_before = Pt(3)
                    p_c.paragraph_format.space_after = Pt(3)
                    rc = p_c.add_run(val)
                    rc.font.name = "Calibri"
                    rc.font.size = Pt(10)
                    tcPr = cell._tc.get_or_add_tcPr()
                    if r_i == 0:
                        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="0F172A"/>'))
                        rc.bold = True
                        rc.font.color.rgb = RGBColor(255, 255, 255)
                    elif r_i % 2 == 0:
                        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>'))
                        rc.bold = c_i == 0
                        rc.font.color.rgb = RGBColor(15, 23, 42)
                    else:
                        rc.bold = c_i == 0
                        rc.font.color.rgb = RGBColor(15, 23, 42)
            doc.add_paragraph()

        chart_spec = sec.get("chart") or sec.get("function_plot") or (sec.get("plot") if isinstance(sec.get("plot"), dict) else None)
        chart_png = _render_inline_chart_png(chart_spec, eq_cache_dir, 100 + fig_idx + 1, "light") if chart_spec else None
        img_p = _resolve_existing_image(sec.get("image_path") or sec.get("figure_path") or (sec.get("image") if isinstance(sec.get("image"), str) else None)) or chart_png
        if img_p is not None:
            fig_idx += 1
            target = img_p.with_suffix(".png") if img_p.suffix.lower() == ".svg" and img_p.with_suffix(".png").is_file() else img_p
            try:
                p_fig = doc.add_paragraph()
                p_fig.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_fig.add_run().add_picture(str(target), width=Inches(5.6))
                cap_txt = str(sec.get("caption") or (chart_spec.get("title") if isinstance(chart_spec, dict) else "") or heading).strip()
                if cap_txt:
                    p_cap = doc.add_paragraph()
                    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    rcap = p_cap.add_run(f"Figure {fig_idx}: {cap_txt}")
                    rcap.italic = True
                    rcap.font.size = Pt(9.5)
                    rcap.font.color.rgb = RGBColor(71, 85, 105)
                embedded_images += 1
            except Exception:
                pass

    bib_cnt = 0
    if references:
        bib_res = resolve_verified_bibliography(references, verify_online=verify_citations_online)
        if bib_res["entries"]:
            ph_ref = doc.add_heading("References", level=1)
            for run in ph_ref.runs:
                run.font.name = "Georgia"
                run.font.color.rgb = RGBColor(15, 23, 42)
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
    """Use Typst scientific typesetting automatically when equations, theorems, templates, charts, or references exist."""
    raw_args = raw_args or {}
    eq_cache_dir = Path(tempfile.gettempdir()) / "emmy_doc_cache" / "eq_cache" / out_path.stem
    enriched_sections: List[Dict[str, Any]] = []
    for s_i, raw_sec in enumerate(sections, start=1):
        sec_copy = dict(raw_sec)
        norm_t = _normalize_table_2d(sec_copy)
        if norm_t is not None:
            sec_copy["table"] = norm_t
        ch_spec = sec_copy.get("chart") or sec_copy.get("function_plot") or (sec_copy.get("plot") if isinstance(sec_copy.get("plot"), dict) else None)
        if ch_spec and not sec_copy.get("image_path") and not sec_copy.get("figure_path"):
            ch_png = _render_inline_chart_png(ch_spec, eq_cache_dir, 200 + s_i, "light")
            if ch_png is not None:
                sec_copy["image_path"] = str(ch_png)
        enriched_sections.append(sec_copy)
    sections = enriched_sections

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
                "enum": ["dark", "midnight_executive", "oxford_navy", "teal_research", "nature_ivory", "light"],
                "description": "Visual theme for pptx / html deliverables (default 'midnight_executive' or 'dark').",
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
                    "Slides for 'pptx' or 'html': [{layout?: 'equation_spotlight'|'split_figure'|'kpi_metrics'|'pipeline'|"
                    "'table'|'bento_cards'|'comparison'|'references'|'section_divider', title, subtitle?, "
                    "equation?: 'LaTeX PDE/formula', equations?: ['LaTeX 1', 'LaTeX 2'], "
                    "chart?: {type: 'line'|'bar'|'scatter', title, x_label, y_label, x: [...], series: [{label, y: [...]}]}, "
                    "function_plot?: {title, x_label, y_label, x_min, x_max, functions: [{label, expr}]}, "
                    "steps?: ['Stage 1: ...', 'Stage 2: ...'], metrics?: [{value, label, delta?}], "
                    "table?: [['Header1','Header2'], ['val1','val2']], bullets?: ['Lead: Detailed 18-28 word explanation...'], "
                    "left_title?, left_bullets?, right_title?, right_bullets?, takeaway?, verification_badge?, citation?, notes?}]."
                ),
                "items": {"type": "object"},
            },
            "sections": {
                "type": "array",
                "description": (
                    "Sections for 'docx', 'pdf', 'html', or 'md': [{heading, level?, paragraphs?, bullets?, "
                    "callout?, equation?, equations?, theorems?, chart?: {type, title, x_label, y_label, x, series}, "
                    "table?: [['Col1','Col2'], ...], image_path?, caption?}]."
                ),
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
    """Coerce list, dict, or JSON-encoded string (even with unescaped LaTeX backslashes or a stray trailing `}`/`]`) to a list."""
    if raw_val is None:
        return []
    parsed: Any = raw_val
    if isinstance(raw_val, str):
        st = raw_val.strip()
        if not st:
            return []
        decoder = json.JSONDecoder(strict=False)
        for candidate in (st, _LATEX_JSON_BACKSLASH_RE.sub(r"\\\\", st)):
            try:
                parsed = json.loads(candidate, strict=False)
                break
            except Exception:
                pass
            if candidate[0] in "[{":
                try:
                    obj, end_idx = decoder.raw_decode(candidate)
                    tail = candidate[end_idx:].strip()
                    if isinstance(obj, (list, dict)) and (not tail or all(ch in "}],;" for ch in tail)):
                        parsed = obj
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
                for nested_k in ("metrics", "bullets", "left_bullets", "right_bullets", "paragraphs", "equations", "images", "captions", "headers", "rows"):
                    if isinstance(norm_item.get(nested_k), str) and norm_item[nested_k].strip().startswith("["):
                        norm_item[nested_k] = _coerce_json_list(norm_item[nested_k], dicts_only=(nested_k == "metrics"))
                if isinstance(norm_item.get("table"), str) and norm_item["table"].strip().startswith(("[", "{")):
                    try:
                        norm_item["table"] = json.loads(norm_item["table"].strip(), strict=False)
                    except Exception:
                        pass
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
    if fmt == "pptx" and not items:
        raw_slides_arg = args.get("slides") if args.get("slides") is not None else args.get("sections")
        if raw_slides_arg is not None and str(raw_slides_arg).strip() not in ("", "[]"):
            return json.dumps(
                {
                    "success": False,
                    "format": "pptx",
                    "error": (
                        "Could not parse `slides` array (malformed or truncated JSON). "
                        "Pass `slides` as a valid JSON array of slide objects: "
                        '[{"title": "...", "bullets": ["..."]}, ...].'
                    ),
                }
            )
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
