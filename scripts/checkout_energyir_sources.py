"""Fetch explicitly pinned revisions for the optional scientific backend."""

from pathlib import Path
import os
import re
import subprocess
import sys

root = Path(sys.argv[1])
sources = {
    "EnergyIR": "EnergyIR-edb",
    "EnergyIR-Wave": "energyir-wave",
    "MathIR": "MathIR",
    "Causa-Engine": "Causa-Engine",
    "PhysIR": "PhysIR",
}
for repo, directory in sources.items():
    revision = os.environ[repo.upper().replace("-", "_") + "_SHA"]
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("full source commit required for " + repo)
    target = root / directory
    target.mkdir(parents=True, exist_ok=False)
    print("Preparing", repo, revision, flush=True)
    with (target / "source.tar.gz").open("wb") as stream:
        subprocess.run(
            ["gh", "api", "repos/dmjdxb/" + repo + "/tarball/" + revision],
            stdout=stream,
            check=True,
        )
    subprocess.run(
        ["tar", "-xzf", "source.tar.gz", "--strip-components=1"], cwd=target, check=True
    )
