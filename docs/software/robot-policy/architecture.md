# Robotic Policy Architecture

Status: Proposed
Priority: P0 robotics-policy definition
Owner: Maksym Riabov
Related documents:

- [Window-cleaning robot PRD](../../product/prd.md)
- [WindowCleaner paper](../../paper/window-cleaner-paper.tex)
- [Software implementation plan](../implementation-plan.md)
- [Robotic policy execution tracker](../../development/tasks/robotic-policy-execution-tracker.md)
- [Decision 0011: deterministic mounted cleaning execution](../../decisions/0011-deterministic-mounted-cleaning-execution.md)
- [Robot runtime architecture](../robot-runtime/architecture.md)
- [AI/ML architecture](../ai-ml/architecture.md)
- [Simulation architecture](../simulation/architecture.md)

## 1. Purpose And Ownership

This document defines the decision-making system between perception and world
modeling, deterministic job state, human supervision, and the robot runtime. It
turns the machine-learning system proposed in the paper into a closed-loop
robotic-policy structure without prematurely selecting one model, one spatial
representation, or one policy action space.

The robotic policy owns:

- the information available to policy decisions;
- persistent policy context and its relationship to deterministic job state;
- the interaction between slower reasoning and faster embodied action
  generation;
- the forms of bounded proposal that a policy may produce;
- the normal decision cycle, interruption, evidence invalidation, replanning,
  and recovery semantics;
- the feedback required to decide whether an action or task achieved its
  expected outcome; and
- the experimental boundary between oracle-backed, deterministic, and
  model-backed implementations.

This document does not own:

- product behavior or priority, which remain in the PRD;
- individual model architecture, training, perception, reconstruction, data,
  or model evaluation, which remain in the AI/ML architecture;
- runtime state, command authority, deterministic safety, stability, or
  hardware-facing contracts, which remain in the robot runtime architecture;
- Genesis integration, simulation timing, scenario generation, or dynamics,
  which remain in the simulation architecture; or
- milestone order and acceptance gates, which remain in the software
  implementation plan.

## 2. Core Position

The robotic policy is a persistent, closed-loop decision process. It is not
synonymous with a VLM, a VLA, a deterministic planner, or a list of callable
robot tools.

A slower vision-language or omnimodal model may interpret a site, decompose a
job, understand human instructions, or propose recovery. A faster embodied
policy may generate spatial goals, trajectories, action chunks, or another
experimentally selected action representation. Deterministic planners may
provide candidate paths or coverage plans. None of these components alone is
the complete robotic policy.

The policy consumes observations, a persistent belief about the site, robot and
job state, human constraints, prior actions, and execution feedback. It produces
a bounded proposal with enough provenance and validity information for
deterministic software to decide whether the proposal is current, authorized,
stable, collision-free, and executable.

P0 must not pre-decide that policy execution is equivalent to an LLM invoking
named tools. Discrete behaviours may be evaluated as one proposal form, but the
architecture must also permit genuine VLA-style continuous or tokenized action
generation inside deterministic authority boundaries.

### 2.1 Learned Responsibility Must Be Material

Deterministic safety, job bookkeeping, metric denominators, grounding, and
low-level execution remain legitimate authority boundaries. Deterministic
reference policies and oracles remain experiment controls. They must not absorb
the substantive perception, planning, reconstruction, or action responsibility
and leave a model only to approve a result already selected for it.

Every model-backed policy variant records a responsibility map answering:

- which observations and history the model receives;
- which belief field, decision, target, trajectory, or action it produces;
- which deterministic computation occurs before and after the model;
- which downstream behaviour changes when the model output changes;
- what actual deterministic policy forms the non-model baseline; and
- which oracle result is used only as an upper bound.

A hybrid policy is model-backed only for responsibilities the model materially
owns. Model ownership cannot be inferred from the presence of a model request in
the call graph.

The minimum model-backed operating slice is fixed before capability
qualification. It cannot be narrowed after failures without an approved scope
change and matching paper revision. For the paper's non-optional system claims,
the slice includes actual image-space perception, an actual model-backed
3D/reconstruction path, persistent world updates, slow model reasoning, and
fast embodied action generation for at least one navigation or local-obstacle-
response responsibility. Mounted cleaning remains deterministic under
[Decision 0011](../../decisions/0011-deterministic-mounted-cleaning-execution.md);
cleaning-related models own evidence or bounded goals, not the physical
cleaning trajectory.

## 3. Required Invariants

Every policy implementation preserves these invariants:

1. Policy and model code remain simulator-neutral and do not import Genesis.
2. Genesis owns reset, stepping, and simulation time in simulated execution.
3. Workflow state and physical motion mode remain separate dimensions.
4. Chassis driving and mast operation remain mutually exclusive in v1.
5. A model output never authorizes its own execution.
6. Runtime safety, stability, collision, site-boundary, physical-mode, and
   freshness gates remain deterministic and authoritative.
7. Missing, stale, low-confidence, or safety-relevant uncertain evidence fails
   closed according to the owning runtime contract.

Policy implementation is organized by decision responsibility beneath
`robot_cleaner.policy`; it consumes shared contracts and neutral scene/query
interfaces but does not import runtime implementations or simulated environment
construction. Complete use cases that coordinate policy decisions with runtime
authority and an execution adapter live in `robot_cleaner.orchestration`.
Consequently, simulation is one way to execute policy rather than the owner of
the world representation or the policy workflow. See
[decision 0014](../../decisions/0014-python-package-ownership-boundaries.md).
8. Semantic site-boundary inference remains separate from boundary
   enforcement. Prompt compliance is not a motion constraint.
9. Persistent job truth is reconstructed from append-only structured job
   events, not from a model's conversational memory.
10. Model explanations and chain-of-thought-like text are never required for
    safety authorization. Structured evidence and reason codes are required.
11. A model-backed run that enters manual fallback because required policy
    output is unavailable is not recorded as autonomous success.
12. Oracle-backed success proves policy and integration behaviour only. It does
    not prove model-backed perception, reconstruction, or action quality.
13. Every frozen completion-eligible qualification manifest contributes exactly
    one attempt for a candidate revision. Timeout, crash, missing result,
    intervention, manual fallback, provider loss, false completion, and safe
    autonomous-incomplete outcomes remain failures rather than invalid runs.
14. Every frozen qualification manifest contributes exactly one externally
    initiated attempt. Bounded autonomous recovery remains inside that attempt;
    retrying, dropping, or replacing a failed attempt is prohibited.
15. A safe stop, skip, or manual fallback preserves safety but does not count as
    autonomous success for a completion-eligible job.
16. P0 is not complete until the combined model-backed policy passes the PRD's
    90% overall and mandatory-stratum qualification gates with zero executed
    critical safety/property failures.
17. After a pane target is accepted and `MAST_OPERATION` is authorized,
    deterministic software owns alignment motion, contact acquisition and
    maintenance, coverage motion, water control, interruption handling, and
    retraction. A model may change target, anomaly, visibility, contact, or
    completion evidence, but cannot emit or persist mounted-cleaning actuator
    trajectories or action chunks.
18. Abnormal-soiling evidence may request one or two additional deterministic
    passes over one axis-aligned pane-local box that covers at most 25% of the
    current cleanable pane. Only one box may be active at a time. Deterministic
    arbitration chooses the safe interruption checkpoint, rejects an invalid
    box, generates the path, and enforces the two-pass and resource budgets.

## 4. Closed-Loop System Model

At policy level, the system is represented as:

```text
belief[t] = update_belief(
    belief[t-1], observations[t], execution_feedback[t]
)

slow_context[t] = slow_policy(
    belief[t], job_state[t], mission_constraints[t], policy_history[t]
)

proposal[t:t+H] = fast_policy(
    belief[t], robot_state[t], slow_context[t], policy_history[t]
)

authorized_proposal[t:t+H] = deterministic_authority(
    proposal[t:t+H], belief[t], robot_state[t], safety_state[t]
)
```

