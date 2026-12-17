"""Build the scientific runtime in a disposable Emmy backend using local source checkouts."""

import ast
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

emmy = Path(__file__).resolve().parents[1]
root = Path(os.environ.get("EMMY_ENGINE_SOURCES", emmy.parent))
stage = Path(sys.argv[1]).resolve()
agent = (
    Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else stage / "profile/hermes-agent"
)
if agent.resolve() == (
    Path.home() / ".emmy/hermes-agent"
).resolve() or not agent.is_relative_to(stage):
    raise ValueError("expected a disposable candidate backend under the staging root")
site = next((agent / "venv/lib").glob("python*/site-packages"))
src = root / "EnergyIR-edb"
for pkg in [
    src / "python/energy",
    src / "python/energytable",
    src / "python/energydb",
    src / "src/energyir",
    root / "energyir-wave/energyir_wave",
    root / "Causa-Engine/src/cspe",
    root / "PhysIR/src/physir",
    *(root / "MathIR/python").glob("sdsc_*"),
]:
    if not pkg.is_dir():
        raise FileNotFoundError(pkg)
    # No training corpora, local build caches, model weights, credentials or compiled extensions.
    for source in pkg.rglob("*"):
        if (
            source.is_file()
            and not source.is_symlink()
            and (source.suffix in {".py", ".h", ".c"} or source.name in {"APPENDIX_B_TABLE.json", "contract_evidence_v1.json"}
                 or (pkg.name == "physir" and source.is_relative_to(pkg / "resources")
                     and source.suffix in {".json", ".ebnf"}))
        ):
            target = site / pkg.name / source.relative_to(pkg)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

shutil.copy2(root / "MathIR/lean_bridge/PhysIRLeanBridge.lean",
             site / "sdsc_engines/m12/PhysIRLeanBridge.lean")

# Offline campaign inputs only. Do not copy historical result ledgers as fresh evidence.
for name in (
    "verification/campaigns/campaign_contracts.json",
    "contracts/campaigns/published_references/aerospace_turbulence_fsi_refs.v1.json",
    "contracts/completion/e8_wave_q_cell_matrix.json",
    "contracts/completion/support_matrix_v2.json",
    "qualification-input/r9-onera/ONERAb114.tec",
    "qualification-input/r9-onera/foilmod.txt",
):
    src_data = root / "PhysIR" / name
    target = site / "physir/resources" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_data, target)

# Include a locally built kernel for the target platform when available.
kernel = root / "Causa-Engine/lean/.lake/build/bin/cspe-general-id-kernel"
dest_kernel = site / "cspe/bin" / kernel.name
if kernel.is_file() and not kernel.is_symlink():
    dest_kernel.parent.mkdir(exist_ok=True)
    # Overwriting a previously loaded Mach-O in place can leave macOS with
    # cached code-signing state for its old inode. Always install a fresh file.
    with tempfile.TemporaryDirectory(dir=dest_kernel.parent) as directory:
        candidate = Path(directory) / kernel.name
        shutil.copy2(kernel, candidate)
        if platform.system() == "Darwin":
            subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(candidate)], check=True)
        os.replace(candidate, dest_kernel)
elif dest_kernel.exists():
    raise RuntimeError("stale Causa kernel in staging directory")
system = platform.system()
if system not in {"Darwin", "Linux"}:
    raise ValueError("Windows uses a separate bootstrap")
ext = "dylib" if system == "Darwin" else "so"
csrc = site / "energy/products/energyir_mtw/csrc"
cc = ["cc", "-O3", "-std=c11", "-fPIC", "-shared"]
if system == "Darwin":
    cc += [
        "-arch",
        platform.machine().lower(),
        "-isysroot",
        subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip(),
    ]
