# M9 Policy-Ready Simulation And Data Handoff Delivery Tracker

Status: Integration in progress; every M9 batch is `[-]`; no M9 batch is
accepted Owner: Maksym Riabov Scope owner:
[Milestone 9 in the software implementation plan](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff)
Audited code revision: `8028f85`

## Outcome

M9 turns accepted M8 residential environments and the accepted articulated M3
robot into policy-ready, simulator-neutral data sources. It owns immutable
environment admission, exact Genesis materialization, synchronized
policy-visible observations, physically separated training/evaluator truth,
append-only raw episode traces, population reservations, and the common data-
adequacy audit required before M10 and later model work consume those sources.

M9 produces data sources. It does not produce model-ready datasets,
trajectories, trained models, learned policies, or autonomous-policy
qualification. Passing schemas, fixtures, deterministic replay, unit tests, or
visual-only renders cannot accept M9 by themselves.

This document owns M9 delivery order, detailed current state, blocker routing,
and acceptance evidence. The broader [robotic policy execution
tracker](./robotic-policy-execution-tracker.md) remains authoritative for the
M9--M22 dependency route, later milestone state, remediation routing, and the
paper-capability closure ledger.

## Status Convention

Status is tri-state:

- `[x]` means the complete batch has passed its acceptance evidence against
  every accepted compatible source and has received independent acceptance.
- `[-]` means work in progress: at least roughly half of the implementation
  exists, but required integration, evidence, verification, or acceptance is
  still open.
- `[ ]` means less than half implemented or not started.

A `[-]` marker is progress visibility only. It does not satisfy a dependency
or acceptance gate. Implementing agents do not promote their own batches to
`[x]`; acceptance follows merged implementation and an independent evidence
review.

## Non-Negotiable Boundaries

1. Environment bundles are verified before Genesis initialization. No loader
   may silently re-export, repair, relocate, or select a fallback spawn.
2. Policy/runtime code does not import Genesis or `pxr`; Genesis implements the
   simulator-neutral environment and observation contracts.
3. The requested/default qualified spawn and complete initial robot state come
   from the exact admitted M8 source. Policy-visible records never expose the
   exact simulator spawn transform or qualification oracle.
4. Policy-visible observations, training-only truth, evaluator-only truth, and
   raw traces remain distinct data views with explicit authorized joins.
5. Missing, occluded, unsupported, stale, unavailable, and failed channels are
   represented distinctly. They are never repaired with hidden simulator
   truth.
6. Motion evidence uses bounded accepted M3 controllers and measured Genesis
   state. Direct free-base writes, direct mast endpoint assignment, or fake
   state cannot satisfy `LOAD-1`, `TRACE-1`, or M9 acceptance.
7. Every completion-eligible failed, timed-out, provider-failed, or safe-
   incomplete episode remains in its declared denominator. M9 never filters or
   relabels source failures to help a later model gate pass.
8. M8 or M3 defects discovered by M9 route to the earliest owning source. M9
   consumers do not work around inadequate geometry, calibration, dynamics,
   truth, or motion evidence.

## Delivery Map