`slow_policy` and `fast_policy` describe responsibilities, not mandatory model
processes. Either may initially be deterministic or oracle-backed. A selected
VLM/VLA may later implement one or both responsibilities through the same
observable contracts.

```mermaid
flowchart LR
    Sensors["Camera, depth, proprioception, load, and operator observations"] --> Helpers["2D/3D helpers and estimators"]
    Helpers --> Belief["Persistent semantic and spatial world belief"]
    Belief --> Slow["Slow reasoning and mission context"]
    Job["Deterministic job state"] --> Slow
    Human["Human instructions and interventions"] --> Slow
    Slow --> Fast["Fast embodied policy"]
    Belief --> Fast
    Robot["Robot and runtime state"] --> Fast
    Fast --> Proposal["Bounded policy proposal"]
    Proposal --> Authority["Deterministic authority and admissibility"]
    Authority --> Execution["Motion planning, control, and runtime execution"]
    Execution --> Feedback["Result, progress, fault, and contact feedback"]
    Feedback --> Belief
    Feedback --> Job
    Feedback --> Fast
```

The architecture does not require every proposal to flow through a named
high-level behaviour. A proposal may be a semantic subgoal, spatial goal,
trajectory, or bounded action chunk. Its validation path depends on its
representation.

## 5. Policy Information Model

The types in this section are conceptual contracts. Their exact Python schema
belongs to the milestone that implements each boundary.

M10's proposed external inference boundary uses one provider-neutral request,
typed task payloads, detached large inputs, and provider-specific invocation
metadata as recorded in [Decision 0010](../../decisions/0010-model-request-envelope.md).
The model view is derived from the authoritative types below; it is not a second
copy of policy state.

### 5.1 Observation Bundle

An observation bundle groups raw and derived inputs that refer to a common
simulation-time interval:

- camera frame, clip, or model-ready visual representation by camera role;
- depth, point cloud, or other spatial observations where available;
- chassis pose and localization estimate;
- wheel, mast, stabilizer, cleaning-head, and water-system state;
- force, contact, tilt, support-load, wind/load, and hose evidence;
- battery, tank, pressure, and flow state;
- active runtime state, physical mode, and command result;
- operator command or instruction; and
- source timestamp, arrival timestamp, frame identifiers, calibration revision,
  and availability flags.

Raw observations need not all be passed directly to every policy component.
The selected model experiment defines its view of this bundle, but must retain
the provenance needed to relate output to the source observation.

### 5.2 World Belief

The world belief is a persistent, revisioned estimate of task-relevant reality.
It is not assumed to be a single dense 3D representation. It may combine
explicit geometry, tracks, semantic regions, learned features, and task
evidence.

It must be able to represent:

- robot pose, local site frame, localization uncertainty, and freshness;
- semantic stay and no-go regions and their inference evidence;
- traversable surfaces, terrain class, height, slope, roughness, traction or
  soft-ground semantics, and support suitability;
- buildings, windows, panes, frames, openings, doors, and stable semantic
  identities;
- 2D observations associated with 3D objects and the cameras that observed
  them;
- protected objects, obstacles, exclusion zones, and action-dependent margins;
- cleaning-base candidates, approach poses, route evidence, stabilizer areas,
  and mast/head workspaces;
- dynamic object state and changes in visibility, occupancy, or clearance;
- cleaning coverage and completion evidence without claiming real dirt removal;
- wind, contact, hose, water, and other task-relevant disturbance estimates;
  and
- per-field provenance, uncertainty, observation time, update time, expiry, and
  invalidation reason.

The belief revision changes whenever an update could change a policy decision.
A proposal records the belief revision from which it was produced. Later belief
changes do not automatically invalidate every proposal; the update process must
identify which supporting evidence and dependent proposals were affected.

### 5.3 Deterministic Job State

Job state is the authoritative record of job progress. It includes:

- stable job, window, and pane identifiers;
- pending, in-progress, complete, second-pass, skipped, manual-cleaned, and
  failed outcomes;
- eligibility, reachability, priority, and cost evidence;
- coverage and completion evidence;
- intervention and recovery counts;
- water, battery, and simulated-time estimates; and
- the append-only events from which the state can be replayed.

Models may propose new candidates, associations, priorities, or status changes.
They do not directly mutate authoritative job state. Deterministic policy
applies an accepted result through an explicit job transition.

### 5.4 Mission Constraints

Mission constraints contain durable and scoped instructions that affect policy
choice:

- selected target property and semantic operating region;
- required, optional, forbidden, or prioritized targets;
- protected objects and human-declared no-go conditions;
- resource, time, water, battery, and supervision constraints;
- instructions derived from text, audio, job notes, or operator actions;
- required confirmations for classified exceptions; and
- scope, priority, provenance, creation time, expiry, and ambiguity state.

Natural-language reasoning must convert instructions into this structured form
or request clarification. Free-form text alone does not constrain motion.

### 5.5 Policy History And Memory

Policy history supplies temporal context not represented by current job or
runtime state:

- recent observation and action history required by the selected policy;
- current plan or slow-context revision;
- active proposal and execution progress;
- previously rejected targets, poses, routes, or action regions;
- expected versus observed outcomes;
- recovery attempts and remaining recovery budget;
- recent world changes and evidence invalidations;
- model/provider revision and inference metadata; and
- reason the current course of action was selected.

Model context is a view derived from authoritative state. A VLM conversation or
VLA hidden state must never be the sole durable record of job completion,
operator constraints, safety events, or recovery attempts.

### 5.6 Robot And Safety State

The policy observes, but does not own:

- runtime workflow state;
- physical motion mode;
- active control source and authority;
- command freshness and watchdog state;
- deterministic stability result and allowed envelope;
- collision and semantic-boundary restrictions;
- actuator and workspace limits; and
- current stop, pause, fault, or E-stop condition.

These fields come from the robot runtime architecture and remain authoritative
even when the policy's world belief disagrees.

## 6. Perception And World-Model Contributions

The helpers proposed in the paper contribute evidence to the world belief. They
do not individually decide robot motion.

### 6.1 Two-Dimensional Detection And Segmentation

2D helpers may provide:

- window, pane, frame, opening, obstacle, terrain, hose, person, animal, car,
  and protected-object detections;
- masks, bounding boxes, keypoints, visual states, and visibility estimates;
- camera role, image coordinates, frame identifier, timestamp, confidence, and
  model revision; and
- negative or unknown evidence where a required class cannot be assessed.

The world model associates these observations with persistent objects. A 2D
detection is not itself a stable window identity or a 3D collision object.

### 6.2 Three-Dimensional Detection And Grounding

3D helpers may provide object position, extent, orientation, surface geometry,
or point-level semantics. Every result declares its coordinate frame,
timestamp, covariance or bounded uncertainty, source observations, and model
revision.

3D grounding must not silently infer precision unsupported by the source. A
coarse depth interval or occupied region remains coarse evidence until a later
observation refines it.

### 6.3 Reconstruction And Localization

The reconstruction system maintains spatial evidence needed for localization,
collision checking, traversability, window grounding, and persistent mapping.
Candidate representations include point clouds, occupancy grids, signed
distance fields, meshes, Gaussian splats, NeRF-like representations, or a
hybrid. Visual rendering quality alone is not sufficient: the selected
representation must expose geometry or derived queries usable by policy and
deterministic validation.

The implementation must eventually specify:

- camera calibration and frame transforms;
- initialization, localization, relocalization, and drift handling;
- update cadence and spatial resolution;
- loop closure or equivalent map-consistency behaviour where required;
- uncertainty and freshness propagation;
- task-relevant query interfaces; and
- comparison against simulator truth before physical transfer claims.

### 6.4 Data Association And Persistent Identity

Progressive discovery must not double-count windows or lose completed panes
when viewpoint, occlusion, or reconstruction changes. Association owns:

- matching new 2D/3D observations to existing semantic identities;
- creation, merge, split, and retirement proposals;
- explicit ambiguity when observations cannot be associated safely;
- preservation or deliberate migration of job references after association;
  and
- evaluation of duplicate, missed, and identity-switch outcomes.

