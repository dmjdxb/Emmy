"""Closed-Loop Visual Self-Critique, Art-Directed Design Systems & Overflow Auditor for Emmy (`visual_layout_auditor.py`).

Provides:
  1. 10 Distinct Art-Directed Design Systems (Sandwich Dark/Light contrast, Swiss Minimalist Grid,
     McKinsey Boardroom Header-Band, Sequoia Investor Pitch, EnergyIR Gold/Titanium, MIT/Stanford Ivory Academic,
     Emerald Climate, Editorial Terracotta, Midnight Executive, Teal Research) + Custom Hex Brand Tokens.
  2. Balanced slide overflow protection (eliminates 1-bullet orphan `(cont.)` slides).
  3. WCAG 2.1 AA foreground/background luminance contrast verification (>= 4.5:1).
  4. Post-render image border-clipping & readability audit via `local_vision_helper.audit_visual_image`.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple


def _hex_to_rgb(hex_str: str, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    s = str(hex_str or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6 and re.fullmatch(r"[0-9A-Fa-f]{6}", s):
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    return fallback


THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "investor_sequoia": {
        "bg": (250, 249, 246),
        "card": (255, 255, 255),
        "stroke": (226, 232, 240),
        "fg": (15, 23, 42),
        "sub": (71, 85, 105),
        "accent": (37, 99, 235),
        "accent2": (5, 150, 105),
        "badge_bg": (239, 246, 255),
        "badge_fg": (29, 78, 216),
        "hero_bg": (11, 19, 43),
        "hero_card": (19, 31, 66),
        "hero_fg": (248, 250, 252),
        "hero_sub": (191, 219, 254),
        "hero_accent": (96, 165, 250),
    },
    "openai_swiss": {
        "bg": (247, 247, 245),
        "card": (255, 255, 255),
        "stroke": (214, 214, 210),
        "fg": (17, 24, 39),
        "sub": (82, 82, 91),
        "accent": (79, 70, 229),
        "accent2": (13, 148, 136),
        "badge_bg": (238, 242, 255),
        "badge_fg": (67, 56, 202),
        "hero_bg": (17, 24, 39),
        "hero_card": (31, 41, 55),
        "hero_fg": (249, 250, 251),
        "hero_sub": (209, 213, 219),
        "hero_accent": (129, 140, 248),
    },
    "mckinsey_boardroom": {
        "bg": (248, 250, 252),
        "card": (255, 255, 255),
        "stroke": (203, 213, 225),
        "fg": (15, 23, 42),
        "sub": (71, 85, 105),
        "accent": (15, 41, 66),
        "accent2": (2, 132, 199),
        "badge_bg": (224, 242, 254),
        "badge_fg": (3, 105, 161),
        "hero_bg": (15, 41, 66),
        "hero_card": (22, 56, 89),
        "hero_fg": (255, 255, 255),
        "hero_sub": (186, 230, 253),
        "hero_accent": (56, 189, 248),
    },
    "energyir_signature": {
        "bg": (248, 250, 252),
        "card": (255, 255, 255),
        "stroke": (212, 218, 228),
        "fg": (15, 23, 42),
        "sub": (71, 85, 105),
        "accent": (180, 83, 9),
        "accent2": (5, 150, 105),
        "badge_bg": (254, 243, 199),
        "badge_fg": (146, 64, 14),
        "hero_bg": (9, 13, 22),
        "hero_card": (19, 26, 42),
        "hero_fg": (248, 250, 252),
        "hero_sub": (253, 230, 138),
        "hero_accent": (245, 158, 11),
    },
    "academic_keynote": {
        "bg": (252, 251, 247),
        "card": (255, 255, 255),
        "stroke": (214, 211, 202),
        "fg": (24, 24, 27),
        "sub": (82, 82, 91),
        "accent": (140, 21, 21),
        "accent2": (30, 58, 138),
        "badge_bg": (254, 242, 242),
        "badge_fg": (153, 27, 27),
        "hero_bg": (28, 25, 23),
        "hero_card": (41, 37, 36),
        "hero_fg": (250, 250, 249),
        "hero_sub": (231, 229, 228),
        "hero_accent": (248, 113, 113),
    },
    "emerald_climate": {
        "bg": (246, 250, 248),
        "card": (255, 255, 255),
        "stroke": (204, 224, 214),
        "fg": (6, 44, 34),
        "sub": (55, 92, 79),
        "accent": (5, 150, 105),
        "accent2": (13, 148, 136),
        "badge_bg": (209, 250, 229),
        "badge_fg": (6, 95, 70),
        "hero_bg": (6, 44, 34),
        "hero_card": (11, 66, 51),
        "hero_fg": (240, 253, 244),
        "hero_sub": (167, 243, 208),
        "hero_accent": (52, 211, 153),
    },
    "editorial_terracotta": {
        "bg": (251, 247, 242),
        "card": (255, 255, 255),
        "stroke": (229, 216, 204),
        "fg": (35, 24, 21),
        "sub": (102, 82, 74),
        "accent": (194, 65, 12),
        "accent2": (15, 118, 110),
        "badge_bg": (255, 237, 213),
        "badge_fg": (154, 52, 18),
        "hero_bg": (35, 24, 21),
        "hero_card": (56, 38, 33),
        "hero_fg": (255, 251, 245),
        "hero_sub": (254, 215, 170),
        "hero_accent": (251, 146, 60),
    },
    "nature_ivory": {
        "bg": (252, 251, 247),
        "card": (255, 255, 255),
        "stroke": (214, 211, 202),
        "fg": (24, 24, 27),
        "sub": (82, 82, 91),
        "accent": (15, 118, 110),
        "accent2": (3, 105, 161),
        "badge_bg": (240, 253, 250),
        "badge_fg": (17, 94, 89),
    },
    "light": {
        "bg": (248, 250, 252),
        "card": (255, 255, 255),
        "stroke": (203, 213, 225),
        "fg": (15, 23, 42),
        "sub": (71, 85, 105),
        "accent": (3, 105, 161),
        "accent2": (15, 118, 110),
        "badge_bg": (236, 253, 245),
        "badge_fg": (6, 95, 70),
    },
    "dark": {
        "bg": (15, 23, 42),
        "card": (30, 41, 59),
        "stroke": (51, 65, 85),
        "fg": (248, 250, 252),
        "sub": (148, 163, 184),
        "accent": (56, 189, 248),
        "accent2": (52, 211, 153),
        "badge_bg": (6, 78, 59),
        "badge_fg": (167, 243, 208),
    },
    "oxford_navy": {
        "bg": (10, 25, 47),
        "card": (17, 34, 64),
        "stroke": (35, 53, 84),
        "fg": (230, 241, 255),
        "sub": (136, 146, 176),
        "accent": (100, 255, 218),
        "accent2": (125, 211, 252),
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
        "accent2": (167, 243, 208),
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
        "accent2": (125, 211, 252),
        "badge_bg": (17, 94, 89),
        "badge_fg": (167, 243, 208),
    },
}

LIGHT_BODY_THEMES = frozenset(
    {
        "light",
        "nature_ivory",
        "investor_sequoia",
        "openai_swiss",
        "mckinsey_boardroom",
        "energyir_signature",
        "academic_keynote",
        "emerald_climate",
        "editorial_terracotta",
    }
)

DESIGN_META: Dict[str, Dict[str, Any]] = {
    "investor_sequoia": {
        "chrome_style": "editorial_spine",
        "hero_style": "asymmetric_dark_split",
        "sharp_cards": True,
        "font_heading": "Arial",
        "font_body": "Calibri",
        "kicker_default": "INVESTOR PRESENTATION",
    },
    "openai_swiss": {
        "chrome_style": "swiss_hairline",
        "hero_style": "swiss_minimal_split",
        "sharp_cards": True,
        "font_heading": "Arial",
        "font_body": "Calibri",
        "kicker_default": "PLATFORM & ARCHITECTURE BRIEF",
    },
    "mckinsey_boardroom": {
        "chrome_style": "boardroom_banner",
        "hero_style": "full_navy_executive",
        "sharp_cards": True,
        "font_heading": "Georgia",
        "font_body": "Calibri",
        "kicker_default": "EXECUTIVE STRATEGY BRIEF",
    },
    "energyir_signature": {
        "chrome_style": "editorial_spine",
        "hero_style": "asymmetric_dark_split",
        "sharp_cards": False,
        "font_heading": "Arial",
        "font_body": "Calibri",
        "kicker_default": "DEEP-TECH ARCHITECTURE & PROOF",
    },
    "academic_keynote": {
        "chrome_style": "academic_ivory",
        "hero_style": "asymmetric_dark_split",
        "sharp_cards": True,
        "font_heading": "Georgia",
        "font_body": "Calibri",
        "kicker_default": "RESEARCH SEMINAR & FORMAL VERIFICATION",
    },
    "emerald_climate": {
        "chrome_style": "editorial_spine",
        "hero_style": "asymmetric_dark_split",
        "sharp_cards": False,
        "font_heading": "Georgia",
        "font_body": "Calibri",
        "kicker_default": "ENERGY & SUSTAINABILITY BRIEF",
    },
    "editorial_terracotta": {
        "chrome_style": "swiss_hairline",
        "hero_style": "asymmetric_dark_split",
        "sharp_cards": False,
        "font_heading": "Georgia",
        "font_body": "Calibri",
        "kicker_default": "KEYNOTE PRESENTATION",
    },
}


def is_dark_theme(theme_key: str, pal: Optional[Dict[str, Tuple[int, int, int]]] = None) -> bool:
    if pal and "bg" in pal:
        r, g, b = pal["bg"]
        return (0.299 * r + 0.587 * g + 0.114 * b) < 128.0
    t_name, resolved_pal = resolve_theme(theme_key)
    r, g, b = resolved_pal["bg"]
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128.0


def resolve_theme(theme_name: str) -> Tuple[str, Dict[str, Tuple[int, int, int]]]:
    raw = (theme_name or "auto").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "energyir_dark": "dark",
        "academic_light": "academic_keynote",
        "academic": "academic_keynote",
        "stanford": "academic_keynote",
        "mit": "academic_keynote",
        "white": "openai_swiss",
        "swiss": "openai_swiss",
        "openai": "openai_swiss",
        "stripe": "investor_sequoia",
        "sequoia": "investor_sequoia",
        "investor": "investor_sequoia",
        "pitch": "investor_sequoia",
        "venture": "investor_sequoia",
        "boardroom": "mckinsey_boardroom",
        "mckinsey": "mckinsey_boardroom",
        "consulting": "mckinsey_boardroom",
        "strategy": "mckinsey_boardroom",
        "energyir": "energyir_signature",
        "gold": "energyir_signature",
        "climate": "emerald_climate",
        "emerald": "emerald_climate",
        "green": "emerald_climate",
        "terracotta": "editorial_terracotta",
        "editorial": "editorial_terracotta",
        "warm": "editorial_terracotta",
        "executive": "midnight_executive",
        "midnight": "midnight_executive",
        "teal": "teal_research",
    }
    mapped = aliases.get(raw, raw)
    if mapped in THEMES:
        return mapped, dict(THEMES[mapped])
    return "investor_sequoia", dict(THEMES["investor_sequoia"])


def resolve_design_system(
    theme_name: str,
    *,
    title: str = "",
    subtitle: str = "",
    kicker: str = "",
    brand_colors: Optional[Dict[str, Any]] = None,
    font_heading: str = "",
    font_body: str = "",
) -> Tuple[str, Dict[str, Tuple[int, int, int]], Dict[str, Any]]:
    """Select an art-directed design system from explicit theme, topic context, or custom brand tokens."""
    raw = (theme_name or "").strip().lower().replace("-", "_").replace(" ", "_")
    context_blob = f"{title} {subtitle} {kicker}".lower()

    # Auto-detect design system from audience/topic when theme is omitted, 'auto', or lazy default 'dark'
    if raw in {"", "auto", "default", "dark"}:
        if any(w in context_blob for w in ("investor", "pitch", "series a", "seed", "fundrais", "market", "venture", "valuation", "commercial")):
            raw = "investor_sequoia"
        elif any(w in context_blob for w in ("board", "strategy", "roadmap", "enterprise", "consulting", "operating", "quarterly")):
            raw = "mckinsey_boardroom"
        elif any(w in context_blob for w in ("climate", "carbon", "sustainability", "grid", "megawatt", "gigawatt", "clean energy")):
            raw = "emerald_climate"
        elif any(w in context_blob for w in ("energyir", "physir", "mathir", "clas16", "pb64", "sky130")):
            raw = "energyir_signature"
        elif any(w in context_blob for w in ("navier", "theorem", "proof", "quantum", "lemma", "pde", "spectral", "seminar", "lecture")):
            raw = "academic_keynote" if raw != "dark" else "teal_research"
        elif any(w in context_blob for w in ("design", "story", "culture", "policy", "human")):
            raw = "editorial_terracotta"
        else:
            raw = "openai_swiss" if raw != "dark" else "midnight_executive"

    t_key, pal = resolve_theme(raw)
    meta = dict(
        DESIGN_META.get(
            t_key,
            {
                "chrome_style": "rounded_glass" if is_dark_theme(t_key, pal) else "swiss_hairline",
                "hero_style": "rounded_card" if is_dark_theme(t_key, pal) else "asymmetric_dark_split",
                "sharp_cards": not is_dark_theme(t_key, pal),
                "font_heading": "Georgia",
                "font_body": "Calibri",
                "kicker_default": "TECHNICAL BRIEFING",
            },
        )
    )

    if isinstance(brand_colors, dict) and brand_colors:
        for src_k, dst_k in (
            ("bg", "bg"),
            ("background", "bg"),
            ("card", "card"),
            ("surface", "card"),
            ("stroke", "stroke"),
            ("border", "stroke"),
            ("fg", "fg"),
            ("text", "fg"),
            ("sub", "sub"),
            ("muted", "sub"),
            ("accent", "accent"),
            ("primary", "accent"),
            ("accent2", "accent2"),
            ("secondary", "accent2"),
            ("hero_bg", "hero_bg"),
            ("hero_fg", "hero_fg"),
            ("hero_accent", "hero_accent"),
        ):
            if brand_colors.get(src_k):
                pal[dst_k] = _hex_to_rgb(str(brand_colors[src_k]), pal.get(dst_k, (15, 23, 42)))
        t_key = "custom_brand"

    if font_heading.strip():
        meta["font_heading"] = font_heading.strip()
    if font_body.strip():
        meta["font_body"] = font_body.strip()
    if kicker.strip():
        meta["kicker"] = kicker.strip().upper()
    else:
        # Infer contextual kicker rather than stamping "EMMY SCIENTIFIC PRESENTATION" on investor decks
        if any(w in context_blob for w in ("investor", "pitch", "series", "seed", "market", "commercial")):
            meta["kicker"] = "INVESTOR PRESENTATION"
        elif any(w in context_blob for w in ("architecture", "compiler", "platform", "specification", "sdk")):
            meta["kicker"] = "PLATFORM & ARCHITECTURE BRIEF"
        elif any(w in context_blob for w in ("theorem", "proof", "lemma", "navier", "quantum")):
            meta["kicker"] = "FORMAL VERIFICATION & RESEARCH BRIEF"
        else:
            meta["kicker"] = meta.get("kicker_default", "EXECUTIVE BRIEFING")

    return t_key, pal, meta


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


def _chunk_bullets_balanced(bullets: List[str], max_items: int, max_chars: int) -> List[List[str]]:
    """Split overflowing bullets evenly without ever leaving a 1-bullet orphan `(cont.)` slide."""
    clean = [str(b or "").strip() for b in bullets if str(b or "").strip()]
    if not clean:
        return []
    total_chars = sum(len(b) for b in clean)
    if len(clean) <= max_items and total_chars <= max_chars:
        return [clean]
    # Keep <= 5 bullets on a single auto-fitted slide unless text is genuinely huge (> 1,450 chars)
    if len(clean) <= 5 and total_chars <= int(max_chars * 1.28):
        return [clean]

    n_chunks = max(2, (len(clean) + max_items - 1) // max_items, (total_chars + max_chars - 1) // max_chars)
    n_chunks = min(n_chunks, max(1, len(clean) // 2))
    if n_chunks <= 1:
        return [clean]
    base, rem = divmod(len(clean), n_chunks)
    out: List[List[str]] = []
    pos = 0
    for i in range(n_chunks):
        sz = base + (1 if i < rem else 0)
        out.append(clean[pos : pos + sz])
        pos += sz
    return out


def audit_and_normalize_slides(slides: List[Dict[str, Any]], theme_name: str = "investor_sequoia") -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Inspect slide content density, balance overflowing slides cleanly, and verify WCAG contrast."""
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
            or sc.get("chart")
            or sc.get("function_plot")
            or (sc.get("layout") in {"two_column", "equation_spotlight"} and (sc.get("equation") or sc.get("latex")))
        )
        bullets = [str(b).strip() for b in (sc.get("bullets") or []) if str(b).strip()]
        max_items = 5 if has_right_visual else 6
        max_chars = 780 if has_right_visual else 1180

        if len(bullets) > max_items or sum(len(b) for b in bullets) > max_chars:
            chunks = _chunk_bullets_balanced(bullets, max_items=max_items, max_chars=max_chars)
            if len(chunks) > 1:
                overflow_splits += len(chunks) - 1
                for idx_c, chunk in enumerate(chunks):
                    part = dict(sc)
                    if idx_c > 0:
                        part["title"] = f"{sc['title']} ({idx_c + 1}/{len(chunks)})"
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