| Order | Batch | Delivered development boundary | Required closure | Status |
| --- | --- | --- | --- | --- |
| 1 | `ENVF-1` | Immutable request/configuration identities; neutral manifest, OpenUSD stage, canonical inventory, sidecar, asset closure and resolver-context admission; exact O1--O6 development registration and manifest-owned spawn verification | Register and admit every exact accepted M8 bundle, including accepted O7--O9 referenced assets and qualified/default spawn sources | `[-]` |
| 2 | `LOAD-1` | Exact stage, native terrain, static aggregate, articulated robot and initial-state assembly; semantic/prim/runtime mapping; prebuilt scene transfer to accepted controllers; visual-only canonical preview; developer O1--O9 viewer reusing accepted manual controls | Pass stationary reset, bounded drive/stop/mast smoke, and mapping/runtime-kind checks for every accepted compatible M8 bundle | `[-]` |
| 3 | `OBS-1` | Versioned policy-safe observation contracts and binding of admitted source, mapping, time, localization estimate and measured robot state; complete four-role robot-mounted development rig; synchronized RGB/depth capture plus physically separate semantic/normal training truth; instantiated optical extrinsics and stable semantic normalization; exact-identity sensor-frame binding with distinct missing/occluded/unsupported/stale/failed states | Repair the rear-camera visibility defect, emit frames from the measured Genesis runtime path, preserve policy-visible abnormal-soiling appearance in RGB with aligned supported channels but without privileged severity/treatment labels, and pass every accepted scene | `[-]` |
| 4 | `TRUTH-1` | Independent evaluator binding for exact source, scene, spawn, task reference and canonical denominator; verified training-only `T_site_sensor` and semantic-raster binding; policy serialization excludes truth; physically separate typed stores with privileged exact-key joins | Repeat on rear-camera-remediated measured frames; add pane-linked soiling class, severity, pane-local boxes and expected reclean/extra-scrub intent; add richer accepted outcomes where needed; populate authorized joins and cover dynamic/accepted scenes | `[-]` |
| 5 | `TRACE-1` | Append-only aligned observation, command/result, identity and evaluator-reference contracts with deterministic replay and mixed-identity rejection; physically separate locked hash-chained JSONL storage | Record representative motion-qualified Genesis episodes, including abnormal-soiling evidence, bounded reclean proposals, deterministic acceptance/rejection/execution results, dynamic events, failures and safe-incomplete outcomes, through the separated stores for every accepted scene family | `[-]` |
| 6 | `POP-1` | Fixture population catalog, split isolation, duplicate checks, sealed outcomes and reservation contracts | Populate the accepted M8 synthesis/development/validation/future-qualification/challenge reservations with required sizes, strata, abnormal-soiling severity/treatment coverage, clean controls, near-duplicate audits and measured throughput | `[-]` |
| 7 | `DQA-9` | Executable common-source audit for DQA-10 through DQA-22 with maturity, capability, unit, stratum, split, sealing and earliest-owner failure routing | Audit accepted real sources, reservations and measured traces, including materially visible soiling variation, label separation and downstream derivability; every mapped source must reach accepted maturity with no unresolved required capability | `[-]` |

The order is dependency order, not a prohibition on bounded parallel work.
Contracts and fixture foundations may progress early, but real-source closure
must follow the table and invalidate downstream evidence when an upstream
revision changes.

## Current Integrated Source

The active development source is the exact seed-0 O1--O6 residential bundle
rebased onto the M8 integration merged through PR #164. It is useful for
development and defect discovery but is not an accepted M8 corpus and cannot
close any every-accepted-scene requirement.

The separate `m8-final-o1-o9-manual-runtime-v1` developer command exercises
the current integrated final-render source rather than changing that admitted
O1--O6 bundle. It keeps an invisible rigid static aggregate for collision,
adds collision-disabled kinematic visual twins for the final materials and
imported assets, inserts the qualified articulated robot before the sole build,
and transfers the viewer-owning scene into the existing runtime-authorized
WASD/mast console, whose live post-build viewer plugin captures focused-window
press/release events ahead of Genesis's window-level dispatcher. Its headless
smoke records reset, bounded drive, and measured stop only. Neither the
interactive command nor its smoke admits a source,
closes every-source `LOAD-1`, or upgrades the quick-review O8 lock to accepted
M8 evidence.

Current source evidence:

- immutable registration validates the neutral manifest, exact OpenUSD stage,
  sidecar, asset closure, revisions, and manifest-owned default qualified
  spawn before backend initialization;
- the latest rigid rerun uses one static aggregate entity without semantic
  member links or per-root Genesis locators; the accepted sidecar owns semantic
  identity and all static roots map to the shared collision body;
- the visual-only preview binds 496 semantics over 494 environment
  `KinematicEntity` objects, one kinematic robot, zero rigid entities, and no
  collision; preview revision `m9-residential-admitted-preview-v6` uses the O6
  terrain-owned surface set and paints path/drive/lawn materials onto the one
  native terrain instead of materializing duplicate slabs;
