# Robot Runtime Architecture

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](../../product/prd.md)
Hardware companion: [Hardware Architecture](../../hardware/architecture.md)
Policy companion: [Robotic Policy Architecture](../robot-policy/architecture.md)
AI/ML companion: [AI/ML Architecture](../ai-ml/architecture.md)
Platform companion: [Platform Architecture](../platform/architecture.md)
Simulation companion: [Simulation Architecture](../simulation/architecture.md)
Cleaning-execution decision: [Decision 0011](../../decisions/0011-deterministic-mounted-cleaning-execution.md)

## 1. Purpose

This document defines the robot runtime architecture for the window-cleaning robot. It covers the firmware boundary, on-robot agent, local operator controls, video transport, local telemetry, safety state machine, cleaning workflow, and integration contracts for AI/ML components.

This document does not define model architecture, datasets, training, perception algorithms, evaluation metrics, or ML deployment strategy. Those belong in the separate [AI/ML Architecture](../ai-ml/architecture.md).

The eventual physical-deployment principle is:

Safety and low-level control stay local. Remote operators and AI/ML services can assist, approve, and guide, but the robot must remain safe if the network drops, the Raspberry Pi process crashes, or an AI/ML service returns low-confidence output.

## 2. Scope

### In Scope

- On-robot software runtime.
- Low-level firmware interface.
- Robot state machine.
- Model-derived semantic site-boundary and no-go-region enforcement.
- Deterministic stability computation with ML-estimated inputs where appropriate.
- Local field technician UI.
- Video streaming from robot cameras.
- Command authorization and control authority.
- Local job workflow and logging.
- Local telemetry and fault logging.
- Integration contract between robot software and AI/ML services.

### Out Of Scope

- Neural network architecture.
- Dataset design.
- Annotation workflow.
- Model training.
- Model evaluation.
- Perception algorithm selection.
- Computer vision implementation details.
- AI/ML inference infrastructure internals.

During the software-only iteration, hardware-related items in scope mean Python contracts, simulated state, failure behavior, and Genesis adapters. Physical drivers, firmware, board integration, and edge packaging remain out of implementation scope until the Python validation gate passes.

## 3. System Overview

### 3.1 MVP Deployment Shape

The software-only MVP is a Python modular monolith. The policy runner, robot-runtime orchestration, deterministic safety and stability gates, scenario execution, evaluation, and Genesis integration live in one codebase, one release, and one CPU application process by default.

The software-only reference target is end-to-end autonomous operation inside a validated simulated operating domain under continuous human supervision. The supervisor observes, pauses, intervenes, approves explicitly classified exceptions, and performs recovery; routine driving, window selection, alignment, and per-pane confirmation are owned by the robot runtime and policy stack.

These responsibilities remain separate Python modules with typed observation, proposal, command, result, and fault contracts. The policy runner and Genesis environment are logically decoupled, but they do not communicate through a network or microservice boundary in the MVP.

Runtime implementation is organized beneath `robot_cleaner.runtime`: command
authority and state transitions live in `runtime.control`, deterministic gates
live in `runtime.safety`, hardware/executor-facing protocols live in
`runtime.ports`, and structured runtime logging lives in `runtime.telemetry`.
Runtime depends on shared `contracts` and narrowly required neutral `scene`
interfaces; it does not import policy, simulated environment construction,
orchestration, or Genesis. Simulation and a future physical deployment both
implement the same runtime ports. See [decision 0014](../../decisions/0014-python-package-ownership-boundaries.md).

Separately deployed GPU inference workers are outside the monolith. During software-only validation, firmware, devices, sensors, and actuators are represented by Python contracts and simulator adapters rather than Raspberry Pi or MCU deployments. Future physical MCU firmware is outside the monolith and may use the language best supported by the selected hardware. Native C/C++ robotics libraries may be consumed through Python bindings without changing the Python application boundary.

Python remains the default application language until profiling, hardware support, safety requirements, or deployment constraints provide a concrete reason to move a bounded component to another language.

Raspberry Pi packaging, physical firmware, board-specific communication, and any non-Python robot service are explicitly deferred until the Python reference implementation validates the core autonomy, deterministic safety/stability, and simulated job workflow. Their contracts may be designed and exercised in Python now; their production implementations should not be built yet.

### 3.2 Future Physical Deployment Shape

The eventual physical software stack is expected to split into four layers:

1. Firmware and motor-control layer.
2. On-robot agent running on Raspberry Pi-class compute.
3. Local and remote operator applications.
4. Cloud/fleet services.

```mermaid
flowchart TD
    Firmware["Firmware / motor-control layer<br/>drive, yaw, elevation, extension, pump, limits, E-stop"] <--> RobotAgent["Robot agent on Raspberry Pi<br/>state, commands, streams, telemetry"]
    RobotAgent --> Cameras["Camera services<br/>front, rear, elevated, cleaning head"]
    RobotAgent <--> LocalUI["Local technician UI"]
    RobotAgent <--> Cloud["Fleet cloud services"]
    Cloud <--> RemoteUI["Remote supervisor console"]
    Cloud <--> AIML["AI/ML services<br/>separate architecture"]
    Cloud --> Logs["Job logs, telemetry, support data"]
```

