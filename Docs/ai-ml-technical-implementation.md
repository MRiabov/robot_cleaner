# AI/ML Technical Implementation

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](./PRD.md)
Hardware companion: [Hardware Technical Implementation](./hardware-technical-implementation.md)
Software companion: [Software Technical Implementation](./software-technical-implementation.md)

## 1. Purpose

This document defines the AI/ML implementation direction for the window-cleaning robot. It covers perception, action proposal, reasoning, world modeling, stability estimation, accident prevention, data collection, and simulation verification.

The software document defines the robot runtime and safety integration. This AI/ML document defines what intelligence components may produce, how they should be evaluated, and how they should be constrained before any output reaches physical hardware.

The central design principle is:

AI/ML may propose actions, targets, interpretations, and plans. Deterministic robot software and firmware decide whether those outputs are safe, current, authorized, and executable.

## 2. Product Context

The robot operates at customer sites near houses, vehicles, windows, garden edges, people, hoses, debris, grass, rocks, steps, and uneven surfaces. It has:

- Wheeled chassis.
- Water-fed pole.
- Yaw base.
- Elevation actuator.
- Telescopic extension.
- Two front crane-style stabilizer legs for mast operation, with additional stabilization only if the measured envelope requires it.
- Multiple cameras.
- Local and remote human oversight.
- Raspberry Pi-class onboard compute for streaming and gateway duties.

The AI/ML system should help the robot:

- Understand where it can drive.
- Understand where windows and panes are.
- Align the water-fed pole to a selected pane.
- Execute or supervise cleaning actions.
- Estimate completion.
- Avoid damaging customer property.
- Respect human instructions.
- Support remote operators with better context.
- Keep operation safe despite latency, uncertainty, and partial perception.

## 3. Scope

### In Scope

- Vision-Language-Action (VLA) control experiments.
- Pointing/action models for target selection.
- 3D reconstruction and spatial world modeling.
- Semantic understanding of terrain, objects, windows, and obstacles.
- Segmentation and bounding-box detection where useful.
- Omnimodal/LLM-based asynchronous reasoning.
- Deterministic stability computation with ML-estimated inputs where appropriate.
- Accident-prevention perception and motion gating.
- Simulation verification using Genesis.
- Data collection and evaluation strategy.

### Out Of Scope

- Low-level motor control loops.
- Firmware implementation.
- UI implementation.
- Cloud account management.
- Payment/subscription systems.
- Mechanical design details except where AI/ML needs explicit geometry or stability inputs.

## 4. AI/ML Architecture

The preferred architecture is layered. Start with the simplest model path that works in the real environment, then add spatial reconstruction and specialized perception only when experiments show that direct action or pointing is insufficient.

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

This baseline is essential. It defines what skilled human behavior looks like and gives data for later VLA, pointing, reconstruction, and verification work.

### Level 1: Direct VLA Action Streaming

The ideal implementation is that a VLA model can observe robot video and context, then stream useful robot actions.

VLA means Vision-Language-Action: a model that can interpret visual input, language instructions, and robot state, then propose actions.

Potential VLA action outputs:

- Drive forward slowly.
- Stop.
- Rotate chassis left/right.
- Align toward the selected window.
- Raise pole.
- Extend pole.
- Move cleaning head toward target.
- Start cleaning pass.
- Pause and ask for confirmation.

These are proposals within the current physical motion mode. A model cannot make chassis driving and mast operation valid simultaneously, bypass the mast travel-state checks, or declare a stabilizer safe merely from an image. Mode transitions and support-load requirements remain deterministic firmware decisions.

Important constraint:

Even if VLA action streaming appears good enough, the VLA should produce bounded action proposals, not unchecked raw motor commands. The robot software and firmware still enforce:

- Speed limits.
- State-machine validity.
- Stability margin.
- Collision constraints.
- Staleness/latency checks.
- Human approval policy.
- Emergency stop.

This path should be tested first because it may reduce engineering complexity. If it works reliably enough for supervised operation, it may avoid building a full custom perception and planning stack immediately.

### Level 2: Pointing / Goal Proposal Models

If direct VLA action streaming is insufficient, use models that point to targets or propose structured goals. Candidate examples include systems in the style of Perceptron MK1 or Gemini Robotics 1.6 if they can provide useful action pointing or goal selection.