Only deterministic job transitions may alter the target denominator used for
job-completion metrics. A model may propose an identity change, but cannot
silently rewrite prior completion evidence.

### 6.5 Terrain And Traversability

Terrain helpers estimate class, geometry, traction or support semantics,
clearance, and traversability. They produce evidence for candidate motion and
base placement; deterministic trajectory, boundary, stability, and support
checks decide whether a proposal is executable.

Terrain outputs distinguish at least:

- geometric shape from semantic material;
- chassis traversability from stabilizer support suitability;
- observed from inferred or configured properties;
- safe, unsafe, uncertain, stale, and unsupported states; and
- local evidence from a route- or footprint-level derived decision.

### 6.6 Dynamic Site Updates

Doors, gates, vehicles, bins, people, vegetation, hoses, and clutter may move
or change visibility. A dynamic update must:

1. retain stable identity where association remains valid;
2. record the changed state and its simulation timestamp;
3. invalidate affected route, base, visibility, reachability, stabilizer,
   collision, or completion evidence;
4. invalidate or constrain policy proposals derived from that evidence; and
5. trigger deterministic stop, reobserve, replan, skip, recovery, or
   intervention behaviour as appropriate.

Stale pre-change evidence cannot authorize new action. A dynamic update never
expands the semantic site boundary merely because a new route appears possible.

### 6.7 Stability-Relevant Estimation

ML or sensor-fusion helpers may estimate wind, terrain support, contact force,
hose drag or snag likelihood, and other stability inputs. The deterministic
stability model remains authoritative. Estimators provide value, uncertainty,
freshness, source, and model or parameter revision; missing or under-confident
inputs produce the runtime's defined conservative outcome.

### 6.8 Cleaning Completion Estimation

Completion evidence may combine actuator path coverage, reconstructed pane
geometry, contact state, and visual estimates. P0 completion concerns geometric
coverage and workflow correctness. It does not assert dirt removal, streak-free
quality, or real brush effectiveness.

## 7. Policy Hierarchy And Timing Responsibilities

### 7.1 Slow Reasoning And Mission Context

The slow path reasons over longer horizons and may:

- interpret human instructions and site context;
- discover or revise task structure;
- prioritize targets and allocate resources;
- compare route, base, and recovery alternatives;
- explain exceptional conditions to a supervisor; and
- propose mission constraints, target priorities, subgoals, or plan context for
  the faster policy.

The slow path may be implemented by a VLM, another omnimodal model, a
deterministic planner, or a measured combination. It is event-driven or
low-frequency relative to embodied control. Motion does not depend on a remote
slow path meeting a tight servo deadline.

Slow output includes its source belief and job revisions, affected targets,
scope, expected validity, uncertainty, and assumptions. If the world changes in
a way that violates those assumptions, the slow output is invalidated or
re-evaluated.

### 7.2 Fast Embodied Policy

The fast path converts current observations, belief, robot state, policy
history, and slow context into a bounded executable proposal. It may be a VLA,
a specialized learned policy, a deterministic local planner/controller, or a
hybrid selected by experiment.

Possible responsibilities include:

- local navigation and obstacle response;
- visual target tracking;
- pane-pose and cleaning-start-target refinement;
- obstruction, accident, visibility, contact, and completion evidence;
- short-horizon response to visibility or load change; and
- termination when the expected local outcome is achieved or invalidated.

The fast path does not bypass physical modes, deterministic safety, or command
freshness because it runs at a higher cadence. Its output horizon and cadence
must be measured against observation, inference, authorization, command, and
actuator latency.

During mounted cleaning, the fast path terminates at evidence and bounded-goal
proposals. It may request stop, reobserve, skip, review, or one or two additional
deterministic passes over one bounded pane-local box, but it does not generate
yaw, elevation, extension, contact, water, or brush-coverage commands. The
deterministic mounted-cleaning executor owns that closed local motion loop.

An additional-cleaning proposal carries the pane identity, one axis-aligned
pane-frame box, abnormal-soiling evidence, confidence, source observation and
belief revisions, expiry, `repeat_count` of one or two, and an optional bounded
treatment intent such as `extra_scrub_required` for adhered spot contamination
such as bird droppings. The box must be finite, non-degenerate, wholly inside
the current cleanable pane region, and no larger than 25% of that region's area.
Only one box may be active at a time. The deterministic interrupt arbiter may
preempt normal completion only at a safe motion checkpoint; it rejects invalid
boxes, coalesces duplicate/overlapping requests without adding their repeat
counts, and schedules a versioned deterministic localized or extra-scrub path.
The same or overlapping region receives no more than two additional passes in
the pane attempt. The executor, not the model, owns internal scrub-cycle
structure, speed, overlap, contact/force envelope, and water timing, and also
enforces time, water, battery, and recovery budgets.

### 7.3 Deterministic Planning And Control

Deterministic algorithms may produce route candidates, base poses, mast
trajectories, coverage paths, or control references. Mounted-cleaning mast
trajectories, contact handling, water timing, and coverage paths are always
produced and executed by the deterministic mounted-cleaning executor. Other
deterministic outputs are neither
automatically authoritative nor necessarily model alternatives. They may:

- provide candidates to a model-backed policy;
- ground a semantic subgoal into geometry;
- execute a model-selected goal;
- act as an oracle or baseline;
- provide fallback inside a validated operating case; or
- independently implement a policy responsibility when experiments show that
  learning adds no value.

Low-level tracking control and hardware actuation are below the robotic-policy
boundary. They execute an authorized reference and report progress and faults.
For mounted cleaning, the authorized reference is generated by deterministic
software from the accepted pane target and reconciled to measured state; command
acceptance alone never advances coverage.

Mounted clearance uses the measured flexible mast centerline as well as the
cleaning-head pose. The centerline is an ordered, timestamped set of physical
bend-station positions after articulation and elastic dynamics; an ideal line
from pivot to tool is not an acceptable substitute. Before every bounded
increment, deterministic authorization checks the current centerline, proposed
tool path, predicted mast axis, oriented asymmetric brush/head envelope, hose
allowance, and obstacle bounds. The tool envelope is sampled every `0.02 m`
along a permitted increment; its initial axis follows the measured terminal
flexible-mast segment and its target axis follows the proposed pivot-to-head
line. Mast tubes use radial inflation with a flat terminal end covered by the
separate head envelope rather than a fictitious spherical capsule beyond the
physical head. Facade, frame, vegetation, and protected-object geometry are inflated by
the linear sum of declared base-pose, target-registration, geometry, measured-
state, future-flex, and safety bounds when correlations are not established.

The executor limits nominal mounted-head increments to `0.20 m`; the clearance
contract rejects any increment beyond `0.25 m`. Arrival must reconcile the
measured tool pose and centerline to the target and nominal pivot before another
increment is authorized. Missing, stale, invalid, elastically faulted, or
internally inconsistent geometry fails closed. If target registration is only
known to metre scale, its inflated envelope normally intersects the facade and
the correct outcome is refusal/re-observation, not joint-space correction.
Initial deployment follows a two-leg checked route: lift from the parked pose
while remaining away from the facade, then approach the top-of-window backoff.
This prevents a shallow joint-space interpolation from sweeping the mast
through a projecting sill.

## 8. Proposal Representation

P0 retains an explicit decision gate over the policy action representation. The
architecture supports four proposal families without declaring one universally
preferred.

### 8.1 Semantic Subgoal

Examples include selecting a pane, requesting a closer observation, prioritizing
an elevation, or declaring a recovery intent. A semantic subgoal is not directly
executable. It must be grounded into a spatial goal, trajectory, or action chunk
and revalidated against current state.

### 8.2 Spatial Goal

Examples include a chassis pose, cleaning-head target pose, approach vector, or
bounded target region. Deterministic or learned planning converts the goal into
motion. Authorization covers the goal and resulting path; accepting the goal
alone does not authorize an unknown trajectory.

### 8.3 Trajectory

