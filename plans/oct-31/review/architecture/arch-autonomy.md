# Architecture deep dive: Autonomy

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
6 critical, 7 high, and 0 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# Architectural gap analysis — autonomy (AUTO)

Scope: perception, estimation, world model, planning, and motion control, and the
autonomy/supervision boundary. Read-only audit of
`docs/prd.md`, `docs/policy/`, `docs/runtime/`, `docs/simulation/`,
`docs/hardware/`, and `docs/glossary.md` as of 2026-10-31.

These are missing or under-specified architectural decisions, not textual
defects. Each entry states the decision the design must make, what the documents
actually contain, and why the absence matters for the measured claim (job
completion rate on the frozen qualification suite) and for the physical product.

---

### AUTO-1 · The sensor suite is a renderer contract, not a sensor architecture

Severity: critical

What the architecture must decide: which physical sensors exist, at what rate and
latency, in which frames, with which ranges and failure modes, and which of them
is the source of the geometry the rest of the stack assumes.

What exists today: `hardware/architecture.md` lists four camera roles, an
inertial unit, support-load and actuator feedback, and water flow. The policy
input contract (`runtime/features/control-loop/data-models.md`) carries four
channels per camera role — `rgb`, `depth`, `semantic`, `normal` — plus
`MeasuredRobotState` (chassis velocity, joint positions, contacts) and a
localization estimate. `ObservationIdentity` names a "sensor-rig revision", and
the file trees place `RobotMountedSensorRig` in `evaluation/data/`, but no
document owns the rig: no table of sensor ids, modalities, rates, latency,
mounting frames, fields of view, or failure modes exists anywhere.

What is missing: (1) any depth source — no depth camera, stereo baseline, or
structured-light sensor is specified, yet depth is a policy channel and 3D
detection depends on it; (2) a stated odometry source — "actuator position and
current feedback" implies wheel encoders but no rate, resolution, or slip model
is given, and the localization estimate's physical basis is unstated; (3) any
absolute position reference, so the job-site-frame localization has no stated
physical mechanism (GNSS is explicitly rejected as a sole source); (4) a rate and
latency for every sensor, and the capture-to-observation pipeline; (5) a rule for
privileged channels: `semantic` and `normal` are renderer products, and
`perception.md` names "the semantic render of the same view" as the *oracle-backed
reference* for 2D perception, while the same artifact is handed to the policy as
a channel.

Consequence: the simulated robot can perceive geometry the physical robot cannot.
A depth/semantic/normal channel makes pane detection, 3D placement, and terrain
classification look solvable in simulation and unsolvable on hardware, and it
silently converts a "model-backed perception" claim into an oracle claim. No
result at any tier is evidence about the product's sensing.

Where it should live: a new `docs/hardware/sensing.md` (sensor table, frames,
rates, latency, failure modes, calibration coupling) plus an
`observation channel` rule in `docs/runtime/features/control-loop/` stating which
channels are physical, which are simulator-only, and which tier may read them.

Recommendation: publish one sensor contract with per-channel availability by
platform (`simulated`, `bench`, `field`), decide the depth source explicitly
(stereo, ToF, or monocular with a stated error bound), and either remove
`semantic`/`normal` from the policy observation or declare them a debug-only
channel that cannot feed a counted attempt.

---

### AUTO-2 · Calibration and sensor health are not a subsystem

Severity: critical

What the architecture must decide: how intrinsics and extrinsics are produced,
stored, versioned, verified in the field, and invalidated; what triggers
recalibration; how a contaminated, occluded, drifted, or failed sensor is
detected and what the machine does next.

What exists today: `CameraCalibration` is a per-observation value (intrinsics,
`robot_from_sensor` extrinsics, a revision). `data.md` treats calibration as a
data-audit dimension and a failure code (`CALIBRATION_OR_FRAME_INVALID`).
`hardware/architecture.md` says mast detachment "makes the attachment and
recalibration workflow a routine field action" without describing that workflow.
`hardware/mechanism.md` requires the head-pose channel to carry a calibration
revision and a conservative error bound, lists spray, vibration, impact, and
cable routing as head-camera hazards, and leaves the head-pose sensing method
(IR emitters, stereo, inertial aiding, fibre strain) as an open experiment.

