# AI/ML Architecture

Status: Draft Date: 2026-06-29 Owner: Maksym Riabov Related document:
[PRD](../../product/prd.md) Hardware companion:
[Hardware Architecture](../../hardware/architecture.md) Policy companion:
[Robotic Policy Architecture](../robot-policy/architecture.md) Robot runtime
companion: [Robot Runtime Architecture](../robot-runtime/architecture.md)
Simulation companion: [Simulation Architecture](../simulation/architecture.md)
Mounted-cleaning decision:
[cleaning ADR 01](../../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)

## 1. Purpose

This document defines the AI/ML implementation direction for the window-cleaning
robot. It covers perception, action proposal, reasoning, world modeling,
stability estimation, accident prevention, data collection, and evaluation.

The software document defines the robot runtime and safety integration. This
AI/ML document defines what intelligence components may produce, how they should
be evaluated, and how they should be constrained before any output reaches
physical hardware.

The central design principle is:

AI/ML may propose actions, targets, interpretations, and plans. Deterministic
robot software and firmware decide whether those outputs are safe, current,
authorized, and executable.

During mounted cleaning, the model boundary is narrower: AI/ML may propose pane
geometry, an alignment target, anomaly or accident evidence, visibility/contact
evidence, completion, or a stop/reobserve/additional-cleaning outcome. A VLA/VLM
may identify one axis-aligned pane-local box covering at most 25% of the current
cleanable pane and request one or two additional passes. For localized adhered
contamination such as bird droppings, it may attach the bounded
`extra_scrub_required` treatment intent.
Deterministic software chooses the safe interruption checkpoint and the
versioned extra-scrub pattern, then generates and executes alignment, contact,
brush-coverage, water, and retraction motion. AI/ML does not stream the physical
cleaning trajectory or choose scrub force, speed, internal scrub cycles, or
water timing; it chooses only the bounded one-or-two-pass `repeat_count`.

The [robotic policy architecture](../robot-policy/architecture.md) defines how
these model outputs participate in a persistent closed loop, including the
world belief, slow and fast policy responsibilities, proposal representations,
feedback, interruption, replanning, and oracle-to-model substitution. This
document continues to own the models, perception, reconstruction, reasoning,
data, and model evaluation that implement those responsibilities.

### 1.1 Model Work Must Demonstrate Product Value

Prediction-origin plumbing, deterministic fixtures, stubs, safety rejection,
and oracle replay are supporting evidence. They are not ML capability and do not
solve the customer's autonomy problem by themselves.

Every model-backed capability begins with a business hypothesis. Examples
include reducing routine pane selection, eliminating manual site mapping,
reducing alignment corrections, increasing autonomous travel or safe reachable
panes, resolving exceptions with fewer expert interventions, reducing
unfinished panes, or decreasing simulated job time. The capability is compared
against:

1. the actual deterministic policy that could reasonably ship without it;
2. the model-backed policy in which the model materially owns the evaluated
   observation, decision, or action; and
3. an oracle upper bound that measures remaining headroom but is never reported
   as model performance.

A model is not preferred merely because it exists or matches an oracle on an
isolated metric. It must improve or extend a business-relevant outcome at
acceptable safety, intervention, latency, compute, and operating cost. If a
deterministic implementation performs as well, the deterministic implementation
remains the product candidate and the model result is reported honestly.

### 1.2 Stubs And Hybrids Cannot Satisfy Model Capability

A stub may prove only serialization, process lifetime, timeout, malformed
output, and origin-failure behaviour. It cannot satisfy perception, reasoning,
reconstruction, action, or integrated-autonomy acceptance.

A hybrid system identifies exactly what the model observes and owns, what the
deterministic system computes before and after it, and which downstream outcome
would change if the model output changed. A model that merely endorses a target,
route, trajectory, or decision already computed by deterministic code is not
the owner of that capability.

