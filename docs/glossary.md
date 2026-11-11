# Glossary

The **ubiquitous language** of robot_cleaner. Read this before naming anything
new.

> "By using the model-based language pervasively and not being satisfied until
> it flows, we approach a model that is complete and comprehensible, made up of
> simple elements that combine to express complex ideas." — Eric Evans,
> *Domain-Driven Design*
>
> Domain experts object to terms that are awkward or inadequate to convey the
> domain; developers watch for ambiguity or inconsistency that will trip up the
> design.

## Why

A word chosen here becomes a package, a field, a reason code, and a line on a
screen. Renaming it later costs a sweep across documents, code, and recorded
results, so the word is decided once, in this file, and then used everywhere:
in the product requirements, in the architecture, in code, and in a
conversation with a window cleaner.

Two consequences shape everything below:

- **This file owns words.** The [product requirements](prd.md) own
  requirements, the architecture documents own behaviour, and the decision
  records own consequential choices. A document that needs a word for one of
  these concepts uses the word here, or adds it here first.
- **A term enters because the domain uses it**, not because it feels important.
  The residential vocabulary is anchored to the
  [Dublin and Tralee typology research](simulation/scene/reference/README.md);
  the cleaning and machine vocabulary is anchored to how window cleaners and
  mechanics speak. What we invented to describe our own machinery is an Internal
  term, and saying so is not a demotion: it is what stops the cleaner's language
  and our language from wearing each other's clothes.

## The rule

**Domain** terms are the words the work is done and sold in. Use them in product
documents, on screen, in acceptance stories, and in code where the code names
that concept.

**The parties have names.** A cleaning company buys and operates the robots; a
field technician operates one at the job site; a property owner is responsible
for the property being cleaned. A sentence says which party it is about.

**Enums** are the closed value sets. They live together under Enums, each with
the module that owns it. A value is never a term of its own.

**Internal** terms are our names for our own things: the simulator, the scene,
the policy machinery, the evaluation apparatus, the geometry primitives. Use
them in technical documents and code, and never on screen or in the product
story.

**The test for Domain is the pitch.** Would a window cleaner say this word about
their own work and mean the same thing? *Pane*, *sash*, *sill*, *job*, *skip* —
yes. *Frontage*, *setback*, *reveal*, *transom*, *mast*, *outrigger*,
*compliance*, *episode* — no. The second list is not less important; it is
simply ours. When a word passes as a trade word but the design means something
narrower by it, the trade word stays Domain and the narrow concept gets a
second, qualified name (see below).

**One concept, one word.** A term names one thing; a thing has one term. A word
that could name two things is qualified by what it names, and the qualified
forms are the terms: `pane surface` and `mounting surface`, not `surface`;
`job site` and `documentation site`, not `site`.

**Qualifiers compose.** A name built on a qualified term keeps the qualifier: a
frame on a job site is a `job site frame`, never a `site frame`. Shortening a
qualified term re-introduces exactly the ambiguity the qualifier removed.

**Names compose; they do not shorten.** Every segment answers a question the
reader has before the definition: what it belongs to, what it must do, and what
it is. `mast guardrail keep-out volume set` answers all three;
`mast keep-out set` answers none. A qualifier does not rescue a head noun that
only makes sense after its definition, so a qualified form is a term only when
the head noun is the thing and the qualifier names the need.

**Definitions, not prescriptions.** An entry says what the word means and what
it must not be confused with. It does not say what the system must do, what
order steps run in, or which invariants hold; those belong to the document that
owns the area. The `In code:` note exists so the word can be found in source,
not to document the source.

**The glossary is the target vocabulary, not a transcript of the code.** The
`In code:` note records the name a concept carries today; where the term here
and the code disagree, the code is what changes. An entry may therefore name
something the code still calls by another word, and that is a scheduled rename
rather than a contradiction.

**Nesting is a reading map.** A parent heading groups related terms and, where
the parent is itself a term, defines it; the entries under it specialize it.
Nesting never follows the package tree, and a package, epic, or delivery batch
is never a heading.

**A word under decision goes to Proposed additions.** A name an assistant has
just coined is under decision. Add it under Proposed additions, not to a section
and not as a main entry, even when the code already spells it that way; the
owner's approval is what settles it. Once its name is settled it gets its entry
here, whether or not code carries it yet: the `In code:` note says what the code
calls it today, and is absent when there is nothing there to call it.

**Delivery codes are not names.** A milestone, delivery batch, or content batch
code is a bookmark in delivery. It is never a noun, a package name, a field, or
a heading. Where a code named a capability, use the capability's term; where it
named nothing, it is deleted. The map is under Internal, delivery code.

**An actuator command is rejected; everything else is refused.** A check that
stops one returns a `CommandRejectionReason`. Anything a check will not accept
is refused: scene artifacts at the scene loading stage, a policy proposal, an
input. Both mean the check said no; use the verb that matches the check, and
never a bare "blocked" or "failed".

**The Don't say table is the checkable half of this file.** The definitions are
for readers; the ban list is for the machine, checked in documents and in code —
identifiers, docstrings, backticks, and paths — because an unspecific word harms
a class name as much as it harms a sentence.

### The Don't say table

- The section is a table: a `Don't say | Say` header, a separator, then data
  rows, ending at the next `##` heading. The table is data: adding a row is a
  content change, and the table only grows. Removing a row is a recorded
  decision, not an edit.
- **Every row bans the bare term; the qualified form it names is the escape.**
  There are no home markers and no path scoping: a term banned in one document
  is banned in every document.
- The qualified forms are the Domain and Internal terms of this file, so the
  file already contains the escape. The table only says which bare word is not
  one of them.
- **A qualified name is added here first; that entry is the allowlist.** The
  checker permits a phrase because a heading in this file or a Say cell spells
  it. When a sentence needs a narrower name that no entry carries, add the term
  under Domain or Internal; that is the sanctioned exception, not a reason to
  widen a row or edit the checker.
- **A ban matches every word segment.** An identifier is split at its camelCase,
  snake_case, kebab-case, and dot boundaries, and every segment is matched on
  its own: `RecordStore` carries the bare `record`, which no permitted phrase
  covers; `JobRecordStore` carries `Record` with `Job`, which the permitted
  phrase `job record` covers. A
  qualified compound passes only when its segments form a permitted phrase from
  this file — `model provider`, `artifact reference`, `policy qualification` —
  never because a word is merely attached to the banned one. In prose the same
  holds: a permitted phrase does not flag the shorter banned word inside it, so
  `pane surface` and `mounting surface` pass while the bare noun does not.
- Group synonyms that share one Say on a single comma-separated row.

## Domain

The words a window-cleaning company uses about the work and the property. If a
cleaner would not say it, it is not here: the building's fabric, the plot
geometry, and the robot's mechanism names live under Internal.

### Job site

The property a job happens at: the house, its garden, the driveway and paths,
and the ground the robot drives on. Always qualified, because the bare `site`
also means a documentation website or a marketing website.

Distinct from: [scene](#scene) (the generated, simulated version of it,
Internal).

---

#### Side access

The passage down the side of a house that reaches the backyard. Its clear width
is what decides whether the robot can pass at all, and it is narrower than the
front of the house in most Irish and UK houses.

---

#### Job site edge

The outer edge of the job site: a wall, a fence, a hedge, a change of ground, or
the line where the property meets the street or a neighbour. It is the limit the
robot may work inside, and motion past it is refused rather than warned about.

Distinct from: the public road and the neighbouring property, which lie beyond
it.

### Window