# Compile the same C literal as the source checkout. A clean Mac may
# have neither a developer toolchain nor a pre-existing solver cache.
synthesis = site / "energy/synthesis"
tree = ast.parse((synthesis / "amr_unstructured_gpu.py").read_text(encoding="utf-8"))
(flow_source,) = [
    ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == "E8_AMR_3D_C11_SOURCE" for t in node.targets)
]
flow_digest = hashlib.sha256(flow_source.encode()).hexdigest()[:16]
flow_dest = synthesis / f"libe8_amr3d_{platform.machine()}_{flow_digest}.{ext}"
with tempfile.TemporaryDirectory(dir=synthesis) as work:
    source = Path(work) / "flow.c"
    source.write_text(flow_source, encoding="utf-8")
    target = Path(work) / flow_dest.name
    subprocess.run([*cc, "-fno-fast-math", str(source), "-o", str(target), "-lm"], check=True)
    os.replace(target, flow_dest)

for source, stem in [
    (root / "energyir-wave/csrc/wave_simd.c", "libwave_simd"),
    (csrc / "wave_simd.c", "libenergyir_wave"),
    (csrc / "geometric_mm_simd.c", "libenergyir_geom_mm"),
    (csrc / "vgb_3d_simd.c", "libenergyir_vgb3d"),
    (csrc / "decide_slc_simd.c", "libdecide_slc_simd"),
]:
    folder = site / "build" if stem == "libwave_simd" else csrc
    folder.mkdir(exist_ok=True)
    if stem.startswith("libenergyir_"):
        stem += f"_{platform.machine().lower()}_{hashlib.sha256(source.read_bytes()).hexdigest()[:12]}"
    dest = folder / f"{stem}.{ext}"
    subprocess.run(
        [*cc, str(source), "-o", str(dest) + ".part", "-lm", "-lpthread"], check=True
    )
    os.replace(str(dest) + ".part", dest)
for folder in [site, agent]:
    for module in ("agent/anthropic_adapter.py", "agent/rate_limit_tracker.py",
                   "gateway/platforms/bluebubbles.py", "hermes_logging.py",
                   "robin/gateway.py", "robin/main.py", "robin/model_switch.py",
                   "robin/providers.py", "robin/proxy/adapters/__init__.py",
                   "tools/tool_search.py", "tools/web_tools.py",
                   "robin/config.py", "robin/models.py", "agent/auxiliary_client.py",
                   "agent/model_metadata.py", "agent/image_routing.py",
                   "gateway/platforms/base.py", "plugins/platforms/discord/adapter.py",
                   "robin/web_server.py", "robin/model_catalog.py", "plugins/context_engine/energyir_wave/__init__.py", "tui_gateway/server.py", "robin/tools_config.py", "toolsets.py"):
        if (folder / module).resolve() != (emmy / module).resolve():
            (folder / module).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(emmy / module, folder / module)
    plugin = Path("plugins/energyir_compute")
    (folder / plugin).mkdir(parents=True, exist_ok=True)
    for name in [
        "__init__",
        "persistent_swarm_cmd",
        "geometric_wave_standalone",
        "decide_tool_and_cmd",
        "frontier_tools_defs",
        "document_qa_critic",
        "visual_layout_auditor",
    ]:
        p = plugin / (name + ".py")
        if (folder / p).resolve() != (emmy / p).resolve():
            shutil.copy2(emmy / p, folder / p)

# The desktop copies this seed only when the user has no profile yet.
# Generate from explicit values. Never package a developer's live config or credentials.
import yaml

model_id = "qwen36_v12_winner_crystal"
loopback = "http://127.0.0.1:8765/v1"
endpoint = dict(model=model_id, provider="together", base_url=loopback)
seed = dict(
    model=dict(default=model_id, worker=model_id, provider="together", base_url=loopback),
    context=dict(engine="energyir_wave"),
    energyir=dict(compute_mode="local", local_base_url=loopback),
    effort_tiers=dict(default="balanced", tiers=[
        dict(id=name, label=name.title(), cost_hint=i, **endpoint)
        for i, name in enumerate(("quick", "balanced", "max"), 1)
    ]),
    auxiliary={name: endpoint.copy() for name in (
        "vision", "web_extract", "compression", "skills_hub", "approval", "mcp",
        "title_generation", "triage_specifier", "kanban_decomposer", "profile_describer", "curator"
    )},
    delegation=endpoint.copy(),
)
(agent / "cli-config.yaml.example").write_text(yaml.safe_dump(seed, sort_keys=False), encoding="utf-8")
