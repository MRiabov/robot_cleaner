# Software Technical Implementation

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](./PRD.md)
Hardware companion: [Hardware Technical Implementation](./hardware-technical-implementation.md)
AI/ML companion: [AI/ML Technical Implementation](./ai-ml-technical-implementation.md)

## 1. Purpose

This document defines the non-ML software architecture for the window-cleaning robot. It covers the robot runtime, firmware boundary, local operator controls, remote supervision, video transport, telemetry, job logging, safety state machine, fleet services, and integration contracts for future AI/ML components.

This document does not define model architecture, datasets, training, perception algorithms, evaluation metrics, or ML deployment strategy. Those belong in the separate [AI/ML Technical Implementation](./ai-ml-technical-implementation.md).

The software principle is:

Safety and low-level control stay local. Remote operators and AI/ML services can assist, approve, and guide, but the robot must remain safe if the network drops, the Raspberry Pi process crashes, or an AI/ML service returns low-confidence output.

## 2. Scope

### In Scope

- On-robot software runtime.
- Low-level firmware interface.
- Robot state machine.
- Model-derived semantic site-boundary and no-go-region enforcement.
- Local field technician UI.
- Remote supervisor console.
- Video streaming from robot cameras.
- Command authorization and control authority.
- Job workflow and proof-of-work logging.
- Telemetry and fault logging.
- Fleet/cloud services needed for subscription-backed operation.
- Integration contract between robot software and AI/ML services.
- Software update and support hooks.

### Out Of Scope

- Neural network architecture.
- Dataset design.
- Annotation workflow.
- Model training.
- Model evaluation.
- Perception algorithm selection.
- Computer vision implementation details.
- AI/ML inference infrastructure internals.

## 3. System Overview

The software stack should be split into four layers:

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
    Cloud <--> AIML["AI/ML services<br/>separate technical implementation"]
    Cloud --> Logs["Job logs, telemetry, support data"]
```

The Raspberry Pi should act as the robot gateway and application host. It should not be the only safety controller. Safety-critical behavior needs a lower-level controller that can stop or reject unsafe motion even if higher-level software fails.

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

The Raspberry Pi robot agent should own application-level behavior:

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
- `extension_position`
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
    Transport --> FaultLockout: safety fault
    Mobility --> FaultLockout: safety fault
    Stabilizing --> FaultLockout: safety fault
    MastOperation --> FaultLockout: safety fault
```

For v1, there is no transition that permits simultaneous chassis driving and mast operation. The robot agent may request a mode transition, but firmware validates the physical preconditions and owns the authoritative mode.

### 7.2 Narrow-Passage Mobility Profile

`NARROW_PASSAGE` is a constrained profile within physical mode `MOBILITY`; it is not a mode that permits different mast actions. It keeps the mast contracted at its validated elevated travel pose, the cleaning head secured, mast actuation inhibited, and all stabilizers retracted while applying stricter firmware limits for:

- Forward and reverse speed.
- Acceleration, deceleration, and jerk.
- Steering rate and maximum steering command.
- Minimum measured or detected clearance.
- Attached-mast yaw/elevation/extension travel-state confirmation.
- Stop behavior on proximity uncertainty, excessive cross-slope, wheel disturbance, or contact.

The MVP profile should assume local supervised driving. AI/ML or remote guidance may provide clearance warnings, but neither may widen the firmware limits or continue after a local clearance stop. The operator should be prompted to detach the mast when the attached swept envelope does not fit the route.

### 7.3 Semantic Site Boundary

The robot should not require an operator to draw, map, or approve a boundary on each job. A standing LLM/mission prompt supplies the high-level rule: stay on the customer site and do not enter public roads/footpaths or neighbouring property. Semantic 3D reconstruction identifies local driveway/site surfaces, gates/exits, public areas, and neighbouring regions and produces structured local `stay_region` and `no_go_region` geometry.

The deterministic motion planner/safety gate checks every autonomous and remote-assisted trajectory against that geometry with a configured stop buffer. The prompt defines what is forbidden, reconstruction estimates where it is, and deterministic software enforces the resulting constraint. Prompt compliance alone is not the motion safety mechanism.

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

