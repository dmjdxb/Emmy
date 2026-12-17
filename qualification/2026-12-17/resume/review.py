"""Standard-library cross-check. Place the unmodified public inputs in inputs/."""
import hashlib
import json
import math
from decimal import Decimal as D, localcontext
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
JPL = {
    "L1N": (5731, "a9ebe69b2db5b0bd8fd7e17d69e2d2f7d82c9e5e7b3f5d846dfa1f27f08b7bfa"),
    "L2S": (1535, "2ea0a8a36e5f9db458e61ef09a76474cb8516aed49a765ba10cd8f0c7b4cb586"),
}
NASA = "1e99e2ba5b70c2988c3a12b3daeaf1d31ebeed5a4241f15a77af5f95d49ba0ea"


def require(test, message):
    if not test:
        raise ValueError(message)


def raw(name, expected):
    data = (HERE / "inputs" / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, name)
    return data


def jacobi(family):
    count, expected = JPL[family]
    cat = json.loads(raw(family + ".json", expected), parse_float=D)
    require(len(cat["data"]) == count, "row count")
    with localcontext() as ctx:
        ctx.prec = 48
        mu = D(cat["system"]["mass_ratio"])
        worst = D(0)
        for row in cat["data"]:
            x, y, z, u, v, w, c = (D(row[cat["fields"].index(k)]) for k in
                                     ("x", "y", "z", "vx", "vy", "vz", "jacobi"))
            r = ((x+mu)**2 + y*y + z*z).sqrt()
            s = ((x+mu-1)**2 + y*y + z*z).sqrt()
            delta = x*x + y*y + 2*((1-mu)/r + mu/s) - (u*u + v*v + w*w) - c
            worst = max(worst, abs(delta))
        require(worst < D("1e-10"), family)
        return dict(rows=count, maximum_absolute_discrepancy=str(worst))


def taps():
    rows = {}
    for line in raw("ONERAb114.tec", NASA).decode("ascii").splitlines():
        fields = line.split()
        if fields and fields[0].isdigit():
            x, y, z, cp = map(float, fields[1:])
            key = (f"eta_{y:.2f}", "upper" if z > 0 else "lower" if z < 0 else "edge", x)
            require(key not in rows, "duplicate tap")
            rows[key] = cp
    require(len(rows) == 271, "pressure file")
    return rows


def rms(a, b):
    require(a.keys() == b.keys(), "mismatched inputs")
    return math.sqrt(fmean((a[k]-b[k])**2 for k in a))


def minima(a):
    return {y: min(cp for k, cp in a.items() if k[0] == y) for y in {k[0] for k in a}}


def replay(doc, reference, last=None):
    field = {}
    for station, rows in doc["spanwise_cp_sections"].items():
        for row in rows:
            key = (station, row["surface"], row["x_over_c"])
            require(key not in field and reference[key] == row["observed_cp"], "altered tap")
            require(math.isfinite(row["cp"]), "nonfinite pressure")
            field[key] = row["cp"]
    curve = rms(field, reference)
    ref = minima(reference)
    require(len(ref) == 7, "missing station")
    adjusted = rms(minima(field), ref)/fmean(map(abs, ref.values())) + .002
    c = doc["experimental_comparison"]
    require(c["sha256"] == NASA and c["test_conditions_match"] and
            c["matched"] == c["total"] == 271, "wrong conditions or data")
    require(not c["validated"], "experimental validation not established")
    require(abs(c["cp_rmse"] - curve) < 1e-12 and
            abs(c["relative_minimum_rms"]+.002-adjusted) < 1e-12, "score mismatch")
    return field, dict(cells=doc["final_cells"], adjusted=adjusted, curve=curve,
                       under_limit=adjusted < .045, intergrid=None if last is None else rms(field, last))


if __name__ == "__main__":
    results = {f: jacobi(f) for f in JPL}
    ref = taps()
    results["earlier_kernel"] = replay(json.loads((HERE/"refined.json").read_bytes()), ref)[1]
    grid = HERE / "grid"
    long = json.loads((HERE/"long-wing.json").read_bytes())
    require(long["numerical_checks_passed"] and long["passed"] is False, "unexpected wing status")
    results["desktop_long_run"] = replay(long, ref)[1]
    wide = json.loads((HERE/"farfield.json").read_bytes())
    require(wide["experimental_comparison"]["c11_source_sha256"] ==
            long["experimental_comparison"]["c11_source_sha256"], "wrong extended kernel")
    results["wide_grid"] = []
    previous = None
    for filename in ("wide-0.105.json", "wide-0.08.json", "farfield.json"):
        doc = json.loads((HERE/filename).read_bytes())
        c = doc["experimental_comparison"]
        require(c["c11_source_sha256"] == long["experimental_comparison"]["c11_source_sha256"]
                and doc["farfield_box"] == [[-6, 8], [0, 7], [-6, 6]]
                and doc["farfield_mesh_size"] == 2 and c["last_stage_density_rhs_rms"][-1][0] == 5000,
                "incompatible wider domain")
        previous, stats = replay(doc, ref, previous)
        stats["minimum_cfl"] = c["minimum_cfl"]
        stats["late_pressure_change"] = c["wall_cp_change_rms"]
        results["wide_grid"].append(stats)
    _, middle, fine = results["wide_grid"]
    results["wide_intergrid_ratio"] = fine["intergrid"]/middle["intergrid"]
    last = None
    study = json.loads((grid/"study.json").read_bytes())
    results["current_kernel"] = []
    require([l["h"] for l in study["levels"]] == [.105, .08, .06], "unexpected mesh sequence")
    for level in study["levels"]:
        doc = json.loads((grid/f'wing-{level["h"]}.json').read_bytes())
        comparison = doc["experimental_comparison"]
        require(comparison["c11_source_sha256"] == level["c11_source_sha256"] ==
                long["experimental_comparison"]["c11_source_sha256"], "kernel mismatch")
        require(comparison["last_stage_density_rhs_rms"][-1][0] == study["steps"],
                "wrong residual state")
        last, stats = replay(doc, ref, last)
        require(level["cells"] == stats["cells"] and
                level["within_pressure_limit"] == stats["under_limit"] and
                abs(level["adjusted"] - stats["adjusted"]) < 1e-12 and
                abs(level["pressure_rmse"] - stats["curve"]) < 1e-12, "study mismatch")
        if stats["intergrid"] is not None:
            require(abs(level["intergrid_rmse"] - stats["intergrid"]) < 1e-12, "grid mismatch")
        results["current_kernel"].append(stats)
    require(len(results["current_kernel"]) == 3, "missing grid")
    _, middle, fine = results["current_kernel"]
    ratio = fine["intergrid"]/middle["intergrid"]
    require(abs(ratio - study["refinement_contraction"][0]) < 1e-12, "contraction error")
    results["intergrid_ratio"] = ratio
    print(json.dumps(results, indent=2, allow_nan=False))
