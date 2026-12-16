"""Wave 35 Tests (`Emmy`) — `geometric_wave_reason(..., render_3d=True)` & Proof-Carrying 3D Caption Critic."""
from __future__ import annotations

import json
from pathlib import Path
import sys

_PLUGIN_DIR = str(Path("/Users/davidjohnson/code/Emmy/plugins/energyir_compute"))
if _PLUGIN_DIR not in sys.path:
    sys.path.insert(0, _PLUGIN_DIR)

from frontier_tools_defs import geometric_wave_reason_handler
from document_qa_critic import critique_verified_3d_artifact


def test_emmy_geometric_wave_v3_render_3d_and_proof_carrying_caption_gate(tmp_path: Path) -> None:
    # 1. Grounded caption referencing visible II91Cell #100 passes 100%!
    raw_ok = geometric_wave_reason_handler(
        {
            "mode": "port_hamiltonian_vertical",
            "render_3d": True,
            "params": {
                "vertical": "biomechanics_plucker_6d",
                "out_dir": str(tmp_path / "bio_3d"),
                "caption_sentences": [
                    "Exploded H^1 cutaway exposes compensatory Plucker torque defect at II91Cell #100."
                ],
            },
        }
    )
    doc_ok = json.loads(raw_ok)
    assert doc_ok["passed"] is True
    assert doc_ok["visual_critic_audit"]["passed"] is True
    assert doc_ok["visual_critic_audit"]["outside_trust_boundary"] is True
    assert doc_ok["visual_critic_audit"]["label_overlaps"] == 0

    # 2. Ungrounded/hallucinated caption referencing non-existent or occluded II91Cell #9999 is BLOCKED!
    v3d_receipt = doc_ok["result_payload"]["verified_3d"]
    bad_audit = critique_verified_3d_artifact(
        v3d_receipt,
        caption_sentences=["Hallucinated stress concentration observed at II91Cell #9999."],
        expected_receipt_sha256=v3d_receipt["receipt_sha256"],
    )
    assert bad_audit["passed"] is False
    assert len(bad_audit["blocked_caption_sentences"]) == 1
