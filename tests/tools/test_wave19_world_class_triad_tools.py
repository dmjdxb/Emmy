"""Wave 19 Verification — Emmy Chat Frontier Triad Tools (`Waves 12-19`)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_ROOT / "plugins" / "energyir_compute"
for _p in (str(REPO_ROOT), str(PLUGIN_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def test_wave19_emmy_triad_tools_registration_and_live_execution() -> None:
    import plugins.energyir_compute as eir_plugin
    import toolsets
    from frontier_tools_defs import (
        autoformalize_paper_local_handler,
        cfd3d_unstructured_amr_handler,
        mathir_sparse_sos_2rdm_handler,
        multiscale_dft_md_device_handler,
        surrogate_certified_design_handler,
    )

    class _DummyCtx:
        def __init__(self) -> None:
            self.tools: dict[str, dict] = {}

        def register_tool(self, *, name: str, **kwargs) -> None:
            self.tools[name] = kwargs

        def register_command(self, *_args, **_kwargs) -> None:
            return None

        def register_hook(self, *_args, **_kwargs) -> None:
            return None

    ctx = _DummyCtx()
    eir_plugin.register(ctx)

    wave19_tools = {
        "multiscale_dft_md_device",
        "cfd3d_unstructured_amr",
        "surrogate_certified_design",
        "mathir_sparse_sos_2rdm",
        "autoformalize_paper_local",
        "triad_reproduce_attest",
    }
    assert wave19_tools.issubset(set(ctx.tools.keys()))
    assert wave19_tools.issubset(set(toolsets._HERMES_CORE_TOOLS))
    assert {"physir_verify", "lean_interactive_prove", "emmy_compute_mode"}.issubset(set(toolsets._TOOL_SEARCH_NEVER_DEFER))

    # 1. 1,200-variable Sparse SOS & 2D Hubbard 2-RDM via Emmy tool
    sos = json.loads(mathir_sparse_sos_2rdm_handler({"mode": "sparse_sos_1200", "n_vars": 1200}))
    assert sos["verified"] == "proved" and sos["passed"] is True
    assert sos["n_cliques"] == 1199

    hub = json.loads(mathir_sparse_sos_2rdm_handler({"mode": "hubbard_2d", "u_onsite": 4.0}))
    assert hub["verified"] == "proved" and hub["passed"] is True

    # 2. 50,000+ designs/min certified surrogate via Emmy tool
    sur = json.loads(surrogate_certified_design_handler({"n_candidates": 60000, "top_k_verify": 10}))
    assert sur["verified"] == "proved" and sur["passed"] is True
    assert sur["throughput_designs_per_min"] >= 50000.0

    # 3. 3D Unstructured AMR Blast via Emmy tool
    cfd = json.loads(cfd3d_unstructured_amr_handler({"case": "spherical_blast_3d", "amr_cycles": 1}))
    assert cfd["verified"] == "computed" and cfd["passed"] is True

    # 4. Multiscale DFT -> Certified MLIP-MD -> 3D Battery Pack via Emmy tool
    ms = json.loads(multiscale_dft_md_device_handler({"device_type": "solid_state_battery_pack", "n_md_steps": 14}))
    assert ms["verified"] == "computed" and ms["passed"] is True

    # 5. Open-vocabulary Multimodal Paper -> New PhysLang theory via Emmy tool
    mm = json.loads(
        autoformalize_paper_local_handler(
            {
                "target": "physlang",
                "paper_or_pdf_input": (
                    "Title: Skyrmion Hall Diffusion\n"
                    r"Equation: -\nabla \cdot (D_{\text{sk}} \nabla n_{\text{skyrmion}}) = J_{\text{spin}}" "\n"
                    "| Symbol | Value | Unit |\n"
                    "| L | 1.0 | m |\n"
                    r"| n_{\text{skyrmion}} | 0.0 | m^-2 |" "\n"
                    r"| D_{\text{sk}} | 1.5 | m^2*s^-1 |" "\n"
                    r"| J_{\text{spin}} | 8.0 | m^-2*s^-1 |"
                ),
            }
        )
    )
    assert mm["verified"] == "computed" and mm["passed"] is True
    assert mm["is_novel_outside_83_packages"] is True
