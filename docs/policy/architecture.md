# Policy architecture

The closed loop: what the policy is handed, what it carries between steps, how
the slow and fast responsibilities divide, how a
[prediction request](../glossary.md#prediction-request) becomes a policy
proposal, what feedback does, and where the runtime's authority sits. Feature
detail is in [the feature documents](features/README.md); each estimator and the
responsibility it carries is in [perception](perception.md); the words are in
[the glossary](../glossary.md).

## Context

The policy is a persistent, closed-loop decision process. It is not a
vision-language reasoner, a vision-language-action policy, a planner, or a list
of callable tools. Any of those may implement one responsibility inside it, and
one of them alone is never the whole policy.

The policy works from three inputs, and it reads each of them by revision:

- A [policy observation](../glossary.md#policy-observation): versioned sensor
  channels by camera role, camera intrinsics and calibrated extrinsics, the job
  site, robot, and sensor frames, a localization estimate, measured chassis and
  joint values, semantic identity, and an explicit note for every missing,
  occluded, unsupported, stale, or failed channel.
- The [job specification](../glossary.md#job-specification): which panes are
  targets, which are expected to be manual or out of scope, and therefore what
  job completion means for this scene. The policy reads it and never writes it.
- The [runtime state snapshot](../glossary.md#runtime-state-snapshot): sequence,
  simulation time, workflow state, physical mode, and whether the e-stop is
  active.

It is never handed the exact simulated pose,
[oracle truth](../glossary.md#oracle-truth), an expected outcome, a policy
qualification answer, or hidden reasoning text from another prediction. A policy
observation that carries one of those is a defect in that policy observation,
not an extra input.

Between steps the policy carries an
[internal representation](../glossary.md#internal-representation): the
[estimated map](../glossary.md#estimated-map), the
[belief state](../glossary.md#belief-state) built on it, the policy observations
behind each field, how far the job has got, and the uncertainty and freshness of
each. It is what makes the policy closed-loop rather than a per-step function,
and it is what [episode replay](../glossary.md#episode-replay) has to reproduce
to show that a decision was made for the recorded reasons.

A model-backed prediction is a bounded policy proposal. The
[prediction origin](../glossary.md#prediction-origin) records what produced the
answer: `MODEL_PROVIDER`, `ORACLE_REFERENCE_POLICY`, `RULE_BASED`,
`EPISODE_REPLAY`, `STUB`, or `HYBRID`. The origin is recorded on every result,
because an oracle-backed answer and a model-backed answer are different claims
even when they are the same string.

Three features implement the capability. Window order plans the job and applies
its transitions. Cleaning executes a pane pass once the runtime authorizes mast
operation. Navigation validates a route against the job site edge and stops
inside it. Perception is not a feature directory yet; it is described in
[perception](perception.md) until its code exists.

No model-backed origin has been measured. The policy is a composition
([policy ADR 03](ADR.md#03-the-policy-composes-task-specific-model-backed-predictors)):
a slow decision predictor decides whether and which window to clean, a fast
execution predictor drives, approaches, and places the mast to clear an
obstruction. Wind, support, and slip are answered by the fixed-rule envelope at
P0; a task-specific safety predictor is added only after a measured case shows
the envelope cannot hold a tier. The safety envelope, the cleaning sweep, and
pane coverage accounting are fixed rules. The two predictor roles are required
for the claim; the other responsibilities in [perception](perception.md) are
supporting levers that may raise the job completion rate, and the job outcome
each must change is in
[perception](perception.md#what-each-responsibility-must-report).

## Flow

One decision cycle runs per simulation step or per policy update opportunity:

1. The runtime hands over new sensor channels and the result of the last
   authorized motion.
2. The policy validates the revision, calibration, frame, and simulation-time
   window of each input, and keeps an unavailable channel unavailable.
3. It updates the belief state where the new input changes what the policy
   thinks is true, and leaves the rest untouched.
4. It associates new detections with existing scene objects, so the same pane
   seen from a second view stays one pane.
5. It records which conclusions and policy proposals depended on the input that
   changed, and invalidates those.
6. It applies the job transitions that a completed actuator command produced.
7. It evaluates interrupts in priority order (see
   [Failure behaviour](#failure-behaviour)).
8. It decides whether the active policy proposal continues, shortens, or ends.
9. It refreshes slow context when the assumptions behind it no longer hold.
10. It produces the next fast policy proposal from the belief state and history.
11. The runtime authorizes or refuses that policy proposal.
12. Only the authorized part executes.
13. The policy compares observed progress with the predicted outcome.
14. It continues, re-observes, replans, recovers, skips, asks for a remote
    supervisor, or stops.

Every validity, timeout, and episode-replay comparison uses simulation time.
Policy inference is asynchronous: the simulation keeps stepping while an origin
works, and a returned prediction carries the simulation time it was computed
for. A slow origin therefore produces fewer accepted decisions in the same
simulated interval, which is a job outcome the simulation records, and the
runtime refuses a prediction whose simulation-time window has passed. Wall-clock
inference duration is recorded as a performance figure and is never charged into
the scene.

### The policy observation

A policy observation is one simulation-time interval seen through a fixed rig.
Its channels are versioned, and each unavailable channel carries a reason rather
than a substitute. `ChannelState` separates `AVAILABLE`, `MISSING`, `OCCLUDED`,
`UNSUPPORTED`, `STALE`, and `FAILED`; a channel that is not available holds no
reference to stored bytes.

An available channel is synchronized to the capture time of the policy
observation, and the localization estimate is never newer than that time. The
policy observation record names the configuration, OpenUSD stage, sidecar,
runtime-mapping, and sensor-rig revisions it belongs to, so a result can be
traced to the exact scene and rig that produced it. The policy observation
record is also what training and evaluation keep, which is why it may not carry
the exact simulated pose.

### Internal representation and belief state

The internal representation holds the estimated map, the belief state, the
policy history, and job progress. The belief state is the uncertain part: what
the policy thinks is true about the job site, whether each field was measured,
inferred, or predicted, and how much to trust it.

Fields carry a source revision, a capture time, an update time, an expiry, and
an invalidation reason. When two sources disagree, the disagreement becomes an
ambiguity or a refusal with a reason. It never becomes a last-writer-wins
overwrite.

The belief state has to represent robot pose and localization uncertainty, the
semantic stay and no-go regions with the input behind each, traversability and
support suitability, openings and their stable identities, protected scene
objects, cleaning-base candidates and approach poses, dynamic changes, pane
coverage, pane completion, and the disturbance estimates of wind, contact, hose,
and water.

A new revision is cut whenever an update could change a decision. A policy
proposal records the revision it was produced from. A later change does not
invalidate every policy proposal, only the ones whose supporting input it
affected.

### The cleaning map is window faces and regions

The estimate the cleaning policy plans on is a vector representation, not a
raster. A window is an assembly of one or more window faces, each a plane with a
normal, and each window face carries named regions — glass panels, frame
regions, exterior members — plus a depth offset per region. A stroke is planned
against that, and the stroke's region decides its behaviour: a glass stroke is
credited to pane coverage and a frame stroke is not.

A depth map is a producer of that estimate, never the estimate. It carries no
region identity, so planning on one would mean segmenting every frame, and a
segmentation error would land directly in the plan. It is also per-frame and
noisy, where the representation has to stay stable across a slow pass.

What perception supplies to it is narrow: window face normals, one reference
depth per window face, and an uncertainty per region. Not more resolution.

`2.5D` is not the word for this. In vision it means a depth map and in machining
it means planar islands at different depths, so a reader takes it as the wrong
one of the two.

### The workable window face decision

A window face is not workable because a scene says so. Whether the robot can
clean it is a property of the estimated ground, the stance, the mechanism, and
the pass, so the policy answers it in one place and every feature reads that
answer
([policy ADR 04](ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map)).
The decision has no feature directory yet; like perception, it is described here
until its code exists. The predicate is `assess_window_face_workability`, and
its result is `WindowFaceWorkability`.

The predicate reads the window face's geometry and qualified approach pose, the
estimated map (terrain height, normal, slope, roughness, and support suitability
at wheel and pad scale; obstacles, protected scene objects, and the stay and
no-go regions), the measured mechanism (mast kinematics, permitted stroke
envelope, component mass list, support polygon, and per-edge requirements), and
the window face's structural regions: glass panels, frame regions, and exterior
members. It reads the job specification's window pane class, but the class is
scene intent, not an input to the geometric answer. The result names the
required and best-effort regions its chosen plan covers.

A candidate working position is feasible only when every check holds:

1. The chassis footprint and the deployed outrigger pads stand on terrain whose
   support suitability carries the stance, and no obstacle or protected scene
   object occupies either. A soft or obstructed patch is not a position.
2. The position lies inside the stay region and outside the buffer of every
   no-go region and of the job site edge.
3. The terrain slope and cross-slope at the stance are inside the planning
   bound. This is the plan's prior; the runtime gate re-checks the measured
   tilt.
4. The predicted per-edge tipping margin clears each edge's requirement at the
   worst pose of the planned pass, not only at the parked pose.
5. Every required stroke seats inside the permitted stroke at its elevation.
6. The boom and brush envelope clear the front elevation and the projecting
   members.
7. The planned pass covers every required region from that one position. A
   region the pass cannot reach is best-effort only when a rule names it, such
   as the lowest `0.25 m` in [CLN-009](../prd.md#cleaning); an unnamed
   required region that needs a second position is a P0 skip.

The checks are ordered as above, safety before reach, so the same window face on
the same map always returns the same first failure.

The result is one of three outcomes:

| Outcome | Meaning | Consequence |
| --- | --- | --- |
| `WORKABLE` | At least one feasible position exists | Carries the ordered positions, the required and best-effort regions, the limiting edge and margin, and the map and mechanism revisions |
| `SKIP` | The window face cannot be attempted on the current scene and map | Carries one `WindowFaceWorkabilityReason` from the first failed check on the best candidate, and the candidates tried |
| `DEFERRED` | The map, a safety-relevant channel, or the measured mechanism is missing, stale, future-dated, or below confidence | Carries the input reason and is not a skip; it triggers a re-observation or a bounded retry, then becomes `SKIP` when the budget is spent |

`SKIP` and `DEFERRED` are different because a bad map is not proof that the
window face cannot be cleaned. Turning a stale map into a skip would let a
policy pass by not looking.

At P0 one working position cleans one window face, and the search varies only
the stand-off from the qualified approach pose. A window face whose required
regions need a second position or a lateral move is `SKIP` with
`SECOND_POSITION_REQUIRED`, not a partial pass; the wider search is P1. The
lowest `0.25 m` and any other rule-named best-effort region may be left; the
result records it and the pane can still complete. There is no separate partial
outcome: a workable window face carries the regions it may leave best-effort,
and a required region the plan cannot cover makes the window face a skip, not a
partial pass.

The predicate decides an attempt; it does not authorize one. The route gate
checks the path to the chosen position, the stability gate re-checks the stance
with measured tilt and support loads, and a measurement that disagrees with the
planning prior beyond the bound re-plans. A `WORKABLE` window face the runtime
later refuses is a refusal, not a window face workability failure.

The predicate also does not decide which job attempts count. The job
specification fixes the eligible, required, expected-manual, and out-of-scope
panes from scene intent before the run. A required pane the policy skips is
recorded with its reason and leaves the job unsolved; it does not become
expected-manual. The evaluator may run the same predicate on the compiled scene
as an audit of scene quality, but that audit never changes the counted set. A
disagreement between the runtime assessment and the compiled-scene audit beyond
the recorded tolerance is a defect in the predicate or the map, attributed to
the policy; it is not a fact that the window face cannot be cleaned, and a
required pane skipped by a defective assessment stays unsolved. The predicate
revision is pinned with the policy qualification suite like any other
job-specification change.

#### `WindowFaceWorkability`

The result of one assessment of one window face.

| Field | Type and unit | Meaning |
| --- | --- | --- |
| `window_face_id` | text, non-empty | The window face assessed |
| `geometry_revision` | text, non-empty | The window face geometry the assessment read |
| `outcome` | `WindowFaceWorkabilityOutcome` | `WORKABLE`, `SKIP`, or `DEFERRED` |
| `working_positions` | ordered `WorkingPosition` list | The feasible positions; empty for `SKIP` and `DEFERRED` |
| `required_regions` | region id list | The regions the pass must cover |
| `best_effort_regions` | region id list | The rule-named regions the pass may leave |
| `worst_edge_margin_g` | ratio of `g`, `>= 0`, optional | The limiting predicted margin at the worst pass pose |
| `limiting_support_edge` | support id pair, optional | The edge that set the limiting margin |
| `reason` | `WindowFaceWorkabilityReason`, optional | The one reason, present exactly when the outcome is not `WORKABLE` |
| `candidates_tried` | count, `>= 0` | Stand-off candidates the search evaluated |
| `map_revision` | text, non-empty | The estimated map the assessment read |
| `mechanism_revision` | text, non-empty | The measured mechanism the assessment read |
| `assessed_at_s` | simulation seconds, `>= 0` | When the assessment was made |

Invariants: a `WORKABLE` result has at least one position and no reason; a
`SKIP` or `DEFERRED` result has no position and exactly one reason; the
best-effort regions never include a required region; and the result never
carries a scene or job-definition `reachable` flag.

#### `WindowFaceWorkabilityOutcome`

`WORKABLE`, `SKIP`, and `DEFERRED`. The outcome names what the policy will do
with the window face, not whether the runtime will authorize the motion.

#### `WindowFaceWorkabilityReason`

One stable value per failed check, so a skip names the one condition that
stopped it and a reviewer can recompute the answer.

| Value | Outcome | Meaning |
| --- | --- | --- |
| `STANCE_UNSUPPORTED` | `SKIP` | The ground cannot carry the stance at wheel or pad scale |
| `STANCE_OCCUPIED` | `SKIP` | An obstacle or protected scene object occupies the footprint or a pad |
| `OUTSIDE_STAY_REGION` | `SKIP` | Every candidate is outside the stay region or inside a no-go buffer |
| `UNSAFE_SLOPE` | `SKIP` | The planning slope or cross-slope is above the accepted bound |
| `TIPPING_MARGIN_SHORT` | `SKIP` | The predicted per-edge margin is below an edge's requirement |
| `STROKE_OUTSIDE_ENVELOPE` | `SKIP` | A required stroke is outside the permitted stroke at its elevation |
| `BOOM_CLEARANCE` | `SKIP` | The boom or brush envelope meets the building or a projecting member |
| `PANE_COVERAGE_SHORT` | `SKIP` | The required regions cannot be covered even by the feasible position set |
| `SECOND_POSITION_REQUIRED` | `SKIP` | The required regions need a second position or a lateral move, which P0 does not use |
| `APPROACH_POSE_MISSING` | `SKIP` | The window face has no qualified approach pose, so no position can be searched |
| `MAP_MISSING` | `DEFERRED` | A part of the estimated map the answer needs is missing |
| `MAP_STALE` | `DEFERRED` | The map or one of its safety-relevant channels is stale or future-dated |
| `MAP_LOW_CONFIDENCE` | `DEFERRED` | The map or one of its channels is below its confidence floor |
| `MECHANISM_UNMEASURED` | `DEFERRED` | The mechanism's reach, mass, or support geometry is not measured |

### Slow responsibility

The slow responsibility reasons over a longer horizon. It decides whether and
which window to clean, interprets an instruction or job note, revises task
structure, prioritises targets, allocates water and time, compares route and
base alternatives, explains an exceptional condition to a remote supervisor,
and proposes the constraints and subgoals the fast path works inside.

It runs on an event or a low fixed rate, and motion never waits on it: a remote
slow path cannot hold a servo deadline. Its output carries the belief-state and
job revisions it was produced from, the targets it affects, its scope, its
expected validity, its uncertainty, and its assumptions. A change that violates
one of those assumptions invalidates or re-evaluates the output.

The slow responsibility may be a vision-language reasoner, another omnimodal
policy, a rule-based planner, or a measured combination. Which one it is belongs
to the experiment that selected it.

### Fast responsibility

The fast responsibility turns the current policy observation, belief state,
measured robot values, history, and slow context into one bounded motion or mast
policy proposal inside the validity window of its inputs. It owns driving, local
navigation and obstacle response, the approach, and the mast clearance that
lifts or turns the mast past an obstruction. It does not decide whether a window
is cleaned, and it does not own the cleaning sweep.

The policy observation carries the mast guardrail report, so a policy proposal
can condition on a clamp: go around it, report an obstruction, or ask to stop.
The policy proposal does not authorize or release the clamp; the guard holds
whether or not the policy reads it.

Its cadence is the measured rate at which one bounded policy proposal can be
produced and accepted inside the validity window of its inputs, and the policy
qualification result reports that rate with the p95 latency of the origin behind
it. The rate is measured, not assumed: a policy proposal that outlives its
inputs is refused rather than shortened silently.

The reference shape is a commercial VLA that answers with an action chunk
rather than a single action: π0.5 emits `50` steps, about `1 s`
([π0.5](https://www.physicalintelligence.company/blog/pi05)), and real-time
chunking generates the next chunk while the current one executes, freezing the
actions that are guaranteed to run and inpainting the rest
([RTC](https://arxiv.org/abs/2506.07339)). A `400` to `700 ms` cloud call is
therefore a latency inside a one-second chunk, not a `1.4` to `2.5 Hz` decision
rate.

In simulation the run paces to the chunk: it steps one chunk of simulated time
and waits at the end of each chunk for the next policy proposal if the call has
not returned. The simulated trajectory is unchanged, and only the wall time
grows. A chunk per `0.4` to `0.7 s` of inference is therefore a wall-clock
ceiling of about `1.4` to `2.5` times real time, however fast the physics runs.
On a robot the same chunk streams, the next policy proposal is aligned to the
run state at its start, and a call that outlives its chunk produces a bounded
hold or stop inside the validated envelope, not a stretched decision.

The prediction invocation carries the wall-clock latency, the simulated
time it spanned, the chunk length, the overlap, and the measured continuity.
Wall-clock latency is never injected into simulation time. The envelope is an
owner estimate, 2026-10-31, and the probes replace it with a measured
distribution.

During mounted cleaning the fast responsibility stops at status reports and
bounded-goal policy proposals. It may report an obstruction, a contact loss, a
visibility change, a pane-completion judgement, or an abnormal-soiling region,
and it may ask to stop, re-observe, skip, review, or clean one more bounded box.
It never emits mast, contact, water, or brush-coverage actuator commands; the
mounted executor in [cleaning](features/cleaning/README.md) owns that motion.

### Fixed-rule layers

The safety envelope, the workable window face decision, the cleaning sweep, and
the pane coverage and job completion accounting are fixed rules. The envelope
turns a model-backed policy proposal into a bounded actuator command or a
refusal; the workable window face decision says whether a window face can be
attempted; the sweep owns contact, motion across the pane, water, and
retraction; pane coverage and job completion are measured from the executed
sweep, not judged by a model-backed predictor. A task that has a fixed-rule
answer does not get a model-backed predictor, and a refusal to clean a window
can come from the slow decision predictor, the workable window face decision,
the safety envelope, or the job specification, at whatever layer first sees the
reason.

### The prediction request

A prediction request is the question the policy asks, written independently of
which origin answers it: the source revisions it was built from, the simulation
interval in which an answer is valid, the inputs it may use and the reason for
each it cannot, the typed task, and the forms its answer may take.

A separate prediction invocation records one attempt: the origin, the model
provider, the weights, the prompt where one applies, the inference
configuration, and the timeout. The request digest stays
the same when several origins answer it, and each invocation carries its own
digest. That is what makes a paired comparison of origins meaningful.

A request names one capability from
[the capability list](perception.md#what-each-responsibility-must-report). The
capability says what is being asked, not which predictor answers: the role's
predictor answers several of them. Two capabilities are required for the claim,
the target decision and the execution, and the rest are supporting capabilities.
The output form is the per-request choice, and a capability does not fix one. An
input slot is either available with a digest, frame, calibration, and capture
time, or explicitly missing, occluded, unsupported, or stale. Large inputs
travel as detached attachments and never enter the stored prediction request.

The request is where the prediction invocation begins.
[Policy ADR 01](ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task)
owns the envelope shape.

### The policy proposal

A [policy proposal](../glossary.md#policy-proposal) is a
[prediction](../glossary.md#prediction), or a rule the policy holds, put forward
for action. It takes one of four forms:

| Form | What it carries | What still has to happen |
| --- | --- | --- |
| Semantic subgoal | A pane to clean next, an elevation to prioritise, a recovery intent | It is placed into geometry and validated again |
| Spatial goal | A chassis pose, a cleaning-head target pose, an approach vector | A planner produces the path, and authorization covers the path |
| Trajectory | A time-parameterized chassis, mast, or cleaning-head path with start, horizon, tolerances, and termination | Authorization checks the swept volume and the whole horizon |
| Bounded action chunk | A short sequence of bounded velocity or pose increments with the policy observation it starts from and a rate | Each chunk is short enough that a delayed policy observation cannot extend it |

Every form carries its own identity and its prediction-origin identity, the
revision of the weights, prompt, rule, or planner, the source belief-state, job,
and instruction revisions, the simulation-time window, the target semantic ids
and coordinate frames, the horizon and termination condition, the confidence and
uncertainty, the expected outcome, the required physical mode, and its defined
failure outcome.

Only a `RULE_BASED` origin may fill a mast or cleaning-head trajectory while
`MAST_OPERATION` is active. A model-backed origin may propose the target pose
and the approach pose from which the mounted executor derives that trajectory.

### Feedback and invalidation

A completed actuator command returns a result. The policy compares the observed
progress with the predicted outcome: displacement, heading, brush contact, pane
coverage, the pane cleaning result, and the water that flowed.

That comparison does three things. It closes the policy proposal when its
termination condition is met. It applies the job transition that the result
supports, through the job record owned by
[window order](features/window-order/README.md), and never through text. It
invalidates the conclusions that the result contradicts, together with the
policy proposals that were derived from them.

A changing scene object follows the same path. A gate, vehicle, bin, person,
hose, or piece of clutter that moves keeps its identity where association still
holds, records the change and its simulation time, invalidates the affected
route, base, visibility, window face workability, support, collision, or
pane-completion conclusion, and triggers a stop, a re-observation, a replan, a
skip, or a request for a remote supervisor. A change never widens the job site
edge.

### Replanning

Replanning is a policy activity, not a runtime one. The runtime stops or holds
the machine; the policy then decides what to do next from the belief state it
has left.

Replanning is bounded. Each attempt carries a recovery budget, a horizon, and a
termination condition. When the budget is spent, the outcome is a skip, a
request for a remote supervisor, a manual clean, or an autonomous
incomplete job, not an unbounded retry.

### Where authority sits

The runtime owns the answer to whether a policy proposal may move the robot. It
checks the workflow state, the physical mode, who is asking, the sequence, the
freshness of the policy proposal and of the policy observation behind it, the
required confidence and uncertainty bounds, the semantic target against the job
definition, the job site edge and its buffer, collision and protected scene
objects, the swept volume, the stability envelope and support load, the actuator
limits, and the water, battery, and connectivity preconditions.

The answer is one of: accepted, accepted with a stated limit, refused, stopped,
skipped, intervention required, or manual fallback required. Every
non-acceptance carries a stable reason code and names the input or invariant
that failed. A shortened horizon is recorded as both the proposed and the
executed form. A change that alters the intended task is refused and returned
for replanning, never reinterpreted.

The policy never authorizes its own output, and a model provider that stops
answering leaves no motion and no water running.

### Pane, window, and job outcomes

The outcome is hierarchical, and each level needs its own result:

- A policy proposal ends when its declared termination condition is observed.
- A local motion ends when the authorized target or trajectory tolerance is
  reached without an unresolved fault.
- A [cleaning pass](../glossary.md#cleaning-pass) ends when its authorized path
  terminates and pane coverage, brush contact, water, and faults are recorded.
- A pane receives a final outcome only through the job record.
- A window outcome derives from its required pane outcomes.
- A job ends when every required target has a final outcome and the robot
  reaches its safe in-region terminal pose, or safely fails to.

`COMPLETE`, `SKIPPED`, `MANUAL_CLEANED`, and `FAILED` stay distinct all the way
into the job record. A [skipped window](../glossary.md#skipped-window) or a pane
with no [workable window face](../glossary.md#workable-window-face) does not
disappear from the accounting; the job specification and the job record keep it.

## Failure behaviour

The first applicable condition preempts ordinary progress, in this order:

1. An e-stop or a runtime safety violation.
2. Fault lockout, an invalid physical mode, or lost control authority.
3. A stability, support, collision, protected-scene-object, or job site edge
   violation.
4. A stale or missing safety-relevant policy observation.
5. Unexpected contact, excessive force, an actuator limit, or loss of brush
   contact.
6. A scene change that invalidates the active route, base, target, or
   visibility.
7. A field technician or remote supervisor pausing, aborting, changing a
   constraint, or taking local control.
8. A resource condition such as critical battery, insufficient water, or a hose
   that invalidates the task.
9. A prediction timeout, invalid output, low confidence, or a disagreement
   beyond the acceptance rule of the selected policy.
10. The expected outcome achieved.
11. No progress, an expired horizon, or an exhausted recovery budget.
12. Ordinary continuation or the next task.

The immediate response and the later policy recovery are recorded separately. A
contact event may force a stop and a back-off authorization before the slow path
has decided whether to re-observe, retry, skip, or ask for a remote supervisor.

The rules below hold at every step:

- A missing, stale, low-confidence, or otherwise doubtful safety-relevant input
  refuses the action with a reason code. It is never filled from a fallback, an
  oracle-backed answer, or a stored answer.
- A policy proposal below its acceptance threshold stops, skips, asks for a
  remote supervisor, or falls back to manual
  ([AUT-006](../prd.md#autonomy)).
- A required model-backed responsibility that fails or times out leaves the job
  autonomous-incomplete. It does not switch to an oracle-backed answer in the
  same attempt.
- An explanation is never required to authorize motion; structured fields and
  reason codes are.
- Safety and job completion are measured separately. A refused unsafe policy
  proposal is a policy failure or a near miss, not a physical safety violation.
  An accepted actuator command that breaks a safety invariant is a system safety
  failure even when the job finishes.
- A safe stop, a skip, or a manual fallback keeps the machine safe and does not
  count as an autonomous success for a completion-eligible job.
- No failure is repaired by filtering the attempt, injecting oracle truth, or
  narrowing the operating slice after the result is seen.
