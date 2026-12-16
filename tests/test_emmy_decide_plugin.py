"""Wave 41 Tests — `Emmy` `energyir_decide` Super-Tool, `/decide` Slash Command & `PolicyCVaR` Blast-Radius Gate."""

from __future__ import annotations

import json
from pathlib import Path
import sys

EMMY_PLUGIN = Path("/Users/davidjohnson/code/Emmy/plugins/energyir_compute")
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
            "mode": "super_step",
            "documents": [
                "Governing Law: GDPR 2016/679 Article 28. Section 5: Liability capped at 12 months fees.\n"
                "Rider 3: Notwithstanding Section 5, subprocessor breach indemnity shall be uncapped unlimited."
            ],
        }
    )
    parsed = json.loads(raw)
    assert parsed["status"] == "SLC_SUPER_STEP_COMPLETE"
    assert parsed["output_tokens"] == 0
    assert parsed["detected_jurisdiction"] == "EU"
    assert parsed["prescribed_repair"]["post_repair_verified_clean"] is True

    # Zero-token PolicyCVaR Blast-Radius Gate blocks unprobed mutating SQL call, approves probed call!
    blocked = gate_mutating_tool_call("drop_customer_ledger", env_probed=False)
    assert blocked["approved"] is False
    assert blocked["recommended_evsi_probe"] == "dry_run_read_probe_before_drop_customer_ledger"
    approved = gate_mutating_tool_call("drop_customer_ledger", env_probed=True)
    assert approved["approved"] is True