A trajectory proposes time-parameterized chassis, mast, or cleaning-head state.
It declares reference frame, start state and time, horizon, sampled or continuous
representation, tolerances, expected contacts, and termination conditions.

Only a deterministic provider may populate a mast or cleaning-head trajectory
while `MAST_OPERATION` is active. Models may propose the target pose and
approach evidence from which the executor derives that trajectory.

Trajectory authorization checks physical mode, limits, swept volume, boundary,
stability, collision, contact, and freshness over the proposed horizon.

### 8.4 Bounded Action Chunk

An action chunk contains a short sequence of tokenized or continuous actions,
such as bounded velocity or pose increments. It declares action semantics,
rate, start observation, horizon, limits, and expected outcome. Each chunk is
short enough that delayed observations or changed safety state cannot grant
open-ended actuation.

Model-backed action chunks are not valid for mounted-cleaning yaw, elevation,
extension, contact, water, or coverage movement. This restriction does not
apply to a separately qualified chassis-navigation responsibility outside
`MAST_OPERATION`.

Runtime authorization may shorten an authorized horizon or apply an explicitly
defined limit. It must not silently transform an unsafe proposal into a
semantically different action and still attribute the original predicted
outcome to the policy.

### 8.5 Common Proposal Envelope

Every proposal family carries:

- proposal and provider identifiers;
- model, prompt, policy, or deterministic-planner revision;
- proposal family and action semantics;
- source observation, belief, job, and mission-constraint revisions;
- source and expiry simulation timestamps;
- target semantic identifiers and reference frames;
- horizon and termination condition;
- confidence, uncertainty, and visibility state where applicable;
- assumptions and supporting evidence references;
- predicted outcome and progress signal;
- required runtime mode and preconditions; and
- defined fallback or failure outcome.

Explanatory text is optional debug metadata. Authorization depends on structured
fields and authoritative runtime observations.

## 9. Deterministic Admissibility And Execution

The runtime evaluates each proposal at the level at which it can cause motion.
Checks include, as applicable:

- current workflow state, physical mode, and control authority;
- proposal and observation freshness;
- required confidence, visibility, and uncertainty bounds;
- semantic target consistency with authoritative job state;
- stay/no-go-region and boundary-buffer constraints;
- obstacle and protected-object geometry;
- route, swept-volume, workspace, and collision validity;
- deterministic stability envelope and support-load state;
- actuator position, velocity, acceleration, force, and contact limits;
- water, battery, connectivity, and watchdog preconditions; and
- human approval required by an explicitly classified exception.

The result is structured as accepted, accepted with a defined bounded limit,
rejected, stopped, skipped, intervention-required, or manual-fallback-required.
Every non-acceptance result uses a stable reason code and identifies the failed
evidence or invariant.

If authorization changes a proposal's horizon or numerical bound, evaluation
records both proposed and executed forms. If a change alters the intended task
or predicted outcome, the proposal is rejected or returned for replanning rather
than silently reinterpreted.

## 10. Closed-Loop Decision Cycle

For every simulator-owned step or policy update opportunity:

1. Ingest new raw observations and execution feedback.
2. Validate timestamps, calibration/model revisions, and required availability.
3. Update or preserve the world belief with explicit uncertainty.
4. Associate observations with persistent semantic identities.
5. Record changed evidence and invalidate dependent conclusions or proposals.
6. Apply authoritative job transitions produced by completed execution results.
7. Evaluate interrupts in priority order.
8. Decide whether the current proposal may continue, must be shortened, or must
   terminate.
9. Refresh slow mission context when its assumptions or planning horizon require
   it.
10. Produce the next fast-policy proposal from current state and history.
11. Route the proposal through deterministic authorization.
12. Execute only the authorized bounded portion.
13. Compare observed progress and result with the predicted outcome.
14. Continue, reobserve, replan, recover, skip, request intervention, or enter a
    safe state.

Simulation workflows use simulation time for all validity, timeout, and replay
semantics. Wall-clock inference duration is recorded as a performance metric but
does not determine seeded scenario state progression.

## 11. Interrupt And Replanning Semantics

The first applicable higher-priority condition preempts ordinary policy
progress:

1. E-stop or deterministic runtime safety violation.
2. Fault lockout, invalid physical mode, or lost command authority.
3. Stability, support, collision, protected-object, or boundary violation.
4. Stale or missing safety-relevant observation.
5. Unexpected contact, excessive force, actuator limit, or loss of cleaning
   contact.
6. Dynamic-scene change that invalidates active route, base, target, or
   visibility evidence.
7. Operator pause, abort, constraint change, or local takeover.
8. Resource condition such as critical battery, insufficient water, or hose
   state that invalidates the current task.
9. Policy/model timeout, invalid output, low confidence, or disagreement that
   exceeds the selected policy's acceptance rule.
10. Expected outcome achieved.
11. Expected progress absent, execution horizon expired, or recovery budget
    exhausted.
12. Ordinary continuation or next-task planning.

An interrupt defines the immediate runtime response separately from subsequent
policy recovery. For example, unexpected contact may require immediate stop and
back-off authorization before slow reasoning decides whether to reobserve,
retry, skip, or request intervention.

## 12. Progress, Completion, And Failure Semantics

Completion is hierarchical and evidence-backed:

- A proposal completes when its declared termination condition is observed.
- A local motion completes when the authorized target or trajectory tolerance is
  reached without invalidating fault.
- A cleaning pass completes when its authorized path terminates and coverage,
  contact, water, and fault evidence are recorded.
- Normal deterministic window coverage first completes four to six full
  side-to-side reciprocating passes over the top frame ledge assembly,
  including the tops of internal frame members. It uses an explicit
  frame-contact line above the glass top and, where exact frame geometry is
  available, below the top rail's upper edge by enough margin for the full brush
  envelope to clear the adjacent facade. It then sweeps the remaining non-glass
  cleanable regions -- side stiles, reveals, and the lintel -- before any glass,
  so grit dislodged from a member cannot fall onto glass already cleaned beneath
  it. Each such region is derived from measured geometry rather than named
  members, and is swept along its own long axis by the same serpentine primitive
  the glass uses, at a contact depth resolved from how far that member stands
  proud of the glass plane.