- camera revision `m9-residential-canonical-cameras-v4` has five inspected
  canonical views covering the lot, street approach, façade, resolved spawn,
  and backyard; the resolved-spawn camera uses an elevated frontage-side
  oblique so the wall cannot hide the chassis and a deeper spawn cannot put the
  camera inside the façade; and
- the latest visual-only run measured 1.95 seconds for `Scene.build()`, 1.30
  seconds for all views, and 94.08 seconds total including initialization and
  materialization.

`OBS-1` now also has robot-mounted development rig revision
`m9-sensor-rig-development-v1`. It binds the `front_drive`, `rear_drive`,
`elevated_context`, and `cleaning_head` optical frames to instantiated M3 robot
links and captures all four roles at one visual-only simulation step. RGB and
depth are stored as policy payload candidates; exact Genesis semantic and
normal rasters are stored only beneath `training-truth`. The inspected seed-0
run built in 1.98 seconds and completed in 85.27 seconds. Front, elevated, and
cleaning-head views were unobstructed after placing each optical origin at the
modeled lens face. The rear view contained only `site.driveway.crossing`, so it
fails the intended supervised-reversing visibility requirement and routes back
to the M3 camera-mount geometry/calibration owner. The run remains visual-only:
it emits no `PolicyObservation` and evaluates no measured robot state,
collision, support, contact, dynamics, navigation, or policy behavior.

The controller/runtime and camera paths now share a sequence-recorder entry
point. `just render-dispatch render-m9-controller-sensor-sequence ...` adds the
four versioned cameras before the rigid admitted scene is built, attaches them
to instantiated robot links, and records an initial frame followed by bounded
drive, stop, and mast actions. Every frame stores calibrated RGB/depth beneath
the policy path, semantic/normal beneath `training-truth`, exact measured
`SimulationObservation`, faults, and the serialized command/result pair at one
strictly increasing simulator sequence/time. The recorder applies the existing
stationary-reset thresholds before writing an episode, so any `LOAD-1B` reset
regression blocks the command rather than producing mislabeled measured
evidence. It emits no `PolicyObservation`, evaluator truth, task outcome, or
accepted population and therefore does not close `OBS-1`, `TRUTH-1`, `TRACE-1`,
or `DQA-9` by itself.

That preview establishes geometry, transforms, scale, materials, visibility,
composition, spawn placement, and camera framing only. Collision, contact,
support, reset stability, dynamics, navigation, sensor observations, and
policy behavior are `NOT_EVALUATED`.

## Blocker And Closure Ledger

| Priority | Owner | Blocking evidence | Required remediation | Invalidates |
| --- | --- | --- | --- | --- |
| Closed | M8/M3 complete reset-state contract | Access v5 samples a reproducible property-relative front spawn, records four wheel gaps at or below `0.01 m`, and declares the complete M3 travel state with `mast.elevation=0.26 rad`. O5 rigid qualification passes three exact resets. M9 registers that admitted state as reset truth without relocation or overwrite; terrain, neighbourhood and full-aggregate checks pass, followed by the bounded controller smoke. | Preserve this contract while independently accepting the remaining M8 source population. Do not move the repair into M9 or weaken the thresholds. | Development `LOAD-1B` unblocked; final every-source acceptance remains open |
| 2 | M8 accepted-source program | O1--O6 development input is not the final accepted O1--O9, 1,000-environment corpus | Complete and independently accept the M8 object batches, populations, qualified spawns, task truth and `M8-FINAL` | Every M9 batch's final acceptance |
| 3 | M3 camera mount / `OBS-1` | The complete development rig captures synchronized channels and calibrated instantiated extrinsics, but the inspected rear view sees only the driveway surface; exact-identity channel-state binding now exists, while measured Genesis capture emission and accepted-source coverage remain open | Raise or reorient the rear physical camera frame through the M3 robot-description owner, then recapture through the measured runtime path and repeat across every accepted source | `OBS-1`, `TRUTH-1`, `TRACE-1`, `POP-1`, `DQA-9` |
| 4 | `TRUTH-1` / `TRACE-1` population | Four physically separate typed stores, privileged exact-key joins, and locked hash-chained replay now exist, but no representative measured episode populates all required available views | After `LOAD-1B`, record and replay policy, training, evaluator and trace records without policy access to exact pose, labels, task oracle, outcomes or sealed denominators | Dataset derivation and `DQA-9` |
| 5 | `POP-1` / `DQA-9` | Fixture catalogs and an `IMPLEMENTED_UNACCEPTED` generator cannot establish adequate accepted supply | Materialize real reservations/traces, audit exact units/strata/splits/sealing/throughput, and route every gap to its earliest owner | M10 and every later consumer-specific DQA gate |

