# Glossary

The shared language of robot_cleaner. Read this before naming anything new.

The product, the code, and the documents must use one word for one concept. A
word chosen in a product document becomes a package name, a field, a route, and a
label on a screen; once it ships, two words mean the same thing in three modules
and the confusion is permanent. We name each concept once, here, and reuse the
same word everywhere. A document that invents a new word for one of these
concepts is wrong: the word is already in this file, or it is added here first.

## Why

This repository has paid for bad naming twice. Four words competed for one
assembled scene, and delivery ordinals stood in for capabilities, so that a batch
label became a noun in 49 task journals and in command names. Neither problem is
recoverable by explanation. Both are recoverable by saying one thing, once, and
then refusing the other three ways of saying it.

The vocabulary is pulled in three directions, and each direction is anchored to a
source the code has to agree with:

- **Residential construction** — Irish and UK house typology and its trade
  words: frontage, pane, bay, reveal, sash, casement, transom, mullion, dormer,
  setback, plinth, coping.
- **Robotics** — the machine and its parts: mast, cleaning head, stabilizer,
  brush, tuft, compliance, skid-steer.
- **Machine learning** — perception, reconstruction, grounding, proposal, belief,
  and the data a policy reads.

**The rule is anchored, not selective.** A term enters because an external source
uses it and the code has to agree with that source, not because it feels
important. The architectural half of the vocabulary is anchored to the
[Dublin and Tralee residential typology research](reference/README.md): that tree
is a corpus of terms, not decoration. A term enters this file because that corpus
uses it. A requirement enters the [product requirements](product/prd.md), never
this file.

This file defines. It does not prescribe scope, behaviour, or acceptance; those
belong to the document that owns the area.

There is exactly one glossary in this repository. A second copy becomes a second
answer, and then neither copy is the answer.

## The rule

**Domain** terms are the words this product and its code use. Use them in product
documents, in architecture documents, in code, and in field names when they name
that concept.

**Enums** are the closed value sets. They live together under Enums, with the
part that owns each set. A value is never a term of its own, and no value is
listed that the code does not already carry.

**Internal** terms are technical names for a *different* concept — not an alias,
not a synonym, not an "in code" stand-in for a Domain term. Use them in technical
documents and code only. If an Internal and a Domain term would name the same
concept, drop the Internal one and snake_case the Domain term. If they are
different concepts, keep both and say `Distinct from:`.

**One concept, one word.** A term names one thing; a thing has one term. A word
that could name two things is qualified by what it names, and the qualified forms
are the Domain terms: `pane surface` is a term, `workflow state` is a term,
`contact state` is a term.

**Nesting groups related terms.** A parent term is `###`; the terms that belong
to it are `####` under it. Nesting is a reading map of the vocabulary, not a
taxonomy, and not the package tree. Term headings are sentence case; identifiers
stay in backticks in the body, never in a heading.

**Definitions carry their anchors.** `In code:` names the type or module that
carries the term today, so the word can be found. `Distinct from:` names a
neighbour that is easy to confuse with it. *Introduced:* marks a term the tree
does not use yet; it is the settled name for something that is about to exist,
and it is the only way a term enters this file before the code does.

**Delivery codes are not names.** A milestone, delivery batch, or object batch
code is an Internal label for a moment in delivery. It is never a noun, never a
package name, never a field, and never a heading. Where a code named a
capability, Internal maps it to that capability's term. Where it named nothing,
it is deleted. `## Internal` → delivery code holds the complete map.

### The Don't say table

The definitions are for readers. The ban list is for the machine: it is checked
in documents *and* in code — identifiers, docstrings, backticks, paths — because
an unspecific word is as harmful as a class name as it is in prose.

- The section is a table: `Don't say | Say` header, separator, data rows, parsed
  until the next `##`. The table is data, not a rule of its own: adding a row is
  a content change, and the table only grows. Removing a row is a recorded
  decision, not an edit.
- **Every row bans the bare term. Qualification is the escape.** There are no
  home markers and no path scoping: a term banned in one document is banned in
  every document, and there is no "except here" column.
- The qualified forms are the Domain and Internal terms of this file, so the file
  already contains the escape. The table only says which bare word is not one of
  them.
- **A ban matches the word used as a whole name** — on its own, capitalised, as
  `pane_surface`, or in `def pane_surface()` — and never a word inside a longer
  compound, so a qualified compound passes without a per-directory allowlist. In
  prose the same rule holds: a permitted phrase does not flag the shorter banned
  word inside it, so `pane surface` and `mounting surface` pass while the bare
  noun does not.
- Group synonyms that share one Say on a single comma-separated row.
- The checker's own worked-example directory is excluded from the scan, so its
  `ref.md` may show both halves.

