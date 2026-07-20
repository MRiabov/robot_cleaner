# Software Implementation Plan

Status: Proposed
Priority: P0 robotics-policy validation
Owner: Maksym Riabov
Related documents:

- [Product requirements](../product/prd.md)
- [Robotic policy architecture](./robot-policy/architecture.md)
- [Robot runtime architecture](./robot-runtime/architecture.md)
- [AI/ML architecture](./ai-ml/architecture.md)
- [Simulation architecture](./simulation/architecture.md)
- [MVP software stack](./stack.md)
- [Software quality standards](./quality-standards.md)

## 1. Purpose

This document turns the product and architecture decisions into a tactical implementation sequence. It defines the first executable capability, feature dependencies, pull-request-sized milestones, acceptance gates, and deferred work for the P0 software-only robotics-policy milestone.

The P0 outcome is at least 90% successful autonomous job completion by the
combined paper-faithful model-backed policy on the frozen held-out Genesis
qualification suite, under passive human supervision and without routine human
driving, target selection, alignment confirmation, exception approval, or
per-pane completion confirmation. P0 first proves one representative job, then
iterates through measured failure remediation and sealed qualification. It
validates policy, runtime, deterministic safety and stability, simulation
integration, and business-relevant job execution. It does not claim physical
readiness or real-world cleaning quality.

## 2. Delivery Principles

1. Deliver working capabilities. Each milestone should leave an executable behavior or measurable acceptance result, not only disconnected infrastructure.
2. Keep policy independent from Genesis. Policy and runtime code depend on typed simulator-neutral contracts; fake and Genesis environments implement those contracts.
3. Establish deterministic authority before learned behavior. AI/ML proposes targets or actions, while runtime safety gates authorize bounded commands.
4. Use oracle-backed inputs before model-backed inputs. First prove mission behavior using exact simulated geometry, then replace oracle providers through the same contracts.
5. Fail closed on stale, uncertain, or missing safety inputs.
6. Use simulation time inside policy and scenario code. Wall-clock time must not determine reproducible simulation behavior.
7. Record structured events from the first executable capability so failures can be replayed and evaluated.
8. Keep productionization out of P0. Physical firmware, Raspberry Pi packaging, operator applications, platform services, and sim-to-real validation remain P2.
9. Treat data adequacy as a repeated milestone gate, not a one-time dataset
   assumption. If observations, labels, calibration, scene diversity,
   trajectories, task truth, or data plumbing are inadequate, stop downstream
   qualification, repair the earliest owning source, invalidate dependent
   artifacts, and rerun the gate. Do not filter failures, inject oracle truth,
   hard-code scenes, or narrow the operating slice to keep a model milestone
   moving. If a previously accepted source is defective, reopen it through a
   named remediation batch and route work back rather than hiding the repair in
   the downstream consumer.
10. Start real-model probes alongside policy-contract work. Stubs validate
    transport and failure handling only; they must not be the only empirical
    input shaping a perception, reconstruction, reasoning, or action contract.
11. Require material learned responsibility. A model-backed or hybrid milestone
    names what the model actually observes and owns, what deterministic code
    does around it, and which downstream policy/business outcome changes. A
    model that merely endorses a deterministic answer does not satisfy the
    capability.
12. Evaluate business value against both an actual deterministic policy and an
    oracle upper bound. Model work must improve or extend autonomous completion,
    human-effort, intervention, reachability, time, unfinished-pane, safety, or
    another predeclared product-relevant outcome at acceptable latency and cost.
13. Treat data, training/adaptation, checkpoints, inference, and rollout
    evaluation as explicit implementation work. Every ML task records model and
    weight provenance, licenses, datasets/splits, objectives, checkpoint rules,
    compute, latency, baselines, ablations, and downstream effects.
14. Continue through reliability closure rather than stopping at the first
    integrated report. Every failed completion attempt is attributed and routed
    to its earliest data, model, policy, integration, runtime, scenario, or
    evaluation owner. Development and validation cycles continue until the
    combined model-backed candidate clears the 90% readiness threshold; sealed
    qualification then uses unseen manifests and cannot be tuned or retried in
    place.

## 3. Intended Dependency Direction

```mermaid
flowchart LR
    Scenario["Scenario / mission input"] --> Policy["Policy and job workflow"]
    Policy --> Runtime["Runtime controller"]
    Runtime --> Safety["Deterministic safety gates"]
    Safety --> Command["Validated semantic command"]
    Command --> Environment["Fake or Genesis environment"]
    Environment --> Observation["Typed observation, result, or fault"]
    Observation --> Runtime
    Runtime --> Events["Structured event log"]
    Model["Oracle, replay, or model provider"] --> Policy
```

The policy runner must not import Genesis APIs. Genesis owns reset, stepping, and simulation time. The runtime exchanges typed observations, proposals, validated commands, command results, and faults with any environment adapter.

## 4. Proposed Package Shape

The initial package should use a `src` layout. Names may change as implementation exposes better boundaries, but dependency direction should remain stable.

```text
src/robot_cleaner/
├── cli.py
├── config.py
├── domain/
│   ├── commands.py
│   ├── events.py
│   ├── faults.py
│   ├── job.py
│   ├── observations.py
│   ├── proposals.py
│   ├── results.py
│   └── state.py
├── runtime/
│   ├── controller.py
│   ├── safety.py
│   ├── state_machine.py
│   └── stability.py
├── policy/
│   ├── alignment.py
│   ├── cleaning.py
│   ├── mission.py
│   ├── navigation.py
│   └── sequencing.py
├── simulation/
│   ├── clock.py
│   ├── environment.py
│   ├── fake.py
│   ├── genesis/
│   │   ├── environment.py
│   │   ├── rendering.py
│   │   └── assets/
│   └── scenarios/
├── models/
│   ├── oracle.py
│   ├── protocol.py
│   └── replay.py
└── telemetry/
    ├── artifacts.py
    └── logger.py
```

Do not create every module in the first pull request. Add modules when their owning delivery milestone begins.

## 5. Delivery Roadmap

### Milestone 1: Robot Runtime And Command Lifecycle

Branch slug: `feature/p0-robot-runtime`

Goal: establish the smallest complete command path from runtime state through deterministic authorization to a simulated result.

Implement:

- Typed workflow states: `BOOTING`, `DISABLED`, `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`, `CLEANING`, `PAUSED`, `FAULT`, and `E_STOP`.
- Typed physical modes: `TRANSPORT`, `MOBILITY`, `STABILIZING`, `MAST_OPERATION`, `CONTROLLED_RECOVERY`, and `FAULT_LOCKOUT`.
- Bounded semantic command, observation, result, and fault contracts.
- Sequence ID, simulation timestamp, and command freshness semantics.
- A simulator-neutral environment protocol and deterministic fake environment.
- A fake simulation clock.
- Structured state-transition, command-accepted, command-rejected, and command-result events.
- A CLI demonstration that boots, enables mobility, executes a bounded drive command, stops, and writes events.

Acceptance gate:

- `BOOTING -> DISABLED -> MANUAL` and entry into `MOBILITY` work through explicit valid transitions.
- A bounded drive command reaches the fake environment only after authorization.
- The same command is rejected in `MAST_OPERATION`, `FAULT_LOCKOUT`, and `E_STOP` with stable reason codes.
- A stale command is rejected.
- A fixed input and seed produce the same ordered event stream.
- Formatting, linting, annotation, file-size, and tests pass in CI and locally.

### Milestone 2: Safety Enforcement And Operator Control

Branch slug: `feature/p0-safety-authority`

Goal: make deterministic runtime authority explicit before adding autonomous behavior.

Implement:

- Drive/mast mutual exclusion.
- Mast/head mobility-safe and stabilizer-retracted drive preconditions.
- Stationary chassis, drive-hold, deployed stabilizers, and support-load mast preconditions.
- Pause, resume, abort, E-stop, and fault-reset behavior.
- Local, remote, and autonomy authority ordering.
- Command watchdog and stale-observation behavior.
- Operator intervention events without building a UI.

Acceptance gate:

- Invalid cross-mode commands cannot reach an environment adapter.
- E-stop preempts every workflow state and disables drive, mast, and water commands.
- Resume requires an explicit authorized transition.
- Loss of required freshness or keepalive produces the defined safe outcome.
- Stateful property tests exercise command/state/mode sequences and preserve safety invariants.

### Milestone 3: Robot Simulation Foundation

Branch slug: `feature/p0-robot-simulation`

Status: `M3-R1` implementation through R5E and the M7 portion of R6 is
accepted. R6's M5 portion reopened on 2026-07-18 because the motion-backed run
used the obsolete standalone pane fixture and the first binding to exact M8
pane geometry exceeds the brush-compression limit. The prior integrated CI
result remains useful regression evidence but cannot close this geometry gap.
The prior gate proved only a loader, command plumbing, fake localization, and
final mast coordinates; the remediation now supplies the articulated moving
robot. The complete, measurable execution record is
[Model And Move The Genesis Robot](../development/tasks/p0-genesis-robot-mobility.md).

Goal: instantiate a recognisable articulated window-cleaning robot whose
represented wheels propel it through Genesis contact and whose represented
stabilizers and mast move over simulation time. Its visible low-resolution
compliant brush compresses and recovers against glass. Only then are the working
mechanisms bound to runtime and downstream tasks.

The selected P0 model is one free articulated URDF with four collidable,
inertial wheel links driven as left/right pairs, plus working stabilizer, mast
yaw/elevation/extension, and camera joints. This decision is recorded in
[Decision 0006](../decisions/0006-genesis-p0-robot-model-and-drive.md). It is a
bounded simulator abstraction, not production CAD or calibrated drivetrain
fidelity.

Execute the remediation in this order:

| Batch | Required result | Work that may follow |
| --- | --- | --- |
| `R1` | Complete robot assembly rendered and independently reviewed in Genesis, including visual/collision geometry and articulation poses | Direct controller work |
| `R2` | Four wheel joints physically drive the complete robot forward, backward, through left/right curves, and to rest without post-reset base writes | Drive runtime binding |
| `R3` | Visible stabilizers and mast yaw/elevation/extension move through bounded multi-step trajectories without joint teleport | Mast runtime binding |
| `R4` | One coarse PBD elastic brush attached to the rigid head visibly compresses and recovers within particle, CPU-step, and memory budgets | Runtime binding |
| `R5` | Existing simulator-neutral runtime commands and brush capability mode use the accepted R2-R4 mechanisms and retain M2 safety authority | Downstream scenarios |
| `R5E` | The R5 runtime robot combines R3 articulation, passive R3E deformation, and R4 brush contact with neutral observations and fail-closed faults | Downstream scenarios |
| `R6` | M5 and M7 pass using measured Genesis body/joint/brush-contact motion from R5E | Motion-dependent M8/M9 and policy execution |

`R1`-`R4` begin with minimal direct Genesis demonstrations on the complete
robot. Runtime abstractions, generalized trace packaging, CLI polish, and broad
scenario matrices do not precede those visible results. Tests and evidence are
implemented with the mechanism-owning batch; there is no standalone plumbing or
verification batch.

Acceptance gate:

- `ROB-001` through `ROB-006` pass: the runtime model contains every required
  assembly, active collision and joint roles are inspectable, and actual Genesis
  geometry/motion receives independent visual review. The head has a visible
  brush, not a smooth placeholder block.
- Fixed-seed R2 cases meet the task's declared displacement, heading, stopping,
  wheel-contact, attitude, body-height, and replay tolerances. Wheel actuation
  and rigid contact cause the motion; free-base writes and hidden drive bodies
  cannot pass.
- Fixed-seed R3 cases meet the declared sample-count, target, limit, residual
  speed, base-drift, attitude, attachment, and visual-coherence tolerances.
  Direct final joint-state assignment cannot pass.
- Fixed-seed R4 contact visibly compresses and recovers one coarse PBD elastic
  brush attached to the rigid head, without carrier/pane collision, particle
  failure, or exceeding the declared particle, step-time, and memory budgets.
  Individual bristles are not simulated.
- R5 reproduces the accepted direct behavior through existing runtime commands
  while drive/mast mutual exclusion, pause, watchdog, stop, fault, and E-stop
  remain deterministic and simulator-neutral.
- R6 moves the instantiated robot through the single-pane and two-window tasks
  and uses the compliant brush for cleaning contact; fake localization, rigid
  brush modes, and endpoint fixtures remain supplementary evidence only.
- Every model/controller batch supplies focused successful and failure tests,
  actual Genesis rendered evidence, concrete implementing-agent observations,
  and an independent acceptance review. A relevant model/controller digest
  invalidates prior visual/motion acceptance.