What is missing: no calibration procedure, no reference target or rig, no
acceptance tolerance, no interval or event-driven recalibration policy, no
storage/lifecycle for calibration revisions, no thermal or mechanical drift
model, no per-sensor health signal (lens contamination, emitter failure, partial
occlusion, frame drop) beyond the six `ChannelState` values, and no rule linking
a calibration change to the invalidation of maps, pane geometry, and coverage
accounting. "A model decides whether the view is degraded by spray or
reflection" is a perception task, not a sensor-health mechanism, and it cannot
certify that the extrinsics used for a 3 cm alignment are still valid.

Consequence: alignment accuracy is the product's core physical act, and its
error budget is unowned. A mast refit or a bumped camera silently shifts every
subsequent pane placement with no detection and no invalidation, and the safety
architecture's confidence gates cannot see it because a stale calibration still
reports `AVAILABLE`.

Where it should live: `docs/hardware/sensing.md` (calibration lifecycle) with a
runtime-side `sensor health` contract in
`docs/runtime/features/control-loop/`, and an invalidation rule in
`docs/policy/perception.md`.

Recommendation: define calibration as a versioned artifact with an owning
procedure, a field verification check after every mast refit and at job start, a
drift/failure detector per sensor, and an explicit statement of which downstream
beliefs and maps a calibration change invalidates.

---

### AUTO-3 · There is no state estimator, only per-field providers

Severity: critical

What the architecture must decide: what robot state exists, which measurements
produce it, how the estimates are fused and checked against each other, what
uncertainty they carry, and what happens when they diverge.

What exists today: `LocalizationEstimate` is a 2D position, a frame id, a scalar
confidence, and a timestamp — no heading, no velocity, no attitude, no
covariance, no slip. Chassis velocity, joint positions, and contacts arrive
separately in `MeasuredRobotState`. Attitude and support loads arrive separately
through the stability input. Mast head pose is "reconstructed from yaw,
elevation, and extension", which `mechanism.md` states cannot observe elastic
bending, joint play, compliance, or slip. `policy/architecture.md` requires the
belief state to represent "robot pose and localization uncertainty" and the
"disturbance estimates of wind, contact, hose, and water", and
`policy/perception.md` says the belief state "is not built at runtime".

What is missing: no state vector, no fusion architecture, no prediction/propagation
step, no consistency gate between independent estimates (odometry vs. visual vs.
inertial vs. contact), no divergence detection or reinitialization procedure, no
slip estimate even though slip is named as a safety question answered by the
fixed-rule envelope (`policy/architecture.md`) and the stability feature has no
traction or slip term at all, no mast-state
estimate that combines kinematics with the head-pose channel, and no rule for how
a divergence propagates into the conclusions that used the state.

Consequence: every downstream consumer invents its own notion of "where the
robot is". Navigation checks a 2D point with no heading while approach poses
carry heading; the controller needs velocity and attitude; stability needs
attitude and load; cleaning needs head pose. Nothing detects the case that
matters most — a confident but wrong pose — and the "stop when localization is
uncertain" invariant reduces to a self-reported number.

Where it should live: a new `docs/policy/estimation.md` (state definition,
fusion graph, uncertainty representation, consistency and divergence rules),
consumed by `docs/policy/perception.md` and
`docs/policy/features/navigation/`.

Recommendation: define one robot-state estimate as a typed value with per-component
provenance and uncertainty, a documented fusion and prediction step, innovation
gates that raise a named fault on divergence, and an explicit reinitialization
path. Keep it separate from the semantic map so each can be validated on its own.

---

### AUTO-4 · The job site edge and stay region are given, not inferred

Severity: critical

What the architecture must decide: whether the work region is an input or an
inference, which component derives it from sensor data, how its uncertainty is
represented, and how a derived region reconciles with a job specification that
also declares one.