Two consequences, both of them the point:

1. This repository's own voice is subject to the table first. A document that
   calls a refusal a shorthand must instead say which decision is refused and
   why, and a document that calls a mechanism check by an unspecific word must
   name the check itself.
2. The bare-delivery-code row matters most here, because delivery codes were used
   as nouns for capabilities across dozens of task documents and in command
   names.

## Domain

The words this product and its code use.

### simulation

The part that produces scenes and runs them in a simulator. It owns the scene
content, the simulator adapter, the machine-readable hardware description, and
the exported OpenUSD stage, and it publishes the assembled scene to the parts
that consume it.

#### scene

One assembled residential scene: the scene spec for one property, the objects,
panes, terrain and task truth inside it, and the OpenUSD stage exported from it.
A scene is the unit that is generated, admitted, loaded, reset, rendered,
reviewed, and qualified as one row of a corpus, and it is identified by a scene
id and a content digest.

`In code:` `ResidentialSceneSpec`, built by `ResidentialSceneGenerator`.

`Distinct from:` site (the property inside one scene), simulator backend (the
running simulator that steps a scene).

#### simulation/scene

*Introduced:* the sub-part that owns the assembled scene and its content: the
scene spec, the objects, the panes, the terrain, the task truth, and the content
families below. Its own `infrastructure/` holds the geometry kernel, assembly,
the scene queries, and scene validation. It publishes the scene spec; nothing in
`policy/` depends on how that spec is turned into simulator entities.

#### simulation/infrastructure

*Introduced:* the sub-part that owns the simulator backend, its bindings,
prepared assets, rendering, and OpenUSD export. It is not a public import: no
other part imports it, and `simulation/scene` does not depend on it.

#### simulation/hardware-definition

*Introduced:* the machine-readable description of the machine the simulation
runs: the single hand-maintained URDF, the simulator-neutral brush and
elastic-mast mechanism contracts, and the mechanism checks that prove the wheels
turn under drive, the mast articulates and bends, and the brush compresses and
recovers. It is derived from [the hardware architecture](hardware/architecture.md);
where the two disagree, the document wins and the definition changes.
`single_pane.urdf` is a scenario fixture, not a second description of the
product.

#### simulator backend

The adapter that implements the simulator-neutral contracts for one physics
simulator: MuJoCo, with Genesis as the frozen reference until the migration
lands. It owns reset, stepping, and simulation time, and it exposes stable
semantic actuator, sensor, fault, and observation identifiers instead of its own
indexes.

`In code:` today the Genesis adapter under `simulation/genesis/`; the target is
`simulation/infrastructure/`.

`Distinct from:` scene (the content), hardware definition (the description of the
machine the backend loads).

#### scene assembly

