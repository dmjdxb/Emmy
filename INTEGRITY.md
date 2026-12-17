# Scientific release follow-up • 17 December 2026

**Release remains on hold.** These results supersede the corresponding entries in the earlier record. No existing project files were deleted for space. The Mac had recovered to 12 GiB free at startup. The 8 GiB Swarm reserve stayed active. No second model, paid API call, Apple submission or release job was started.

The detailed data and pressure charts are in [the follow-up evidence directory](qualification/2026-12-17/resume/README.md).

**ONERA remains open.** The best adjusted error was 7.37% on 23,620 cells. The finer grid scored 7.75%. Both exceed 4.5%.

## Regression and scientific checks

- Six Persistent Swarm tests passed twice, including the rebuilt backend. All three previously paused cross-scale campaigns completed. The checks covered pause and restart with Lean, conditional reduction, the low-space guard, persistence of both numerical artifacts and detection of tampering. A numerical result retains its numerical verdict.
- The E₈ route now finds shortest paths in the eight-generator graph for doubled roots of squared norm eight. It checks input membership and replays the resulting word. The general MathIR solver continues to handle other lattice points. Nine new tests passed. All 28,680 unordered pairs passed a separate integer replay and the standalone comparison.
- The rebuilt backend passed 69 integrity, 44 routing, 15 extended, 35 Wave, 18 PhysIR and 600 Z3 checks. These sets overlap. All 40 focused desktop integration checks passed. The wider 151-file replay figures below are from the earlier run.
- Historical geometry remains 50/75 and historical Decide 62/85. The supplied-model geometry suite passed 75/75 and the reviewed decision suite passed 85/85. The reviewed obligations include appropriate refusals where evidence is missing. The original failures remain visible. ContractNLI evidence retrieval again found 1,153 of 1,188 annotated answers in the top three against BM25's 872.
- A separate 48-digit decimal calculation checked all 7,266 JPL catalogue rows. Maximum absolute discrepancies were 5.66 × 10⁻¹⁵ for L1N and 5.64 × 10⁻¹⁵ for L2S. Human review remains open. The review ZIP contains the original inputs, a standard-library replay and a blank assessment form.

## Wind-tunnel comparison

The old C implementation averaged gradients across adjacent cells. It omitted the correction needed to reproduce the difference in cell values along their connecting line. In two analytic shear cases it predicted zero viscous change where the expected changes were −0.010 and −0.008. The correction preserves affine fields. All three analytic tests passed. The last density residual now corresponds to the accepted state. The report also records the RMS change in wall pressure over the last tenth of the solve, weighted by face area.

All cases sampled the 271 NASA Glenn Test 2308 taps. The adjusted score is the RMS difference of the seven station pressure minima divided by the mean absolute experimental minimum, plus 0.002. The strict requirement remains under 4.5%. Pressure RMSE and wall change are in absolute pressure coefficient units.

| Solver and settings | Cells | Steps | Pressure RMSE | Adjusted score | Late wall change |
|---|---:|---:|---:|---:|---:|
| Earlier kernel, CFL 0.60 | 75,098 | 4,800 | 0.13102 | 9.74% | Unrecorded |
| Corrected, CFL 0.42 | 15,451 | 2,400 | 0.24435 | 10.23% | 0.04969 |
| Corrected, CFL 0.42 | 23,425 | 2,400 | 0.20467 | 12.25% | 0.06717 |
| Corrected, CFL 0.42 | 35,808 | 2,400 | 0.17834 | 12.52% | 0.08320 |
| Emmy tool, CFL 0.80 | 35,808 | 5,000 | 0.15123 | 10.24% | 0.00682 |
| Larger outer domain, initial CFL 0.80 | 36,151 | 5,000 | 0.14935 | 7.75% | 0.00687 |

The longer Emmy run reduced the pressure error and still missed the target. At 20% span the predicted minimum was −0.851 against a measured −1.069. Enlarging the outer box also changed its mesh spacing. This sensitivity check cannot isolate the cause. The review script checked the original values and coordinates for all 2,168 comparisons across eight runs. It rejected a changed measurement, a nonfinite prediction, a changed pressure and a wrong surface.

The corrected grid sequence had inter-grid RMSE of 0.18627 and 0.19303, a ratio of 1.036. There is no demonstrated grid convergence. The correction resolved a known flux defect and did not resolve the pressure error. The 75,098-cell result is outside that sequence. The next comparison needs iteratively settled traces on each grid and a separate physical reference solver. The previous 1.38085% Poisson result is unrelated.

### Larger domain at 5,000 steps

The additional comparison used the same box, outer spacing, initial CFL of 0.80 and numerical kernel at each resolution. The three wing spacings were 0.105, 0.08 and 0.06 m. The finest row is the same larger-domain result as above.

| Cells | Pressure RMSE | Adjusted score | Late wall change | Minimum CFL |
|---|---:|---:|---:|---:|
| 16,018 | 0.26019 | 10.32% | 0.00339 | 0.80 |
| 23,620 | 0.18779 | 7.37% | 0.00398 | 0.80 |
| 36,151 | 0.14935 | 7.75% | 0.00687 | 0.80 |

The successive curve differences were 0.22161 and 0.17242. Their ratio was 0.778. None of these runs met the pressure gate. No grid independence or independent specialist validation is claimed. PhysIR commit 32d31bfa adds the command-line reproduction option and a test without changing the solver used in the archive.

## Energy and packaging

Six alternating trials per method used whole-machine counters with the hidden-state HTTP tap off. Geometry's median elapsed time fell from 3.54 s in the prior run to 1.17 s. Background consumption varies between runs. Neither comparison supports the historical multipliers.

| Method | Median seconds | CPU J | GPU J | DRAM J |
|---|---:|---:|---:|---:|
| Geometry including certificate replay | 1.172 | 7.833 | 0.173 | 1.218 |
| Root table with replay, construction excluded | 0.548 | 3.765 | 0.048 | 0.588 |
| Decide | 2.961 | 23.393 | 2.606 | 3.752 |
| BM25 | 1.924 | 13.776 | 0.917 | 2.225 |

The corrected C kernel is compiled during Emmy staging. The packaged interpreter loaded it with subprocess helpers blocked. A private backend archive passed extraction under the existing Electron bootstrap code in simulated resources, profile preservation, reuse, corrupted-digest rejection, module comparisons and isolated backend tests. The archive SHA-256 is `327e72c62db18c665c5bbdfa42c09e3eb23a86f5b970fb9f526dea5efbc09e64`.

