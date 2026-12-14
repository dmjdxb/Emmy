"""Cross-Platform On-Device Local Screenshot & Image Perception for Emmy (`macOS + Windows + Linux`).

Enables 100% local, zero-cloud, zero-extra-VRAM screenshot, chart, UI, equation, and document
image inspection when Emmy runs in Local mode (`http://127.0.0.1:8765/v1` or offline):
  - **macOS**: Apple Neural Engine `Vision` framework (`pyobjc-framework-Vision`):
    - `VNRecognizeTextRequest` (`.Accurate`) with top-to-bottom, left-to-right spatial sorting.
    - `VNClassifyImageRequest` scene/content taxonomy tags.
  - **Windows 10/11**: Built-in Windows WinRT `Windows.Media.Ocr.OcrEngine` (ships natively on every
    Windows 10/11 PC — zero extra downloads) via headless PowerShell WinRT invocation.
  - **Linux & Cross-Platform Fallbacks**: `rapidocr_onnxruntime` (if installed) or `tesseract` CLI OCR.
  - **All Platforms**: `Pillow` (`PIL.Image`) for resolution, aspect ratio, color mode, and dominant
    hex palette extraction (plus native multimodal cloud pass-through when `/compute cloud` is active).
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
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


def _windows_winrt_ocr(image_path: Path) -> List[str]:
    """Run Windows 10/11 built-in `Windows.Media.Ocr.OcrEngine` via headless PowerShell."""
    if sys.platform != "win32":
        return []
    ps_bin = shutil.which("powershell") or shutil.which("pwsh")
    if not ps_bin:
        return []
    ps_script = (
        "$ErrorActionPreference = 'Stop'\n"
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime\n"
        "$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]\n"
        "$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]\n"
        "$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]\n"
        "function Await($op, [Type]$t) {\n"
        "  $m = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {\n"
        "    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod\n"
        "  })[0].MakeGenericMethod($t)\n"
        "  $task = $m.Invoke($null, @($op)); $task.Wait(); return $task.Result\n"
        "}\n"
        "$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:EMMY_OCR_PATH)) ([Windows.Storage.StorageFile])\n"
        "$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])\n"
        "$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])\n"
        "$bmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])\n"
        "$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()\n"
        "if ($null -eq $eng) { $eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US')) }\n"
        "$res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])\n"
        "$lines = @($res.Lines | ForEach-Object { $_.Text })\n"
        "ConvertTo-Json -InputObject $lines -Compress\n"
    )
    try:
        env = os.environ.copy()
        env["EMMY_OCR_PATH"] = str(image_path.resolve())
        proc = subprocess.run(
            [ps_bin, "-NoProfile", "-NonInteractive", "-Command", ps_script],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            parsed = json.loads(proc.stdout.strip())
            if isinstance(parsed, str):
                return [parsed.strip()] if parsed.strip() else []
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def _portable_ocr_fallback(image_path: Path) -> List[str]:
    """Run RapidOCR (ONNX Runtime) or Tesseract CLI on Linux / Windows / macOS fallback."""
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        engine = RapidOCR()
        result, _ = engine(str(image_path))
        if result:
            boxes: List[Tuple[float, float, str]] = []
            for entry in result:
                pts, txt, _score = entry[0], str(entry[1] or "").strip(), entry[2]
                if not txt:
                    continue
                y_top = min(float(pt[1]) for pt in pts)
                x_left = min(float(pt[0]) for pt in pts)
                boxes.append((y_top, x_left, txt))
            boxes.sort(key=lambda item: (round(item[0] / 18.0), item[1]))
            return [b[2] for b in boxes]
    except Exception:
        pass

    tess_bin = shutil.which("tesseract")
    if tess_bin:
        try:
            proc = subprocess.run(
                [tess_bin, str(image_path), "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode == 0 and proc.stdout:
                return [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        except Exception:
            pass
    return []


def _extract_ocr_and_tags_cross_platform(image_path: Path) -> Tuple[List[str], List[str], str]:
    """Dispatch to native OS OCR engine: Apple Vision (macOS) -> WinRT OCR (Windows) -> RapidOCR/Tesseract."""
    if sys.platform == "darwin":
        lines, tags = _apple_vision_ocr_and_tags(image_path)
        if lines or tags:
            return lines, tags, "apple_vision_neural_engine"
    elif sys.platform == "win32":
        lines = _windows_winrt_ocr(image_path)
        if lines:
            return lines, [], "windows_media_ocr_winrt"

    fallback_lines = _portable_ocr_fallback(image_path)
    if fallback_lines:
        return fallback_lines, [], "portable_ocr_engine"
    return [], [], "pillow_geometry_palette"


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

    ocr_lines, scene_tags, ocr_backend = _extract_ocr_and_tags_cross_platform(p)

    report_lines = [
        f"Image File: {p.name} ({p})",
        f"Format & Dimensions: {fmt} {width}x{height} px ({mode})" if width and height else f"Format: {fmt}",
        f"Local Vision Engine: {ocr_backend}",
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
        "ocr_backend": ocr_backend,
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