## 10. Remote Supervisor Console

The remote supervisor console is part of the subscription-backed product value. It should allow a skilled supervisor to monitor and assist field technicians.

MVP remote console functions:

- Company login.
- Robot list.
- Active robot state.
- Active job state.
- Battery, water, tilt, stabilizer, actuator, and connectivity state.
- Current fault view.
- Selected camera stream where connectivity allows.
- Remote pause.
- Remote approval or rejection of proposed actions.
- Remote notes and intervention log.
- Job history.
- Fault history.

Remote control restrictions:

- Remote commands are disabled if the local operator locks out remote control.
- Remote commands cannot override physical emergency stop.
- Remote movement commands use stricter speed and range limits than local commands.
- Remote assisted actions require current telemetry and adequate visual context.
- All remote interventions are logged with user, timestamp, and action.

## 11. Camera And Streaming Architecture

### 11.1 Camera Roles

The hardware concept currently assumes four camera roles:

- `front_drive`
- `rear_drive`
- `elevated_context`
- `cleaning_head`

The software should model cameras by role rather than only by device index. Physical USB or CSI ordering can change during prototyping.

### 11.2 Streaming Strategy

A Raspberry Pi-class device may struggle to encode and stream four high-resolution feeds at once. The first implementation should support selective streaming:

- One primary high-quality stream.
- Optional low-quality secondary stream.
- Operator-driven camera switching.
- Low-rate snapshots for inactive cameras where feasible.

Typical priorities:

- Driving: front or rear camera.
- Alignment: elevated context and cleaning-head camera.
- Cleaning: cleaning-head camera.
- Remote recovery: whichever camera best explains robot context.

### 11.3 Transport

Preferred direction:

- WebRTC for low-latency remote viewing.
- Local WebRTC or MJPEG/H.264 stream for early local prototype.
- Adaptive bitrate for cellular connections.

The command channel should be separate and structured. Video transport failure should not create ambiguous control state.

## 12. AI/ML Integration Contract

Detailed AI/ML design is out of scope for this document. The software still needs a clear contract so it can call AI/ML components safely.

### 12.1 AI/ML Service Inputs

Possible inputs to AI/ML services:

- Camera frame or short clip.
- Camera role.
- Robot state.
- Approximate yaw/elevation/extension state.
- Operator-selected region of interest.
- Job/window context.
- Model-derived semantic stay/no-go regions, boundary margin, semantic confidence, and localization confidence.
- Timestamp.

### 12.2 AI/ML Service Outputs

AI/ML services should return structured outputs:

- Proposed pane/window target.
- Target geometry in image coordinates.
- Optional estimated transform to robot coordinates.
- Confidence score.
- Suggested next action.
- Risk or uncertainty flags.
- Explanation/debug labels where useful.

### 12.3 Software Gating

Software policy should handle AI/ML output as follows:

- If confidence is below threshold, require human confirmation or fall back to manual mode.
- If output is stale, reject it.
- If output requires motion outside current firmware limits, reject it.
- If camera visibility is poor, request manual confirmation.
- If target conflicts with current job/window selection, ask the operator.
- If action is high risk, require local or remote approval depending on policy.

AI/ML should produce bounded suggestions. The robot software and firmware remain responsible for state, limits, approval, and execution.

## 13. Cleaning Workflow Software

The non-ML cleaning workflow should support deterministic execution after a human-confirmed target.

Flow:

1. Operator selects or confirms window/pane.
2. Robot checks readiness: battery, water, tilt, wind/load state and freshness, physical motion mode, parking-brake/drive-hold state, stabilizer position/load, actuator state, and camera state.
3. AI/ML may propose target geometry, but human approval is required according to confidence/risk policy.
4. Firmware confirms `MAST_OPERATION`, with chassis drive inhibited and both front stabilizers carrying the required support load.
5. Robot moves into cleaning start position using bounded actuator commands.
6. Robot starts water flow.
7. Robot executes a defined coverage pattern.
8. Robot monitors faults and pauses on unsafe state.
9. Operator confirms quality or requests second pass.
10. Job log records pass result.

