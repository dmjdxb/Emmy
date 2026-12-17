"""End-to-End Verification of Emmy's 5 E-Core Scientific Super-Tools + Full Waves 1-19 Integration.

Run directly with Emmy's runtime Python (`-P` safe):
    /Users/davidjohnson/.emmy/hermes-agent/venv/bin/python -P tests/tools/test_ecore_supertools_and_waves1_19.py
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"

EMMY_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = EMMY_ROOT / "plugins" / "energyir_compute"
for _p in (EMMY_ROOT, PLUGIN_DIR, Path.home() / "code" / "EnergyIR-edb" / "python", Path.home() / "code" / "EnergyIR-edb" / "src"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def test_toolset_and_plugin_registration() -> None:
    import toolsets
    import plugins.energyir_compute as plugin_mod

    expected_tools = {
        "lean_theorem_search",
        "assimilate_paper_claim",
        "spec_crucible_check",
        "physir_verify",
        "autonomous_lab_discover",
        "mathir_prove",
        "multiscale_dft_md_device",
        "cfd3d_unstructured_amr",
        "surrogate_certified_design",
        "mathir_sparse_sos_2rdm",
        "autoformalize_paper_local",
        "triad_reproduce_attest",
        "geometric_wave_reason",
        "lean_interactive_prove",
        "pslq_symbolic_discover",
        "sat_combinatorial_solve",
        "arxiv_tex_assimilate",
        "eda_and_fuzzer_verify",
        "frontier_discover",
        "emmy_compute_mode",
        "create_document",
        "inspect_document_visuals",
        "create_scientific_figure",
        "create_scientific_paper",
        "verify_citations",
        "create_reproducibility_pack",
    }
    eager_never_defer = {
        "physir_verify",
        "geometric_wave_reason",
        "lean_interactive_prove",
        "emmy_compute_mode",
        "create_document",
        "inspect_document_visuals",
        "create_scientific_figure",
        "create_scientific_paper",
        "verify_citations",
        "create_reproducibility_pack",
    }
    for t in expected_tools:
        assert t in toolsets._HERMES_CORE_TOOLS, f"Missing from _HERMES_CORE_TOOLS: {t}"
    for t in eager_never_defer:
        assert t in toolsets._TOOL_SEARCH_NEVER_DEFER, f"Missing from _TOOL_SEARCH_NEVER_DEFER: {t}"
    for plat in ("hermes-cli", "hermes-whatsapp", "hermes-slack"):
        resolved = set(toolsets.resolve_toolset(plat))
        assert expected_tools.issubset(resolved), f"Missing tools on {plat}: {expected_tools - resolved}"

    registered: dict[str, dict] = {}

    class _DummyCtx:
        def register_tool(self, **kw):
            registered[kw["name"]] = kw

        def register_command(self, *a, **kw):
            pass

    plugin_mod.register(_DummyCtx())
    assert expected_tools.issubset(set(registered.keys())), f"Plugin missed: {expected_tools - set(registered.keys())}"
    print("[PASS] 1/6 Toolset & Plugin Registration (all 24 Frontier/Waves-19/Super/Publishing tools active)")


def test_ecore_pslq_and_si_sindy() -> None:
    from ecore_science_supertools import pslq_symbolic_discover_handler

    # 110-digit PSLQ: Planck blackbody integral int_0^inf x^3 / (e^x - 1) dx == pi^4 / 15
    res_pslq = json.loads(
        pslq_symbolic_discover_handler(
            {
                "mode": "pslq_constant",
                "target_expr": "quad(lambda x: x**3 / (exp(x) - 1), [0, inf])",
                "basis_exprs": ["1", "pi", "pi**2", "pi**3", "pi**4", "zeta(3)"],
                "dps": 90,
            }
        )
    )
    assert res_pslq["verified"] == "proved" and res_pslq["passed"] is True, res_pslq
    assert res_pslq["closed_form"] == "pi**4/15", res_pslq

    # 7-exponent SI-filtered sparse SINDy: Kinetic + Gravitational potential energy E = 0.5 * m * v^2 + 9.81 * m * h
    m_vals = [1.0, 2.0, 3.0, 1.5, 2.5, 4.0, 0.8, 3.2]
    v_vals = [2.0, 3.0, 1.0, 4.0, 2.5, 1.5, 5.0, 2.2]
    h_vals = [1.0, 0.5, 2.0, 1.5, 3.0, 0.8, 2.5, 1.2]
    e_vals = [0.5 * m * (v**2) + 9.81 * m * h for m, v, h in zip(m_vals, v_vals, h_vals)]
    res_sindy = json.loads(
        pslq_symbolic_discover_handler(
            {
                "mode": "sparse_symbolic_regression",
                "dataset": {"m": m_vals, "v": v_vals, "h": h_vals, "E": e_vals},
                "target_column": "E",
                "feature_columns": ["m", "v", "h"],
                "variable_si_exponents": {
                    "m": [1, 0, 0, 0, 0, 0, 0],
                    "v": [0, 1, -1, 0, 0, 0, 0],
                    "h": [0, 1, 0, 0, 0, 0, 0],
                    "E": [1, 2, -2, 0, 0, 0, 0],
                    "__constants__": {"g_accel": [0, 1, -2, 0, 0, 0, 0]},
                },
                "max_poly_degree": 3,
            }
        )
    )
    assert res_sindy["verified"] == "computed" and res_sindy["passed"] is True, res_sindy
    assert res_sindy["n_active_terms"] == 2 and res_sindy["n_rejected_by_si_units"] > 0, res_sindy
    assert res_sindy["r2_score"] > 0.99999999, res_sindy
    print(f"[PASS] 2/6 PSLQ ({res_pslq['closed_form']}) & SI-Filtered SINDy ({res_sindy['discovered_equation']})")


def test_ecore_cadical_sat_and_z3() -> None:
    from ecore_science_supertools import sat_combinatorial_solve_handler

    # PHP(5, 4) -> UNSAT with verified DRAT proof + Z3 confirmation
    unsat = json.loads(sat_combinatorial_solve_handler({"pigeonhole": {"pigeons": 5, "holes": 4}}))
    assert unsat["verified"] == "proved" and unsat["status"] == "UNSAT", unsat
    assert unsat["drat_proof_steps"] > 0 and unsat["z3_independent_unsat_confirmed"] is True, unsat

    # Petersen-subgraph / cycle 3-coloring -> SAT with independent clause verification
    sat = json.loads(
        sat_combinatorial_solve_handler(
            {
                "graph_coloring": {
                    "n_vertices": 5,
                    "n_colors": 3,
                    "edges": [[0, 1], [1, 2], [2, 3], [3, 4], [4, 0], [0, 2]],
                }
            }
        )
    )
    assert sat["verified"] == "proved" and sat["status"] == "SAT", sat
    assert sat["independent_clause_check_passed"] is True, sat
    cw = sat["graph_coloring_witness"]
    for u, v in [[0, 1], [1, 2], [2, 3], [3, 4], [4, 0], [0, 2]]:
        assert cw[str(u)] != cw[str(v)]
    print(f"[PASS] 3/6 CaDiCaL SAT/UNSAT + DRAT ({unsat['drat_proof_steps']} DRAT steps, independent witness check)")


def test_ecore_arxiv_tex_and_eda_fuzzer() -> None:
    from ecore_science_supertools import arxiv_tex_assimilate_handler, eda_and_fuzzer_verify_handler

    # Build a synthetic multi-file `.tar.gz` paper archive with custom `\newcommand` macros
    tex_main = (
        r"\documentclass{article}" "\n"
        r"\newcommand{\Hilb}{\mathcal{H}}" "\n"
        r"\newcommand{\Lap}{\Delta_{\mathrm{lat}}}" "\n"
        r"\title{Discrete Relativistic Field Coercivity}" "\n"
        r"\begin{document}" "\n"
        r"\begin{abstract}We study coercivity on $\Hilb$ under $\Lap$.\end{abstract}" "\n"
        r"\begin{theorem}[Lattice Lyapunov Bound]For every state $\psi \in \Hilb$, $\langle -\Lap \psi, \psi \rangle \ge 0$.\end{theorem}" "\n"
        r"\begin{proof}Summation by parts yields non-negative edge squares.\end{proof}" "\n"
        r"\end{document}" "\n"
    ).encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="emmy_tex_test_") as tmpd:
        tgz = Path(tmpd) / "sample_paper.tar.gz"
        with tarfile.open(tgz, "w:gz") as tf:
            ti = tarfile.TarInfo("main.tex")
            ti.size = len(tex_main)
            tf.addfile(ti, io.BytesIO(tex_main))
        res_tex = json.loads(arxiv_tex_assimilate_handler({"arxiv_id_or_path": str(tgz)}))
    assert res_tex["verified"] == "cited" and res_tex["passed"] is True, res_tex
    assert res_tex["macros_discovered"] == 2 and res_tex["environment_counts"]["theorem"] == 1, res_tex
    assert r"\mathcal{H}" in res_tex["items"][0]["latex_expanded"], res_tex
    Path(res_tex["path"]).unlink(missing_ok=True)

    # 1) ngspice-46 RC transient verification
    spice_deck = """* RC Step Response Verification