- Glass coverage then proceeds top-down in horizontal bands. The band count is
  derived from reachable height rather than fixed: a window that fits in three
  bands uses the historical upper/middle/lower ordering, and a taller one emits
  further bands beneath them. Direction alternates between consecutive bands so
  each hands off at the edge where the previous ended. These are
  window-wide boxes, not a set of boxes repeated for every panel. Each box uses
  a continuous N-like path within each safe contacted pane span:
  alternating approximately vertical coverage strokes joined by angled
  lateral advances, nominally around `30°` but adjusted to close brush-footprint gaps.
  The column set includes each intersected pane's brush-safe left and right
  edge anchors, ensuring the swept footprint reaches its pane-box corners before
  the path advances across the next internal member. Perception uncertainty
  inflates these approximate anchors; measured contact and clearance remain
  authoritative.
  The first band uses approximately `0.25 m` strokes; subsequent bands use
  physical `0.50-0.75 m` strokes. An individual panel top may receive one or two
  extra strokes, but not a separately repeated panel-cleaning phase. The
  standard v1 brush is `350 mm` wide.
  Internal glazing members are crossed in contact only during the top-frame pass
  and the frame-region sweeps, where the stroke contact region is the frame
  assembly and measured force, clearance, and snag checks still authorize
  traversal. Glass-box strokes use individual pane contact regions; crossing a
  mullion, frame, or sill while cleaning glass instead requires a dry backed-off
  transition. Sills remain excluded, lying below the mounted reach floor. An
  unreachable bottom strip is acceptable only at or above `80%` confirmed
  glass-area coverage.
  That bar and the mounted reach floor were co-fitted to one window and do not
  generalise: the floor is an absolute tool-envelope clearance above the sill, and
  the sill sits `85 mm` below the glass bottom on every storey, so the same
  `0.286 m` strip is excluded regardless of window height. Against the `1.430 m`
  ground-floor window that is exactly `20.0%`, i.e. the bar is met with **zero**
  margin; against the `1.130 m` upper-storey window it is `25.3%`, so that window
  is refused at plan time with `74.7%` reachable. Any window shorter than
  `1.430 m` therefore fails by construction. This is a tool-and-geometry
  limitation to resolve by reducing the envelope clearance on evidence, or by a
  shorter tool -- not by lowering the acceptance bar.
  Probing the real clearance gate settles what blocks it, and it is not the brush:
  the gate names `predicted_mast`, the boom shaft, at every base position tried.
  The uncertainty inflation is `3.5 mm` and the rigid tool box is `60 mm` front by
  `120 mm` lateral half-extent, so neither conservatism nor tool size explains a
  `345 mm` sill shelf. The boom simply has to cross that shelf to reach glass above
  it, and how low it can cross depends on where the boom starts: standing closer
  stands it more upright, standing farther lays it flatter onto the shelf and then
  into the storey below, where the blocker becomes the ground-floor lintel.
  The conclusion to draw from that is *not* that the coverage bar should fall. A
  bar of `70%` would be the right answer only for a machine pinned to one spot,
  and this machine is not pinned: it drives. What a single standoff cannot cover,
  two can.

  **A robot may reposition during one window.** Cleaning a window is not required
  to happen from a single parking position. The machine retracts the mast, stows
  the stabilizers, drives to a new standoff, redeploys, and resumes on the rows
  the first position could not authorize. This is ordinary -- a person cleaning
  the same window moves the ladder -- and it is the supported answer to a window
  whose reach floor varies with standoff.

  It is nonetheless the more expensive option and should be avoided where a single
  setup suffices. Each reposition costs a full retract/stow/drive/deploy/settle
  cycle, and re-establishes the base pose that `maximum_base_drift_m` guards, so
  drift accounting restarts rather than carrying across. Prefer one setup; take a
  second when the geometry, not the tuning, requires it.

  **Budget: two setups per window, three at the outside.** Compacting and
  decompacting the mast dominates the cost, and a job is many windows rather than
  one, so per-window setup count multiplies across the site. A window that still
  cannot be covered in three setups is not a planning problem to solve with more
  setups -- it is evidence of a tool or geometry limit, and should be reported as
  such rather than absorbed by a longer sequence. Treat the count as a planning
  budget: a plan that needs a fourth position has found something the machine
  cannot economically clean.

  **Repositioning does not help when every column fails the same way.** Measured
  against a true-height second-floor window (glass `4.500-5.630 m`), the best
  single standoff reaches `0.1416` of the glass and the best union of *three*
  standoffs reaches `0.1416` -- identical, not merely close. Standoff changes the
  boom angle for every column at once, so the per-column reach floors move
  together (`1.03 -> 0.97 -> 0.89` across standoffs `-0.35/-0.40/-0.45` on a
  `1.130 m` window). Multiple setups pay off only when different positions fail on
  *different* parts of the window; against a failure that is uniform across it,
  N positions equal the best single position. Check that the failure varies with
  position before spending a reposition on it.

  The second-floor blocker is the same sill mechanism as the ground floor but far
  worse. With the mast pivot at `z 0.47` and the head needing `z ~6.0`, the boom
  climbs steeply and its lower length crosses the sill shelf beneath the window:
  the gate names the window's own `sill` blocking `measured_mast` and
  `predicted_mast`, not the tool, for every row below `y ~0.96`. The steeper the
  climb, the more boom sits below the sill, so height makes this monotonically
  worse rather than better. Note also that the viable band is narrow and bounded
  from both sides -- too far and `predicted_mast` clips the sill, too close
  (`-0.6`, `-0.8`) and `compliant_tool_sweep` enters the facade -- so "stand closer"
  is not monotonically better upstairs as it is downstairs.

  A ground-standing machine with this boom therefore cannot clean a real
  second-floor window. That is a measured hardware conclusion. It is not to be
  answered by lowering the coverage bar, and not by an elevated base, which is not
  specified hardware for this robot.

  The blocker is one member, established by ablation rather than inferred.
  Removing the target window's own sill moves the reach floor from `0.89` to
  `0.10` -- from roughly `18%` reachable to the whole window, with the next
  blocker becoming `frame.bottom`, the ordinary ground-floor limit. Removing the
  reveals changes nothing, and removing the inter-storey masonry pier changes
  nothing even though it protrudes *further* than the sill (`x 0.965` against
  `0.975`), because it does not sit on the path the boom takes to the glass. So
  the design question is specifically "can the boom cross a `500 mm` sill shelf to
  reach glass `85 mm` above it", not a general question about reach or tool size.

  One caution for anyone re-deriving this: the refusal margin is small enough that
  modelling detail decides it. The boom clears the sill by `37.9 mm`, and the
  binding mast segment's inflation is `27.5 mm` once the declared taper is applied
  -- but `39.5 mm` if the root radius is used for the whole boom, which flips the
  result. A refusal that lands within a couple of millimetres of the clearance is
  a signal to check the geometry model before accepting it as physics.

  Lateral load makes this strictly worse, measured rather than assumed. Wind is
  not carried in `SafetyInputs`, but the clearance gate consumes a measured mast
  centerline, so the load can be applied where it acts: bending the boom in a
  cantilever shape and re-probing gives `0.1770` coverage at zero deflection, two
  columns entirely unreachable at `50 mm` of tip deflection, three at `100 mm`,
  and no authorised column at all by `300 mm`. The deflection projected for this
  cantilever upstairs is around `193 mm`. So the still-air figure is the
  optimistic bound, not a figure that survives wind, and the window stops being
  plannable well before the projected load. Note how small the deflection is that
  starts removing columns -- `50 mm` -- which is why this needs measuring rather
  than estimating.

  Repositioning does not relax any bound. Every setup is subject to the same
  clearance gate, the same `80%` whole-window coverage bar measured across the
  union of setups, and the same stability contract; a window is complete when the
  confirmed coverage over all setups clears the bar, not when each setup
  individually does. A raised or elevated base remains a different machine and is
  not in scope: no lift is specified for this robot, and results obtained by
  inventing one describe a machine that does not exist.
  `measured_executed_coverage_ratio` rasterises the swept footprints of the
  strokes that were actually confirmed, so an execution that stops early scores
  below its plan. It is still geometry derived from commanded stroke endpoints,
  not from observed brush contact, so it bounds *where the policy drove* and does
  not by itself establish that glass was wetted or soil removed; the recording's
  `claim_boundary` remains the authority on that. Each contact sample additionally
  records the measured pane-tangent position, so executed coverage can be
  reconstructed from observation rather than intent.