What exists today: the acceptance text requires the policy to "infer the job site
edge with no per-job mapping by the field technician", refuse a trajectory that
leaves it, and stop when "the edge or the localization estimate is uncertain".
At the same time `ENV-001` requires every scene's job specification to define
"the work region, the routes and cleaning-base candidates", and the scene
derives `stay_region` and `no_go_regions` from declared house-structure fields.
Navigation reads `SiteGeometry` from a "geometry source: the oracle-backed source
today, the estimated map when it exists", with a fixed `0.3 m` stop buffer, `0.8`
semantic confidence, and `0.5 s` maximum age.

What is missing: the inference itself has no owner. There is no algorithm or
contract for turning observations into a stay region, no representation of
"unknown" versus "outside the site", no mechanism for reconciling the job
specification's declared region with the estimated one (which wins, when may the
estimate widen or shrink it, and what happens on disagreement), and no derivation
of the buffer from localization error, stopping distance, or sensor latency. The
PRD's own open question — "which estimated-map and reasoning outputs reliably
distinguish the drive, the gates, the public footpath and road, and the
neighbouring property" — is unanswered.

Consequence: the single fixed-rule safety invariant that protects the product
(never leave the property) is enforced against a polygon the scene supplied. P0
can pass while the actual capability is absent, and the physical product has no
designed way to obtain the region. Any disagreement between the map and the job
specification has no resolution rule, so either one silently becomes the
authority.

Where it should live: `docs/policy/perception.md` (edge inference as a named
responsibility with its own evidence and uncertainty), a decision in
`docs/policy/ADR.md` on map-versus-job-specification authority, and the buffer
derivation in `docs/policy/features/navigation/`.

Recommendation: split the concepts explicitly — a *declared* region used to
qualify a scene, an *estimated* region the policy must produce from observation,
and an intersection rule that never lets the estimate widen the declared region
in a counted attempt. Derive the buffer from the state estimator's error bound
and the braking model rather than fixing it at `0.3 m`.

---

### AUTO-5 · The estimated map has no representation, query contract, or lifecycle

Severity: critical

What the architecture must decide: what the map is made of, at what resolution,
how it is queried, how it is updated and invalidated, how it is persisted and
reused, and how unobserved space is represented.

What exists today: `perception.md` says the map holds geometry, occupancy,
semantic stay/no-go regions, and per-observation uncertainty, and that "software
owns the resolution, the query interface, and the refusal when the confidence or
the age is outside the configured bound". The glossary defines it as "never the
scene". There is no data model, no resolution value, no query type, no update
rule at map level, and no persistence. Association is defined for new detections
against existing scene objects, but not for map cells, regions, or surfaces.
`OPR-008` (a reusable scene map for a recurring property) has no storage or
reuse design, and `MOB-016` requires a "rebuilt and validated work region" after
manual transit with no rebuild procedure.

What is missing: unobserved/occluded space, per-object confidence and staleness
at map level, a merge rule for overlapping observations, a retirement rule for
objects that are no longer seen, front-to-rear and around-corner transitions
(through side access, where the observed geometry changes abruptly), lighting and
occlusion changes that degrade a detector, frame conventions beyond a single
`site.local`, and an active-perception policy: which viewpoint to take, when to
re-observe, and how an unknown region is resolved before a route or a base is
chosen. "The policy re-observes" appears in the loop, but nothing decides where
it looks or when looking is enough.

Consequence: navigation's collision and edge checks are only as good as a map
whose error and coverage are undefined. A gate that opens, a car that parks, or a
region seen once from a bad angle becomes either a permanent no-go or an
unjustified clearance, and the same physical site re-observed on a return visit
has no defined relationship to the earlier map.

Where it should live: `docs/policy/estimation.md` or a dedicated
`docs/policy/mapping.md`, with a typed query contract used by navigation and
cleaning, and a persistence decision in `docs/policy/ADR.md`.

Recommendation: specify the map as a layered typed structure (occupancy,
traversability, semantic regions, object instances) with an explicit unknown
state, a documented query API returning value plus uncertainty plus age, an
update/invalidate/retire lifecycle, and a stated active-perception policy for
resolving unknown space.