If Raspberry Pi-class compute remains suitable after validation, it may act as the robot gateway and application host. It must not be the only safety controller. Safety-critical behavior needs a lower-level controller that can stop or reject unsafe motion even if higher-level software fails. The exact board, firmware toolchain, and physical transport remain deferred choices.

## 4. Hardware Interfaces

The software must integrate with these hardware subsystems:

| Subsystem | Software responsibility |
| --- | --- |
| Drive motors | Manual drive commands, speed limits, stop commands, fault state. |
| Parking brake / drive hold | Engage/release command, positive engaged state, and fault state independent of ordinary drive commands. |
| Yaw base | Position or velocity command, homing, limits, fault state. |
| Elevation actuator | Position command, extension limits, current/load fault state. |
| Telescopic pole | Extension command, position feedback, collapse/limit handling. |
| Water pump/valve | Water on/off, flow state, low-flow fault, dry-run protection if sensor exists. |
| Front stabilizer legs | Deploy/retract command, positive position state, fixed or measured deployment angle/geometry, foot/support load, preload state, and ground-settlement/unloading fault. |
| Battery | Charge state, voltage/current, low battery warnings, critical cutoff. |
| Internal tank | Tank level or low-water state where sensor exists. |
| IMU/tilt sensor | Tilt warning, unsafe tilt fault, self-righting context. |
| Wind/load state | Mean/gust estimate where available, measured mast/support-load disturbance, uncertainty/staleness state, and pose-specific wind-envelope decision. |
| Experimental mast-tip thrust unit, if adopted after testing | Bounded thrust-vector command, measured or estimated delivered thrust, available authority, power margin, command freshness, and local fault/shutdown state. |
| Cameras | Capture, encode, stream selection, health monitoring. |
| Emergency stop | Highest-priority stop state, reset workflow, audit logging. |

Hardware that affects safety should expose deterministic state. The UI should not infer critical safety state from video alone.

## 5. Firmware Boundary

### 5.1 Firmware Responsibilities

Firmware or dedicated motor controllers should own timing-sensitive and safety-critical control:

- Drive motor control.
- Yaw motor/servo control.
- Elevation actuator control.
- Telescopic extension control.
- Pump/valve control.
- Front stabilizer leg actuation and support-load monitoring.
- Physical motion-mode enforcement and mutual exclusion between chassis drive and mast operation.
- Rejection of drive unless the mast/head are parked and all stabilizers are confirmed retracted.
- Rejection of mast operation unless chassis speed is zero, the parking brake or validated fail-safe drive-hold is engaged, and required stabilizer support load is confirmed.
- Emergency stop input handling.
- Limit switch monitoring.
- Current/stall detection.
- Tilt threshold enforcement if IMU is connected at this layer.
- Local wind/load-envelope enforcement from deterministic safety inputs, including extension rejection and pause/recovery triggers.
- If mast-tip thrust support is adopted after proving a net benefit, closed-loop thrust control, output/rate limits, command timeout, fault shutdown, and enforcement of separate passive and thrust-assisted stability envelopes.
- Watchdog behavior if commands stop arriving.
- Local fault state.

### 5.2 Robot Agent Responsibilities

The Python robot-agent module owns application-level behavior during software validation. A future Raspberry Pi-class or equivalent deployment should preserve these responsibilities unless measured constraints justify a different boundary:

- State machine orchestration.
- Command validation before forwarding to firmware.
- Camera stream management.
- Local UI backend.
- Remote connection to fleet services.
- Job workflow.
- Telemetry buffering and sync.
- AI/ML service requests.
- Software update client.
- Support/debug access under explicit authorization.

### 5.3 Interface Transport

Prototype options:

- USB serial for fastest bench integration.
- UART for simple embedded integration.
- CAN bus if electrical noise, multiple controllers, or cable length require it.

Recommended path:

1. Use USB serial or UART for first prototype speed.
2. Keep command messages structured and versioned from the beginning.
3. Move to CAN only when the hardware complexity justifies it.

## 6. Command Protocol

Commands from the robot agent to firmware should be bounded and explicit. Avoid raw unbounded power commands in application software.

Example command categories:

- `drive_velocity`
- `drive_stop`
- `yaw_position`
- `yaw_velocity_limited`
- `elevation_position`
- `elevation_velocity_limited`
- `extension_position`
- `extension_velocity_limited`
- `water_set`
- `stabilizer_deploy`
- `stabilizer_retract`
- `thrust_vector_limited` where optional mast-tip thrust assist is fitted
- `set_mode`
- `set_mobility_profile`
- `pause_motion`
- `clear_fault`