The previous Mac app and disk image passed signature checks and lacked stapled tickets. Gatekeeper rejected the app. A signed and notarized build of the updated candidate and clean graphical installation acceptance are outstanding. GitHub listed the five Apple secret names. Their validity remains untested. The repository did not list the private engine token, staging flag or five source revision variables. The tested source commits are recorded in `qualification/2026-12-17/resume/sources.json`. No credentials were copied or changed.

---


# Earlier qualification update • 17 December 2026

The disk pause, earlier energy observations and installation status below are historical. See the follow-up at the start of this report.

**Release remains on hold.** This update supersedes the earlier run counts below. No installer was published or installed. The backend profile is configured for one resident `qwen36_v12_winner_crystal` for local inference. The external Architect remains a limited Swarm proposal route. The offline tests do not start a model, call a provider or modify the user's budget.

## Regression and scientific evidence

| Workload | Result | Boundary of the result |
|---|---:|---|
| Emmy replay across 151 files | 5,913 passed, 3 skipped, 0 failed | Covers the 65 files with the 126 open failures. The original historical repository-wide run was larger. |
| Command routing and web follow-up | 160 passed | Includes an additional test of plugin routing when Slack reaches its native menu limit. |
| Focused Emmy integration | 40 passed | Includes the Swarm start, completion and pause checks under the 8 GiB reserve. |
| Staged backend | 69 integrity, 44 routing, 15 extended and 35 Wave tests passed | Overlapping tests. Counts should not be added. |
| Geometry | 28,680 root pairs passed | Both implementations agreed and every developer reflection word replayed. |
| Geometry suites | 50/75 historical, 75/75 supplied models | The latter supplies missing equations, state and physical observations. |
| Decide suites | 62/85 historical, 85/85 reviewed | 23 revised obligations explicitly include cases where the correct answer is unresolved. |
| ContractNLI | 1,153/1,188 top-three evidence hits | BM25 found 872. Evidence overlap says nothing about the governing legal conclusion. |
| Reference checks | 600/600 Z3 comparisons | Twelve Hamiltonian recoveries, twelve rejected perturbations, four residual recoveries and sixteen rejected altered receipts were checked separately. |

One legacy OAuth test now verifies the EnergyIR-only chat catalog and checks the separate adapter metadata. The runtime repairs include the macOS launcher, Windows gateway identification, service account paths, GUI logging, context recovery, worker tool visibility and invalid web queries. Test changes separate Linux service fixtures and provider assumptions from the host machine. They also update legacy profile paths, names, and the distinction between a deferred tool and an unavailable one. Both backend import locations receive the runtime files in staging.

The original failures are preserved as an audit trail. An energy continuity claim needs before-and-after state. A dynamics certificate needs equations or a period map. An obstacle claim needs geometry and uncertainty. Evidence removal measures sensitivity, and a consistent model can still be factually incorrect. The detailed cases and predicate numbers remain below.

## Independent scientific references