---

### AUTO-6 · Nobody plans; the only route check refuses and cannot replan

Severity: critical

What the architecture must decide: what planning layers exist, what each one
optimises, over what horizon, with which constraints, and what triggers a replan.

What exists today: `policy/architecture.md` says a spatial goal is passed to "a
planner [that] produces the path" — but the only planner in the repository is
`VerticalPassPlanner`, the pane sweep; no component plans a chassis route.
Navigation accepts a caller-supplied `Trajectory2D`: a piecewise-linear 2D
polyline with no time parameterization, no curvature, and no velocity profile,
checked only geometrically against polygons, with a configured `0.2 m/s` maximum
linear velocity. Window order is a static cost ordering (priority, travel cost,
mast cost, id) over the open pane set, where travel cost is a scalar with no
route-feasibility feedback. Navigation ADR 02 decides that a refused trajectory
"does not search for an alternative route, a recovery pose, or a way back", and
the feature's out-of-scope list excludes global positioning and anything about
obstacle response beyond the check.

What is missing: the planning architecture itself — global job/route planning
versus local motion, cost function and weights, horizon, kinematic and dynamic
feasibility for a skid-steer base, time-parameterized trajectories, a local
obstacle-avoidance loop, coupling between window order and route existence,
resource-aware sequencing (water, battery, charging are "allocated" in prose
only), and replanning triggers, bounds, and success criteria. "Bounded internal
recovery is part of the attempt" is asserted, but the only implemented policy for
a blocked route is to stop and wait for a person, which makes the attempt fail.

Consequence: `AUT-008` ("avoids obstacles") is satisfied only by refusing to
move. A single parked car, bin, or closed gate ends the job; a route that becomes
invalid after a map update has no repair; and the P2 90% bar is unreachable
because the mixed suite includes route-blocking complications.

Where it should live: a new `docs/policy/planning.md` plus a reconciliation of
navigation ADR 02, which should be restated as "never plan toward or across the
job site edge" rather than "never plan again".

Recommendation: define a two-layer planner (job/route planning over the map, and
a short-horizon local planner producing a time-parameterized, feasible trajectory
with a stopping-distance bound), register it as a `DETERMINISTIC` policy-
proposal producer, and enumerate the replan triggers with a recovery budget per
trigger.

---

### AUTO-7 · The controller architecture stops at actuator bounds

Severity: high

What the architecture must decide: the control law for each axis, its feedback
source, its tracking error and settling tolerance, the force/compliance loop, the
stabilization sequence, and the braking model.

What exists today: the runtime forwards `DriveVelocityCommand`,
`MastPositionCommand`, `MastVelocityCommand`, and `WaterSetCommand`, each with
value bounds and a `0.5 s` freshness rule. Cleaning reads `MastTargetPose` and
derives "every intermediate pose" from a pane point and the target. Stability
bounds the pose. `hardware/mechanism.md` says compliance is mandatory and passive,
brush force is unknown, no single sensor observes the head's true pose, and mast
bending is elastic and load-dependent (`ARM-013`). The drive-hold condition is a
boolean. Policy ADR's open question — whether the fast predictor emits a bounded
motion or per-wheel velocities — is still open, so even the action interface is
undecided.

What is missing: no closed-loop specification for chassis velocity/heading
tracking, mast yaw/elevation/extension coordination, or contact force; no
compensation for the known elastic bending and compliance; no outrigger
deployment/leveling sequence or re-leveling rule; no braking or stopping-distance
model (which the `0.3 m` navigation buffer depends on); no definition of
"stationary" or "drive hold" beyond a zero-speed boolean and an unqualified hold
flag; no tracking-error budget, although pane coverage is accounted from
commanded swaths.

Consequence: pane coverage and contact are claimed from a plan, not from the
executed motion, so coverage can be reported for a brush that never touched the
glass. Alignment tolerances cannot be allocated between perception, base
positioning, mast deflection, and compliance, and the safety buffer has no
physical basis.