For evaluated model-backed operation, deterministic software may ground, bound,
authorize, execute, and record model output. It must not precompute every
substantive choice and leave the model only decorative participation.

### 1.3 Required Model Work-Package Record

Every ML implementation task and evaluation artifact identifies:

- the business problem and measurable policy outcome;
- exact responsibility and minimum model ownership;
- candidate model family, model provider, model/weight revision, license, and
  provenance;
- frozen/pretrained, prompted, adapter-trained, fine-tuned, or trained-from-
  scratch status;
- dataset, generator, label, split, calibration, and augmentation revisions;
- observation, context/history, target/label, and output/action representation;
- training objective, optimizer/adaptation method, checkpoint-selection rule,
  and random seeds where training occurs;
- checkpoint/weight digest and compatibility metadata;
- training and inference hardware, memory, batch, cadence, horizon, and measured
  latency/cost;
- deterministic baseline, oracle upper bound, model baselines, and ablations;
- confidence/uncertainty calibration and origin-failure behaviour;
- capability metrics plus downstream target, route, authorization, job, safety,
  intervention, and business effects; and
- the owning `DQA-*` data gate and any reopened/remediated source batch.

An implementation that cannot populate these fields is an exploratory probe,
not an accepted model capability.

### 1.4 Real-Model Probes Start With Contract Work

The first policy contracts are informed by early empirical probes using real
models or real hosted model responses, not only stubs. Small fixed scenes are
acceptable for probing output shape, latency, failure, data needs, and action
compatibility, but not for capability acceptance.

At minimum, early probes exercise a 2D perception candidate, a model-backed
3D/reconstruction candidate, a slow VLM/omnimodal decision, and a fast embodied
navigation or local-obstacle-response candidate. Mounted-cleaning probes end at
target and supervision evidence rather than actuator action. Probe failures are
expected evidence. They should cause
contract or data-plan revision before generalized infrastructure makes the
wrong assumptions expensive.

## 2. Product Context

The robot operates at customer sites near houses, vehicles, windows, garden
edges, people, hoses, debris, grass, rocks, steps, and uneven surfaces. It has:

- Wheeled chassis.
- Water-fed pole.
- Yaw base.
- Elevation actuator.
- Telescopic extension.
- Two front crane-style stabilizer legs for mast operation, with additional
  stabilization only if the measured envelope requires it.
- Multiple cameras.
- Local and remote human oversight.
- Future Raspberry Pi-class or equivalent onboard compute for streaming and
  gateway duties after software-only Python validation.

The AI/ML system should help the robot:

- Understand where it can drive.
- Understand where windows and panes are.
- Propose and refine alignment targets for a selected pane.
- Supervise deterministic cleaning through anomaly, visibility, contact, and
  completion evidence, including a single at-most-25% pane-local box and one-or-
  two repeat request for abnormal dirt, with `extra_scrub_required` for
  localized adhered contamination.
- Estimate completion.
- Avoid damaging customer property.
- Respect human instructions.
- Support remote operators with better context.
- Keep operation safe despite latency, uncertainty, and partial perception.

## 3. Scope

### In Scope

- Vision-Language-Action (VLA) mobility and local-obstacle-response experiments.
- Pointing/action models for target selection.
- 3D reconstruction and spatial world modeling.
- Semantic understanding of terrain, objects, windows, and obstacles.
- Segmentation and bounding-box detection where useful.
- Omnimodal/LLM-based asynchronous reasoning.
- Accident-prevention perception and motion gating.
- Data collection and evaluation strategy.

### Out Of Scope

- Low-level motor control loops.
- Firmware implementation.
- UI implementation.
- Cloud account management.
- Payment/subscription systems.
- Mechanical design details except where AI/ML needs explicit geometry or
  stability inputs.

## 4. AI/ML Architecture