The staged scientific route searched 44 terms for a conserved quantity, then replayed the proof. A separate dynamics calculation integrated nine initial conditions per family for one period. The [JPL periodic orbit catalogue](https://ssd-api.jpl.nasa.gov/doc/periodic_orbits.html) supplied held-out data, including the southern L2 family added for this review. Both tests used the same error limits.

| Earth–Moon halo family | Catalogue rows | Maximum absolute Jacobi discrepancy | Largest return error | Largest Jacobi drift |
|---|---:|---:|---:|---:|
| Northern L1 | 5,731 | 5.77 × 10⁻¹⁵ | 1.64 × 10⁻¹⁰ | 2.06 × 10⁻¹¹ |
| Southern L2 | 1,535 | 5.33 × 10⁻¹⁵ | 2.97 × 10⁻¹⁰ | 2.38 × 10⁻¹⁰ |

A perturbed invariant failed both reference comparisons. These are reproducible comparisons with public data and numerical integration. Independent specialist review and frontier-level generalization remain open.

## Comparative energy

Each method ran six times after warm-up, alternating execution order. Both geometric methods replayed their witnesses. The lookup method only covers the 240-root orbit and excludes table construction. Both retrieval methods ingested the same 123 contracts and ranked evidence for 2,091 questions. The hidden-state HTTP tap was off.

| Second run, whole Mac | Median seconds | CPU J | GPU J | DRAM J |
|---|---:|---:|---:|---:|
| Geometry, 28,680 pairs | 3.538 | 46.45 | 0.797 | 4.723 |
| Precomputed root paths | 0.551 | 7.12 | 0.192 | 0.742 |
| Decide | 3.035 | 64.17 | 0.766 | 4.053 |
| BM25 | 1.955 | 42.48 | 0.473 | 2.595 |

In the first run with overlapping regression work, CPU medians were 79.81 J for Decide and 89.21 J for BM25. The ordering changed. IOReport measures shared hardware channels. The second run also had background activity. No wall-power, per-process energy, byte traffic or general efficiency multiplier follows from these numbers.

## Persistent Swarm

The user-facing lifecycle test exercised dormant startup, configuration, local campaign completion, cold history checks and preservation of the completed checkpoint. The separate cross-scale tests exercise Lean restart, a conditional reduction and two numerical simulations. Those three stopped below the unchanged 8 GiB reserve. The final daemon changes still require a successful integrated rerun.

The CFD and atomistic paths had returned six fields to a caller expecting five. Each now returns one numerical verdict and the saved result. New receipts bind the saved artifact bytes, and reload verifies the signature chain, stored result and verdict. Older payload-only receipts cannot authenticate file bytes. The thermal check now requires an explicit lower bound for the Lorenz number. A feasible or incomplete constraint can no longer fall through to an unrelated Hubbard certificate. Three isolated tests passed for the adapter contracts, thermal boundary and signed replay. The adapter tests use substitutes and the replay test uses a synthetic signed history.

## ONERA M6 pressure and convergence

The [NASA Glenn Test 2308 archive](https://www.grc.nasa.gov/www/wind/valid/m6wing/m6wing.html) provides the measured comparison. Each calculation sampled all 271 taps at seven span stations. The pressure gate divides the RMS difference of seven station minima by the mean absolute experimental minimum and adds 0.002. The adjusted result must be below 4.5%. The full-curve RMSE in the next table is an absolute pressure coefficient difference.

The revised solver rejects nonphysical RK2 trials and recomputes both stages from the accepted state. Repeated halving beyond a factor of 256 now fails explicitly. Before that limit was added, one intermediate grid dropped to a CFL of 3.55 × 10⁻¹⁶. That run must be rejected. Another earlier CFL 0.60 study clipped 68 cells on its middle level. The independent CFL 0.80 fine run used 35,808 cells and 4,200 steps with no clipping or rejected trials. It produced 10.02% adjusted error, still over the limit. A separate limiter experiment did not improve this metric.

### Final common settings

All levels used 2,400 steps at initial CFL 0.42, with leading-edge spacing equal to one sixth of the wing spacing. Pressure data entered only after each solve.

| Cells | Taps | Full curve RMSE | Adjusted minimum error | Difference from prior curve | Rejected trials |
|---:|---:|---:|---:|---:|---:|
| 15,451 | 271 | 0.24401 | 10.10% | — | 0 |
| 23,425 | 271 | 0.20457 | 12.21% | 0.18675 | 0 |
| 35,808 | 271 | 0.17844 | 12.25% | 0.19348 | 0 |

The ratio of successive inter-grid differences was 1.036. The last two grids do not meet the accuracy limit. A fixed iteration count and these differences do not demonstrate grid independence. More work is needed to separate time relaxation, boundary conditions, prism resolution and spatial discretization. No change was made to the measured data or the acceptance threshold.

A separate Python calculation reproduced both reported errors and both inter-grid differences from the 813 saved pressure comparisons to within 10⁻¹². Run `python3 qualification/2026-12-17/replay_pressure.py` from the Emmy repository. The calculation checks the arithmetic of the saved data. It does not independently solve the flow.

All 16 PhysIR software checks passed, including rejection of invalid RK2 updates, coverage, two Metal witness tests and enforcement of the strict pressure limit. Emmy returned numerical diagnostics with experimental acceptance false. The earlier **1.38085%** belongs to the relative spatial L² error of a separate triangular finite-element Poisson verification at 16 subdivisions. It is unrelated to the wind-tunnel pressure measurement.

## Release and evidence

The new backend was serialized, compressed, decompressed and checked against the staging tree in a stream. The check covered 23,684 regular files and 10 symlinks. It verified the repaired module bytes without retaining another large extraction. A new end-user installation and relaunch remain unqualified. The earlier 1.2.56-rc.2 app and DMG passed the signature check. Neither had a stapled ticket. Gatekeeper rejected the app as an unnotarized Developer ID build.

GitHub returned five Apple credential names. Validity was not tested and no secrets were retrieved. The engine read token and scientific staging and revision settings were absent from repository-level listings. A private-engine build requires authorized access and the pinned revisions. No release was created, no Apple submission occurred and no paid request was made in this update.

The machine-readable record is in [the qualification directory](qualification/2026-12-17/evidence.json). It includes both energy trials, reference results, revision IDs and the final mesh series. Local raw results are under `EnergyIR-Qualification/closure/final-review`. Relevant files include `wide.log`, `focused.log`, `lifecycle2.log`, `replaytest.log`, `metal-final.log`, `final-grid/study.json`, `preflight.log` and `stream.log`.

## Prior qualification record

The following historical report preserves the original baseline. Use the update above for current results.

# Emmy scientific qualification • 17 December 2026

**Hold the release.** Updated after live Swarm qualification and the physical mesh study. These results cover the staged working source after macOS 1.2.56-rc.2. The installed app and the signed candidate do not contain these latest changes. The table separates existing tests from tests that provide the previously missing equations, data or scope. This record supersedes conflicting scores in the historical notes below.

| Check | Result | What the result establishes |
|---|---:|---|
| E₈ root pairs | 28,680 of 28,680 | All unordered distinct pairs of the 240 roots. No false proof flags. All developer reflection words replayed. |
| Historical geometry | 50 of 75 | 25 original predicates still fail. Four more Lean checks now pass. |
| Geometry with explicit models | 75 of 75 | New fixtures with specified equations and observations. |
| Historical Decide | 62 of 85 | 23 predicates still fail. |
| Separate Decide checks | 23 of 23 | Version 2 separately evaluates all 85 behavior contracts. The original score is unchanged. |
| ContractNLI test evidence | 1,153 of 1,188 | At least one annotated passage among three results. BM25 found 872. |
| Independent checks on generated inputs | 600 of 600 | Z3 comparison, including 245 consistent systems. |
| Hamiltonian tests | 12 recovered, 12 perturbations rejected | Independent symbolic differentiation on generated polynomials. |
| Residual correction | 4 recovered, 16 altered receipts rejected | Local replay rejected edits even after recomputing hashes. |

## New validation evidence

The unmodified historical questions remain useful negative controls. The supplied geometry suite records all 25 supplemental models and a digest. It checks actual port state, lattice equations and precursor reachability, affine periods, paths with uncertainty, and rendered scene files. Removing a precursor, making a period expansive and shifting a path into contact challenge the positive results. These inputs are synthetic. They cannot recover missing field measurements.

The version 2 Decide suite passed 85 of 85 specified behaviors. It retains 62 original criteria and separately identifies 23 revised criteria. It checks exact UTF-8 excerpts, whether any spans remain after exclusion, joint probability witnesses, action authority and original-document draft replay. A rehashed edit to a draft was rejected. Two randomized binary models gave identical observed and interventional probabilities of one half while the probability of necessity was zero in one model and one in the other. This explains why refusing a point estimate can be the correct result. None of these counts measures general legal accuracy.

### Independent orbital data

The staged scientific tool searched all 44 monomials of degree one and two in an eight-variable polynomial lift of the circular restricted three-body problem. The derivative matrix had rank 43. The solution, normalized by the x² coefficient, was the Jacobi integral. Lean checked the denominator-cleared polynomial identity, and replay reproduced it. The mapping from physical distances to the lifted inverse-distance coordinates and the experimental data are outside the Lean statement.

On the [NASA JPL northern Earth–Moon L1 halo catalogue](https://ssd-api.jpl.nasa.gov/doc/periodic_orbits.html), the maximum absolute Jacobi discrepancy over 5,731 records was 5.78 × 10⁻¹⁵ or less. Changing the x² coefficient by 0.01 raised the maximum to 0.00871. Independent six-state DOP853 integration over one period for nine evenly spaced catalogue indices gave maximum state closure error 1.64 × 10⁻¹⁰ and maximum drift 2.07 × 10⁻¹¹ in normalized units. This reproduces a known law using external data. Independent expert review and original frontier discovery remain open.

### Energy counters

The Mac supplied IOReport Energy Model counters over five warmed repetitions per workload. Each trial was followed by a matching sleep interval. Medians are whole-system joules per batch, with no background subtraction. Decide used the local decision heads with the HTTP tap off.

| Work per trial | CPU active / idle | GPU active / idle | DRAM active / idle |
|---|---:|---:|---:|
| 8,128 E₈ half-integer root pairs | 3.720 / 0.187 | 0.0863 / 0.0862 | 0.612 / 0.367 |
| 100 two-exhibit Decide evaluations | 2.512 / 1.614 | 0.0357 / 0.0398 | 0.289 / 0.346 |

Background noise is apparent in the DRAM and GPU readings. These vendor counters cannot establish process energy, DRAM bytes, comparative energy advantages or wall-plug energy. The test does not include resident inference or an external baseline.

## Earlier end-to-end run with the resident Crystal

The registered scientific tool processed a periodic lattice model, two disagreeing exhibits, a binary potential-outcome table and a two-action loss model in one invocation. A resident IJ request proposed [1, 0]. Exact conservation failed. Fitting the residual on training samples recovered [3/2, 3/4]. The candidate passed the algebraic check and sampled drift checks at 16 and 18 sites. Lean 4.33.1 verified the denominator-cleared bond power identity. The policy chose to wait under the supplied losses. Causa computed 1/2 observed, 1 under intervention and 0 for necessity under the supplied response distribution. These are separate conclusions under separate assumptions.

The test used an isolated staged Emmy backend, the original process on 127.0.0.1 port 8765 and one Crystal request for generation. The service reported 13.536 GB active before and after. Its legacy health response omits the model ID. The client requested and checked the returned ID qwen36_v12_winner_crystal. This checks routing, with no independent hash of in-memory weights. The updated service reports the Crystal directory name as well. Decide used the live 128-dimensional pooled token embedding route with compositional features and generated zero output tokens. This test did not inspect final transformer-layer activations. No outside model was called in the local run.

The new source retains direct specialist calls, MTW, the resident IJ service, MM, Wave, MathIR, PhysIR, Decide, Causa and optional scientific Swarm escalation. The synthetic exercise covers the paths described above. It does not qualify every cartridge, interface, multi-day campaign, recovery path or independent frontier problem. The Architect remains confined to strategic Swarm use. A cached model list alone no longer qualifies the automatic selection. A successful account-specific handshake, the failure threshold, prompt approval, policy and ledger checks govern the automatic stalled-ring path.

## Correctness changes

* Geometry distinguishes measured fault detection from index round trips. Residuals determine the reported cells. Generalized CRT accepts compatible non-coprime positive moduli, checks all residues with integer arithmetic and rejects fractional inputs. Large solutions remain exact even when the four-coordinate representation cannot encode them.
* Independent 8D blocks carry their reflection words. Coupled systems require separate constraints. A 1,024-coordinate case passed and a changed last block failed. A zero defect on the checked loop says nothing about vanishing cohomology of the entire space.
* The proof cache includes the actual right-hand side and ordered rewrites. A changed theorem runs Lean again. Port continuity is measured only from an actual stored state. The claim covers the instantaneous page change. Evolution after the change is a separate calculation.
* A failed visual audit leaves the total request unverified while preserving the mathematical result. Scene receipts bind the VGB, GLB, HTML and PNG bytes. To check saved files, provide a trusted directory to replay_geometry via artifact_dir. Ordinary replay regenerates the artifacts in isolation.
* Decide retains both sides of conflicting direct assertions with document and UTF-8 range. It distinguishes explicit negation, absence of a matching proposition and conflicting statements within a restricted grammar. Other language needs review. Chat ranks evidence across exhibits and tracks truncation. Both the original cap and an override can appear. The effective cap calculation exposes the dependence assumptions.
* Wave now minimizes and maximizes each marginal over the joint Boolean model. The uncertainty set allows the original optimal weighted absolute correction beyond the specified score intervals. These are sensitivity bounds. Each endpoint may come from a different distribution. They carry no empirical coverage guarantee. For a two-way exclusion with scores 0.88 and 0.91, the tied minimum-correction intervals are [0.09, 0.88] and [0.12, 0.91]. The evidence alone does not select a uniquely correct point. Thirty generated four-variable override cases matched independently derived Fréchet bounds.
* Replay checks stable execution fields, the original causal assumptions, scientific diagnostics and the proposed disclosure. The scientific check rejected three rehashed alterations. The macOS staging script now replaces the Causa kernel atomically and executes it in the backend checks. In-place overwrite previously caused macOS to terminate the verifier for an invalid signature.

## Cases still open in the historical suites

| Geometry family | Count | What is missing from the original case |
|---|---:|---|
| C08 | 5 | Port state before the swap, needed for an observed energy difference |
| C09 | 5 | Vacancy matrix, precursor and target nodes, and reaction graph |
| C12 | 5 | Evolution equations or a period map and the partition criterion |
| C13 | 5 | Motion path, obstacle geometry and spatial uncertainty |
| C14 | 5 | Domain data from which to derive the scene and findings |

| Decide predicate IDs | Count | Evidence needed or invalid inference |
|---|---:|---|
| 121, 549, 910 | 3 | Deletion sensitivity does not establish causal necessity |
| 175, 207, 397, 489, 853 | 5 | The specified counterfactuals require response functions or adequate identification assumptions and a proof for that query |
| 213, 315, 401, 494, 803 × 3, 913, 946 | 9 | A revised draft and a second screen do not prove all requirements satisfied |
| 346, 699 | 2 | An incompatible pair of marginal scores gives a declared constraint violation. A cohomological claim would require an actual obstruction class |
| 796, 798 | 2 | Probe value requires losses and likelihoods. An environment probe alone grants no authority |
| 854, 856 | 2 | Matching known identifiers leaves unknown identifiers, document metadata and statistical leakage risk unmeasured |

Retain these failures in the baseline. The model-complete checks separately show where the implementation can compute the intended result. Reinstating the old flags or fabricating missing measurements would invalidate the audit.

## Reproduction

Use the isolated science-enabled backend Python with -I and assertions enabled. Run Emmy/scripts/check_energyir_backend.py with the staged backend root for the offline checks. Run Emmy/scripts/check_resident_science.py with the existing service available, an explicit ENERGYIR_LEAN_BIN path and the local profile. The second script uses a temporary home. It never launches a second model. The source tests include EnergyIR tests/test_design_routes.py, Wave tests/test_joint_sensitivity.py and Emmy tests/test_emmy_integrity_routes.py.

The staged suites passed 69 integrity checks, 44 route checks, 35 Wave checks and 15 extended tests. Five pressure-sampling tests and two Metal comparisons passed. These overlap. The focused Emmy suite passed 39 of 40. The remaining persistent Swarm lifecycle test paused below its 8 GiB free-space threshold. This prevents a clean desktop qualification even though the earlier bounded provider test succeeded.

A wider replay of 151 files had 5,774 passes and 136 failures. A subsequent nine-file rerun passed all 313 tests including new controls. Those modules contained nine of the earlier failures. Of the other 127 failures, one is the resource pause and 126 remain unresolved. No merged score is inferred. Remaining failures include profile selection, CLI and provider compatibility, gateway services and platform-dependent tools such as systemctl. No all-repository green run is claimed. The current release archive is unchanged.

## What the two engines do

Geometry checks specific symmetries and obstructions, propagates bounded uncertainty, checks energy balance and can generate scenes tied to the solver input. The C07 warm path now proves each changed system on a cache miss. The remaining five groups of five use stored port states, explicit vacancy equations and graph inputs, an affine period map, motion paths and obstacles, and five data-driven scenes. The affine check certifies a contraction under its stated assumptions. It cannot infer unspecified dynamics. Missing data must remain visible to the caller. Passing these reconstructed fixtures cannot establish the historical headline.

Decide reads evidence across documents and can check byte spans, model consistency, explicit constraints, expected losses and proposed edits. The 23 separate checks cover nine draft, jurisdiction and engineering cases, five underdetermined counterfactuals, three sensitivity checks, two joint feasibility checks, two redaction replays, one value-of-information calculation and one action gate. Deletion sensitivity alone gives no real-world causal or governing-clause conclusion. Redaction checks apply to the supplied identifiers and canonical text only.

ContractNLI contained 123 test documents and 2,091 queries. Only 1,188 had annotated evidence for this measure. Top-three recall was 97.05% for Decide and 73.40% for BM25. This measures retrieval. A prior overlap analysis found a normalized duplicate and reported 956/985 versus 717/985 after excluding queries with matching training evidence. Neither measure is legal accuracy.

## The grid calculation and the remembered 1.38%

PhysIR can partition a mesh into local subdomains and exchange values at their boundaries. On this Mac the tests emulate multiple ranks with a small worker pool. Four and eight ranks matched one rank to relative norm tolerance 1e-12 on a sparse linear solve. Four ranks matched one rank to 1e-13 on a five-step 16³ slab test. This checks implementation consistency. The six prepared 50-million-cell MPI/CUDA jobs still need cluster execution.

| Verification problem | Resolution | Relative error |
|---|---|---|
| Variable-coefficient Poisson problem, triangular P1 finite elements | 8, 16, 32, 64 subdivisions per axis | 5.2892%, **1.38085%**, 0.34925%, 0.08757% |
| Rotated Sod shock tube, normalized pressure L¹ | 40, 80, 160 normal cells | 2.6882%, **1.38485%**, 0.65798% |

The first percentage compares the finite-element field to a known analytic solution using the spatial L² norm. At 16 subdivisions there are 225 free nodes. The EnergyIR sparse software backend and SciPy solved that same discrete matrix to a relative difference of 3.92e-14. The larger error comes from discretizing the continuum. The second percentage compares pressure against the analytic Riemann solution at time 0.2. A one-dimensional profile is rotated and repeated in the transverse directions. Both figures depend on the problem, grid and chosen norm.

Reproduce the refinement study from PhysIR using the scientific Python environment with EnergyIR on the import path and run `python scripts/check_mesh_convergence.py`.

### The separate wind-tunnel test

[NASA Glenn’s ONERA M6 Test 2308](https://www.grc.nasa.gov/www/wind/valid/m6wing/m6wing.html) provides 271 pressure taps across seven span stations. The revised solver samples physical wall triangles on the matching skin, including the 99% station. The common leading edge requires both skins. Geometric roundoff is limited to one picometre with an additional barycentric cap. The pressure diagnostic uses the normal component of the wall momentum flux. The original 151-tap RMSE of 0.493 is not comparable to a full-surface score.

The campaign now runs the finite-volume solver. The old 17.99% empirical pressure error is retained only as a diagnostic. The score is the RMS difference between seven predicted and measured station minima divided by the mean magnitude of the measured minima. Add 0.002 before comparison with the strict 0.045 limit. Lift and drag lack accepted reference values in this contract.

| Cells | Wing spacing (m) | Tap Cp RMSE | Adjusted station error | Change from previous grid, Cp RMS |
|---:|---:|---:|---:|---:|
| 2,789 | 0.14 | 0.4670 | 33.72% | — |
| 4,427 | 0.1 | 0.4482 | 31.37% | 0.1915 |
| 7,316 | 0.07 | 0.4003 | 22.80% | 0.1946 |
| 12,451 | 0.05 | 0.4094 | 13.31% | 0.2191 |
| 22,980 | 0.035 | 0.3531 | 12.39% | 0.2388 |

All five runs used 2,400 local time steps at CFL 0.42 and zero positivity repairs. The 7,316-cell campaign case failed with 22.80% after allowance. The five-level study did not show grid independence. The pressure curves changed more between the final two meshes than between the first two. Two Metal comparisons exercise selected kernels. They do not establish a complete GPU simulation.

An additional graded leading-edge mesh with 35,808 cells covered all 271 taps, including 45 of 45 at 99% span. Cp RMSE fell to 0.17784. The station error was 12.388% before allowance and 12.588% after allowance. This result still fails. The requested finer exploratory mesh would have needed 58,579 cells, above the 40,000-cell limit for this test. No calculation beyond the limit was attempted. The short default adaptive run reached 4,910 cells from 2,789 and had full-coverage Cp RMSE 0.652.

To repeat the graded run, use Emmy’s cfd3d_unstructured_amr tool with the following arguments.

```json
{"case":"onera_m6_wing","wing_mesh_size":0.06,"leading_edge_spacing":0.01,"amr_cycles":0,"steps_per_stage":2400,"lts_cfl":0.42}
```

The native solver uses reflected HLLC wall states and bounds reconstructed face values by the surrounding cell extrema, including at boundaries. A further study needs time convergence at each resolution, near-wall and shock resolution, and independent force references. The new campaign transport separates CAD progress messages from the machine-readable result. A proof for an additional claim cannot override a failed campaign.

The staged Emmy 34-case run returned 29 passes and one failure among 30 executed cases. Four were gated by fracture reference recovery, p-bit hardware calibration, stochastic hardware economics and EnergyIR device economics. No supercomputer run or general accuracy guarantee follows from these comparisons.

## Desktop and external review

Emmy routes local work to qwen36_v12_winner_crystal on loopback. Quick, balanced and max pass their effort to Wave while sharing the resident weights. External reasoning remains confined to the authorized Swarm path. The signed-in user controls its key, prompt approval and limits. A settings handshake only checks provider access. The app now distinguishes a pending request from a provider refusal, blocks concurrent probes and rejects incomplete and unexpected replies.

The fixed OK request succeeded on retry. The controlled campaign used 41 deliberately rejected local candidates. The Swarm Architect returned 3/2 and 3/4 at xhigh, with an empty exact algebraic residual and two holdout drifts below 3.42 × 10⁻¹⁰. The test exercises the handoff and local verification. It does not measure the natural escalation rate. Only the approved synthetic text and request metadata were used. No billing-statement or desktop button test is implied.

The previously signed macOS 1.2.56-rc.2 disk image passed the local launch and reopen checks, with the dashboard ready in 43.81 and 2.58 seconds respectively. Gatekeeper rejected the unnotarized candidate. Those launch results apply only to the previous image. Independent frontier validation, hardware energy and DRAM measurements, live Architect success, full desktop acceptance of the repaired source and production signing and notarization remain open.

The Emmy GitHub Actions release uses a version tag or manual dispatch. Its macOS distribution includes a disk image, an updater ZIP and a separate backend archive. The EnergyIR wheel workflow is separate. No release is authorized by this test report.

## Earlier qualification record

# Local qualification • 17 December 2026


# Scientific reasoning in Emmy
Emmy can search for conservation laws, reject counterexamples and choose among alternatives under explicit constraints. The local candidate passed selected end-to-end tests. Production release remains on hold.

| Evidence | Result | Interpretation |
|---|---|---|
| E8 root pairs | 28,680 / 28,680 | All pairs passed. Every developer word replayed. |
| Audit checks | 26 / 26 | Regression checks with two updated field lookups. |
| Seeded cases | 2,550 / 2,550 | Six narrow suites in the isolated backend. |
| Legacy geometry | 46 / 75 | Adapted fixtures. Several modes lack a valid model. |
| Legacy Decide | 62 / 85 | Historical assertions include retired guarantees. |
| Multimodal | 6 / 6 tests | 26 executed assertions. No independent 25-case set. |


## The most important change
A receipt now separates a checked proposition, a model estimate and a refusal. A hash binds content. It cannot establish that a document is true, that a clause governs or that Lean checked a particular answer.


## What ran
The staged Emmy 1.2.55 backend used its bundled ARM64 Python 3.11 and local dependencies. Registered tools handled scientific inquiry, geometry, document review and explicit UAE routing without developer paths. A separate 100-case run exercised the handlers, DOCX ingestion and saved receipts.


## Release boundary
The original application remains installed. The candidate uses a separate profile and launcher. Two desktop commands ran successfully. Page 10 reports the separate public retrieval benchmark, verified shell and outstanding release work.


# Which proposition was checked?
Read the claim inside the result. A checked inconsistency is an affirmative finding that the supplied equations disagree. It does not indicate a successful repair.


## E8 orbit equivalence
Coordinates use twice the lattice scale. All eight entries must be integers of one parity and the sum must be divisible by four. Supported squared norm is at most 32,767². For a doubled root r, the step is x minus (x · r / 4) r. The replay must reach the requested endpoint.

The direct sum of four A2 lattices has determinant 81. E8 has determinant 1. An E8 construction from this sublattice needs index-nine gluing, for example via the ternary tetracode. Permuting or sorting arbitrary signed gains does not justify a compiled-page cache hit.


## Consistency belongs to a specific constraint
Five increments of +1 followed by −5 sum to zero. The loop admits vertex potentials 0 through 5. Changing the last edge to −4 gives a residual of 1. A second 0 → 1 edge of +2 conflicts even when the supplied loop closes. The traversal checks parallel edges and disconnected components.

For a rational system A x = b, replay either an exact solution or a vector y with y^T A = 0 and y^T b ≠ 0. Nonzero first cohomology alone cannot decide consistency.

| Operation | Supported check |
|---|---|
| Floquet | Power boundedness of a supplied rational map up to 6 × 6. Unit-circle eigenvalues must be semisimple. |
| Positive Horn rules | Closure over positive rules. Weights guide the wave model. A conflict blocks acceptance. |
| Zonotopes | Exact support along a supplied direction using every generator. |
| Spatial boxes | Open box intersections and a replayed unconstrained translation. |


# Evidence before interpretation
The model returns uncalibrated scores and canonical UTF-8 spans. Treat a relevant passage as a lead for review. A legally controlling clause requires additional interpretation.


## A concrete polarity test
| Input | Score | Evidence |
|---|---|---|
| The rider creates an override. | 0.99723 | Asserted |
| The rider does not create an override. | 0.00187 | Negated |
| éΩ🙂 | — | Bytes [0, 8) |

The polarity grammar covers a limited set of affirmative and negative constructions. The first generated run passed 889 of 1,000. It missed the base form of “establish.” The corrected rerun passed all 1,000. These cases are now development data. They cannot measure general language accuracy.


## What joint consistency means
For X, G, S and D there are 16 Boolean assignments. Retain mass only where D equals S when X is true and G otherwise. The resulting marginal is P(X and S) + P(not X and G). Multiplication of marginals would impose extra assumptions.

Each connected component may have up to 12 binary heads. A linear program fits weighted absolute deviations, with zero direct weight on derived heads. Priority raises the weight on defining inputs. The receipt records nonzero atoms, prior scores, rules, final marginals and a numerical residual. The acceptance tolerance is 10⁻⁷.


## Causality and actions
Removing retrieval candidates measures score sensitivity. Finite binary response types require supplied world masses and both potential outcomes. Marginals alone give conservative intervention bounds. A requested probability floor cannot change an outcome. Environment probes and FFI scores never grant action permission.


# What the tests actually cover
The seeded run used seed 938124, with all case inputs and outputs in cases.jsonl. Cases were generated locally and are reproducible. They were not independently blinded.

| Suite | Passed | Reference or criterion |
|---|---|---|
| Geometry | 1,000 | 500 rational systems and 500 support intervals checked against vertex enumeration. |
| Documents | 1,000 | Ordered two-document polarity and citation checks with generated wording. |
| Causal arithmetic | 250 | Potential outcomes against explicit enumeration of 23 equal-mass worlds. |
| Engineering | 100 | One controlling revision, exact ps to fs conversion and an inclusive maximum. |
| Joint consistency | 100 | Atom legality, normalization and reconstructed marginals with simultaneous rules. |
| Emmy handlers | 100 | Consistent and inconsistent triangles, DOCX inputs, persisted decisions and digest checks. |


## Historical tests are a different measurement
Geometry now checks 120 scalar hops with bounded noise and a cubic remainder. Static and coupled timing are conditional on simulated amplitudes. No automatic cross-system transfer or full five-vertical validation was established.

Decide passed 10/20, 9/10, 11/12, 5/10, 5/8, 6/8, 9/10 and 7/7 in suite order. A missing legacy field counts as a failed predicate. The older suite rewards unsafe approvals, artificial repair guarantees and leakage claims. It cannot serve as a product accuracy estimate.

The earlier extended fixtures passed 10 of 15. Revised cases passed 15 of 15 with explicit inputs and negative controls. They measure different assertions. The 37 targeted core tests and five Emmy integration tests passed.


# Energy, reversibility and memory
Three matched idle and active windows per task used macOS IOReport on this host. The values are machine-wide readings and include other activity. They cannot support a speedup against another engine.


## CPU energy per operation
| Workload | Calls per window | Idle-adjusted median | Range |
|---|---|---|---|
| Repeated root pair | 10,016–10,147 | 0.590 mJ | 0.587–0.622 |
| Short Decide input | 4,763–4,815 | 1.232 mJ | 1.204–1.404 |

Subtract the preceding idle CPU power multiplied by active duration, then divide by completed calls. Each window lasts about one second. DRAM energy counters were active, but byte movement was not measured. No zero-traffic or 1,086× or 12,795× advantage is established.


## A reversible map has a narrower guarantee
The original rounded Q1.14 Cayley map is lossy. With zero coupling, auto mode uses cubic lifting. Explicit lifting also accepts periodic coupling. Each shear adds a deterministic shift of the unchanged component modulo 65,536. Reverse the shears and subtract the same shifts. The two wrappers recovered all 12,000 sites with zero mismatches.

This map need not preserve energy. The input (11,998, 0) produced (11,996, 1,609), increasing squared norm by 2,540,893. Coupled auto retains a correction of four bytes per site plus metadata. Bare Cayley remains lossy.


## Account for all bytes
151,632 variables occupy 9.255 MiB at 64 bytes each, or 1.157 MiB at eight per cell before overhead. The reported 0.514 MiB excluded storage. A 576-byte summary reduced to 64 bytes cannot retain arbitrary inputs without more information.

One crystal is 3,584 bytes. The feature arrays occupy 2,048 + 512 = 2,560 bytes. A 10,000-record buffer spans 35.84 MB. The active-span query took 1.302 ms in one run, examining up to 32 stored features per record. This excludes parsing and does not imply a full-byte scan.


# Use and replay the candidate
Open the EnergyIR-Qualification folder on the Desktop. Launch Emmy Candidate.command sets the separate runtime profile. Opening the app bundle directly bypasses that configuration.


## Try the two registered tools
For geometric_wave_reason, set mode to linear_feasibility and pass A = [[1], [1]] and b = [1, 2] in params. Expect verified true for the classification, consistent false and a left-null witness. For an E8 test, supply point_a_2x and point_b_2x with eight integers each.

For energyir_decide, use create with an ordered documents list and a noul question whose prompt is “override”. Inspect the document number, canonical bytes and exact text. To select jurisdiction, enter /decide legal UAE followed by a quoted local path. An explicit selection is preserved.


## Reproduce the evidence
| Command in the qualification folder | Purpose |
|---|---|
| bash registered.sh | Load plugin registration and run both tools plus the slash command. |
| bash qualification.sh | Regenerate the 2,550 cases using the staged interpreter. |
| bash regression.sh | Run audit probes, exhaustive root replay and the two schema adaptations. |
| bash legacy.sh | Rerun adapted historical checks with the developer environment. |
| bash check_lean.sh | Rebuild the four theorem files against the cached toolchain. |


## How the Mac release works
GitHub Actions builds the Mac installer and a versioned backend tar.gz archive. Wheels supply Python dependencies. System trust checks validated both app bundles outside the sandbox. The original DMG has no usable outer signature. No GitHub tag or release was published.


## Before production
Require independent contracts with difficult scope and negation, matched specialist baselines, measured resource envelopes, full installer and UI acceptance, and a signed release. Consult Closure.csv for each finding. The remaining failures need further engineering and independent review.


# From hypotheses to decisions
Use /science ring 3/2 3/4 or send an explicit model to energyir_scientific_inquiry. The receipts contain the candidates, failed checks and winning law. Repeat with bash science.sh in the qualification folder.


## A conservation law recovered from measurements
PhysIR generated kinetic, quadratic and quartic observations on a periodic chain. The search used changes in those observations. Swarm scheduled candidate coefficients. MM calculated energies, Wave scored frequencies and MathIR expanded the power balance over each bond. Decide required a zero polynomial residual and drift below the limit on both grids.

| Test | Observed result |
|---|---|
| Four nonlinear chains | 4/4 coefficient pairs recovered and replayed. Wrong coefficients and an excessively tight error budget both failed. |
| First chain | For 3/2 and 3/4, maximum sampled drift was 3.42 × 10⁻¹⁰ at 16 sites and 4.67 × 10⁻¹¹ at 18 sites with half the time step. |
| Polynomial systems | 20/20 quartic oscillator integrals recovered. All 20 false alternatives rejected by exact differentiation. |
| Existing Triad | 64 virtual agents, 51 duplicates, 11 falsifications. The combined heat and coercivity result passed replay. |


## Which decisions carry a check
Policy mode compares every supplied alternative in every weighted scenario. It rejects violations, computes exact expected loss and reports ties. The test rejected the cheapest infeasible option. Evidence retrieval, causal assumptions and inferred jurisdiction stay visible. A proposed edit needs review.


## Local and external AI
Emmy shares one Qwen Crystal daemon. An extra test instance preceded a disk pause. The corrected route skipped IJ on a solved case. A live retry returned unusable output. A separate Qwen probe gave 1/2 for an estimate near 3/4. The exact checker rejects that pair. External Swarm escalation used only a mock transport.


# What changed in the candidate
The duplicate test process exited. Its private allocations were released. The original Qwen Crystal service reported healthy and retained its own 13.536 GB. The diagnostic now requests only service health.


## What the verification covers
| Route | Evidence and limits |
|---|---|
| Geometry | The swept-box solver checks every segment with exact fractions. A boundary contact gave the interval [1/4, 3/4]. A two-path scene identified the delayed path at cell 237. The layout is schematic. |
| Law reuse | The controller checks the ordered matrix, right-hand side, page hash and equation before reuse. Reversed right-hand sides missed the cache. A cold Lean request recompiles. |
| Decide | A scalar reference matched all 1,200 vectorized citations. Of 360,000 candidate conflict pairs, 128 were returned with the omitted count. A topic collision requires human review. |
| PhysIR | Revision B superseded A. A 950 mV difference exceeded the new 0.9 V limit by 50 mV. A later 900 mV reading met it exactly. Cycles, ambiguity and mismatched units remained unresolved. |


## Persistent Swarm
Use /persistent-swarm start "science ring 3/2 3/4" --id chain1 for checkpointed work. The first run paused at the 8 GiB disk reserve. After space recovered, the local and extracted backends completed the chain. A separate two-step campaign also resumed successfully.

A separate inquiry used a simulated provider. One failed proposal could not trigger a call. After 32 distinct failures, the approved prompt produced one simulated submission. A repeat reused the reply. A proposal must still pass the local scientific checks.


## Remaining work
Live IJ fusion passed two polarity tests. Arbitrary six-guild campaigns, provider billing and a new signed distribution remain unqualified. See Architecture.md and Science.md for inputs, limits and reproducible commands.


# A campaign that survived a restart
The extracted Mac backend ran two scientific models in sequence. Both passed local replay. Each result applies to the submitted equations and assumptions.


## What the campaign did
The first step checked a nonlinear chain with coefficients 3/2 and 3/4. Decide compared two alternatives. The lower-cost alternative violated its limit. MathIR checked the other alternative’s polynomial bound (x − y)² ≥ 0.

After a clean pause, a new daemon instance read the checkpoint and ran the second step, a quartic oscillator. The two-entry signature chain validated. Lean 4.33.1 checked the generated integer identities for bond power and the derivative of the proposed integral. It rejected an incorrect chain coefficient in a separate test.

The proofs cover those algebraic identities. Translating a physical system into those equations, choosing the policy costs and bounding simulator error require separate evidence.


## Further checks in the extracted backend
| Operation | Result and limit |
|---|---|
| Risk | 50 worst-case policies agreed with a grid reference. A separate test covered average loss in the upper tail. |
| Crystals | 530 settings across 230 space groups matched numerical application of the same symmetry database. Four special sites also passed. |
| Wave reversal | The bare adjoint missed all 45 initial states. Retained corrections recovered all 45 and rejected 45 corruptions. Budget four additional bytes per site plus hashes and serialization. |


## Reproduce the checks
From the qualification folder run bash verify_restored.sh and bash resumed.sh. The archive-qa folder contains separate logs and both step receipts. The tests used local Lean and no live AI requests.


# Release decision remains on hold
The Mac candidate passed the scoped tests. Historical failures and unverified distribution paths still prevent unrestricted release.


## Independent comparisons
| Test | Outcome |
|---|---|
| Z3 4.15.4 | All 600 rational systems agreed. Independent fraction arithmetic checked 245 solutions and 355 contradiction witnesses. |
| ContractNLI | With training-only sparse weights, Decide retrieved evidence first on 1,066 of 1,188 queries and within three on 1,153. BM25 achieved 610 and 872 respectively. |
| Test scope | 123 contracts with 2,091 queries. The retrieval check excluded 903 without annotated evidence. It did not test three-way legal inference. |

Data from Koreeda and Manning, ContractNLI (2021), CC BY 4.0, stanfordnlp.github.io/contract-nli/. Production.md gives the custom overlap metric, baseline and development results.


## Live model and desktop
The desktop showed a checked ring identity and a UAE DOCX review labelled as an estimate. In a separate live trial Qwen suggested [1, 0]. Exact checks rejected it. The numerical fit recovered [3/2, 3/4] and passed replay in the final archive. The visible tests preceded this last change.


## Distribution
The existing notarized app passed verification. The installer image itself lacks a usable signature. The 76 desktop platform tests passed. A disposable backend replacement and rollback preserved test settings and sessions. The production updater, final desktop journey and cross-platform release still require acceptance.

The full Emmy run reported 28,283 passes and 621 failures. See release-126/Results.md for reruns and open blockers. The existing release has not changed.


# Evidence behind the repairs
The local Mac candidate retains the wave engine, decision heads, formal checks and Swarm. It shares the existing qwen36_v12_winner_crystal service.


## Geometry
The native kernel computes net power from saturated coordinates. Every tick checks the stored energy and damping counters. Switching laws compares the actual state when present. Without a state the energy change remains unknown. These checks establish a discrete ledger, not physical validity.

All five coupled wave examples now recover exactly using retained corrections. The other 29 historical misses concern four requests without cold proof, five empty seams, five incomplete vacancy systems, five missing dynamics, five incomplete paths and five missing scene inputs.


## Decide
The ContractNLI test set contains one exact normalized document duplicate from training. After excluding every query with a matching training evidence span, Decide found 956 of 985 within three and BM25 found 717. The hypotheses recur across documents. This is domain-specific retrieval.

Expected value of sample information uses exact per-world probabilities, costs and losses. Replay requires the original structural model. The Causa Lean kernel checks graph and expression structure. It cannot certify a counterfactual from document scores.


## Scientific scope
Twelve coupled polynomial Hamiltonian models passed separate symbolic differentiation and replay. Twelve perturbed candidates failed. Independent frontier research, live external Swarm, final desktop acceptance and versioned installation remain open.