Where it should live: a new `docs/policy/control.md` (or a runtime feature
`motion-control`) for the chassis and mast controllers, with the force/
compliance loop in `docs/policy/features/cleaning/` and the support sequence in
`docs/runtime/features/stability/`.

Recommendation: specify per-axis controllers with sample rate, feedback signal,
tolerance, saturation, and anti-windup; a contact-force controller using the
chosen force-sensing channel; a modeled deflection feedforward; a measured
braking distance that feeds the navigation buffer; and the outrigger
deploy/load-verify/re-level sequence with its failure path.

---

### AUTO-8 · Alignment is a one-line requirement with no servoing contract

Severity: high

What the architecture must decide: how the cleaning head is brought onto a pane,
which feedback signal closes the loop, at what rate, to what tolerance, and how
the attempt fails when it does not converge.

What exists today: `AUT-004` says the robot aligns "using camera, depth, force,
estimated map, or fiducial feedback as available". `ARM-010` says the robot finds
pane edges. `PaneTarget` carries pane-local geometry, a start pose, and a
retracted pose as joint coordinates; the planner derives intermediate poses. The
coordinate chain from pane-local to site to robot to mast is never written down,
and nothing converts a detected pane placement into a mast target.

What is missing: the choice of alignment feedback, the error signal, the loop
rate, the convergence criterion, the tolerance, the abort condition, the
occlusion/re-observation behaviour, and the handoff between the slow/fast
predictor and the mounted executor. The reach/collision margin check is said to
use the detection uncertainty, but the alignment tolerance is orders of magnitude
tighter than a plausible detection uncertainty, and that gap is never analysed.

Consequence: the highest-risk physical act — placing a brush on glass up to
`6.5 m` away — is left to an implementation detail. Either the executor aligns
open-loop from a nominal geometry (which the physical world will not match), or
it needs a servoing loop that no document specifies, and its failure modes
(approach into the wall, contact before alignment, alignment drift during the
pass) are not in the fault taxonomy.

Where it should live: `docs/policy/features/cleaning/` (alignment phase contract)
with the perception input contract in `docs/policy/perception.md`.

Recommendation: define alignment as a named phase with a selected primary and
fallback feedback, an error metric and tolerance in metres and radians, a servo
rate and timeout, a convergence/abort/fault decision table, and the pane-local →
robot → mast transform chain including calibration revisions.

---

### AUTO-9 · "Confidence" is an uncalibrated scalar that gates every safety rule

Severity: high

What the architecture must decide: how uncertainty is represented, how it is
estimated and validated, how it composes across fields, and how a numeric
threshold maps to a physical margin.

What exists today: every estimator "names the uncertainty", and the only typed
forms are a ratio in `[0,1]` for localization and semantic geometry, with fixed
floors of `0.8` and a `0.5 s` maximum age. The map is judged on "query accuracy,
uncertainty calibration", and a detection's declared uncertainty must be "inside
the margin a collision or reach check needs", but no uncertainty type, no
calibration procedure, and no margin arithmetic exist. The runtime checks
"required confidence and uncertainty bounds" with no defined fields.

What is missing: a representation (scalar confidence, interval, covariance,
quantile), a calibration method and its test (reliability diagrams, coverage
tests), composition rules (how a detection confidence, a geometry confidence, and
a localization confidence combine into an authorization margin), the distinction
between "unknown" and "known to be bad", and the derivation of each threshold
from a physical error bound. There is also no distinction between a model's
self-reported confidence and a measured error bound — the same word covers both.

Consequence: safety refusals are tuned constants. A model that is confidently
wrong passes every gate, a well-calibrated model with a conservative score is
refused, and no two origins can be compared on uncertainty because they do not
report the same quantity. `AUT-010` (zero critical safety failures) rests on a
number that has no measurement behind it.

Where it should live: `docs/policy/estimation.md` (uncertainty contract) with
thresholds and margins in `docs/policy/features/navigation/` and
`docs/runtime/features/stability/`.