The model's job becomes:

- Identify the next window.
- Point to the target pane.
- Mark the safe approach region.
- Identify where the cleaning head should start.
- Identify an obstacle or forbidden region.
- Propose a stabilizer deployment condition.

The robot software then converts those outputs into deterministic motion plans and safety checks.

This is likely safer and easier to debug than full continuous action streaming because the output is more inspectable:

- Pixel target.
- 2D bounding box.
- 3D target if available.
- Confidence.
- Label.
- Suggested action.

### Level 3: 3D Reconstruction And Spatial World Model

If VLA or pointing is insufficient, build a 3D reconstruction of the local environment.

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

NeRF is only one possible representation. For robot control, an explicit occupancy or signed-distance representation may be more actionable than a visually high-quality scene representation. The output should support collision checking, traversability, and target localization, not just rendering.

### Level 4: Semantic Perception Enhancements

Segmentation and bounding-box models may be added to improve the world model and action proposals.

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
- Standing mission constraint to remain on site, plus structured semantic site-exit/no-go boundaries derived from 3D reconstruction.
- Priority windows.
- Required confirmations.
- Operator reminders.
- Natural-language explanation.
- Suggested next task.

Async reasoning can run slower than real-time control. It should influence mission policy and operator guidance, while low-level control remains deterministic.

## 6. Core AI/ML Workflows

### 6.1 Window And Pane Detection

Goal:

Identify candidate windows and panes from chassis, elevated, and cleaning-head camera views.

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
- Add bounding-box/segmentation model only if VLA output is inconsistent or hard to validate.

Acceptance direction:

- The system should reliably identify a target pane well enough for a human to confirm it.
- Fully autonomous pane selection can come later.

### 6.2 Terrain And Traversability Estimation

Goal:

Estimate whether the chassis can drive near the target window without getting stuck, tipping, or entering unsafe terrain.

Inputs:

- Front/rear chassis cameras.
- Elevated camera.
- IMU/tilt state.
- Wheel slip or motor current if available.
- Physical mobility profile and attached/detached mast swept envelope.
- Local proximity/clearance state where available.
- Model-derived semantic stay/no-go regions, boundary margin, semantic confidence, and localization confidence/freshness.
- Optional 3D reconstruction.

Outputs:

- Terrain class.
- Traversability score.
- Hazard labels.
- Suggested avoid zones.
- Human-readable warning.
- Narrow-corridor clearance/centering suggestion and a detach-mast recommendation when the attached sweep is not viable.
- Site-boundary warning or manual-transit-required result; never a model authorization to cross the boundary autonomously.

Key classes:

- Paving: likely safe.
- Concrete/tarmac: likely safe.
- Short grass: possibly safe but requires testing.
- Wet grass: risk.
- Gravel/rocks: risk depending size and wheel design.
- Step/kerb: likely blocked unless within known threshold.
- Mud/soft ground: likely blocked.

The model should be conservative. When uncertain, it should ask for human confirmation or require manual driving.

Narrow side-passage traversal is a frequent target workflow, provisionally expected on approximately 50% of residential jobs. AI/ML may identify gate posts, downpipes, turns, clearance constraints, and the transition from private passage/driveway to public or neighbouring space, but v1 traversal should remain locally supervised. Deterministic software enforces the `NARROW_PASSAGE` profile and semantic no-go geometry and stops on uncertainty; model output cannot override that stop.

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

The model can suggest where to align. Software and firmware handle the movement with speed limits, force/contact constraints, and abort behavior.

### 6.4 Cleaning Completion Estimation

Goal:

Estimate what percentage of the selected pane/window has been cleaned.

Possible methods:

- Motion-path coverage estimate from actuator telemetry.
- Visual coverage estimate from camera.
- 3D/pane geometry estimate from reconstruction.
- Hybrid of path coverage and visual confirmation.

The 3D reconstruction path may improve completion estimates because it can define pane geometry more precisely and track which surface regions were reached by the cleaning head.

Outputs:

- Per-pane completion percentage.
- Completed/needs second pass/skipped.
- Confidence.
- Coverage gaps if known.