One opening in a house with its frame, glass, and operating parts. A job counts
windows, and a window is more than its glass: the frame and the sill are part of
it. The [pane](#pane) is only the glass. The terms below name its parts and the
ways it is built.

A window may carry more than one [window face](#window-face). An ordinary window
has one; a canted bay has three; a bow bay has several. A job counts windows,
not window faces.

Distinct from: [pane](#pane) (one sheet of glass), [opening](#opening) (the hole
in the wall).

---

#### Window face

One plane of a [window](#window) that carries panes: a normal, a plane, and the
panes and frame regions on it. An ordinary window has one window face, a canted
bay has a front and two cheeks, and a bow bay has several.

Each window face is cleaned from its own [working position](#working-position).
A cheek turned `45` degrees to the front cannot be reached square-on from the
position that reaches the front, so the window face, not the window, is what a
working position reaches.

`In code:` `WindowTargetSet`, `WindowFrame`, `WindowGeometry`.

Distinct from: [pane](#pane) (one sheet of glass on a window face).

---

#### Pane

One sheet of glass in an opening, as a cleanable target: a plane, an outward
normal, a frame, and possibly a divider. When the frame physically divides the
glass, each cleanable rectangle is its own pane.

Distinct from: [window](#window) (the whole assembly),
[pane surface](#pane-surface) (the cleanable rectangle as a geometric shape).

---

#### Window pane cleanability

The scene's intent for one [pane](#pane): `CLEANABLE` when the job expects the
robot to attempt it, `MANUAL` when a person is expected to clean it, and
`NON_TARGET` when it lies outside the job. It is fixed with the scene and says
nothing about whether a working position exists; the policy decides that from
the [estimated map](#estimated-map)
([policy ADR 04](policy/ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map)).

`In code:` `PaneCleanability`.

Distinct from: [workable window face](#workable-window-face), which is the
policy's answer for one window face on the current map.

---

#### Frame

The members that hold the glass in a window: top rail, stiles, sill, and any
subdividing bars.

Distinct from: [coordinate frame](#coordinate-frame) — a different concept that
happens to share the word, always qualified.

---

#### Top rail

The horizontal frame member across the top of the glass.

Distinct from: [cleaning head](#cleaning-head) — the brush assembly the mast
carries, never the window member.

---

#### Sill

The horizontal member at the bottom of a window opening, and the ledge it
projects. Deep sills and window boxes change how far the brush has to reach.

---

#### Sash

A window that slides in its own track, usually vertically, usually in two parts.
A sash slides; it does not swing.

---

#### Casement

A window that opens on a vertical hinge and swings out. An open casement changes
the cleanable plane, and a partly open one is an obstruction.

Distinct from: sash (slides), transom (hinged on a horizontal edge).

---

#### Glazing

The glass and the assemblies that carry it: pane topology, subdivision, glazing
type, projection, opening panels, and the pane surfaces the robot can reach.

Distinct from: opening (the aperture and its frame), pane (one sheet of glass).

---

#### Georgian bar

A thin glazing bar applied to or set inside a pane to suggest small panes.
Surface-applied bars are a real exterior obstacle; bars between the glass
sheets, and printed grids, are not, even though they look the same.

### Garden

The outdoor space of the job site the robot drives across and around: the ground
in front of the house, the ground behind it, and the boundaries between them.

---

#### Front garden

The strip between the house and the street: lawn, path, drive, low wall,
railing, planting, gate, and the clutter in it. It carries the frontage grade,
so it is where approach and access geometry meet.

---

#### Backyard

The area behind the house: rear lawn, patio, shed, greenhouse, raised beds,
clothesline, compost, utilities, and the side or rear passage the robot reaches
it through.

---

### Cleaning

The work itself: what a pass over a pane consists of, and how a job's windows
are ordered and finished.

---

#### Job

One cleaning assignment for one job site: the windows in scope, the order they
are cleaned in, and what counts as done. A job is what a job attempt is counted
against, and it is the word a cleaning company uses for one visit.

Distinct from: [route](#route) (the jobs a company serves in one area).

---

#### Route

The jobs a cleaning company serves in one area, and the travel between them: the
unit a company scales, schedules, and sells. A route is not one day's work — a
small one is a few hours, a large one runs over several days.

Distinct from: [job](#job) (one job site's assignment), and from the path driven
between two of them, which is just a path.

`In code:` none; the route is how the business is organised, not a runtime
concept.

---

#### Cleaning pass

One traversal of a pane by the brush, from [brush contact](#brush-contact)
acquisition to retraction. A pass can be scrub and rinse, or rinse alone, and a
pane may need a second pass.

---

#### Scrub

The agitation part of a [cleaning pass](#cleaning-pass): the brush pressed
against the glass and moved across it to lift dirt. Water may flow the whole
time; what makes it a scrub is the pressure, not the water.

---

#### Rinse

The part of a [cleaning pass](#cleaning-pass) that carries loosened dirt away:
purified water flowing over the glass after the scrub. Purified water is what
lets the glass dry without spotting.

---

#### Job completion

The judgement that a job is done: every window on the list is cleaned, skipped,
or manually cleaned, and the job record says which. It is a claim about the
whole list, and the [job specification](#job-specification) defines what counts.

Distinct from: pane coverage and pane completion (Internal), and dirt (what is
left on the glass).

---

#### Skipped window

A window the job intentionally does not clean. The reason is one stable code:
the policy found no [workable window face](#workable-window-face), the runtime
refused the motion, or the job specification declared the pane manual or out of
scope. A skip is a normal outcome that keeps the rest of the job going, not a
failure; a required pane skipped at run time still leaves the job unsolved. A
skip the compiled-scene audit contradicts is a predicate defect, not a normal
skip.

---

#### Second pass

One additional cleaning pass on a window that did not come clean the first time.
It is requested per window, never per job.

---

#### Manual clean

A window the technician cleans by hand because the robot could not or should
not. It is recorded, because it changes what job completion means.

`In code:` `MANUAL_CLEANED`.

---

#### Water-fed pole

The manual tool the robot replaces: a telescopic water-fed pole carrying a brush
head and a
water line, worked from the ground by a cleaner. It is not the robot's mast.

Distinct from: mast (the robot's column).

### Robot

The machine that does the work. The product is one robot; a company operates a
fleet of them. Only the parts a property owner or a technician names out loud
are here; the mechanism names are under Internal, robot mechanism.

---

#### Brush

The compliant cleaning element that presses against the pane and does the work:
the tuft array, its backing layer, and its brush contact parameters. Its tips
lie on a convex bed, so the load stays normal to a pane across the working
elevation band. The brush is a compliant contact bed, not a rigid tool
([hardware ADR 12](hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)).

---

#### Tuft

One cluster of bristles on the brush. The brush carries many, and each sits on a
short slide of its own, so a tuft reports its own compression and the load is
shared across the bed rather than applied at a single point. A tuft is *engaged*
when it carries compression. Engagement is how the bed's contact is described;
no sensor observes an individual tuft, so a pass is credited on the carrier's
pose and the [engaged width](#engaged-width) the bed's curvature gives there.

`In code:` `BrushParameters`, `engaged_tip_count`, `brush_tuft_qpos_addresses`.

Distinct from: [brush](#brush) (the whole compliant element),
[pane coverage](#pane-coverage) (the glass a pass swept).

---

#### Engaged width

The width of pane the convex brush bed touches at a compression `δ`: the chord
`2√(2Rδ)` of the tip arc of radius `R` within `δ` of the pane. It is the swath
a pass may credit, `0.045 m` at the `0.002 m` compression floor and `0.101 m`
at the `0.010 m` working compression, and it is a length, not a numeric range.

`In code:` `engaged_width_m`.

Distinct from: the carrier's nominal footprint, which never touches as a whole.

---

#### Water supply

The purified water the robot cleans from: the cleaning company's vehicle-mounted
DI supply, connected by hose, with the onboard tank as an access reserve.
Reachability differs between the two, which is why the supply mode is part of
the job rather than a setting.

---

#### Water tank

The onboard clean-water reserve, used when the company vehicle's hose cannot
reach. It is an access reserve, not the primary supply.

Distinct from: [water supply](#water-supply) (the vehicle's purified-water
system, usually the primary source).

### People

The parties the product names.

---

#### Cleaning company

The business that buys the robots and sells the cleaning: the buyer, the
employer of the field technician, and the company that runs the fleet. It is not
the property owner.

---

#### Field technician

The person who brings the robot to the job site, unloads it, connects water,
supervises the job, handles exceptions, and can take manual control.

---

#### Remote supervisor

The person who monitors one or more robots from elsewhere, reviews alerts, and
can intervene, approve, or take the controls when something goes wrong. A remote
supervisor can never authorize leaving the job site.

---

#### Human operator

The person who holds the controls: the field technician at the local control
panel, or the remote supervisor once they take over. A human operator controls
the machine only by sending [actuator commands](#actuator-command), and never
touches it.

Distinct from: [autonomous operator](#autonomous-operator), which is the
software policy; a [field technician](#field-technician) who switches a mast or
assists the robot is not acting as a human operator.

`In code:` `ActuatorCommandAuthority.LOCAL`, `ActuatorCommandAuthority.REMOTE`.

---

#### Property owner

The person or business responsible for the property being cleaned: its owner, or
the tenant, managing company, or facilities team that speaks for it. Not the
buyer: the buyer is the cleaning company.

Distinct from: [cleaning company](#cleaning-company) (the buyer, and the company
that runs the robot).

## Enums

Each set below is closed and owned by one module. A value is not a term of its
own, and no value is listed here that the code does not carry.

### Workflow state

Where the job stands. One of two separate dimensions of run state; the other is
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

`In code:` `WorkflowState`,
`runtime/features/command_authorization/models/workflow_state.py`.

### Physical mode

The mutually exclusive motion configuration. It says which actuators may move,
not what the job is doing, and it is where the chassis-drive and mast-operation
exclusion is expressed.

- `TRANSPORT`
- `MOBILITY`
- `STABILIZING`
- `MAST_OPERATION`
- `CONTROLLED_RECOVERY`
- `FAULT_LOCKOUT`

`In code:` `PhysicalMode`,
`runtime/features/command_authorization/models/workflow_state.py`.

### Window status

The status of one window inside a job, as a person reads it on a checklist.

- `PENDING`
- `IN_PROGRESS`
- `COMPLETE`
- `SECOND_PASS`
- `SKIPPED`
- `MANUAL_CLEANED`
- `FAILED`

`In code:` `PaneJobStatus`, `policy/features/window_order/models.py`.

### Channel state

Whether one policy observation channel is present and usable at this step.

- `AVAILABLE`
- `MISSING`
- `OCCLUDED`
- `UNSUPPORTED`
- `STALE`
- `FAILED`

`In code:` `ChannelState`,
`runtime/features/control_loop/models/policy_observation.py`.

### Fault code

There is no single fault-code set. Each producer owns its own, and a code is
only meaningful with the set it came from.

- `RuntimeFaultCode` — `SIMULATED_FAULT`, `BRUSH_CONTACT_FORCE_LIMIT`,
  `ACTUATOR_LIMIT`. Owned by the runtime.
- `CleaningFaultCode` — `CONTACT_LOSS`, `BRUSH_CONTACT_FORCE_LIMIT`,
  `LOW_WATER`, `ACTUATOR_LIMIT`, `SAFETY_GATE_REJECTED`, `E_STOP`. Owned by the
  cleaning behaviour.
- `SimulationFaultCode` — `JOINT_LIMIT`, `ACTUATOR_LIMIT`, `MODEL_CONTRACT`,
  `ELASTIC_MAST_EXCESSIVE_DEFLECTION`, `ELASTIC_MAST_INVALID_MECHANICS`,
  `ELASTIC_MAST_NON_RECOVERY`. The simulator backend maps its own failures into
  these.
- `ElasticMastFaultCode` — `excessive_deflection`, `invalid_mechanics`,
  `non_recovery`. Owned by mast compliance.

`In code:` `runtime/features/command_authorization/models/faults.py`,
`simulation/models.py`, `simulation/hardware_definition/elastic_mast.py`.

### Command rejection reason

Why an actuator command was rejected before it reached an adapter. Every
rejection carries one of these, and none of them is a log line.

- `E_STOP_ACTIVE`
- `INVALID_WORKFLOW_STATE`
- `INVALID_PHYSICAL_MODE`
- `STALE_ACTUATOR_COMMAND`
- `SEQUENCE_OUT_OF_ORDER`
- `UNAUTHORIZED_ACTOR`
- `MISSING_SAFETY_OBSERVATION`
- `STALE_SAFETY_INPUTS`
- `DRIVE_PRECONDITION_FAILED`
- `MAST_PRECONDITION_FAILED`
- `FRESHNESS_BOUND_EXPIRED`

`In code:` `CommandRejectionReason`, decided in
`runtime/features/command_authorization/authorization.py`.

### Stability reason

Why a stability check refused a motion or a pose.

- `MISSING_SUPPORT_LOAD`
- `INSUFFICIENT_SUPPORT_LOAD`
- `STALE_SUPPORT_LOAD`
- `STALE_WIND`
- `EXCESSIVE_WIND_UNCERTAINTY`
- `UNSAFE_SLOPE`
- `NEGATIVE_MARGIN`

`In code:` `StabilityReason`, `runtime/features/stability/models.py`.

### Prediction origin

What produced one prediction.

- `MODEL_PROVIDER`
- `ORACLE_REFERENCE_POLICY`
- `RULE_BASED`
- `EPISODE_REPLAY`
- `STUB`
- `HYBRID`

`In code:` `PredictionOriginType`, `evaluation/features/job_records/records.py`.

### Prediction failure reason

Why a prediction origin did not return a usable prediction.

- `UNAVAILABLE`
- `TIMEOUT`
- `INVALID_RESPONSE`
- `UNSUPPORTED_CAPABILITY`
- `NOT_REQUESTED`
- `MISSING_RESULT`
- `INTERNAL_ERROR`

`In code:` `PredictionFailureReason`,
`evaluation/features/job_records/records.py`.

## Internal

Our names for our own things. Never on screen, never in the product story.

### Scene and simulation

#### Scene

One generated residential setting: one job site plus the surroundings a camera
or a route can see, with its content, job specification, and semantic
identifiers.

Distinct from: [job site](#job-site) (the property as the property owner knows
it).

`In code:` `ResidentialSceneSpec`.

---

#### Scene manifest

The typed request that selects one scene and everything needed to reproduce it:
seed, profile, generator revision, asset catalogue revision, terrain, simulator
backend revision, sensor rig, robot revision, and job revision. An omission
resolves to the recorded default, and the resolved value is recorded.

`In code:` `EnvironmentArtifactBundle.neutral_manifest`.

---

#### Scene artifacts

The manifest, OpenUSD stage, and OpenUSD stage sidecar for one scene, each
referenced by location and exact content hash so the scene can be checked and
loaded as one unit. If their revisions disagree with the manifest the scene
cannot be loaded, which is why the three travel together instead of being
fetched one at a time. The OpenUSD stage is self-contained, so there is no asset
list to carry beside it.

`In code:` `SceneArtifacts`, `ArtifactReference`,
`EnvironmentFactoryRequest`.

---

#### Scene assembly stage

Turns a [scene manifest](#scene-manifest) into a scene: profile selection, job
site topology, terrain, house shell, openings and glazing, garden, dressing,
neighbourhood context, and the OpenUSD stage.

---

#### Scene loading stage

Verifies that the [scene artifacts](#scene-artifacts) are the scene that was
registered — manifest, OpenUSD stage, OpenUSD stage sidecar, and revisions —
and then builds the scene in a simulator backend from the specification: the
native terrain, the collision aggregate, the articulated robot, and the initial
joint, mast, and outrigger positions, with a semantic-to-entity mapping the
runtime and the episode trace can both use. Mismatched or stale scene
artifacts are refused before a backend starts, never repaired or padded with a
fallback.

---

#### Simulator backend

The adapter that implements the simulator-neutral contracts for one physics
simulator: MuJoCo, with Genesis as the frozen reference until the migration
lands. It owns reset, stepping, and simulation time, and exposes semantic
actuator, sensor, and fault identifiers instead of its own indexes.

`In code:` `SceneAdapter`,
`simulation/scene/infrastructure/scene_factory.py`.

---

#### Simulation loop

The cycle that runs one [episode](#episode): it advances simulation time, turns
the measured [runtime state snapshot](#runtime-state-snapshot) into a
[policy observation](#policy-observation), runs the
[policy decision cycle](policy/architecture.md#flow), has the
[runtime](runtime/architecture.md) authorize or refuse the policy proposal,
executes the authorized part, and records each step. It repeats until the
episode ends, then writes the [episode trace](#episode-trace) and the
[job record](#job-record). It consumes a loaded `EnvironmentSession`; it is not
a step in the scene build.

Distinct from: [the scene build](simulation/steps/00-end-to-end.md), which is a
sequence of stored-data steps, and the
[policy qualification runner](#policy-qualification-runner), which calls the
loop once per manifest.

---

#### Terrain height map

The single scene-wide height field the whole job site rests on. Road, footpath,
verge, lots, drives, paths, lawns, and gardens are regions of it, not separate
ground bodies.

`In code:` `terrain_heightmap_digest`.

---

#### Vertical extent band

An inclusive pair of heights in metres (`minimum_z_m`, `maximum_z_m`) that a
scene region or a terrain contract occupies. A reversed vertical extent band is
refused.

`In code:` `VerticalExtentBand`, `vertical_extent_band`.

---

#### Scene object

A thing the scene contains that a document can name: a pane, a door, a wall, an
obstacle, a vehicle, a piece of clutter. The scene gives each one a
[semantic id](#semantic-id), and a reference to a scene object is a reference to
that id.

---

#### Semantic id

The id of a scene object, or of an actuator, sensor, or fault: chosen by us and
stable across a rebuild. It says which thing it is, not where it sits.

Distinct from: the simulator's index, which is positional, changes with the
scene, and never leaves the backend.

`In code:` `SceneObject.semantic_id`, `UsdSidecar`,
`SimulationFault.semantic_id`.

---

#### OpenUSD stage

The exported Universal Scene Description for one scene, plus its
[OpenUSD stage sidecar](#openusd-stage-sidecar). A renderer or a review run
loads this rather than rebuilding the scene. Physics is built from the scene
specification, not from the OpenUSD stage
([simulation ADR 07](simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).

`In code:` `simulation/infrastructure/openusd/openusd_stage.py`.

---

#### OpenUSD prim

One node of an OpenUSD stage's scene graph: a mesh, a transform, a material, or
a grouping node, addressed by a path such as `/World/House/FrontWall`. It is
what a renderer draws and what a backend imports, and a semantic id points at
one.

Distinct from: [semantic id](#semantic-id) (our name for the thing; the prim
path belongs to the export).

`In code:` `semantic_prim_paths`.

---

#### OpenUSD stage sidecar

The companion file of an [OpenUSD stage](#openusd-stage): semantic id to
[OpenUSD prim](#openusd-prim) and runtime entity, bounds, visibility,
[interaction role](#interaction-role), and geometry form. An OpenUSD stage and
its sidecar are loaded together or not at all, because the sidecar is what turns
a prim into something the runtime can name.

Distinct from: a container sidecar, which shares the word and nothing else.

`In code:` `UsdSidecar`.

---

#### Scene join

Where two built things meet and have to actually touch: a foundation meeting the
terrain, a door meeting its step, a gate meeting the path, an extension meeting
the house. The join names both sides, and it is checked against measured bounds
rather than assumed, so a gap or an overlap is refused.

`In code:` `ResidentialAnchor`, `AnchorType`, `AnchorConnectionType`.

---

#### Collision aggregate

One collision body carrying many static scene objects, so the solver sees one
entity instead of hundreds and the scene keeps one collision owner per region.

`In code:` `aggregate_id`.

---

#### Interaction role

How a scene object takes part in physics: `DYNAMIC_RIGID` moves and can be
pushed, `STATIC_COLLIDABLE` stays put and stops the robot, and
`KINEMATIC_VISUAL` is drawn while nothing collides with it. The role follows
whether the robot, the task, or a fault or recovery envelope can reach the scene
object, not whether policy would rather avoid it.

Distinct from: [collision aggregate](#collision-aggregate), which is how many
scene objects share one collision body.

`In code:` `InteractionRole`.

---

### Building

The house and the ground it sits on, as the generator models them: how far the
building sits back from the street, where its parts meet, and how the fabric is
put together. A cleaner works on these things but does not use these words for
them.

---

#### Frontage

The outer edge of the job site along the street, and the width of it; by
extension, the side of the property that faces the street.

Distinct from: front elevation (the house wall itself), setback (how far the
wall sits back from the edge), frontage grade (the height difference along
it).

---

#### Frontage grade

The height difference between the road datum and the house pad across the
frontage. Positive grade means the house sits above the road. It decides
approach, access, and stability, and it is the job site relationship Irish
houses vary most.

In code: `frontage_grade_deg`.

---

#### Frontage grade band

One of the three positive [frontage grade](#frontage-grade) intervals a job
condition quota names: `1` to `5`, over `5` to `15`, and over `15` to `30`
degrees. The quota names the interval, never the bare word.

---

#### Setback

The horizontal distance from the job site edge to the front elevation. Zero
and shallow setbacks produce the terraced street; deep setbacks produce the
detached house with a front garden. Plain words: how far back the house sits.

---

#### Front elevation

The side of the house that meets the street: the wall, its finish, its openings,
and the ground in front of it. It is what the property owner means by the front
of the house, and the side most jobs are sold on.

Distinct from: [frontage](#frontage) (the street edge of the property, not the
building), [rear elevation](#rear-elevation), mast elevation (the angle of the
mast above horizontal).

---

#### Rear elevation

The side of the house that meets the backyard. It is usually reached through
[side access](#side-access), and it is where the reach and the water run are
hardest.

---

#### Plinth

The projecting base course of a wall, where it meets the ground. It changes the
stand-off between the wall and whatever the robot has to reach past.

---

#### Opening panel

The part of a window or a gate that moves: the swinging casement, the sliding
sash, the gate itself. Its width, its height, and whether it is open decide what
the brush can reach and what it has to get past.

`In code:` `open_opening_panel`, `closed_opening_panel`,
`opening_panel_width_m`.

---

#### Coping

The capping on top of a garden wall, usually sloped to shed water.
It is what a wall's height is measured to, and what a brush must clear.

---

#### Dormer

A window and its small roof projecting from a sloping roof. Common on the upper
storey of Irish and UK houses, and often the highest pane on the job site.

---

#### Opening

The aperture in the shell and the assembly that fills it: the hole, the frame,
the sill, the lintel, the reveal, and the opening panel, in its closed, open,
obstructed, or restricted condition.

---

#### Wall band

A horizontal strip of a structural wall between two opening levels: the wall
above or below a window or a door, emitted as separate piers around the
apertures. It is a strip of wall, not a numeric range.

`In code:` `wall_band_index`.

---

#### Bay

A window volume that projects out from the wall, with its own roof, cheeks, and
glazing. A canted bay projects on angled cheeks, a box bay projects square, and
a bow bay projects on a curve. A canted bay is one window with three
[window faces](#window-face): a front and two cheeks at `45` degrees.

---

#### Reveal

The recessed return between the outer wall face and the window frame, measured
as a depth. It is why a pane plane sits behind the wall face, and it is the part
of an opening a brush cannot reach from outside.

---

#### Transom

A small window above a door or above another window, hinged on a horizontal edge
when it opens.

Distinct from: mullion (a vertical member between panes).

---

#### Mullion

The vertical member between two panes or two parts of one window.

### Scene content

The families a generated scene is dressed from. They are categories of our
content library, not things a job names.

---

#### Vegetation

Trees, hedges, shrubs, and planting, as low-resolution forms that stay
recognisable after decimation: trunk, root, branch, canopy, hedge, shrub,
topiary, and plant.

---

#### Clutter

The ordinary objects a real job site has: bins, planters, garden furniture,
bicycles, parked cars, and stored equipment. Clutter is a scene category, not a
word for "anything we did not represent".

---

#### Outbuilding

A shed, garage, greenhouse, or similar structure on the job site that is not the
house.

---

#### Hedge

A planted screen along the edge of the job site or between parts of the garden,
trimmed to a face. It is both an obstacle and a privacy screen a technician has
to work around.

### Policy

#### Autonomous operator

The software policy, and only the software policy. An autonomous operator
controls the machine by sending [actuator commands](#actuator-command), and
never touches it.

Distinct from: [human operator](#human-operator), a person who holds the
controls.

`In code:` `ActuatorCommandAuthority.AUTONOMY`.

---

#### Pane target

A pane selected for cleaning, with the geometry and the start and retraction
poses needed to reach it.

`In code:` `PaneTarget`, `MastTargetPose`.

---

#### Pane coverage

The part of one pane a cleaning pass has actually brushed. It is a property of
the motion, not a claim about the result: a pane can be covered and still dirty.

---

#### Pane coverage band

A horizontal strip of a pane that a set of cleaning strokes crosses, ordered
from the top of the window down. A window taller than the named three emits
more pane coverage bands and repeats `LOWER_BOX`.

`In code:` `pane_coverage_band_index`.

---

#### Pane completion

The judgement that one pane is done: the pass finished, the pane coverage is
what was planned, and the remaining dirt does not call for another pass. It is
one input to job completion, never the whole of it.

---

#### Working position

Where a [window face](#window-face) is worked from: the chassis position and
heading the robot stops at before it raises the mast, expressed as a stand-off
from the window's qualified approach pose. It is searched, not fixed, because
the stand-off that reaches a pane and the stand-off that leaves the mast upright
are different at different heights.

One working position reaches one **zone**: the part of a window face it can
clean without the chassis moving. A narrow window face is one zone; a window
face wider than one position's reach is several, each worked from its own
position, and the reposition between them is a support cycle. A zone cleaned end
to end from one position is a **static pass**. At P0 one position cleans one
window face.

`In code:` `WorkingPosition`, `plan_working_position`.

---

#### Feasible working position

A [working position](#working-position) that stands on ground which carries the
stance, lies inside the stay region, keeps the planning slope and the predicted
per-edge tipping margin across the whole pass, seats every required stroke in
the permitted stroke, clears the building with the boom and brush, and covers
the required regions. The conditions are
[the workable window face decision](policy/architecture.md#the-workable-window-face-decision).
A candidate that fails any one is refused with that condition named, never
clamped into a usable position.

Distinct from: [working position](#working-position), which is the pose and what
it reaches, whether or not it is feasible.

---

#### Workable window face

A [window face](#window-face) the policy will attempt because at least one
[feasible working position](#feasible-working-position) exists on the current
estimated map. The policy answers it once per window face with
[the workable window face decision](policy/architecture.md#the-workable-window-face-decision);
window order, navigation, and cleaning read that answer rather than deciding
again.

Distinct from: [window pane cleanability](#window-pane-cleanability), which is
the scene's intent and says nothing about whether a position exists.

---

#### Working stand-off

The signed distance from a window face's qualified approach pose to its
[working position](#working-position), along the approach heading. Positive is
closer to the wall.

---

#### Mast path planning

Deciding how the mast travels from the pose its joints report to the pose the
plan wants, on the estimated map, so the boom, the rigid head, and the tips stay
outside every scene object's clearance. It is the plan-side half of the
[mast guardrail](#mast-guardrail): the guardrail clamps each applied step, and
this is the route that clamp is applied to.

Distinct from: the mast guardrail in the plan, which is the lane and the working
position the cleaning plan holds; mast path planning is the move between two
poses, including the ones the plan does not name.

---

#### Mast path

The ordered mast poses a [mast path planner](#mast-path-planner) returns, with
the clearance each one keeps. It is a sequence of poses, never a velocity and
never an [actuator command](#actuator-command).

---

#### Mast path planner

The component that answers one mast path request with a [mast path](#mast-path)
or with a refusal naming the scene objects in the way. It reads the
[mast guardrail](#mast-guardrail) keep-out volume set and defines no clearance
of its own.

---

#### Window order

The order the windows in a job are cleaned in, and the reordering that follows a
failure, a skip, or a new [policy observation](#policy-observation). It is a
plan, not a queue: what is left can be reordered, and what is done cannot.

`In code:` `JobWorkflow`, `policy/features/window_order/sequencing.py`.

---

#### Model-backed predictor

The component in the policy that answers one or more
[prediction requests](#prediction-request) with a [prediction](#prediction),
identified by its role: slow decision, fast execution, or task-specific safety.
One predictor may answer several capabilities, and one
[prediction origin](#prediction-origin) may serve several predictors. A task
with a fixed-rule answer gets no model-backed predictor.

`In code:` no single type; `PredictionOriginType` records the prediction origin
of each answer.

Distinct from: [model provider](#model-provider), the external adapter that
serves an origin; a [fixed rule](#fixed-rule), which answers without a
model-backed prediction.

---

#### Fixed rule

A step the software decides by code and configuration, not by a trained
prediction: the same answer for the same inputs. The safety envelope, the
cleaning sweep, and the pane coverage and job completion accounting are fixed
rules.

Distinct from: a [model-backed predictor](#model-backed-predictor), which
answers from trained weights.

---

#### Prediction request

The question the policy asks one [prediction origin](#prediction-origin),
written independently of which origin answers it: the simulation interval in
which the answer is valid, the revision of every input it reads, the inputs it
may use and the reason for each it cannot, the typed task, and the forms its
answer may take. The origin and its configuration are recorded on the separate
invocation, so an oracle reference policy, a rule-based baseline, an episode
replay, and a model-backed policy can be scored against one request digest.

Distinct from: [policy observation](#policy-observation), which is what the
policy sees rather than what it asks; [policy proposal](#policy-proposal), which
is what comes back.

---

#### Prediction

What one [prediction origin](#prediction-origin) returns for one
[prediction request](#prediction-request): a label, a detection, a target, a
pose, a trajectory, or a judgement. It is what came back, not what the policy
decided to do with it. The policy turns the part it can act on into a
[policy proposal](#policy-proposal), and runtime safety decides whether any of
it may move the robot.

Distinct from: [policy proposal](#policy-proposal), the bounded suggestion the
policy considers for action; [policy observation](#policy-observation), which is
the input rather than the answer.

---

#### Policy proposal

A [prediction](#prediction), or a rule the policy holds, put forward for action:
a target, a pose, a trajectory, a label, a judgement that a pane or a job is
complete. A policy proposal is an input to a decision and never the decision;
command authorization decides whether it is current, authorized, stable, and
collision-free.

`In code:` no single type; `Trajectory2D` is a navigation policy proposal, and
`PredictionOriginType` records the prediction origin of each one.

Distinct from: [actuator command](#actuator-command), what is sent to an
actuator after authorization.

---

#### Internal representation

Everything the policy carries between steps that is not the
[policy observation](#policy-observation) in front of it: the estimated map, the
observations behind it, how far the job has got, and the uncertainty on each of
those. It is what makes the policy closed-loop rather than a per-step function,
and what an episode replay has to reproduce to show a decision was made for the
recorded reasons.

Distinct from: [policy observation](#policy-observation), what the policy is
handed at one step, and [policy proposal](#policy-proposal), what it hands back;
a world model, which also predicts what an action would cause and which this
policy does not have; [runtime state snapshot](#runtime-state-snapshot), which
is what the runtime knows about itself rather than what the policy knows about
the job site.

---

#### Belief state

The uncertain part of the [internal representation](#internal-representation):
what the policy currently thinks is true about the job site, where each field
came from — measured, inferred, or predicted — and how much to trust it. A
conflict becomes an ambiguity or a refusal, never a last-writer-wins overwrite.

---

#### Policy observation

What the policy is allowed to see at one step, already projected for it:
versioned sensor channels, camera intrinsics and extrinsics, the job site,
robot, and sensor frames, a localization estimate, measured chassis and joint
values, semantic identity, and an explicit note for every missing, occluded,
unsupported, stale, or failed channel. It never carries the exact simulated
pose; training and evaluation keep the policy observation itself.

Distinct from: [runtime state snapshot](#runtime-state-snapshot), which is the
runtime's own status and not what the policy sees; [agent state](#agent-state),
which is both slices together.

`In code:` `PolicyObservation`,
`runtime/features/control_loop/models/policy_observation.py`; persisted as
`PolicyObservationRecord`.

---

#### Policy observation record

The stored form of a [policy observation](#policy-observation): the channels,
frames, estimates, and missing-channel notes the policy was handed at one step,
persisted for the policy and for an authorized join.

Distinct from: [policy observation](#policy-observation), the value the policy
reads at the step.

`In code:` `PolicyObservationRecord`,
`evaluation/features/job_records/truth.py`.

---

#### Pane surface

The cleanable rectangle of one [pane](#pane): its plane, outward normal, bounds,
and accessibility, expressed in the job site frame.

Distinct from: [pane](#pane) (the glass and its assembly), mounting surface (the
face a sensor or a bracket is fixed to).

`In code:` `ResidentialPaneSurface`.

---

#### 3D detection

A pane, door, obstacle, or feature found in an image, placed on the job site: a
position, an extent, and an uncertainty in the job site frame, plus the
[scene object](#scene-object) it is, so that the same pane seen from another
view is still the same pane. Collision checks, reach checks, and identity all
read this, never the 2D box it came from.

Distinct from: 2D detection (a region in one image, with no depth), instruction
grounding (linking a spoken instruction to the job site), and the estimated map
(the whole account of the job site, not one scene object).

---

#### Estimated map

The robot's own estimate of the job site, built from its observations and kept
up to date as more arrive: geometry, occupancy, and the uncertainty each policy
observation supports. It is what navigation plans against and what the
localization estimate corrects to, and it is never the scene.

Distinct from: the [scene](#scene), which is what the robot is trying to infer;
[3D detection](#3d-detection), which resolves one scene object at one moment.

---

#### Model provider

The external adapter that answers a model-backed prediction: Amazon Bedrock,
OpenRouter, OpenAI, Anthropic, Qwen, or a local weights server. It owns an
endpoint, credentials, the deployed checkpoint identifier, and its own timeout,
retry, and failure behaviour. It is an adapter around someone else's API. It is
not the weights and not the [prediction origin](#prediction-origin) recorded on
an experiment result.

Distinct from: [prediction origin](#prediction-origin), which records what
produced an answer; the weights and inference configuration, which identify the
checkpoint behind a `MODEL_PROVIDER` prediction.

---

#### Oracle truth

The task answers held away from the policy: the exact target, the expected
outcome, the spawn transform, and which job attempts count. Available to
training and evaluation, never to a policy input.

Distinct from: [job specification](#job-specification), which is the scene's own
definition of what the job is, without the evaluator's privileged extras.

`In code:` `evaluation/features/job_records/truth.py`.

---

#### Oracle reference policy

The fixed reference implementation used as a plumbing baseline: it reads
[oracle truth](#oracle-truth) to produce targets and poses, so it measures the
moving parts, not a learned capability. It is not an upper bound. No attainable
planning bound knows the best job for a scene, so the job-level comparison is a
recorded human expert.

`In code:` `policy/features/cleaning/`.

---

#### Job specification

The scene's own definition of what the job is: which panes are targets, which
are expected to be manual or out of scope, and therefore what job completion
means for that scene. Which job attempts count is derived from it, and it is
created with the scene rather than chosen by the policy. The classes are scene
intent, and the specification carries no reachability flag; the policy decides
whether a target window face is [workable](#workable-window-face) from the
[estimated map](#estimated-map).

Distinct from: [oracle truth](#oracle-truth), which is the evaluator's
privileged view of the same thing plus the exact simulated pose.

`In code:` `ResidentialJobSpecification`.

### Runtime

#### Robot agent

The software that runs on the robot and does the deciding: runtime, policy,
telemetry, and the actuator command path to the firmware. Firmware executes and
enforces the interlocks; the robot agent is what a person configures,
supervises, and reads.

`In code:` `src/robot_cleaner/runtime/`, `src/robot_cleaner/policy/`.

---

#### Agent state

Everything the robot agent knows at one step: workflow state and physical mode,
the e-stop, the estimated map and its version, the job site edge margin,
localization and prediction confidence with their freshness, and whether
manual transit
is authorized. It is the runtime state snapshot and the internal representation
together, plus the edge and confidence facts that both of them read.

Distinct from: firmware telemetry, which is what the board measures and reports.

---

#### Actuator command

A bounded request to change one actuator's target, with a sending operator, a
sequence, a timestamp, and an age limit. It is accepted, rejected with a reason
code, or dropped for being stale; there is no fourth outcome.

`In code:` `DriveVelocityActuatorCommand`, `MastPositionActuatorCommand`,
`MastVelocityActuatorCommand`, `WaterSetActuatorCommand`,
`ActuatorCommandResult`.

---

#### Actuator command kind

What an actuator command asks for, independent of the actor that sends it: a
rate ([mast velocity command](#mast-velocity-command)), a place
([mast pose command](#mast-pose-command)), or a switch. The `authority` label
names the actor; the actuator command kind names the request the adapter
answers. The two are independent, so one actuator command kind can carry any
authority.

---

#### Mast velocity command

The actuator command that names a mast rate for each axis and holds those rates
until the next one arrives, including an explicit stop at zero. A person at the
local control panel sends it from held keys; the policy never sends it.

Distinct from: [mast pose command](#mast-pose-command), which names where the
mast should be rather than how fast it moves.

`In code:` `MastVelocityActuatorCommand`.

---

#### Mast pose command

The actuator command that names the mast's yaw, elevation, and extension and
leaves the rates to the adapter. The
[cleaning executor](policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)
sends it.

Distinct from: [mast velocity command](#mast-velocity-command), which asks for
rates rather than a place.

`In code:` `MastPositionActuatorCommand`.

---

#### Mast command lead

How far the mast pose the servos are being driven to runs ahead of the mast pose
the joints report, measured per axis. It is a joint-space distance, so it needs
no estimate of where the brush is: the same actuator command can lead by the
same amount at any extension. A [mast velocity command](#mast-velocity-command)
grows it; a [mast pose command](#mast-pose-command) may ask for a setpoint
farther away, while the applied pose advances toward that setpoint at the axis
rates and stops at the bound until the arm catches up. The lead belongs to the
push: an axis that is released or reversed at its lead is re-based onto the
measurement of that step, so a lead exists only while an actuator command keeps
pushing in the same direction. A lead short of the bound is tracking lag, and
the ramp already returns it
([runtime ADR 04](runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)).

Distinct from: [mast deflection](#mast-deflection), which is the gap between the
joint pose and the brush tip.

`In code:` `mast_setpoint()`.

---

#### Blocked mast axis

A mast axis — one of yaw, elevation, and extension, not a direction in space —
whose applied pose has reached its lead and stopped advancing, because the joint
is not following it. A diagonal key press is solved into rates on more than one
axis, and each is blocked and reported on its own. Blocking is reported, not
raised as a fault: the active operator keeps control and can back off, and an
autonomous move is refused rather than counted as reached. The report clears
when the push ends, and a released or reversed axis holds where it measures.

`In code:` `SimulationRuntimeStateSnapshot.blocked_mast_axes`.

---

#### Runtime state snapshot

What the runtime knows about itself at one step, as the safety gate reads it:
sequence, simulation time, workflow state, physical mode, and whether the e-stop
is active. It answers whether an actuator command may run, and it is not what
the policy sees.

Distinct from: [policy observation](#policy-observation).

`In code:` `RuntimeStateSnapshot`,
`runtime/features/control_loop/models/runtime_snapshot.py`.

---

#### Guardrail

The limit on how much a given policy is allowed to proceed. It bounds the
policy's action against the places the machine may not enter and the loads it
may apply, and it can sit at any level: a policy proposal, a plan, a waypoint,
an actuator command, or an applied step.

Distinct from: [command authorization](#command-authorization), which answers
whether an actuator command may run; a guardrail shapes how far an allowed
action may go. Distinct from the safety envelope, which turns a policy proposal
into an actuator command or a refusal.

---

#### Mast guardrail

The guardrail for mast work: yaw, elevation, extension, the rigid head, and the
bristle tips. It bounds the mast against the scene objects it may not enter and
the contact force the brush may apply.

Distinct from: the [mast](#mast) itself, which it bounds, and the
[navigation guardrail](#navigation-guardrail), which bounds chassis drive. It
can sit at more than one level; name the level when the distinction matters, as
in the mast guardrail in the plan and the mast guardrail at the actuator update.

---

#### Navigation guardrail

The guardrail for chassis drive and local navigation. It bounds the chassis and
the mast's transport pose against the scene objects and the job site edge it may
not cross.

Distinct from: the [mast guardrail](#mast-guardrail), which bounds mast work. It
is the chassis-drive counterpart, and it is not designed yet.

---

#### Mast guardrail keep-out volume

One conservative box standing for one scene object the mast may not enter, with
the clearance for its class and whether the bristle tips may enter it.

Distinct from: the [scene object](#scene-object) itself; the box is the mast
guardrail's conservative stand-in, not the scene object's exact shape.

---

#### Mast guardrail keep-out volume set

The precomputed tuple of mast guardrail keep-out volumes the mast guardrail
reads at one step. It carries no volumes before a work area is installed, and
the mast guardrail then has no scene object to avoid.

Distinct from: the target pane and its frame regions, which are the only mast
guardrail keep-out volumes the bristle tips may enter.

---

#### Mast guardrail keep-out clearance

The shortest perpendicular distance from one of the mast guardrail's bodies —
the boom capsules, the rigid head box, or the bristle tip envelope — to a mast
guardrail keep-out volume's face. A negative value means the body is inside the
volume.

Distinct from: the carrier clearance, which is the rigid carrier's distance to
the pane surface, and the lane clearance, which is the plan's in-plane margin.

---

#### Mast guardrail press limit

The maximum contact force the brush may apply to the pane or frame, with a soft
value and a hard value.

Distinct from: the deepest-tuft compression backstop, which is a depth, not a
force, and the carrier clearance, which is a position.

---

#### Command authorization

The check that answers whether an actuator command may run: operator, workflow
state, physical mode, freshness, sequence, and safety input. It runs before the
actuator command reaches an adapter, and its negative answer is a
`CommandRejectionReason`.

Distinct from: [stability](#stability), which asks whether the machine
physically can rather than whether the actuator command is permitted.

`In code:` `RuntimeSafetyGate`,
`runtime/features/command_authorization/authorization.py`.

---

#### Stability

The part of runtime safety that answers *is the machine physically able*: mass,
slope, support, wind load, and the margin between the current load and the
limit. Stability does not authorize; it refuses.

`In code:` `StabilityEvaluator`, `runtime/features/stability/evaluator.py`.

---

#### Safety review

The account of why an actuator command or a policy proposal was refused, and
the measurement behind the refusal, as a structured reason code. It is what
turns "the robot stopped" into an answer someone can act on.

---

#### Runtime event

One structured, timestamped fact the runtime emits: a workflow state or physical
mode transition, a refusal, a fault, or an actuator command result, named by
`EventName`. It is persisted in the runtime event stream and referenced by the
[episode trace](#episode-trace); a [safety review](#safety-review) reads it to
explain a refusal.

Distinct from: [fault](#fault), the structured finding that a check failed, and
from an application log line, which is not reproducible.

`In code:` `RuntimeEvent`, `EventName`, `runtime/models.py`.

---

#### Freshness bound

The limit on how long an actuator command, a policy observation, or a
support-load measurement stays valid. Expiry is a refusal with a reason code,
never a silent stop, and `FRESHNESS_BOUND_EXPIRED` is the reason it names.

`In code:` `FRESHNESS_BOUND_EXPIRED`, `STALE_ACTUATOR_COMMAND`,
`STALE_SAFETY_INPUTS`.

---

#### Brush contact

The touch between the brush and the glass: the condition the cleaning pass
exists to hold. It is measured as a force or a flag, and losing it is a fault
rather than an absence of data.

`In code:` `BrushParameters`, `CleaningFaultCode.CONTACT_LOSS`.

---

#### Ground contact

The touch between the machine and the ground: a wheel, an outrigger foot, or the
chassis. It is what support load is measured through, and an outrigger without
it cannot authorize mast operation.

---

#### Fault

A structured finding that a check failed, carrying a code from the set of the
part that produced it, and the measurement that produced it. A fault is not a
log line.

---

### Robot mechanism

The machine's mechanism names. The product shows the property owner a brush and
a tank, and technicians learn the rest, but these are engineering words for
engineering parts.

---

#### Mast

The articulated telescopic column that carries the cleaning head and reaches a
pane. It has three degrees of freedom — yaw, elevation, and extension — and its
operation is mutually exclusive with chassis drive.

Distinct from: water-fed pole (the manual tool, which a person holds up),
cleaning head (what the mast carries).

`In code:` `MastTargetPose`, `mast_target_for()`.

---

#### Mast deflection

The displacement of the cleaning head from the pose the rigid kinematic
description predicts, caused by the loads the boom carries. Two loads dominate:
the weight of the mast and head, which acts vertically, and the contact
reaction, which acts along the pane normal. Both bend the boom about its own
axis, so the deflection is a vector whose magnitude grows with extension and
whose direction rotates with elevation. It is not a downward drop, and it has no
single direction.

The consequence is that the commanded pose and the achieved pose differ: a gap
commanded against a pane is not the gap achieved, and the error is the
deflection's component along the pane normal.

`In code:` `elastic_mast_deflection_m`, `elastic_mast_deflection_magnitude_m`,
`maximum_head_deflection_m`.

Distinct from: [tuft](#tuft) compression, which is the brush's own compliance
and acts the other way.

---

#### Working elevation band

The mast elevation range the brush may work in: `30` to `80` degrees above the
ground, with `75` degrees the mobility pose. Outside the working elevation band
the machine refuses the pose, and each end is a structural stop.

---

#### Cleaning head

The assembly at the top of the mast: the brush, its backing, and the rinse jets.
It is positioned by the mast and does not move independently.

---

#### Elevated camera

The camera on the retractable mast above the chassis. It deploys upward for
front-elevation context, window detection, pane selection, and the remote view,
and it turns inside its semisphere housing to look around
([hardware ADR 24](hardware/ADR.md#24-the-elevated-camera-turns-to-look-around)).

It is the only camera that turns; the front, rear, and cleaning-head cameras are
fixed to the part that carries them. It is also the measuring camera: it is held
at a [home direction](#home-direction) while the mast operates and provides the
[brush pose](#brush-pose) from there, and a deviation from home is bounded by a
[pointing window](#pointing-window) that costs the pose until the return is
verified
([hardware ADR 28](hardware/ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays)).

`In code:` (not built to turn yet)

Distinct from: [cleaning-head camera](#cleaning-head-camera), which is fixed,
close to the brush, and never measures the mast.

---

#### Home direction

The pointing angle the elevated camera is held at while it measures. Its two
axes carry absolute feedback at the output, so the angle is read rather than
assumed from the position the mechanism was sent to, and a return that lands off
home is a measured angle rather than an unknown one
([hardware ADR 27](hardware/ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).

---

#### Pointing window

The interval, about `1 s`, during which the elevated camera may be pointed away
from its [home direction](#home-direction) while the mast operates. It opens
only for a turn of at least half a horizontal field from home, about `30`
degrees for the `60` degree lens, it closes on its own, and the
[brush pose](#brush-pose) is unknown from the moment it opens until the return
is verified
([hardware ADR 28](hardware/ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays)).

---

#### Cleaning-head camera

The camera that watches the [brush contact](#brush-contact). It is fixed to the
mast on two rods behind the cleaning head, at the head's bottom edge, and set
back from the mast's forward edge. It sits outside the brush's contact envelope
and does not move with a brush swivel or a head change. Its name is the view it
provides, not a mount on the cleaning head.

---

#### Brush pose

The measured position of the cleaning head and the measured shape of the mast
that carries it, reported together with the head orientation the inertial units
supply, as one estimate in the robot frame. It is the estimate that stands
against [mast deflection](#mast-deflection): the deflection is the error, and
the brush pose is the measurement of where the head actually is.

The orientation in the estimate is an input, not a camera measurement: the
camera solves a translation, and the head inertial unit supplies the rotation.
It never reports the bristles' compression. One optical measurement sees mast
bending, joint play, head compliance, and bristle deflection as one sum, and
nothing in that sum identifies the bristles.

`In code:` `BrushPoseEstimate`, `BrushPoseEstimator`,
`policy/features/cleaning/brush_pose/models.py`,
`policy/features/cleaning/brush_pose/estimator.py`.

Distinct from: [brush contact](#brush-contact) (the condition the contact bound
is built on), [mast deflection](#mast-deflection) (the quantity it estimates).

---

#### Pose marker

A light source fixed to the machine at a known point, whose position the
[elevated camera](#elevated-camera) localises in an image from the camera's
measured direction. Its identity comes from the
modulation it emits, never from its size or its colour, because size is
sub-pixel at range and a monochrome sensor discards colour.

A marker at a mast section exit reports the shape; three or four coplanar
markers on the cleaning head report the head position. The markers do not
report the orientation; the head inertial unit does.

`In code:` `SectionMarkerSpec`, `CarrierMarkerSpec`,
`policy/features/cleaning/brush_pose/models.py`.

Distinct from: a scene light, which is content rather than a measurement.

---

#### Outrigger

One of the two front outriggers the robot deploys before mast operation: a
jacking leg that widens the support base and carries measured load. A deployed
leg locks, and the lock, not the deployment motor, carries the support load.
Mast operation depends on that load, so an outrigger without ground contact is a
rejected actuator command rather than a warning.

`In code:` `STABILIZER_LEFT`, `STABILIZER_RIGHT`, `front_stabilizers_deployed`.

---

#### Deployed stance

The footprint the machine stands on with its legs down: the four wheels and the
two front outrigger pads, each on the ground under it. The support polygon is
taken over these contacts, and the terrain under each one is what the support
and stability checks read.

Distinct from: [working position](#working-position), which is where the chassis
is; the deployed stance also includes the outrigger pads.

### Evaluation

#### Policy qualification runner

The runner for one [policy qualification](#policy-qualification): it reserves
the manifests, freezes the candidate, calls the
[simulation loop](#simulation-loop) once per manifest, and aggregates the
returned [job records](#job-record). It owns the setup, not the loop or the
attempt. It invokes the loop and tallies the result; it does not drive the
policy or host its tools.

Distinct from: the [simulation loop](#simulation-loop), which executes one
episode, and the [record reader](#record-reader), which reads the stored
results.

---

#### Job attempt

One execution of one job by one policy candidate, from start to a single
recorded outcome. Every job attempt has exactly one outcome and exactly one
entry in [counted job attempts](#counted-job-attempts), whether it succeeded,
timed out, failed, crashed, or ended safely incomplete.

---

#### Counted job attempts

The [job attempts](#job-attempt) that a success rate is computed over. They are
fixed once, from the [job specification](#job-specification), before the run,
and include every failed, timed-out, prediction-origin-failed, and
safely-incomplete job attempt. Nothing is removed afterwards, so a rate cannot
be improved by dropping a result.

---

#### Job condition quota

A named group of [job attempts](#job-attempt) that share one condition which can
make a job harder or easier — property form, access side, target height, ground
material, terrain, frontage grade, access width, water supply, or dynamic change
— together with the least number of attempts a
[policy qualification suite](#policy-qualification-suite) must hold in that
group, so a result cannot be carried by the easy jobs. The group is named by its
condition (`narrow-access`), never by a number, and its minimum is declared with
the policy qualification suite before any result is seen. "The quota" without a
named condition is ambiguous.

`In code:` `ENV_012_JOB_CONDITION_QUOTA_MINIMA`,
`mandatory_job_condition_quota_counts`, `derive_synthesis_strata()`.

---

#### Target height band

The range of window height a [job condition quota](#job-condition-quota)
covers. A multi-storey job exercises more than one target height band, so a
policy cannot pass on ground-storey windows alone.

---

#### Policy qualification suite

A named, frozen set of manifests with its revisions and its job condition
quotas, chosen before any result is seen. Once a policy qualification suite has
produced a result it is regression data and cannot be used as a policy
qualification suite again.

---

#### Policy qualification

The one run that measures the policy's [job completion](#job-completion) rate
against the bar its job tier requires: `EASY` for P0, `STANDARD` for P1, and the
mixed policy qualification suite for P2, as
[the product requirements](prd.md#acceptance) set them. It runs on a frozen
[policy qualification suite](#policy-qualification-suite) of jobs the policy was
never tuned against, once, with every eligible [job attempt](#job-attempt)
counted. It is run once because a policy qualification suite you may tune
against stops measuring anything: after one it is regression data, and the next
attempt needs a new one.

Distinct from: a development run, which may be tuned against.

---

#### Spawn admission

The check that one candidate robot spawn pose can be used: it stands on ground
the scene provides, it is clear of the scene objects, and it lies inside the job
site edge. It admits or refuses one pose; it never measures the policy.

---

#### Episode

One recorded run of the system under test from reset to termination: the policy
observations, the actuator commands and their results, the faults, the events,
and the outcome, aligned on simulation time. A full job run is one episode; a
feature-level run such as one pane pass or one route is also an episode. A
[counted job attempt](#counted-job-attempts) is one episode of a job.

Distinct from: the [job attempt](#job-attempt), which is the counting unit; an
episode can be recorded without being counted.

---

#### Episode trace

The append-only trace of one episode, kept as locked hash-chained entries and
replayable to the same digests. The evaluator reads it; the policy and training
read their own stored results ([record reader](#record-reader)), joined only by
an authorized key.

`In code:` `evaluation/features/job_records/trace.py`.

---

#### Experiment record

One dated document under an epic's or feature's `experiments/` that reports one
measurement: the question, hypothesis, data and splits, configuration,
invocations, machine, outcome, failures, and the job records, episode traces,
policy qualification result, reports, and renders it produced. It reports the
measurement; it is not an [experiment result record](#experiment-result-record).

Distinct from: [experiment result record](#experiment-result-record), the stored
result the experiment record cites.

---

#### Experiment result record

The stored result of one model-backed decision, keeping separate answers for the
prediction invocation, the capability it claimed, the policy decision it
changed, the runtime's authorization of the resulting policy proposal, and the
job's outcome. The evaluator reads it to attribute a model-backed failure, and
an [experiment record](#experiment-record) cites it.

Distinct from: [experiment record](#experiment-record), the dated document that
reports a measurement.

`In code:` `ExperimentResultRecord`,
`evaluation/features/job_records/records.py`.

---

#### Training pair

The stored policy observation together with the answer training fits against,
written into the training root and read by training and by an authorized join.

Distinct from: [policy observation record](#policy-observation-record), which
carries no training answer.

---

#### Evaluator record

The stored job specification and expected outcome in the evaluator root, read
only by the evaluator, so [oracle truth](#oracle-truth) stays away from the
policy.

Distinct from: [job record](#job-record), the accounting row for one attempt.

---

#### Record reader

Which of the three may read a stored result: the policy, training, or the
evaluator. The reader decides the type, where that type is stored, and what may
serialize it, so the three are physically separate rather than one type with a
field that says who is looking. Naming a field "internal" is not a separation.

`In code:` `evaluation/features/job_records/truth.py`.

---

#### Data-adequacy audit

A check that the exact data a consumer is about to use is adequate for the claim
about to be made: revisions, frames, calibration, timing, identity, labels,
visibility, continuity, alignment, leakage, failure observability, diversity,
and whether the downstream task can be derived at all. An inadequate audit
routes to the earliest owner of the data and invalidates what depended on it.

`In code:` `M8OracleTruthAudit`, `M8SeedAudit`, `audit_oracle_truth()`.

---

#### Job complication

A named condition of the property that makes a job harder by constraining a
route, a cleaning base, or a pass. It is derived from the compiled scene and
recorded in the [job specification](#job-specification); a tag or a requested
profile name does not create one. The set is closed for P0:
`VEHICLE_IN_PROPERTY`, `NARROW_PASSAGE`, `RESTRICTED_APPROACH`,
`GARDEN_OBSTRUCTION`, `LOOSE_DEBRIS`, `OBSTRUCTED_PANE`, `UNEVEN_GROUND`, and
`OCCUPIED_SITE_CHANGE`. The first three are route-blocking: they can remove a
route or a cleaning base. The rest constrain a pass or the approach without
removing a route; `UNEVEN_GROUND` is the one that first appears in `STANDARD`,
because `EASY` is level or gently sloped.

Distinct from: an `EnvironmentDifficulty` setting, which is a generation input
that varies relief, access, occlusion, clutter, and vehicle proximity, and from
a [scene object](#scene-object), which is the geometry itself.

---

#### Job tier

The capability tier a job belongs to, derived from its
[job specification](#job-specification) and never chosen. It counts target
windows, not the windows the house happens to have: an Irish house has at least
six, so the easy case is a front-only job rather than a small house.

- `EASY`: a front-only job with three or four target windows on one elevation,
  no rear targets, no route-blocking [job complication](#job-complication), and
  level or gently sloped ground. The house may have six or more windows; the
  rear elevation is simply out of scope for this job.
- `STANDARD`: five to twelve target windows across the front and rear, a
  backyard to clean, and up to three job complications. A typical Irish house
  gives eight to twelve.
- `HARD`: larger or more obstructed than `STANDARD` — more than twelve target
  windows, more than three complications, or a route that the access plan can
  only satisfy with a recovery.

The policy qualification suite is mixed: it holds every tier, and the P2 rate is
the rate over the whole of it. A window with several panes counts once for the
tier and once per pane in [job completion](#job-completion).

---

#### Job record

One durable row per [job attempt](#job-attempt): how it ended, why, and whether
it counts towards a success rate. It is the accounting row, not the trace: it
says whether the attempt counted, and points at the trace that shows what
happened.

Distinct from: [episode trace](#episode-trace), which is the step-by-step trace
of the same attempt and is replayable; the [job attempt](#job-attempt) itself,
which is the execution.

`In code:` `JobEvaluation`.

---

#### Episode replay

Re-running a recorded [episode](#episode) from its commands and comparing the
resulting policy observations, events, and digests to the recorded ones within
the recorded tolerance. It is how an [episode trace](#episode-trace) is shown to
be complete.

`In code:` `episode_replay_raw_trace()`.

### Shared names

The vocabulary every epic uses without owning it: units, frames, seeds,
counters, and shapes. Nothing here has behaviour.

---

#### Unit suffix

The measure a field carries, written into its name: `_m` metres, `_s`
seconds, `_deg` degrees, `_rad` radians, `_n` newtons, `_kg` kilograms, `_pa`
pascals. A field with no unit suffix is a count, a ratio, or a dimensionless
scalar.

---

#### Coordinate frame

The frame a pose or a point is expressed in: the job site frame, the simulator's
fixed world frame, the robot frame, or a sensor frame. A pose without a frame id
is ambiguous, and `T_site_sensor` names the two frames a transform joins.

Distinct from: [frame](#frame) (a window's members, Domain) — always qualified.

`In code:` `Transform3D`, `frame_id`.

---

#### Seed

The integer that makes a generated scene, a sampled profile, or a stochastic
test repeatable. A seed is recorded with the parameters it produced, and one
seed maps to one scene.

`In code:` `simulation_seed: int`.

---

#### Step index

The monotonic counter of simulation steps inside one episode. It orders
everything recorded in the episode, and it is not wall-clock time.

`In code:` the simulation clock's `step_count`, and `sequence_id`.

---

#### Geometry primitive

A shape the rest of the system composes from: vector, point, polygon, bounds,
oriented box, and transform. A primitive is shared; a descriptor of one scene
object is published by the content family that creates it.

`In code:` `Vec3`, `Point2D`, `Polygon2D`, `Bounds3D`, `OrientedBox`,
`Transform3D`.

### Repository structure

How the application, its tests, and its documents are cut. These names describe
the tree, never the product.

---

#### Epic

One lasting slice of the application that closes when its
[exit condition](#exit-condition) holds: `simulation`, `policy`, `runtime`, or
`evaluation`. Its code, tests, and documents sit at the same path under
`src/robot_cleaner/`, `tests/`, and `docs/`. It has its own infrastructure,
which no other epic may import, its own decisions, and its [features](#feature).
The list is closed. An epic closes at the tier its exit condition names, and
that condition has to hold at every higher tier; an epic whose condition names
no tier closes when it first holds and is re-verified, not reopened, at each
later tier. Closing an epic ends its delivery, not its code.

Distinct from: a part of a window, of a cleaning pass, or of the machine, which
is ordinary English and never names an epic; and a
[delivery code](#delivery-code) (a moment in delivery, not a slice of the
application).

---

#### Nested epic

An [epic](#epic) inside another epic, one level deep at most. The scene under
simulation is the only one: the assembled scene, with its own infrastructure,
decisions, and features. It closes with its parent.

---

#### Feature

One vertical slice of an [epic](#epic): its requirements, code, tests, and
documents share one path suffix, and nothing about it lives anywhere else. Its
name comes from the domain, never from the work that delivered it.

Distinct from: a feature found in an image, which is a
[3D detection](#3d-detection) once it is placed on the job site.

---

#### Exit condition

The named check whose pass closes an [epic](#epic). It is a check that can fail,
never a judgement that the work feels finished. Each epic states its own in its
documents; whether it has passed is delivery progress, not part of the
definition.

---

#### Manual verification

The acceptance of one [feature](#feature) that a person performs by running its
cases and recording a verdict. It is not a test: a test asserts what CI runs,
and manual verification judges what the owner saw. Its cases live in the
feature's `manual-verification.md`, its entry points under
`scripts/manual-verification/<epic>/.../<feature>/`, and their output in the
`artifacts/` directory beside each entry point.

`In code:` none; the tree does not exist yet.

### Delivery

#### Delivery code

A short label for one moment in delivery: a milestone, a delivery batch, or a
content batch. A delivery code is a bookmark, not a concept. It is never used as
a noun, a package name, a module name, a field, or a heading, and the capability
it delivered is named by the term the table gives. Three outcomes, and every
code below has exactly one: **named** (a term now names the capability),
**retired** (the label named no capability of its own), or **deleted** (it
carried nothing worth keeping).

`M8-FINAL` is the acceptance run of `M8` and follows `M8`'s outcome. Any other
label of the same shape is a delivery code under the same rule.

| Code | Capability | Outcome |
| --- | --- | --- |
| `M1` | robot runtime and actuator command lifecycle | retired |
| `M2` | safety enforcement and remote supervision | retired |
| `M3` | articulated robot and motion | retired |
| `M4` | stability and wind safety | retired |
| `M5` | autonomous pane cleaning | retired |
| `M6` | multi-window job execution | retired |
| `M7` | autonomous navigation inside the job site | retired |
| `M8` | procedural residential scene generation | retired |
| `M9` | policy-ready simulation and data handoff | retired |
| `M10` | policy contracts and stored result types | retired |
| `M11` | closed-loop reference policy scored against oracle truth | retired |
| `M12` | first realistic evaluations | retired |
| `M13` | model-backed 2D perception | retired |
| `M14` | 3D detection and persistent scene object identity | retired |
| `M15` | estimated map, localization, and belief state | retired |
| `M16` | model-backed terrain and support estimation | retired |
| `M17` | job completion, wind, brush contact, hose, and water estimation | retired |
| `M18` | slow omnimodal reasoning policy | retired |
| `M19` | fast embodied action and cleaning supervision | retired |
| `M20` | integrated model-backed robotic policy | retired |
| `M21` | integrated reliability evaluation and improvement | retired |
| `M22` | 90% autonomous job completion policy qualification and paper result | retired |
| `O1` | terrain and street base | named |
| `O2` | house structure | named |
| `O3` | openings | named |
| `O4` | glazing | named |
| `O5` | front garden | named |
| `O6` | backyard | named |
| `O7` | vegetation | named |
| `O8` | imported assets | named |
| `O9` | neighbourhood context | named |
| `ENVF-1` | scene admission step | retired |
| `LOAD-1` | scene loading stage | named |
| `OBS-1` | policy observation | named |
| `TRUTH-1` | record reader | named |
| `TRACE-1` | episode trace | named |
| `DQA-9` | common-source data-adequacy audit | named |
| `DQA-10` | model-program input data-adequacy audit | named |
| `DQA-11` | reference-loop data-adequacy audit | named |
| `DQA-12` | paired comparison data-adequacy audit | named |
| `DQA-13` | 2D perception data-adequacy audit | named |
| `DQA-14` | 3D detection data-adequacy audit | named |
| `DQA-15` | temporal and map data-adequacy audit | named |
| `DQA-16` | terrain and support data-adequacy audit | named |
| `DQA-17` | job completion, wind, and hose data-adequacy audit | named |
| `DQA-18` | slow-context data-adequacy audit | named |
| `DQA-19` | embodied sequence data-adequacy audit | named |
| `DQA-20` | integrated scene data-adequacy audit | named |
| `DQA-21` | evaluation data-adequacy audit | named |
| `DQA-22` | pre-run policy qualification data-adequacy audit | named |
| `R3E` | mast compliance | named |
| `TRACE-001` | review-portfolio defect finding, first | deleted |
| `TRACE-002` | review-portfolio defect finding, second | deleted |
| `TRACE-003` | review-portfolio defect finding, third | deleted |

## Don't say

Never in product text, document prose, technical documents, or code. The table
is written to be parsed: a `Don't say | Say` header, the separator, and the data
rows, ending at the next `##` heading. The table is data, not a rule of its own:
adding a row is a content change, and the table only grows. Removing a row is a
recorded decision, not an edit. See [the Don't say table](#the-dont-say-table)
for how a row is matched.

| Don't say | Say |
| --- | --- |
| qualification | policy qualification |
| site | job site |
| boundary | job site edge, or name the wall, fence, or hedge |
| observation | policy observation, or runtime state snapshot — say which |
| proposal | policy proposal |
| belief | belief state |
| task truth | job specification |
| truth separation | record reader |
| audience | record reader |
| run record | job record |
| record | name the kind: job record, experiment record, experiment result record, episode trace, policy observation record, training pair, evaluator record, runtime event |
| command | actuator command |
| jog / jogs / jogging / jogged | mast velocity command, held key, or joint motion — say which |
| evidence | name what it is: job record, episode trace, policy qualification result, data-adequacy audit |
| object | scene object, or name the thing: pane, door, obstacle |
| agent | robot agent |
| grounding | 3D detection, or instruction grounding — say which |
| reconstruction | estimated map |
| suite | policy qualification suite |
| coverage | pane coverage |
| completion | job completion, or pane completion — say which |
| denominator | counted job attempts |
| bundle | scene artifacts |
| replay | episode replay |
| stratum / strata | job condition quota |
| leaf | opening panel |
| facade | front elevation, or rear elevation — say which |
| instantiate / instantiation / populate / population | create / copy / seed |
| materialize / materialized / materialization | name the concrete output |
| normalize / normalized / normalization | combine / turn into |
| payload | the typed data model or the request body |
| DTO / `JsonRecord` / `JsonPayload` / `map[string]any` / `dict[str, Any]` | the typed data model |
| slug | path label or prefix |
| repo | repository |
| surface / surfaced / surfacing | pane surface, mounting surface, road surface — say which |
| state / state machine | workflow state, channel state, run state — say which |
| artifact | scene artifacts, artifact reference, or the specific deliverable — say which |
| band / bands | name the band: working elevation band, vertical extent band, frontage grade band, target height band, wall band, pane coverage band, working elevation bands, vertical extent bands, frontage grade bands, target height bands, wall bands, pane coverage bands |
| provenance | where it came from |
| deterministic | name the guarantee |
| fail closed | reject / refuse with a reason |
| idempotent | safe to retry |
| de-duplicated | duplicates removed |
| immutable | kept / never overwritten |
| provider | model provider, or prediction origin |
| knob / knobs | option, or the field or variable that holds it |
| kind | name the kind of what |
| user | name the role: cleaning company, field technician, remote supervisor, property owner |
| control source | the active operator, or the authority label |
| the operator, an operator | human operator, or autonomous operator |
| customer | property owner, or the cleaning company — say which |
| homeowner | property owner |
| blueprint / skeleton | the actual thing |
| overlay | name the source |
| what-if, in dev, live preview | the named result or status |
| a bare stage code (`O3`, `M9`, `ENVF-1`, `04b`, `Stage 5`) | the capability name — see Internal, delivery code |
| environment | scene, or simulator backend — say which |
| layout | job site topology, scene arrangement, or the named structure |
| world | scene, or world frame — say which |
| pole | mast for the robot's column; water-fed pole for the manual tool |
| watchdog | freshness bound |
| orchestration | window order |
| oracle | oracle truth, or oracle reference policy — say which |
| model | data model, model provider, model-backed prediction, mechanism description — say which |
| pipeline | scene assembly stage, or policy qualification |
| stage | OpenUSD stage, or the named scene stage — say which |
| handler / service / manager / engine / util | name what it does |
| sub-part | nested epic |
| spike / spikes | force transient, brush contact force limit, or height discontinuity — say which |

## Proposed additions

Names still under decision. Nothing here is a term yet; once one is settled it
moves to its section, with or without code.

- **job site topology** — the lot polygon, the terrain footprint, the stay
  region, the no-go regions, and the job site frame. Internal; today it is
  `ResidentialSiteTopology` and `site.local`.
- **chassis inertial unit** — the six-axis unit rigid to the chassis that
  measures the vehicle's orientation. Internal.
- **camera inertial unit** — the six-axis unit rigid to the elevated camera's
  housing that measures the camera's own orientation. Internal.
- **head inertial unit** — the six-axis unit at the mast tip that measures the
  head's orientation and the wobble the preload is sized against. Internal.
- **translation solve** — the optical solve that recovers the head origin from
  the marker bearings once the inertial units supply the rotation. Internal.
- **mast guardrail height ceiling** — the plane above the highest window top in
  the job, plus the margin, that no part of the boom, the head, or the tips may
  cross. Internal; it is specified and not implemented.
- **adhesion cleaning head** — a cleaning head that holds itself to the pane
  with a pressure difference, so the mast positions it rather than presses it.
  Internal; a research concept, not a requirement.
