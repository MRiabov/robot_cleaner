# Simulation: architecture and backend

Scope: the simulation epic's architecture, backend choice, timing, the stage
documents, the hardware-definition feature, and the MuJoCo benchmark.
Scene content, materials, and the content grammar are out of scope except where
the backend contract depends on them.

Each finding below was checked against `src/robot_cleaner/simulation/`,
`src/robot_cleaner/scene/`, and `scripts/environment/`. Where a document claims a
mechanism, the file and line of the mechanism (or of its absence) is named.

## Status

- **SIM-1** — decided (owner, 2026-10-31): physics is built from
  `ResidentialSceneSpec`, and the OpenUSD stage is its render; the stage-input
  route is the recorded fallback if the bounds check proves insufficient.
  [simulation ADR 07](../../../docs/simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
  owns it. The MuJoCo benchmark already builds generated scenes this way.
- **SIM-2** — decided (owner, 2026-10-31): one entry point validates and builds;
  the admission stage and the factory protocol are removed, and the checks stay
  with loading. [simulation ADR 08](../../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds)
  owns it.
- **SIM-3** — decided (owner, 2026-10-31): the mechanism and safety tick stays
  at `0.01 s` and physics substeps under it at no more than `2 ms`; the solver
  bound is not a control rate.
  [simulation ADR 09](../../../docs/simulation/ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it)
  owns it.
- **SIM-4** — decided (owner, 2026-10-31): a scene is three artifacts, the
  stage is self-contained, and the asset-store lock manifest is the asset
  authority. [simulation ADR 10](../../../docs/simulation/ADR.md#10-a-scene-is-three-files-and-the-openusd-stage-is-self-contained)
  owns it. Attaching the O7 and O8 assets to the specification is a code action
  in [the ledger](../../../docs/todo/README.md).
- **SIM-5** — decided (owner, 2026-10-31): the scene object declares its
  terrain-region membership, and no exporter constant does.
  [terrain ADR 03](../../../docs/simulation/scene/features/terrain/ADR.md#03-the-scene-declares-which-objects-are-regions-of-the-height-map)
  owns it.
- **SIM-6** — decided (owner, 2026-10-31): M3's mechanism evidence comes from
  the P0 backend, and Genesis is never a mechanism acceptance backend.
  [hardware ADR 09](../../../docs/hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)
  owns it.

## Findings

- SIM-1 — simulation/ADR 03 and backend-mujoco.md "What it builds from"
- SIM-2 — simulation/architecture.md "A scene passes through three stages"
- SIM-3 — simulation/timing.md "Two rates"
- SIM-4 — simulation/architecture.md "A scene crosses into the backend as checked scene artifacts"
- SIM-5 — simulation/steps/io-contracts.md "One ground authority"
- SIM-6 — simulation/backend-mujoco.md "What Genesis still is"

---

## SIM-1 · simulation/ADR 03 and backend-mujoco.md "What it builds from": physics comes from the scene spec, but four documents say the backend loads the OpenUSD stage

**The claim.** [simulation ADR 03](../../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
states "The physics scene is built from `ResidentialSceneSpec`, not from
OpenUSD". [backend-mujoco](../../../docs/simulation/backend-mujoco.md) repeats it under
"What it builds from", and [scene/architecture](../../../docs/simulation/scene/architecture.md)
says "The simulator backend builds physics from the scene manifest, not from the
OpenUSD stage… The two paths describe the same geometry and are checked against
each other."

**The objection.** Four canonical documents say the opposite, and the code does
the opposite:

- [glossary](../../../docs/glossary.md): "OpenUSD stage — … A renderer, a review run,
  **and a backend** all load this rather than rebuilding the scene"; "Scene
  loading stage — Builds an admitted scene in a simulator backend: **the OpenUSD
  stage**, the native terrain, the collision aggregate…".
- [architecture](../../../docs/simulation/architecture.md) contradicts the ADR: "A scene
  crosses into the backend as checked scene artifacts", and its own Flow step 5
  says `load_registered_residential_bundle` "builds the OpenUSD stage, one
  native terrain from the height map, the collision aggregate, and one
  articulated robot".
- The loading step at the time, now
  [steps/02-loading](../../../docs/simulation/steps/02-loading.md): "It creates
  the OpenUSD stage in the backend", and under **Loads**: "The OpenUSD stage
  through the role-aware loader".
- [steps/io-contracts](../../../docs/simulation/steps/io-contracts.md): sub-step `03a`
  is "build the OpenUSD stage".
- The code: `build_usd_fixture_scene`
  (`simulation/genesis/geometry/openusd.py:189`) opens the stage, calls
  `validate_fixture_stage` — a full prim readback compared against the sidecar —
  and names every runtime entity after `entry.semantic_id`.

Three consequences, none of which the documents address:

1. **The only proof that the exported stage is the stage the sidecar describes
   lives inside the physics builder.** Admission may not parse OpenUSD (its own
   "Must not"), so `validate_fixture_stage` is the sole stage-versus-sidecar
   readback on any job path. If physics stops reading the stage, nothing checks
   that the artifact every review image comes from is the artifact its sidecar
   describes. The check does not move; it disappears.
2. **The guarantee that a semantic id reached the entity it named is weaker than
   it reads.** `_validated_bindings`
   (`simulation/genesis/environment/loading.py:488`) compares each entity's
   *name* — which the loader itself set from `entry.semantic_id` — and its class.
   It never compares a transform or a bound, so a scene object at the wrong pose
   loads cleanly and its digest blesses the mapping. Today the pose is bound
   because the pose came out of the same stage; under spec-built physics it comes
   out of the manifest and the sidecar's `geometry_prim_path` becomes decoration.
3. **`ENV-013` becomes unmet.** The P0 requirement says "Entity count,
   height-map digest, single support authority, joins, **parity between the
   created scene and the render**, and the effect of a change shall enforce this
   contract." The only measured parity in the repository is
   `simulation/genesis/geometry/parity.py`, a five-prim fixture with a
   `1e-6 m` AABB tolerance. It has no counterpart on a generated scene, and
   `ADR 03`'s own open questions list asks whether a sidecar parity check "proves
   they agree, or should the review render the physics scene" — carrying as a
   question the check a P0 requirement depends on.

Also: if physics no longer reads the stage, then three of the four hash-bound
scene artifacts (stage, sidecar, asset closure) stop being inputs to a job. Only
the manifest is. Admission then spends a full SHA-256 pass plus two inventory
digests on artifacts a running job never opens.

**Alternatives.**

- A: Physics loads the OpenUSD stage, as the glossary, the loading step, and the
  code say. `ADR 03` keeps MuJoCo but MuJoCo grows a stage importer (or assembly
  converts the stage to a MuJoCo model file), and "not from OpenUSD" is deleted
  everywhere.
- B: Physics is built from the specification, and assembly or admission gains a
  spec-versus-stage bounds gate for every semantic id — the same AABB comparison
  `parity.py` already implements — plus a review render taken from the physics
  builder rather than a second one.
- C: Physics is built from the specification, the stage is explicitly
  render-only, the sidecar leaves the load path, and `ENV-013`'s parity clause is
  rewritten to "the render is of the same specification".

**Question for the owner.** Is the OpenUSD stage a physics input (A), a second
derivation that must be parity-checked against the specification (B), or a
render-only delivery format whose parity claim is withdrawn (C)?

**Answered (owner, 2026-10-31):** B. Physics is built from
`ResidentialSceneSpec`, the stage is its render, and the two derivations are
compared by a bounds check per semantic id; the stage-input route is the
recorded fallback.
[simulation ADR 07](../../../docs/simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
owns it.

**If answered A.** `backend-mujoco.md` "What it builds from" and the `ADR 03`
"physics scene is built from" sentence are rewritten, `MJ-0` gains a stage
importer, and `scene/architecture.md` line 25 is deleted.

**If answered B.** `io-contracts` gains an invariant and a sub-step, `ADR 03`'s
open question becomes its own decision, and the loading stage gains a refusal
code for a bounds mismatch.

**If answered C.** The glossary's "Scene loading stage" and "OpenUSD stage"
entries, `steps/03-loading.md`, and `ENV-013` all change, and admission's sidecar
and closure checks lose their stated purpose.

---

## SIM-2 · simulation/architecture.md "A scene passes through three stages": admission gates no load

**The claim.** The three stages are separate "because each one can refuse on its
own". Admission "checks those artifacts and the requested spawn **before a
backend may start**", and the admission step, since removed by
[ADR 08](../../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds),
stated the invariant "No backend starts before an accepted validation".
[00-end-to-end](../../../docs/simulation/steps/00-end-to-end.md) draws the sequence with
`RegisteredEnvironmentFactory.validate` between assembly and
`load_registered_residential_bundle`.

**The objection.** No production code path runs admission before a load.
`RegisteredEnvironmentFactory.create` (`environment/factory.py:487`) is the only
method that validates and then builds, and its builder is the Protocol
`EnvironmentAdapterBuilder` (`factory.py:288`) with **no implementation under
`src/`**. Every real entry point calls the loader directly with a path and a
spawn id:

- `scripts/environment/load_residential_source.py:32`,
- `scripts/environment/smoke_residential_runtime.py:39`,
- `scripts/environment/capture_controller_sensor_sequence.py:36`,
- `simulation/genesis/environment/qualification_corpus.py:171` — the corpus
  runner that produces each scene's build, reset, and step evidence.

Loading then re-derives most of admission anyway:
`load_residential_registration_manifest` re-hashes all four files, re-checks the
sidecar metadata and the asset closure, and re-derives the spawn choices from the
manifest. So the stage is not a pass-through with extra types; it is a **second
gate whose checks are duplicated, and the copy that runs on every job is not the
one the documents call the gate.** Two of its checks are not duplicated and are
therefore lost outright:

- `LOADER_REVISION_MISMATCH`: nothing compares `artifacts.usd_loader_revision`
  (`USD_NATIVE_LOADER_REVISION = "m8-usd-native-loader-v1"`) with the loader that
  actually builds the scene, so a scene registered for a loader revision the
  current build does not implement loads anyway. That is precisely the failure
  the MuJoCo migration will produce, since the new builder will not be that
  loader.
- `UNSUPPORTED_REVISIONS`: the factory's supported-revision set has no analogue
  on the load path.

Consequence: the epic's closing sentence — every scene family "is generated,
admitted, and loaded" — describes a gate that no job passes through; the hash
pass that admission argues is cheap because it happens before a backend starts is
paid twice where both run and once where only the loader runs; and the two codes
that only admission can raise never run.

**Alternatives.**

- A: Loading takes the request and the `EnvironmentFactoryValidation` and refuses
  without an accepted, digest-matching one; the duplicated checks move out of
  `load_residential_registration_manifest` into admission; the recipes validate
  first.
- B: Delete the admission stage. Its two unique checks join loading, the
  three-stage sequence becomes two, and `02-admission.md` is removed.
- C: Keep both stages but make `RegisteredEnvironmentFactory` the only
  constructor: implement `EnvironmentAdapterBuilder` for the current backend,
  delete the direct-load API, and re-point the four entry points.

**Question for the owner.** Is admission (A) a gate the loader must present
evidence of, (B) a duplicate stage to delete, or (C) the only way to construct a
session?

**Answered (owner, 2026-10-31):** B. The admission stage is deleted; one entry
point validates and builds, and the two checks that only admission raised stay
on that path.
[simulation ADR 08](../../../docs/simulation/ADR.md#08-one-entry-point-validates-and-builds)
owns it.

**If answered A.** `factory.py` gains a validation-carrying load signature,
`steps/03-loading.md` "Pre" changes, `01`/`02` sub-step contracts change, and the
four entry points gain a validate call.

---

## SIM-3 · simulation/timing.md "Two rates": tying the mechanism rate to the physics step makes it 500 Hz on MuJoCo, against a 100 Hz design and a 100 Hz measurement

**The claim.** "At every physics step the loop applies the actuator targets that
changed, advances the solver, and collects the minimum coherent measurement…
In the residential Genesis scene that is `100 Hz`; **on MuJoCo it is whatever the
`2 ms` ceiling gives.**" The profile table then fixes "physics and controller
preparation — every tick at `100 Hz`", and the presentation rule is "exactly 30
of every 100 physics ticks".

**The objection.** Three things break at once.

1. **The `2 ms` ceiling is a solver-stability bound, not a control need.** It
   comes from the 26-segment reduced-beam mast diverging at `3.3 ms`
   ([benchmark](../../../docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md),
   "Synthetic sweep"). Deriving the mechanism and safety rate from it makes the
   control loop five times denser than the design and five times denser than
   anything measured.
2. **The benchmark measured the opposite design.** "Both phases run a `100 Hz`
   control loop that does one vectorised read of the mechanism values and one
   control write per tick" while stepping at `2, 3.3, and 5 ms`. The headline
   `4.5` to `15` times real time is therefore a 100 Hz control loop over 2 ms
   physics. `timing.md` reads that number as support for a 500 Hz loop that was
   never run. Per-tick preparation, observation, and safety reconciliation are
   exactly the costs the benchmark held constant; on Genesis they are what took
   the loop below real time (`11.87 ms` p50 per `10 ms` step).
3. **The document's own arithmetic stops holding.** "30 of every 100 physics
   ticks" is a 30 Hz presentation only while physics is 100 Hz; at 2 ms it is
   150 Hz of presentation, and the `development` profile's 10 Hz elastic
   diagnostic becomes one sample in fifty ticks. The code already separates the
   two numbers — `RESIDENTIAL_TIME_STEP_S = 0.01` with
   `RESIDENTIAL_SOLVER_SUBSTEPS = 3` (`genesis/environment/residential_physics.py`),
   an effective `3.33 ms` physics step under a 100 Hz control tick, which is
   itself already past the `2 ms` ceiling the mast needs.

Consequence: the mechanism and safety rate, and therefore the wall time of a
90% qualification run, is set by a solver stability limit rather than by control
or safety. The hot-loop rules survive; the rate they are applied at does not.

**Alternatives.**

- A: The mechanism and safety tick stays at `0.01 s`; physics substeps inside it
  at `≤ 2 ms` (five or more substeps), as Genesis already substeps by three.
  Safety is "never older than one control tick", which is what the envelopes were
  written for.
- B: Keep one rate at the physics step and re-derive every cadence and budget:
  the 30 Hz presentation rule, the 10 Hz diagnostic, the per-tick cost budget,
  and a new measurement of the control loop at 500 Hz.
- C: A measured per-backend mechanism rate (frequency, wall time, transfer count)
  recorded in the revision bundle, never inferred from the solver step.

**Question for the owner.** Is the mechanism and safety tick a fixed `0.01 s`
with substepped physics (A), the physics step itself with every cadence
re-derived (B), or a measured per-backend constant (C)?

**Answered (owner, 2026-10-31):** A. The mechanism and safety tick stays at
`0.01 s` with physics substeps under it at no more than `2 ms`.
[simulation ADR 09](../../../docs/simulation/ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it)
owns it.

**If answered A.** `timing.md` "Two rates" and its profile table change,
`backend-mujoco.md` "the physics step is at most 2 ms" gains the substep
relation, and the ledger's "re-derive the `development` and `production` cadence"
row becomes "confirm 100 Hz".

---

## SIM-4 · simulation/architecture.md "A scene crosses into the backend as checked scene artifacts": one of the four is empty in every registered scene

**The claim.** "One scene is a scene manifest, an OpenUSD stage, an OpenUSD stage
sidecar, and an asset closure, each referenced by location and exact content
hash. The four travel together, so one OpenUSD stage can never resolve a
different asset on another machine, and a reader cannot fetch one without the
others." Admission's `ASSET_CLOSURE_MISMATCH` is described as "the closure is
missing, or a closure member is missing or corrupt".

**The objection.** Every registered scene is written by
`write_development_residential_source`
(`simulation/openusd/residential_source.py:34`), the sole writer used by the
preparation recipe, the qualification corpus, and the tests, and it writes
`write_asset_closure(closure_path, ())` — **an empty closure**. The function that
builds real closure members, `write_runtime_asset_closure`
(`simulation/openusd/assets.py:191`), is called only from a test. So:

- `asset-closure.json` has zero entries for every scene, and
  `ASSET_CLOSURE_MISMATCH` can only fire on the file itself being edited or
  deleted, never on a member;
- the registered stage is exported from each object's `shared_geometry` and the
  closure written beside it declares no member at all, so the
  `resolver_context_digest` pins a context with nothing to resolve;
- the assets that *can* change a review image — the O7 runtime meshes, O8 runtime
  assets, and O7 textures — are resolved at build time from separate roots
  (`load_o7_runtime_meshes`, `load_o8_runtime_meshes`, `load_o7_runtime_textures`
  in `genesis/environment/final_runtime.py`) and are in neither the closure nor
  the artifact bundle.

Consequence: the fourth artifact, its schema revision, its digest, its admission
code, and the "cannot fetch one without the others" claim are all paid for a
promise the pipeline deliberately does not keep. The thing that actually pins
imported assets is the R2 asset store's lock manifest, which the simulation
documents never mention.

**Alternatives.**

- A: Make the closure real for the registered source — the O7/O8/USD layer and
  texture members the stage or the runtime consumes — so the fourth artifact
  does what the sentence says.
- B: Bake everything the stage needs and delete the asset closure from the bundle
  and from admission; cite the R2 lock manifest as the asset authority.
- C: Keep the closure but state that it is empty until a scene references an
  external file, and drop the "travel together" claim until then.

**Question for the owner.** Is the asset closure (A) made to hold the members,
(B) removed in favour of the asset-store lock manifest, or (C) kept as an empty
placeholder with the claim withdrawn?

**Answered (owner, 2026-10-31):** B. The closure is deleted, the stage is
self-contained, and the asset-store lock manifest is the asset authority.
[simulation ADR 10](../../../docs/simulation/ADR.md#10-a-scene-is-three-files-and-the-openusd-stage-is-self-contained)
owns it.

**If answered B.** `EnvironmentArtifactBundle`, `FilesystemArtifactVerifier`,
`02-loading.md`'s rejection table, the glossary's "Scene artifacts", and
`01-assembly.md`'s Persist table all lose a row.

---

## SIM-5 · simulation/steps/io-contracts.md "One ground authority": which regions are the terrain is a hardcoded id list that two builders already disagree about

**The claim.** "A scene has exactly one terrain height map, and exactly one native
terrain entity is created from it. Road, footpath, verge, lot, drive, path, lawn,
and garden are regions of that map, never a second ground body." The terrain
feature repeats it as a refusal: "A separate per-region ground body, ground plane,
or supporting box is refused."

**The objection.** Nothing in the scene describes which objects are regions of
the terrain. The aliasing is decided by frozensets in exporter modules —
`O1_TERRAIN_BOUND_SURFACE_IDS` (`openusd/street_base.py:32`),
`O5_TERRAIN_BOUND_SURFACE_IDS` (`openusd/front_garden_access.py:19`),
`O6_TERRAIN_BOUND_SURFACE_IDS` (`openusd/backyard_access.py:40`) — and the loader
intersects them with the sidecar (`environment/loading.py:195`). Everything not
in the set becomes its own collidable geometry inside the aggregate, which
`_validated_bindings` then accepts by name and class.

The two builders disagree **today**: `genesis/environment/final_runtime.py:163`
uses `O1 | O5`, while the load path uses `O6 = O5 ∪ {garden.rear-ground}`. The
same seed therefore treats `garden.rear-ground` as the one terrain in the
qualification load path and as a separate collidable slab in the
interactive/benchmark path. Both builds satisfy "exactly one native terrain
entity", so neither is refused. And there is no `SceneValidationReason` for
duplicate support: the terrain feature's acceptance ("validation refuses the
scene with the duplicate support named") has no reason code to name.

The same document's "one semantic inventory" invariant is at risk for the same
reason: `load_m8_final_runtime_scene` adds O7 runtime meshes, O8 runtime assets,
and an O9 stage from roots outside the artifact bundle, so "the scene" that a
review renders and "the scene" the qualification path loads are not the same set
of content, while `ResidentialSceneSpec` is documented as "the canonical
deterministic scene output consumed by validators and adapters".

Consequence: a ground family added by the scene epic silently becomes a second
ground body on both paths, and `ENV-013`'s single support authority is enforced
by an allow-list in a module named after a backyard-access export step.

**Alternatives.**

- A: Put the authority in the data model — a terrain-region flag or
  `terrain_region_ids` on the manifest — and have the exporter, the loader, and
  the validator read the scene instead of a constant.
- B: Add a validation reason that refuses any static collidable lying inside the
  terrain footprint that is not declared a region.
- C: Keep the constants, derive one union in one module, and add a test that both
  builder paths alias the same set.

**Question for the owner.** Is the ground authority (A) a field of the scene, (B)
a validation reason, or (C) one shared constant with a cross-builder test?

**Answered (owner, 2026-10-31):** A. The scene object declares its
terrain-region membership and every consumer reads it.
[terrain ADR 03](../../../docs/simulation/scene/features/terrain/ADR.md#03-the-scene-declares-which-objects-are-regions-of-the-height-map)
owns it.

**If answered A.** `io-contracts` "One ground authority", terrain
`data-models.md`, `SceneObject`, the loader, and the validator change together.

---

## SIM-6 · simulation/backend-mujoco.md "What Genesis still is": Genesis is frozen while the milestone it must clear is still written against Genesis

**The claim.** "Genesis is the frozen reference. It keeps running the whole
application while the MuJoCo package is built, and it receives no new feature
work and no further optimisation… Every mechanism and motion check it once
carried is re-proven on MuJoCo; a Genesis result is a regression reference, never
acceptance. Genesis is deleted once the motion-backed reruns, the scene loading
stage, and the policy observation binding pass on MuJoCo."

**The objection.** The hardware-definition feature's acceptance is still bound to
Genesis entry points and Genesis numbers. `testing.md` names
`scripts/robot/evaluate_genesis_wheel_motion.py`,
`evaluate_genesis_articulation_motion.py`, `demonstrate_genesis_robot_brush.py`,
`evaluate_genesis_elastic_mast.py`, and `render_genesis_robot.py` as the entry
points, and sets the mast check up on "the fixed `2 ms` step", which no Genesis
residential run uses (`0.01 s` with three substeps). `requirements.md` states the
same envelope; `file-trees.md` defers re-pointing at the P0 backend to "planned,
when the P0 backend package lands", with no ledger row for the re-point. The
repository instruction goes further and requires M3's robot to "move in Genesis"
first. So one milestone has two acceptance backends, and one of them is
forbidden from producing acceptance evidence.

`ADR 03`'s open question states the premise as "those reruns need the articulated
robot that does not exist". That premise is stale: `p0_robot.urdf` already
declares four continuous wheel joints, mast yaw and elevation, four prismatic
extensions, ten passive hinges, both outrigger prisms, and the four camera
frames across 36 links. The description exists; what is missing is the binding
that drives it instead of writing the free base — a smaller and different task
than "the articulated robot does not exist".

Consequence: either M3 opens a Genesis motion workstream whose output the same
document calls non-evidence, or M3 is delivered on MuJoCo and every gate that
names M3 moves behind `MJ-0`–`MJ-2`, sliding M5 and M7 — a delivery-order change
the implementation plan does not state.

**Alternatives.**

- A: Re-express M3-R1 and the four mechanism checks on MuJoCo. Genesis is
  deleted after the loading stage binds on MuJoCo, M3 closes behind the MuJoCo
  mechanism re-proof, and M5/M7 re-derive their motion-backed acceptance there.
- B: Keep Genesis runnable and do M3-R1 on it, accepting that its evidence is a
  regression reference that no acceptance may cite — which leaves M3 open until
  MuJoCo regardless.
- C: Drop "re-proven" from the decision: the MuJoCo mechanism re-proof is the
  only evidence, Genesis is removed as soon as the loading stage runs on MuJoCo,
  and the hardware-definition acceptance is rewritten in MuJoCo terms now rather
  than "when the package lands".

**Question for the owner.** Is M3's robot delivered on MuJoCo (A), on Genesis
with non-acceptance evidence (B), or on MuJoCo with Genesis removed earlier (C)?

**Answered (owner, 2026-10-31):** A. M3's mechanism evidence comes from the P0
backend, Genesis is never a mechanism acceptance backend, and the motion-backed
reruns are re-proven on MuJoCo.
[hardware ADR 09](../../../docs/hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)
owns it.

**If answered A.** `backend-mujoco.md` "What Genesis still is" and its migration
order, the five Genesis entry points in `hardware-definition/testing.md`, the
ledger's row order, and the M5/M7 acceptance sentences all change.

---

## Challenged and survived

- **One height field for the whole scene, and the `1.5 m` cap on steep sites.**
  At the recorded `0.5 m` sampling, a `30°` grade over a `1.5 m` rise needs a
  `2.6 m` run, about five cells, and the quintic smoothstep keeps the curvature
  radius above a metre — inside what a `0.42 m` wheelbase traverses. Joins that
  cannot be single-valued already become ordinary collision geometry, which the
  aggregate carries. The cap and the single-ground rule survive.
- **The four-artifact bundling as a tamper check.** Location-plus-hash for each
  file, a resolved-stage inventory independent of serialisation metadata, and
  the loader's prim readback genuinely make a substituted stage refusable. The
  objection is that one member is always empty and one derivation is unchecked,
  not that bundling is wrong.
- **The hot-loop rules.** The list of what a step may and may not do is sound and
  matches the code (`genesis/runtime/step_loop.py`), including the ban on
  resending unchanged targets and the single-sample reuse. The finding above is
  about the rate, not the rules.
- **URDF as the single robot description.** MuJoCo's URDF subset is an import
  limitation, not a second description, and `MjSpec` adding actuators and
  stiffness at build time keeps the source count at one. It survives.
- **The Genesis-versus-MuJoCo comparison is not like for like**, as the benchmark
  says of itself ("the Genesis figures are not a re-run of the same harness"), but
  the decision it supports — that a `99–221 s` scene build and below-real-time
  stepping are worse than `4.4–7.4 ms` and above real time — survives that
  objection. The four concurrent processes and the identical final-pose hashes
  are the parts that carry weight for the "at most about four scenes" workload.