This should be treated as an estimate, not a guarantee, until real-world cleaning quality is validated.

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

The model should ask for clarification when an instruction could be unsafe or ambiguous.

## 7. Stability System

### 7.1 Design Principle

Stability should be deterministic and interpretable. ML can estimate inputs, but the stability decision should be computed by an explicit real-time model wherever possible.

The stability system should answer:

- Is the current pose safe?
- Is the proposed motion safe?
- Are the baseline two front stabilizers carrying sufficient load, and are additional support or tighter motion limits required?
- Is the current wind/load condition too risky?
- What is the remaining stability margin?

### 7.2 Inputs

Stability computation should use:

- Pole extension length.
- Mast extension mechanism state, including pneumatic pressure/valve state or internal-cable tension/position where available.
- Yaw angle.
- Elevation angle.
- Cleaning-head mass.
- Selected mast architecture and extension-dependent mass distribution, including the approximately `1.5 kg` unpowered-pole reference, `5 kg` quoted mechanical-cable case, and `8 kg` pessimistic mechanical-mast case during feasibility evaluation.
- Chassis orientation and slope.
- Tank fill estimate.
- Battery and component mass positions.
- Stabilizer leg state.
- Measured stabilizer and wheel/support loads where instrumented.
- Physical motion mode, mast/head mobility-safe state, and parking-brake/drive-hold state.
- Wheel/support contact state where available.
- Estimated brush contact force.
- Mean/gust wind vector, uncertainty, and freshness where available.
- Measured mast/support-load disturbance used to validate or override the wind estimate.
- Mast-tip thrust-assist state where fitted: commanded/estimated thrust vector, available authority, power margin, response freshness, and fault state.
- Hose drag if detectable or approximated.
- Chassis acceleration.

ML-estimated inputs may include:

- Wind estimate from visual motion, weather feed, or IMU disturbance.
- Terrain/support quality.
- Contact force proxy.
- Hose snag likelihood.

But the final decision should be explicit:

- Compute center of mass.
- Compute support polygon.
- Compute overturning moment.
- Compute allowable reach/load.
- Compute safety margin.
- Reject or pause if margin is below threshold.

### 7.3 Outputs

Stability system outputs:

- `stable_now`: boolean.
- `safe_to_move`: boolean.
- `safe_to_clean`: boolean.
- `required_support`: baseline front legs / additional or wider support / manual confirmation.
- `max_extension_allowed`.
- `max_yaw_allowed`.
- `max_elevation_allowed`.
- `stability_margin`.
- `reason`.

These outputs should be visible to software and, where useful, to the operator.

### 7.4 Real-Time Requirements

The stability loop should be fast enough to respond to pole movement and unexpected loads. It does not need to be a neural model. It should run locally and fail closed.

Suggested behavior:

- Recompute stability whenever extension, yaw, elevation, stabilizer state, tilt, or tank level changes.
- Recompute during cleaning motion.
- Stop or pause if sensor data becomes stale.
- Use conservative defaults if an ML-estimated input is unavailable.
- Reject all chassis drive proposals outside `MOBILITY` and all mast-operation proposals until stationary support preconditions have been confirmed locally.

This prevents a cloud model or VLA delay from becoming a stability hazard.

## 8. Accident Prevention

### 8.1 Core Rule

The robot should deterministically avoid actions that can damage property or injure people. AI/ML can detect objects and propose hazard regions, but execution should be gated by explicit collision and exclusion checks.

### 8.2 Protected Objects And Zones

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

The system should create exclusion zones around protected objects. The exclusion margin should depend on object type and action:

- Driving near a car needs one margin.
- Swinging a pole near a car needs a larger swept-volume check.
- Deploying a stabilizer leg near a car needs a leg-path check.

### 8.3 Stabilizer Leg Accident Prevention

The stabilizer legs are a specific hazard. A bad deployment could hit a parked car, wall, garden edge, or customer's property.

Before deploying any stabilizer leg, software should check:

- Proposed foot location.
- Full swept path of the leg, including the provisional `30-45°` forward-outward deployment geometry and selected extension length.
- Detected obstacles in that swept volume.
- Ground suitability at the foot location.
- Human confirmation if visibility is poor.

If the system cannot see or infer the leg deployment area, it should not deploy automatically. It should ask the local operator to inspect or manually approve.