- `just check` passes per batch and `just ci` passes on the integrated R6
  revision.

P0 stops at an explicit, versioned robot and controller suitable for software
policy work. Physical motors, firmware, encoders, calibrated tyre/terrain
response, actuator identification, CAD parity, and sim-to-real validation
remain P2.

Downstream acceptance rule: M5's final Genesis execution evidence, M7's
navigation acceptance, M8's motion-dependent route/task evidence, and every
M9-M22 motion episode or qualification remain suspended until `M3-R1/R6`
passes. Contract, static scene, generator, and fake-environment work may
continue but cannot be reported as robot execution.

### Milestone 4: Stability And Wind Safety

Branch slug: `feature/p0-stability-policy`

Goal: create an interpretable stability gate using versioned estimated parameters and explicit uncertainty.

Implement:

- Versioned mass, center-of-mass, geometry, support, mast, tank, slope, contact, and wind parameters.
- Support-polygon and center-of-mass calculations.
- Overturning moment and stability margin calculation.
- Safe-now, safe-to-move, safe-to-clean, maximum-extension, maximum-yaw, maximum-elevation, and reason outputs.
- Input freshness and uncertainty handling.
- Initial `1.5 kg`, `5 kg`, and `8 kg` mast cases.
- Mean, ramp, step, repeated, and direction-reversal lateral gust inputs.

Acceptance gate:

- Known hand-calculated fixtures match the implementation within stated numerical tolerances.
- Insufficient stabilizer load, stale wind/load state, unsafe slope, and negative margin fail closed.
- Increasing an adverse force cannot improve stability margin for an otherwise fixed pose.
- Generated tests cover mast extension, yaw, elevation, tank fill, slope, stabilizer geometry, and wind ranges.

### Milestone 5: Autonomous Pane Cleaning

Branch slug: `feature/p0-single-pane-cleaning`

Status: deterministic policy and endpoint integration are implemented. Final
Genesis acceptance is open: the July 17 R6 rerun used `single_pane.urdf`, not
current M8 window geometry, and had no reviewable motion recording. The July 18
exact-M8-pane rerun reaches `0.033434 m` compression against a `0.020 m`
maximum and is retained as `NOT_ACCEPTABLE` failure evidence. The current
remediation executes every pass through pane-local Cartesian waypoints, counts
only strokes whose terminal mast poses are simultaneously measured within
tolerance, and recomputes executed coverage separately from planned coverage.
A later exact-M8 run reached cleaning but failed closed at `0.020586 m`: after
fine-step acquisition, the stroke path restored nominal facade-normal depth.
The policy now locks that coordinate at first valid measured contact, varies
only pane-tangent coordinates while cleaning, and faults on lost or unavailable
compression instead of applying a geometric normal correction.
The next revision closed the geometric fall-through and consequently exposed a
pre-command `34.169 mm` flexible-head tracking error during acquisition. The
same measured, clearance-checked, tangent-only correction path now applies
whether tracking error is observed before command authorization or after
arrival; normal error remains owned by brush compression.
Review v11 then exhausted the 512-advance scenario ceiling in acquisition
because one successful but low-compression tangent correction stayed pending
and was replayed 510 times. Command-space and desired measured-contact
coordinates are now separate; the tangent compensation persists as data while
the completed correction action clears and the next guarded normal step
advances. This repair has deterministic loop coverage but no new Genesis claim.
Review v12 reached cleaning and then failed closed when compression fell to
`1.771 mm`. The executor now performs at most two autonomous, water-off contact
recovery cycles at the same waypoint, preserving tangent compensation and using
the unchanged `5 mm` acquisition step and `2-20 mm` compression bounds.
Review v13 demonstrated both recovery cycles but each resumed with essentially
no lower-bound margin. Acquisition and recovery now target `10 mm` nominal
compression inside the unchanged safety band; cleaning still accepts the full
band and recovers only below `2 mm`.
Review v14 later exceeded the upper bound by `0.204 mm` during a tangent
correction. Review v15 disabled water but exhausted its `20 mm` release budget
before the compliant brush returned to `10 mm`; its failed MP4 SHA-256 is
`9e7d1a5b6e7c72990432b7405d99cc02c3a4f91faa71e3ffd29f05ab56ba31f8`.
The executor now samples contact motion at `50 mm` intervals and regulates at
soft `5-15 mm` thresholds before the unchanged hard `2-20 mm` limits. Water-off
normal release remains guarded in `5 mm` steps with a `60 mm` distance budget;
hard-limit samples remain terminal.
Review v16 held the maximum to `16.066 mm`, completed the first panel, and
transitioned safely, then paused because `9.276 mm` at the second-panel contact
target missed an exact `10 mm` requirement. The failed MP4 SHA-256 is
`8a0e9b0cfa009f86b86038a07435b8639e8934f79ad8279999eca216985036bd`.
The nominal contact target now has a `1 mm` arrival tolerance while both soft
and hard bounds remain unchanged.
Review v17 then showed high-side release chasing the `10 mm` midpoint after it
had already re-entered the safe regulation band. The compliant brush oscillated
between `14.404 mm` and `16.873 mm` until the twelve-step budget ended; its
failed MP4 SHA-256 is
`aeeca5cf268c7f6f0b63fde8f46371e54e8ca6068a77a171194803b97e8b0047`.
High-side hysteresis now triggers above `15 mm` and resumes at or below `15 mm`;
the midpoint remains the acquisition and low-side target.
Review v18 returned from `14.790 mm` to `15.144 mm` and plateaued during release;
review v19 added `0.5 s` holds but plateaued at `18.386 mm`. Their failed MP4
SHA-256 values are `a03138f623e891aa2d9a8672d069811173770a6db35492dc4e402a91b3038ff0`
and `bde0a4a4a58f75aaf14ff9dec9ccf5a6a40f92a2dd7983584eaecfe5d79b8648`.
The hold experiment is removed. High-side recovery now performs the existing
guarded `80 mm` full backoff with water off and reacquires the same waypoint in
bounded `5 mm` steps.
Review v20 stayed below `15.366 mm` but exhausted the twenty-command guard before
measured full-backoff arrival. Its failed MP4 SHA-256 is
`50e6f52bac8548cb32d00d3b36e73686bd32a6de9045b24b1a57f4166af0ec95`.
The guard now permits 32 interpolation/correction commands to the unchanged
`80 mm` target; clearance remains mandatory at every command.
M5 remains open until the remediated exact-M8 episode passes physics checks and
its new recording receives product-owner review.

Goal: autonomously clean one rectangular multi-panel window using exact
simulator geometry and deterministic top-first policy.

Implement:

- Oracle window/panel/member geometry and cleaning-start-pose provider.
- Stabilize, authorize mast operation, align, enable water, execute coverage, disable water, and retract workflow.
- Four to six full side-to-side reciprocating passes over the window's top
  frame ledge assembly, including the tops of internal frame members, to
  dislodge top-edge dirt and wet the assembly quickly, followed by one
  window-wide upper, middle, and
  lower horizontal cleaning box. The boxes divide the window, not each panel.
- A continuous N-like path inside each box: alternating approximately vertical
  coverage strokes joined by angled lateral advances (nominally around `30°`,
  adjusted to close coverage gaps). The upper box uses approximately `0.25 m`
  strokes; middle and lower boxes use broader `0.50-0.75 m` strokes. Add the
  brush-safe left and right edge columns of every pane intersected by the box,
  so its swept footprint reaches each pane-box corner before crossing to the
  next pane.
- Window-level ordering: the complete upper box finishes before the middle box,
  and the complete middle box before the lower box. An individual panel top may
  receive one or two extra strokes, but not a separately repeated panel phase.
  A narrow internal glazing member may be crossed only when compliant-brush
  clearance, force, and snag checks authorize it; otherwise the path is split
  by a water-off, backed-off transition.
- Optional edge or rinse pass represented as a path, without detailed dirt or water physics.
- Pause, resume, abort, contact-loss, over-threshold force-transient, low-water,
  and actuator-limit handling.
- Geometric path-coverage calculation and pass result.
- Separate planned coverage, measured confirmed-stroke coverage, and visual
  completion evidence. Command acknowledgement without matching measured mast
  state cannot advance a stroke.

Acceptance gate:

- One rectangular multi-panel window completes without routine human confirmation.
- Water is enabled only during allowed cleaning states.
- Coverage meets the configured threshold without leaving pane or safety limits.
- Each planned start-to-end stroke is interpolated in the pane frame, every
  waypoint receives matching measured yaw/elevation/extension feedback, and a
  completed-pass counter alone cannot establish coverage.
- The cleanable denominator contains glass panels only. A bottom-only
  reachability omission is permitted only when measured executed glass
  coverage remains at least `80%`; members cannot be crossed in contact.
- Injected contact, water, actuator, pause, and E-stop faults produce the specified safe outcomes and event log.
- The accepted Genesis path moves yaw, elevation, and extension through the
  time-progressive bounded M3 controller and compresses/releases the compliant
  brush in `soft_contact` mode. Direct joint-position assignment and a rigid or
  visual-only brush may support fixtures but cannot close the final cleaning-
  execution gate.

Integration dependency: M5's policy must consume M4's authoritative
versioned safety-gate contract for `safe_to_clean`, limits, freshness,
uncertainty, and stable reason codes. A deterministic fake may support early
M5 unit and fake-environment work, but M5 must not duplicate stability logic
and cannot claim its final Genesis acceptance gate until it replaces that fake
with M4's implementation.

M5's `M3-R1/R5E` runtime-bound mast/compliant-brush dependency works against
the historical contact fixture, but the M5 portion of R6 does not pass on the
current M8 pane. The existing deterministic coverage plan, safety integration,
and endpoint tests remain supporting evidence only. Acceptance requires a
passing exact-M8-geometry episode plus a hash-bound motion recording that is
actually inspected and accepted by the product owner.

### Milestone 6: Multi-Window Job Execution

Branch slug: `feature/p0-job-workflow`

Goal: turn a successful pane pass into a multi-window autonomous job.

Implement:

- Job, window, and pane entities with stable identifiers.
- Reachability, priority, estimated execution cost, and status fields.
- Deterministic initial sequencing based on reachability, travel cost, and mast repositioning cost.
- Pane and window states: pending, in progress, complete, second pass, skipped, manual-cleaned, and failed.
- Continue-after-skip behavior.
- Append-only structured job events and a machine-readable job summary artifact.

Acceptance gate:

- A multi-pane job sequences and completes reachable panes.
- An unsafe or unreachable pane is skipped without resetting the job.
- Replaying the same event stream reconstructs the same job state.
- The summary records completed, skipped, failed, second-pass, intervention, runtime, water, and battery estimates.

### Milestone 7: Site-Bounded Autonomous Navigation

Branch slug: `feature/p0-site-navigation`

Status: deterministic boundary and navigation contracts are implemented, and
the replacement R6 Genesis scenario now drives the instantiated robot through
both approach poses and the completion pose from measured wheel/contact state.
Formal M7 acceptance remains coupled to M3's current-digest R1/R2 independent
review and final integrated CI gate; the superseded FakeEnvironment-only run
is not acceptance evidence.

Goal: autonomously move between windows while enforcing the semantic operating region.

Implement:

- Structured `stay_region`, `no_go_region`, semantic confidence, localization confidence, freshness, and boundary-buffer contracts.
- Oracle-backed site geometry before semantic reconstruction.
- Deterministic trajectory validation against site and obstacle geometry.
- Conservative navigation between window approach poses.
- Stop-before-boundary behavior under localization or boundary uncertainty.
- Safe in-region job-completion pose.
- A Genesis-backed integration scenario in which authorized commands move the
  instantiated chassis between approach poses and to the completion pose. The
  fake environment remains a deterministic contract/unit-test provider only.

Acceptance gate:

- The instantiated Genesis robot visits at least two window approach poses and
  completes their panes; every pose transition reconciles to measured Genesis
  chassis displacement, heading, contact/collision state, and command results.
- Autonomous and remote-assisted commands cannot cross `no_go_region` or leave `stay_region`.
- Degraded confidence or stale localization stops motion inside the configured buffer.
- Completion, fault, recovery, and connectivity-loss scenarios never trigger autonomous site exit.
- Abstract localization mutation, accepted commands without measured body
  movement, or a `FakeEnvironment`-only end-to-end run cannot close the gate.

Integration dependency: the `M3-R1/R5E` mechanism dependency and M7 portion of
the `R6` rerun now pass. Navigation uses the recorded `visual_only` brush mode,
which supplies no cleaning-contact evidence. The implemented site-frame,
boundary, confidence/freshness, route-validation, and job-sequencing logic
remains deterministic reference work; formal acceptance follows the parent M3
independent review and final CI gate.

