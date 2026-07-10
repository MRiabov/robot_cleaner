# Simulation Architecture

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](../../product/prd.md)
Hardware companion: [Hardware Architecture](../../hardware/architecture.md)
Robot runtime companion: [Robot Runtime Architecture](../robot-runtime/architecture.md)
AI/ML companion: [AI/ML Architecture](../ai-ml/architecture.md)

## 1. Genesis Simulator

Use Genesis simulator for verification and iteration before risky real-world tests.

The first implementation iteration is software-only and treats Genesis as the primary execution environment. Its reference target is a fully autonomous end-to-end job inside a validated simulated operating domain under human supervision, without routine human driving or per-pane confirmation. It requires no physical robot hardware; physical prototypes and hardware-in-the-loop verification follow in later iterations.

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

## 2. Paired CAD And Dynamics Models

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

## 3. Real-World Latency Requirements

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

## 4. Scenario Suite

Minimum simulation scenarios:

- Complete a representative end-to-end autonomous site job: infer the semantic site region, identify and sequence reachable windows, navigate between them, position and stabilize, align and clean panes, evaluate completion, handle exceptions, and finish in a safe in-region state under human supervision without routine human control.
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

## 5. Hardware-In-The-Loop

As the prototype matures, run hardware-in-the-loop tests:

- Real robot agent.
- Real firmware or motor controller.
- Simulated camera/perception inputs.
- Simulated actuator loads.
- Simulated latency.
- Simulated faults.

This allows verification of safety gating before running high-risk physical tests.

## 6. Runtime Integration

- For the MVP, Genesis and the policy runner execute in the same Python CPU application process; they are modules of the runtime monolith, not separate microservices.
- The policy runner does not depend directly on Genesis APIs. The simulation orchestrator exchanges typed observations, action proposals, validated commands, command results, and faults between the policy, runtime safety gates, and Genesis environment.
- Genesis owns simulation reset, stepping, and simulation time. Policy code should not assume wall-clock progression.
- Process or network separation remains a later deployment option if independent scaling, failure isolation, dependency isolation, or realistic transport testing requires it.
- Define stable link, joint, actuator, and sensor/tool-frame identifiers shared by the derived URDF/Xacro or MJCF dynamics model, simulation harness, robot agent, and firmware protocol where applicable.
- Add a versioned robot-model/parameter manifest so simulation and test logs identify the CAD revision, dynamics-model revision, Genesis version/configuration, and calibrated parameter set.

## 7. Acceptance Criteria

- Genesis completes a representative end-to-end autonomous job under human supervision without routine human driving, target selection, alignment confirmation, or per-pane completion confirmation.
- Genesis simulation can replay representative scenarios with realistic latency settings.
- Simulation/HIL runs use the same command/state semantics and stable actuator/frame identifiers as the robot software, and reject an incompatible dynamics-model manifest rather than silently remapping it.

## 8. Open Questions

1. Which Genesis scenarios should block field trials if they fail?
2. What simulation scope should be explicitly excluded from early Genesis work, such as detailed water flow, dirt removal, streaking, or photorealistic cleaning quality?
3. Which Genesis tests are required for stability, stabilizer leg collision, latency, pole swept volume, protected-object avoidance, and failure recovery before physical field trials?
4. Which lateral-wind and gust scenarios, parameter ranges, sensor faults, and recovery outcomes are mandatory field-trial blockers for each mast extension/support envelope?
5. Should the canonical Genesis dynamics model use URDF/Xacro or MJCF after comparing import fidelity, primitive collision behavior, joint/actuator support, contact stability, tooling, and maintainability on the pinned Genesis version?
6. Which CAD-to-dynamics parameters can be exported automatically, which require measured overrides, and what tolerances should fail the model-parity checks?
7. Which robot-description fields and identifiers are generated from CAD/model configuration, and which are owned by firmware or calibrated from the physical prototype?
