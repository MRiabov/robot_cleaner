# M9 LOAD-1B Controller-Backed Residential Smoke

Status: `[-]` In progress

## Observable Outcome

`LOAD-1B` transfers the already-built `LOAD-1A` residential assembly into the
accepted Genesis runtime adapter without a second `genesis.init()`, scene, or
build. The development smoke then requires an O5-compatible stationary reset
before attempting bounded M3 drive, stop, and mast commands against measured
Genesis state.

The transfer and controller plumbing are implemented. The corrected seed-0
O1--O6 development source now passes stationary reset and the bounded
drive/stop/mast smoke. `LOAD-1` remains in progress until every independently
accepted compatible M8 source passes the same contract.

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

## Corrected M8/M3 Handoff

M8 now supplies a seeded property-relative spawn, four wheel gaps at or below
`0.01 m`, and the complete M3 travel state. The loader registers that admitted
state as reset truth and performs no relocation or actuator overwrite. The
corrected source passes terrain-only, the exact O5 neighbourhood, and the full
514-member aggregate stationary checks at the same `0.000896 m/s` planar and
`0.028839 rad/s` angular speeds, without removing colliders or changing
thresholds. All 11 qualification-neighbourhood members are present in the
admitted aggregate.

The bounded smoke passes with `0.035326 m` measured drive displacement,
`0.000977 m/s` stopped planar speed, mast targets `0.08 rad` yaw,
`0.08 rad` elevation and `0.05 m` extension, and no faults.

## Integrated O1--O9 Developer Control

`just control-m8-final-scene` fetches the same locked PBR, O7, and O8 inputs as
the integrated final renderer, exports the same O9-composed stage, and opens a
viewer around the corrected qualified robot spawn. Static collidable semantics
retain one invisible rigid aggregate with independently addressable members;
collision-disabled kinematic visual twins retain final-render UV/material and
imported-mesh appearance. Native terrain and the articulated robot are rigid.
The prebuilt scene is transferred without a second initialization, scene, or
build, then the established runtime-authorized WASD and mast loop captures
press/release events from the focused Genesis window through a live viewer
binding. The integration registers Genesis-native keybindings after scene build,
using `HOLD` for continuous drive and mast inputs and `RELEASE` to stop them.
Genesis's native help overlay remains enabled, so `H` shows or hides the live
robot key map; conflicting default Genesis shortcuts remain disabled.
Because Genesis emits `HOLD` on every simulation step, the controller coalesces
repeated callbacks that do not change the held-key set. This preserves a genuine
press/release tap without turning every held frame into another physics-command
transition. Before enabling that manual authority, the developer
command may advance at most five additional seconds of simulation in one-second
increments. It does not assign pose or velocity, and fails closed unless the
measured planar and angular speeds reach the existing `0.02 m/s` and
`0.05 rad/s` reset limits.

For a non-interactive physical diagnostic, run:

```bash
just render-dispatch render-m8-final-runtime-smoke \
  artifacts/milestone-8/final-runtime-control
```

The ignored `headless-smoke.json` records the qualified spawn, semantic role
counts, measured displacement, measured stop, and observations. It does not
evaluate human interaction, route execution, cleaning contact, policy behavior,
M8 acceptance, or M9 acceptance. The current `QUICK_PIPELINE_REVIEW` O8 lock
may contain development-only gap fixtures, so this command is a developer
integration surface rather than accepted-source evidence.

The companion `render-m8-final-runtime-viewer-smoke` recipe opens the same
scene under a virtual display, registers the complete manual viewer key set,
advances one simulation step, and closes cleanly. Its report proves viewer and
keybinding startup only; the product owner still owns interactive/visual
acceptance through `just control-m8-final-scene`.

The ignored `logs/m8-final-runtime-control.jsonl` also records the interactive
input boundary at debug level. Native Genesis keybind setup emits
`simulation.manual_viewer_keybinds_registered` with
`implementation=native_keybinds`; continuous drive/mast keys use Genesis's
simulation-step `HOLD` action and all held controls have a `RELEASE` action.
Each delivered hold/release or edge-triggered press/release emits
`simulation.manual_viewer_input_received`; consumed batches emit
`simulation.manual_input_applied` with the resulting bounded targets; and
`simulation.manual_viewer_input_closed` records whether any viewer event was
received. Registration failures retain their exception type and message. This
distinguishes live viewer delivery failures from runtime or actuator failures
without treating debug telemetry as acceptance evidence.

The bounded keyboard-evidence recipe drives that same interface through the OS,
not through a direct controller call. Under an isolated X display it focuses the
actual Genesis viewer, injects XTest `W` down/up events, requires at least
`0.10 m` of measured planar displacement, then injects `Q` and records the
before, moving, and stopped frames plus a contact sheet and hashed JSON report:

```bash
just render-dispatch render-m8-final-runtime-keyboard-evidence \
  artifacts/milestone-8/final-runtime-keyboard-evidence \
  '811 dublin-street-close 3 artifacts/milestone-8/final-runtime-keyboard-evidence' \
  local 1
```

The seed-811 run received 83 native `W` HOLD callbacks and one `W` RELEASE,
coalesced the repeated held state, and measured `0.102956 m` between the initial
and moving observations. Its result is developer evidence that Genesis-window
keyboard delivery reaches the runtime-authorized controller and moves the
integrated robot; it is not M8 acceptance, M9 qualification, route execution,
cleaning contact, or policy evidence.

The seed-811 `dublin-street-close` grade-3 integrated diagnostic materialized
509 rigid and 1,645 kinematic semantics. It reached the stationary gate after
500 additional steps (`0.018303 m/s` planar and `0.031627 rad/s` angular),
drove `0.052538 m`, and stopped at `0.004075 m/s` after 200 stop-settling
steps. The dispatched run completed in 228.03 seconds. These are developer
integration measurements only: the quick-review O8 source is not accepted M8
evidence, and this result does not close `LOAD-1B` or qualify M9.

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
uv run --locked pytest -n 0 -q tests/genesis/environment/test_residential_load_contract.py
just check-genesis-lifecycle
just smoke-m9-residential-runtime
just render-dispatch render-m8-final-runtime-smoke \
  artifacts/milestone-8/final-runtime-control
just render-dispatch render-m8-final-runtime-viewer-smoke \
  artifacts/milestone-8/final-runtime-control
just render-dispatch render-m8-final-runtime-keyboard-evidence \
  artifacts/milestone-8/final-runtime-keyboard-evidence \
  '811 dublin-street-close 3 artifacts/milestone-8/final-runtime-keyboard-evidence' \
  local 1
```

The ignored JSON report preserves the exact source and runtime identities and
the measured controller observations.

## Completion Checklist

- [x] Prebuilt scene ownership transfer is implemented.
- [x] No second backend initialization, scene, or build is permitted.
- [x] Reset failure is measured and reported fail-closed.
- [x] O5 rigid options and terrain SDF resolution are matched.
- [x] Warm and cold construction budgets are distinguished.
- [x] Exact seed-0 full-scene reset meets O5 stationary thresholds.
- [x] Bounded drive, measured stop, and mast smoke pass in the exact scene.
- [ ] Every accepted compatible M8 bundle passes the same contract.
