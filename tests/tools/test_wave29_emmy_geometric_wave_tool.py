"""Wave 29 Emmy Tool Integration Test — `geometric_wave_reason` automatic frontier tool."""
from __future__ import annotations

import json

from plugins.energyir_compute.frontier_tools_defs import FRONTIER_TOOL_SPECS, geometric_wave_reason_handler
import toolsets


def test_emmy_geometric_wave_reason_tool_registered_and_executes() -> None:
    names = [s[0] for s in FRONTIER_TOOL_SPECS]
    assert "geometric_wave_reason" in names
    assert "geometric_wave_reason" in toolsets._HERMES_CORE_TOOLS

    raw = geometric_wave_reason_handler(
        {
            "mode": "spin8_triality",
            "params": {
                "triality_mode": "inverse_synthesize",
                "vec_a": [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                "vec_b": [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
            },
        }
    )
    doc = json.loads(raw)
    assert doc["passed"] is True
    assert doc["verified"] == "proved"
    assert doc["think_tokens_emitted"] == 0
    assert doc["think_tokens_eliminated"] == 800
    assert "[GEOMETRIC-WAVE SPIN8_TRIALITY]" in doc["summary"]
