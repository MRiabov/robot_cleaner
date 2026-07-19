# M9 LOAD-1B Controller-Backed Residential Smoke

Status: `[-]` In progress

## Observable Outcome

`LOAD-1B` transfers the already-built `LOAD-1A` residential assembly into the
accepted Genesis runtime adapter without a second `genesis.init()`, scene, or
build. The development smoke then requires an O5-compatible stationary reset
before attempting bounded M3 drive, stop, and mast commands against measured
Genesis state.

The transfer and controller plumbing are implemented. The exact seed-0 O1--O6
development scene currently fails the stationary-reset prerequisite, so the
smoke stops before commanding motion and `LOAD-1` remains in progress.

## Scope And Dependencies

- Depends on the active `ENVF-1` and `LOAD-1A` residential-source branches.
- Reuses the accepted M3 runtime mechanism controllers; it does not introduce
  another controller path or directly assign motion state.
- Uses the exact O1 runtime terrain, terrain-aligned spawn, complete static
  collider set, and robot initial state carried by the admitted bundle.
- Does not claim route execution, cleaning contact, observations, policy
  behavior, M8 acceptance, or M9 acceptance.

## Implemented Contract

- A `GenesisPrebuiltAssembly` transfers one built scene, terrain, and robot to
  `GenesisEnvironment` with matching timestep and solver-substep identity.
- A mismatch fails before ownership is transferred; initialization failure
  destroys the source scene.
- Runtime reset settles for the accepted 1.5 seconds before episode time and
  the smoke fails closed above 0.02 m/s planar or 0.05 rad/s angular speed.
- Only after that reset gate may the smoke issue a 0.08 m/s drive request,
  require measured displacement, command zero velocity, require a measured
  stop, and exercise bounded mast yaw, elevation, and extension targets.
- Pass and reset-failure reports retain the artifact-bundle and runtime-mapping
  digests. A reset failure explicitly records that drive and mast were not
  evaluated.

## Qualification-Parity Correction

The first controller runs exposed two loader differences from the accepted O5
rigid-reset evaluator. `LOAD-1B` now uses the same explicit rigid configuration
(`implicitfast`, collision enabled, self-collision disabled) and the same 16³
terrain SDF resolution. These changes did not remove the exact seed-0 failure,
which rules out those configuration mismatches as the remaining cause.

The artifact closure is empty, and no O7/O8 mesh asset was resolved or loaded.
The present evidence therefore does not support attributing the reset failure
to accidentally loading new mesh assets.

## Current Failure And Routing

The current source first exposed an earlier loader defect: fixed-link merging
reduced every authored static member to one combined scene-scale geometry and
one 16-cubed SDF, so the per-root locator count failed before reset. `LOAD-1A`
now retains one fixed member link and independently sampled geometry per root
inside the same aggregate entity. The corrected seed-0 run validates all 493
members and then measures `0.859839351 m/s` planar speed after the 1.5-second
reset settle, against the `0.02 m/s` maximum. The earlier
`0.204673161 m/s` run used the invalid collapsed representation and is not
current reset evidence. O5 qualifies only its bounded reset neighbourhood,
while this run materializes the complete O1--O6 collision set.

The earliest open question is full-scene collision/reset compatibility between
the unaccepted M8 source and the M3 runtime. The next remediation must ablate
the complete static aggregate against the O5 neighbourhood and identify the
first participating collider or loader/materialization disagreement. It must
not relocate the spawn, drop failed colliders, inject direct state, or loosen
the reset threshold.

## Performance Boundary

The 180-second atlas construction deadline is a warm/cache-available deadline,
not a cold-cache deadline. `LOAD-1A` measured 51.35--75.19 seconds with reusable
Genesis preprocessing and 205.08 seconds in a deliberately isolated cold
cache. The latest qualification-parity smoke remained in the warm range. Cold
performance is diagnostic evidence and is not judged against the 180-second
warm deadline.

## Verification

```bash
just check
uv run --locked pytest -n 0 -q tests/genesis/test_m9_residential_load_contract.py
just check-genesis-lifecycle
just smoke-m9-residential-runtime
```

The smoke command is expected to remain non-zero until the named reset
remediation passes. Its ignored JSON report preserves the exact failure rather
than presenting the subsequent controller checks as evaluated.

## Completion Checklist

- [x] Prebuilt scene ownership transfer is implemented.
- [x] No second backend initialization, scene, or build is permitted.
- [x] Reset failure is measured and reported fail-closed.
- [x] O5 rigid options and terrain SDF resolution are matched.
- [x] Warm and cold construction budgets are distinguished.
- [ ] Exact seed-0 full-scene reset meets O5 stationary thresholds.
- [ ] Bounded drive, measured stop, and mast smoke pass in the exact scene.
- [ ] Every accepted compatible M8 bundle passes the same contract.