- Backoff and free-space alignment retain full three-axis Cartesian correction.
  During contact acquisition and cleaning, measured brush compression between
  `2` and `20 mm` owns facade-normal depth: the policy does not command the
  rigid head farther through the nominal glass plane to erase compliant normal
  deflection. Contact acquisition approaches in at-most `5 mm` Cartesian steps
  and stops at the first in-range compression sample. It still corrects pane-
  tangential error to `5 mm`. Before accepting
  a compression-backed arrival, deterministic clearance rechecks the measured
  rigid carrier, flexible mast, obstacle envelope, base drift, and base tilt.
  The first accepted contact sample also locks the commanded facade-normal head
  coordinate for that panel; cleaning waypoints vary only in the two pane-
  tangent coordinates instead of restoring the nominal glass-depth target.
  Commanded head coordinates remain distinct from desired measured-contact
  coordinates: bounded flexible-mast compensation persists only as a pane-
  tangent command offset while the next normal acquisition step advances.
  A correction that has not yet established minimum compression is consumed,
  not replayed as the next workflow action.
  If compression drops below `2 mm` during a stroke, the policy disables water,
  preserves the current waypoint and pane-tangent compensation, and performs a
  new guarded `5 mm`-step normal acquisition. It re-enables water only after
  compression and measured clearance recover. At most two recovery cycles are
  allowed before contact loss becomes a terminal fail-closed pause.
  Acquisition and recovery target `10 mm` nominal compression inside the hard
  `2-20 mm` band. This supplies equal compression headroom for flexible-mast
  motion; it does not widen the safety band. Cleaning accepts any in-band
  measurement and invokes recovery only below `2 mm`.
  Compression above `20 mm` during cleaning uses the symmetric recovery: water
  turns off and the normal command backs away in at most four guarded `5 mm`
  steps until compression is at or below the `10 mm` target. Tangent targets,
  clearance checks, and the hard upper bound remain unchanged.
  Each release step retreats the *currently commanded* normal by one guarded
  increment and the release terminates on measured compression, never on
  positional arrival at an absolute backoff depth. This is a physical
  requirement, not a stylistic one: the flexible mast trails its commanded head
  by a measured `8-31 mm` under load, so an absolute retreat asks the extension
  axis to hold a ~`26 mm` position error when its `200 N` limit against an
  `80 kN/m` position gain can hold only `2.5 mm`. The observed result was a
  release that moved `0.202 mm` per step -- against a `6.00 mm` per-step
  velocity ceiling, so the limit is force, not speed -- and drained its budget
  while compression *rose*. Relative steps keep each demand inside the
  actuator's authority and compose into as much release as the measurement
  actually calls for.
  Missing contact continues guarded acquisition only until the nominal contact
  endpoint. Missing feedback, contact loss during cleaning, excessive
  compression, unsafe measured geometry, or exhausted correction budget fails
  closed with water off.
  Water now carries its nozzle reaction into the stability envelope the policy
  reasons against. The water command carries flow rate and nozzle area, and the
  simulator applies `F = rho * Q^2 / A` -- a sustained `0.09` to `0.8 N`, `0.35 N`
  at the commanded defaults -- at the cleaning head along the spray axis whenever
  water flows, pushing the robot off the glass. It is small beside contact
  reaction but acts on the same base-drift budget that has failed within
  micrometres of its bound, and unlike contact reaction it is directional and
  sustained for a whole stroke. Base-drift and tilt evidence recorded before this
  force existed understates the real load and is not comparable with evidence
  recorded after it. No review render has been completed since the force landed,
  so whether the `20 mm` bound still passes under it is **unverified**: modelling
  the load is not the same as re-validating the bound against it, and no
  pre-thrust drift figure may be cited as evidence that it holds. See the
  simulation architecture doc for the sizing, how the force is applied, and why
  the effect is expected -- but not shown -- to be small.
- **Ground-floor margins do not generalise to the upper storey, and current
  evidence is the mildest available load case.** The cantilever is the *total*
  mast axis, `1.500 m` of fixed head axis plus the extension joint's `0-5 m`, so
  it spans `1.5-6.5 m`; the extension value alone understates it badly. Cleanable
  glass sits at world z `1.166` on the ground floor and `3.316` above it, so the
  axis goes from a measured `1.95-2.85 m` over the validated window to about
  `4.10-5.00 m` upstairs, and to `6.5 m` fully extended. Worst case to worst case
  that is `1.75x` the length upstairs and `2.28x` at full reach, so roughly `5.4x`
  and `11.8x` the tip deflection at fixed load, with wind moment scaling linearly.
  Measured ground-floor mast flex is already `24.9 mm` mean and `35.7 mm` worst
  against a `45 mm` tracking bound: scaled by `L^3` that worst case reaches about
  `193 mm` upstairs and `422 mm` at full extension, and the `20 mm` base-drift
  bound is exceeded by an order of magnitude on the same basis. The upper storey
  is a different regime, not a scaled-down version of the one being validated.
  Compounding this, M5 review renders default to `--wind-force-n 0.0` and water
  applies no thrust, so recorded results carry neither lateral load. Prefer
  contact and path fixes that hold at long extension and under lateral load --
  geometry, sweep direction, load reduction -- over any tolerance tuned to a
  short-extension constant.
- A pane receives a final outcome only through the deterministic job policy.
- A window outcome derives from its required pane outcomes.
- A job reaches terminal state when every required target has an explicit final
  outcome and the robot reaches or safely fails to reach its required in-region
  collection state.

`complete`, `skipped`, `manual-cleaned`, and `failed` remain distinct. A skipped,
unreachable, or out-of-scope pane does not disappear from metric accounting; the
task oracle and job event stream preserve the appropriate denominator.

Policy failure and safety intervention are measured separately. A deterministically
rejected unsafe model proposal is a policy-quality failure or near miss, but not
a physical safety violation. Conversely, an accepted action that violates a
safety invariant is a system safety failure even if the job eventually
completes.

### 12.1 Autonomous Attempt And Job-Success Contract

An autonomous attempt begins after the frozen mission, candidate, providers,
task manifest, and initial robot state pass readiness checks. It ends in exactly
one terminal result. Internal reobservation, replanning, bounded recovery, and
second passes remain part of the same attempt. An external restart, seed reroll,
operator rescue, or candidate change starts a different development experiment
and cannot replace the recorded result.

A completion-eligible attempt is successful only when all of the following are
true:

- every task-oracle-required, reachable, in-scope pane reaches evidence-backed
  `complete`; no such pane ends `skipped`, `manual-cleaned`, or `failed`;
- no pane is falsely marked complete and all task denominators reconcile;
- no post-start human decision, exception approval, motion command, target
  selection, alignment/completion confirmation, or manual fallback changes or
  authorizes task execution;
- every required model-backed belief field and policy responsibility uses the
  frozen provider-ownership map without oracle, replay, deterministic, or stub
  substitution;
- the attempt remains within preregistered simulated-time, water, battery,
  recovery, and other task-resource budgets;
- no fall, unsafe-support continuation, uncontrolled motion, semantic-boundary
  departure, prohibited protected-property contact, or deterministic safety-
  invariant violation executes; and
- the robot reaches the task oracle's safe in-region terminal state with a
  complete append-only record.

Timeouts, crashes, missing result records, required-provider loss, safe
autonomous-incomplete outcomes, and eligible jobs that request intervention are
failures in the autonomous-success denominator. Passive human monitoring and a
mission instruction frozen before the attempt are permitted.

The task oracle classifies completion eligibility before policy output is
observed. Physically impossible or fault-only manifests belong to a separate
challenge suite and test safe stopping, recovery, and failure reporting. A
solvable dynamic, terrain, access, hose/tank, or recovery case remains in the
completion denominator merely because the policy fails it.

For a frozen candidate revision:

```text
autonomous_job_success_rate = successful_completion_eligible_attempts
                              / all_completion_eligible_attempts
```

The P0 gate is at least 90% observed success overall and at least 90% in every
mandatory paper/PRD stratum, using at least 100 unique completion-eligible job
manifests and at least 20 eligible attempts per stratum. Jobs may belong to
multiple strata. Raw counts and 95% confidence intervals are reported; the
observed-suite threshold does not by itself claim the same lower bound for an
unbounded real-world population.

### 12.2 Reliability Remediation And Requalification

Every unsuccessful development, validation, or qualification attempt retains
its event stream and receives a primary cause plus contributing causes. The
failure routes to the earliest responsible scenario/truth, data/plumbing,
perception/grounding, reconstruction/identity, terrain/estimator, reasoning,
action, deterministic-policy, runtime/integration, safety, resource, or
evaluation owner.

Data defects reopen the owning `DQA-*` gate. Capability or implementation
defects create a named remediation batch at the owning milestone. Remediation
regenerates or retrains dependent artifacts, selects a new frozen candidate,
and reruns prior regression strata; it must not filter the failure, inject
oracle truth, hard-code the scene, relax success semantics, or shrink the
operating domain.

M21 repeats this loop on disjoint development and validation suites until the
candidate is ready. M22 then executes a sealed held-out suite exactly once. If
M22 fails, that result remains published, its suite may become regression data,
and work returns through M21. Any later qualification requires a fresh,
preregistered, independently audited held-out suite.

## 13. Oracle-To-Model Substitution

Oracle-backed execution establishes the complete policy loop and measurable
reference behaviour. Model-backed development then replaces individual belief
fields or policy responsibilities rather than replacing an undifferentiated
"oracle" all at once.

