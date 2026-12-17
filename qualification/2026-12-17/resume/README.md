# Scientific review packet • 17 December 2026

**Independent review is pending.** This packet separates catalogue arithmetic, solver execution and experimental comparison. It contains no model weights, customer documents, identities or API credentials. The release remains on hold.

## Reproduction

The standalone ZIP includes the raw reference files. Extract it and run `python3 review.py` from the extracted folder using Python 3.10 or later. The standard library is sufficient. Run `shasum -a 256 -c SHA256SUMS` to check the packet contents. A checksum checks integrity relative to this packet. It does not authenticate the publisher.

For the repository copy, place the original responses in an `inputs` subdirectory first. A refreshed catalogue may have a different hash. Retain both versions and record the reason for any discrepancy before comparing them.

- [JPL Earth–Moon L1 northern family](https://ssd-api.jpl.nasa.gov/periodic_orbits.api?sys=earth-moon&family=halo&libr=1&branch=N) goes in `L1N.json`.
- [JPL Earth–Moon L2 southern family](https://ssd-api.jpl.nasa.gov/periodic_orbits.api?sys=earth-moon&family=halo&libr=2&branch=S) goes in `L2S.json`.
- [NASA Glenn Test 2308](https://www.grc.nasa.gov/www/wind/valid/m6wing/m6wing.html) supplies `ONERAb114.tec`. The PhysIR checkout also contains this file in `qualification-input/r9-onera`.

The replay recomputes the Jacobi constant using 48-digit decimal arithmetic for all 7,266 records. It binds each reported pressure to a raw observation by span, side and chord position. It recomputes the full pressure RMSE and the RMS difference between the seven station minima divided by the mean absolute measured minimum, plus 0.002. A result equal to 0.045 fails the strict test. Successful replay only establishes reproducibility of these calculations. Check each `under_limit` field separately.

## Questions for independent reviewers

1. **Celestial mechanics.** Derive the invariant in rotating nondimensional coordinates and check the mass ratio, coordinate origins and velocity convention. Reintegrate the nine trajectories per family listed in the original result files with a separate solver. Check return distance below 10⁻⁶ and maximum drift below 10⁻⁸. Challenge the lifted polynomial identity away from the two physical reciprocal-distance constraints. Identify any assumptions needed when returning to physical coordinates.
2. **Aerodynamics.** Check section geometry, experimental registration, wall and tip treatment, shock position and suction peaks at each of the seven stations. Inspect the pressure change over the last tenth of the iteration history. Reproduce with a separate flow solver and systematically refined grids. Report convergence of the traces independently from agreement with the measured minima. No approved lift or drag references are included.
3. **Measurement.** Audit the six alternating trials in `paired.json`. Their machine-wide counter deltas include other processes. The root table omits table construction. Both root methods replay witnesses. Retrieval compares the same questions, with different amounts of work. A benchmark-wide multiplier cannot be inferred from these measurements.

Report the reviewer, qualifications, independence, date, revisions, input hashes, software, hardware, alternate method, discrepancies and per-claim verdict. Record unresolved questions and any proposed corrections separately. No general frontier-science, energy-efficiency or engineering certification follows from these tests.

## Implementation provenance

`sources.json` records the source commits used for the offline build. The earlier 75,098-cell diagnostic in `refined.json` used the preceding flow kernel at EnergyIR bcced46e9 and PhysIR 4706fb0a, h = 0.045 m, nose spacing 0.006 m, 4,800 steps, CFL 0.60 and no adaptive cycles. It is excluded from the matched grid sequence.

With the staged scientific environment, reproduce the three-grid sequence from PhysIR using the following command.

```sh
python scripts/check_onera_convergence.py output --sizes .105 .08 .06 --nose-fraction .16666666666666666 --steps 2400 --cfl .42
```

For the original Emmy discovery and numerical integrations use the staged backend interpreter with Lean available. Run from the Emmy checkout, pointing the input paths to the extracted packet.

```sh
python -I -B scripts/check_jpl_halo.py inputs/L1N.json results-n --family L1N
python -I -B scripts/check_jpl_halo.py inputs/L2S.json results-s --family L2S
```

## Pressure plots and separate domain check

Open `pressure.html` locally and select the series you want to compare. The curves use the same chord and span coordinates on each surface. Hover over a measured tap to see its coordinates. Run `python3 pressure_charts.py` to regenerate the plots.

The separate extended run uses Emmy's 3D unstructured tool with the ONERA M6 case, wing spacing 0.06 m, leading-edge spacing 0.01 m, zero adaptive cycles, 5,000 steps and CFL 0.80. The domain sensitivity run uses the same settings, with the outer box extended to x from −6 to 8 m, y from 0 to 7 m and z from −6 to 6 m. The far-field spacing changes from 0.62 to 2 m. Its mesh is regenerated, so the difference includes meshing effects. Reproduce the latter with the staged scientific environment by running `python -I -B farfield.py` in a fresh directory containing a copy of that script.

The pressure replay also compares three runs in the enlarged domain. PhysIR commit 32d31bfa adds the corresponding CLI option and a real mesh test. It leaves the runtime library unchanged. Use the following command from that checkout with the staged interpreter.

```sh
python -I -B scripts/check_onera_convergence.py wide-output --wide --sizes .105 .08 .06 --nose-fraction .16666666666666666 --steps 5000 --cfl .80 --max-cells 70000
```

The original fine case specified 0.01 m directly. Multiplying h by the floating-point approximation to one sixth may differ in the last bit. Remeshing can change the cell layout. Check actual coordinates, cell counts, solver hashes, residuals and CFL histories before comparing runs.
