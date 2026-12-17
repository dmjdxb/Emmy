"""Exercise the tool registry and loopback protocol without an external provider."""

import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "plugins" / "energyir_compute")
)
from decide_tool_and_cmd import energyir_decide_handler, resident_scientific_tool
from frontier_tools_defs import geometric_wave_reason_handler, science_handler


def test_legacy_service_does_not_receive_exhibits():
    health = dict(
        status="ok",
        engine="energyir_emmy_local_mtw_ij_wave_swarm_v1",
        crystal="qwen36_v12_winner_crystal",
    )
    payload = dict(mode="create", documents=["The rider contains no override."])
    with patch("http.client.HTTPConnection") as conn:
        resp = conn.return_value.getresponse.return_value
        resp.status = 200
        for d in (health, dict(health, scientific_tools_protocol=2, crystal="wrong")):
            resp.read.return_value = json.dumps(d).encode()
            assert resident_scientific_tool("decide", payload) is None
        assert all(c.args[0] == "GET" for c in conn.return_value.request.call_args_list)
        resp.read.side_effect = [
            json.dumps(dict(health, scientific_tools_protocol=2)).encode(),
            b'{"verified":true,"status":"PROVED"}',
        ]
        assert resident_scientific_tool("decide", payload) is None
        assert conn.return_value.request.call_args.args[:2] == ("POST", "/v1/decide")
        assert all(c.args == ("127.0.0.1", 8765) for c in conn.call_args_list)


def test_default_decide_and_portfolio():
    docs = ["No changes.", "The rider does not contain an override."]
    create = json.loads(energyir_decide_handler(dict(documents=docs)))
    answer = create["answers"]["primary_check"]
    assert (
        answer["polarity"] == "negated"
        and answer["polarity_evidence"][0]["document"] == 1
    )
    digest = json.loads(
        energyir_decide_handler(
            dict(documents=docs, mode="chat_digest", user_query="override")
        )
    )
    assert len(digest["exhibits"]) == 2
    assert digest["portfolio"]["answers"]["query"]["probability"] < 0.5


def test_geometry_incomplete_and_visual():
    def call(**kwargs):
        return json.loads(geometric_wave_reason_handler(kwargs))

    failed = call(
        mode="rg_multiscale_zoom", params=dict(n_micro_cells=8, planted_fault_cells=[1])
    )
    assert not failed["verified"] and not failed["passed"]
    wrong_view = call(
        mode="linear_feasibility", params=dict(A=[[1]], b=[3]), render_3d=True
    )
    assert (
        wrong_view["mathematics_verified"]
        and not wrong_view["passed"]
        and not wrong_view["verified"]
    )
    valid = call(
        mode="boundary_oracle_crt_congruence", params=dict(congruences=[[3, 4], [7, 8]])
    )
    assert valid["verified"] and valid["result_payload"]["solution_x"] == 7


def test_science_uses_saved_profile_only_for_swarm_opt_in():
    from energy.products.energyir_ij.swarm_engine import EnergyIRSwarmEngine

    recorded = []

    def capture(engine, args):
        recorded.append(getattr(engine, "campaign_architect", None))
        return dict(verified=False, status="UNRESOLVED")

    with (
        patch("persistent_swarm_cmd._build_architect_client") as builder,
        patch.object(EnergyIRSwarmEngine, "run_scientific_inquiry", capture),
    ):
        for enabled in (False, True):
            science_handler(dict(family="ring", external_on_stall=enabled))
        builder.assert_called_once_with()
        assert recorded == [None, builder.return_value]


def test_physir_native_progress_and_combined_failure(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import pytest
    from frontier_tools_defs import _read_physir_result, physir_verify_handler
    doc = dict(ok=True, campaign=dict(campaign=dict(id="wing",executed=True,
               decision=dict(decision="FAIL"),evidence_guard=dict(fresh_physical_evidence=True))),
               proof_bundle=dict(sdsc_verify_accepted=True,lean_evidence="kernel_checked",sorry_free=True))
    frame = "EMMY_PHYSIR_RESULT "+json.dumps(doc)
    stdout = "STEP transfer complete\n"+frame+"\nClosing mesh\n"
    assert _read_physir_result(stdout) == doc
    for bad in [stdout+frame, "{}", 'EMMY_PHYSIR_RESULT {"ok":"yes"}']:
        with pytest.raises(ValueError):
            _read_physir_result(bad)
    monkeypatch.setattr(Path,"home",lambda:tmp_path)
    with patch("frontier_tools_defs._discover_physir_certify_runtime",return_value=(sys.executable,str(tmp_path))), \
         patch("liveness_watchdog.run_with_liveness_watchdog",return_value=SimpleNamespace(returncode=0,stdout=stdout)):
        result = json.loads(physir_verify_handler(dict(run_campaign_id="wing",certify_lean4=True)))
    assert result["passed"] is False and result["verified"] == "computed"
    assert result["campaign_passed"] is False and result["proof_bundle"]["sorry_free"]