The first cleaning path can be simple:

- Vertical passes with overlap.
- Optional horizontal edge pass.
- Rinse pass.
- Return to safe offset.

Detailed path optimization can wait until hardware contact behavior is measured.

## 14. Job Data Model

The product needs job data for proof of work, route economics, support, and subscription value.

Core entities:

- Company.
- User.
- Robot.
- Site/customer reference.
- Job.
- Window.
- Cleaning pass.
- Fault event.
- Remote intervention.
- Maintenance event.

Minimum job fields:

- Job ID.
- Robot ID.
- Operator ID.
- Start/end timestamps.
- Site/customer reference.
- Completed windows.
- Skipped windows.
- Manual-cleaned windows.
- Second-pass windows.
- Runtime.
- Battery usage estimate.
- Water usage estimate.
- Faults.
- Remote interventions.
- Operator notes.
- Semantic site-map/boundary model version and any locally authorized manual-transit events.

Privacy note:

Image/video evidence should be opt-in or policy-controlled. The software should not assume it can permanently store all customer-site video.

## 15. Telemetry And Logging

### 15.1 Local Logs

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

### 15.2 Remote Sync

When connectivity allows, sync:

- Job summaries.
- Fault events.
- Robot utilization.
- Battery/water usage estimates.
- Maintenance counters.
- Selected diagnostics.
- Optional image evidence if policy allows.

Remote sync must tolerate intermittent cellular connectivity. Logs should be buffered locally and uploaded later.

## 16. Connectivity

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
- All connectivity loss events are logged.

## 17. Security And Access Control

Remote control affects physical hardware, so security is product-critical.

Requirements:

- Unique robot identity.
- Company ownership and enrollment.
- Role-based access: technician, supervisor, admin, support.
- Authenticated remote commands.
- Encrypted transport.
- Audit log for remote interventions.
- Local lockout of remote control.
- Support access only with company permission or explicit support mode.
- Secure update mechanism.
- Safe default behavior if auth or cloud services fail.

Support tooling should help diagnose robots without creating a hidden path to move hardware unexpectedly.

## 18. Software Updates

The subscription model implies continuing software improvement.

Update requirements:

- Update robot agent safely.
- Update local UI.
- Update fleet/cloud components continuously.
- Update firmware only through a controlled path with rollback or recovery plan.
- Avoid updates during active cleaning.
- Report update state to fleet dashboard.
- Preserve safety behavior if update fails.

Early prototypes can use manual updates. Commercial pilots should move toward managed updates.

## 19. Implementation Phases

### Phase S0: Firmware Protocol And Bench Harness

- Define command/state protocol.
- Define stable link, joint, actuator, and sensor/tool-frame identifiers shared by the derived URDF/Xacro or MJCF dynamics model, simulation harness, robot agent, and firmware protocol where applicable.
- Add a versioned robot-model/parameter manifest so simulation and test logs identify the CAD revision, dynamics-model revision, Genesis version/configuration, and calibrated parameter set.
- Define physical motion modes and drive/mast mutual-exclusion guards.
- Control one motor or actuator on bench.
- Read limit switches and E-stop.
- Log command/state messages.
- Verify watchdog timeout.

### Phase S1: Robot Agent And Local Manual Control

- Run robot agent on Raspberry Pi.
- Connect robot agent to firmware.
- Serve local technician UI.
- Stream one camera.
- Drive manually.
- Exercise normal and narrow-passage mobility profiles with attached and detached mast states.
- Generate a semantic site boundary without operator mapping and verify autonomous/remote-assisted exit rejection, uncertainty stop behavior, local-only manual transit, and automatic reconstruction after repositioning.
- Move yaw/elevation/extension manually.
- Toggle water.
- Show robot state and faults.

### Phase S2: Full Hardware Integration

- Add all camera roles.
- Add front stabilizer position, actuation, preload, and support-load controls.
- Add parking-brake/drive-hold state and physical mode transitions.
- Add narrow-passage speed/steering limits, mast travel-state checks, and proximity/clearance telemetry.
- Add battery/water/tank/tilt telemetry.
- Add state machine enforcement.
- Add command rejection logging.
- Add local job workflow.