The preferred architecture is layered. Start each responsibility with the
smallest real-model candidate that can test its business hypothesis, while also
evaluating the specialized 2D, model-backed 3D/reconstruction, slow-reasoning,
and fast-action paths required by the frozen operating slice. Experiments may
show that a candidate does not add product value, but that result is reported as
an honest rejection or triggers an explicit scope revision; it does not permit
the capability to disappear behind an oracle, stub, or deterministic helper.

For the software-only MVP, AI/ML implementation and orchestration are Python.
GPU-backed inference workers are deployed separately from the Python CPU runtime
monolith and return bounded model outputs; they do not directly execute Genesis
or control actuators. Edge packaging, Raspberry Pi integration, and native
deployment optimization are deferred until the Python reference workflow is
validated.

The software-only reference target is a fully autonomous end-to-end job inside a
validated simulated operating domain under human supervision. Supervision
provides visibility, pause, intervention, exception approval, and recovery; it
does not require routine human driving, target selection, alignment
confirmation, or per-pane completion confirmation.

```mermaid
flowchart TD
    Cameras["Robot cameras"] --> Perception["AI/ML perception and action proposal"]
    RobotState["Robot telemetry<br/>pose, pole extension, stabilizers, tank, battery"] --> Perception
    Human["Local / remote human instructions"] --> Reasoning["Async omnimodal reasoning"]
    Perception --> Proposal["Action / target proposal"]
    Reasoning --> Proposal
    Proposal --> SafetyGate["Deterministic safety gate<br/>stability, collision, permissions, latency"]
    SafetyGate --> Software["Robot software state machine"]
    Software --> Firmware["Firmware / actuators"]
    SafetyGate --> Reject["Reject / ask human / fallback manual"]
```

The model stack should produce bounded outputs:

- Target panes.
- Target points.
- Suggested next actions.
- Semantic labels.
- Traversability estimates.
- Stability-relevant estimates.
- Completion estimates.
- Human-readable warnings.

It should not directly command raw actuator power.

## 5. Capability Levels

### Level 0: Manual And Teleoperated Baseline

Before AI/ML controls anything, collect baseline data from manual operation:

- Camera feeds.
- Robot telemetry.
- Operator commands.
- Remote interventions.
- Cleaning outcomes.
- Faults and near misses.

This baseline is essential. It defines what skilled human behavior looks like
and gives data for later VLA, pointing, reconstruction, and verification work,
but it does not satisfy the autonomous software-only reference target.

### Level 1: Bounded VLA Mobility Action Streaming

One candidate implementation is that a VLA model observes robot video and
context, then streams useful bounded chassis-navigation actions outside mast
operation.

VLA means Vision-Language-Action: a model that can interpret visual input,
language instructions, and robot state, then propose actions.

Potential VLA action outputs:

- Drive forward slowly.
- Stop.
- Rotate chassis left/right.
- Respond to a local obstacle.
- Request reobservation, route replanning, or intervention.

These are proposals within `MOBILITY`. A model cannot make chassis driving and
mast operation valid simultaneously, bypass mast travel-state checks, or
declare a stabilizer safe merely from an image. Mode transitions and support-
load requirements remain deterministic firmware decisions. In
`MAST_OPERATION`, a model may propose target or supervision evidence but never
yaw, elevation, extension, contact, water, or brush-coverage actions.

Important constraint:

Even if VLA mobility action streaming appears good enough, the VLA should
produce bounded action proposals, not unchecked raw motor commands. The robot
software and firmware still enforce:

- Speed limits.
- State-machine validity.
- Stability margin.
- Collision constraints.
- Staleness/latency checks.
- Human approval policy.
- Emergency stop.

This path is evaluated for mobility only. It cannot replace the deterministic
mounted-cleaning executor even if its navigation results are strong.

### Level 2: Pointing / Goal Proposal Models

If bounded VLA mobility action streaming is insufficient, use models that point
to targets or propose structured goals. Candidate examples include systems in
the style of Perceptron MK1 or Gemini Robotics 1.6 if they can provide useful
action pointing or goal selection.

The model's job becomes:

- Identify the next window.
- Point to the target pane.
- Mark the safe approach region.
- Identify where the cleaning head should start.
- Identify an obstacle or forbidden region.
- Propose a stabilizer deployment condition.

The robot software then converts those outputs into deterministic motion plans
and safety checks.

This is likely safer and easier to debug than full continuous action streaming
because the output is more inspectable:

- Pixel target.
- 2D bounding box.
- 3D target if available.
- Confidence.
- Label.
- Suggested action.

### Level 3: 3D Reconstruction And Spatial World Model

If VLA or pointing is insufficient, build a 3D reconstruction of the local
environment.

This may be necessary for:

- Estimating terrain material, such as grass, paving, rocks, gravel, or mud.
- Understanding whether the chassis can drive safely.
- Defining exact window and pane positions.
- Estimating cleaning completion percentage more precisely.
- Avoiding steps, walls, cars, flowerbeds, and other obstacles.
- Planning stabilizer leg deployment without hitting property.
- Maintaining a persistent local map during the job.

Possible representations:

- Depth map.
- Point cloud.
- Occupancy grid.
- Signed distance field.
- Mesh.
- Gaussian splat representation.
- NeRF-like representation.
- Hybrid semantic 3D map.

NeRF is only one possible representation. For robot control, an explicit
occupancy or signed-distance representation may be more actionable than a
visually high-quality scene representation. The output should support collision
checking, traversability, and target localization, not just rendering.

### Level 4: Semantic Perception Enhancements

Segmentation and bounding-box models may be added to improve the world model and
action proposals.

Likely classes:

- Window.
- Pane.
- Window frame.
- Door.
- Wall.
- Grass.
- Paving.
- Gravel.
- Rock.
- Step.
- Car.
- Person.
- Animal/pet.
- Hose.
- Debris.
- Flowerbed.
- Stabilizer-safe ground.
- Stabilizer-unsafe obstacle.

These models can enhance:

- Window detection.
- Terrain classification.
- Obstacle avoidance.
- Accident prevention.
- Completion estimation.
- Human-readable explanations.

### Level 5: Async Omnimodal Reasoning

Some tasks require slower reasoning, not instantaneous control.

Examples:

- "Avoid the large step near the side path."
- "Do not clean the upper left window because it is open."
- "The customer said the back gate is stuck."
- "There is debris near the front wheel; avoid it."
- "Do not deploy stabilizer legs near the parked car."
- "Clean the front upstairs windows first, then wait for the operator."

An LLM or omnimodal model can process:

- Human text instructions.
- Human voice instructions.
- Camera images.
- Job notes.
- Remote supervisor messages.
- Site history.
- Robot state.
- Detected objects and hazards.

Its output should be a structured operating constraint or plan, not raw motion:

- Forbidden zones.
- Standing mission constraint to remain on site, plus structured semantic
  site-exit/no-go boundaries derived from 3D reconstruction.
- Priority windows.
- Required confirmations.
- Operator reminders.
- Natural-language explanation.
- Suggested next task.

Async reasoning can run slower than real-time control. It should influence
mission policy and operator guidance, while low-level control remains
deterministic.

## 6. Core AI/ML Workflows

### 6.1 Window And Pane Detection

Goal:

Identify candidate windows and panes from chassis, elevated, and cleaning-head
camera views.

Outputs:

- Window bounding box.
- Pane bounding boxes.
- Confidence.
- Camera source.
- Timestamp.
- Optional target priority.
- Optional "do not clean" flags, such as open window or obstructed pane.

Initial implementation:

- Use VLA or pointing model to propose target panes.
- Add bounding-box/segmentation model only if VLA output is inconsistent or hard
  to validate.

Acceptance direction:

- The system should reliably identify a target pane well enough for a human to
  confirm it.
- Fully autonomous pane selection can come later.

### 6.2 Terrain And Traversability Estimation

Goal:

Estimate whether the chassis can drive near the target window without getting
stuck, tipping, or entering unsafe terrain.

Inputs:

- Front/rear chassis cameras.
- Elevated camera.
- IMU/tilt state.
- Wheel slip or motor current if available.
- Physical mobility profile and attached/detached mast swept envelope.
- Local proximity/clearance state where available.
- Model-derived semantic stay/no-go regions, boundary margin, semantic
  confidence, and localization confidence/freshness.
- Optional 3D reconstruction.

Outputs:

- Terrain class.
- Traversability score.
- Hazard labels.
- Suggested avoid zones.
- Human-readable warning.
- Narrow-corridor clearance/centering suggestion and a detach-mast
  recommendation when the attached sweep is not viable.
- Site-boundary warning or manual-transit-required result; never a model
  authorization to cross the boundary autonomously.

Key classes:

- Paving: likely safe.
- Concrete/tarmac: likely safe.
- Short grass: possibly safe but requires testing.
- Wet grass: risk.
- Gravel/rocks: risk depending size and wheel design.
- Step/kerb: likely blocked unless within known threshold.
- Mud/soft ground: likely blocked.

The model should be conservative. When uncertain, it should ask for human
confirmation or require manual driving.

Narrow side-passage traversal is a frequent target workflow, provisionally
expected on approximately 50% of residential jobs. AI/ML may identify gate
posts, downpipes, turns, clearance constraints, and the transition from private
passage/driveway to public or neighbouring space, but v1 traversal should remain
locally supervised. Deterministic software enforces the `NARROW_PASSAGE` profile
and semantic no-go geometry and stops on uncertainty; model output cannot
override that stop.

### 6.3 Cleaning-Head Alignment

Goal:

Move from approximate window targeting to a safe cleaning-head start position.

Inputs:

- Elevated camera.
- Cleaning-head camera.
- Pole extension/yaw/elevation telemetry.
- Target pane proposal.
- Optional 3D target.

Outputs:

- Target start point.
- Suggested approach vector.
- Confidence.
- Required human confirmation flag.
- Unsafe contact warning if needed.

The model can suggest where to align. Software and firmware handle the movement
with speed limits, force/contact constraints, and abort behavior.

### 6.4 Cleaning Completion Estimation

Goal:

Estimate what percentage of the selected pane/window has been cleaned.

Possible methods:

- Motion-path coverage estimate from actuator telemetry.
- Visual coverage estimate from camera.
- 3D/pane geometry estimate from reconstruction.
- Hybrid of path coverage and visual confirmation.

The 3D reconstruction path may improve completion estimates because it can
define pane geometry more precisely and track which surface regions were reached
by the cleaning head.

Outputs:

- Per-pane completion percentage.
- Completed/needs second pass/skipped.
- Confidence.
- Coverage gaps if known.

This should be treated as an estimate, not a guarantee, until real-world
cleaning quality is validated.

### 6.5 Human Instruction Understanding

Goal:

Convert human instructions into structured constraints and task state.

Examples:

- "Do not go onto the grass."
- "Avoid the car."
- "Clean only upstairs windows."
- "Skip the open window."
- "Stop if the hose snags."

Outputs:

- Constraint object.
- Affected area or target.
- Priority.
- Expiry or scope.
- Confirmation request if ambiguous.

The model should ask for clarification when an instruction could be unsafe or
ambiguous.

## 7. Accident Prevention

### 7.1 Core Rule

The robot should deterministically avoid actions that can damage property or
injure people. AI/ML can detect objects and propose hazard regions, but
execution should be gated by explicit collision and exclusion checks.

### 7.2 Protected Objects And Zones

Important protected classes:

- People.
- Cars.
- Doors.
- Windows not selected for cleaning.
- Fragile frames.
- Outdoor lights.
- Electrical fixtures.
- Garden furniture.
- Flowerbeds.
- Hoses and cables.
- Pets.
- Walls and gutters.
- Steps and drops.
- Public roads and footpaths outside the inferred semantic work region.
- Neighbouring property and site exits.

