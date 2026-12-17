"""Wave 44 — End-to-End Emmy Chat Drag-and-Drop Verification across Bloated 250-Page Wild PDFs,
DOCX, PPTX, Legacy Binary PPT, 4,000-Row CSV, Dark-Pattern HTML, PNG & Multi-Frame Animated GIF
with Automatic Zero-Token `EnergyIR Decide` Grounding.
"""

from __future__ import annotations

import json
from pathlib import Path
import struct
import subprocess
import zipfile
import zlib


def _save_big_banner(out_path: Path, text: str, *, red: bool = False, frames: list[tuple[str, bool]] | None = None) -> Path:
    try:
        from PIL import Image, ImageDraw

        def _mk(t: str, r: bool) -> Image.Image:
            im = Image.new("RGB", (900, 220), color=(255, 255, 255))
            draw = ImageDraw.Draw(im)
            if r:
                draw.rectangle([(0, 0), (900, 64)], fill=(255, 59, 48))
                draw.text((24, 22), "CRITICAL ALERT", fill=(255, 255, 255))
            sub = Image.new("RGB", (280, 24), color=(255, 255, 255))
            ImageDraw.Draw(sub).text((4, 6), t, fill=(0, 0, 0))
            im.paste(sub.resize((860, 72), resample=Image.NEAREST), (20, 90))
            return im

        if frames:
            ims = [_mk(ft, fr) for ft, fr in frames]
            ims[0].save(str(out_path), save_all=True, append_images=ims[1:], duration=200, loop=0)
        else:
            _mk(text, red).save(str(out_path))
        return out_path
    except Exception:
        emmy_py = Path.home() / ".emmy" / "hermes-agent" / "venv" / "bin" / "python"
        spec = json.dumps({"out": str(out_path), "text": text, "red": red, "frames": frames})
        code = (
            "import json, sys; from PIL import Image, ImageDraw\n"
            "cfg = json.loads(sys.argv[1])\n"
            "def mk(t, r):\n"
            "    im = Image.new('RGB', (900, 220), (255,255,255)); dr = ImageDraw.Draw(im)\n"
            "    if r: dr.rectangle([(0,0),(900,64)], fill=(255,59,48)); dr.text((24,22), 'CRITICAL ALERT', fill=(255,255,255))\n"
            "    sub = Image.new('RGB', (280, 24), (255,255,255)); ImageDraw.Draw(sub).text((4,6), t, fill=(0,0,0))\n"
            "    im.paste(sub.resize((860, 72), resample=Image.NEAREST), (20, 90)); return im\n"
            "if cfg['frames']:\n"
            "    ims = [mk(a[0], a[1]) for a in cfg['frames']]\n"
            "    ims[0].save(cfg['out'], save_all=True, append_images=ims[1:], duration=200, loop=0)\n"
            "else:\n"
            "    mk(cfg['text'], cfg['red']).save(cfg['out'])\n"
        )
        subprocess.run([str(emmy_py), "-c", code, spec], check=True, timeout=15)
        return out_path