### Milestone 8: Procedural Residential Environment Generation

Branch slug: `feature/p0-procedural-environments`

Goal: generate diverse, reproducible residential Genesis sites that resemble
real operating environments rather than clean, flat, empty concrete test pads.

Delivery is object-driven. After four bounded foundation batches for correct
geometry/composition, OpenUSD delivery and Genesis stage import, actual Genesis
runtime-mesh review, and the shared GLB-to-USD runtime-mesh/material path, each
batch adds an explicit family of 3D residential objects to the same integrated
scene and makes them coherent with previously delivered objects. Task truth,
validation, rendering, collision, and performance plumbing ship with the
objects that require them; they are not independent framework programs. The
exact order and current status are owned by the
[M8 delivery plan](../development/tasks/m8-implementation-tracker.md).

Implement:

- A simulator-neutral, versioned scene specification and generator manifest
  containing the seed, generator revision, asset-catalog revision, dimensions,
  semantic labels, ground-truth geometry, and generation decisions.
- A compositional residential-property grammar covering detached,
  semi-detached, and terraced arrangements where practical, including house
  fronts/facades, multiple elevations, doors, windows and panes, side
  entrances/passages, rear extensions, and neighbouring or rear houses.
- The aggregate composition model from [Decision
  0004](../decisions/0004-aggregate-scene-composition.md): houses own structural
  child trees, windows own bounded internal graphs, gardens/front yards own
  rooted region trees with derived spatial relationships, and cars or similar
  reusable objects are imported asset leaves. All compile to a small shared
  geometry vocabulary with centrally derived bounds; semantic component kinds
  do not implement bounding boxes, public CSG, equivalent BReps, or generic
  Genesis materialization logic. After neutral validation, the compiled scene
  exports one-way to a deterministic OpenUSD environment stage plus a sidecar
  semantic/geometry/interaction mapping; USD never becomes the procedural or
  task authority.
- A single imported-asset pipeline for cars and ordinary clutter—including
  shovels, tyres, benches, tools, toys, and garden furniture—that
  normalizes and decimates render meshes, records provenance and derived hashes,
  derives bounds centrally, and generates or selects optional coarse
  conservative collision proxies from a small shared primitive/convex
  vocabulary. Precise per-triangle collision and per-asset proxy code are not
  M8 requirements. Genesis never loads the high-detail source mesh. Reachable
  objects default to an aggressively decimated runtime mesh that both renders
  and collides so failed avoidance produces real contact; a separate proxy is an
  optional measured-cost fallback. Provably unreachable visual-only context has
  no collision at all.
- The CC0 acquisition and pinned distribution boundary from [Decision
  0005](../decisions/0005-m8-cc0-asset-sourcing-and-distribution.md): selective
  Poly Haven/ambientCG and verified gap sourcing for the non-commercial PoC,
  deterministic low-resolution GLB/texture preparation, and a small private
  project-owned R2 pack locked by Git-tracked content-addressed manifests and
  hashes.
  The same preparation deterministically derives referenced USD asset layers
  from the normalized GLB, with geometry, transform, bounds, UV/material-slot,
  and hash parity rather than a separately authored USD copy. Every accepted
  M8 model begins from a realistically proportioned, non-stylized source or a
  project-authored equivalent; Kenney, Quaternius and comparable stylized packs
  are debug-fixture-only and cannot enter any M8 scene/profile or acceptance
  corpus.
- An open-ended window-assembly grammar rather than a finite template enum. It
  composes opening shape, frame/pane topology, mullions/transoms/bars,
  operating style, projection/reveal, glazing treatment, state, elevation,
  obstruction, cleanability, and multi-plane transforms. The detailed minimum
  is the [procedural window configuration
  checklist](../research/procedural-environments/window-configuration-requirements.md).
- Decorative strip generation distinguishes true divided lights, projecting
  exterior applied/bonded strips, removable strips, between-glass strips, and
  printed/visual grids. Exterior strips contribute collision geometry and
  split cleanable coverage after cleaning-head clearance dilation; internal or
  visual strips affect perception evidence without inventing an obstruction.
- Dublin reference-backed frontage variation including zero/shallow setbacks,
  raised ground floors, lower-ground/basement windows, entrance stairs and
  landings, projecting bays/porches, facade-side access, shared or ambiguous
  drives, high and low walls, railings, gates, and hedge-enclosed frontages.
- Tralee reference-backed variation including detached and semi-detached lots,
  bungalows, deeper setbacks, single/dual side drives, curved and decorative
  boundaries, picket fences, conservatory/glazed extensions, topiary and mature
  tree enclosure, multiple on-lot vehicles, and overhead utilities.
- Bounded neighbourhood generation around the active property, including
  adjacent lots and houses, street segments, footpaths, verges, kerbs,
  driveways, parked vehicles, walls/fences, utility poles, streetlights, signs,
  and other context needed to make site boundaries and occlusion realistic.
- Property and access geometry including front gardens, lawns, driveways,
  paths, walls, fences, gates, steps, stairs, kerbs, level changes, slopes,
  cross-slopes, and irregular ground.
- A signed house-to-road elevation relationship sampled independently from
  local terrain relief. Positive road-facing grade means the stable primary
  frontage house-pad datum is above the frontage road datum. Supported sites
  span near-level through `30-degree` macro grades; the house itself remains
  level and plumb on a level or stepped foundation rather than following the
  terrain angle. Sloped lawns/drives/paths, landings, terraces, stairs and
  retaining structures compose the elevation change. A steep site may
  deliberately have no traversable direct ramp, but its spawn, route/retreat,
  base-pose and skip/manual truth must remain geometrically justified.
- An expressive garden/site layout grammar based on parameterized regions and
  relationships rather than a fixed list of whole-garden templates. It must
  support variable counts, shapes, extents, orientations, adjacency, nesting,
  connectivity, elevation, materials, contents, and front/side/rear placement.
- Ordinary garden structures and arrangements including patios, decks, sheds,
  greenhouses, conservatories, pergolas, raised beds, retaining walls, ponds or
  other water-feature exclusions, hedges, clotheslines, compost/storage areas,
  and subdivided or multi-level garden zones where selected by the scene
  profile.
- Owner-declared backyard/rear-garden coverage including side/rear entry,
  irregular and split-level topology, mixed wet/soft/hard ground, rear facade
  and extension glazing, outbuildings, trees/overhead obstacles,
  utility/storage zones, dense transient clutter, and explicit retreat or
  no-turnaround behavior. The detailed minimum is the
  [backyard requirements checklist](../research/procedural-environments/backyard-requirements.md).
- Trees and other vegetation represented with semantic trunks, canopy or branch
  clearance, ground occupancy, occlusion, and mast/navigation exclusion where
  relevant; tree roots may contribute configured local ground irregularity.
- Surface variation including natural and manufactured stone, paving,
  concrete, tarmac, compact and loose gravel, dirt, mud-risk semantics, grass,
  and planted/soil areas, with configurable wet or low-traction semantics
  without claiming production-grade soil or fluid physics.
- A Genesis-backed terrain pipeline configured through simulator-neutral
  residential profiles and compiled into exactly one canonical scene-wide
  height map and one native `gs.morphs.Terrain` entity. Road, footpath, verge,
  lots, drives, paths, lawns, dirt, gravel and gardens are regions of that one
  base support field, never separate terrain entities, planes or supporting
  boxes. Genesis terrain families may supply component relief that the adapter
  deterministically blends into the final field; the runtime result is still
  one height map. House, garden/front-yard/backyard region trees and placed
  objects compose on top of that base. The ordinary default records road height
  at `base_height`, a signed house-pad offset sampled from a versioned zero-
  centred truncated normal distribution with default `sigma = 0.5 m` and bounds
  `[-1.5 m, +1.5 m]`, quintic-smoothstep endpoint-preserving interpolation, and
  distinct seeded relief parameters for each modelled surface. The `1.5 m`
  absolute road-to-house-pad elevation bound
  also applies to the named steep cases through `30 degrees`; their run and
  structural transitions create the grade. The adapter exports deterministic
  materialized queries for height, normal, slope/cross-slope, roughness, surface ownership, and support
  suitability. It covers bounded lawn/grass relief, roots, ruts, depressions,
  gravel/dirt irregularity, driveway grade/camber, mixed transitions, and
  explicit non-heightfield structures joined without duplicate support. The
  detailed minimum is the [M8 terrain and ground-stability
  checklist](../research/procedural-environments/terrain-and-stability-requirements.md).
- A Genesis beyond-rigid-ground comparison, not a hand-built soft-ground solver.
  Fixed equivalent terrain cases determine whether a supported localized
  MPM/FEM/PBD body composition changes wheel/stabilizer support, chassis attitude,
  or stability authorization relative to rigid `Terrain`, while recording
  geometry/material compatibility, coupling, timestep/substeps, solver-domain
  and particle/grid resolution, determinism, memory, and build/step cost. The
  rigid Genesis terrain profile remains the required fallback.
- A realistic but performance-bounded rendering pipeline with low-resolution
  task-recognizable render meshes, asset-specific LOD/HLOD rules, UVs, a
  versioned residential surface/texture catalog, glass and reflective
  appearance, seeded weathering and lighting variation, and distinct fast-CI,
  review, and perception-evaluation profiles. The detailed minimum is the [M8
  realistic rendering pipeline
  checklist](../research/procedural-environments/realistic-rendering-pipeline-requirements.md).
  `ci_fast` uses cheaper LODs/material settings from the same acceptable
  realistic catalog; it does not replace them with stylized assets.
- Nearby vehicles and structured clutter such as plant pots, garden
  furniture, hoses, cables, drains, downpipes, lights, debris, tools, toys,
  storage items, and other residential obstacles selected from a versioned
  catalog. Vans and wheelie bins are optional P0 development families, not
  required acceptance-selected environment coverage.
- Stable semantic identities and geometry for buildings, facade elements,
  panes, qualified spawn candidates, approach poses, traversable surfaces,
  stay/no-go regions, steps, drops, obstacles, protected objects, stabilizer
  exclusions, and clutter.
- At least one qualified robot spawn candidate and one deterministic default per
  accepted scene. Every candidate has a stable semantic ID;
  `T_site_chassis` as XYZ metres plus normalized XYZW quaternion; a bound
  robot-description revision; zero initial linear/angular base velocity; and
  initial mast/joint/stabilizer values keyed by stable actuator IDs in declared
  SI units plus operating mode. Qualification uses complete reset-state robot
  geometry and rejects unintended penetration/contact, inadequate intended
  support or stability, region or site-boundary escape, and missing
  profile-required route/retreat. Spawn qualification remains distinct from
  cleaning-base qualification so an exception scene can safely reset even when
  no cleaning base is valid.
- Constraint-aware placement so generated assets do not silently intersect,
  float, block every route, invalidate required doors/windows, or create
  physically incoherent property layouts.
- Generation controls for density, terrain difficulty, access width,
  occlusion, clutter, parked-car proximity, reachable/unreachable panes, and
  nominal versus exception scenarios.
- A generated OpenUSD environment stage and sidecar mapping between the
  validated neutral scene and Genesis. The stage owns composed 3D hierarchy,
  stable prim paths, reusable asset references and parity-approved instances,
  selected declared variants, transforms, material bindings, visibility, render
  purpose, and collision/physics declarations. Each materialized-geometry
  semantic ID owns one stable root prim and its children; non-geometric IDs stay
  manifest-only. The sidecar maps roots and children to semantic IDs,
  source/derived digests, interaction roles, and unambiguous Genesis
  entity/subgeometry or visual-only outcomes. The stage is not hand edited or
  reverse-imported and carries no task-oracle authority or custom M8 USD schema.
- A Genesis materialization boundary that loads supported environment content
  from the USD stage, the one native scene-wide collision-bearing height map
  through one `gs.morphs.Terrain`, the robot through URDF/Xacro, and supported
  dynamic or
  non-rigid elements through their owning adapter paths. Policy, job,
  navigation, and generation logic must not import Genesis or `pxr` APIs.