Firmware state messages should include:

- Firmware mode.
- Physical motion mode.
- Mobility profile: normal or narrow passage.
- E-stop state.
- Fault state and fault code.
- Battery state if available.
- Drive motor state.
- Yaw position and limit state.
- Elevation position and limit state.
- Optional thrust-assist command/estimate, available authority, power margin, freshness, and fault state.
- Extension position and limit state.
- Water state.
- Stabilizer state.
- Stabilizer and wheel/support load state where instrumented.
- Mast/head mobility-safe state.
- Proximity/clearance state where sensors are fitted.
- Parking-brake or drive-hold state.
- Tilt state.
- Watchdog state.

Robot-agent state should additionally include the semantic site-map/boundary version, boundary margin, model confidence, localization confidence/freshness, and manual-transit authorization state. These are application/perception/localization states rather than firmware telemetry.

Protocol rules:

- Commands include sequence ID and timestamp.
- Firmware rejects stale commands.
- Firmware rejects commands invalid for the current mode.
- Firmware enforces the drive/mast mutual-exclusion interlock independently of the robot agent.
- Active motion requires keepalive.
- Firmware returns explicit acknowledgements or rejection reasons.
- Rejected commands are logged by the robot agent.

## 7. Robot State Machine

The robot should expose a clear state machine to firmware, local UI, remote UI, telemetry, and logs.

```mermaid
stateDiagram-v2
    [*] --> Booting
    Booting --> Disabled: checks complete
    Disabled --> Manual: local enable
    Manual --> Assisted: operator requests assist
    Assisted --> ReadyToClean: target confirmed
    Assisted --> Manual: cancelled or rejected
    ReadyToClean --> Cleaning: start pass
    Cleaning --> ReadyToClean: pass complete
    Manual --> Paused: pause
    Assisted --> Paused: pause
    ReadyToClean --> Paused: pause
    Cleaning --> Paused: pause
    Paused --> Manual: resume manual
    Paused --> ReadyToClean: resume task
    Manual --> Fault: safety fault
    Assisted --> Fault: safety fault
    ReadyToClean --> Fault: safety fault
    Cleaning --> Fault: safety fault
    Fault --> Disabled: acknowledged
    Disabled --> EStop: emergency stop
    Manual --> EStop: emergency stop
    Assisted --> EStop: emergency stop
    ReadyToClean --> EStop: emergency stop
    Cleaning --> EStop: emergency stop
    Paused --> EStop: emergency stop
    Fault --> EStop: emergency stop
    EStop --> Disabled: physical reset and checks pass
```

Minimum states:

- `BOOTING`
- `DISABLED`
- `MANUAL`
- `ASSISTED`
- `READY_TO_CLEAN`
- `CLEANING`
- `PAUSED`
- `FAULT`
- `E_STOP`

Every UI action and API command should declare which states it is valid in.

### 7.1 Physical Motion Modes

Workflow state and physical movement configuration are separate state dimensions. `MANUAL` and `ASSISTED`, for example, describe who or what is proposing an action; they do not prove that the hardware is configured to drive or raise the mast.

The low-level controller should expose one physical motion mode:

- `TRANSPORT`: powered site movement disabled; mast detached or mechanically secured for vehicle transport.
- `MOBILITY`: chassis driving allowed; mast fully contracted and held at its validated elevated travel pose, head parked, mast actuation inhibited, and all stabilizers confirmed retracted.
- `STABILIZING`: chassis stopped and parking brake or validated fail-safe drive-hold engaged; only stabilizer deployment and preload are allowed.
- `MAST_OPERATION`: chassis drive hard-inhibited; two front stabilizers deployed with sufficient measured support load; bounded mast and cleaning motion allowed.
- `CONTROLLED_RECOVERY`: only the motion subset selected by the active recovery procedure is allowed.
- `FAULT_LOCKOUT`: motion rejected except for a separately validated emergency response.

```mermaid
stateDiagram-v2
    [*] --> Transport
    Transport --> Mobility: unload, secure mast, checks pass
    Mobility --> Stabilizing: speed zero, brake engaged
    Stabilizing --> MastOperation: both front supports loaded
    MastOperation --> Stabilizing: mast returned to travel pose
    Stabilizing --> Mobility: supports fully retracted
    Mobility --> ControlledRecovery: recoverable fault
    Stabilizing --> ControlledRecovery: recoverable fault
    MastOperation --> ControlledRecovery: recoverable fault
    ControlledRecovery --> FaultLockout: recovery fails
    ControlledRecovery --> Mobility: mobility checks pass
    ControlledRecovery --> Stabilizing: stationary checks pass
    FaultLockout --> Transport: fault reset and checks pass
    Transport --> FaultLockout: safety fault
    Mobility --> FaultLockout: safety fault
    Stabilizing --> FaultLockout: safety fault
    MastOperation --> FaultLockout: safety fault
```

