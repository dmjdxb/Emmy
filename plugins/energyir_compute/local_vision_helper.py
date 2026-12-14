"""On-Device Local Screenshot & Image Perception for Emmy (`macOS Apple Vision + Pillow`).

Enables 100% local, zero-cloud, zero-extra-VRAM screenshot, chart, UI, equation, and document
image inspection when Emmy runs in Local EnergyIR 35B mode (`http://127.0.0.1:8765/v1`):
  - Uses Apple's hardware Neural Engine `Vision` framework (`pyobjc-framework-Vision`):
    - `VNRecognizeTextRequest` (`.Accurate`) with top-to-bottom, left-to-right spatial sorting
      so tables, multi-column UIs, slides, and screenshots retain exact reading layout.
    - `VNClassifyImageRequest` scene/content taxonomy tags.
  - Uses `Pillow` (`PIL.Image`) on all platforms (macOS, Linux, Windows) for resolution,
    aspect ratio, mode, and dominant color palette extraction.
"""

from __future__ import annotations

import base64
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Tuple


def _dominant_hex_colors(img: Any, max_colors: int = 5) -> List[str]:
    try:
        small = img.convert("RGB").resize((64, 64))
        pal = small.quantize(colors=max_colors)
        palette = pal.getpalette() or []
        counts = sorted(pal.getcolors() or [], reverse=True)
        out: List[str] = []
        for _cnt, idx in counts[:max_colors]:
            base = idx * 3
            if base + 2 < len(palette):
                r, g, b = palette[base], palette[base + 1], palette[base + 2]
                out.append(f"#{r:02X}{g:02X}{b:02X}")
        return out
    except Exception:
        return []


def _apple_vision_ocr_and_tags(image_path: Path) -> Tuple[List[str], List[str]]:
    """Run macOS Apple Vision framework (`VNRecognizeTextRequest` + `VNClassifyImageRequest`)."""
    ocr_lines: List[str] = []
    tags: List[str] = []
    try:
        import Quartz  # type: ignore
        import Vision  # type: ignore

        cf_url = Quartz.CFURLCreateWithFileSystemPath(
            None, str(image_path.resolve()), Quartz.kCFURLPOSIXPathStyle, False
        )
        handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(cf_url, None)

        text_req = Vision.VNRecognizeTextRequest.alloc().init()
        text_req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        text_req.setUsesLanguageCorrection_(True)

        cls_req = Vision.VNClassifyImageRequest.alloc().init()
        ok, _err = handler.performRequests_error_([text_req, cls_req], None)
        if not ok:
            ok2, _ = handler.performRequests_error_([text_req], None)
            if not ok2:
                return [], []

        # Sort OCR boxes top-to-bottom (Vision origin is bottom-left, so sort by -y bucket, then +x)
        raw_boxes: List[Tuple[float, float, str]] = []
        for obs in text_req.results() or []:
            cands = obs.topCandidates_(1)
            if not cands:
                continue
            txt = str(cands[0].string() or "").strip()
            if not txt:
                continue
            bb = obs.boundingBox()
            y_top = 1.0 - float(bb.origin.y + bb.size.height)
            x_left = float(bb.origin.x)
            raw_boxes.append((y_top, x_left, txt))

        # Group observations on the same horizontal row (~1.8% vertical tolerance)
        raw_boxes.sort(key=lambda item: (round(item[0] / 0.018), item[1]))
        current_row_bucket: Optional[int] = None
        current_parts: List[str] = []
        for y_top, _x_left, txt in raw_boxes:
            bucket = round(y_top / 0.018)
            if current_row_bucket is None or bucket == current_row_bucket:
                current_row_bucket = bucket
                current_parts.append(txt)
            else:
                ocr_lines.append("  ".join(current_parts))
                current_row_bucket = bucket
                current_parts = [txt]
        if current_parts:
            ocr_lines.append("  ".join(current_parts))

        for cobs in (cls_req.results() or [])[:12]:
            conf = float(cobs.confidence())
            if conf >= 0.25:
                ident = str(cobs.identifier() or "").strip()
                if ident:
                    tags.append(f"{ident} ({conf:.0%})")
                if len(tags) >= 6:
                    break
    except Exception:
        pass
    return ocr_lines, tags


def inspect_image_locally(image_path: Path, question: str = "") -> Dict[str, Any]:
    """Extract structured visual metadata, scene labels, and spatially ordered OCR text locally."""
    p = Path(image_path).expanduser().resolve()
    if not p.is_file():
        return {"success": False, "error": f"Image file not found: {p}"}

    width, height, fmt, mode = 0, 0, p.suffix.lstrip(".").upper(), "RGB"
    palette: List[str] = []
    try:
        from PIL import Image  # type: ignore

        with Image.open(p) as im:
            width, height = im.size
            fmt = str(im.format or fmt)
            mode = str(im.mode or mode)
            palette = _dominant_hex_colors(im)
    except Exception:
        pass

    ocr_lines, scene_tags = _apple_vision_ocr_and_tags(p)

    report_lines = [
        f"Image File: {p.name} ({p})",
        f"Format & Dimensions: {fmt} {width}x{height} px ({mode})" if width and height else f"Format: {fmt}",
    ]
    if palette:
        report_lines.append(f"Dominant Color Palette: {', '.join(palette)}")
    if scene_tags:
        report_lines.append(f"Visual Classification Tags: {', '.join(scene_tags)}")
    if question:
        report_lines.append(f"Inspection Focus: {question.strip()}")
    if ocr_lines:
        report_lines.append(f"\nVisible Text & UI/Slide Content ({len(ocr_lines)} spatial rows, top-to-bottom):")
        report_lines.extend(f"  {idx + 1:02d}. {ln}" for idx, ln in enumerate(ocr_lines[:220]))
    else:
        report_lines.append("\nVisible Text: (No machine-readable text detected in image; purely graphical/visual figure.)")

    return {
        "success": True,
        "path": str(p),
        "width": width,
        "height": height,
        "ocr_line_count": len(ocr_lines),
        "scene_tags": scene_tags,
        "palette": palette,
        "analysis": "\n".join(report_lines),
    }


def inspect_data_url_or_path_locally(url_or_path: str, question: str = "") -> Optional[str]:
    """Decode `data:image/...;base64,...` or `file://` path and return local visual inspection text."""
    raw = (url_or_path or "").strip()
    if not raw:
        return None
    if raw.startswith("data:image/") and ";base64," in raw:
        header, b64 = raw.split(";base64,", 1)
        ext = ".png"
        if "jpeg" in header or "jpg" in header:
            ext = ".jpg"
        elif "webp" in header:
            ext = ".webp"
        tmp_path: Optional[Path] = None
        try:
            data = base64.b64decode(b64)
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                tf.write(data)
                tmp_path = Path(tf.name)
            res = inspect_image_locally(tmp_path, question=question)
            return str(res.get("analysis") or "") if res.get("success") else None
        except Exception:
            return None
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass

    clean_p = raw[len("file://") :] if raw.startswith("file://") else raw
    cand = Path(clean_p).expanduser()
    if cand.is_file():
        res = inspect_image_locally(cand, question=question)
        return str(res.get("analysis") or "") if res.get("success") else None
    return None