Recommendation: define one uncertainty type with units and a stated confidence
level, require an empirical calibration test per estimator as part of its
capability result, make margins a function of the uncertainty rather than a
constant, and forbid a gate on a bare probability that has not been calibrated.

---

### AUTO-10 · The supervision boundary, escalation, handback, and intent are undefined

Severity: high

What the architecture must decide: what the robot may decide alone, what forces
an ask, who may answer, how control is handed over and returned, and how a human
instruction is represented.

What exists today: `CommandAuthority` is `LOCAL`, `REMOTE`, `AUTONOMY`; local
precedence is defined, remote must be enabled from the local panel, and nothing
describes how `AUTONOMY` is enabled, suspended, or restored. The failure ordering
can end in "request for a remote supervisor", with no rule for what qualifies.
`REM-003` lets a supervisor approve or reject a policy proposal, while the
acceptance text says an exception approval or intervention that changes the
outcome makes the attempt an autonomous failure. `policy/architecture.md` says
the slow path "interprets an instruction or job note", and the prediction request
carries an "instruction revision", but no instruction model, source, or
persistence exists, and the policy observation has no instruction field.

What is missing: an escalation taxonomy (condition → must ask / may decide /
must stop), the notion of a *classified exception* the supervisor may approve,
the handback protocol (state transfer, revalidation, what autonomy re-reads, what
must be rebuilt), recording of who held authority across a handover (the
per-command label is not a session record), and a typed representation of the
preregistered mission instruction and its conflicts with the job specification.

Consequence: the central product claim — passive supervision with no routine
confirmation — has no testable boundary. Every anomaly either stops silently
(failed attempt) or requires an intervention that invalidates the attempt, and a
field technician who takes over has no defined path back to autonomy except
ending the job.

Where it should live: a new `docs/runtime/supervision.md` (authority state
machine, escalation rules, handback) with the instruction model in
`docs/policy/architecture.md` and the accounting effect in
`docs/evaluation/`.

Recommendation: publish the authority state machine with explicit transitions and
owners, a condition→escalation table with reason codes, a typed mission
instruction in the policy observation, and a stated rule for which approvals are
"preregistered" (do not fail the attempt) versus interventions (do).

---

### AUTO-11 · Symptoms are enumerated; causes, diagnosis, and belief revision are not

Severity: high

What the architecture must decide: how a symptom is attributed to a cause, what
evidence is required, how long a condition must persist, and how the belief is
revised when the cause is ambiguous.

What exists today: the failure ordering lists conditions (unexpected contact,
excessive force, contact loss, scene change, stale input, prediction timeout) and
the response. Perception lists estimators that each report one field. Only two
conditions have a stated confirmation duration (mast deflection over `0.25`
simulated seconds, outrigger latch over `0.25 s`); the wind response is described
as "staged and hysteretic" with no durations, and everything else is immediate.
The policy "invalidates the conclusions that the result contradicts" but the
dependency relation between a field and a conclusion is not defined anywhere.

What is missing: a cause model. Contact loss can come from wind, an obstacle, mast
bending, base slip, water, or a dirty lens, and the correct response differs for
each. There is no hypothesis set, no discriminating observation, no evidence
threshold, no confidence in the diagnosis, and no rule for choosing between
"retry", "re-observe", "replan", "skip", and "ask" when two causes remain
plausible. Estimator self-monitoring is also absent: a detector cannot report
that it is unreliable except through its scalar confidence.

Consequence: recovery is guesswork, and the recovery budget is spent on the wrong
action. A wind gust is handled as an obstruction, an obstruction as a contact
fault, or a dirty lens as a lost pane — each producing a different, and
sometimes unsafe, motion. Because the invalidation graph is informal, a
corrected field does not reliably retire the decisions derived from it.

Where it should live: `docs/policy/estimation.md` (diagnosis and belief revision)
with the response table in `docs/policy/architecture.md` and the fault codes in
`docs/runtime/`.

Recommendation: define an anomaly record with symptom, candidate causes,
discriminating evidence, confirmation window, chosen response, and outcome;
specify the field→conclusion dependency graph explicitly; and add a
per-estimator health/consistency signal that can veto its own output.

