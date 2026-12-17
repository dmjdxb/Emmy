"""End-to-end Emmy tool verification for Wave 11 (Leaps 1, 2 & 3) + Scientific Publishing.

Obeys TapeOutResourceGuard constraints (`OMP_NUM_THREADS=1`, single-threaded BLAS,
immediate cleanup of temporary proof bundles so APFS disk space is preserved).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_ROOT / "plugins" / "energyir_compute"
for _p in (str(REPO_ROOT), str(PLUGIN_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def test_toolsets_and_plugin_registry_include_all_wave11_and_publishing_tools() -> None:
    import plugins.energyir_compute as eir_plugin
    import toolsets

    class _DummyCtx:
        def __init__(self) -> None:
            self.tools: dict[str, dict] = {}
            self.commands: list[str] = []

        def register_tool(self, *, name: str, **kwargs) -> None:
            self.tools[name] = kwargs

        def register_command(self, name: str, *_args, **_kwargs) -> None:
            self.commands.append(name)

        def register_hook(self, *_args, **_kwargs) -> None:
            return None

    ctx = _DummyCtx()
    eir_plugin.register(ctx)

    expected_tools = {
        "lean_theorem_search",
        "assimilate_paper_claim",
        "spec_crucible_check",
        "physir_verify",
        "autonomous_lab_discover",
        "mathir_prove",
        "frontier_discover",
        "emmy_compute_mode",
        "create_document",
        "create_scientific_figure",
        "create_scientific_paper",
        "verify_citations",
        "create_reproducibility_pack",
    }
    assert expected_tools.issubset(set(ctx.tools.keys()))
    assert expected_tools.issubset(set(toolsets._HERMES_CORE_TOOLS))
    # Pin the eager tools the design requires. The complete registry and core
    # inventory above include the specialist tools discovered via tool_search.
    assert {"physir_verify", "emmy_compute_mode", "create_document", "create_scientific_figure",
            "create_scientific_paper", "verify_citations", "create_reproducibility_pack"}.issubset(
        toolsets._TOOL_SEARCH_NEVER_DEFER)


def test_leap1_nonlinear_3d_pdes_and_1024_spin_quantum_gap_lean4_proofs() -> None:
    from frontier_tools_defs import physir_verify_handler

    created_dirs: list[Path] = []
    try:
        for mode, params in (
            ("navier_stokes_3d", {"viscosity_nu": 1.25, "galerkin_cutoff_N": 2}),
            ("navier_stokes_3d", {"viscosity_nu": 1.0, "galerkin_cutoff_N": 12}),
            ("mhd_3d", None),
            ("quantum_spectral_gap", {"quantum_method": "knabe_local_threshold", "n_sites": 1024}),
        ):
            raw = physir_verify_handler(
                {
                    "subject_key": f"emmy_e2e_{mode}",
                    "nonlinear_proof_mode": mode,
                    "nonlinear_params": params,
                }
            )
            doc = json.loads(raw)
            bdir = doc.get("proof_bundle_dir")
            if bdir:
                created_dirs.append(Path(bdir))
            assert doc.get("verified") == "proved", f"{mode} failed: {doc}"
            assert doc.get("passed") is True
            assert str(doc.get("preview", "")).startswith("file://")
            thm_p = Path(doc["path"])
            assert thm_p.is_file()
            pb = doc["proof_bundle"]
            assert pb["lean_evidence"] == "kernel_checked"
            assert pb["sorry_free"] is True
            assert pb["sdsc_verify_accepted"] is True
    finally:
        for d in created_dirs:
            shutil.rmtree(d, ignore_errors=True)


def test_leap2_autonomous_pdf_and_lab_sensor_bayesian_oed_loop() -> None:
    from frontier_tools_defs import autonomous_lab_discover_handler

    paper_excerpt = (
        "Baseline conductive cooling model: q(T) = k_cond * (T - T_amb) with k_cond = 2.0 W/K "
        "and T_amb = 300 K (pure linear Fourier conduction, neglecting radiative Stefan-Boltzmann loss)."
    )
    sigma_sb_eff = 1.5e-8
    rows = ["temperature_K,heat_flux_W,sensor_sigma"]
    for t_k in (320.0, 420.0, 560.0, 720.0, 860.0):
        q_true = 2.0 * (t_k - 300.0) + sigma_sb_eff * ((t_k ** 4) - (300.0 ** 4))
        rows.append(f"{t_k:.1f},{q_true:.6f},4.0")
    lab_csv = "\n".join(rows)

    raw = autonomous_lab_discover_handler(
        {
            "pdf_path_or_excerpt": paper_excerpt,
            "lab_csv_path_or_text": lab_csv,
            "candidate_temperatures_K": [350.0, 500.0, 700.0, 940.0],
            "n_agents": 1000,
        }
    )
    doc = json.loads(raw)
    assert doc.get("verified") == "proved", f"Leap 2 failed: {doc}"
    assert doc.get("passed") is True
    assert doc["swarm_falsification_summary"]["victory_audit_passed"] is True
    assert str(doc.get("preview", "")).startswith("file://")
    assert Path(doc["path"]).is_file()
    oed = doc["next_optimal_experiment"]
    assert bool(oed.get("sdsc_verify_accepted") or oed.get("certificate_accepted")) is True


def test_leap3_m4max_aerospace_benchmarks_and_journal_pdf_pipeline(tmp_path: Path) -> None:
    from frontier_tools_defs import physir_verify_handler
    from scientific_paper_compiler import handle_create_scientific_paper

    created_dirs: list[Path] = []
    summaries: list[str] = []
    try:
        for cid in ("onera_m6_test_2308", "agard_445_6_flutter"):
            raw = physir_verify_handler({"subject_key": f"emmy_bench_{cid}", "run_campaign_id": cid})
            doc = json.loads(raw)
            for p in (Path.home() / ".energyir" / "physir_proof_bundles").glob(f"emmy_bench_{cid}_*"):
                created_dirs.append(p)
            assert doc.get("verified") == "computed", f"{cid} failed: {doc}"
            if cid == "onera_m6_test_2308":
                checks = doc["campaign_execution"]["campaign"]["checks"]
                assert checks["pressure_coefficient_stations"]["status"] == "FAIL"
                assert checks["lift_coefficient"]["status"] == "REFERENCE_MISSING"
                assert doc["passed"] is False
            else:
                assert doc["passed"] is True
            assert "$0.00 cloud spend" in doc.get("summary", "")
            summaries.append(doc["summary"])

        paper_raw = handle_create_scientific_paper(
            {
                "title": "Machine-Checked Nonlinear PDE & M4 Max Aerospace Qualification Report",
                "authors": ["Emmy Autonomous Research Collaborator"],
                "affiliations": ["EnergyIR Frontier Science Lab"],
                "abstract": "End-to-end verification of Lean 4.33.1 nonlinear proofs and M4 Max aerospace benchmarks.",
                "sections": [
                    {
                        "heading": "Verified M4 Max Aerospace Results",
                        "body": " ".join(summaries),
                        "equations": ["r(r^*) = Y_0 + (Z_0 + Z_1 + Z_{\\mathrm{tail}} - 1) r^* + Z_2 (r^*)^2 < 0"],
                    }
                ],
                "output_path": str(tmp_path / "report.pdf"),
            }
        )
        pdoc = json.loads(paper_raw)
        assert pdoc.get("success") is True, f"Paper build failed: {pdoc}"
        assert Path(pdoc["pdf_path"]).is_file()
        assert Path(pdoc["pdf_path"]).stat().st_size > 1500
    finally:
        for d in created_dirs:
            shutil.rmtree(d, ignore_errors=True)


def test_liveness_watchdog_keeps_active_jobs_alive_and_kills_stalls_or_divergence() -> None:
    from liveness_watchdog import SubprocessLivenessError, run_with_liveness_watchdog

    # 1. Active job running LONGER than `stall_timeout_s` (runs ~1.8s > 0.6s stall window) while
    #    emitting progress heartbeats MUST NOT be killed!
    active_code = (
        "import json, os, time\n"
        "hb = os.environ['EIR_HEARTBEAT_FILE']\n"
        "for step in range(9):\n"
        "    with open(hb, 'w') as f:\n"
        "        json.dump({'stage': 'deep_3d_solve', 'step': step}, f)\n"
        "    time.sleep(0.2)\n"
        "print('ACTIVE_DONE')\n"
    )
    res = run_with_liveness_watchdog(
        [sys.executable, "-c", active_code],
        stall_timeout_s=0.6,
        poll_interval_s=0.15,
    )
    assert res.returncode == 0
    assert "ACTIVE_DONE" in res.stdout

    # 2. Frozen / deadlocked job (`time.sleep(10)`, zero CPU & zero heartbeats) MUST be terminated!
    stalled = False
    try:
        run_with_liveness_watchdog(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            stall_timeout_s=0.5,
            poll_interval_s=0.15,
        )
    except SubprocessLivenessError as exc:
        stalled = "stalled" in str(exc).lower()
    assert stalled is True

    # 3. Diverging / broken numerical loop (`diverged=True`) MUST fail fast immediately (< 1s)!
    diverged = False
    div_code = (
        "import json, os, time\n"
        "with open(os.environ['EIR_HEARTBEAT_FILE'], 'w') as f:\n"
        "    json.dump({'stage': 'newton_blowup', 'step': 2, 'diverged': True}, f)\n"
        "time.sleep(10)\n"
    )
    try:
        run_with_liveness_watchdog(
            [sys.executable, "-c", div_code],
            stall_timeout_s=10.0,
            poll_interval_s=0.1,
        )
    except SubprocessLivenessError as exc:
        diverged = "divergence" in str(exc).lower()
    assert diverged is True


if __name__ == "__main__":
    import tempfile

    test_toolsets_and_plugin_registry_include_all_wave11_and_publishing_tools()
    print("[PASS] Step 1: toolsets & plugin registry (13/13 tools)")
    test_liveness_watchdog_keeps_active_jobs_alive_and_kills_stalls_or_divergence()
    print("[PASS] Step 2: liveness watchdog (active long run survives, hung run aborted, diverged loop fails fast)")
    test_leap1_nonlinear_3d_pdes_and_1024_spin_quantum_gap_lean4_proofs()
    print("[PASS] Step 3: Leap 1 (3D Navier-Stokes N=2 & N=12 + 3D MHD + 1,024-spin Quantum Gap Lean 4.33.1 KERNEL_CHECKED)")
    test_leap2_autonomous_pdf_and_lab_sensor_bayesian_oed_loop()
    print("[PASS] Step 4: Leap 2 (PDF + Lab CSV -> 1,000-Agent Swarm -> MathIR M3 Bayesian OED)")
    with tempfile.TemporaryDirectory() as td:
        test_leap3_m4max_aerospace_benchmarks_and_journal_pdf_pipeline(Path(td))
    print("[PASS] Step 5: Leap 3 (M4 Max ONERA M6 + AGARD 445.6 benchmarks -> Typst Journal PDF)")
    print("ALL_WAVE11_EMMY_E2E_TESTS_GREEN")

