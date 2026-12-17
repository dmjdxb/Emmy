"""Synthetic shared-service checks. Never start a server or request any external provider."""

from pathlib import Path
import json
import os
import sys
import shutil
import tempfile
from http.client import HTTPConnection

if sys.flags.optimize or not sys.flags.isolated:
    raise RuntimeError("Use staged backend Python -I, with assertions enabled")
if shutil.disk_usage(".").free <= 8 * 2**30:
    raise RuntimeError("Insufficient space for local qualification")
scratch = tempfile.TemporaryDirectory()
os.environ.update(HOME=scratch.name, HERMES_HOME=scratch.name, EMMY_HOME=scratch.name)
root = Path(sys.executable).resolve().parents[2]
sys.path.insert(0, str(root))


def health():
    c = HTTPConnection("127.0.0.1", 8765, timeout=3)
    c.request("GET", "/health")
    r = c.getresponse()
    d = json.loads(r.read())
    c.close()
    assert (
        r.status == 200
        and d["status"] == "ok"
        and d["engine"] == "energyir_emmy_local_mtw_ij_wave_swarm_v1"
    )
    if "crystal" in d:
        assert d["crystal"] == "qwen36_v12_winner_crystal"
    else:
        print("Legacy daemon health omits the model ID. Only the requested and returned ID can be checked.")
    print(
        {
            k: d.get(k)
            for k in ("active_ram_gb", "uptime_s", "requests_served", "crystal")
        },
        flush=True,
    )
    return d


before = health()
from energy.products.energyir_ij.energyir_decide import decisions
from energy.products.energyir_ij.replay_integrity import replay_decision, replay_science
from energy.products.energyir_ij.tier1_neural_hidden_tap import (
    compute_fused_hidden_states_128d,
)
import numpy as np

texts = ["The rider creates an override.", "The rider does not create an override."]
v, tag = compute_fused_hidden_states_128d(texts)
assert "live_qwen" in tag and v.shape == (2, 128) and not np.allclose(v[0], v[1])
for i, txt in enumerate(texts):
    docs = ["No changes.", txt]
    r = decisions.create(
        input=docs, questions={"p": dict(type="noul", prompt="override")}
    )
    a = r["answers"]["p"]
    print(
        "live",
        r["neural_hidden_tier"],
        a["probability"],
        a["governing_span"]["document"],
        flush=True,
    )
    assert (
        "live_qwen" in r["neural_hidden_tier"] and a["governing_span"]["document"] == 1
    )
    assert (a["probability"] > 0.5) == (i == 0) and replay_decision(r, docs)
print("PASS live fusion and replay", flush=True)
import plugins.energyir_compute as plugin


class Session:
    def __init__(self):
        self.tools = {}

    def register_tool(self, **kw):
        self.tools[kw["name"]] = kw["handler"]

    def register_command(self, *a, **kw):
        pass


s = Session()
plugin.register(s)
from energy.products.energyir_ij.replay_integrity import replay_geometry

docs = [
    "Résumé. The amendment establishes an override.",
    "The amendment does not establish an override.",
]
questions = dict(
    x=dict(type="noul", prompt="Does the amendment establish an override?"),
    spans=dict(type="span", target="amendment override"),
)
spec = {"response_types": [["1/2", 0, 0, 1], ["1/2", 1, 1, 1]], "intervention": 1}


def invoke(tool, **kwargs):
    d = json.loads(s.tools[tool](kwargs))
    assert d.get("status") not in ("ERROR", "UNAVAILABLE", "UNSUPPORTED"), str(d)[:300]
    return d