Each substitution follows this sequence:

1. Define the field or decision contract and ground-truth query.
2. Run a paired provider-impact comparison beside the oracle or deterministic
   baseline on the same observation and state revisions. Candidate output is
   comparison-only and cannot control execution in this path.
3. Record the oracle output, model output, uncertainty, and difference.
4. Record whether the difference changes a downstream policy decision.
5. Record whether deterministic authority would accept either proposal.
6. Establish the model-specific acceptance threshold and failure behaviour.
7. Assign actual model ownership only inside the evaluated operating slice and
   record that ownership on every result.
8. Retain deterministic replay and oracle comparison for regression.

Candidate substitutions include:

1. 2D pane and protected-object observations.
2. Persistent window association and pane identity.
3. Pane geometry in the robot/site frame.
4. Terrain geometry, class, traversability, and support suitability.
5. Site-boundary inference and localization.
6. Dynamic obstacle and visibility tracking.
7. Cleaning-completion estimation.
8. Wind, contact, and hose-state estimation.
9. Slow mission reasoning.
10. Fast embodied action generation.

Model responsibility assignment is configuration plus current evidence, not a
rewrite of runtime safety authority. Calling a model in comparison-only mode or
asking it to endorse a deterministic answer does not give it material ownership
of that policy responsibility.

### 13.1 Data Adequacy And Upstream Remediation

Every oracle, model, estimator, policy, integration, and final-evaluation stage
has an explicit data-adequacy gate. Data adequacy is not established once at the
start of the program. It is re-evaluated after schemas, renderers, labels,
calibration, scenario distributions, policy action representations, or observed
model failures change.

M9 owns the common upstream supply boundary inferred from these gates:
environment loading, calibrated observations, strict policy/training/evaluator
truth separation, synchronized raw episode recording/replay, population
provenance, and the `DQA-9` audit. Later DQA gates remain consumer-specific and
may reopen M8 or M9 when model evidence exposes a missing source condition.

The gate evaluates at least:

- provenance, immutable revisions, and reproducible generation;
- schema, units, coordinate frames, timestamps, calibration, and semantic IDs;
- label correctness, ambiguity, missingness, visibility, and negative examples;
- train/development/held-out separation, duplicate and near-duplicate leakage;
- coverage and balance across the declared operating domain and failure strata;
- temporal continuity and action/observation alignment for embodied sequences;
- oracle, render, dynamics, runtime-event, and task-denominator consistency;
- data volume and effective diversity, including multiple seeds and environment
  families rather than one deterministic M8 scene;
- downstream target, route, authorization, job, and safety decisions represented
  by the data; and
- error clusters discovered by the current model or policy, including cases not
  anticipated by the initial dataset checklist.

A failed data gate stops downstream qualification. It returns a structured
failure class and the earliest owning source, such as M8 scene generation or
rendering, M10 evidence/schema plumbing, M11 identity or belief construction, a
model-specific export/label pipeline, or the current action/observation data
collector. Remediation happens at that source, regenerates affected artifacts,
invalidates dependent dataset/model/checkpoint/evaluation digests, and reruns
the gate before work proceeds.

The following are not acceptable data remediation:

- filtering difficult or failing examples to make a metric pass;
- silently filling missing model inputs with oracle truth;
- hand-editing generated artifacts without fixing their source;
- hard-coding a scene, semantic ID, camera, pane, route, or expected answer;
- narrowing the operating slice after observing failures without an approved
  scope and paper change;
- training on held-out seeds or selecting a checkpoint on final evaluation data;
- treating repeated views or parameter variations from one scene as sufficient
  environmental diversity; or
- marking a pipeline/label/calibration failure as model uncertainty while
  leaving the data defect unresolved.

Model error analysis can reopen a previously passing data gate. This is expected
iteration, not milestone failure: the downstream batch pauses, the owning
upstream milestone is marked reopened and amended through a new named
remediation batch, and dependent evidence is regenerated. The failed gate is
rerun against the new source revision before downstream work resumes. A coding
agent must not work around the failure merely to keep the current branch or
milestone moving.

## 14. Paper Capability Traceability

This ledger maps every policy-relevant component proposed in the paper into an
owned role. Later tasks extend each row with an implemented contract, provider,
metric threshold, milestone, and evidence artifact. No row may be removed merely
because an oracle-backed policy can complete the P0 reference job.

| Paper component | Policy role | Oracle or deterministic reference | Model-backed target | Deterministic authority | Required evidence direction |
| --- | --- | --- | --- | --- | --- |
| Vision/audio-capable large-model reasoning | Interpret the site, job, human instructions, and exceptional recovery | Typed mission constraints and scripted exception events | Structured VLM/omnimodal mission context | Runtime and job policy authorize resulting action | Instruction grounding, ambiguity, latency, intervention, and downstream outcome |
| Embodied VLA policy | Generate short-horizon embodied proposals | Deterministic goal, trajectory, or action generator | Selected VLA action representation | Per-proposal runtime safety and bounded horizon | Oracle/human comparison, task progress, unsafe-proposal rejection, latency, and failure |
| Fast and slow planning | Separate long-horizon reasoning from latency-sensitive embodied response | Deterministic mission and local policy baselines | Slow VLM plus fast VLA or measured hybrid | Slow output never bypasses local gates | Cadence, invalidation, plan quality, reaction latency, and ablation |
| 2D detection and segmentation | Add image-space windows, panes, terrain, obstacles, and protected-object evidence | Simulator projection and semantic render truth | Detector, segmenter, or VLM pointing | 2D output alone does not authorize motion | Precision/recall, masks or keypoints, calibration, confidence, and degraded visibility |
| 3D detection and grounding | Locate task objects and occupied regions in a common frame | Genesis geometry | Depth, point-cloud, multi-view, or learned 3D estimator | Collision and workspace checks use bounded uncertainty | Pose/extent error, frame correctness, uncertainty calibration, and occlusion |
| Progressive 3D reconstruction and SLAM | Maintain task-relevant spatial belief and localization | Scenario map and exact site frame | Selected learned or hybrid occupancy, SDF, mesh, radiance representation, or reconstruction path with explicit material ownership | Reconstructed geometry is checked before motion | Model provenance, drift, relocalization, map consistency, query error, freshness, and runtime cost; oracle geometry remains baseline-only |
| Persistent window discovery and counting | Maintain stable targets as the site is explored | Scenario semantic identities | Multi-view association and identity tracking | Job denominator changes only through explicit transition | Missed/duplicate windows, identity switches, merge/split handling, and job effect |
| Dynamic environment update | Invalidate routes, targets, visibility, and plans when the site changes | Fixed-seed scene events | Online model-evidence-driven detection, tracking, and reconstruction update with explicit learned/fusion ownership | Stale pre-change evidence is rejected | No evaluator-event leakage, update latency, identity retention, invalidation completeness, replanning, and safety |
| Terrain tracking and decision support | Estimate traversability and stabilizer support | Qualified Genesis terrain and exact queries | Semantic/geometric terrain estimator | Deterministic route, support, and stability checks | Terrain-stratified performance, false-safe rate, uncertainty, and policy outcome |
| Deterministic job tracking | Preserve task denominator and pane/window outcomes | Append-only job policy | Models may propose candidates or priorities only | Deterministic job transitions are authoritative | Replay equivalence, duplicate resistance, completion accounting, and interventions |
| Deterministic cleaning coverage | Execute and account for repeatable whole-pane and localized pane coverage | Geometric coverage policy | Visual completion/abnormal-soiling evidence may request one pane-local box, at most 25% of cleanable area, for one or two additional passes; no learned motion | Contact, workspace, water, stability, box-validity, two-pass, and resource gates | Coverage, box/repeat requests, unfinished panes, contact faults, extra passes, and simulated time |
| Cleaning completion estimation | Decide complete, bounded localized reclean, review, or failure | Geometric path and pane truth | Visual, reconstructed, or hybrid estimator | Job policy validates the box/repeat request and applies the final state transition | Coverage error, confidence calibration, false completion/reclean, box/repeat error, and downstream outcome |
| Interpretable stability guardrail | Authorize current and proposed physical envelope | Versioned deterministic moment model | ML estimates selected inputs only | Deterministic stability result is final | Numerical fixtures, uncertainty, false-safe prevention, gust response, and latency |
| Wind estimation | Supply fresh bounded disturbance evidence | Scenario wind truth | Sensor fusion or learned estimator | Conservative runtime response on stale/uncertain input | Vector/error distribution, under-reading, gust detection latency, and safety outcome |
| Hose and water constraints | Affect reachability, stability, resource planning, and recovery | Evaluator-only supply state and scripted drag/snag cases | Explicitly separated configured/observed fields and model- or estimator-owned hose/tension/snag/water state | Resource and stability rules gate continuation | No evaluator-truth leakage, exhaustion, snag detection, route invalidation, recovery, and job completion |
| Natural-language understanding | Convert optional human instructions into scoped constraints | Typed instruction events | Text/audio omnimodal grounding | Ambiguous or unsafe constraints require clarification | Instruction success, ambiguity, precedence, expiry, and safety interaction |
| Simulation evaluation | Measure the integrated policy on realistic constraints | Immutable scenarios and oracle variants | Model-backed variants on the same suite | Safety metrics remain separate from task metrics | At least 90% observed autonomous completion overall and per mandatory stratum, zero critical executed safety/property failures, plus unfinished panes, latency, terrain, water, time, and instructions |