### Phase S3: Remote Supervision

- Add robot-cloud connection.
- Add remote supervisor console.
- Stream selected camera remotely.
- Show robot/job/fault state remotely.
- Add remote pause.
- Add remote approval workflow.
- Log all remote interventions.

### Phase S4: AI/ML Service Integration

- Add request/response contract for AI/ML services.
- Send selected frames and robot context.
- Receive proposed targets and confidence.
- Display proposals to local/remote human.
- Enforce confidence, staleness, and safety gates.
- Fall back to manual workflow if AI/ML is unavailable.

### Phase S5: Deterministic Cleaning Pass

- Implement confirmed-target cleaning sequence.
- Execute bounded actuator path.
- Monitor water, battery, tilt, contact/fault signals, and E-stop.
- Support pause/resume/abort.
- Log pass result.

### Phase S6: Subscription And Fleet Hardening

- Add company accounts.
- Add role-based access.
- Add utilization and support telemetry.
- Add software update flow.
- Add maintenance counters.
- Add fleet-level reporting.

## 20. Software Acceptance Criteria

The first integrated software prototype is acceptable when:

- Local operator can connect to the robot and view live robot state.
- At least one camera stream is available locally.
- Raspberry Pi robot agent can exchange structured commands and state with firmware.
- Firmware enforces E-stop, watchdog, and actuator limits independently of the robot agent.
- Local UI can drive the chassis and move yaw/elevation/extension within configured limits.
- Local UI can control water on/off.
- Robot state machine rejects invalid commands.
- Autonomous and remote-assisted trajectories cannot leave the inferred semantic site region; semantic/localization uncertainty stops movement before the boundary, and exceptional crossing requires local manual transit without a per-job mapping workflow.
- Job workflow can mark windows complete, skipped, manual-cleaned, or needs second pass.
- Telemetry and fault logs are stored locally.
- Remote supervisor can view robot state when connectivity allows.
- Remote supervisor can pause or approve a bounded action without overriding local safety.
- AI/ML integration can receive a proposal and apply software-side gating, even if the first proposal source is a stub.
- Simulation/HIL runs use the same command/state semantics and stable actuator/frame identifiers as the robot software, and reject an incompatible dynamics-model manifest rather than silently remapping it.
- Robot falls back to manual workflow when AI/ML or remote services are unavailable.

## 21. Open Software Questions

1. Should the local technician UI be a robot-hosted web app or native mobile/tablet app?
2. What network connectivity should be assumed on target Irish residential sites?
3. Should command transport between Raspberry Pi and firmware start with UART, USB serial, or CAN?
4. Should ROS 2 be used internally during prototyping, or should the system start with a smaller custom robot agent?
5. What latency is acceptable for remote supervision and approval?
6. What is the explicit remote-operation permission matrix for view-only, target approval, pause, low-speed drive, pole movement, stabilizer deployment, fault recovery, and manual-inspection requests?
7. Which actions require local approval, remote approval, both approvals, or are forbidden remotely?
8. What local lockout and physical-presence checks are required before remote movement or stabilizer commands are accepted?
9. What image/video evidence can be stored without creating customer privacy problems?
10. What telemetry should support see by default versus only after company approval?
11. What minimum remote/fleet features are needed to justify the first subscription pilot?
12. What exact AI/ML contract should the future AI/ML technical implementation own?
13. What speed, acceleration, jerk, steering, cross-slope, and clearance thresholds define `NARROW_PASSAGE` after physical testing?
14. Which narrow-passage stops may an operator reset in place, and which require backing out or detaching the mast?
15. Which wind/load thresholds and recovery actions must execute entirely in firmware, and which estimates may be supplied by the robot agent?
16. How should v1 automatically reconstruct and localize semantic site stay/no-go regions without operator mapping or reliance on GNSS alone?
17. What stop buffer and confidence threshold are required at driveways, gates, public footpaths/roads, and neighbouring-property boundaries?
18. Which robot-description fields and identifiers are generated from CAD/model configuration, and which are owned by firmware or calibrated from the physical prototype?