The earlier `0.204673161 m/s` result used an invalid merged-link aggregate that
Genesis reduced to one scene-scale collision geometry; it is retained as defect
history, not current reset evidence. A deterministic diagnostic loader now
selects terrain-only, the O5 reset neighbourhood, an ordered additional-collider
prefix, or the full static set without changing source order. Prior terrain-only
and two-member-neighbourhood runs reproduced motion, and the prior O5
zero-actuator qualifier passed only its stationary gate while failing route and
M3 mobility-pose compatibility. Those results are defect history, not current
qualification evidence. The corrected source now measures `0.000896 m/s`
planar and `0.028839 rad/s` angular in terrain-only, the exact 11-member O5
neighbourhood, and the full 514-member aggregate; all are below the unchanged
limits. No qualification-neighbourhood member is missing from the admitted
aggregate. The
reset blocker was not attributed to accidentally loaded O7/O8 meshes: the
failing bundle's admitted closure was empty. The 180-second atlas construction
deadline is for warm/cache-available construction, not an isolated cold cache.
Prior source runs measured 51.35--75.19 seconds warm and 205.08 seconds in a
deliberately isolated cold cache.

## Evidence Ledger

| Batch | Foundation evidence | Active real-source evidence | Claim boundary |
| --- | --- | --- | --- |
| `ENVF-1` | PRs #63, #68 and #135; [artifact-admission task](./m9-envf-1.md) | [Residential source admission](./m9-envf1-residential-source.md) | Artifact, revision and spawn admission only |
| `LOAD-1` | PRs #94 and #136; [fixture runtime mapping](./m9-load-1-runtime-mapping.md) | [Residential materialization](./m9-load1-residential-materialization.md), [controller smoke and integrated manual viewer](./m9-load1b-controller-smoke.md), and [visual preview](./m9-residential-visual-preview.md) | Assembly/mapping, developer interaction, and visual review do not complete every-source acceptance |
| `OBS-1` | PR #95 | [Residential runtime and robot-mounted capture binding](./m9-obs1-residential-binding.md) | Complete development rig/capture and exact-identity failure-state binding exist; rear visibility, measured Genesis frame emission, and accepted-source closure remain open |
| `TRUTH-1` | PR #96 plus PR #174 | [Residential policy/training/evaluator binding](./m9-truth1-residential-binding.md) and [separated episode storage](./m9-separated-episode-storage.md) | Verified development training transform/label binding, evaluator join, leakage prevention and typed physical separation; measured population and accepted-source closure remain open |
| `TRACE-1` | PR #97 | [Residential trace binding](./m9-trace1-residential-binding.md) and [separated episode storage](./m9-separated-episode-storage.md) | Raw contract and physically separate append/replay; representative measured episodes remain open |
| `POP-1` | PR #98 | No accepted real population materialization yet | Fixture catalog and reservation mechanics only |
| `DQA-9` | PRs #99 and #137 | [Downstream source-coverage audit](./m9-dqa9-consumer-source-coverage.md) | Detects insufficiency; does not prove accepted supply exists |

The dated [M9 execution boundary](./m9-execution-boundary-2026-07-14.md)
authorized fixture-backed development before M8 completion. It did not accept
M9 or authorize oracle leakage, invented source data, narrowed denominators, or
workarounds for upstream defects.

## Next Execution Order

