"""Wave 24 End-to-End Tests — Emmy `/persistent-swarm` Slash Command, Frontier Architect UI Backend & `.docx` Linker Fix."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import threading

root = Path(__file__).resolve().parents[2]
for _p in (str(root), str(root / "plugins/energyir_compute")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import __init__ as energyir_plugin
from path_linker import auto_linkify_local_paths
import persistent_swarm_cmd as pscmd


def test_plugin_registers_persistent_swarm_dormant_and_lifecycle(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("EMMY_CAMPAIGNS_ROOT", str(tmp_path / "emmy_campaigns"))
    monkeypatch.delenv("FRONTIER_ARCHITECT_API_KEY", raising=False)

    registered_cmds: dict[str, object] = {}

    class DummyCtx:
        def register_command(self, name: str, handler, **_kw):
            registered_cmds[name] = handler

        def register_tool(self, **_kw):
            pass

        def register_hook(self, *_a, **_kw):
            pass

    threads_before = threading.active_count()
    energyir_plugin.register(DummyCtx())
    # Must stay 100% dormant at startup!
    assert threading.active_count() == threads_before
    assert "persistent-swarm" in registered_cmds
    assert "persistant-swarm" in registered_cmds
    assert "persistent" in registered_cmds

    # 1. Dormant status before any start
    out_status = pscmd.execute_persistent_swarm_command("status")
    assert "OFF (Dormant" in out_status

    # 2. Configure Frontier Architect key & hard budget caps via UI backend helpers
    cfg = pscmd.configure_frontier_architect_ui({
        "api_key": "sk-ant-api03-testkey9988776655",
        "max_usd_per_campaign": 4.50,
        "max_usd_per_day": 9.00,
        "max_calls_per_hour": 10,
        "local_only_locked": True,  # Keep $0 local lock active for offline test!
    })
    assert cfg["key_is_set"] is True
    assert cfg["provider"]["provider_id"] == "anthropic"
    assert "998877" not in (cfg["key_redacted"] or "")
    assert cfg["budget"]["policy"]["max_usd_per_campaign"] == 4.50
    assert cfg["budget"]["policy"]["local_only_locked"] is True

    # 3. Launch a live Cross-Scale campaign via `/persistent swarm start "..."` (supporting space alias!)
    start_out = pscmd.execute_persistent_swarm_command(
        'swarm start "Prove viscous Burgers energy decay and compile Lean 4 certificate" --id burgers_ui_test'
    )
    assert "burgers_ui_test" in start_out
    assert "COMPLETED_WITH_NUMERICAL_EVIDENCE" in start_out
    assert "UNCONDITIONAL_VICTORY_VERIFIED" not in start_out

    ui_st = pscmd.get_persistent_swarm_ui_status("burgers_ui_test")
    assert ui_st["active_campaign"]["state"] == "COMPLETED"
    assert ui_st["active_campaign"]["worm_chain_verified"] is True

    # Pausing a completed run must preserve its checkpoint and signed history.
    pause_out = pscmd.execute_persistent_swarm_command("pause burgers_ui_test")
    assert "COMPLETED" in pause_out
    saved = pscmd.get_persistent_swarm_ui_status("burgers_ui_test")["active_campaign"]
    for field in ("state", "campaign_verdict", "nodes", "worm_entries", "ed25519_public_key"):
        assert saved[field] == ui_st["active_campaign"][field]
    assert saved["worm_chain_verified"] and saved["worm_entries"] > 0

    # Clean up test key
    pscmd.configure_frontier_architect_ui({"api_key": "", "local_only_locked": False, "max_usd_per_campaign": 5.0, "max_usd_per_day": 10.0})


def test_docx_and_proof_bundle_links_never_blocked(tmp_path: Path) -> None:
    docx_file = tmp_path / "Quantum_Spectral_Gap_Certification_Report.docx"
    docx_file.write_bytes(b"PK\x03\x04dummy_docx")
    bundle_dir = tmp_path / "quantum_1024_spin_spectral_gap_certification_1797323330"
    bundle_dir.mkdir()

    raw_reply = (
        f"Proof bundle located at [{bundle_dir.name}/]({bundle_dir})\n"
        f"Downloadable Document: [Quantum_Spectral_Gap_Certification_Report.docx](sandbox:{docx_file})"
    )
    linked = auto_linkify_local_paths(raw_reply)
    assert f"](file://{bundle_dir.resolve()})" in linked
    assert f"](file://{docx_file.resolve()})" in linked
    assert "sandbox:" not in linked