V1 in 0 PULSE(0 1.0 0 1p 1p 100n 200n)
R1 in out 1k
C1 out 0 1p
.tran 0.05n 10n
.meas tran v_final FIND v(out) AT=9.5n
.end
"""
    res_sp = json.loads(eda_and_fuzzer_verify_handler({"mode": "spice", "spice_netlist": spice_deck}))
    assert res_sp["verified"] == "computed" and res_sp["passed"] is True, res_sp
    assert abs(res_sp["measurements"]["v_final"] - 1.0) < 1e-3, res_sp

    # 2) Yosys formal SAT + Icarus Verilog check on saturating energy accumulator
    rtl_src = """
module sat_accum(input wire clk, input wire [3:0] step, output reg [4:0] acc);
    initial acc = 5'd0;
    always @(posedge clk) begin
        if (acc + step > 5'd24)
            acc <= 5'd24;
        else
            acc <= acc + step;
        assert(acc <= 5'd24);
    end
endmodule
"""
    res_rtl = json.loads(
        eda_and_fuzzer_verify_handler(
            {"mode": "verilog_formal", "verilog_source": rtl_src, "top_module": "sat_accum", "formal_seq_depth": 6, "run_iverilog_sim": False}
        )
    )
    assert res_rtl["verified"] == "proved" and res_rtl["passed"] is True, res_rtl

    # 3) Clean-room property fuzzer catching and shrinking a subtle boundary bug
    res_fuzz = json.loads(
        eda_and_fuzzer_verify_handler(
            {
                "mode": "property_fuzz",
                "python_function_source": "def buggy_norm(x, y):\n    return (x*x + y*y) / (abs(x) + abs(y))\n",
                "property_expr": "buggy_norm(x, y) >= 0.0",
                "arg_specs": {"x": {"type": "float", "min": -10, "max": 10}, "y": {"type": "float", "min": -10, "max": 10}},
                "n_trials": 80,
            }
        )
    )
    assert res_fuzz["verified"] == "refuted" and res_fuzz["passed"] is False, res_fuzz
    assert res_fuzz["shrunk_counterexample"] == {"x": 0.0, "y": 0.0}, res_fuzz
    print("[PASS] 4/6 Lossless arXiv .tex Assimilator + ngspice-46 + Yosys Formal SAT + Property Fuzzer")


def test_interactive_lean4_mcts() -> None:
    from ecore_science_supertools import lean_interactive_prove_handler

    # False conjecture caught instantaneously by Z3 pre-prune
    false_res = json.loads(
        lean_interactive_prove_handler(
            {
                "subject_key": "false_claim_trap",
                "theorem_header": "theorem bad_ineq (a b : Real) : a * a + b * b >= 3 * a * b",
                "z3_sanity_expr": "a*a + b*b >= 3*a*b",
                "use_local_neural_proposer": False,
            }
        )
    )
    assert false_res["verified"] == "refuted" and false_res["passed"] is False, false_res

    # Chained 2-lemma interactive proof in Lean 4.33.1 + Mathlib (`0 sorry`)
    tower_res = json.loads(
        lean_interactive_prove_handler(
            {
                "subject_key": "two_step_energy_tower",
                "use_local_neural_proposer": False,
                "lemmas": [
                    {
                        "name": "cross_bound_two_ab",
                        "statement_header": "lemma cross_bound_two_ab (a b : ℝ) : 2 * a * b ≤ a ^ 2 + b ^ 2",
                        "candidate_tactics": ["nlinarith [sq_nonneg (a - b)]"],
                    },
                    {
                        "name": "quartic_coercive_floor",
                        "statement_header": "theorem quartic_coercive_floor (x y : ℝ) : x ^ 4 + y ^ 4 + 2 ≥ 2 * x ^ 2 * y ^ 2 + 2",
                        "candidate_tactics": ["have h := cross_bound_two_ab (x ^ 2) (y ^ 2)\nlina_fail", "have h := cross_bound_two_ab (x ^ 2) (y ^ 2)\nlinarith"],
                    },
                ],
            }
        )
    )
    assert tower_res["verified"] == "proved" and tower_res["passed"] is True, tower_res
    assert tower_res["zero_sorry"] is True and tower_res["whole_file_kernel_checked"] is True, tower_res
    if tower_res.get("path"):
        shutil.rmtree(Path(tower_res["path"]).parent, ignore_errors=True)
    print(f"[PASS] 5/6 Interactive Lean 4.33.1 `$/lean/plainGoal` MCTS + Z3 False-Claim Trap ({tower_res['wall_ms']:.1f} ms)")


def test_pure_lean_navier_stokes() -> None:
    from frontier_tools_defs import physir_verify_handler

    # Wave 13: Pure-Lean-4 Zero-Python-Glue 3D Navier-Stokes proof bundle
    w13 = json.loads(
        physir_verify_handler(
            {
                "subject_key": "ns3d_pure_lean_test",
                "nonlinear_proof_mode": "navier_stokes_3d",
                "nonlinear_params": {"viscosity_nu": 1.25, "galerkin_cutoff_N": 1},
                "pure_lean4": True,
            }
        )
    )
    assert w13["verified"] == "proved" and w13["passed"] is True, w13
    if w13.get("proof_bundle_dir"):
        shutil.rmtree(Path(w13["proof_bundle_dir"]), ignore_errors=True)


def test_mathir_frontier() -> None:
    from frontier_tools_defs import mathir_sparse_sos_2rdm_handler

    # Wave 12, 14 & 15 MathIR Frontier Modes
    for mode_cfg in (
        {"mode": "sparse_sos_1200", "n_vars": 200},
        {"mode": "hubbard_2d", "u_onsite": 4.0},
        {"mode": "navier_stokes_flowpipe", "viscosity_nu": 0.06, "n_steps": 4},
        {"mode": "wall_bounded_ns", "reynolds_number": 50.0},
        {"mode": "vorticity_blowup", "advection_coupling_a": 0.12},
        {"mode": "yang_mills_instanton"},
        {"mode": "rough_kpz_spde"},
    ):
        r = json.loads(mathir_sparse_sos_2rdm_handler(mode_cfg))
        assert r.get("passed") is True, (mode_cfg, r)


def test_autoformalization() -> None:
    from frontier_tools_defs import autoformalize_paper_local_handler

    # Wave 15: 100% Local Air-Gapped Autoformalizer (target='lean4') + Wave 18 Multimodal Paper -> PhysLang
    notes = (
        "Definition 1 (Quartic): Let $W(x, y) = x^4 + y^4 + 2 \\cdot x^2 \\cdot y^2 - 4 \\cdot x \\cdot y + 2$.\n"
        "Lemma 1: For all $a, b \\in \\mathbb{R}$, $2 \\cdot a \\cdot b \\le a^2 + b^2$.\n"
        "Conjecture 2: For all $a, b \\in \\mathbb{R}$, $3 \\cdot a \\cdot b \\le a^2 + b^2$.\n"
        "Theorem 3: For all $x, y \\in \\mathbb{R}$, $W(x, y) \\ge 0$.\n"
    )
    af_lean = json.loads(autoformalize_paper_local_handler({"target": "lean4", "paper_or_pdf_input": notes}))
    assert af_lean["verified"] == "proved" and af_lean["passed"] is True, af_lean
    assert af_lean["proved_count"] == 2 and af_lean["rejected_false_count"] == 1 and af_lean["zero_sorry"] is True, af_lean
    if af_lean.get("path"):
        shutil.rmtree(Path(af_lean["path"]).parent, ignore_errors=True)

    af_phys = json.loads(
        autoformalize_paper_local_handler(
            {
                "target": "physlang",
                "paper_or_pdf_input": "Nonlinear Reaction-Diffusion Morphogen Paper: d_t u = D_u * laplacian(u) - k_1 * u + s_0 on [0, 1] with D_u = 0.05 m^2/s, k_1 = 0.2 1/s, s_0 = 0.1 1/s.",
            }
        )
    )
    assert af_phys.get("passed") is True, af_phys


def test_amr_and_device() -> None:
    from frontier_tools_defs import cfd3d_unstructured_amr_handler, multiscale_dft_md_device_handler

    # Wave 16: 3D Unstructured AMR Blast Conservation
    w16 = json.loads(cfd3d_unstructured_amr_handler({"case": "spherical_blast_3d", "amr_cycles": 1}))
    assert w16.get("passed") is True, w16

    # Wave 17: Multiscale DFT -> MLIP-MD -> 3D Solid-State Battery Device
    w17 = json.loads(multiscale_dft_md_device_handler({"device_type": "solid_state_battery_pack", "n_md_steps": 8}))
    assert w17.get("passed") is True, w17


def test_surrogate_screening() -> None:
    from frontier_tools_defs import surrogate_certified_design_handler

    # Wave 18: >= 50,000 Designs/Minute Certified Surrogate Screening
    w18 = json.loads(surrogate_certified_design_handler({"n_candidates": 12000, "top_k_verify": 4}))
    assert w18.get("passed") is True and w18.get("sdsc_verify_accepted") is True, w18


if __name__ == "__main__":
    test_toolset_and_plugin_registration()
    test_ecore_pslq_and_si_sindy()
    test_ecore_cadical_sat_and_z3()
    test_ecore_arxiv_tex_and_eda_fuzzer()
    test_interactive_lean4_mcts()
    test_pure_lean_navier_stokes()
    test_mathir_frontier()
    test_autoformalization()
    test_amr_and_device()
    test_surrogate_screening()
    print("ALL_ECORE_AND_WAVES_1_19_TESTS_PASSED")