---

### AUTO-12 · Compute, latency, and connectivity have no architecture

Severity: high

What the architecture must decide: which stage of the autonomy stack runs where,
what each stage's latency and bandwidth budget is, how the system degrades under
load or lost connectivity, and how stale an observation may be when it is applied
to a moving robot.

What exists today: hardware assumes a Raspberry Pi-class computer with "heavy
inference ... not assumed" and an accelerator "only after the video and control
path is proven". The policy architecture's fast responsibility is a `400` to
`700 ms` call, possibly cloud-hosted, answering in `50`-step / about `1 s`
chunks, with real-time chunking; the simulation paces to the chunk, producing a
`1.4` to `2.5×` wall-clock ceiling; on a robot a late call "produces a bounded
hold or stop". Wall-clock latency is explicitly "never injected into simulation
time".

What is missing: a per-stage deployment map and budget (capture, preprocess,
encode, transport, inference, authorization, actuation), the connectivity
requirement per capability, the local fallback tier when the fast predictor is
unreachable (the only stated behaviour is no motion and no water), bandwidth for
four camera streams plus depth, model hosting and warm-up, real-time scheduling
on a Pi while streaming, and — most importantly — observation-age compensation: a
policy decision produced from a frame `0.5 s` old is applied to a robot that has
moved, and nothing predicts the state forward to the application instant.

Consequence: latency is treated as a performance figure rather than an
architectural constraint. A residential job site with marginal cellular service
stops on every uplink blip, the `1.4–2.5×` wall-clock factor makes the
qualification run expensive, and the safety envelope is applied to a state that
is already stale by an unmodelled amount. Chunked execution hides this in
simulation and exposes it on hardware.

Where it should live: a new `docs/runtime/deployment.md` (or a section of
`docs/infrastructure/compute.md` scoped to the robot) plus a latency/allocation
contract in `docs/policy/architecture.md`.

Recommendation: publish the stage→host table with budgets and a measured p95 per
stage, define the degradation ladder per capability (full autonomy → fixed-rule
local policy → hold → stop), and make the state estimator responsible for
propagating the pose to the authorization instant so freshness is a bound on
error, not just on age.

---

### AUTO-13 · Degraded operation and recovery have modes but no behaviour

Severity: high

What the architecture must decide: what the robot does when it is stuck, lost,
tipped, unable to retract, unable to reach support load, or cut off from its
supervisor, and which of those it may resolve alone.

What exists today: `CONTROLLED_RECOVERY` is a physical mode with no defined
motion, `ENV-003` requires a "no-turnaround recovery contract" for exception
scenes, navigation ADR 02 forbids a recovery route, `mechanism.md` says automatic
retraction "needs its own validated trajectory and enough surviving measurement"
without defining either, `perception.md` names relocalization after a lost view
as part of the localization responsibility with no procedure, and self-righting
appears only as a hardware experiment.

What is missing: a degraded-mode table (which capabilities survive which sensor
loss), a stuck/blocked recovery manoeuvre with its own validated envelope, a
lost-localization recovery (search pattern, re-observation, manual escalation),
a retraction-failure procedure, an outrigger-cannot-load procedure, a
connectivity-loss procedure beyond stopping, and the recovery budget's
relationship to the counted attempt.

Consequence: every non-nominal state collapses to "stop and wait for a person",
which is defined as an autonomous failure. The P2 90% bar cannot be met by a
system whose only recovery is human rescue, and the physical product's most
likely field events (a snagged hose, a wedged wheel, a dirty head camera, a
momentary localization loss) have no designed response.

Where it should live: a new `docs/runtime/recovery.md` binding
`CONTROLLED_RECOVERY`, with per-mode envelopes in `docs/hardware/` and the
accounting rule in `docs/evaluation/`.

Recommendation: define each degraded mode with entry conditions, permitted
motion and its envelope, exit conditions, time budget, and escalation; make
recovery a named policy activity with recorded outcomes; and reconcile
navigation ADR 02 so that a bounded retreat inside the validated region is
distinguished from an exit path across the edge.
