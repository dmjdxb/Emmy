"""Offline test for the backend archive. Invoke with the bundled Python -I."""

from pathlib import Path
import json
import sys
from unittest.mock import patch

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "plugins/energyir_compute"))
import frontier_tools_defs as tools
from energy.products.energyir_ij import energyir_decide as api
from energy.products.energyir_ij.replay_integrity import (
    replay_geometry,
    replay_decision,
)
from energy.products.energyir_ij.geometric_wave_engine import (
    GeometricWaveReasoningEngine,
)
from energyir_wave import core
from energy.synthesis.amr_unstructured_gpu import E8Unstructured3DC11Kernel
from energy.products.energyir_ij.verified_3d_pipeline import load_vgb_3d_library
from energy.products.energyir_ij.evidence_ranker import PROFILE
import tempfile
from physir.decide import screen_engineering_spec_and_errata
from cspe.energyir_bridge import binary_response_types


def require(condition, stage):
    if not condition:
        raise RuntimeError(stage)


with patch("subprocess.run", side_effect=RuntimeError("unexpected external helper")):
    engine = GeometricWaveReasoningEngine()
    for lib in [
        api.get_decide_simd_lib(),
        load_vgb_3d_library(),
        engine.mm._lib,
        engine.wave_v2._lib,
        core._LIB,
        E8Unstructured3DC11Kernel.get().lib,
    ]:
        require(
            lib and Path(lib._name).resolve().is_relative_to(root),
            "nonpackaged library",
        )
        print(Path(lib._name).name)
    p = dict(
        point_a_2x=[-2, -2, 0, 0, 0, 0, 0, 0], point_b_2x=[-2, 0, 0, -2, 0, 0, 0, 0]
    )
    r = json.loads(
        tools.geometric_wave_reason_handler(dict(mode="weyl_orbit", params=p))
    )
    require(replay_geometry(r), "orbit replay")
    require(not engine.reason("floquet_induction", {}).verified, "empty map")
    require(PROFILE.is_file() and PROFILE.resolve().is_relative_to(root), "evidence profile")
    with tempfile.TemporaryDirectory() as target:
        scene_request = dict(mode="port_hamiltonian_vertical", render_3d=True,
             params=dict(vertical="silicon", out_dir=target, caption_sentences=["Late cell #73."],
                         timing_paths=[dict(path_id="late",cell_id=73, nominal_delay_ps=450,
                                            pdn_current_spike_ma=0,pdn_impedance_ohm=1)]))
        scene = json.loads(tools.geometric_wave_reason_handler(scene_request))
        require(scene.get("passed") and scene["visual_critic_audit"]["passed"],
                scene.get("error", "packaged renderer and caption audit"))
        require(scene["result_payload"]["verified_3d"]["finding_sources"] == ["late"],
                "finding provenance")
    docs = ["No changes.", "The rider does not create an override."]
    questions = {k: dict(type="noul", prompt="override") for k in "xgsd"}
    questions["d"]["lifted_override"] = dict(antecedent="x", general="g", specific="s")
    response = api.decisions.create(input=docs, questions=questions)
    require(
        response["answers"]["x"]["probability"] < 0.5
        and replay_decision(response, docs),
        "decision replay",
    )
    require(response["manifest"]["joint"]["mass"], "joint witness")
for name in ("energy", "cspe", "sdsc_engines", "physir", "energyir_wave"):
    require(Path(sys.modules[name].__file__).resolve().is_relative_to(root), name)
print("PASS archive imports, native libraries, geometry, decision and joint replay")

# Execute a real packaged graph witness. A valid file signature alone cannot
# establish that the OS will actually launch this copy of the Lean kernel.
from cspe.energyir_bridge import _default_lean_general_id_kernel

kernel = _default_lean_general_id_kernel()
require(kernel and kernel.resolve().is_relative_to(root), "missing packaged Causa kernel")
spec = dict(query_kind="do", treatment="X", outcome="Y", directed_edges=[["X", "Y"]],
            variables=[dict(name=name, role=role, time=i, observed=True, value=0.5)
                       for i, (name, role) in enumerate([("X", "treatment"), ("Y", "outcome")])])
observations = ["Synthetic observation"]
causal = api.decisions.create(input=observations, causal_spec=spec,
                              questions=dict(x=dict(type="span", target="observation")))
graph = causal["causal_grounding"]
require(graph["intervention_graph_lean_verified"] and not graph["identified"]
        and replay_decision(causal, observations, causal_spec=spec), "Causa graph witness")
print("PASS packaged Lean kernel execution and causal replay")

model = dict(
    family="polynomial", flow=[[[1, [0, 1]]], [[-1, [1, 0]]]], basis=[[2, 0], [0, 2]]
)
from energy.products.energyir_ij.replay_integrity import replay_science
import tempfile
import os

with (
    tempfile.TemporaryDirectory() as scratch,
    patch.dict(os.environ, {"EMMY_HOME": scratch, "HOME": scratch}),
):
    inquiry = json.loads(tools.science_handler(model))
    require(
        inquiry.get("verified") and replay_science(inquiry, model), "polynomial inquiry"
    )
    bad = json.loads(tools.science_handler(dict(model, candidates=[[[1, [1, 1]]]])))
    require(
        bad.get("status") == "UNRESOLVED" and bad.get("verified") is False,
        "false integral",
    )
print("PASS polynomial discovery and rejection in isolated backend")

from energy.products.energyir_ij.crystal_orbits import orbit
require(orbit(225,[0,0,0])["site_multiplicity"]==4,"crystal symmetry")
print("PASS fractional site symmetry")

import yaml
import z3

cfg = yaml.safe_load((root / "cli-config.yaml.example").read_text())
crystal = "qwen36_v12_winner_crystal"
loopback = "http://127.0.0.1:8765/v1"
require(cfg["model"]["default"] == cfg["model"]["worker"] == crystal, "model")
require(cfg["model"]["base_url"] == cfg["energyir"]["local_base_url"] == loopback, "route")
require(cfg["energyir"]["compute_mode"] == "local", "local startup")
for route in [cfg["delegation"], *cfg["auxiliary"].values(), *cfg["effort_tiers"]["tiers"]]:
    require(route["model"] == crystal and route["base_url"] == loopback, "worker route")
require(Path(z3.__file__).resolve().is_relative_to(root), "external Z3")
x = z3.Real("x")
solver = z3.Solver()
solver.add(x >= 0, x < 0)
require(solver.check() == z3.unsat, "Z3 failed")
docs = ["Unrelated heading.", "The seal must tolerate differential pressure of 2 MPa."]
ans = api.decisions.create(input=docs, questions={"q": dict(type="span", prompt="differential pressure")})
require(ans["answers"]["q"]["document"] == 1 and replay_decision(ans, docs), "span replay")
print("PASS Crystal seed, Z3 and multi-document evidence replay")

# Check the shipped profile in isolation without contacting a model.
from types import SimpleNamespace
from robin import config as profile_config
from robin.models import effort_to_model
from tui_gateway.server import _apply_effort_to_agent

with patch.object(profile_config, "load_config", return_value=cfg):
    agent = SimpleNamespace(model=crystal, provider="together")
    for tier in ("quick", "max", "balanced"):
        require(effort_to_model(tier) == (crystal, "together"), "effort model")
        _apply_effort_to_agent({"agent": agent, "effort": tier})
        require(agent.reasoning_config == {"enabled": tier != "quick", "effort": tier}, "Wave effort")
print("PASS Crystal, Wave tiers and delegated endpoints")