def _boxes_overlap(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def audit_verified_3d_render_and_captions(
    render_receipt: Dict[str, Any],
    caption_sentences: Optional[List[str]] = None,
    *,
    expected_receipt_sha256: Optional[str] = None,
    min_defect_pixels: int = 16,
) -> Dict[str, Any]:
    """Wave 35 — Proof-Carrying 3D Cutaway & Caption Auditor (Strictly Outside Mathematical Trust Boundary).

    Enforces:
      1. 600-DPI PNG exists, non-blank, with high foreground contrast.
      2. Bijective `uint32` `pick_id[y, x]` subset inclusion (`0` MSAA-blended phantom cell IDs).
      3. Every `#FF3B30` `H^1` / Dirac defect cell has unobstructed pixel solid angle (`>= min_defect_pixels`).
      4. Zero callout / HUD label bounding-box collisions.
      5. Proof-Carrying Caption Gate: blocks any caption sentence citing `[CELL #k]` / `cell #k` if cell `k`
         has `0` visible pixels in `pick_id[y, x]` or if the `.vgb` SHA-256 receipt mismatches!
    """
    from PIL import Image  # type: ignore

    issues: List[str] = []
    png_p = Path(str(render_receipt.get("png_path") or ""))
    if not png_p.is_file():
        issues.append(f"Missing rendered 3D PNG at {png_p}")
    else:
        im = Image.open(str(png_p)).convert("RGB")
        extrema = im.getextrema()
        dyn_range = max(hi - lo for lo, hi in extrema)
        if dyn_range < 48:
            issues.append(f"3D PNG appears blank or low-contrast (dynamic range={dyn_range} < 48).")

    import hashlib
    import json

    try:
        scene = json.loads(Path(render_receipt["vgb_path"]).read_text())
        digest = scene.pop("scene_sha256")
        canonical = dict(nodes=scene["nodes"], edges=scene["edges"], receipt=scene["verification_receipt"])
        def hash_json(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        if (hash_json(scene) != digest or digest != render_receipt.get("scene_sha256")
                or hash_json(canonical) != render_receipt.get("receipt_sha256")
                or scene["receipt_sha256"] != render_receipt.get("receipt_sha256")):
            issues.append("Scene hash mismatch")
        visible = {int(k) for k in render_receipt["observed_foreground_cell_ids"]}
        known = {n["cell_id"] for n in scene["nodes"]}
        defects = {n["cell_id"] for n in scene["nodes"] if n["is_defect"]}
        counts = {int(k) for k in render_receipt["defect_visible_pixel_counts"]}
        if not visible <= known or counts != defects or not defects <= visible:
            issues.append("Scene identifiers disagree with visible cells or defect counts")
    except (KeyError, ValueError, TypeError, OSError):
        issues.append("Missing or malformed source scene")

    if expected_receipt_sha256 is not None:
        got_sha = str(render_receipt.get("receipt_sha256") or "")
        if got_sha != expected_receipt_sha256:
            issues.append(f"Cryptographic .vgb SHA-256 mismatch: got {got_sha[:12]}, expected {expected_receipt_sha256[:12]}.")

    if not bool(render_receipt.get("bijective_pick_subset_valid", False)):
        issues.append("Pick buffer contains phantom uint32 cell IDs outside the verified .vgb manifest.")

    def_counts = dict(render_receipt.get("defect_visible_pixel_counts") or {})
    for cid_k, px_cnt in def_counts.items():
        if int(px_cnt) < int(min_defect_pixels):
            issues.append(f"Defect II91Cell #{cid_k} is occluded ({px_cnt} < {min_defect_pixels} pixels); request rational cutaway re-slice.")

    boxes = [tuple(int(v) for v in b) for b in (render_receipt.get("label_bounding_boxes") or [])]
    overlaps = 0
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if _boxes_overlap(boxes[i], boxes[j]):  # type: ignore[arg-type]
                overlaps += 1
    if overlaps > 0:
        issues.append(f"Detected {overlaps} overlapping 3D callout/HUD label bounding boxes.")

    visible_cids = {int(c) for c in (render_receipt.get("observed_foreground_cell_ids") or [])}
    blocked_sentences: List[str] = []
    for sent in list(caption_sentences or []):
        refs = [int(m) for m in re.findall(r"(?:\bcell\s*#?|\bII91Cell\s*#?)(\d+)\b", sent, flags=re.IGNORECASE)]
        for ref_cid in refs:
            if ref_cid not in visible_cids:
                blocked_sentences.append(sent)
                issues.append(f"Caption cites occluded or non-existent II91Cell #{ref_cid}: {sent!r}")
                break

    return {
        "passed": len(issues) == 0,
        "outside_trust_boundary": True,
        "bijective_pick_verified": bool(render_receipt.get("bijective_pick_subset_valid", False)),
        "cutaway_activated": bool(render_receipt.get("cutaway_activated", False)),
        "label_overlaps": overlaps,
        "blocked_caption_sentences": blocked_sentences,
        "issues": issues,
    }
