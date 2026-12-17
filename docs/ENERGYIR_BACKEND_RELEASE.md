# Emmy scientific backend release

The desktop release uses GitHub Actions in .github/workflows/release.yml. Tags matching v* create a draft release and start a multi-platform build. A manual run is also available. The release workflow contains publish steps. Do not use it for a local smoke test.

On macOS the user-facing installer is Emmy-mac-arm64.dmg. On first launch the desktop resolves the Python backend for its version, emmy-backend-darwin-arm64.tar.gz. Linux uses emmy-backend-linux-x64.tar.gz. Windows uses network bootstrap and has no qualified scientific bundle in this revision. Python wheels are dependencies of the build. A wheel alone cannot replace the backend asset.

## Public 1.2.56 update

The public workflow rejects private engine staging. It checks a SHA-256 digest of the public Mac and Linux backend against the build stamp before extraction. The Mac promotion step checks the app signature, notarization ticket and Gatekeeper assessment. No private engine archive, credentials, local profile or model weights belong in this release.

An independently provisioned local backend can live under the profile in `private-backends/<desktop version>/hermes-agent`. It needs a runnable venv, Emmy source tree and a completed private bootstrap marker for that version. Only the matching packaged desktop selects it. A different version uses its own provisioning path. Keep the standard backend separate for rollback. The standard distribution retains the public provider configuration. The local scientific profile keeps effort and workers on the resident Crystal service.

## Opt-in source build in a private repository

The ordinary Emmy archive contains only tracked files at the checked-out Emmy commit. Adjacent repositories on a developer machine are absent on a fresh runner. The optional engine stage requires five exact source revisions approved for distribution. The resulting asset includes Python and native source files. Review licensing and repository visibility before any upload.

Set EMMY_STAGE_ENERGYIR to 1 in repository variables for a scientific build. ENERGYIR_SHA, ENERGYIR_WAVE_SHA, MATHIR_SHA, PHYSIR_SHA and CAUSA_ENGINE_SHA must each specify a full 40-character lowercase revision of the corresponding dmjdxb repository containing the changes. EMMY_ENGINE_READ_TOKEN is a read-only GitHub Actions secret scoped to these sources. The checkout step downloads archives to the runner temporary directory, prior to the packaging step. No source credential is passed to the scientific build.

scripts/build-backend-bundle.sh installs dependencies, adds the source modules, compiles four platform libraries and checks the new runtime with Python isolated mode. The check requires local library origins, strict Weyl replay, an empty-map refusal, opposing text handling and a replayable joint witness. With the flag absent, the optional engines are not assembled. A standard Emmy install without these engines has limited capabilities.

## Acceptance

Extract the backend archive into an empty directory. With no developer PYTHONPATH or shared native cache, run the bundled interpreter.

    ENERGYIR_DECIDE_DISABLE_HTTP_TAP=1 /path/to/hermes-agent/venv/bin/python -I -B scripts/check_energyir_backend.py /path/to/hermes-agent

Confirm the installer retrieves this same versioned asset. Check installation and upgrade, local GUI tools and slash commands, exact evidence links, offline operation after provisioning, rollback, signing and platform notarization. A successful local backend test does not qualify a public release. See ../INTEGRITY.md for engine limits.

The December 17 local candidate reused the installed 1.2.55 interpreter. It is an evaluation build, not a replacement for a versioned CI build. Never overwrite an older release's backend with a different payload. The local smoke run reached desktop backend readiness. System trust checks outside the sandbox validated the installed app, candidate app and notarized app inside the original installer. The outer disk image had no usable signature. These results supersede the sandbox-only signature failure. They cover the existing shell only.

## Scientific prerequisites

The Mac test profile and archive include spglib 2.6.0 for space-group operations. The opt-in build pins the same version. Test fractional site symmetry in the isolated interpreter after extraction. Cold algebraic proof replay used an existing host Lean 4.33.1 selected by ENERGYIR_LEAN_BIN. Provision Lean separately for this option and check the Z3 installation for solver-backed theorem tests. A solver outage yields no proof. The archive excludes the Qwen weights. The candidate expects the existing local qwen36_v12_winner_crystal service and leaves external proposal requests to Swarm.

The scientific build seeds a new profile with qwen36_v12_winner_crystal on loopback and includes z3-solver 4.15.4.0. Existing profile files are preserved. Inspect their effective routes separately on upgrade. Clean-profile scientific checks run again after extraction. Tag builds check the app version. The scientific Mac draft requires signature, stapled ticket and Gatekeeper checks on the app. A failed backend upload now fails the job after retries. A sidecar SHA-256 accompanies the backend. Tagged Mac and Linux builds bind the download digest in the installed build stamp. The branch build sets electron-builder publication to never. Tag builds can still publish, so use isolated acceptance workflows for qualification. Only YAML parsing and shell syntax were checked locally.