d = invoke(
    "energyir_decide",
    mode="create",
    documents=docs,
    questions=questions,
    causal_spec=spec,
)
assert replay_decision(d, docs, causal_spec=spec) and not replay_decision(d, docs)
assert (
    d["answers"]["x"]["polarity"] == "ambiguous"
    and "live_qwen" in d["neural_hidden_tier"]
)
print("PASS joint exhibit review", d["causal_grounding"], flush=True)
digest = invoke(
    "energyir_decide",
    mode="chat_digest",
    documents=docs,
    user_query="override",
    max_context_chars=2400,
)
assert len(digest["exhibits"]) == 2 and replay_decision(digest["portfolio"], docs)
print("PASS portfolio chat", flush=True)
for mode, params in [
    ("boundary_oracle_crt_congruence", dict(congruences=[[2, 6], [8, 12]])),
    ("high_dim_chordal_patchwork", dict(start=[1] * 1024, goal=[-1] * 1024)),
    (
        "rg_multiscale_zoom",
        dict(
            n_micro_cells=4,
            planted_fault_cells=[0],
            residuals=[0, 0, -1, 0],
            threshold=0.5,
        ),
    ),
    ("linear_feasibility", dict(A=[[1, -1], [-1, 1]], b=[1, -1])),
]:
    result = invoke("geometric_wave_reason", mode=mode, params=params)
    assert replay_geometry(result), str(result)[:300]
    print("PASS", mode, flush=True)
bad = invoke(
    "geometric_wave_reason",
    mode="rg_multiscale_zoom",
    params=dict(n_micro_cells=5, planted_fault_cells=[3]),
)
assert not bad["verified"] and not bad["passed"]
bad = invoke(
    "geometric_wave_reason",
    mode="linear_feasibility",
    params=dict(A=[[1]], b=[3]),
    render_3d=True,
)
assert bad["mathematics_verified"] and not bad["verified"] and not bad["passed"]
print("PASS refusal checks", flush=True)
policy = dict(
    weights=["1/2", "1/2"],
    obligations=["admissible"],
    alternatives={
        "run": [
            dict(loss=0, checks={"admissible": True}),
            dict(loss=10, checks={"admissible": True}),
        ],
        "wait": [dict(loss=3, checks={"admissible": True})] * 2,
    },
)
q = {
    k: dict(type="noul", prompt="Does the amendment establish an override?")
    for k in "xgsd"
}
q["d"]["lifted_override"] = dict(antecedent="x", general="g", specific="s")
joint = invoke("energyir_decide", mode="create", documents=docs, questions=q)
assert replay_decision(joint, docs)
assert joint["answers"]["d"]["opposing_counsel_interval"] == [0, 1]
print("PASS lifted joint sensitivity and ambiguity", flush=True)
p = dict(
    verify_lean4_cold=True,
    policy=policy,
    documents=docs,
    questions=questions,
    causal_spec=spec,
    family="ring",
    k="3/2",
    beta="3/4",
    candidates=[[1, 1]],
    local_ij=True,
    external_on_stall=False,
)
r = json.loads(s.tools["energyir_scientific_inquiry"](p))
print(
    r.get("status"),
    r.get("ai"),
    [x.get("coefficients") for x in r.get("candidates", []) if x["source"] == "ij"],
    flush=True,
)
after = health()
assert after["uptime_s"] >= before["uptime_s"]

assert r["ai"]["external"] == "unused" and any(
    x["source"] == "ij" for x in r["candidates"]
)
assert (
    r["verified"]
    and r["solution"]["source"] in ("ij", "residual_fit")
    and replay_science(r, p)
)
print(
    "PASS system recovery and replay. Winning source",
    r["solution"]["source"],
    r["solution"]["coefficients"],
)

assert r["policy_decision"]["optimal"] == ["wait"] and r["lean_proof"]["verified"]
print(
    "PASS simultaneous Lean identity, policy, two exhibits and Causa",
    r["lean_proof"]["lean"],
)

from energy.products.energyir_ij.scientific_inquiry import key

for field, wrong in (
    ("hopf_diagnostic", {}),
    ("swarm_updates", -1),
    ("disclosure_preview", "altered"),
):
    tampered = dict(r, **{field: wrong})
    tampered["content_sha256"] = key({
        k: v
        for k, v in tampered.items()
        if k not in ("content_sha256", "receipt_path", "shared_resident_35b_daemon")
    })
    assert not replay_science(tampered, p)
print("PASS three altered scientific receipts rejected after rehash")
scratch.cleanup()