- Explicit `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, and `KINEMATIC_VISUAL`
  interaction roles plus a conservative 3D task interaction region containing
  all normal, fault, recovery, manual-transit, drive, stabilizer, mast/tool/hose,
  contact, support, collision-test, and sensor-physics envelopes. Every object
  entirely outside that region materializes through `gs.materials.Kinematic()`
  as an actual Genesis `KinematicEntity` with no physics state; a fixed,
  collision-disabled `RigidEntity` does not satisfy this role because it still
  enters the rigid build/compilation path. Classification and role-specific
  materialization happen before scene build. Touching/inside objects remain
  collidable or dynamic. External context may use deterministic simulation-time
  visual motion only while its full trajectory stays outside the region. The
  verified contract and promotion rules are defined in [Genesis visual-only context
  research](../research/procedural-environments/genesis-visual-only-context.md).
- Fixed regression seeds, a broader deterministic evaluation seed set, scene
  manifests, validation reports, and rendered review sheets. The initial
  coverage basis includes the decomposed [Dublin residential frontage
  references](../research/procedural-environments/dublin-residential-frontages/README.md)
  and [Tralee residential frontage
  references](../research/procedural-environments/tralee-residential-frontages/README.md),
  plus the external-context axes in the [Dublin residential street
  references](../research/procedural-environments/dublin-residential-streets/README.md)
  and [Tralee residential street
  references](../research/procedural-environments/tralee-residential-streets/README.md).
- A real 3D review path in which Genesis cameras render the actual runtime
  entities and meshes. Diagrams, SVGs, plotting-library output, projected
  bounds, or separately reconstructed illustration geometry may support
  debugging but cannot satisfy any model, material, collision, LOD, or scene
  visual-acceptance requirement.

Acceptance gate:

- The [M8 implementation tracker](../development/tasks/m8-implementation-tracker.md)
  is the code audit and gap-closure execution ledger. M8 cannot be marked complete
  while an undeferred required item lacks the named capability, derived
  evidence, deterministic test, and review or benchmark artifact.
- Product requirements `ENV-001` through `ENV-013` pass. In particular, nominal
  business-job scenes contain multiple target windows/panes, justified routes
  and base poses, a qualified default spawn connected to the required route,
  safe completion, and unambiguous completion denominators; exception scenes
  have a qualified safe spawn plus evidence-backed outcomes and safe retreat or
  explicit recovery behavior even when no cleaning base exists.
- The policy handoff includes separate validation and future-qualification
  reservations with at least 100 unique completion-eligible manifests and 20
  eligible attempts per mandatory stratum in each, plus a separate challenge
  suite, selected without model/policy outcomes and sealable for M22.
- The `ENV-012` synthesis run consumes exactly 1,000 preregistered seeds without
  retry or replacement and produces exactly 1,000 valid, materially distinct
  scene manifests. Every scene compiles, materializes, resets at its qualified
  deterministic default spawn, steps, and writes an actual low-resolution 3D
  Genesis overview. Structural-diversity signatures
  exclude seed/ID, colour/lighting, and sub-threshold coordinate changes; the
  report proves per-stratum minima and compatible pairwise coverage. This corpus
  remains disjoint from validation, future-qualification, and challenge suites.
- The same synthesis report derives signed house-to-road grade from materialized
  datums rather than requested tags. At least 600 scenes place the house at a
  positive macro grade of at least `1 degree`. At least 100 scenes occupy each
  of the `1-5 degree`, greater-than-`5`-through-`15-degree`, and
  greater-than-`15`-through-`30-degree` bands, including at least 20 in the
  `27-30 degree` near-maximum band. These are generator-coverage targets, not a
  statistical prevalence claim. Every steep scene records whether the elevation
  is resolved by continuous slope, steps, terraces, retaining structures, or a
  composition of them and supplies the resulting robot task outcome.
- Every distinct generated model/assembly family and imported LOD/proxy has a
  current digest-bound visual-inspection record covering actual runtime 3D
  model views, geometry/collision/task overlays, and resolved defects. Every
  object batch plus the final reference and business scenes has the required
  independent second review.
- Regenerating a scene with the same seed and versioned inputs produces the
  same ordered manifest, stable semantic identifiers, canonical resolved-USD
  stage inventory and sidecar digests, and geometry within documented numerical
  tolerances. USDC byte identity is not required when incidental binary metadata
  differs; the semantic stage inventory is.
- A checked-in fixed-seed suite collectively demonstrates every required scene
  family: house fronts, front gardens and lawns, mature trees and other
  vegetation, nearby cars, surrounding buildings and neighbourhood context,
  walls, side entrances, rear extensions, rear or neighbouring houses, doors,
  windows/panes, clutter, stone/concrete/dirt and other mixed ground materials,
  elevation changes, irregular ground, steps/stairs, and garden surroundings.
- Fixed profiles derived from the Dublin references cover a raised-basement
  terrace, zero-setback bay-window frontage, occupied shallow drive, high-wall
  narrow-gate site, dense-hedge frontage, and mixed lawn/driveway terrace row.
- Fixed profiles derived from the Tralee references cover a mature-tree gravel
  lot, adjacent occupied drives, wide gated semi-detached drives, car-occluded
  hardstanding, multi-glazed bungalow, hedge-partitioned bungalow, and
  topiary-dense pedestrian-gate site.
- Fixed neighbourhood profiles derived from the Dublin and Tralee street
  references collectively cover an enclosed close or estate court, a marked or
  bus corridor, a dense inner-urban street, a public-green edge, a curved estate
  road, an open-land or other bounded non-residential edge, a bungalow estate,
  and a mature tree-lined street.
- Fixed backyard profiles cover narrow side access with reverse-only retreat,
  split levels, rear extension/conservatory geometry, family clutter,
  utility/outbuilding density, mature-tree soft ground with no valid base pose,
  and shared/rear-lane boundary enforcement.
- Generated scenes contain coherent navigation and cleaning tasks, including
  reachable and unreachable panes, at least one valid window approach route,
  meaningful obstacles or exceptions, and a safe in-region completion pose.
- Window panes include deterministic policy-visible appearance variants from
  clean/ordinary soiling through multiple abnormal-soiling severities,
  including localized adhered contamination such as bird-dropping-like
  deposits. Versioned truth records pane identity, pane-frame regions, severity
  and expected ordinary-reclean versus `extra_scrub_required` intent. Actual
  Genesis camera comparisons must prove the variants are visually expressed;
  tags alone do not count. This supplies later model/evaluation data and does
  not claim detailed dirt-removal physics or real cleaning quality.
- Representative neighbourhood seeds place the active property inside a
  coherent street and adjacent-lot context while labeling public roads,
  footpaths, neighbouring property, and non-target buildings outside the
  autonomous work region.
- Scene validation rejects intersections, unsupported/floating assets,
  invalid polygons, out-of-bounds placements, unusable required access, and
  missing semantic or ground-truth references with stable reason codes.
- Composition validation proves acyclic single-parent aggregate/region trees,
  valid bounded window relationships and named anchors, coherent
  foundation/terrain and door/step/path interfaces, geometry-derived bounds,
  and data-only import of representative vehicle/clutter assets without
  semantic-kind-specific spatial or materialization code.
- Fixed nested-transform, architectural, imported-asset, mixed-interaction-role,
  and neighbourhood fixtures prove one semantic root per materialized geometry
  ID, complete child-prim ownership, no orphan prims, and unambiguous Genesis
  entity/subgeometry-or-visual mappings even when context is batched. Resolved
  USD and Genesis transforms, bounds, geometry/asset digests, materials,
  visibility, collision roles, and rendered identity agree with neutral truth
  within declared tolerances.
- An oriented neutral box exported as `UsdGeom.Cube` retains native Genesis box
  collision and matches the existing `gs.morphs.Box` path for pose, dimensions,
  contacts, reset behavior, rendering, and measured build/step cost. The adapter
  may keep shared geometry-form native-primitive loading, but no semantic object
  may bypass the compiled USD/sidecar contract.
- Stage validation rejects missing/extra prims, non-reversible or colliding prim
  paths, stale/missing asset references, unsupported USD features, material,
  render-purpose or collision/physics-declaration loss, and sidecar disagreement
  before policy use. A
  `KINEMATIC_VISUAL` prim cannot acquire rigid-body, collision, contact, or
  constraint state through stage import. Runtime parity proves it is owned by
  the Genesis kinematic solver as a `KinematicEntity` and is not a
  `RigidEntity`; disabling collision on a rigid entity is a failure, not an
  equivalent result.
- The evaluation set varies property topology, terrain, surface material,
  access width, slope/elevation, tree placement and canopy clearance,
  neighbourhood layout, vehicle placement, obstacle density, and clutter
  without relying on unseeded randomness.
- Coverage is derived from compiled geometry, relationships, materials, task
  state, and reviewed assets. Requested profile tags do not count when their
  predicates have no matching scene evidence.
- A neutral property suite runs at least 100 seeds per declared settlement
  family, and its compatible window and garden/site axes achieve complete
  pairwise coverage or record explicit capability-manifest exclusions.
- At least 12 immutable business-job handoff scenes span the required property,
  access, terrain, occlusion, clutter, and deterministic-change strata and
  expose the metric inputs required by the paper and PRD for unchanged M21-M22
  use.
- Generated-test coverage demonstrates that garden topology is not selected
  from a small finite set: region counts, adjacency graphs, shapes, materials,
  elevation bands, access connections, structures, vegetation, and clutter
  compositions vary independently within declared compatibility constraints.
- Window coverage is not satisfied by ten fixed meshes. Generated/property
  tests and a coverage matrix exercise the declared shape, subdivision,
  operation, depth, glazing, state, elevation, obstruction, and cleanability
  axes, including non-rectangular and multi-plane cleaning targets.
- Look-alike decorative-grid cases prove that exterior applied strips exclude
  and segment cleaning paths while between-glass or printed grids do not.
  Narrow residual regions produce structured skip/manual-review outcomes rather
  than paths that collide with a strip.
- Genesis can reset, step, and render representative generated scenes while
  preserving stable identifiers and simulator-neutral runtime contracts. The
  comparison report records neutral compilation, USD export/open, Genesis
  build/reset/step/render, memory, artifact size, and prim/entity/mesh/material
  counts for cold and warm runs. It separately records kinematic-solver and
  rigid-solver entity/geometry counts so reduced compilation/build time cannot
  be claimed while visual-only context still enters the rigid solver.
- Fixed-seed review scenes satisfy the realistic-rendering checklist across
  foreground active-property assets and bounded neighbourhood context. Fast
  and review profiles meet versioned measured budgets for mesh/texture memory,
  entity/triangle counts, build, step, and render cost; lowering visual LOD
  cannot change task semantics, collision outcomes, or cleanability geometry.
- Terrain acceptance seeds prove stability-relevant differences from a flat
  approximation across uneven grass, roots/depressions, gravel/dirt, sloped or
  cambered hardstanding, mixed hard/soft edges, and unequal stabilizer support.
  Neutral height/normal queries agree with Genesis terrain materialization and
  contact evidence within versioned tolerances; unsupported terrain fails
  explicitly rather than flattening.
- Visual-only neighbourhood context renders and retains semantic ground truth
  while contributing no rigid collision/contact/constraint state. Any context
  object intersecting a conservative robot/task envelope is rejected or
  promoted to `STATIC_COLLIDABLE` with a stable reason.
- An all-rigid versus tiered-materialization benchmark records cold/warm build,
  first render/reset, step, render, memory, and geometry/entity counts and
  demonstrates a material cost reduction without changing task-relevant
  collision or policy outcomes.
- Review artifacts make scene diversity and coverage inspectable; passing the
  gate does not claim photorealism, real cleaning quality, or sim-to-real
  perception transfer.

Integration dependency: M8 builds on M3's Genesis boundary and M7's local site
frame, semantic-region, approach-pose, and deterministic navigation contracts.
Scene grammar, export, rendering, and static geometry work may proceed while
`M3-R1` is open. Motion-dependent spawn/route/task execution evidence and
`M8-FINAL` cannot be accepted until `M3-R1/R6` accepts the complete robot,
mobility/articulation, bounded compliant-brush mode, runtime binding, and the
affected M5/M7 Genesis reruns. M8 semantic ground truth supports validation and
later model evaluation, but it does not itself authorize motion or replace
runtime safety gates.

### Milestone 9: Policy-Ready Simulation And Data Handoff

Branch slug: `feature/p0-policy-ready-simulation-handoff`

Goal: expose completed M8 worlds as deterministic, provenance-complete
observations and raw episode records that later ML milestones can consume
without importing Genesis or receiving evaluator-only oracle truth.

Integration dependency: schema/admission work may begin against the stable M3
boundary, but any M9 acceptance that executes or records chassis or mast motion
or cleaning contact requires accepted `M3-R1/R6`. A trace of an accepted
command, free-base velocity write, fake localization update, direct mast
endpoint assignment, or rigid/visual-only brush is not a qualified cleaning
episode.

Implement:

- An immutable environment factory request naming scene manifest, generator,
  OpenUSD exporter, canonical stage-inventory and sidecar digests, assets,
  renderer, terrain, Genesis/backend, sensor rig, robot and task revisions, plus
  the stable M8 spawn-candidate ID to instantiate. Omission uses the manifest's
  deterministic default and records the resolved ID in reset and trace
  envelopes; an unknown or incompatible ID fails.
- Simulator-neutral reset, observation, bounded-command, step, termination,
  fault and outcome envelopes over the existing M3 runtime boundary. Reset
  instantiates the selected qualified chassis transform and declared initial
  base velocity, mast/joint/stabilizer and operating-mode state without search,
  fallback relocation, or repair.
- Versioned sensor-rig observations with RGB, depth, semantic and normal
  channels where supported; camera intrinsics/extrinsics; site/robot frames;
  simulation timestamps; robot state; and source revisions. Exact simulator
  spawn/body transforms remain training/evaluator truth; policy observations
  receive only the policy-visible localization estimate and measured robot
  state. Sensor world poses derive from the instantiated robot transform and
  versioned robot-to-sensor extrinsics.
- Three physically separate data views: policy-visible observation,
  training-only paired ground truth, and evaluator-only task oracle. Tests prove
  that policy inputs cannot acquire oracle fields by serialization or adapter
  configuration.
- Stable object/window/pane/terrain/task identity across cameras and time,
  explicit missing/occluded/unsupported/stale states, and synchronized dynamic
  events.
- Append-only raw episode records aligning observations, bounded commands,
  command results, faults, environment revisions, events, and evaluator truth,
  with deterministic replay.
- Abnormal-soiling handoff that preserves the rendered appearance in policy RGB
  with synchronized supported channels while keeping class, severity,
  pane-local boxes and expected treatment in physically separate training/
  evaluator truth. Traces align that evidence with bounded reclean requests,
  deterministic acceptance/rejection and localized-execution/resource/terminal
  outcomes.
- A population catalog covering the M8 synthesis, development, validation,
  future-qualification and challenge reservations, including duplicate and
  near-duplicate detection without exposing sealed outcomes.
- Measured scene-load, reset, observation, step, render, recording, storage and
  replay throughput.
- A non-learning consumer demonstration that loads representative M8 manifests,
  executes bounded commands, records/replays episodes, and reconciles policy
  observations with separately held evaluator truth.

Data adequacy gate: `DQA-9` audits the union of common upstream requirements
from later DQA gates: provenance/revisions, frames/calibration/timestamps,
identity, labels and visibility/missingness, multi-view and temporal continuity,
terrain/support and dynamic truth, observation/action alignment, split leakage,
failure observability, effective diversity, and downstream derivability. It
does not claim that a particular model dataset is adequate; consumer-specific
DQA gates remain authoritative and may reopen M8 or M9.

Acceptance gate:

- Every registered M8 scene can be loaded and exercised through the neutral
  factory without policy/runtime Genesis imports.
- Equivalent requests and commands reproduce observation, event, outcome and
  raw-trace digests within recorded Genesis numeric/image tolerances.
- Every accepted M8 scene resets at its requested or default qualified spawn;
  repeated equivalent resets reproduce the spawn ID, complete initial robot
  state and ground-truth transform. Invalid IDs, robot-revision mismatches, or
  post-manifest clearance/support violations fail with structured reasons and
  never cause implicit relocation.
- The factory verifies neutral-manifest, USD stage-inventory, sidecar, asset,
  terrain, robot and Genesis compatibility before reset; stale or mismatched
  prim/entity/semantic mappings fail rather than being repaired at observation
  time.
- Calibration, frames, timestamps, semantic identities and environment
  revisions remain consistent across views and episode steps.
- Policy-visible records cannot serialize the exact simulator spawn transform
  or spawn-qualification oracle. Their initial localization estimate remains
  explicitly distinct and joinable to training/evaluator truth only through
  authorized stable scene/frame/time identity.
- Policy-visible records contain no task-oracle answers, privileged labels,
  expected outcomes, routes, targets or completion denominators.
- Later detector, grounding, reconstruction, terrain, estimator, VLM and VLA
  dataset builders can derive their inputs from versioned M9 records without
  changing M8 or reading hidden policy inputs.
- Population overlap, duplicate/near-duplicate leakage, missing channels,
  stale truth, misalignment and unobservable failures fail with structured
  reasons.
- The representative consumer, deterministic replay, throughput report and
  `just check` pass.

Integration dependency: M9 may define contracts while M8 is in progress, but
final acceptance requires `M8-FINAL` and its recorded 1,000-environment corpus.
M9 produces data sources, not model-ready datasets, trajectories, trained
models, learned policies or policy-quality claims.

### Milestone 10: Policy Contracts And Evidence Foundation

Branch slug: `feature/p0-policy-foundation`

The [M10 implementation guide](../development/tasks/m10-implementation-tracker.md)
explains the batches, experiment records, current development boundary, and
acceptance checks in concrete engineering terms. The robotic policy execution
tracker remains authoritative for batch status and dependencies.

Goal: establish the common state, evidence, proposal, provider, and result
contracts required by every oracle-backed and model-backed policy experiment.
The paper-capability closure matrix in the execution tracker remains the sole
human-maintained capability ledger; M10 does not create a duplicate checklist
or a placeholder end-to-end qualification runner.

Data adequacy gate: `DQA-10` checks that the exact observations, labels,
coordinate frames, timestamps, identities, traces, and existing proposal
examples needed by M10 are present and consistent before they shape canonical
contracts. A failure names the M1-M9 or unmerged-M10 source that must be fixed
and the derived results that must be regenerated.

Early model evidence: `MLP-10` runs real, deliberately small probes for 2D
perception, model-backed 3D/reconstruction, slow VLM reasoning, and fast
embodied action while contracts are still cheap to change. These probes may
fail and do not satisfy later capability milestones; they exist to expose model
I/O, data, latency, action, and provider constraints before stubs or oracle code
overdetermine the architecture.

Implement:

- Stable observation, belief, job, mission-context, policy-context, and proposal
  revision identifiers.
- Every output records the simulation time and state versions it came from,
  when it expires, which coordinate frame it uses, its confidence or bounded
  uncertainty, and which world changes would make it unusable.
- One typed API supporting semantic subgoals, spatial goals, trajectories, and
  bounded action chunks without forcing every model to use the same output
  representation.
- The provider-neutral request and provider-specific invocation boundary from
  [Decision 0010](../decisions/0010-model-request-envelope.md): exact source-state
  revisions, simulation-time validity, strict task-specific input payloads,
  detached large sensor inputs, allowed output limits, and separate request and
  invocation digests for paired model/baseline evaluation.
- A common provider interface for oracle, recorded/replay, stub-worker,
  deterministic, model-backed, and hybrid providers.
- Versioned experiment records that answer five separate questions: did the
  inference call run, was its output correct, did it change policy behaviour,
  did deterministic safety accept it, and did the autonomous job finish. The
  records identify the exact model, oracle, deterministic, replay, stub, or
  hybrid source without duplicating the paper-claim checklist.
- An audit and migration of reusable work from the unmerged
  `feature/p0-model-integration` branch; the repository must not retain competing
  proposal protocols.
- A standard experiment record stating the robotics responsibility and business
  hypothesis, exact model weights and license, data and splits, whether and how
  the model was trained or adapted, checkpoint-selection rule, compute and
  latency, baselines, ablations, and effects on robot decisions and job results.
- A frozen list of the navigation and alignment/cleaning tasks and conditions
  that later models must genuinely own for the paper's P0 claim. Later failure
  may reopen data or implementation work, but it cannot silently remove a
  failed task or condition from that commitment.

Acceptance gate:

- Every proposal identifies its source observation/state revisions, validity
  horizon, provider/model revision, assumptions, and predicted outcome.
- A semantic subgoal is not executable until grounded; a spatial goal does not
  authorize an unknown path; trajectory/action output cannot grant open-ended
  actuation.
- JSON- or Pydantic-valid model output is not evidence that the model is
  accurate or useful; measured model and robot-behaviour results are required.
- Every `MLP-10` probe executes a real model/weight or hosted model response,
  records failure as evidence, and produces at least one concrete contract or
  data-plan conclusion. A replay or stub cannot satisfy the probe.
- The frozen list of model-owned tasks includes image-space perception, a
  model-backed 3D/reconstruction path, persistent update, slow reasoning, and
  fast embodied action for at least one navigation or local-obstacle-response
  responsibility. Under [Decision 0011](../decisions/0011-deterministic-mounted-cleaning-execution.md),
  mounted-cleaning model work ends at target, anomaly, visibility, contact, or
  completion evidence and cannot own the physical cleaning trajectory.
- Raw images, credentials, and unstructured model reasoning are absent from
  persistent proposal and evaluation records.
- Fixed fixtures serialize deterministically; missing, failed, unsupported, and
  deferred evidence remains explicit; oracle evidence cannot satisfy a
  model-backed requirement; and `just check` passes.

### Milestone 11: Oracle Closed-Loop Reference Policy

Branch slug: `feature/p0-oracle-policy-loop`

Goal: implement the complete persistent policy loop against oracle-backed world
evidence before individual fields or decisions are assigned to models.

Data adequacy gate: `DQA-11` validates the diversity, consistency, identity,
timing, frame, task-denominator, dynamic-event, and failure evidence entering
the reference loop. One deterministic M8 environment or one happy-path replay
cannot pass. Failure routes to M8, M10, or the earliest owning runtime/job source.

Implement:

- A revisioned simulator-neutral world belief covering localization, semantic
  site regions, terrain/surfaces, persistent objects, windows/panes, protected
  objects, routes/base poses, visibility, completion evidence, and disturbances.
- Field-level provider ownership so oracle, deterministic, sensor/configuration,
  and later model-backed fields can coexist explicitly.
- Persistent identity and association outcomes for create, match, merge, split,
  retire, and ambiguous observations without silently changing the job
  denominator.
- Evidence dependencies and targeted invalidation for route, base, reachability,
  visibility, stabilizer, collision, and completion conclusions.
- Policy history containing active proposal, expected outcome, progress, recent
  failures, slow-context revision, and bounded recovery budget.
- The priority-ordered closed-loop update, interrupt, execution-feedback,
  replanning, and replay behaviour from the robotic policy architecture.
- A deterministic reference policy that completes normal selection,
  navigation, stabilization, alignment, cleaning, retraction, and safe finish
  through the M10 proposal boundary.
- Dynamic reference outcomes for obstruction, occlusion, localization loss,
  contact, stability/load change, resource failure, model unavailability, and
  recovery exhaustion.

Acceptance gate:

- A fixed multi-window job completes without routine human decisions, and every
  decision references the belief, job, mission, and policy-context revisions
  that produced it.
- Equivalent observation/result streams reconstruct the same world belief,
  policy state, job state, and ordered event stream.
- Dynamic changes invalidate affected evidence before it can authorize further
  action while preserving unrelated identities and completed work.
- Interrupt priority preserves all existing runtime and safety invariants and
  cannot enter an unbounded recovery loop.
- Policy code remains simulator-neutral, fixed normal/dynamic replays pass, and
  `just check` passes.

The accepted reference policy is an executable specification, oracle upper
bound, regression baseline, and trajectory source. It does not satisfy any
model-backed capability or autonomous-completion claim. After this gate, extend
it only for an attributed deterministic-policy defect or required baseline—not
to replace delayed model work.

### Milestone 12: First Realistic Evaluations

Branch slug: `feature/p0-first-realistic-evaluations`

Goal: make provider impact measurable and assign actual model ownership one
belief field or policy responsibility at a time.

Data adequacy gate: `DQA-12` validates paired oracle/candidate inputs, revision
alignment, missingness, comparison coverage, and absence of oracle leakage
before paired comparisons or active-ownership results are interpreted. Failure routes to M10-M11 or
the provider-specific data source.

Implement:

- Paired provider-impact comparison for belief fields, persistent identities,
  slow-policy context, and fast-policy proposals. Candidate output is
  comparison-only in this path and cannot control execution.
- Separate capability delta, downstream-decision delta, deterministic
  authorization delta, and expected job-effect records.
- Versioned configuration assigning actual provider ownership by field, semantic
  class, policy responsibility, and evaluated operating slice.
- Quality-evidence revision and expiry requirements for assigning a model
  provider.
- Explicit stop, skip, intervention, fallback, and autonomous-incomplete
  behaviour when an active provider is unavailable or invalid.

Acceptance gate:

- Comparison-only output cannot influence execution and remains independently traceable
  from oracle output.
- Switching one field or policy responsibility does not switch unrelated state
  implicitly.
- Model ownership without matching current qualification evidence is rejected.
- A model-backed acceptance run cannot silently substitute oracle truth after
  provider failure.
- Fixed comparison/ownership fixtures and `just check` pass.

### Milestone 13: Model-Backed 2D Perception

Branch slug: `feature/p0-2d-perception`

Goal: replace image-space oracle observations with measured 2D perception for
task targets, terrain cues, obstacles, and protected objects.

Data adequacy gate: `DQA-13` audits the generated/exported frame dataset after
`DATA-1` and before model qualification. It covers provenance, label and
visibility correctness, calibration, diversity, balance, split leakage,
negative examples, degraded views, and downstream decision strata. Failure
routes to the relevant M8 renderer/generator/asset batch or `DATA-1`.

Implement:

- Deterministic train/development/held-out scene and frame manifests from M8
  perception/review rendering without seed or immutable-scene leakage.
- Camera calibration, semantic masks, boxes/keypoints, visibility, occlusion,
  and degraded-view ground truth.
- At least one measured specialized detector or segmenter for windows, panes,
  frames, open/obstructed state, and decorative obstacles, compared with a VLM
  or pointing provider where technically available. A general VLM alone does
  not discharge the paper's specialized 2D-helper hypothesis.
- Measured 2D evidence for terrain/surface classes, people, cars, animals,
  doors, steps/drops, hoses/cables, debris, and protected objects required by
  the same slice.
- Visibility-aware negative/unknown output, confidence calibration, and paired
  provider-impact reporting of changed target, route, stabilizer, and safety
  decisions.
- The broad scene-evidence responsibility may use one multi-task provider or
  explicitly linked provider sub-batches when `MLP-10` shows materially
  different models, datasets, or operating characteristics. Each provider keeps
  its own work-package evidence and slice metrics.

Acceptance gate:

- Held-out thresholds and error slices are specified before final held-out
  results are inspected.
- Window/pane results cover partial views, occlusion, reflections, decorative
  look-alikes, and water-spray or other declared degraded visibility.
- Protected-object false negatives, terrain false-safe cases, false target
  selections, and duplicate-target effects are reported separately from
  aggregate accuracy.
- 2D output alone cannot create stable identity, 3D collision truth, or
  stabilizer-safe truth.
- Dataset qualification, model artifacts, visual sample review, evaluation
  report, and `just check` pass.

Integration dependency: final M13 acceptance depends on the relevant M8
rendering, window, asset, terrain, and immutable-scene truth. Its harness may be
implemented earlier against fixed fixtures.

### Milestone 14: 3D Grounding And Persistent Task Identity

Branch slug: `feature/p0-3d-grounding`

Goal: ground selected 2D/model evidence into a common spatial frame and maintain
stable job identities across views and time.

Data adequacy gate: `DQA-14` validates multi-view calibration, transforms,
timestamps, spatial truth, identity continuity, occlusion/reappearance, and
association labels before 3D/identity qualification. Failure routes to M8,
M10-M11, M13, or the grounding export source.

Implement:

- A calibrated path from camera/model evidence to site/robot-frame points,
  poses, extents, surfaces, or conservative occupied regions.
- At least one genuine model-backed 3D path, such as learned depth, 3D object
  detection, multi-view grounding, or reconstruction-derived geometry, compared
  with deterministic projection/calibration as a separate baseline.
- Frame, transform, calibration, covariance/bounded uncertainty, timestamp, and
  source-view provenance.
- Grounding for pane geometry, protected objects, terrain/support queries, and
  candidate action geometry required by the evaluated slice.
- Model-backed multi-view and temporal association proposals for windows,
  panes, obstacles, and other persistent task objects.
- Deterministic binding of an accepted identity to job state without giving the
  model authority to mutate completion state or task denominators.

Acceptance gate:

- Held-out pose, extent, surface, frame, uncertainty-coverage, and occlusion
  results meet predeclared thresholds.
- Coarse evidence remains conservatively coarse rather than acquiring false
  precision.
- Missed, duplicate, identity-switch, merge/split, retirement, and reappearance
  outcomes are measured and traced to job effects.
- Multi-camera and temporary-occlusion cases preserve one identity or record
  explicit ambiguity.
- Grounding, association, downstream authorization, replay, and `just check`
  tests pass.

### Milestone 15: Reconstruction, Localization, And Dynamic World Model

Branch slug: `feature/p0-spatial-world-model`

Goal: maintain the progressively refined spatial world model required for
localization, collision queries, traversability, window discovery, and dynamic
replanning.

Data adequacy gate: `DQA-15` validates camera trajectories, temporal continuity,
spatial/dynamic truth, loop/relocalization cases, changed-object events, and
policy-query coverage before representation selection or reconstruction
qualification. Failure routes to M8 dynamic/rendering truth, M11 identity, or
M13-M14 observation/grounding sources.

Implement:

- A fixed benchmark comparing the smallest credible occupancy, SDF, point-cloud,
  mesh, radiance-representation, or hybrid candidates against policy-relevant
  query requirements and runtime budgets.
- At least one learned depth/reconstruction candidate and one geometric or
  classical baseline in that benchmark. Perfect simulator depth or oracle
  geometry cannot be the only reconstruction input in a model-backed claim.
- A decision record selecting the initial representation or staged hybrid based
  on localization, collision, traversability, pane geometry, visibility,
  association, update, uncertainty, memory, and performance evidence rather
  than visual quality alone.
- Initialization, incremental reconstruction, localization, relocalization,
  drift, map-consistency, and task-query behaviour.
- An explicit ownership map stating which selected learned or hybrid provider
  materially produces reconstruction/localization outputs and which operations
  remain deterministic fusion or query logic. Oracle geometry and perfect
  simulator depth remain baseline-only in the qualified model path.
- Online model-evidence-driven updates for doors/gates, vehicles/bins, people,
  vegetation, clutter, visibility, and other supported occupied-site changes;
  policy-visible change detection cannot read scripted change events or
  evaluator truth.
- Stable identity retention and targeted policy-evidence invalidation after
  observed changes.

Acceptance gate:

- Candidate representations are compared on equivalent fixed observations and
  unsupported cases remain explicit.
- The selected qualified path contains material learned responsibility for the
  reconstruction/localization output declared in M10. A geometric-only result
  remains a baseline and cannot silently close that model-backed requirement.
- Held-out localization, drift, relocalization, geometry/query, update-latency,
  memory, and runtime results meet predeclared thresholds.
- Unlocalized, inconsistent, stale, or insufficiently certain map state cannot
  authorize autonomous navigation.
- A changed route, base, target visibility, or reachability conclusion becomes
  unusable before replanning while unrelated job evidence remains stable.
- Fixed replay reproduces policy-visible outputs within documented tolerances,
  dynamic policy scenarios pass, and `just check` passes.

Integration dependency: M15 consumes M8's qualified dynamic events and spatial
truth plus M14's grounding and identity contracts.

### Milestone 16: Model-Backed Terrain And Support Estimation

Branch slug: `feature/p0-terrain-estimation`

Goal: supply model-derived terrain, traversability, and stabilizer-support
evidence without moving deterministic route, support, or stability authority
into a model.

Data adequacy gate: `DQA-16` validates terrain-family diversity, geometry and
material truth, route/support footprints, mixed transitions, unequal support,
uncertainty cases, and class/decision balance before terrain qualification.
Failure routes to M8 terrain/task truth or M13-M15 perception/spatial sources.

Implement:

- Fused terrain class, geometry, slope/cross-slope, roughness, traction or
  soft-ground risk, route traversability, and support suitability.
- Separate chassis-route and stabilizer-footprint evidence.
- Conservative uncertainty, freshness, unsupported-terrain, and model-failure
  behaviour.
- Deterministic integration with site-boundary, route, base-placement,
  stabilizer, and M4 stability gates.
- Terrain-stratified downstream policy evaluation on M8 terrain profiles.

Acceptance gate:

- Results cover hard, soft-risk, uneven, sloped/cambered, mixed-transition,
  step/drop, and unequal-support cases in the declared operating slice.
- False-safe route and support outcomes are reported separately from aggregate
  terrain classification accuracy.
- Missing, stale, or uncertain model evidence cannot override deterministic
  support or stability rejection.
- Held-out terrain, route, stabilizer, policy, and `just check` tests pass.

### Milestone 17: Completion, Wind/Contact, Hose, And Water Estimation

Branch slug: `feature/p0-task-estimators`

Goal: replace the remaining task and disturbance oracles needed to evaluate the
paper's completion, wind, water, and hose claims.

Data adequacy gate: `DQA-17` separately validates completion sequences,
wind/load/contact time series, and hose/water state-transition data, including
failure examples, temporal alignment, denominators, and downstream policy
effects. Completion data spans clean controls and multiple abnormal-soiling
severities, including localized adhered contamination, occlusion and relevant
lighting/viewpoint variation. Failure routes to M4/M5/M6, M8, M9, or the
corresponding collection/export source; one adequate estimator dataset cannot
mask another inadequate one.

Implement:

- A visual, reconstructed, or hybrid cleaning-completion estimator compared to
  the existing geometric reference, returning percentage, gaps, abnormal-
  soiling evidence, complete/review or one axis-aligned pane-local-box
  additional-cleaning proposal with at most 25% cleanable area and
  `repeat_count` of one or two, optional `extra_scrub_required` treatment intent
  for localized adhered contamination such as bird droppings, confidence, and
  provenance.
- At least one measured sensor-fusion or learned wind/load/contact estimate for
  the evaluated policy slice, or an explicit evidence-backed unsupported result
  identifying the sensor/capability required later.
- An explicit separation between configured or directly observed hose/water
  fields and model- or estimator-owned anchor, connected/detached state,
  length/slack or reachable region, route interaction, drag/tension/snag
  evidence, and water source/level/flow fields for the evaluated slice.
- Policy consequences for false completion, wind under-reading, contact loss,
  hose snag/drag/wrap, disconnection, low flow, and exhaustion.

Acceptance gate:

- Completion evaluation reports error, false completion, false or missed
  additional-cleaning requests, box/area/repeat-count error, uncertainty, two-
  pass/resource-budget effects, and downstream job outcomes without claiming
  real dirt or streak quality.
- Wind/load evaluation covers mean/gust, ramp/step, reversal, under-reading,
  delay/staleness, contact loss, and support disturbance; false-safe
  under-reading and detection latency are first-class metrics.
- Hose-connected and tank-reserve jobs have reproducible evidence-backed
  reachability, resource, recovery, and exhaustion outcomes.
- Every inferred hose/water field has model/provider work-package evidence, and
  the policy-visible path cannot read evaluator-only task truth.
- Models cannot directly mutate pane state or override resource/stability gates.
- `UNSUPPORTED` closes an experiment but cannot pass a model capability required
  by the frozen M10 operating slice. The milestone remains failed/blocked until
  the capability is implemented or the implementation plan and paper are
  explicitly re-scoped.
- Held-out estimator artifacts, policy scenarios, and `just check` pass.

### Milestone 18: Slow VLM/Omnimodal Reasoning Policy

Branch slug: `feature/p0-slow-vlm-policy`

Goal: implement and evaluate the slower model path for site/job interpretation,
human instructions, target priority, exceptional planning, and recovery context.

Data adequacy gate: `DQA-18` validates instruction/scene/job episodes,
ambiguities, counterexamples, priority conflicts, recoveries, context revisions,
and outcome labels before VLM qualification. Failure routes to M8 scenario
coverage, M11 policy-event construction, or the slow-context data pipeline.

Implement:

- A structured slow-context contract covering targets, priorities, constraints,
  recovery alternatives, assumptions, scope, validity, and ambiguity.
- A deterministic baseline for instruction grounding, target ordering, and
  exception/recovery choices.
- At least one versioned VLM/omnimodal provider consuming selected visual,
  world-belief, robot, job, policy-history, and instruction context.
- A complete model work-package record, including weights/provider, license,
  data revision, prompting or adaptation method, checkpoint selection where
  applicable, inference compute/latency, actual deterministic baseline, oracle
  upper bound, and business-effect measures.
- Structured mission-constraint proposals; free-form text never directly
  constrains or authorizes motion.
- Paired provider-impact and active-ownership evaluation of instruction,
  planning, scene-change, ambiguity, latency, invalid-output, and
  provider-failure behaviour.

Acceptance gate:

- Slow context identifies its source revisions and becomes invalid when its
  assumptions change.
- Ambiguous or unsafe instructions request clarification and cannot override
  deterministic safety or site-boundary authority.
- Held-out instruction, prioritization, exception, recovery, scene-change, and
  downstream job outcomes meet predeclared thresholds.
- Model explanation or chain-of-thought-like output is not required for
  authorization or evaluation.
- Replayable non-secret request metadata, evaluation artifacts, and
  `just check` pass.

Concurrency: M18 may begin after M11-M12 and relevant M8 fixtures; it does not
need to wait for the final fast-policy representation decision.

### Milestone 19: Fast Embodied Action And Cleaning Supervision

Branch slug: `feature/p0-fast-embodied-policy`

Goal: select and evaluate bounded model-backed action generation for latency-
sensitive navigation and local obstacle response, plus model-backed target and
supervision evidence around deterministic mounted cleaning, without reducing
embodied policy to LLM tool calling.

Data adequacy gate: `DQA-19` validates embodied trajectories after `FAST-1`
defines the action representation. It covers observation/action alignment,
history, action rates and limits, demonstrations, negative/unsafe actions,
contact/recovery transitions, scenario diversity, and held-out leakage. Failure
routes to M8, M11, M13-M17, or the trajectory-generation/collection source.

Embodied data: `TRAJ-1` creates the model-ready temporal data required by the
selected representation before `DQA-19`. It includes navigation and local-
obstacle actions plus alignment targets, deterministic cleaning/contact
execution, interruption, recovery, anomaly, completion, negative, and unsafe
sequences; observation/action history; train/development/held-out splits; and
trajectory/checkpoint provenance. Deterministic cleaning actions are context
and labels for supervision models, not model action targets. The fast mobility
policy cannot work around missing trajectories by moving its substantive action
choice back into deterministic code.

Implement:

- An equivalent fixed benchmark of semantic/spatial goals, trajectories, and
  bounded action chunks where each is technically credible for navigation or
  local obstacle response, plus target/evidence representations for mounted-
  cleaning supervision.
- A decision record selecting representation, observation context, horizon,
  cadence, termination, authorization, and runtime limiting behaviour per
  responsibility rather than selecting one universal action form.
- A selected VLA, learned local policy, or measured hybrid for navigation and
  local obstacle response.
- Model-backed or measured hybrid pane-pose/alignment-target refinement and
  obstruction, accident, visibility, contact, completion, stop, reobserve, or
  single-box additional-cleaning proposals inside the declared operating slice.
  The box is pane-local, covers at most 25% of cleanable area, requests one or
  two repeats, and may carry `extra_scrub_required` for localized adhered
  contamination.
- The M5 deterministic executor remains the sole owner of mounted alignment,
  contact acquisition and maintenance, coverage movement, water control,
  interruption handling, and retraction. Model work cannot emit mast or
  cleaning-head trajectories/action chunks or claim motion ownership by
  endorsing the geometric reference trajectory.
- Observation/action history, slow-context input, expected progress, visibility
  loss, contact, latency, interruption, and deterministic fallback behaviour.
- A complete model work-package record covering model/weights/license,
  trajectory data and splits, frozen/fine-tuned/trained status, objective and
  checkpoint selection, training/inference compute, cadence/horizon, actual
  deterministic policy baseline, oracle upper bound, ablations, and business
  effects.

Acceptance gate:

- Representation candidates are compared on equivalent tasks using the same
  deterministic runtime authority; unsupported candidates remain explicit.
- Held-out navigation covers route, narrow access, obstacle, boundary, terrain,
  latency, and dynamic response.
- Held-out mounted-cleaning supervision covers target error, anomaly and
  obstruction detection, visibility/contact evidence, coverage/completion
  error, abnormal-soiling region error, false or missed
  stop/continue/complete/additional-cleaning outcomes, latency, budget
  exhaustion, box-area and repeat-count rejection, and downstream effect on the
  deterministic executor.
- Unsafe-proposal rejection, false-safe acceptance, policy failure, and physical
  safety violation remain separate metrics.
- For mobility responsibilities, changing the model output can change the
  proposed/executed action. For mounted-cleaning supervision, changing the
  model evidence can change the accepted target or deterministic
  start/stop/reobserve/skip/review/additional-cleaning decision, including the
  bounded pane-local box and one-or-two repeat count, but never the physical
  cleaning trajectory. A model that only paraphrases deterministic evidence or
  decisions does not satisfy the fast-policy gate.
- Timeout or low-confidence output cannot leave persistent actuation, and all
  M1-M7 safety invariants remain independent of the model. M3/M5/M7
  Genesis-motion acceptance must be current; a model policy cannot qualify
  against fake localization or direct actuator-state assignment.
- Decision record, evaluation artifacts, and `just check` pass.

Concurrency: M19 contract and oracle-belief experiments may begin after M11-M12.
Final model-backed acceptance consumes the M13-M17 belief fields and estimators
required by its declared slice.

### Milestone 20: Integrated Model-Backed Robotic Policy

Branch slug: `feature/p0-model-backed-policy`

Goal: integrate qualified model-derived world belief, slow reasoning, fast
embodied action, deterministic job state, and authoritative runtime safety into
one inspectable policy system.

Data adequacy gate: `DQA-20` validates that the integrated business-suite subset
has complete, mutually compatible revisions for every active model field and
policy responsibility, with sufficient cross-capability and failure coverage.
Failure routes to the earliest M8-M19 owner; oracle filling and silent provider
downgrade are prohibited.

Implement:

- A model-derived-belief/deterministic-policy variant that isolates perception
  and world-model quality.
- Independently switchable deterministic, slow-model-only, fast-model-only, and
  combined slow/fast policy variants where technically meaningful.
- Explicit provider ownership for every policy-critical belief field and policy
  responsibility in the declared operating slice.
- Paired oracle/provider comparison for evaluation only; no undeclared oracle
  input in the autonomous decision path.
- Dynamic interruption, recovery, model disagreement/failure, latency, and
  human-instruction cases.
- Reconciliation from capability-level and downstream decision errors to job,
  safety, intervention, coverage, water, and time outcomes.

Acceptance gate:

- Every variant and run manifest identifies exactly which fields and policy
  responsibilities are oracle, deterministic, sensor/configuration, or
  model-backed.
- The combined variant meets the minimum model-ownership map frozen in M10. A
  hybrid cannot pass by delegating every substantive decision/action back to
  deterministic code or by narrowing the operating slice after failures.
- Required provider failure produces the defined safe autonomous-incomplete
  outcome rather than oracle substitution or falsely successful fallback.
- The combined model-backed variant completes the declared fixed business-suite
  subset without routine human driving, target selection, alignment
  confirmation, or per-pane completion confirmation.
- The subset is the one preregistered from the M10 responsibility map. It cannot
  be narrowed, relabeled, or exchanged after integrated failures are observed.
- Dynamic and degraded cases stop, reobserve, replan, recover, skip, request
  intervention, or fall back without violating deterministic safety.
- Fixed-seed variant reports and `just check` pass.

Integration dependency: M20 depends on M13-M19 for the capabilities declared
mandatory by the P0 policy operating slice and on the corresponding qualified
M8 business scenes.

### Milestone 21: Integrated Reliability Evaluation And Improvement

Branch slug: `feature/p0-policy-reliability`

Goal: measure the complete combined model-backed policy, attribute every failed
autonomous attempt, and repeat owned remediation until a frozen candidate is
ready for the sealed 90% qualification.

Data adequacy gate: `DQA-21` validates the exact development and validation
suites consumed by each reliability cycle. It audits task eligibility,
denominators, mandatory-stratum quotas, labels/truth, revision compatibility,
duplicates/leakage, failure capture, and statistical adequacy. A model error may
reopen the gate; a data defect routes to the earliest owner and invalidates all
dependent datasets, checkpoints, candidate revisions, and evaluation results.

Implement:

- Freeze the autonomous-attempt contract and formulas for binary job success,
  pane completion, unfinished panes, falls/unsafe support, protected-property
  contact, boundary departure, terrain adaptability, autonomous travel,
  interventions, water exhaustion, action latency, and simulated completion
  time.
- Implement one executable evaluation/qualification entry point that consumes
  a versioned candidate and manifest, validates required evidence, retains every
  attempt outcome, returns non-zero for missing/failed/unsupported mandatory
  evidence, and emits the canonical per-attempt and aggregate result schemas.
- Define completion-eligible versus challenge-only jobs from task-oracle truth
  before policy execution. Solvable dynamic and recovery cases remain eligible;
  physically impossible/fault-only cases remain visible in a separate challenge
  suite.
- Freeze disjoint training, development, validation, and future-qualification
  generation/seed reservations. Qualification manifests and outcomes remain
  inaccessible during M21.
- Run oracle/reference, model-belief/reference-policy, slow-only, fast-only, and
  combined variants where defined by M20 so every combined-policy failure can be
  localized rather than blamed on an undifferentiated model stack.
- Record exactly one externally initiated attempt per job-manifest/candidate
  pair. Bounded internal policy recovery remains inside that attempt; external
  retries, crashes, timeouts, missing results, provider loss, intervention, and
  safe autonomous-incomplete outcomes remain failures.
- Maintain an evidence-backed failure ledger with primary and contributing
  causes classified as scenario/truth, data/plumbing, perception/grounding,
  reconstruction/identity, terrain/estimator, slow reasoning, fast action,
  deterministic policy, runtime/integration, safety-authority, resource, or
  statistical/evaluation defects.
- Create a named remediation batch at the earliest owning milestone for every
  actionable failure cluster. Regenerate data, retrain or adapt models, select a
  new checkpoint, change policy/runtime logic where owned, rerun upstream gates,
  and preserve all prior regression strata.
- Repeat frozen candidate evaluation on development and validation data until
  the combined policy meets the M22 readiness threshold without oracle filling,
  human rescue, seed filtering, result relabeling, or operating-slice reduction.

Acceptance gate:

- The latest validation suite contains at least 100 unique completion-eligible
  jobs and at least 20 eligible attempts in every mandatory paper/PRD stratum;
  jobs may satisfy multiple strata.
- The combined paper-faithful model-backed candidate achieves at least 90%
  observed autonomous success overall and at least 90% in every mandatory
  stratum on both the current development and validation reports, with zero
  executed critical safety failures across completion and challenge suites.
- Every attempt reconciles to the task oracle, event stream, active provider
  ownership, terminal reason, and exactly one success/failure denominator entry.
- Reliability reports preserve abnormal-soiling severity/treatment slices and
  separately report missed/false reclean requests, invalid or inaccurate boxes,
  repeat-count and extra-scrub-intent errors, two-pass budget exhaustion and
  their downstream autonomous-completion effects.
- Every remaining failure has an explicit owner and disposition. No critical or
  repeated failure cluster is hidden under `unknown`, model uncertainty, or a
  generic timeout category.
- Oracle/reference results remain baselines and upper bounds; they cannot
  satisfy the threshold or rescue the combined-policy path.
- Final qualification manifests, outcomes, and seed selections have not been
  inspected or used for training, prompt selection, checkpoint selection,
  threshold tuning, or policy changes.
- Reproducible reports, regression artifacts, and `just ci` pass.

Integration dependency: M21 requires `M8-FINAL`, M20, and the minimum
model-backed responsibility/operating-slice decision frozen in M10.

The execution tracker's `REL-GATE` represents this repeated convergence loop;
it is not a single large PR. Each discovered repair is a separately named,
reviewable remediation batch at the earliest owner. The gate closes only after
all generated remediation batches and the readiness criteria pass.

### Milestone 22: 90% Autonomous Completion Qualification And Paper Evidence

Branch slug: `feature/p0-90pct-autonomous-qualification`

Goal: execute a sealed first-attempt qualification of the frozen combined
model-backed candidate, prove at least 90% autonomous completion across the
paper-faithful operating domain, and close every manuscript claim against the
result.

Data adequacy gate: `DQA-22` runs after candidate, protocol, and suite freeze but
before result inspection. It verifies at least 100 unique completion-eligible
jobs, at least 20 eligible attempts per mandatory stratum, a separately declared
challenge suite, immutable task truth and denominators, absence of train/dev/
validation/previous-qualification leakage, compatible revisions, and complete
per-attempt observability. Failure invalidates the freeze and routes to the
earliest M8-M21 owner.

Implement:

- Bind the M21 executable qualification entry point to, preregister, and freeze
  the candidate software, policy, provider ownership,
  model weights/checkpoints, prompts, thresholds, parameters, simulator,
  generator, assets, task manifests, strata, run command, aggregation code,
  confidence-interval method, and missing-result treatment.
- Execute each completion-eligible and challenge manifest exactly once for the
  frozen candidate. Do not selectively rerun failures or replace missing output.
- Produce per-attempt records, observed success rates, 95% confidence intervals,
  mandatory-stratum tables, challenge outcomes, full paper metrics, ablations,
  failure attribution, latency/resource distributions, and a reproducibility
  bundle containing every non-secret revision and command.
- If qualification fails, publish and retain the failed result, move that suite
  into regression data, route remediation back through M21 and the earliest
  owning milestone, and preregister a fresh never-inspected qualification suite
  for the next candidate. Never tune and requalify on the same sealed suite.
- After the threshold passes, audit every paper claim and map it to the
  qualification result, baseline/ablation, limitation, proposed design, or
  explicitly future work.

Acceptance gate:

- The combined model-backed candidate records at least 90% successful autonomous
  completion overall and at least 90% in every mandatory stratum.
- Qualification and challenge runs contain zero executed critical safety
  failures under `AUT-010`. Safe rejection remains distinct from physical
  failure, but counts as unsuccessful completion for an eligible job.
- Every eligible manifest contributes exactly one attempt. Manual fallback,
  post-start intervention/approval, required-provider failure, timeout, crash,
  missing result, false completion, resource/time overrun, or failure to reach
  the safe terminal state cannot count as autonomous success.
- The published report includes raw numerators/denominators and 95% confidence
  intervals. It describes an observed >=90% suite result unless the chosen
  statistical interval independently supports a broader population claim.
- Where abnormal-soiling cases are present in the frozen operating slice, the
  published results retain the preregistered severity/treatment slices and
  bounded-reclean failure metrics; they are not filtered or collapsed into
  nominal cleaning outcomes after result inspection.
- Re-running the published aggregation reproduces all tables from immutable
  per-attempt records; no result is filtered, relabeled, or supplied by oracle.
- The paper reports all listed metrics and makes no physical-readiness, real
  cleaning-quality, or sim-to-real claim.
- `PAPER-1`, the complete qualification command, and `just ci` pass.

Integration dependency: M22 requires M21 readiness, `M8-FINAL`, M20, and the
minimum model-backed responsibility/operating-slice decision frozen in M10.
Moving a capability to P1 requires an explicit paper, PRD, and implementation-
plan revision before its qualification data is inspected. A failed result does
not create permission to shrink the operating domain, alter task eligibility,
or replace model-backed evidence with an oracle result.

## 6. Feature Tactics

### 6.0 Robotic Policy

The [robotic policy architecture](./robot-policy/architecture.md) owns the
closed-loop policy information model, slow and fast policy responsibilities,
proposal representations, evidence invalidation, feedback, replanning, and the
traceability of paper capabilities into bounded implementation tasks. It does
not define the policy as an LLM tool-calling loop: semantic subgoals, spatial
goals, trajectories, and bounded action chunks remain candidate representations
behind deterministic runtime authority.

Implement oracle-backed policy behaviour first, then replace individual belief
fields or policy responsibilities through paired provider-impact comparisons,
explicit model-ownership assignments, and model acceptance evidence. A task
named only "replace the oracle with AI" is too broad to satisfy a milestone
gate.

The [robotic policy execution
tracker](../development/tasks/robotic-policy-execution-tracker.md) divides
Milestones 9 through 22 into 56 initial dependency-ordered ledger items: 55
delivery batches plus one iterative reliability-convergence gate. It classifies
foundation, data, decision, comparison, model-capability, integration,
evaluation, and qualification work so enabling work cannot be reported as
autonomous capability. The tracker also includes early real-model probes, an
explicit embodied-trajectory batch, sealed 90% qualification, and one data-
adequacy/upstream-remediation gate for every milestone. The tracker records
execution status; this plan remains authoritative for milestone scope and
acceptance.


### 6.1 Navigation And Semantic Boundary

Implement boundary enforcement separately from boundary inference:

1. Supply exact `stay_region` and `no_go_region` geometry from the scenario.
2. Prove deterministic path rejection, stop buffers, and uncertainty behavior.
3. Introduce a semantic reconstruction provider through the same geometry contract.
4. Evaluate inferred geometry against scenario ground truth without weakening enforcement.

Prompt or model compliance is never sufficient to authorize motion. Deterministic trajectory validation remains authoritative.

### 6.2 Window Selection And Sequencing

Begin with windows and panes already present in scenario ground truth. Implement reachability, selection, and sequencing against those objects. Replace ground-truth detection with pointing, perception, or reconstruction providers only after job behavior is reliable.

The first sequencing policy should remain inspectable. Prefer a simple cost function over a learned optimizer until scenario results show a material limitation.

### 6.3 Alignment

Represent alignment as a bounded target pose and approach vector. The alignment provider does not emit raw actuator power. Runtime validation owns:

- Proposal freshness and confidence.
- Joint and workspace limits.
- Swept-volume collision checks.
- Stability margin.
- Contact-speed and force limits.
- Abort and back-off behavior.

After the target pose and approach vector are accepted, the deterministic
mounted-cleaning executor converts them into yaw, elevation, and extension
references, reconciles progress to measured state, acquires contact, and backs
off or stops on invalidation. A model may refine the target evidence but does
not generate the mounted alignment trajectory.

### 6.4 Cleaning

P0 cleaning quality means geometric coverage and correct workflow, not
validated dirt removal. Record the cleaning-head path over pane geometry and
use it to determine coverage gaps and second-pass decisions. M3 supplies only a
coarse, compute-bounded compliant brush for contact execution. Detailed water
flow, dirt, streak, calibrated bristle/force behaviour, and real glass quality
remain physical validation work.

The cleaning executor is deterministic by architecture, not merely as an M5
baseline. It owns contact maintenance, coverage-path generation and tracking,
water timing, interruption handling, bounded back-off, and retraction after
`MAST_OPERATION` and the target are authorized. Model-derived anomaly,
visibility, contact, completion, and abnormal-soiling evidence may stop,
reobserve, skip, review, or request more deterministic cleaning for one pane-
local box no larger than 25% of cleanable area and a repeat count of one or two.
The executor chooses the safe interruption checkpoint, rejects an invalid box,
generates the extra coverage path, coalesces duplicate/overlapping requests
without increasing their repeat count, allows only one active box, and enforces
the two-pass and resource budgets. For `extra_scrub_required`, the executor
selects the versioned scrub pattern and owns internal scrub cycles, speed,
overlap, contact/force envelope, and water timing. The model chooses only the
bounded one-or-two-pass `repeat_count`; it cannot command brush strokes or mast
action chunks. See
[Decision 0011](../decisions/0011-deterministic-mounted-cleaning-execution.md).

### 6.5 Stability And Wind

Store feasibility parameters in versioned configuration rather than source-code constants. Every evaluation artifact should identify the parameter revision used. Unknown or estimated parameters carry uncertainty ranges and conservative defaults.

Use property-based tests for monotonic and invariant behavior, and fixed numerical fixtures for independently checked geometry and moment calculations.

### 6.6 Supervision And Recovery

P0 represents supervision as commands and scenario events rather than an operator application. Support pause, resume, abort, E-stop, exception approval, skip, manual fallback, and operator notes through typed runtime interfaces. A local or remote UI consumes these interfaces later without redefining authority.

### 6.7 Telemetry And Evidence

Use append-only structured events with stable event names and context identifiers. Mirror each emitted event to `structlog` for persistent JSONL application logs, including the deterministic event sequence and simulation timestamp. P0 stores application logs and deterministic runtime-event artifacts under `logs/`; the append-only event stream remains the reproducible evaluation artifact, with `runtime.run_started` marking each run boundary. A database, fleet service, dashboards, accounts, and retention service are P2 platform decisions.

### 6.8 AI/ML Providers

Use providers in this order:

1. Oracle provider using scenario ground truth.
2. Recorded/replay provider for deterministic regression.
3. Stub separately executed worker to validate serialization, latency, failure, and process boundaries.
4. Actual pointing, VLA, perception, or reconstruction experiment selected by measured capability gaps.

This ordering validates autonomous mission behavior before model quality is available while preserving the final safety boundary.

### 6.9 Procedural Residential Environments

Separate the neutral scene description from Genesis materialization. The
generator owns coherent site topology, semantic ground truth, difficulty
controls, and deterministic placement. The Genesis adapter owns simulator
entities, materials, contacts, and rendering. Policy code consumes the same
stable pane, approach-pose, obstacle, surface, and site-region contracts used
by hand-authored scenarios.

Prefer compositional grammars and constrained placement over unconstrained
random coordinates. A generated property should look and behave like a
plausible residential work site: surfaces connect, doors and gates remain
meaningful, terrain height changes are supported, clutter has an owning
surface, trees are grounded and participate in occlusion and clearance, the
active property sits inside a credible bounded neighbourhood, and at least one
required task remains executable. The acceptance
suite must cover the complete required asset and hazard catalog collectively;
each individual seed should contain a coherent subset appropriate to its
property layout and difficulty profile.

Do not implement garden diversity as a short enum of complete layouts such as
`LAWN`, `PATIO`, or `DRIVEWAY`. Compose a site from typed regions and explicit
relationships such as adjacent-to, contains, connects, borders, above/below,
and blocks-access-to. Counts and geometry remain bounded for validation and
runtime cost, but the grammar should permit new combinations without adding a
new hard-coded whole-site template. Record unsupported combinations and
generator limits in the versioned capability manifest.

Keep visual diversity distinct from physics claims. P0 may use parameterized
primitive or reusable low-detail assets with material and semantic variation.
Photorealistic domain transfer, production asset scanning, detailed vegetation
physics, deformable soil, accumulated water, and real-world terrain
calibration remain later measured work unless a model experiment demonstrates
a specific P0 blocker.

## 7. Cross-Cutting Definition Of Done

Every delivery milestone must:

- Preserve explicit function annotations under the configured Ruff rules.
- Pass formatting, linting, file-size, and deterministic test gates.
- Add unit tests for deterministic logic and integration tests for the delivered behavior.
- Use fixed seeds and record scenario parameters where stochastic behavior exists.
- Use simulation time rather than wall-clock assumptions in simulation workflows.
- Add or update canonical documentation when contracts or architecture change.
- Emit structured faults and rejection reasons rather than relying on formatted messages.
- Avoid committing secrets, runtime state, generated caches, large simulation output, or model artifacts.
- Include an executable demonstration or evaluation artifact for the feature delivered.
- Pass its owning `DQA-*` data-adequacy gate against the exact latest consumed
  data revisions. If error analysis reopens the gate, downstream acceptance is
  suspended until the earliest source defect is fixed, dependent artifacts are
  regenerated, and the gate passes again.

The canonical local quality gate is:

```bash
just check
```

Until the `Justfile` is implemented, use the equivalent commands documented in the [software stack](./stack.md).

## 8. Explicitly Deferred From P0

- Physical firmware and motor-controller implementations.
- Raspberry Pi packaging and board-specific integration.
- UART, USB serial, or CAN production transport.
- Native technician or remote-supervisor applications.
- Fleet platform, accounts, billing, databases, dashboards, and subscription services.
- Physical emergency-stop circuitry and hardware safety certification.
- Production CAD-to-dynamics derivation and parity automation.
- Hardware-in-the-loop and physical parameter calibration.
- Formal sim-to-real transfer validation.
- Photorealistic perception transfer unless a P0 model experiment demonstrates a blocking need.
- Detailed fluid, individual-bristle, calibrated brush-force, dirt-removal,
  streak, or cleaning-quality simulation beyond the coarse M3 contact model.
- Physical battery-runtime, water-capacity, weight, and one-person deployment validation.
- Customer-site privacy and production data-retention workflows.

These are not removed from the product. They remain P2 prerequisites for physical trials or commercial operation and should begin only when the P0 policy results justify them.

## 9. Priority Interpretation

Some physical behaviors are P2 requirements in the PRD while their contracts are necessary for P0 simulation. Apply this distinction:

- P0 implements Python contracts, simulated state, deterministic authorization, fakes, Genesis adapters, and policy behavior.
- P2 implements physical firmware, drivers, hardware transports, edge deployment, operator applications, and production services.

Autonomous pane selection is required by the P0 product gate even though learned perception will mature later. An oracle-backed autonomous selector satisfies the initial policy integration need; it does not count as evidence that real-world perception is solved. Learned providers replace the oracle through the same contract and receive their own capability evaluations.

## 10. Recommended Starting Point

Begin with Milestone 1 on `feature/p0-robot-runtime`. Stop the first implementation pull request at one bounded drive command flowing through the complete typed runtime path, plus rejection of the same command in unsafe modes. This establishes the state, time, command, environment, safety, and telemetry seams required by every later feature without prematurely building the full robot.
