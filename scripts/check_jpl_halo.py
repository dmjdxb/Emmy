"""Independent public reference challenge. Run with the staged backend Python.

Input from https://ssd-api.jpl.nasa.gov/periodic_orbits.api?sys=earth-moon&family=halo&libr=1&branch=N
For the held-out southern L2 family use libr=2&branch=S and --family L2S.
Pass the API JSON file and an empty output directory. No network or model needed.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import sympy as sp
from scipy.integrate import solve_ivp


def request(mu):
    # Lift the two inverse distances so the field is polynomial over Q.
    variables = sp.symbols("x y z u v w r s")
    x, y, z, u, v, w, r, s = variables
    q = (1-mu)*r**3 + mu*s**3
    flow = [u, v, w, x+2*v-(x+mu)*q+mu*s**3, y-2*u-y*q, -z*q,
            -r**3*((x+mu)*u+y*v+z*w), -s**3*((x+mu-1)*u+y*v+z*w)]
    def terms(expr):
        return [[str(c),list(p)] for p,c in sp.Poly(expr,*variables).terms()]
    basis = [p for _,p in terms(sum(variables)+sum(variables)**2)]
    return variables, dict(family="polynomial", flow=list(map(terms,flow)), basis=basis,
                           verify_lean4_cold=True)


def challenge(file, out, family="L1N"):
    from frontier_tools_defs import science_handler
    from energy.products.energyir_ij.replay_integrity import replay_science

    raw = file.read_bytes()
    cat = json.loads(raw)
    branch, point = {"L1N": ("N", "1"), "L2S": ("S", "2")}[family]
    if (cat["system"]["name"], cat["family"], cat["branch"], str(cat["libration_point"])) != (
            "Earth-Moon","halo",branch,point):
        raise ValueError(f"expected Earth-Moon {family} halo family")
    mu = sp.Rational(cat["system"]["mass_ratio"])
    variables, model = request(mu)
    receipt = json.loads(science_handler(model))
    out.mkdir(parents=True, exist_ok=True)
    (out/"discovery.json").write_text(json.dumps(receipt,indent=2))
    if not receipt.get("verified") or not replay_science(receipt,model):
        raise ArithmeticError("discovery or replay failed")
    if len(receipt["solutions"]) != 1 or receipt["rank"] != 43:
        raise ArithmeticError("expected a unique invariant up to scale")
    x,y,z,u,v,w,r,s = variables
    law = sum(sp.Rational(c)*sp.prod(a**b for a,b in zip(variables,p))
              for c,p in receipt["solutions"][0])
    law = sp.expand(law/law.coeff(x,2))
    if sp.expand(law-(x*x+y*y+2*((1-mu)*r+mu*s)-u*u-v*v-w*w)) != 0:
        raise ArithmeticError("wrong invariant")
    evaluate = sp.lambdify(variables,law,"numpy")
    m = float(mu)
    def jacobi(state):
        x,y,z = state[:3]
        return evaluate(*state, 1/np.sqrt((x+m)**2+y*y+z*z),
                        1/np.sqrt((x+m-1)**2+y*y+z*z))
    def rhs(t,state):
        # Independent six-coordinate dynamics without augmented states.
        pos, vel = state[:3], state[3:]
        acc = np.array([pos[0]+2*vel[1],pos[1]-2*vel[0],0.])
        for center,mass in ((-m,1-m),(1-m,m)):
            delta = pos - [center,0,0]
            acc -= mass*delta/np.linalg.norm(delta)**3
        return np.r_[vel,acc]
    data = np.array(cat["data"],dtype=float)[:,[cat["fields"].index(k) for k in
                   ("x","y","z","vx","vy","vz","jacobi","period")]]
    if len(data) != int(cat["count"]) or len(data)<9 or not np.isfinite(data).all():
        raise ValueError("incomplete catalogue")
    mismatch = jacobi(data[:,:6].T)-data[:,6]
    control = np.max(abs(mismatch+0.01*data[:,0]**2))
    tests = []
    for i in np.linspace(0,len(data)-1,9,dtype=int):
        initial,period = data[i,:6],data[i,7]
        sol = solve_ivp(rhs,(0,period),initial,method="DOP853",rtol=2e-12,atol=1e-14)
        if not sol.success:
            raise ArithmeticError(sol.message)
        tests.append(dict(index=int(i),closure=float(np.linalg.norm(sol.y[:,-1]-initial)),
                          drift=float(np.max(abs(jacobi(sol.y)-data[i,6])))))
    result = dict(family=family, catalog_sha256=hashlib.sha256(raw).hexdigest(), rows=len(data),
                  max_abs_error=float(np.max(abs(mismatch))), control_error=float(control),
                  periodic_orbits=tests, invariant=str(law), replay=True,
                  scope="Lifted polynomial identity and numerical reference comparison")
    result["passed"] = (result["max_abs_error"] < 1e-10 and result["control_error"] > 1e-5
                        and all(t["closure"] < 1e-6 and t["drift"] < 1e-8 for t in tests))
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps(result))
    return result["passed"]


if __name__ == "__main__":
    sys.path.insert(0,str(Path(sys.executable).parents[2]/"plugins/energyir_compute"))
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--family", choices=["L1N", "L2S"], default="L1N")
    args = parser.parse_args()
    sys.exit(0 if challenge(args.catalog, args.out, args.family) else 1)
