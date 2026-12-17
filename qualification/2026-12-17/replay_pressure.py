import json,math,statistics
from pathlib import Path
def rms(a,b):
    assert len(a)==len(b)
    return math.sqrt(statistics.fmean((x-y)**2 for x,y in zip(a,b)))
root = Path(__file__).resolve().parent / "final-grid"
if not __debug__:
    raise RuntimeError("Run with assertions enabled")
levels = json.loads((root / "study.json").read_bytes())["levels"]
assert len(levels) == 3
last=None
for level in levels:
    doc=json.loads((root / f"wing-{level['h']}.json").read_bytes())
    rows=doc['spanwise_cp_sections']
    assert len(rows)==7
    a=[];b=[];mins=[];targets=[]
    for st in sorted(rows):
        section=rows[st]
        mins.append(min(t['cp'] for t in section))
        targets.append(min(t['observed_cp'] for t in section))
        a.extend(t['cp'] for t in section)
        b.extend(t['observed_cp'] for t in section)
    assert len(a)==len(b)==271
    value=rms(mins,targets)/statistics.fmean(map(abs,targets))+.002
    assert abs(level['pressure_rmse']-rms(a,b)) < 1e-12 and abs(level['adjusted']-value)<1e-12
    if last is not None:assert abs(level['intergrid_rmse']-rms(a,last))<1e-12
    last=a
    print(level['cells'], 'all taps replayed', value, 'max station absolute error', max(abs(x-y) for x,y in zip(mins,targets)))
