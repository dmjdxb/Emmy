"""Test domain sensitivity with a common skin spacing and freestream."""
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from physir.cfd3d_amr.cad_bl_mesher import export_onera_m6_wing_step, import_step_and_mesh_3d_bl
from physir.cfd3d_amr.solver3d import run_onera_m6_3d_unstructured_amr
from physir.backends.resource_guard import TapeOutResourceGuard


def main():
    guard = TapeOutResourceGuard()
    guard.preflight(context="outer_boundary")
    box = ((-6., 8.), (0., 7.), (-6., 6.))
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "wing.step"
        meta = export_onera_m6_wing_step(file)
        mesh = import_step_and_mesh_3d_bl(file, farfield_box=box, farfield_mesh_size=2.,
                                          wing_mesh_size=.06, leading_edge_spacing=.01,
                                          max_cells=70000, guard=guard)
    print(mesh.n_cells, flush=True)
    result = run_onera_m6_3d_unstructured_amr(precomputed_mesh=(mesh,meta),
        steps_per_stage=5000, lts_cfl=.80, amr_cycles=0, use_metal_gpu=False,
        max_cells=70000, guard=guard)
    doc = asdict(result)
    doc["farfield_box"] = box
    doc["farfield_mesh_size"] = 2.
    Path("farfield.json").write_text(json.dumps(doc,allow_nan=False))
    c = result.experimental_comparison
    print(c["matched"], c["cp_rmse"], c["relative_minimum_rms"]+.002, c["wall_cp_change_rms"])


if __name__ == "__main__":
    main()