The system should create exclusion zones around protected objects. The exclusion
margin should depend on object type and action:

- Driving near a car needs one margin.
- Swinging a pole near a car needs a larger swept-volume check.
- Deploying a stabilizer leg near a car needs a leg-path check.

### 7.3 Stabilizer Leg Accident Prevention

The stabilizer legs are a specific hazard. A bad deployment could hit a parked
car, wall, garden edge, or customer's property.

Before deploying any stabilizer leg, software should check:

- Proposed foot location.
- Full swept path of the leg, including the provisional `30-45°` forward-outward
  deployment geometry and selected extension length.
- Detected obstacles in that swept volume.
- Ground suitability at the foot location.
- Human confirmation if visibility is poor.

If the system cannot see or infer the leg deployment area, it should not deploy
automatically. It should ask the local operator to inspect or manually approve.

### 7.4 Pole And Brush Collision Prevention

The water-fed pole and cleaning head need collision checks against:

- Window frames.
- Vents.
- Open windows.
- Gutters.
- Lights.
- Cars.
- Walls and corners.
- People.

For early versions, the system can be conservative:

- Move slowly near glass.
- Require human confirmation for close contact.
- Abort on unexpected force/load.
- Keep larger margins unless the operator narrows them.

### 7.5 Debris, Steps, And Terrain Hazards

An omnimodal model can flag hazards like:

- Large step.
- Debris.
- Hose snag.
- Loose rocks.
- Wet grass.
- Narrow side path.

Those hazards should become structured constraints:

- `avoid_zone`.
- `manual_drive_required`.
- `do_not_deploy_leg`.
- `reduce_speed`.
- `skip_window`.
- `site_boundary` / `manual_transit_required`.

## 8. Model And Data Strategy

### 8.1 Data Sources

Data should come from:

- Manual teleoperation sessions.
- Field trials.
- Simulation in Genesis.
- Synthetic camera views.
- Human-labeled windows, panes, cars, grass, rocks, steps, and debris.
- Robot telemetry.
- Remote supervisor interventions.
- Failed attempts and near misses.

### 8.2 Data To Capture

Capture:

- Camera frames or clips by role.
- Robot state.
- Pole yaw/elevation/extension.
- Stabilizer state.
- Tank state.
- Tilt state.
- Battery state.
- Commands.
- AI/ML proposals.
- Human approvals/rejections.
- Faults.
- Cleaning pass result.
- Completion estimate.
- Operator notes.

Privacy policy should be decided before broad customer-site collection. By
default, avoid storing more customer-site video than necessary.

### 8.3 Labeling Priorities

Initial labels:

- Window.
- Pane.
- Car.
- Person.
- Grass.
- Paving.
- Gravel/rock.
- Step/drop.
- Debris.
- Stabilizer-safe area.
- Stabilizer-unsafe area.
- Cleaned/not-cleaned pane region if available.

Labels should be tied to robot state where possible. For example, a window
bounding box is more valuable if associated with pole position, cleaning
attempt, and outcome.

## 9. AI/ML Acceptance Criteria

The first AI/ML prototype is acceptable when:

- It can consume selected robot camera frames and robot state.
- It can propose at least one useful target or action in a structured format.
- It includes confidence and timestamp metadata.
- Low-confidence or stale output is rejected, skipped, stopped, or sent for
  human intervention according to policy.
- The software safety gate can reject outputs that violate stability or
  collision constraints.
- The system can flag protected objects such as cars or people as avoid regions.
- Stabilizer leg deployment is blocked when the leg path is unknown or
  obstructed.
- Integrated with the runtime and Genesis, it supports completion of a
  representative end-to-end autonomous simulated job under human supervision
  without routine human driving or per-pane confirmation.
- If required AI/ML output is unavailable or rejected, the robot stops safely or
  enters manual fallback and records the autonomous job as incomplete.