1. Independently review the corrected M8 spawn evidence and carry the same
   seeded sampling/reset-state contract across every accepted compatible M8
   source; do not mark `LOAD-1` complete from the development source alone.
2. Preserve terrain/neighbourhood/full reset diagnostics and the bounded
   controller smoke as regressions for each admitted source.
3. Route the rear-camera visibility failure to the M3 mount owner, then run the
   controller sensor-sequence command over the repaired admitted source and
   bind supported channels to policy observations with explicit
   unsupported/missing states.
4. Populate the separated policy/training/evaluator/trace stores from a
   representative measured episode containing commands, results, faults,
   observations, dynamic events, evaluator truth, and safe
   failure/incomplete outcomes.
5. Replay the episode and derive policy/training/evaluator joins without
   exposing privileged data to the policy view.
6. Materialize real population reservations and run `DQA-9`; repair each
   failure at its earliest M8 or M9 owner.
7. Repeat admission, loading, observation, truth, trace, population and audit
   evidence over every accepted compatible M8 bundle and the final corpus.
8. Request independent M9 acceptance only after all acceptance checks below
   pass on one coherent revision set.

Bounded `POP-1` catalog work and storage design may proceed while reset
remediation runs, but neither may manufacture missing images, trajectories,
labels, outcomes, or maturity claims.

## Acceptance Gate

M9 is accepted only when all of the following hold:

- [ ] Every registered accepted M8 scene loads through the neutral factory
  without policy/runtime Genesis imports.
- [ ] Equivalent requests and commands reproduce observation, event, outcome,
  and raw-trace digests within recorded Genesis numeric/image tolerances.
- [ ] Every accepted scene resets at its requested/default qualified spawn with
  reproducible complete initial state; invalid IDs, revision mismatches,
  support failures, and clearance failures reject without relocation.
- [ ] Neutral manifest, stage inventory, sidecar, asset closure, terrain,
  robot, and Genesis compatibility are verified before reset; stale mappings
  fail rather than being repaired later.
- [ ] Calibration, frames, timestamps, semantic identity, sensor extrinsics,
  and environment revisions remain consistent across views and episode steps.
- [ ] Policy-visible records cannot serialize exact simulator pose, spawn
  qualification, task oracle, privileged labels, expected outcomes, routes,
  targets, completion answers, or sealed denominators.
- [ ] Later perception, grounding, reconstruction, terrain, estimator, VLM,
  and VLA dataset builders can derive their inputs from versioned M9 records
  without changing M8/M9 or reading hidden policy inputs.
- [ ] Policy RGB observations preserve the rendered evidence needed to
  distinguish clean/ordinary, increasingly abnormal and localized adhered-
  contamination cases, with synchronized supported channels, while soiling
  class, severity, pane-local boxes, expected treatment and completion answers
  remain physically separate truth.
- [ ] Raw traces align abnormal-soiling observations and truth with each
  proposed reclean box/repeat/treatment intent, deterministic authorization
  result, executed localized path, resource outcome and terminal reason.
- [ ] Population overlap, duplicate/near-duplicate leakage, missing channels,
  stale truth, temporal/action misalignment, and unobservable failures reject
  with structured reasons.
- [ ] The representative non-learning consumer loads accepted manifests,
  executes bounded commands, records/replays episodes, and reconciles policy
  observations with separately held evaluator truth.
- [ ] Scene load, reset, observation, step, render, recording, storage, replay,
  warm build, and memory throughput are measured and remain within declared
  budgets.
- [ ] `DQA-9` passes against accepted sources and reservations with every
  downstream common requirement mapped to adequate evidence.
- [ ] `just check`, focused affected tests, the Genesis lifecycle gate, and the
  required representative Genesis demonstrations pass on the final revision.
- [ ] An independent reviewer accepts the complete evidence set and changes
  the seven delivery-map statuses from `[-]` to `[x]`.

Final acceptance requires `M8-FINAL` and its recorded 1,000-environment corpus.
No partial source portfolio, visual-only preview, fixture, or deterministic
oracle demonstration can substitute for that dependency.