For v1, there is no transition that permits simultaneous chassis driving and mast operation. The robot agent may request a mode transition, but firmware validates the physical preconditions and owns the authoritative mode.

In the P0 Genesis reference runtime, accepted drive commands install persistent
wheel-controller targets only in `MOBILITY`; an adapter-side measured parked-
assembly check supplements the runtime safety gate. Accepted mast-position
commands in `MAST_OPERATION` are synchronous bounded requests: the adapter
deploys supports, executes the accepted multi-step servos, and reports success
only when every requested support and mast axis is simultaneously within its
measured terminal-position and residual-speed tolerance. Its typed result
returns the measured yaw/elevation/extension pose so deterministic workflows
can reconcile execution rather than advance from acknowledgement. A later axis
movement invalidating an earlier axis tolerance prevents success.
Runtime-authorized
mast-velocity commands install persistent yaw/elevation/extension targets for
manual dead-man control; every non-zero command requires the same stationary,
drive-hold, deployed-support and measured-load evidence plus command keepalive.
A zero-velocity command holds the latest controller target, while watchdog,
pause, fault and E-stop paths use the common measured-position halt boundary.
Returning to the mobility hold contracts the mast before restoring
elevation/yaw and retracting the supports. Adapter rejection is represented by
a typed command-result status and failure reason.

All workflow stop paths call one simulator-neutral halt boundary. In Genesis it
sets desired and current wheel targets to zero and changes each articulation
target to its measured position; it does not write free-base or joint state.
No successful mast-position command returns while an axis trajectory remains
active or the complete requested terminal pose is unsettled. Mast-velocity acknowledgements mean the bounded persistent target was
installed, not that an endpoint was reached. This software-only behavior
validates the P0 contract, not physical firmware or motor-controller
implementation.

### 7.2 Narrow-Passage Mobility Profile

`NARROW_PASSAGE` is a constrained profile within physical mode `MOBILITY`; it is not a mode that permits different mast actions. It keeps the mast contracted at its validated elevated travel pose, the cleaning head secured, mast actuation inhibited, and all stabilizers retracted while applying stricter firmware limits for:

- Forward and reverse speed.
- Acceleration, deceleration, and jerk.
- Steering rate and maximum steering command.
- Minimum measured or detected clearance.
- Attached-mast yaw/elevation/extension travel-state confirmation.
- Stop behavior on proximity uncertainty, excessive cross-slope, wheel disturbance, or contact.

The MVP profile should assume autonomous narrow-passage driving under local supervision. AI/ML proposes motion within the constrained profile, while deterministic software enforces clearance and firmware limits and stops on uncertainty. The operator should be prompted to detach the mast when the attached swept envelope does not fit the route; manual driving remains a fallback and recovery path.

### 7.3 Semantic Site Boundary

The robot should not require an operator to draw, map, or approve a boundary on each job. A standing LLM/mission prompt supplies the high-level rule: stay on the customer site and do not enter public roads/footpaths or neighbouring property. Semantic 3D reconstruction identifies local driveway/site surfaces, gates/exits, public areas, and neighbouring regions and produces structured local `stay_region` and `no_go_region` geometry.

The deterministic motion planner/safety gate checks every autonomous and remote-assisted trajectory against that geometry with a configured stop buffer. The prompt defines what is forbidden, reconstruction estimates where it is, and deterministic software enforces the resulting constraint. Prompt compliance alone is not the motion safety mechanism.

Milestone 7 defines the simulator-neutral enforcement contract: immutable local
site-frame `stay_region` and `no_go_region` polygons, semantic and localization
confidence plus observation timestamps, a boundary buffer, and stable window
approach poses. The gate fails closed on a frame mismatch, stale or future
input, low confidence, leaving the stay region, intersecting a no-go region, or
entering either buffer. It checks each proposed line segment directly against
polygon boundaries; it does not depend on sampling rate or a Genesis API.
Oracle geometry is permitted only as an early provider through that same
contract. Every rejected proposal pauses in place with a structured reason, and
the only autonomous completion target is a separately validated safe in-region
pose. The coordinate convention is recorded in [Decision 0003](../../decisions/0003-site-navigation-local-frame.md).

The robot agent owns semantic boundary enforcement because firmware does not have a trustworthy scene map. Firmware remains the final actuator/speed/interlock controller and its command watchdog stops motion if robot-agent boundary enforcement or command delivery fails.

The boundary is an operational safety constraint, not a legal cadastral map. Consumer GNSS should not be the sole enforcement source near houses. Reconstruction may combine visual/depth geometry, semantic labels, odometry, reusable site landmarks, and prior site maps. If semantic-boundary confidence or localization freshness cannot prove that the stop buffer is preserved, autonomous movement toward that edge is rejected without asking the operator to map it.

The robot must not autonomously leave the site on job completion, fault, recovery, low battery, network loss, or a request to return to the vehicle. It should stop in a safe in-envelope state and wait for the local operator.