### 8.4 Pole And Brush Collision Prevention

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

### 8.5 Debris, Steps, And Terrain Hazards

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

## 9. Model And Data Strategy

### 9.1 Data Sources

Data should come from:

- Manual teleoperation sessions.
- Field trials.
- Simulation in Genesis.
- Synthetic camera views.
- Human-labeled windows, panes, cars, grass, rocks, steps, and debris.
- Robot telemetry.
- Remote supervisor interventions.
- Failed attempts and near misses.

### 9.2 Data To Capture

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

Privacy policy should be decided before broad customer-site collection. By default, avoid storing more customer-site video than necessary.

### 9.3 Labeling Priorities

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

Labels should be tied to robot state where possible. For example, a window bounding box is more valuable if associated with pole position, cleaning attempt, and outcome.

## 10. Simulation And Verification

### 10.1 Genesis Simulator

Use Genesis simulator for verification and iteration before risky real-world tests.

Wind is a high-priority, field-trial-blocking simulation axis. The first simulator does not need CFD; it should apply equivalent distributed forces along the mast plus concentrated brush/camera-head loads using realistic mean, gust, direction, timing, uncertainty, and latency profiles.

Simulation should cover:

- Chassis movement near house terrain.
- Narrow side-gate and passage traversal with attached/detached mast, constrained steering, protrusions, cross-slope, and clearance uncertainty.
- Grass, rocks, paving, gravel, steps, and kerbs.
- Pole extension and cleaning-head contact.
- Stabilizer leg deployment.
- Front-leg angle/extension variants across the provisional `30-45°` forward-outward support geometry.
- Cars and protected obstacles.
- Steady and unstable lateral wind/load disturbance, including street-channelled flow, gust rise/duration, repeated gusts, and rapid direction changes.
- Hose drag approximations.
- Sensor latency.
- Network latency.
- Camera occlusion or degraded visibility.

The simulator does not need perfect photorealism at first. It needs to expose failure modes and let the team test safety logic under realistic timing and geometry.

### 10.2 Paired CAD And Dynamics Models

Maintain two coordinated robot representations with different responsibilities:

1. **CAD assembly:** the engineering authority for manufacturable geometry, packaging, interfaces, clearances, part revisions, and drawings.
2. **Derived dynamics model:** the simulation authority for link/joint topology, joint axes and limits, mass, center of mass, inertia, actuator limits, collision geometry, contact parameters, and named sensor/tool frames.

