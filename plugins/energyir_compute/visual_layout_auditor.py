"""Closed-Loop Visual Self-Critique & Slide Layout Overflow Auditor for Emmy (`visual_layout_auditor.py`).

Prevents the classic AI presentation/document defects before returning files to the user:
  1. Automatic slide overflow splitting (>6 bullets or >520 chars -> clean "(cont.)" slide).
  2. WCAG 2.1 AA foreground/background luminance contrast verification (>= 4.5:1).
  3. Post-render image border-clipping & readability audit via `local_vision_helper.audit_visual_image`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple


THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "dark": {
        "bg": (15, 23, 42),
        "card": (30, 41, 59),
        "stroke": (51, 65, 85),
        "fg": (248, 250, 252),
        "sub": (148, 163, 184),
        "accent": (56, 189, 248),
        "badge_bg": (6, 78, 59),
        "badge_fg": (167, 243, 208),
    },
    "light": {
        "bg": (248, 250, 252),
        "card": (255, 255, 255),
        "stroke": (203, 213, 225),
        "fg": (15, 23, 42),
        "sub": (71, 85, 105),
        "accent": (3, 105, 161),
        "badge_bg": (236, 253, 245),
        "badge_fg": (6, 95, 70),
    },
    "nature_ivory": {
        "bg": (252, 251, 247),
        "card": (255, 255, 255),
        "stroke": (214, 211, 202),
        "fg": (24, 24, 27),
        "sub": (82, 82, 91),
        "accent": (15, 118, 110),
        "badge_bg": (240, 253, 250),
        "badge_fg": (17, 94, 89),
    },
    "oxford_navy": {
        "bg": (10, 25, 47),
        "card": (17, 34, 64),
        "stroke": (35, 53, 84),
        "fg": (230, 241, 255),
        "sub": (136, 146, 176),
        "accent": (100, 255, 218),
        "badge_bg": (19, 78, 74),
        "badge_fg": (153, 246, 228),
    },
    "midnight_executive": {
        "bg": (13, 19, 43),
        "card": (24, 34, 72),
        "stroke": (53, 71, 122),
        "fg": (248, 250, 255),
        "sub": (180, 198, 231),
        "accent": (125, 211, 252),
        "badge_bg": (20, 83, 45),
        "badge_fg": (187, 247, 208),
    },
    "teal_research": {
        "bg": (9, 28, 36),
        "card": (16, 44, 56),
        "stroke": (33, 78, 94),
        "fg": (240, 253, 250),
        "sub": (153, 196, 204),
        "accent": (45, 212, 191),
        "badge_bg": (17, 94, 89),
        "badge_fg": (167, 243, 208),
    },
}


def resolve_theme(theme_name: str) -> Tuple[str, Dict[str, Tuple[int, int, int]]]:
    raw = (theme_name or "dark").strip().lower()
    if raw in {"energyir_dark", "dark"}:
        return "dark", THEMES["dark"]
    if raw in {"academic_light", "light", "white"}:
        return "light", THEMES["light"]
    if raw in {"executive", "midnight"}:
        return "midnight_executive", THEMES["midnight_executive"]
    if raw in {"teal"}:
        return "teal_research", THEMES["teal_research"]
    if raw in THEMES:
        return raw, THEMES[raw]
    return "dark", THEMES["dark"]


def wcag_contrast_ratio(rgb1: Tuple[int, int, int], rgb2: Tuple[int, int, int]) -> float:
    def _lum(rgb: Tuple[int, int, int]) -> float:
        vals = []
        for c in rgb:
            s = c / 255.0
            vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

    l1, l2 = _lum(rgb1), _lum(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _chunk_bullets_by_budget(bullets: List[str], max_items: int, max_chars: int) -> List[List[str]]:
    if not bullets:
        return []
    chunks: List[List[str]] = []
    cur: List[str] = []
    cur_chars = 0
    for b in bullets:
        txt = str(b or "").strip()
        if not txt:
            continue
        if cur and (len(cur) >= max_items or (cur_chars + len(txt)) > max_chars):
            chunks.append(cur)
            cur = [txt]
            cur_chars = len(txt)
        else:
            cur.append(txt)
            cur_chars += len(txt)
    if cur:
        chunks.append(cur)
    return chunks


def audit_and_normalize_slides(slides: List[Dict[str, Any]], theme_name: str = "dark") -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Inspect slide content density, split overflowing slides automatically, and verify WCAG contrast."""
    t_key, palette = resolve_theme(theme_name)
    fg_bg_contrast = wcag_contrast_ratio(palette["fg"], palette["bg"])
    card_contrast = wcag_contrast_ratio(palette["fg"], palette["card"])

    normalized: List[Dict[str, Any]] = []
    overflow_splits = 0
    title_wraps = 0

    for raw_sc in slides or []:
        sc = dict(raw_sc)
        title = str(sc.get("title") or "Slide").strip()
        if len(title) > 96 and not sc.get("kicker"):
            sc["title"] = title[:93].rsplit(" ", 1)[0] + "…"
            sc["notes"] = f"Full title: {title}\n" + str(sc.get("notes") or "")
            title_wraps += 1

        has_right_visual = bool(
            sc.get("image_path")
            or sc.get("figure_path")
            or (sc.get("layout") in {"two_column", "equation_spotlight"} and (sc.get("equation") or sc.get("latex")))
        )
        bullets = [str(b).strip() for b in (sc.get("bullets") or []) if str(b).strip()]
        max_items = 5 if has_right_visual else 6
        max_chars = 580 if has_right_visual else 820

        if len(bullets) > max_items or sum(len(b) for b in bullets) > max_chars:
            chunks = _chunk_bullets_by_budget(bullets, max_items=max_items, max_chars=max_chars)
            if len(chunks) > 1:
                overflow_splits += len(chunks) - 1
                for idx_c, chunk in enumerate(chunks):
                    part = dict(sc)
                    if idx_c > 0:
                        part["title"] = f"{sc['title']} (cont.)"
                    part["bullets"] = chunk
                    normalized.append(part)
                continue

        normalized.append(sc)

    audit_report = {
        "theme": t_key,
        "input_slides": len(slides or []),
        "output_slides": len(normalized),
        "overflow_splits_applied": overflow_splits,
        "long_titles_trimmed": title_wraps,
        "fg_bg_contrast_ratio": fg_bg_contrast,
        "fg_card_contrast_ratio": card_contrast,
        "wcag_aa_contrast_pass": fg_bg_contrast >= 4.5 and card_contrast >= 4.5,
    }
    return normalized, audit_report


def audit_embedded_figures(image_paths: List[Path]) -> Dict[str, Any]:
    """Run local visual quality checks across all figures/equations embedded in a deck or paper."""
    from local_vision_helper import audit_visual_image

    checked = 0
    passed = 0
    details: List[Dict[str, Any]] = []
    for p in image_paths:
        if not p or not p.is_file():
            continue
        checked += 1
        res = audit_visual_image(p)
        if res.get("ok"):
            passed += 1
        details.append({"file": p.name, "ok": bool(res.get("ok")), "contrast_ratio": res.get("contrast_ratio"), "issues": res.get("issues", [])})

    return {
        "figures_audited": checked,
        "figures_passed": passed,
        "all_figures_clean": checked == passed,
        "details": details[:20],
    }