Rare reach cases use explicit local-only `MANUAL_TRANSIT` policy:

- Autonomy and remote drive are disabled.
- A local operator is physically present and takes responsibility for movement or manual repositioning.
- Mast and stabilizer mobility interlocks remain enforced.
- Boundary crossing and operator identity are logged.
- The system automatically reconstructs and validates a new local semantic work region before assisted/autonomous behavior resumes.

Remote supervision may warn, pause, or request local action, but cannot override the inferred semantic boundary or initiate manual transit.

## 8. Control Authority

The system has three control actors:

- Local field technician.
- Remote supervisor.
- Robot autonomy or AI/ML-assisted workflow.

Authority rules:

1. Physical emergency stop has highest priority.
2. Firmware safety limits override all software commands.
3. Local field technician can pause, stop, or lock out remote control.
4. Remote supervisor can assist only when remote control is enabled and safety state allows it.
5. AI/ML can propose actions or bounded targets, but software decides whether human approval is required.
6. Low-confidence or stale AI/ML output cannot command motion directly.
7. Only the local field technician can initiate manual transit outside the current semantic work region; no human-defined replacement boundary is required, but autonomy remains disabled until the system reconstructs a valid new region.

This model matters because a human is physically near the robot and customer property. Remote operation and AI/ML should improve capability, not remove local authority.

For P0, local, remote, and autonomy are control-source labels and deterministic precedence, not an authentication system. Selecting a different source stops persistent actuation before the new source can command it. Local intervention can always pause, stop, or restore local control. Accounts, credentials, sessions, and production remote-access security remain P2 platform concerns.

## 9. Local Technician UI

The local technician UI may start as a web app served by the robot agent. A native mobile/tablet app can be considered later if field use demands it.

MVP local UI functions:

- Connect to robot.
- Show robot state.
- Show E-stop, fault, paused, and enabled states.
- Show battery, water, tank/hose, tilt, stabilizer, and connectivity state.
- View selected camera stream.
- Switch active camera.
- Drive robot manually.
- Select the narrow-passage mobility profile and view its clearance/interlock state.
- View semantic-boundary confidence/warnings and enter locally authorized manual transit for an exceptional reach case; routine boundary drawing or confirmation is not part of deployment.
- Move yaw, elevation, and extension manually.
- Deploy/retract the front stabilizers when the physical mode and local safety policy allow it.
- Turn water on/off.
- Start assisted alignment workflow.
- Confirm or reject proposed target.
- Start, pause, resume, or abort cleaning pass.
- Mark window complete, skipped, manual-cleaned, or needs second pass.
- Add operator notes.

The UI should be optimized for field use:

- Large controls.
- Clear state.
- Few ambiguous modes.
- Strong visual distinction between manual, assisted, cleaning, paused, fault, and E-stop.
- No hidden remote-control authority.

## 10. Camera And Streaming Architecture

### 10.1 Camera Roles

The hardware concept currently assumes four camera roles:

- `front_drive`
- `rear_drive`
- `elevated_context`
- `cleaning_head`

The software should model cameras by role rather than only by device index. Physical USB or CSI ordering can change during prototyping.

### 10.2 Streaming Strategy

A future Raspberry Pi-class device may struggle to encode and stream four high-resolution feeds at once. The physical implementation should support selective streaming:

- One primary high-quality stream.
- Optional low-quality secondary stream.
- Operator-driven camera switching.
- Low-rate snapshots for inactive cameras where feasible.

Typical priorities:

- Driving: front or rear camera.
- Alignment: elevated context and cleaning-head camera.
- Cleaning: cleaning-head camera.
- Remote recovery: whichever camera best explains robot context.

### 10.3 Transport

Preferred direction:

- WebRTC for low-latency remote viewing.
- Local WebRTC or MJPEG/H.264 stream for early local prototype.
- Adaptive bitrate for cellular connections.

The command channel should be separate and structured. Video transport failure should not create ambiguous control state.

## 11. AI/ML Integration Contract

Detailed AI/ML design is out of scope for this document. The software still needs a clear contract so it can call AI/ML components safely.

### 11.1 AI/ML Service Inputs

Possible inputs to AI/ML services:

- Camera frame or short clip.
- Camera role.
- Robot state.
- Approximate yaw/elevation/extension state.
- Operator-selected region of interest.
- Job/window context.
- Model-derived semantic stay/no-go regions, boundary margin, semantic confidence, and localization confidence.
- Timestamp.

### 11.2 AI/ML Service Outputs

AI/ML services should return structured outputs:

- Proposed pane/window target.
- Target geometry in image coordinates.
- Optional estimated transform to robot coordinates.
- Confidence score.
- Suggested next action.
- Risk or uncertainty flags.
- Explanation/debug labels where useful.

### 11.3 Software Gating

Software policy should handle AI/ML output as follows:

- If confidence is below threshold, require human confirmation or fall back to manual mode.
- If output is stale, reject it.
- If output requires motion outside current firmware limits, reject it.
- If camera visibility is poor, request manual confirmation.
- If target conflicts with current job/window selection, ask the operator.
- If action is high risk, require local or remote approval depending on policy.

AI/ML should produce bounded suggestions. The robot software and firmware remain responsible for state, limits, approval, and execution.

## 12. Stability System

### 12.1 Design Principle

Stability should be deterministic and interpretable. ML can estimate inputs, but the stability decision should be computed by an explicit real-time model wherever possible.

The stability system should answer:

- Is the current pose safe?
- Is the proposed motion safe?
- Are the baseline two front stabilizers carrying sufficient load, and are additional support or tighter motion limits required?
- Is the current wind/load condition too risky?
- What is the remaining stability margin?

### 12.2 Inputs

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
- Elastic-mast head displacement from its gravity reference, maximum reduced
  curvature, residual head speed, finite-state validity, and observation
  freshness. Until R5E binds the accepted R3E mechanism, missing elastic state
  prevents extended-mast stability, alignment, or contact authorization.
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

### 12.3 Outputs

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

Milestone 4 implements this boundary as a simulator-neutral, immutable Pydantic contract with a checked-in versioned feasibility parameter set. It calculates signed restoring/overturning moments around every support-polygon edge, exposes the limiting edge and margin in `N·m`, and fails closed on stale/future support or wind data, wind uncertainty, inadequate support load, excessive slope, or a margin below the configured threshold. The numerical convention is recorded in [Decision 0002](../../decisions/0002-stability-edge-moment-convention.md). The P0 support points are scenario estimates only because the physical multi-link crane-leg layout remains undefined; they are not evidence of physical stability.

The current articulated mast coordinate is tilt from vertical, not elevation
above the ground plane: `elevation_rad = 0` is upright. Versioned stability
parameters declare their reference explicitly so historical evidence is not
silently reinterpreted. Mounted-cleaning execution consumes the measured
cleaning-head Cartesian pose downstream of elastic bending; convergence of yaw,
elevation, and extension targets alone cannot authorize glass contact or water.

### 12.4 Real-Time Requirements

The stability loop should be fast enough to respond to pole movement and unexpected loads. It does not need to be a neural model. It should run locally and fail closed.

Suggested behavior:

- Recompute stability whenever extension, yaw, elevation, stabilizer state, tilt, or tank level changes.
- Recompute during cleaning motion.
- Stop or pause if sensor data becomes stale.
- Use conservative defaults if an ML-estimated input is unavailable.
- Reject all chassis drive proposals outside `MOBILITY` and all mast-operation proposals until stationary support preconditions have been confirmed locally.

This prevents a cloud model or VLA delay from becoming a stability hazard.

## 13. Cleaning Workflow Software

The non-ML cleaning workflow should support deterministic execution after an autonomously selected target passes the required safety and stability gates.

This is a permanent command-authority boundary, not only the first reference
implementation. Once `MAST_OPERATION` and a pane target are accepted, the local
deterministic cleaning executor owns alignment motion, contact acquisition and
maintenance, coverage-path generation and tracking, water timing, interruption
and bounded back-off behavior, and safe retraction. It advances from measured
joint, contact, force, water, and safety state rather than from accepted commands
or model acknowledgements.

AI/ML may supply revisioned pane geometry, a target pose or approach vector,
obstruction or accident evidence, visibility/contact estimates, and completion
or additional-cleaning proposals. Abnormal-soiling evidence may identify one
axis-aligned pane-local box and request that normal completion be interrupted
for one or two additional passes. Localized adhered contamination such as bird
droppings may carry the bounded `extra_scrub_required` treatment intent. Those
inputs can cause
deterministic start, stop, reobserve, skip, review, or repeat decisions. They do
not contain mounted-cleaning mast trajectories or action chunks, and their loss
cannot leave mast motion or water enabled. Routine human alignment and per-pane
confirmation are not part of the nominal workflow.

The runtime applies an accepted additional-cleaning request only at a safe
motion checkpoint. It validates the pane identity and evidence revisions and
rejects a non-finite, degenerate, out-of-bounds, stale, or over-25%-area box.
Only one box may be active. It coalesces duplicate or overlapping requests
without adding their repeat counts and generates a deterministic localized
coverage path. The same or overlapping box receives at most two additional
passes in the pane attempt. For `extra_scrub_required`, it selects the versioned
deterministic scrub pattern and owns internal scrub cycles, speed, overlap,
contact/force limits, and water timing. The accepted `repeat_count` controls the
one or two localized passes. Configured region, pass, simulation-time, water,
battery, and recovery budgets bound repetition. Budget exhaustion produces a
review or autonomous-incomplete result and never authorizes another implicit
pass.

Flow:

1. Autonomous planner selects the next reachable window/pane from the current job and semantic site model.
2. Robot checks readiness: battery, water, tilt, wind/load state and freshness, physical motion mode, parking-brake/drive-hold state, stabilizer position/load, actuator state, and camera state.
3. AI/ML proposes target geometry; routine targets proceed without human confirmation when confidence and deterministic policy gates pass, while exceptions stop, skip, or request intervention.
4. Firmware confirms `MAST_OPERATION`, with chassis drive inhibited and both front stabilizers carrying the required support load.
5. Robot moves into cleaning start position using bounded actuator commands.
6. Robot starts water flow.
7. Robot first completes four to six full side-to-side passes over the top
   frame ledge assembly, including the tops of internal frame members, to
   dislodge top-edge dirt and wet the assembly quickly, then one window-wide
   upper, middle, and lower N-zigzag box in order. An individual panel top
   receives at most two optional extra strokes. An
   internal glazing member is crossed in contact only when compliant-brush
   force, clearance, and snag checks remain authorized; otherwise the executor
   disables water, backs off, transits, reacquires contact, and reauthorizes
   water.
8. Robot monitors faults and pauses on unsafe state.
9. Completion policy marks the pane complete, requests one or two bounded additional passes for one valid pane-local box no larger than 25% of cleanable area, or flags uncertain quality for human review.
10. Job log records pass result.

Milestone 6 represents the static job with stable job, window, and pane
identifiers. Its simulator-neutral job policy owns mutable pane state while the
definition remains immutable. It skips explicitly unreachable panes and
continues the remaining job; it never resets a job because one pane is skipped.
The initial candidate ordering is deterministic: pending panes precede requested
second passes, then priority descending, travel cost ascending,
mast-reposition cost ascending, and stable pane identifier. Each start and pane
transition is an append-only simulation-time structured event. Replaying those
events reconstructs the job state, and the resulting summary records pane and
window statuses plus completed, skipped, failed, second-pass, intervention,
runtime, water, and battery estimates. This policy remains independent of
Genesis; the execution layer supplies reachability and durable pane results.

The first cleaning path can be simple:

- Vertical passes with overlap.
- Optional horizontal edge pass.
- Rinse pass.
- Return to safe offset.

Detailed path optimization can wait until hardware contact behavior is measured.

## 14. Telemetry And Logging

### 14.1 Local Logs

The robot should store:

- State transitions.
- Commands and command rejections.
- Firmware faults.
- E-stop events.
- Battery state.
- Water/tank state.
- Actuator states.
- Tilt/stability events.
- Wind/gust estimates, structural/support-load disturbances, uncertainty/staleness, envelope decisions, and wind-triggered recovery events.
- Semantic site-map/boundary versions, model/localization confidence, boundary-margin events, rejected exit trajectories, and manual-transit authorizations/crossings.
- Physical motion-mode transitions and rejected cross-mode commands.
- Stabilizer/support-load and mast mobility-safe state changes.
- Camera availability.
- AI/ML requests and responses metadata.
- Human approvals.
- Remote interventions.
- Job workflow events.

## 15. Connectivity

The robot should support:

- Local connection for technician control.
- Cellular connection for remote supervision.
- Wi-Fi where available.
- Offline-safe local operation.

Connectivity loss behavior:

- Local control remains available if the local link is intact.
- Remote control becomes unavailable.
- Remote-dependent actions cannot start.
- Active cleaning pauses or continues only according to a clearly defined local policy.
- Loss of required command keepalive causes pause or stop.
- In P0, expired command keepalive or stale/missing required safety telemetry halts persistent actuation, disables water, enters `PAUSED` when the workflow is active, emits a structured reason, and requires explicit resume.
- All connectivity loss events are logged.

## 16. Implementation Phases

### Software-Only Autonomous Reference Iteration

- Run the robot runtime, policy integration, semantic site reconstruction, autonomous navigation, window sequencing, positioning, cleaning workflow, deterministic safety/stability gates, and exception handling in Genesis.
- Complete a representative end-to-end autonomous simulated job under human supervision without routine driving, target selection, alignment confirmation, or per-pane completion confirmation.
- Treat manual and teleoperated execution as baseline data collection, debugging, fallback, and recovery tooling rather than completion of the reference iteration.
- Implement hardware, firmware, sensor, and actuator boundaries as typed Python protocols, fakes, and Genesis adapters.
- Do not require Raspberry Pi hardware, MCU firmware, board SDKs, or non-Python services to pass this iteration.

### Python AI/ML Integration

- Add the typed request/response contract for separately executed GPU-backed AI/ML workers.
- Send selected simulated frames and robot context.
- Receive proposed targets and confidence.
- Expose proposals, autonomous decisions, confidence, and intervention requests without requiring routine per-action approval.
- Enforce confidence, staleness, and safety gates in the Python runtime.
- Fall back to the defined safe workflow if AI/ML is unavailable.