The end-to-end flow from a [scene manifest](#scene-manifest) to a
[scene](#scene): profile selection, site topology, terrain, house shell, openings
and glazing, garden, dressing, neighbourhood context, and the
[OpenUSD stage](#openusd-stage). Each step has one input type, one output type,
and one persisted output.

`Distinct from:` [scene loading](#scene-loading) (the flow that puts an assembled
scene into a simulator).

#### scene manifest

The typed request that selects one scene and everything needed to reproduce it:
seed, profile, generator revision, asset catalogue revision, terrain, simulator
backend revision, sensor rig, robot revision, and task revision. Omission
resolves to the recorded default; the resolved value is recorded, and an unknown
or incompatible request is refused rather than repaired.

`In code:` the neutral manifest reference inside `EnvironmentArtifactBundle`.

#### OpenUSD stage

The exported Universal Scene Description for one scene, with its sidecar:
the semantic-id to prim mapping, the bounds, the visibility and collision roles,
and the prim-inventory digest. The OpenUSD stage is what a renderer, a review
run, and the backend load.

#### semantic id

The stable name of one scene object or pane, such as
`house.window.front.upper.centre.pane`. It is shared by the scene, the OpenUSD
stage, the runtime mapping, and a policy target, and it is never a simulator
index.

`In code:` `SceneObject.semantic_id`.

### residential scene content

The families a scene is composed from. Each is a content feature when it earns
its own review entry point, its own numbered decision, and enough material to
breach one document's line limit.

#### site

The property the robot works in: its lot polygon, the terrain footprint under it,
the stay region, the no-go regions, and the frame its coordinates use.
`T_site_sensor` is therefore the pose of a sensor in the site frame.

`In code:` `ResidentialSiteTopology`; `ResidentialSceneSpec.frame_id` defaults to
`site.local`.

`Distinct from:` [scene](#scene) (one scene is one site plus the neighbourhood
around it).

#### terrain and street base

The single scene-wide height field and the street-side content on top of it: road,
footpath, kerb, drain, verge, crossing, driveway, and the ground materials. A
scene has exactly one canonical terrain height map and one native terrain entity;
every other ground is a region or a sample of that map.

#### house structure

The shell of the building: walls, roof planes and ridges, fascia, soffit, gables,
foundation, chimney, gutters, and downpipes. It does not include the openings cut
into it.

#### openings

The apertures in the shell and the assemblies that fill them: doors, base
windows, frames, sills, lintels, reveals, mullions, and transoms, in their closed,
open, obstructed, or restricted conditions.

#### glazing

The glass itself and the assemblies that carry it: pane topology, pane
subdivision, glazing type, projection, operable leaves, and the pane surfaces the
robot can reach and clean.

`Distinct from:` openings (the aperture and its frame), [pane surface](#pane-surface)
(one cleanable rectangle of glass).

#### front garden

The strip between the house and the street: the front lawn, path, drive, low wall,
railing, hedge, garden gate, and the clutter in it. It also carries the frontage
grade, which is why it is where access and approach geometry meet.

#### backyard

The area behind the house: rear lawn, patio, shed, greenhouse, raised beds,
clothesline, compost, utilities, and the side or rear passage the robot has to
reach it through.

#### vegetation

Trees, hedges, shrubs, and planting, as low-resolution forms that stay
recognisable after decimation: trunk, root, branch, canopy, hedge, shrub, topiary,
and plant.

#### imported assets

Authored or third-party content the generator places rather than builds: vehicles,
bicycles, bins, planters, furniture, and similar objects. Each family carries its
catalogue id, source revision, licence, and source hash.

#### neighbourhood context

Everything outside the site that a camera or a route can see: neighbouring
houses, road and public-green edges, walls, street lamps, overhead wires, and
external clutter. It is what the robot must not mistake for its own site.

### residential form

The words the typology research uses for the shape of an Irish or UK house, its
openings, and its boundary with the street.

#### frontage

The street-facing boundary of a property and the elevation that faces it: the road
datum, the house-pad datum, the grade between them, and the width and composition
of what is visible from the street. Frontage grade is a first-class scene
parameter because it decides approach, access, and stability.

`Distinct from:` facade (the house wall itself), [setback](#setback) (how far the
facade sits back from the boundary).

#### setback

The horizontal distance from the property boundary to the house facade. Zero and
shallow setbacks produce the terraced street; deep setbacks produce the detached
house with a front garden.

#### pane

One sheet of glass in an opening, as a cleanable target. A pane has a plane, an
outward normal, a frame, and possibly a divider; when the frame physically
divides it, each cleanable rectangle is its own pane with its own semantic id.

#### pane surface

The cleanable rectangle of one pane: its plane, outward normal, bounds, and
accessibility, expressed in the site frame.

`In code:` `ResidentialPaneSurface`.

`Distinct from:` [pane](#pane) (the glass and its assembly), mounting surface (the
face a sensor or a bracket is fixed to).

#### bay

A window volume that projects out from the facade, with its own roof, cheeks, and
glazing. A canted bay projects on angled cheeks; a box bay projects square; a bow
bay projects on a curve.

#### reveal

The recessed return between the outer wall face and the window frame, measured as
a depth. It is why a pane plane sits behind the facade, and it is the part of an
opening that a brush cannot reach from outside.

#### sash

The framed leaf of a sliding window that moves in its own track, usually
vertically, usually in two parts. A sash slides; it does not swing.

`In code:` `VerticalSashMotionGeometry`.

#### casement

A single framed leaf hinged on one vertical edge and opening outward, bounded by a
restrictor stay. Side-hung and top-hung casements are the two variants the
generator produces.

`In code:` `CasementMotionGeometry`, `TopHungMotionGeometry`.

#### transom

A horizontal member that divides an opening into rows, and by extension the small
window above a door or above a fixed light.

#### mullion

A vertical member that divides an opening into columns. A mullion is structural
relative to the glass; a glazing bar is decorative and thinner.

#### dormer

A roof structure that projects from a pitched roof to give a window its own
headroom: its own cheeks, roof, and pane.

#### plinth

The exposed base course of a wall or of the house foundation —
`house.foundation.plinth` in the scene — that carries the wall above it and meets
the ground.

#### coping

The cap on top of a free-standing boundary or retaining wall, which sheds water
and finishes the wall. The front-garden generator tags it as `coping`.

#### garden gate

A hinged or latched leaf in a boundary wall, fence, or hedge, which opens onto the
front garden, a side passage, or the backyard. A garden gate is scene content; it
is not a check and not a decision point in software.

`In code:` `OperableGateState`.

### robot

The machine that does the work, and the parts whose behaviour the simulation has
to represent.

#### mast

The articulated telescopic carbon-fibre column that carries the cleaning head. It
has three degrees of freedom — yaw, elevation, and extension — and it is the
mechanism that reaches a pane. Chassis drive and mast operation are mutually
exclusive.

`In code:` `ElasticMastStageParameters`, `MAST_OPERATION`, the `mast.*` actuator
identifiers.

`Distinct from:` cleaning head (what the mast carries).

#### cleaning head

The assembly at the top of the mast: the brush, its backing, the rinse jets, and
the camera that watches the contact. It is positioned by the mast; it does not
move independently.

#### stabilizer

One of the two front crane-style legs deployed before mast operation. A stabilizer
carries measured support load; a stabilizer without contact is a refused mast
command, not a warning.

`In code:` `stabilizer.left`, `stabilizer.right`, and their contact sensors.

#### brush

The compliant cleaning element that presses against the pane and does the work:
the tuft array, its backing layer, and its contact parameters. The brush is a soft
body, not a rigid tool.

`In code:` `BrushParameters`, `BrushCapabilityMode`.

#### tuft

One bundle of bristles in the brush array, and the unit of the low-resolution
compliant brush. The brush is a tuft array because the contact it has to reproduce
is many small compliant contacts, not one flat pad. The visual-only form draws it
for appearance; the soft-contact form carries the array that compresses.

#### compliance

How far a part yields under load and how it recovers: the stiffness that turns a
contact force into a displacement, and the relaxation that lets the part return.
Compliance is a parameter of the brush and of the mast, and it is why a contact
cannot be replaced by a rigid collision shape.

`In code:` `stretch_compliance_m_n`, `bending_compliance_rad_n`,
`volume_compliance_m3_n`.

#### skid-steer

The drive abstraction of a four-wheel chassis whose left and right wheels share a
side: it turns by driving the sides at different speeds, so its yaw response needs
a measured gain rather than a kinematic description.

`In code:` `skid_steer_yaw_gain`.

#### contact

The physical touch between the brush and the pane, or between a wheel, stabilizer,
or chassis and the ground. Contact is measured as a force or a contact flag, and
its loss is a fault, not an absence of data.

#### water supply

Where the water on the brush comes from: a hose connection or the on-board tank
reserve, with a level and a flow. Reachability differs between the two, which is
why the supply mode is part of the job rather than a setting.

### policy

The part that decides what the robot does: job sequencing, target selection,
navigation, cleaning, and the model-backed perception, reconstruction, and
reasoning that feed them.

`Distinct from:` a candidate policy: one controller produced by this part and
scored by [evaluation](#evaluation).

#### job

One cleaning assignment for one scene: the panes in scope, their order, and what
counts as done. A job is the unit an attempt is counted against.

`In code:` `PaneJobStatus`, and the job and target data models.

#### job sequencing

The ordering of panes into a route, and the reordering that follows a failure, a
skip, or a new observation. It is the responsibility the architecture assigns to
`policy`, and the behaviour that used to sit in a separate package.

#### pane target

A pane selected for cleaning, with the geometry and the start and retraction poses
needed to reach it. A target is a proposal until runtime authority accepts it.

`In code:` `PaneTarget`, `MastTargetPose`.

#### proposal

A bounded suggestion from a model provider's answer or from a rule: a target, a
pose, a label, a completion judgement. A proposal is an input to a decision, never
the decision; [authority](#authority) decides whether it is current, authorized,
stable, and free of collision.

`Distinct from:` [command](#command) (what is sent to an actuator after
authorization).

#### belief

The policy's current, revisioned account of where things are: where it is, what it
has seen, what it expects, and which fields came from a model provider rather than
from a measurement. A conflict becomes an ambiguity or a refusal, not a
last-writer-wins overwrite.

*Introduced:* the capability is planned; no belief module exists yet.

#### oracle truth

The task answers held away from the policy: the exact target, the expected
outcome, the spawn transform, and the completion denominator. Oracle truth is
available to training and to evaluation, and never to a policy input.

`In code:` `evaluation/evidence/truth.py`.

#### oracle reference policy

The fixed reference implementation used as an upper bound and as a baseline: it
reads oracle truth to produce targets and poses, so it measures the plumbing, not
a learned capability.

`In code:` the reference-policy module under `policy/reference/`.

#### model provider

The host or local runtime that answers a call for a proposal: a hosted model
provider, a local weights server, or an offline replay. It has an identifier, a
revision, a licence, and a failure mode. A model provider is not a data model.

`In code:` `ProviderKind`, `ProviderFailureReason`.

#### grounding

Turning a 2D observation into a 3D one: a detected pane, door, obstacle, or
feature gets a position, an extent, and an uncertainty in the site frame, and it
keeps the same identity across views. Grounding is a capability, not a numbered
step.

#### reconstruction

Building a persistent spatial account of the site from observations: geometry,
occupancy, and the uncertainty each observation supports.
`Distinct from:` [grounding](#grounding), which resolves one thing at one moment.

#### cleaning

The mounted cleaning behaviour: alignment, contact acquisition, coverage, water,
and retraction. Once `MAST_OPERATION` is authorized, the runtime's own software
owns every motion; a model provider's answer may contribute target, anomaly, or
completion evidence and may not own the path.

#### navigation

Moving the chassis inside the site boundary: route planning, obstacle response,
narrow-passage behaviour, and the refusal to leave the permitted region.
Navigation is bounded by the site; leaving it is a refused command.

#### completion

The judgement that a pane, or a job, is done. Completion is a claim with a
denominator; the task truth defines what counts, and a model provider's answer may
only contribute evidence towards it.

#### observation

What the policy is allowed to see at one step: calibrated camera frames, the
localization estimate, measured chassis and joint values, semantic identity, and
the condition of every channel.

`In code:` `PolicyObservationRecord`.

#### policy observation

The policy-visible projection of one observation: versioned sensor channels,
camera intrinsics and extrinsics, the site, robot, and sensor frames, a
localization estimate, measured chassis and joint values, and an explicit note
for every missing, occluded, unsupported, stale, or failed channel. It never
carries the exact simulator pose.

#### channel state

Whether one observation channel is present and usable at this step: available,
missing, occluded, unsupported, stale, or failed. The six are distinct because
each implies a different policy response, and none may be repaired with hidden
simulator truth.

`In code:` `ChannelState`.

### runtime

The part that decides whether a command may be executed, and executes it: command
authority, stability, safety review, the control loop, and the telemetry that
records what happened.

#### command

A bounded request to change an actuator target, with an actor, a sequence, a
timestamp, and an age limit. A command is accepted, refused with a reason code, or
dropped for being stale; there is no fourth outcome.

`In code:` `DriveVelocityCommand`, `MastPositionCommand`, `MastVelocityCommand`,
`WaterSetCommand`, `CommandResult`.

#### authority

The part of runtime safety that answers *may this be commanded*: is the actor
authorized, is the workflow in a step that permits it, is the physical mode
correct, is the command current, is the sequence in order, is the safety input
present, has the watchdog expired.

`In code:` `RuntimeSafetyGate`, `CommandRejectionReason`.

#### stability

The part of runtime safety that answers *is the machine physically able*: mass,
slope, support, wind load, and the margin between the current load and the limit.
Stability does not authorize; it refuses.

`In code:` `StabilityEvaluator`, `StabilityReason`, `WindProfileKind`.

#### safety review

The part of runtime safety that records why a command or a proposal was refused,
and the evidence behind the refusal, as a structured reason code. It is what turns
"the robot stopped" into an answer someone can act on.

#### watchdog

The bound on how long a command or an observation stays valid. An expired
watchdog is a refusal with a reason code, not a silent stop.

### evaluation

The part that answers one question — did this attempt count, and did it succeed —
and that owns the denominator, the evidence, and the qualification run.

#### qualification

The sealed run of the frozen held-out suite that decides whether the policy meets
the 90% requirement: one attempt per manifest, every completion-eligible attempt
counted, no rerun, no drop, no relabel, and a fresh suite after any failure.

`Distinct from:` evaluation (the part), validation suite (the development-time
suite that is not sealed).

#### attempt

One execution of one manifest by one candidate. An attempt has exactly one outcome
and exactly one entry in the denominator, whether it succeeded, timed out, failed,
crashed, or ended safely incomplete.

#### denominator

The set of completion-eligible attempts a success rate is computed over. It is
defined once, from task truth, and it includes every failed, timed-out,
model-provider-failed, and safely-incomplete attempt. Nothing is removed from it
after the run.

#### stratum

A required slice of the operating domain — property form, access side, target
height, ground material, terrain, frontage grade, access width, water supply,
dynamic change — in which the qualification suite must contain a minimum number
of eligible attempts.

#### suite

A named, frozen set of manifests with its revisions, strata, and quotas. A suite
is reserved before results are seen; once it has produced a result it becomes
regression data and cannot be reused as a qualification suite.

#### evidence

The recorded proof that one responsibility was met: what produced an output,
whether inference ran, whether the output was correct, whether policy behaviour
changed, whether safety accepted it, and whether the job finished. Evidence names
its own deliverable; it is not a general word for "output".

#### episode

One recorded run of one scene from reset to termination: the observations, the
commands and their results, the faults, the events, and the outcome, aligned on
simulation time.

#### episode trace

The append-only record of one episode, kept as locked hash-chained entries and
replayable to the same digests. It holds the policy-visible view, the
training-only view, and the evaluator-only view as physically separate records
joined only by an authorized key.

`In code:` `evaluation/evidence/trace.py`.

#### truth separation

The rule that policy-visible, training-only, and evaluator-only records are
different types, in different stores, with different serialization permissions.
Naming a field "internal" is not a separation.

`In code:` `evaluation/evidence/truth.py`.

#### data-adequacy audit

A check that the exact data a consumer is about to use is adequate for the claim
about to be made: revisions, frames, calibration, timing, identity, labels,
visibility, continuity, alignment, leakage, failure observability, diversity, and
whether the downstream task can be derived at all. Its instances are named by
what they audit: `common-source`, `model-program input`, `paired comparison`,
`2D perception`, `3D grounding`, `temporal and map`, `terrain and support`,
`completion, wind, and hose`, `slow context`, `embodied sequence`,
`integrated scene`, `evaluation data`, and `pre-run qualification`. An inadequate
audit routes to the earliest owner of the data and invalidates what depended on
it.

#### task truth

The scene's own record of what a job is: which panes are targets, which are
expected to be manual or out of scope, and therefore what completion means for
that scene. Task truth is created with the scene, and every denominator is
derived from it. `In code:` `ResidentialTaskTruth`.

`Distinct from:` [oracle truth](#oracle-truth), which is the evaluator's
privileged view of the same thing plus the exact simulator pose.

#### run record

The durable row for one attempt: its terminal reason, its outcome, and exactly one
entry in the denominator.

### kernel

The part that holds no behaviour and no owner: geometry primitives, units, seeds,
and the step index. Anything with a producer — a part that creates it and
therefore owns it — is published by that part instead of shared here.

#### unit

The declared measure of a field, carried in the field name: `_m` metres, `_s`
seconds, `_deg` degrees, `_rad` radians, `_n` newtons, `_kg` kilograms, `_pa`
pascals. A field without a unit suffix is a count, a ratio, or a dimensionless
scalar.

`In code:` `Metres`, `Seconds`, `Radians`.

#### frame

The coordinate frame a pose or a point is expressed in: the site frame, the
simulator's fixed world frame, the robot frame, or a sensor frame. A pose without
a frame id is ambiguous, and `T_site_sensor` names the two frames a transform
joins.

`In code:` `Transform3D`, `frame_id`.

#### seed

The integer that makes a generated scene, a sampled profile, or a stochastic test
repeatable. A seed is recorded with the parameters it produced, and one seed maps
to one scene.

`In code:` `Seed`.

#### step index

The monotonic counter of simulation steps inside one episode. It orders
observations, commands, and events, and it is not wall-clock time.

`In code:` `StepIndex`, `sequence_id`.

#### geometry primitive

A shape the rest of the system composes from: vector, point, polygon, bounds,
oriented box, and transform. A primitive is shared; a descriptor of one scene
object is published by the content family that creates it.

`In code:` `Vec3`, `Point2D`, `Polygon2D`, `Bounds3D`, `OrientedBox`,
`Transform3D`.

## Enums

The closed value sets. The set is named here; the values live only here and in the
module that owns them. A value is never a term of its own.

### workflow state

Where the job stands, visible to the person and to policy. It is one of two
separate dimensions of runtime condition; the other is
[physical mode](#physical-mode).

- `BOOTING`
- `DISABLED`
- `MANUAL`
- `ASSISTED`
- `READY_TO_CLEAN`
- `CLEANING`
- `PAUSED`
- `FAULT`
- `E_STOP`

`In code:` `WorkflowState`, owned by the [runtime](#runtime) part. Documented in
[runtime architecture](software/robot-runtime/architecture.md).

### physical mode

The mutually exclusive motion configuration. It says which actuators may move,
not what the job is doing, and it is the dimension in which the chassis-drive and
mast-operation exclusion is expressed.

- `TRANSPORT`
- `MOBILITY`
- `STABILIZING`
- `MAST_OPERATION`
- `CONTROLLED_RECOVERY`
- `FAULT_LOCKOUT`

`In code:` `PhysicalMode`, owned by the [runtime](#runtime) part and enforced by
[authority](#authority). Documented in
[runtime architecture](software/robot-runtime/architecture.md) and
[hardware architecture](hardware/architecture.md).

### fault code

There is no single fault-code set. Each producer owns its own closed set, and a
code is only meaningful with the set it came from.

- `RuntimeFaultCode` — `SIMULATED_FAULT`, `FORCE_SPIKE`, `ACTUATOR_LIMIT`. Owned
  by the [runtime](#runtime) part.
- `CleaningFaultCode` — `CONTACT_LOSS`, `FORCE_SPIKE`, `LOW_WATER`,
  `ACTUATOR_LIMIT`, `SAFETY_GATE_REJECTED`, `E_STOP`. Owned by the cleaning
  behaviour in [policy](#policy).
- `SimulationFaultCode` — `JOINT_LIMIT`, `ACTUATOR_LIMIT`, `MODEL_CONTRACT`,
  `ELASTIC_MAST_EXCESSIVE_DEFLECTION`, `ELASTIC_MAST_INVALID_MECHANICS`,
  `ELASTIC_MAST_NON_RECOVERY`. Owned by the
  [simulator backend](#simulator-backend), which maps its own failures into these.
- `ElasticMastFaultCode` — `excessive_deflection`, `invalid_mechanics`,
  `non_recovery`. Owned by mast compliance in
  [simulation/hardware-definition](#simulationhardware-definition).

`In code:` `contracts/control/faults.py`, the simulator backend's own contracts,
and `simulation/robot/elastic_mast.py`.

### command rejection reason

Why a command was refused before it reached an adapter. Every refusal carries one
of these, and none of them is a log line.

- `E_STOP_ACTIVE`
- `INVALID_WORKFLOW_STATE`
- `INVALID_PHYSICAL_MODE`
- `STALE_COMMAND`
- `SEQUENCE_OUT_OF_ORDER`
- `UNAUTHORIZED_ACTOR`
- `MISSING_SAFETY_OBSERVATION`
- `STALE_OBSERVATION`
- `DRIVE_PRECONDITION_FAILED`
- `MAST_PRECONDITION_FAILED`
- `WATCHDOG_EXPIRED`

`In code:` `CommandRejectionReason`, owned by the [runtime](#runtime) part and
decided in `runtime/safety/authorization.py`.

## Internal

Technical names for concepts that are not product words. Never in product
documents, never on screen.

### delivery code

A short label for one moment in delivery: a milestone, a delivery batch, or an
object batch. A delivery code is a bookmark, not a concept. It is never used as a
noun, a package name, a module name, a field, or a heading, and its capability is
named by the term the table gives.

Three outcomes, and every code below has exactly one:

- **named** — a Domain or Internal term now names the capability, and the code is
  not used again.
- **retired** — the label named no capability of its own. The delivery order that
  used it is stated once in the development plan, and the label is never a noun.
- **deleted** — the label carried nothing worth keeping.

`M8-FINAL` is the acceptance run of `M8` and follows `M8`'s outcome. Any other
label of the same shape — a batch or experiment code that is not in this table —
is a delivery code under the same rule and is named by its capability rather than
repeated as a label.

| Code | Capability | Outcome |
| --- | --- | --- |
| `M1` | robot runtime and command lifecycle | retired |
| `M2` | safety enforcement and remote supervision | retired |
| `M3` | articulated robot and motion | retired |
| `M4` | stability and wind safety | retired |
| `M5` | autonomous pane cleaning | retired |
| `M6` | multi-window job execution | retired |
| `M7` | site-bounded autonomous navigation | retired |
| `M8` | procedural residential scene generation | retired |
| `M9` | policy-ready simulation and data handoff | retired |
| `M10` | policy contracts and evidence foundation | retired |
| `M11` | closed-loop reference policy scored against truth | retired |
| `M12` | first realistic evaluations | retired |
| `M13` | model-backed 2D perception | retired |
| `M14` | 3D grounding and persistent task identity | retired |
| `M15` | reconstruction, localization, and dynamic belief | retired |
| `M16` | model-backed terrain and support estimation | retired |
| `M17` | completion, wind, contact, hose, and water estimation | retired |
| `M18` | slow omnimodal reasoning policy | retired |
| `M19` | fast embodied action and cleaning supervision | retired |
| `M20` | integrated model-backed robotic policy | retired |
| `M21` | integrated reliability evaluation and improvement | retired |
| `M22` | 90% autonomous completion qualification and paper evidence | retired |
| `O1` | terrain and street base | named |
| `O2` | house structure | named |
| `O3` | openings | named |
| `O4` | glazing | named |
| `O5` | front garden | named |
| `O6` | backyard | named |
| `O7` | vegetation | named |
| `O8` | imported assets | named |
| `O9` | neighbourhood context | named |
| `ENVF-1` | scene admission | named |
| `LOAD-1` | scene loading | named |
| `OBS-1` | policy observation | named |
| `TRUTH-1` | truth separation | named |
| `TRACE-1` | episode trace | named |
| `DQA-9` | common-source data-adequacy audit | named |
| `DQA-10` | model-program input data-adequacy audit | named |
| `DQA-11` | reference-loop data-adequacy audit | named |
| `DQA-12` | paired comparison data-adequacy audit | named |
| `DQA-13` | 2D perception data-adequacy audit | named |
| `DQA-14` | 3D grounding data-adequacy audit | named |
| `DQA-15` | temporal and map data-adequacy audit | named |
| `DQA-16` | terrain and support data-adequacy audit | named |
| `DQA-17` | completion, wind, and hose data-adequacy audit | named |
| `DQA-18` | slow-context data-adequacy audit | named |
| `DQA-19` | embodied sequence data-adequacy audit | named |
| `DQA-20` | integrated scene data-adequacy audit | named |
| `DQA-21` | evaluation data-adequacy audit | named |
| `DQA-22` | pre-run qualification data-adequacy audit | named |
| `R3E` | mast compliance | named |
| `TRACE-001` | review-portfolio defect record, first | deleted |
| `TRACE-002` | review-portfolio defect record, second | deleted |
| `TRACE-003` | review-portfolio defect record, third | deleted |

### scene admission

*Introduced:* the step that verifies a built scene's manifest, OpenUSD stage,
sidecar, asset closure, and revisions before a simulator backend is allowed to
load it. It refuses a mismatched or stale bundle; it never re-exports, repairs,
relocates, or picks a fallback spawn.

`In code:` `EnvironmentFactory`, `EnvironmentArtifactBundle`.

### scene loading

*Introduced:* the step that takes one admitted scene and builds it in a simulator
backend: the OpenUSD stage, the native terrain, the static collision aggregate,
the articulated robot, and the initial joints, mast, and stabilizer positions,
with a semantic-to-entity mapping that the runtime and the episode trace can both
use.

### atlas

The set of scene templates one test process builds once and reuses for every test
in the run, so a whole test tier performs one backend start, one scene build, and
one teardown.

### anchor

A declared join between two scene objects that must stay connected in the world
frame, checked against measured bounds rather than assumed, and refused rather
than repaired when the two faces disagree.

`In code:` `ResidentialAnchor`, `AnchorConnectionKind`.

### aggregate

One collision body that carries many static scene objects, so the solver sees one
entity instead of hundreds and the scene keeps one collision owner per region.

### sidecar

The companion record of an [OpenUSD stage](#openusd-stage): semantic id to prim
and runtime entity, bounds, visibility, collision role, and geometry form. The
OpenUSD stage without its sidecar cannot be loaded.

`In code:` `UsdStageSidecar`.

### replay

Re-running a recorded [episode](#episode) from its commands and comparing the
resulting observations, events, and digests to the recorded ones within the
recorded tolerance. Replay is how a trace is shown to be complete.

### case

*Introduced:* one named input to a generated scene — a profile, a seed, a grade,
and the parameters derived from them — used to speak about one run without naming
a seed. Not a product object.

## Don't say

Never in product text, document prose, technical documents, or code. CI parses
this table: keep the `Don't say | Say` header, the separator, and the data rows,
and end the section at the next `##` heading. The table is data, not a rule of its
own: adding a row is a content change, and the table only grows. Removing a row is
a recorded decision, not an edit. See
[the Don't say table](#the-dont-say-table) for how a row is matched.

| Don't say | Say |
| --- | --- |
| instantiate / instantiation / populate / population | create / copy / seed |
| materialize / materialized / materialization | name the concrete output |
| normalize / normalized / normalization | combine / turn into |
| payload | the object or the request body |
| DTO / `JsonRecord` / `JsonPayload` / `map[string]any` / `dict[str, Any]` | the typed record |
| endpoint | route |
| slug | path label or prefix |
| repo | repository |
| surface / surfaced / surfacing | pane surface, mounting surface, route — say which |
| state / state machine | workflow state, contact state, run state — say which |
| artifact | the specific deliverable |
| provenance | where it came from |
| deterministic | name the guarantee |
| fail closed | reject / refuse with a reason |
| idempotent | safe to retry |
| de-duplicated | duplicates removed |
| immutable | kept / never overwritten |
| gate | name the check |
| provider | name the service, or the model provider |
| knob / knobs | option, or the field or variable that holds it |
| kind | name the kind of what |
| user / operator | name the role |
| blueprint / skeleton | the actual thing |
| overlay | name the source |
| what-if, in dev, live preview | the named result or status |
| a bare stage code (`O3`, `M9`, `ENVF-1`, `04b`, `Stage 5`) | the capability name — see Internal, delivery code |
| environment | scene, or simulator backend — say which |
| layout | site topology, scene arrangement, or the named structure |
| world | scene, or world frame — say which |
| pole, water-fed pole | mast |
| orchestration | job sequencing |
| oracle | oracle truth, or oracle reference policy — say which |
| model | data model, model provider, mechanism description — say which |
| pipeline | scene assembly, or qualification |
| stage | OpenUSD stage, or scene assembly |
| handler / service / manager / engine / util | name what it does |
| config | configuration, and name the setting |