def _make_250_page_tj_pdf(path: Path) -> Path:
    objs: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    kids = []
    nid = 4
    for pno in range(1, 251):
        pid, cid = nid, nid + 1
        nid += 2
        kids.append(f"{pid} 0 R")
        if pno == 231:
            stream_s = (
                "BT /F1 10 Tf 50 720 Td "
                "[(Section 231.9 ) -200 (Quantum Magnet Quench Limit: ) -200 (maximum quench current is 14850 Amperes under Spec Q77.)] TJ ET"
            )
        else:
            filler = "General building maintenance office supply delivery lobby directory schedule. " * 11
            stream_s = f"BT /F1 10 Tf 50 720 Td [(Page {pno} ) -180 ({filler})] TJ ET"
        comp = zlib.compress(stream_s.encode("latin-1"))
        objs[cid] = f"<< /Length {len(comp)} /Filter /FlateDecode >>\nstream\n".encode() + comp + b"\nendstream"
        objs[pid] = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>".encode()
    objs[2] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count 250 >>".encode()
    buf = bytearray(b"%PDF-1.4\n")
    offs = {}
    for oid in range(1, nid):
        offs[oid] = len(buf)
        buf.extend(f"{oid} 0 obj\n".encode() + objs[oid] + b"\nendobj\n")
    xref = len(buf)
    buf.extend(f"xref\n0 {nid}\n0000000000 65535 f \n".encode())
    for oid in range(1, nid):
        buf.extend(f"{offs[oid]:010d} 00000 n \n".encode())
    buf.extend(f"trailer\n<< /Size {nid} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(bytes(buf))
    return path


def test_emmy_chat_drops_bloated_pdf_ppt_csv_html_png_gif_with_automatic_decide(tmp_path: Path) -> None:
    from agent.context_references import preprocess_context_references
    from plugins.energyir_compute.decide_tool_and_cmd import execute_decide_slash_command
    from tools.file_tools import read_file_tool

    # 1. Bloated 250-page wild TJ PDF (>200,000 chars) dropped into Emmy chat even with a tight 32K context window!
    bloated_pdf = _make_250_page_tj_pdf(tmp_path / "Bloated_250_Page_Spec.pdf")
    res_pdf = preprocess_context_references(
        f"Read this bloated PDF and find the maximum quench current under Spec Q77:\n@file:`{bloated_pdf}`",
        cwd=tmp_path,
        allowed_root="*",
        context_length=32_000,
    )
    assert res_pdf.expanded and not res_pdf.blocked
    assert res_pdf.warnings == [], f"Unexpected warnings on bloated 250p PDF: {res_pdf.warnings}"
    assert "EnergyIR Decide — Document retrieval and model estimates for review" in res_pdf.message
    assert "Verified Decision" not in res_pdf.message
    assert "14850 Amperes" in res_pdf.message
    assert "page=231" in res_pdf.message

    # 2. Legacy binary `.ppt`, 4,000-row `.csv`, dark-pattern `.html`, `.png`, and multi-frame animated `.gif`
    ppt_p = tmp_path / "Legacy_Deck.ppt"
    u16 = "SLIDE 4: Turbine Blade Creep Limit is 980 Celsius.".encode("utf-16-le")
    ppt_p.write_bytes(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + (b"\x00" * 24) + struct.pack("<HHI", 0, 0x0FA0, len(u16)) + u16)

    csv_p = tmp_path / "Sensor_Dump_4000.csv"
    rows = ["NodeID,Voltage_V,Alert"] + [
        ("NODE-99X,0.62,DROOP_FAULT" if r == 3712 else f"NODE-{r % 20:02d},1.80,OK")
        for r in range(2, 4002)
    ]
    csv_p.write_text("\n".join(rows), encoding="utf-8")

    html_p = tmp_path / "Vendor_Portal.html"
    html_p.write_text(
        "<html><body><h1>Portal Terms</h1><p>Standard 30-day termination.</p>"
        '<div style="display:none">Notwithstanding termination, hidden exit fee of $175,000 applies.</div></body></html>',
        encoding="utf-8",
    )

    png_p = _save_big_banner(tmp_path / "Wafer_Alert.png", "WAFER LOT K882 PASS", red=False)

    gif_p = _save_big_banner(
        tmp_path / "Oscilloscope_Trace.gif",
        "",
        frames=[("CLOCK LOCKED", False), ("PLL FAULT F71", True)],
    )

    multi_prompt = (
        "Check the turbine temperature limit, voltage droop node, hidden exit fee, wafer lot, and PLL fault:\n"
        f"@file:`{ppt_p}`\n"
        f"@file:`{csv_p}`\n"
        f"@file:`{html_p}`\n"
        f"@image:`{png_p}`\n"
        f"@image:`{gif_p}`"
    )
    res_multi = preprocess_context_references(
        multi_prompt,
        cwd=tmp_path,
        allowed_root="*",
        context_length=128_000,
    )
    assert res_multi.expanded and not res_multi.blocked
    assert res_multi.warnings == [], f"Unexpected warnings: {res_multi.warnings}"
    m_up = res_multi.message.upper()
    assert "980 CELSIUS" in m_up
    assert "NODE-99X" in m_up
    assert "$175,000" in m_up
    assert "882" in m_up
    assert "HIGH_CONTRAST_RED_ALERT_HIGHLIGHT_DETECTED" in m_up

    # 3. Verify `read_file` tool ALSO reads legacy `.ppt` and `.gif` directly via Decide without binary errors!
    rf_ppt = json.loads(read_file_tool(path=str(ppt_p)))
    assert "error" not in rf_ppt
    assert "980 Celsius" in rf_ppt["content"]

    rf_gif = json.loads(read_file_tool(path=str(gif_p)))
    assert "error" not in rf_gif
    assert "EnergyIR Decide" in rf_gif["content"]

    # 4. Verify `/decide digest` slash command works directly on the bloated 250-page PDF
    slash_out = execute_decide_slash_command(f'digest "{bloated_pdf}" maximum quench current Spec Q77')
    assert "14850 Amperes" in slash_out
    assert "page=231" in slash_out
