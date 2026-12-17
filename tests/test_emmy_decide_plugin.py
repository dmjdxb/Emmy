"""Wave 41 Tests — `Emmy` `energyir_decide` Super-Tool, `/decide` Slash Command & `PolicyCVaR` Blast-Radius Gate."""

from __future__ import annotations

import json
from pathlib import Path
import sys

EMMY_PLUGIN = Path(__file__).resolve().parents[1]/"plugins/energyir_compute"
if str(EMMY_PLUGIN) not in sys.path:
    sys.path.insert(0, str(EMMY_PLUGIN))

from decide_tool_and_cmd import (
    ENERGYIR_DECIDE_SCHEMA,
    energyir_decide_handler,
    execute_decide_slash_command,
    gate_mutating_tool_call,
)
from frontier_tools_defs import FRONTIER_TOOL_SPECS


def test_emmy_decide_tool_slash_command_and_blast_radius_gate() -> None:
    tool_names = [t[0] for t in FRONTIER_TOOL_SPECS]
    assert "energyir_decide" in tool_names
    assert ENERGYIR_DECIDE_SCHEMA["name"] == "energyir_decide"

    st_txt = execute_decide_slash_command("status")
    assert "ONLINE" in st_txt
    assert "0` output tokens" in st_txt or "0 output tokens" in st_txt

    # Super-step workflow in Emmy eliminating intermediate LLM turns & glue tokens
    raw = energyir_decide_handler(
        {
            "mode": "super_step", "jurisdiction":"EU",
            "documents": [
                "Governing Law: GDPR 2016/679 Article 28. Section 5: Liability capped at 12 months fees.\n"
                "Rider 3: Notwithstanding Section 5, subprocessor breach indemnity shall be uncapped unlimited."
            ],
        }
    )
    parsed = json.loads(raw)
    assert parsed["status"]=="MODEL_ESTIMATE"
    assert parsed["jurisdiction_source"]=="user"
    assert parsed["detected_jurisdiction"]=="EU"
    draft,=parsed["prescribed_repair"]
    assert draft["document"]==0 and draft["status"]=="DRAFT_FOR_REVIEW"
    assert not draft["post_repair_verified_clean"]
    assert parsed["blind_discovery"][0]["anomalies_found"]>0
    assert not parsed["sheaf_audit"]["verified"]
    for probe in (True,False):
        assert not gate_mutating_tool_call("test_action",env_probed=probe)["approved"]


def test_value_of_observation_does_not_authorize_action():
    def scenario(loss):
        return dict(loss=loss, checks={"feasible": True})
    model = dict(weights=["1/2", "1/2"], obligations=["feasible"],
                 alternatives={"apply":[scenario(0),scenario(10)],"defer":[scenario(3),scenario(3)]},
                 probes={"inspect":dict(cost="1/2",likelihoods={"low":[1,0],"high":[0,1]})})
    result = gate_mutating_tool_call("apply", policy=model)
    assert result["recommended_evsi_probe"] == "inspect"
    assert result["policy_evaluation"]["probes"]["inspect"]["net_value"] == "1"
    assert not result["approved"]
    model["alternatives"]["apply"] = [scenario(0), scenario(0)]
    result = gate_mutating_tool_call("apply", policy=model, env_probed=True)
    assert result["policy_recommends_action"] and not result["approved"]