Genesis supports articulated rigid-body loading from both [URDF/Xacro](https://genesis-world.readthedocs.io/en/latest/api_reference/options/morph/file_morph/urdf.html) and [MJCF](https://genesis-world.readthedocs.io/en/latest/api_reference/options/morph/file_morph/mjcf.html). Select one canonical dynamics format after a small import and contact-stability spike; do not maintain independent URDF and MJCF models by hand. URDF/Xacro is the initial interoperability candidate, while MJCF should also be evaluated for simulation-specific expressiveness. Both formats can describe primitive collision geometry, so numerical robustness is expected to depend more on collision shapes, inertial data, contact parameters, and solver configuration than on the file extension alone. The decision must account for the Genesis behavior and limitations of the versions actually pinned by the project.

Derive dimensions, frame transforms, and visual geometry from CAD wherever the export is reliable, then deliberately simplify the physics representation. The dynamics model should not use detailed CAD meshes as its default collision representation. Prefer boxes, cylinders, spheres, and other simple supported primitives, with small convex approximations only where primitives are inadequate. Detailed CAD-derived meshes may remain as non-colliding visual geometry. This separation is expected to improve contact robustness, simulation speed, and parameter control, but the benefit must be verified in the Genesis spike rather than assumed.

The two models may intentionally differ in geometric detail, but not silently in behaviorally important parameters. Keep a versioned derivation manifest or equivalent export configuration containing stable link/joint/frame names and the source revision. At minimum, automated parity checks should compare:

- Overall dimensions and coordinate conventions.
- Link/joint hierarchy, joint origins, axes, directions, travel limits, and zero poses.
- Total and per-link mass, center of mass, and inertia tensor against CAD estimates and later physical measurements.
- Wheel radius/track, stabilizer contact points and deployment geometry, mast stage lengths, and cleaning-head tool-center frame.
- Contracted, partial, and full-extension poses and the resulting support polygon and center of mass.
- Actuator effort, velocity, acceleration, and other limits used by simulation and deterministic safety software.
- Visual-mesh and collision-primitive transforms.

Any manually tuned simulation-only parameter or geometry simplification must be documented with its reason and calibration evidence. Simulation runs used for design or field-trial gates should record the CAD revision, dynamics-model revision, Genesis version/configuration, and parameter-set revision so results are reproducible.

### 10.3 Real-World Latency Requirements

Verification must include real-world latency, not ideal local-loop assumptions.

Latency sources:

- Camera exposure.
- Frame capture.
- Encoding.
- Local network.
- Cellular uplink.
- Cloud inference.
- Remote supervisor UI.
- Command return path.
- Robot-agent processing.
- Firmware command cycle.
- Actuator response.

For any action path, define whether it is:

- Real-time local control.
- Remote-assisted control.
- AI/ML proposal.
- Async reasoning.

Only real-time local control should be allowed to depend on tight latency. Remote AI/ML should propose bounded targets or plans, not require sub-frame control authority.

### 10.4 Scenario Suite

Minimum simulation scenarios:

- Clean normal upstairs pane on flat paving.
- Traverse the provisional `0.8 m` narrow-passage case with the mast contracted at its validated elevated travel pose, including a gate-post protrusion and a stop/reverse decision.
- Clean pane with car parked near stabilizer zone.
- Drive near grass edge.
- Detect large step and avoid it.
- Detect debris near chassis path.
- Pole extended with wind disturbance.
- Partial and full extension under lateral ramp/step gusts, repeated gusts, direction reversal, and turbulent street-channel profiles.
- Lateral gust combined with sudden brush-contact loss and a commanded pause/retraction.
- Heavy-mast cases with optional mast-tip upward unloading, lateral counterforce, and combined/vectoring thrust, including the thrust unit's added tip mass and drag.
- Partial thrust, saturation, delayed or incorrect response, and sudden total thrust loss at the least favorable point in a lateral gust; verify that deterministic safety logic preserves the validated failure margin and recovery trajectory.
- Wind estimate delayed, stale, or under-reading while mast/support load sensing detects the actual disturbance.
- Hose drag from side.
- Low-confidence window detection.
- Poor camera visibility from water spray.
- Remote latency spike.
- Network loss during assisted alignment.
- Autonomous or remote-assisted trajectory attempts to leave the inferred semantic site region.
- Localization confidence degrades near a driveway exit or public footpath and the robot must stop inside the boundary buffer.
- Rare reach case remains blocked until local manual transit occurs and the system automatically reconstructs a valid new semantic work region.
- Stabilizer leg proposed into obstacle.
- Cleaning-head force spike near frame.

### 10.5 Hardware-In-The-Loop

As the prototype matures, run hardware-in-the-loop tests:

- Real robot agent.
- Real firmware or motor controller.
- Simulated camera/perception inputs.
- Simulated actuator loads.
- Simulated latency.
- Simulated faults.

This allows verification of safety gating before running high-risk physical tests.

## 11. AI/ML Acceptance Criteria

The first AI/ML prototype is acceptable when:

- It can consume selected robot camera frames and robot state.
- It can propose at least one useful target or action in a structured format.
- It includes confidence and timestamp metadata.
- Low-confidence or stale output is rejected or sent for human confirmation.
- The software safety gate can reject outputs that violate stability or collision constraints.
- The stability computation is deterministic and interpretable.
- The system can flag protected objects such as cars or people as avoid regions.
- Stabilizer leg deployment is blocked when the leg path is unknown or obstructed.
- Genesis simulation can replay representative scenarios with realistic latency settings.
- The robot can fall back to manual operation if AI/ML output is unavailable or rejected.

## 12. Implementation Phases

### Phase A0: Data-Capture Baseline

- Run manual/teleoperated sessions.
- Store camera, telemetry, commands, and outcomes.
- Define data schema.
- Define privacy policy for field data.

### Phase A1: VLA Experiment

- Stream selected camera feed and robot state to a VLA-style model.
- Ask it to propose bounded actions.
- Route actions through software safety gate.
- Compare proposals to human operator actions.
- Decide whether direct VLA action streaming is viable.

### Phase A2: Pointing / Goal Proposal Experiment

- Test Perceptron MK1-style or Gemini Robotics-style pointing/action proposal.
- Return target pane or target point.
- Require human confirmation.
- Convert target into deterministic robot action.
- Evaluate repeatability and operator trust.

### Phase A3: Semantic Perception

- Add detection/segmentation for windows, panes, cars, people, grass, rocks, steps, and debris.
- Use outputs to improve safety gates and operator context.
- Evaluate false positives/false negatives in field-like conditions.

### Phase A4: 3D Reconstruction

- Build local spatial model from robot cameras.
- Evaluate representation choices: point cloud, occupancy grid, SDF, mesh, NeRF-like, Gaussian splats, or hybrid.
- Use the model for window position, obstacle geometry, traversability, and completion estimate.

### Phase A5: Stability And Accident Prevention

- Implement deterministic stability model.
- Feed it extension, direct support loads, physical motion mode, drive-hold state, wind/load estimates, slope, tank level, and stabilizer state.
- Enforce the v1 drive/mast mutual exclusion outside AI/ML, including under stale or invalid model output.
- Add collision/exclusion checks for chassis, pole, brush, and stabilizer legs.
- Validate in Genesis and then controlled physical tests.

### Phase A6: Async Reasoning

- Add omnimodal reasoning for human instructions and environmental constraints.
- Convert instructions into structured constraints.
- Show reasoning outputs to local/remote operators.
- Keep real-time motion authority outside the LLM.

### Phase A7: Integrated Field Pilot

- Run AI/ML in supervised mode only.
- Measure intervention rate.
- Measure completion estimate accuracy.
- Measure unsafe proposal rejection rate.
- Measure latency.
- Measure operator trust.
- Use logs to decide which AI/ML layer deserves more investment.

## 13. Open Questions

1. Is direct VLA action streaming good enough for supervised cleaning, or is pointing/reconstruction required?
2. Which VLA or pointing model should be tested first?
3. What is the minimum acceptable confidence for autonomous alignment suggestions?
4. What latency budget is acceptable for VLA proposals?
5. What 3D representation is most useful for control: occupancy, SDF, mesh, NeRF-like, Gaussian splats, or hybrid?
6. What terrain classes are needed for the first Irish residential pilot?
7. How should wind be estimated before a dedicated wind sensor exists?
8. What stability margin is required before cleaning at full extension?
9. What protected-object margin should be used around cars and people?
10. What customer-site image/video retention policy is acceptable?
11. How accurate must completion percentage be to be commercially useful?
12. Which Genesis scenarios should block field trials if they fail?
13. Which operating-envelope variables should the AI/ML stack estimate versus receive from deterministic sensors or configuration: slope, surface type, brush force, wind/load, tank level, support state, and pole pose?
14. What simulation scope should be explicitly excluded from early Genesis work, such as detailed water flow, dirt removal, streaking, or photorealistic cleaning quality?
15. Which Genesis tests are required for stability, stabilizer leg collision, latency, pole swept volume, protected-object avoidance, and failure recovery before physical field trials?
16. What real-world data is needed to validate terrain classification for paving, gravel, grass, wet grass, kerbs, steps, and garden-edge conditions?
17. What false-positive and false-negative rates are acceptable for protected-object detection before allowing AI-assisted movement near cars, people, and stabilizer deployment zones?
18. Which lateral-wind and gust scenarios, parameter ranges, sensor faults, and recovery outcomes are mandatory field-trial blockers for each mast extension/support envelope?
19. Which 3D reconstruction, semantic perception, reasoning, and localization outputs can automatically infer the site boundary without operator mapping, and how are uncertain or erroneous outputs prevented from authorizing autonomous site exit?
20. Should the canonical Genesis dynamics model use URDF/Xacro or MJCF after comparing import fidelity, primitive collision behavior, joint/actuator support, contact stability, tooling, and maintainability on the pinned Genesis version?
21. Which CAD-to-dynamics parameters can be exported automatically, which require measured overrides, and what tolerances should fail the model-parity checks?