### Python Stability And Accident Prevention

- Implement the deterministic stability model.
- Feed it extension, direct support loads, physical motion mode, drive-hold state, wind/load estimates, slope, tank level, and stabilizer state.
- Enforce the v1 drive/mast mutual exclusion outside AI/ML, including under stale or invalid model output.
- Add collision/exclusion checks for chassis, pole, brush, and stabilizer legs.
- Validate in Genesis; controlled physical tests follow only after the Python gate passes.

### Python Deterministic Cleaning Pass

- Implement the autonomously selected-target cleaning sequence.
- Execute a bounded simulated actuator path.
- Monitor simulated water, battery, tilt, contact/fault signals, and E-stop.
- Support pause/resume/abort.
- Log the pass result.

### Deferred Physical Productionization

The following physical phases are deferred until the software-only reference iteration and its Python quality gates pass. Their presence documents expected interfaces and later integration order, not current implementation scope.

#### Deferred Phase S0: Firmware Protocol And Bench Harness

- Implement the validated command/state protocol on the selected physical controller.
- Implement the validated physical motion modes and drive/mast mutual-exclusion guards.
- Control one motor or actuator on bench.
- Read limit switches and E-stop.
- Log command/state messages.
- Verify watchdog timeout.

#### Deferred Phase S1: Robot Agent And Local Manual Fallback

- Run robot agent on Raspberry Pi.
- Connect robot agent to firmware.
- Serve local technician UI.
- Stream one camera.
- Drive manually for baseline data collection, debugging, fallback, and recovery.
- Exercise normal and narrow-passage mobility profiles with attached and detached mast states.
- Generate a semantic site boundary without operator mapping and verify autonomous/remote-assisted exit rejection, uncertainty stop behavior, local-only manual transit, and automatic reconstruction after repositioning.
- Move yaw/elevation/extension manually.
- Toggle water.
- Show robot state and faults.

#### Deferred Phase S2: Full Hardware Integration

- Add all camera roles.
- Add front stabilizer position, actuation, preload, and support-load controls.
- Add parking-brake/drive-hold state and physical mode transitions.
- Add narrow-passage speed/steering limits, mast travel-state checks, and proximity/clearance telemetry.
- Add battery/water/tank/tilt telemetry.
- Add state machine enforcement.
- Add command rejection logging.
- Add local job workflow.

## 17. Robot Runtime Acceptance Criteria

### Software-Only Autonomous Reference Iteration

- In Genesis, it completes a representative end-to-end autonomous job under human supervision without routine human driving, target selection, alignment confirmation, or per-pane completion confirmation.
- Robot state machine rejects invalid commands.
- Autonomous and remote-assisted trajectories cannot leave the inferred semantic site region; semantic/localization uncertainty stops movement before the boundary, and exceptional crossing requires local manual transit without a per-job mapping workflow.
- Job workflow can mark windows complete, skipped, manual-cleaned, or needs second pass.
- Telemetry and fault logs are stored locally.
- AI/ML integration can receive a proposal and apply software-side gating, even if the first proposal source is a stub.
- The stability computation is deterministic and interpretable.
- Robot enters a safe stopped or manual-fallback workflow when required AI/ML is unavailable or rejected, and records the autonomous job as incomplete rather than treating fallback as autonomous success.
- The acceptance run uses the Python runtime and simulated hardware/controller adapters and does not depend on Raspberry Pi deployment, physical firmware, or a non-Python robot service.

### Physical Integration Iteration

- Local operator can connect to the robot and view live robot state.
- At least one camera stream is available locally.
- Raspberry Pi robot agent can exchange structured commands and state with firmware.
- Firmware enforces E-stop, watchdog, and actuator limits independently of the robot agent.
- Local UI can drive the chassis and move yaw/elevation/extension within configured limits for commissioning, recovery, and manual fallback.
- Local UI can control water on/off.

## 18. Open Robot Runtime Questions

1. Should the local technician UI be a robot-hosted web app or native mobile/tablet app?
2. What network connectivity should be assumed on target Irish residential sites?
3. Should command transport between Raspberry Pi and firmware start with UART, USB serial, or CAN?
4. Should ROS 2 be used internally during prototyping, or should the system start with a smaller custom robot agent?
5. What exact AI/ML contract should the AI/ML architecture own?
6. What speed, acceleration, jerk, steering, cross-slope, and clearance thresholds define `NARROW_PASSAGE` after physical testing?
7. Which narrow-passage stops may an operator reset in place, and which require backing out or detaching the mast?
8. Which wind/load thresholds and recovery actions must execute entirely in firmware, and which estimates may be supplied by the robot agent?
9. How should v1 automatically reconstruct and localize semantic site stay/no-go regions without operator mapping or reliance on GNSS alone?
10. What stop buffer and confidence threshold are required at driveways, gates, public footpaths/roads, and neighbouring-property boundaries?