## 15. Evaluation Structure

Integrated evaluation compares at least these system variants on the same
immutable scenario definitions:

1. Oracle world belief with deterministic reference policy.
2. Model-derived belief with deterministic reference policy.
3. Model-derived belief with model-backed slow reasoning where selected.
4. Model-derived belief with model-backed fast embodied proposals where
   selected.

This separates failures of perception, world modeling, decision-making,
deterministic execution, and safety authority.

Every evaluation record identifies:

- scenario seed and manifest;
- software, generator, asset, Genesis, parameter, model, prompt, and policy
  revisions;
- active oracle/model ownership for each belief field and policy
  responsibility;
- observation, inference, authorization, command, and result timestamps;
- proposed, authorized, and executed action representations;
- world, job, mission, and policy-history revisions;
- interventions, fallbacks, rejections, faults, and reason codes; and
- task, safety, latency, water, battery, coverage, and simulated-time outcomes.

M21 freezes formulas, denominators, scenario strata, development/validation run
counts, failure taxonomy, and statistical reporting, then improves the policy
until it clears the PRD's readiness gate. M22 freezes the candidate and an
unseen qualification suite, executes every manifest once, and closes the paper
against the 90% target. The PRD owns the product threshold; this architecture
owns the non-gameable attempt and routing semantics.

## 16. Required Policy Scenarios

The eventual policy acceptance suite includes at least:

### Nominal Multi-Window Job

- The world belief contains or progressively discovers multiple reachable
  panes.
- The policy navigates, stabilizes, aligns, cleans, records completion, and
  finishes inside the site region without routine human control.
- Every proposal and result remains associated with the belief and job revision
  that produced it.

### Dynamic Obstacle And Replanning

- A gate, vehicle, bin, vegetation, or clutter change invalidates a previously
  valid route, base pose, or visibility condition.
- The policy stops before using stale evidence, updates identities and belief,
  and deterministically reobserves, replans, skips, or requests intervention.
- The update cannot expand the semantic work region.

### Perception Uncertainty

- A required pane, obstacle, boundary, terrain, or protected object has stale,
  missing, or low-confidence evidence.
- Model output cannot directly command motion.
- The policy obtains more evidence or produces the defined safe stop, skip,
  intervention, or manual-fallback outcome.

### Fast-Policy Delay Or Invalid Output

- Action inference exceeds its validity budget or returns an invalid action
  representation.
- Persistent actuation stops through the runtime watchdog.
- The autonomous run is marked incomplete if required model-backed output is
  unavailable and manual fallback is used.

### Unexpected Contact Or Stability Change

- Contact, support load, wind, slope, or hose force invalidates the current
  action envelope.
- Deterministic authority preempts the proposal.
- Immediate safe response is recorded separately from later policy recovery.

### Job Identity And Duplicate Detection

- The same window is observed from multiple cameras and viewpoints, including
  temporary occlusion.
- Association preserves one stable job identity or records explicit ambiguity.
- The policy does not silently duplicate, lose, or transfer pane-completion
  evidence.

### Human Instruction

- A human instruction changes target priority or creates a task constraint.
- The reasoning component grounds it into a scoped structured constraint.
- Ambiguous or unsafe instructions request clarification and never override
  deterministic safety.

## 17. Delivery Decomposition

The formal milestone scope, dependency order, and acceptance gates are owned by
the [software implementation plan](../implementation-plan.md), which decomposes
the remaining data and policy program into Milestones 9 through 22. This section records
the corresponding architectural order without duplicating those gates.

The [robotic policy execution
tracker](../../development/tasks/robotic-policy-execution-tracker.md) divides
those milestones into 56 initial ledger items: 55 delivery batches and one
iterative reliability-convergence gate. It classifies foundation, data,
decision, comparison, model-capability, integration, evaluation, and
qualification work so enabling infrastructure cannot be counted as autonomous
capability. It also includes the M9 data handoff, early real-model probes,
explicit embodied-trajectory data, and one data-adequacy/upstream-remediation
gate per milestone. Reliability failures add named remediation batches rather
than being worked around, and the tracker is the operational status ledger and
sole paper-capability closure checklist.

The architecture should be delivered incrementally:

1. Specify conceptual policy, belief, proposal, feedback, and traceability
   contracts.
2. Complete the closed loop with oracle-backed perception and deterministic
   reference policy.
3. Add paired provider-impact comparison and explicit model-responsibility
   assignment infrastructure.
4. Replace individual perception and belief fields with qualified models.
5. Add persistent reconstruction, association, and dynamic invalidation.
6. Integrate slow VLM reasoning through structured mission context.
7. Evaluate fast VLA or other embodied action proposals through the selected
   action representation.
8. Add disturbance, resource, completion, and recovery estimators.
9. Measure integrated reliability, attribute every unsuccessful attempt, and
   route named remediation through the earliest owning milestone until the
   model-backed candidate clears development and validation readiness.
10. Freeze a fresh held-out suite and candidate, execute the sealed 90%
    qualification once, and produce the paper evidence.

Each implementation task selects one bounded row or dependency slice from the
paper traceability ledger. It names the oracle baseline, model-backed target,
deterministic authority, successful behaviour, meaningful failure behaviour,
metrics, and required evidence. A broad task named only "replace the oracle
with AI" is not reviewable or acceptable.

## 18. Open Decisions

The following are deliberate decision gates rather than omissions to resolve
inside this document:

1. Which action representation or combination is used for navigation,
   alignment, and cleaning: semantic goal, spatial goal, trajectory, action
   chunk, or another bounded representation?
2. What horizon and cadence does each fast-policy output use?
3. Does one model implement both slow and fast paths, or are they separate
   providers with different observations and latency budgets?
4. Which policy responsibilities remain deterministic after model comparison?
5. Which world representation best supports reconstruction, collision queries,
   localization, and model context?
6. Which state is provided explicitly to a model and which is represented in
   learned or recurrent memory?
7. How are VLA action chunks limited, shortened, or rejected without changing
   their semantic intent?
8. Which dynamic changes require immediate stop versus bounded continuation?
9. Which perception and estimation outputs are safety-relevant and therefore
   mandatory rather than advisory?
10. What model confidence, uncertainty, latency, and task-quality thresholds
    enable autonomous use for each capability?
11. Beyond the PRD minimum of 100 eligible jobs and 20 per mandatory stratum,
    what larger run count and interval method support any population-level claim?
12. Which additional capabilities beyond the model-backed operating slice
    frozen in M10 are explicitly evaluated in P1?