This first-job gate proves integration only. It is not the P0 policy result.

### 9.1 P0 Model-Backed Reliability And Qualification

The combined paper-faithful model-backed variant must ultimately achieve at
least 90% successful autonomous completion overall and in every mandatory
operating-domain stratum under the PRD and robotic-policy attempt semantics.
Qualification uses at least 100 unique completion-eligible held-out jobs, at
least 20 eligible attempts per mandatory stratum, and a separate challenge
suite. Zero executed critical safety failures are permitted across completion
and challenge runs.

ML development therefore continues after integration:

1. Run frozen candidate revisions on development and validation suites.
2. Reconcile every failure to the active model and prediction-origin
   ownership, upstream data revision, downstream policy decision, and terminal
   job outcome.
3. When data is inadequate, repair and regenerate the earliest source through
   its `DQA-*` gate rather than adapting around the defect.
4. When data is adequate, create an owned model/prompt/training/checkpoint,
   policy, integration, runtime, or evaluation remediation batch.
5. Rerun capability gates and all affected regression slices after every
   remediation; do not validate only on the originally failing examples.
6. Enter sealed qualification only after the frozen combined candidate achieves
   at least 90% observed success overall and per mandatory stratum on current
   development and validation reports with zero critical safety failures.

The final suite is never training, prompt-selection, calibration, threshold, or
checkpoint-selection data. If sealed qualification fails, its immutable result
is published and retained, the suite becomes regression data, work returns to
the earliest owner through M21, and a future candidate uses a fresh
preregistered suite. Selective retries, oracle completion of missing model
fields, human rescue, seed removal, and post-result eligibility changes are
prohibited.

### 9.2 Reliability Learning Loop

Integrated evaluation must produce training and engineering signal rather than
only a scalar success rate. Every failed attempt is joined to observations,
belief revisions, model inputs/outputs, uncertainty, proposal/authorization/
execution records, job transitions, and task-oracle truth. It receives a
primary and contributing failure classification that identifies whether the
earliest repair belongs to:

- scenario generation, rendering, labels, calibration, or data plumbing;
- 2D perception, 3D grounding, reconstruction, association, or localization;
- terrain, completion, wind/contact, hose, water, or resource estimation;
- slow reasoning, fast embodied action, prompting, adaptation, or checkpoint
  selection;
- deterministic policy, runtime integration, authorization, or recovery; or
- evaluation eligibility, denominator, logging, or statistical code.

When the data is inadequate, the owning `DQA-*` gate reopens and dependent
checkpoints/results are invalidated. When adequate data exposes capability
underperformance, the owning model work package changes data, objective,
adaptation, architecture, prompt, representation, checkpoint, or inference
configuration and records an ablation against the prior candidate. Moving the
substantive decision back into deterministic code is not model remediation.

M21 repeats training/development/validation cycles until a frozen candidate
achieves at least 90% overall and per mandatory stratum. M22 is sealed: no
training, prompt selection, checkpoint selection, threshold tuning, or failure
filtering may use its outcomes. A failed M22 suite becomes regression evidence;
after remediation, the next qualification uses a fresh held-out suite.

## 10. Implementation Phases

### Phase A0: Data-Capture Baseline

- Consume the M9 environment factory, calibrated observation channels,
  policy/training/evaluator truth separation, raw episode records, population
  catalog, and `DQA-9` source audit rather than creating a second
  simulation-data boundary inside model code.
- Run simulated manual/teleoperated sessions and use already available data
  where applicable.
- Store camera, telemetry, commands, and outcomes.
- Define data schema.
- Defer new physical field-data collection and its product privacy workflow to
  P2.

### Phase A1: VLA Experiment

- Stream selected camera feed and robot state to a VLA-style model.
- Ask it to propose bounded mobility or local-obstacle-response actions.
- Route actions through software safety gate.
- Compare proposals to human operator actions.
- Decide whether bounded VLA mobility action streaming is viable.
- Keep mounted alignment and cleaning actuator execution outside this
  experiment.

