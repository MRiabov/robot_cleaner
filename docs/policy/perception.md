# Policy perception

What the policy perceives, which estimator produces each field, what a
model-backed origin must materially own, and which job outcome must change when
it does. The loop that consumes these fields is in
[architecture](architecture.md); the data each estimator needs is in
[data](data.md); whether a responsibility has been measured is in
[experiments](experiments/README.md).

No model-backed origin answers any of these responsibilities today. Pane
geometry and job site geometry come from oracle-backed sources, the cleaning
path is a fixed rule, and the belief state is not built at runtime. The rows
below name what has to exist, not what exists. The policy is a composition
([policy ADR 03](ADR.md#03-the-policy-composes-task-specific-model-backed-predictors)):
the target decision and the execution are the required predictor roles, and the
rows below feed them. The cleaning sweep is a fixed rule. Every other row is a
supporting capability that may raise the job completion rate; none has an
acceptance gate of its own, and none is a precondition for a tier.

## The rule every estimator follows

An estimator contributes a field to the
[belief state](../glossary.md#belief-state). It never moves the robot, and it
never writes the job record.

Every output names its [prediction origin](../glossary.md#prediction-origin),
the coordinate frame, the capture time, the uncertainty, the source revisions,
and the point at which it expires. An available output is one the origin
actually produced; a missing, occluded, unsupported, or stale one carries a
reason and no substitute value.

A coarse input stays coarse. A depth interval or an occupied region is recorded
as coarse until a later policy observation refines it, and no estimator reports
a precision its input cannot support.

Software owns the parts that must be exact and repeatable: association into
stable identities, the job transition, the collision and reach check, the job
site edge, the stability check, and the applied pane coverage. A model-backed
origin owns the judgement that changes the decision.

**Material responsibility** is the test for every row below. A model-backed
origin owns a responsibility only when the experiment result record shows what
it observes, what
it produces, what software computes before and after it, and which downstream
behaviour changes when its output changes. It must also name the fixed
rule-based policy that could ship without it, and the oracle-backed reference
used only as an upper bound. An origin that merely endorses an answer software
already computed owns nothing.

The operating slice is fixed before capability results are inspected, and it is
not narrowed after a failure. A capability that turns out not to add product
value is reported as a rejected candidate, and it does not disappear behind an
oracle-backed origin.

## 2D perception

2D perception answers what is in one image: a pane, a window, a frame, an
opening panel's condition, a person, a vehicle, a door, a step, a hose, debris,
a protected scene object, or a decorative glazing bar that looks like an
obstacle.

It produces a region or a pointing result with a class, a confidence, the camera
role, the frame, the capture time, and the weights revision. A required class
that cannot be assessed produces a negative or unknown result, never a silent
omission.

The prediction origin of a 2D responsibility is a `MODEL_PROVIDER` origin
answering the 2D perception capability. The fixed baseline is a projection of
the created geometry through the calibrated camera, and the oracle-backed
reference is the semantic render of the same view. Neither baseline may fill in
for a missing detector.

The responsibility a model-backed origin must own is the image-space decision
itself: which region is a pane, whether a window is open, whether a person or
vehicle is in the frame, whether the view is degraded by spray or reflection.
Software then associates the result with a scene object and records the
confidence.

The job outcome it changes is which pane the job attempts, and whether a
protected scene object stops or reroutes the approach. A detector that only
confirms the pane a rule already selected has changed nothing, and its result is
recorded as comparison-only.

## 3D detection and identity

A [3D detection](../glossary.md#3d-detection) places a pane, door, obstacle, or
feature on the job site: a position, an extent, and an uncertainty in the job
site frame, plus the scene object it is. Collision checks, reach checks, and the
job record read this and never the 2D box it came from.

Identity is a separate responsibility. Progressive discovery must not count one
window twice, and it must not lose a pane that was already cleaned when the
viewpoint, the occlusion, or the estimated map changes. Association owns
matching a new detection to an existing semantic id, proposing a creation,
merge, split, or retirement, and recording an explicit ambiguity when it cannot
decide.

The prediction origin of a 3D responsibility is a `MODEL_PROVIDER` origin
answering the 3D detection capability. The fixed baseline is calibrated
projection of the 2D region onto the created geometry, and the oracle-backed
reference is the exact scene geometry.

The responsibility a model-backed origin must own is the placement: job site or
robot frame points, poses, extents, or a conservative occupied region, with a
calibrated uncertainty. Software checks that the declared uncertainty is inside
the margin a collision or reach check needs, and refuses the target when it is
not.

The job outcome it changes is whether a pane is attempted at all, whether the
cleaning-base pose is reachable, and whether the counted panes stay correct. A
model-backed identity that cannot be distinguished from the oracle-backed one on
duplicate, missed, and identity-switch cases has not been measured.

## The estimated map and localization

The [estimated map](../glossary.md#estimated-map) is the robot's own account of
the job site, built from its policy observations and kept up to date: geometry,
occupancy, the semantic stay and no-go regions, and the uncertainty each policy
observation supports. It is what navigation plans against and what the
localization estimate corrects to.

For cleaning the estimate has a different shape: window faces and named regions
with a depth per region, where a depth map only produces it and planning never
reads it directly
([the cleaning map](architecture.md#the-cleaning-map-is-window-faces-and-regions)).

Localization answers where the robot is in the job site frame, with a confidence
and a capture time. Initialization, relocalization after a view is lost, drift,
and map consistency are part of the same responsibility.

The prediction origin of the estimated map and the localization update is a
`MODEL_PROVIDER` or `HYBRID` origin answering the estimated map and localization
capability, with the components of a hybrid recorded and each component's
responsibility assigned. The fixed baseline is the simulator's own odometry and
the created geometry; the oracle-backed reference is the exact simulated pose,
which the policy never sees.

The responsibility a model-backed origin must own is the map and the
localization update: which region is occupied, where the robot is, and how
confident it is. Software owns the resolution, the query interface, and the
refusal when the confidence or the age is outside the configured bound.

The job outcome it changes is every navigation decision: whether a route is
authorized, whether the robot stops short of the job site edge, and whether it
reaches the safe in-region terminal pose. A visually convincing map that cannot
answer a collision or reach query has not delivered the responsibility.

A map that renders well is not a measurement. The map is judged on query
accuracy, uncertainty calibration, update cost, and the decisions it supports.

## Terrain and support

Terrain estimation answers what the ground is and whether the machine may use
it: class and material, height, slope and cross-slope, roughness, traction or
soft-ground risk, clearance, and whether a foot may bear load.

It separates geometry from material, chassis traversability from outrigger
support suitability, what was observed from what was inferred or configured, and
the safe, unsafe, uncertain, stale, and unsupported outcomes.

The prediction origin is a `MODEL_PROVIDER` or `HYBRID` origin answering the
terrain and support capability, combined with the 2D terrain classes where those
are read from an image. The fixed baseline is the created terrain height map and
the configured material; the oracle-backed reference is the exact terrain.

The responsibility a model-backed origin must own is the class, the slope, and
the support suitability where the robot has to infer them from what it sees.
Software owns the route check, the base-placement check, and the stability
check; a model-backed estimate never overrides a refusal.

The job outcome it changes is whether the robot reaches the window, whether it
deploys an outrigger at all, and whether the stability check has a usable
support input. A false-safe terrain result is reported separately from an
aggregate accuracy, because it is the failure that hurts.

## Job completion, wind, contact, hose, and water

These estimators supervise the work rather than the scene, and each has a narrow
responsibility.

**Pane completion.** The estimator judges whether one pane is done: the pass
finished, the planned [pane coverage](../glossary.md#pane-coverage) reached, and
the remaining dirt does not call for another pass. It may also report an
abnormal-soiling region. The prediction origin is a `MODEL_PROVIDER` or `HYBRID`
origin answering the pane-completion capability; the fixed baseline is the
geometric path plan and the clipped-swath pane-coverage figure it computes.

The responsibility a model-backed origin must own is the judgement and the
region. Software owns everything about acting on it: the safe interruption
point, the versioned scrub pattern with its force, speed, and water, the box
validity, and the budget. A region must lie wholly inside the cleanable pane,
cover no more than 25% of it, be the only active region, and receive at most two
extra passes in a pane attempt ([CLN-008](../prd.md#cleaning)). A refused or
exhausted request becomes a review or an autonomous-incomplete outcome.

The job outcome it changes is whether the robot cleans again, records
[pane completion](../glossary.md#pane-completion), or stops for review. The
tiers validate the decision and the execution contract in simulation; they do
not claim dirt removal or streak-free glass.

**Wind.** The wind estimator supplies a mean and a gust vector with an
uncertainty, a capture time, and an expiry. The prediction origin is a
`MODEL_PROVIDER` or `HYBRID` origin fusing the available sensors, with the
scenario wind as the oracle-backed reference. The responsibility a model-backed
origin must own is the disturbance estimate itself. Software owns the stability
check, which refuses on a stale, missing, or over-uncertain input.

The job outcome it changes is whether mast operation continues, pauses, or
retracts. An under-read or a late gust is reported as its own failure, not
averaged into a mean error.

**Brush contact.** The contact estimator reports whether the brush is on the
glass, the force it applies, and a contact loss. The prediction origin is a
`MODEL_PROVIDER` or `HYBRID` origin, with the measured force and the simulated
contact as the reference. The responsibility a model-backed origin must own is
the contact judgement; software owns the force envelope, the pass motion, and
the stop.

The job outcome it changes is whether a pass continues, repeats, or faults.

**Hose and water.** The hose estimator reports where the hose is anchored, its
length and slack, whether it reaches the next base, and whether it is dragging
or snagged. The water estimator reports the source, the level, and the flow. The
prediction origin is a `MODEL_PROVIDER` or `HYBRID` origin for the inferred
fields; the configured supply mode and the measured level stay separate fields,
and the evaluator's supply truth is never a policy input.

The responsibility a model-backed origin must own is the inferred hose and water
field. Software owns the window face workability consequence, the water budget,
and the refusal when the supply cannot cover the next pass.

The job outcome it changes is whether a pane in reach is attempted, whether the
robot reroutes, and whether exhaustion becomes a skipped window or an
autonomous-incomplete job.

## What each responsibility must report

| Responsibility | Prediction origin today | Model-backed responsibility | Required for the claim | Job outcome that must change |
| --- | --- | --- | --- | --- |
| Target decision | Rule-based window order | Whether and which window to clean | Required | Which window is attempted, skipped, or deferred |
| Driving and approach | Oracle-backed route and pose | Local navigation, obstacle response, approach, and mast clearance | Required | Whether the robot reaches the pane and clears an obstruction |
| 2D perception | None; oracle-backed pane geometry | The image-space class, region, and degradation judgement | Supporting | Which pane is attempted; whether a protected scene object stops the approach |
| 3D detection | Oracle-backed pane surface | The site-frame placement and its uncertainty | Supporting | Whether the target passes the reach and collision check |
| Identity | Oracle-backed stable ids | Multi-view association and ambiguity | Supporting | Which panes are counted, duplicated, or lost |
| Estimated map and localization | Not built at runtime | The map update and the localization estimate | Supporting | Every route decision, the job site edge stop, the terminal pose |
| Terrain and support | Configured scene terrain | Class, slope, and support suitability | Supporting | Whether the robot reaches the window and whether it may deploy an outrigger |
| Pane completion and abnormal soiling | Rule-based path and clipped swath | The remaining-dirt and streak judgement for a bounded extra pass; pane coverage and pane completion are fixed rules | Supporting | Extra pass, pane completion, or review |
| Wind | Scenario wind only | The disturbance estimate and its uncertainty | Supporting | Whether mast operation continues, pauses, or retracts |
| Brush contact | Measured force only | The contact judgement | Supporting | Whether a pass continues, repeats, or faults |
| Hose and water | Configured supply mode | The inferred anchor, reach, drag, snag, level, and flow | Supporting | Whether a pane is attempted, rerouted, or skipped |

The target decision's fixed-rule part includes
[the workable window face decision](architecture.md#the-workable-window-face-decision):
it says whether a window face can be attempted on the estimated map. The slow
decision predictor then decides whether and which window to clean inside that
answer, so a model-backed target decision never has to judge reach, stance, or
support.

The target decision and the driving row are the only ones that have to be
model-backed before the P2 bar counts. Its capability result, the downstream
decision it changed, and the authorization result that followed are recorded on
every counted attempt.

A supporting row is optional. When a model-backed origin answers it, the same
three results are required and it is reported as a capability result; when it
does not, the job record names the origin that answered instead, and a
fixed-rule or oracle-backed answer there does not invalidate the run. A
supporting row is promoted to required only by a change to [the PRD](../prd.md).
A model-backed answer on any row is still worth nothing unless it changed a
decision: accuracy on an isolated metric is not a capability.
