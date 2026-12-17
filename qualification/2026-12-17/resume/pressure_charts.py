"""Render the archived surface data into local, self-contained HTML."""
from pathlib import Path
import json
import math


def main():
    folder = Path(__file__).resolve().parent
    runs = [("long-wing.json", "Emmy · 5,000 steps", "#00746c"),
            ("farfield.json", "Wide · 36,151 cells", "#b4491a"),
            ("grid/wing-0.06.json", "Emmy · 2,400 steps", "#6654b0"),
        ("wide-0.08.json", "Wide · 23,620 cells", "#305aca"),
        ("wide-0.105.json", "Wide · 16,018 cells", "#944478")]
    cases = [json.loads((folder/name).read_bytes()) for name, _, _ in runs]
    html = ['''<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ONERA M6 pressure traces</title>
    <style>
    body{background:#f3f5f6;color:#172c40;margin:3% auto;padding:0 3%;max-width:1100px;font:16px/1.5 system-ui}
    h1,h2,p{margin:.4em 0}h2{font-size:1.1rem}h1{font-size:clamp(25px,4vw,42px);line-height:1.15}
    small{letter-spacing:.1em;font-weight:700}article{background:white;padding:14px;border:1px solid #dce4e9;break-inside:avoid}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:14px;margin:18px 0}
    label{display:inline-block;padding:4px 10px 4px 2px;font-weight:650}svg{width:100%;display:block}
    text{font:12px system-ui;fill:#425566}a{color:#00746c}table{width:100%;border-collapse:collapse;font-size:14px}
    th,td{text-align:right;padding:7px 3px;border-bottom:1px solid #e5e8ed}th:first-child,td:first-child{text-align:left}
    #c0:not(:checked)~main .r0,#c1:not(:checked)~main .r1,#c2:not(:checked)~main .r2,#c3:not(:checked)~main .r3,#c4:not(:checked)~main .r4{display:none}
    </style><small>PHYSIR &nbsp; / &nbsp; NASA GLENN TEST 2308 &nbsp; / &nbsp; 17 DEC 2026</small>
    <h1>ONERA M6 surface pressure</h1>
    <p>Black circles mark measured taps. Solid lines follow upper surface predictions and dashed lines follow the lower surface. Lines connect samples for readability. More negative pressure coefficients appear higher.</p>
    <p>Toggle the computed curves below. Each table uses all taps at that station. The pressure gate uses the seven station minima together.</p>''']
    for i, (_, name, color) in enumerate(runs):
        html.append(f'<input type=checkbox id="c{i}" {"checked" if i < 3 else ""}><label for="c{i}" style="color:{color}">{name}</label>')
    html.append("<main>")
    for station, rows in sorted(cases[0]["spanwise_cp_sections"].items()):
        eta = int(round(100*float(station[4:])))
        html.append(f'<article><h2>{eta}% span · {len(rows)} taps</h2><svg viewBox="0 0 470 270" role="img" aria-label="Pressure at {eta} percent span">')
        def x(v):
            return 52 + 393*v
        def y(v):
            return 23 + 79*(v+1.5)
        for j in range(-3, 3):
            h = y(j/2)
            html.append(f'<path d="M52 {h}H445" stroke="#d6dfe6"/><text x="44" y="{h+4}" text-anchor="end">{j/2:.1f}</text>')
        for j in range(6):
            pos = x(j/5)
            html.append(f'<text x="{pos}" y="243" text-anchor="middle">{j/5:.1f}</text>')
        html.append('<text x="16" y="12">Cp</text><text x="168" y="263">Chord position x/c</text>')
        metrics = []
        for i, (_, name, color) in enumerate(runs):
            samples = cases[i]["spanwise_cp_sections"][station]
            ref = lambda seq: [(v["surface"], v["x_over_c"], v["observed_cp"]) for v in seq]
            if ref(samples) != ref(rows):
                raise ValueError("incompatible tap order")
            err = math.sqrt(sum((v["cp"] - v["observed_cp"])**2 for v in samples)/len(rows))
            minimum = min(v["cp"] for v in samples)
            metrics.append(f'<tr><td style="color:{color}">{name}</td><td>{minimum:.3f}</td><td>{err:.3f}</td></tr>')
            for side, style in (("upper","none"),("lower","5 3")):
                points = sorted((v["x_over_c"],v["cp"]) for v in samples if v["surface"] in (side,"edge"))
                coords = " ".join(f"{x(a):.2f},{y(b):.2f}" for a,b in points)
                html.append(f'<polyline class="r{i}" points="{coords}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{style}"/>')
        for row in rows:
            a, b = row["x_over_c"], row["observed_cp"]
            html.append(f'<circle cx="{x(a)}" cy="{y(b)}" r="2.7" fill="#182331" stroke="white" stroke-width=".6"><title>{row["surface"]} · x/c {a} · Cp {b}</title></circle>')
        html.append('</svg><table><tr><th>Series</th><th>Minimum Cp</th><th>RMSE</th></tr>')
        html.append(f'<tr><td>Experiment</td><td>{min(v["observed_cp"] for v in rows):.3f}</td><td>—</td></tr>')
        html.extend(metrics)
        html.append("</table></article>")
    html.append('<article><h2>All 271 measurements</h2><table><tr><th>Series</th><th>Adjusted error</th><th>RMSE</th></tr>')
    for doc, (_, name, color) in zip(cases,runs):
        c = doc["experimental_comparison"]
        html.append(f'<tr><td style="color:{color}">{name}</td><td>{c["relative_minimum_rms"]+.002:.2%}</td><td>{c["cp_rmse"]:.3f}</td></tr>')
    html.append('''</table><p>The adjusted error must be below 4.5%. It includes the 0.2 percentage point allowance. The longer runs use CFL 0.80. The shorter run uses CFL 0.42.</p>
    <p>The larger box also changes the outer mesh. This comparison alone cannot isolate boundary effects or establish grid independence.</p>
    <a href="https://www.grc.nasa.gov/www/wind/valid/m6wing/m6wing.html">NASA Glenn archive</a></article></main></html>''')
    (folder/"pressure.html").write_text("\n".join(html),encoding="utf-8")


if __name__ == "__main__":
    main()