### Phase A2: Pointing / Goal Proposal Experiment

- Test Perceptron MK1-style or Gemini Robotics-style pointing/action proposal.
- Return target pane or target point.
- Route normal-confidence targets through deterministic safety and stability
  gates; request human confirmation only where the exception policy requires it.
- Convert target into deterministic robot action.
- Evaluate repeatability and operator trust.

### Phase A3: Semantic Perception

- Add detection/segmentation for windows, panes, cars, people, grass, rocks,
  steps, and debris.
- Use outputs to improve safety gates and operator context.
- Evaluate false positives/false negatives in field-like conditions.

### Phase A4: 3D Reconstruction

- Build local spatial model from robot cameras.
- Evaluate representation choices: point cloud, occupancy grid, SDF, mesh,
  NeRF-like, Gaussian splats, or hybrid.
- Use the model for window position, obstacle geometry, traversability, and
  completion estimate.

### Phase A5: Integrated Autonomous Simulation

- Integrate site reconstruction, semantic boundary inference, navigation, window
  sequencing, alignment, cleaning execution, completion handling, and
  deterministic safety/stability gates in Genesis.
- Complete a representative end-to-end autonomous simulated job under human
  supervision without routine driving, target selection, or per-pane
  confirmation.
- Measure intervention rate, autonomous completion rate, unsafe-proposal
  rejection, latency, and failure modes.
- Iterate over development and validation failures until the combined
  model-backed candidate achieves at least 90% successful autonomous completion
  overall and in every mandatory stratum with zero executed critical safety
  failures.
- Execute a fresh sealed qualification suite of at least 100 completion-eligible
  jobs exactly once per frozen candidate; route a failed qualification back to
  reliability work and use a new held-out suite for any later attempt.

### Phase A6: Async Reasoning

- Add omnimodal reasoning for human instructions and environmental constraints.
- Convert instructions into structured constraints.
- Show reasoning outputs to local/remote operators.
- Keep real-time motion authority outside the LLM.

### P2 Phase A7: Integrated Physical Field Pilot

- Run AI/ML in supervised mode only.
- Measure intervention rate.
- Measure completion estimate accuracy.
- Measure unsafe proposal rejection rate.
- Measure latency.
- Measure operator trust.
- Use logs to decide which AI/ML layer deserves more investment.

## 11. Open Questions

1. Is bounded VLA action streaming useful enough for supervised mobility and
   local obstacle response, or should navigation remain geometric/model-hybrid?
2. Which VLA or pointing model should be tested first?
3. What is the minimum acceptable confidence for autonomous alignment
   suggestions?
4. What latency budget is acceptable for VLA proposals?
5. What 3D representation is most useful for control: occupancy, SDF, mesh,
   NeRF-like, Gaussian splats, or hybrid?
6. What terrain classes are needed for the first Irish residential pilot?
7. How should wind be estimated before a dedicated wind sensor exists?
8. What stability margin is required before cleaning at full extension?
9. What protected-object margin should be used around cars and people?
10. What customer-site image/video retention policy is acceptable?
11. How accurate must completion percentage be to be commercially useful?
12. Which operating-envelope variables should the AI/ML stack estimate versus
    receive from deterministic sensors or configuration: slope, surface type,
    brush force, wind/load, tank level, support state, and pole pose?
13. What real-world data is needed to validate terrain classification for
    paving, gravel, grass, wet grass, kerbs, steps, and garden-edge conditions?
14. What false-positive and false-negative rates are acceptable for
    protected-object detection before allowing AI-assisted movement near cars,
    people, and stabilizer deployment zones?
15. Which 3D reconstruction, semantic perception, reasoning, and localization
    outputs can automatically infer the site boundary without operator mapping,
    and how are uncertain or erroneous outputs prevented from authorizing
    autonomous site exit?
