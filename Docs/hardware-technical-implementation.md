# Hardware Technical Implementation

Status: Draft  
Date: 2026-06-29  
Owner: Maksym Riabov  
Related document: [PRD](./PRD.md)

## 1. Purpose

This document defines the first hardware implementation direction for the on-ground window-cleaning robot. It translates the PRD into a mechanical and electrical system architecture that can be prototyped, tested, and revised.

The design is intentionally close to a compact fire-extinguishing robot architecture: a mobile ground chassis with a rotating top assembly. The major difference is that this robot performs a contact task. A fire-extinguishing robot mostly aims a nozzle. This robot must push a brush against glass, maintain contact force, move in a cleaning pattern, manage a water-fed pole, and remain stable while the pole is extended.

## 2. Reference Inputs

### Product Constraints From PRD

- Customer: window cleaning companies.
- Operating mode: on-ground robot, no wall climbing.
- Between-site transport: company truck, van, or service vehicle.
- Deployment: quick setup by a human technician.
- Autonomy: AI-assisted, with local and remote human oversight.
- Runtime target: 4 hours on rechargeable battery.
- Water: primary supply from the cleaning company's vehicle-mounted DI/purified-water system, plus a small onboard internal clean-water tank used as an access reserve for harder-to-reach locations such as backyards where hose routing is impractical.
- Chassis weight target: less than 10 kg without water supply; approximately 20 kg with water supply. Telescopic mast mass is tracked separately.
- Pole/mast material: detachable carbon-fiber telescopic mast/pole.
- Pole reach target: approximately 6.5 m maximum extension/reach, to validate against stability and cleaning quality.
- Mast extension candidates: pneumatic extension or antenna-style telescopic mast with internal cables; both are expected to add significant mast subsystem weight.
- Pole transport state: contracted to approximately 1.5-2 m for driving/transport; pole should be easily detachable.
- Initial wind assumption: Dublin city non-winter conditions; exact maximum safe wind speed remains to be measured.
- Property focus: two-storey residential and low-rise commercial exterior windows.

### Draft Chassis Reference

![Chassis concept draft](../docs/images/chassis_concept_draft.png)

### Mast Angle Guidance CAD Reference

![Mast angle guidance CAD draft](../docs/images/mast_angle_guidance_cad_draft.png)

This earlier CAD draft shows the water-fed mast mounted at an angle from the chassis with a guidance/actuation linkage near the mast base. In this architecture, the lead screw is not the mast extension system. It changes or guides the mast angle/elevation.

The earlier draft appears to assume:

- Approximate plan footprint: `750 mm x 400 mm`.
- Approximate height in one view: `395 mm`.
- Minimum ground clearance note: `60 mm`.
- Draft mass note: `20 kg`.
- Rotating top/base concept.
- Earlier camera notes: cameras at cart front/back/top.
- Torque notes: `40 N*m` minimum torque, `80 N*m` continuous upward payload torque max.
- Rotation speed note: `0.65 RPM`.
- Chassis cost/quote context: approximately `$2.5k`.

These values are useful as inherited design context, not final validated requirements. The old draft does not account for the added internal water tank, revised camera set, full water-fed pole assembly, stabilizers, or final battery sizing.

## 3. System Overview

The robot consists of:

- Wheeled chassis.
- Rotating horizontal base/yaw stage.
- Linear actuator for vertical pole movement/elevation.
- Telescopic water-fed pole or mast-like extension mechanism.
- Cleaning head with water-fed brush and rinse jets.
- Hose input and internal clean-water tank.
- Four-camera perception system.
- Retractable elevated camera mast.
- Battery and power distribution.
- On-device compute sufficient for video streaming and robot gateway duties.
- Low-level actuator and safety controller.
- Optional stabilization legs.
- Optional experimental top-mounted thrust assist.

```mermaid
flowchart TD
    Vehicle["Company truck / van"] --> Chassis["Wheeled chassis"]
    Chassis --> Drive["Drive motors and wheels"]
    Chassis --> Battery["Battery pack"]
    Chassis --> Tank["Internal clean-water tank"]
    Chassis --> Pump["Pump / valve / hose input"]
    Chassis --> Yaw["Servo yaw base"]
    Yaw --> Elevation["Linear actuator elevation stage"]
    Elevation --> Telescope["Telescopic water-fed pole"]
    Telescope --> Head["Brush / rinse cleaning head"]
    Chassis --> Cameras["2 chassis cameras"]
    Chassis --> CameraMast["Retractable elevated camera"]
    Telescope --> HeadCamera["Pole or cleaning-head camera"]
    Chassis --> Stabilizers["Optional stabilizer legs"]
    Telescope --> Thruster["Optional thrust assist"]
```

## 4. Chassis

### 4.1 Baseline Choice: Wheeled Rather Than Tracked

The first chassis should be wheeled rather than tracked.

Reasons:

- Lower cost.
- Simpler sourcing.
- Lower mechanical complexity.
- Less maintenance.
- Better efficiency on hard surfaces.
- Easier cleaning after wet jobs.
- More compatible with quick transport in a van or service vehicle.

Tradeoffs:

- Wheels are less capable than tracks on mud, deep gravel, wet grass, and uneven garden terrain.
- Wheels are more sensitive to getting stuck between paving edges, loose stones, and lawn borders.
- Larger wheels may be needed, which increases packaging constraints.

Implementation direction:

- Start with a four-wheel chassis if the existing quote/platform already supports it.
- Prefer rubber pneumatic or semi-pneumatic tires over small hard wheels.
- Keep speed low; this is not a transit vehicle.
- Optimize for site positioning, not long-distance travel.
- Treat rough grass and rocks as low-speed supported terrain only after testing.

### 4.2 Chassis Dimensions

The earlier draft footprint of approximately `750 mm x 400 mm` is a reasonable starting point because it is narrow enough for residential side access and long enough to provide some pitch stability.

The key packaging tension is between:

- Narrow width for side passages.
- Wide stance for stability with an extended pole.
- Low height for transport.
- Enough internal volume for battery, tank, pump, electronics, and cable routing.

Initial target:

- Length: approximately `750 mm`, to be revalidated.
- Width: approximately `400 mm`, to be revalidated.
- Ground clearance: at least the earlier `60 mm` note if outdoor terrain testing supports it.
- Chassis dry weight: target less than `10 kg`, excluding separately weighed telescopic mast.
- Chassis wet/operating weight: approximately `20 kg`, excluding separately weighed telescopic mast.
- Telescopic mast/pole mass: tracked separately from chassis/base mass.

The `10 kg` chassis dry weight target is ambitious if the robot includes drive motors, battery, yaw base, actuators, cameras, pump, electronics, tank, and pole mount. The detachable carbon-fiber telescopic mast is weighed separately, but its mass distribution still matters for stability and overturning calculations.

### 4.3 Weight Distribution

The chassis should keep heavy components low:

- Battery low and central.
- Internal water tank low and central.
- Pump low and close to tank/hose inlet.
- Actuator base low where practical.
- Compute and electronics protected but not mounted high unless needed for signal/cable routing.

The water tank may improve stability when full, but the design must not rely on a full tank to be safe. Stability must be validated at:

- Empty tank.
- Half tank.
- Full tank.
- Hose connected.
- Hose dragging or pulling lightly from the side.
- Pole retracted.
- Pole extended.
- Pole extended with brush contact.

## 5. Water-Fed Pole Assembly

### 5.1 Axes Of Motion

The water-fed pole movement should be split into three primary axes:

| Axis | Function | Proposed mechanism | Notes |
| --- | --- | --- | --- |
| Yaw | Rotate pole around a vertical axis on the chassis | Servo-powered horizontal base / turret | Controls left-right aiming and pane selection from a fixed base position. |
| Elevation | Move pole vertically / change pitch angle | Linear actuator mounted on rotating base | Raises and lowers the pole/head against the facade. |
| Extension | Increase pole reach | Telescopic pole or mast-like mechanism | Reaches upstairs windows while staying compact for transport. |

This separation is important because it keeps the control problem understandable:

- Yaw controls lateral sweep and window targeting.
- Elevation controls vertical placement and contact approach.
- Extension controls reach and working height.

### 5.2 Yaw Stage

The yaw stage is the powered horizontal base where the water-fed pole assembly is mounted. It should rotate slowly and predictably rather than "spin" in the high-speed sense.

Implementation requirements:

- High torque at low speed.
- Absolute or homed position feedback.
- Mechanical hard stops or software-defined safe range.
- Cable and hose routing that cannot wind up destructively.
- Emergency stop behavior that removes drive torque or commands a safe brake state.

The earlier draft notes `40 N*m` minimum torque and `80 N*m` continuous upward payload torque max. These values should be treated as first-pass actuator sizing references. They need validation against:

- Full pole length.
- Cleaning head mass.
- Hose mass and drag.
- Brush contact force.
- Wind load.
- Dynamic motion.
- Inclined ground.
- Tank fill state.

### 5.3 Elevation Stage

The elevation stage should use a linear actuator or lead-screw guidance mechanism mounted near the rotating base to change the mast angle. This mechanism raises and lowers the water-fed pole by controlling the mast pitch, not by extending the telescopic sections.

Implementation requirements:

- Position feedback.
- Limit switches or hard end-stop detection.
- Current sensing or load sensing.
- Mechanical linkage designed for worst-case moment at maximum extension.
- Lead screw or linear actuator treated as the mast angle/elevation guide, not the telescopic extension mechanism.
- Low-speed controllability near glass.
- Fail-safe behavior if power is lost.

The elevation actuator or lead-screw guidance mechanism is likely to experience high loads because the pole behaves like a lever. The first prototype should include conservative speed limits and current limits. It should be impossible for software to command a fast uncontrolled swing near a window.

### 5.4 Telescopic Extension

The water-fed pole should be telescopic. It needs to compact for transport and extend for second-storey work.

Current target:

- Maximum pole extension/reach: approximately `6.5 m`.
- Contracted length for driving/transport: approximately `1.5-2 m`.
- Pole should be a carbon-fiber telescopic mast/pole and easily detachable for transport, service, and recovery.

Possible approaches:

- Off-the-shelf carbon-fiber water-fed pole with motorized extension retrofit.
- Pneumatic extension system.
- Antenna-style carbon-fiber telescopic mast with internal cables.
- Hybrid approach: manual coarse extension for early prototype, powered fine adjustment later.

The two leading extension candidates are pneumatic extension and an antenna-style telescopic mast with internal cables. Both add significant mast subsystem weight and should be evaluated as part of the separately tracked mast mass budget rather than hidden inside the chassis target.

Lead screw is not a mast extension candidate in the current architecture. It belongs to the mast angle/elevation guidance mechanism.

Tradeoffs to evaluate:

- Pneumatic extension may simplify distributed mast actuation, but adds compressor or pressure source decisions, valves, seals, air routing, leak modes, and control behavior under load.
- Internal-cable telescopic extension may align with antenna-style mast practice, but adds cable routing, pulleys/drums or winches, tension management, friction, backlash, and failure modes inside the mast.
- Both options affect center of mass, overturning moment, stiffness, serviceability, retraction reliability, and field repair complexity.

Recommended prototype path:

1. Validate reach and cleaning mechanics with a simple telescopic pole.
2. Add powered extension once the required stroke, stiffness, and hose routing are better understood.
3. Avoid complex nested powered extension until cleaning-head force and stability are proven.

Key requirements:

- Extension length feedback.
- Anti-rotation behavior or known rotational alignment.
- Hose routing that does not kink or snag.
- Cable routing for cleaning-head camera or sensors if present.
- Mechanical lock or brake if the pole can collapse under load.
- Transport lock or quick detach mechanism so the pole cannot swing during vehicle transport.

### 5.5 Cleaning Head

The first cleaning head should be close to proven water-fed pole practice:

- Brush head.
- Rinse jets.
- Hose-fed clean water.
- Passive compliance between pole and brush.
- Optional contact sensor or force estimate.

The baseline design is brush-only. It should not include a squeegee or pad unless later tests show that the water-fed brush process cannot meet cleaning-quality targets.

Brush force is still unknown. The prototype should measure actual brush force during manual water-fed pole cleaning and during robot-controlled passes before final actuator sizing and safety thresholds are locked.

The cleaning head should not be rigidly overconstrained. Some compliance is necessary because the robot will not perfectly estimate facade geometry. A compliant mount reduces glass/frame impact risk and helps maintain contact during small base or pole errors.

Possible cleaning-head sensors:

- Contact switch.
- Load cell.
- Spring deflection sensor.
- Motor current inference from pole/elevation load.
- Small camera near the brush.

## 6. Water System

### 6.1 Supply Modes

The robot should support two supply modes:

1. Hose supply from the cleaning company's vehicle-mounted DI/purified-water system.
2. Small onboard internal clean-water tank for limited access-reserve operation, especially otherwise inaccessible backyards, awkward side passages, terraces, or other areas where routing the vehicle hose is impractical.

The robot should assume DI/purified water as the baseline cleaning input. Customer tap water should not be treated as the normal supply for streak-free exterior window cleaning.

The internal tank should not be sized or presented as the normal full-job water source. It is primarily a deployability feature for short isolated work. A 10 L tank is a useful first planning candidate: at a conservative water-fed brush flow of roughly `1.0-1.5 L/min`, it provides about `7-10 minutes` of continuous water-on time. Real elapsed work time can be longer because water should be off during repositioning, alignment, operator pauses, and movement between windows.

Tank mode should therefore use a conservation profile:

- Lower controlled flow than hose mode where cleaning quality allows.
- Automatic shutoff between active brush/rinse passes.
- Water-remaining estimate before starting a pane or group of panes.
- Early warning before the robot enters a backyard or access-constrained area with insufficient tank water.

### 6.2 Water Components

Likely components:

- Quick-connect hose inlet from vehicle DI/purified-water system.
- Internal access-reserve tank.
- Fill/drain points.
- Pump or controlled valve, depending on water pressure assumptions.
- Filter or strainer.
- Flow sensor or low-flow detection.
- Pressure relief or bypass if pump-based.
- Solenoid valve for water on/off.
- Hose route through yaw/elevation/telescope assembly.

### 6.3 Tank Placement

The tank should be low and central. Tank placement is a stability feature as well as a water feature.

Design concerns:

- Sloshing may affect stability.
- Tank fill level changes during operation.
- Tank must not leak onto electronics.
- Tank must be easy to fill, drain, and clean.
- The chassis draft did not include a tank, so packaging must be revalidated.

## 7. Camera And Perception Hardware

### 7.1 Camera Count

The current concept calls for four cameras. This implementation document assumes:

1. Front chassis camera.
2. Rear chassis camera.
3. Elevated retractable camera.
4. Pole or cleaning-head camera.

If the intended fourth camera is different, this allocation should be revised. The key design intent is to cover both navigation context and cleaning-head/window context.

### 7.2 Chassis Cameras

Two cameras should be mounted directly on the chassis.

Uses:

- Local driving.
- Remote supervision.
- Obstacle awareness.
- Site context.
- Recovery when the pole camera is obstructed or wet.

Likely placement:

- Front low/wide view.
- Rear or rear-side view for reversing and cable/hose awareness.

### 7.3 Elevated Retractable Camera

One camera should extend upward from the chassis to provide an elevated view of the facade and robot context. It should retract for vehicle transport and movement through tight spaces.

Possible deployment mechanisms:

- Small telescopic mast.
- Linear slide.
- Pneumatic lift.
- Cable-driven mast.

Recommended prototype path:

- Use a simple telescopic mast first.
- Make it manually deployable if that speeds field testing.
- Add powered retraction only after the camera view proves valuable.

The elevated camera should help with:

- Window detection.
- Pane selection.
- Remote situational awareness.
- Understanding the relation between chassis, pole, window, and obstacles.

### 7.4 Pole Or Cleaning-Head Camera

A camera near the pole or cleaning head is likely valuable for:

- Fine alignment.
- Confirming brush contact.
- Inspecting pane edges.
- Remote operator confidence.
- AI-assisted cleaning-path generation.

Risks:

- Water spray on lens.
- Vibration.
- Cable routing through telescoping sections.
- Exposure to impact.

Mitigations:

- Lens hood.
- Hydrophobic cover or replaceable transparent shield.
- Cable strain relief.
- Low-cost replaceable module.

## 8. Computing And Electronics Hardware

### 8.1 On-Device Compute

The on-device compute should be minimal. A Raspberry Pi-class device is likely sufficient for:

- Camera capture.
- Video streaming.
- Telemetry gateway.
- High-level command relay.
- Local UI or setup service.
- Basic health monitoring.

Heavy AI inference should not be assumed on the Raspberry Pi for the first version. If local AI is required later, add an accelerator or a stronger compute module after the video and control architecture are proven.

### 8.2 Low-Level Controller

Safety-critical actuator control should not depend only on the Raspberry Pi. Use a microcontroller or dedicated motor-controller layer for:

- Drive motor control.
- Yaw control.
- Linear actuator control.
- Extension control.
- Pump/valve control.
- Limit switches.
- Emergency stop chain.
- Watchdog behavior.
- Basic fault states.

This separation matters because video streaming or Linux process failures must not remove basic safety behavior.

### 8.3 Communications

Hardware should support:

- Local operator connection.
- Remote supervision connection where available.
- Robot-to-cloud telemetry.
- Video streaming.
- Service/debug access.

Likely hardware:

- Wi-Fi for local setup and site use.
- LTE/5G modem for remote oversight where customer Wi-Fi is unavailable.
- Optional Ethernet for bench testing.
- External antenna placement, possibly near the raised antenna position shown in the draft.

## 9. Power System

### 9.1 Battery Target

The robot should target 4 hours of operational runtime. The actual battery sizing must include:

- Drive motors.
- Yaw motor.
- Linear actuator.
- Extension mechanism.
- Pump or valve.
- Raspberry Pi.
- Cameras.
- LTE/Wi-Fi modem.
- Microcontroller and sensors.
- Possible stabilizer actuators.
- Possible camera mast actuator.

### 9.2 Voltage Architecture

Likely architecture:

- Main battery bus for motors and actuators.
- Regulated `5 V` rail for Raspberry Pi and cameras.
- Regulated `12 V` rail if cameras, modem, pump, or accessories require it.
- Protected low-voltage cutoff.
- Battery state measurement.
- Fuses or electronic protection per subsystem.

The exact battery chemistry and voltage should be chosen after actuator and pump sizing. A common prototype path is `24 V` for motors/actuators with DC-DC conversion for compute.

## 10. Stability

### 10.1 Baseline Stability

The baseline stability strategy should include:

- Low center of gravity.
- Water and battery mass placed low.
- Wide-enough wheelbase for the working envelope.
- Slow movement when the pole is raised.
- Interlocks based on tilt, extension length, yaw/elevation angle, and tank fill state.
- Conservative software limits before maximum theoretical reach.

The initial environmental assumption is Dublin city non-winter operation. That is a useful commercial starting point, but it is not a stability spec. The prototype still needs measured wind/load thresholds before field operation limits can be finalized.

The robot should never assume that software correction can fully compensate for poor mechanical stability. Mechanical stability comes first.

### 10.2 Stabilizer Legs

Stabilizer legs are optional but likely necessary for cleaning at height.

Recommended staged approach:

1. Test without legs at limited reach to establish baseline.
2. Add two front stabilizer legs if the first high-reach tests show front/side instability.
3. Add four-axis stabilization only if two front legs do not provide enough margin.

Two front legs are attractive because:

- They add less cost and complexity than four.
- They address forward tipping during facade contact.
- They may be enough if the robot mostly cleans in front of itself.

Four-leg stabilization may be needed if:

- Side loads dominate.
- The yaw range is large.
- The robot must clean windows offset far to the side.
- Ground is uneven enough that two legs do not stabilize roll.

Leg requirements:

- Fast deployment.
- Simple foot pads.
- Load sensing or position confirmation if feasible.
- Mechanical robustness on paving, grass, and gravel.
- Interlock so high-reach cleaning cannot start unless required stabilizers are deployed.

### 10.3 Optional Top-Mounted Thrust Assist

A propeller or thrust unit near the top of the water-fed pole may provide extra stabilizing force, but it should be treated as experimental and late-stage.

Potential benefit:

- Counter side loads.
- Reduce apparent pole deflection.
- Assist stability in certain arm positions.

Risks:

- Safety hazard near people, windows, gutters, and cables.
- Noise.
- Power draw.
- Water exposure.
- Wind interaction.
- Debris ingestion.
- Certification and insurance complications.

Recommendation:

- Do not make thrust assist part of the baseline commercial architecture.
- Consider it only as a controlled test-rig experiment if passive/mechanical stability is insufficient.
- Prefer stabilizer legs, better chassis geometry, lower center of gravity, and conservative reach limits first.

## 11. Self-Righting

The concept proposes using the water-fed pole to pick the robot back up if it falls sideways. This is plausible as a recovery concept, but it should not be assumed until tested.

Self-righting requirements:

- Detect fall orientation using IMU.
- Confirm no emergency-stop condition blocks motion.
- Confirm the pole and head are not trapped under the robot.
- Confirm no person is near the robot.
- Execute a slow, bounded recovery motion.
- Stop if actuator current, tilt, or motion does not match expected recovery profile.

Hardware implications:

- Pole/yaw/elevation structure must tolerate self-righting loads.
- Cleaning head should not be the primary load-bearing contact point unless designed for it.
- The robot may need sacrificial bumpers or side skids.
- Self-righting should be tested on soft ground and hard ground separately.

Self-righting is useful for field robustness, but preventing tip-over is higher priority than recovering from it.

## 12. Fire-Extinguishing Robot Analogy

The overall layout can borrow from fire-extinguishing robots:

- Compact outdoor chassis.
- Low-speed rugged movement.
- Rotating top assembly.
- Hose/water routing.
- Remote operator view.
- Onboard battery and communications.

The key differences:

- Window cleaning requires contact with fragile surfaces.
- Brush pressure must be controlled.
- The tool center point moves close to glass, frames, vents, and seals.
- Cleaning quality depends on coverage, not just aiming.
- Stability loads are driven by pole leverage and brush contact, not only nozzle recoil.

This means the hardware design should prioritize controlled contact and stability over raw chassis ruggedness.

## 13. Prototype Build Sequence

### Phase H0: Existing Design Rebaseline

- Collect old CAD, quotes, actuator datasheets, chassis quote, and supplier links.
- Confirm what the `$2.5k` chassis quote includes.
- Confirm whether the quoted chassis supports the torque, payload, and outdoor terrain requirements.
- Add the internal tank, pump, cameras, battery, and stabilizer volume into the CAD envelope.

### Phase H1: Chassis And Drive Prototype

- Validate wheeled movement on paving, concrete, grass edge, gravel, and shallow thresholds.
- Validate one-person unload and handling.
- Validate battery mounting and basic electronics enclosure.
- Validate local emergency stop and motor disable behavior.

### Phase H2: Pole Mount And Manual Cleaning Head

- Mount water-fed pole on a non-final support.
- Validate reach, brush contact, water routing, and cleaning quality.
- Measure loads and deflection before committing to final yaw/elevation actuators.

### Phase H3: Powered Yaw And Elevation

- Add servo-powered yaw base.
- Add linear actuator or lead-screw mast angle/elevation guidance.
- Add limit switches, position feedback, current sensing, and emergency stop integration.
- Test slow controlled contact with a mock window.

### Phase H4: Telescopic Extension

- Add powered or semi-powered telescopic extension.
- Validate hose/cable routing.
- Validate extension stiffness and cleaning-head stability.
- Measure stability at empty/half/full tank states.

### Phase H5: Cameras And Retractable Mast

- Add chassis cameras.
- Add elevated retractable camera.
- Add pole/cleaning-head camera.
- Validate field of view, water exposure, vibration, and cable routing.

### Phase H6: Stabilization And Recovery

- Test no-leg operating envelope.
- Add two front stabilizer legs if needed.
- Add four-leg stabilization only if required.
- Test self-righting as a recovery experiment.
- Consider thrust assist only after passive/mechanical options are exhausted.

## 14. Hardware Acceptance Criteria

The first hardware prototype is ready for integrated software testing when:

- It can be transported in a company vehicle and unloaded by one trained person.
- It can drive slowly on representative house-side terrain.
- It can support the water-fed pole assembly in a controlled raised position.
- It can deliver water to the cleaning head from hose or tank.
- It can perform repeated controlled brush contact on a test pane.
- It can stop drive, pole motion, and water actuation through emergency stop.
- It can report or expose basic hardware states: battery, water, tilt, actuator limits, and faults.
- It can mount the required camera set without blocking motion or transport.
- It has a documented safe operating envelope for reach, slope, tank fill, wind assumption, and stabilizer state.

## 15. Open Hardware Questions

1. What exactly was included in the `$2.5k` chassis quote?
2. Does the existing chassis quote include drive motors, motor controllers, wheels, battery, and enclosure?
3. Can the target chassis dry weight of less than `10 kg` survive the yaw base, actuator, pump, tank, electronics, cameras, and pole mount, excluding the separately weighed carbon-fiber telescopic mast?
4. Is the approximately `6.5 m` maximum pole extension/reach sufficient for the first target houses?
5. What maximum horizontal offset from wall should the first prototype support?
6. What brush contact force is needed for acceptable cleaning quality?
7. What side-load and wind-load assumptions should be used for Dublin city non-winter operation?
8. What maximum slope should be allowed for driving, positioning, and cleaning?
9. Which surface classes should the wheeled chassis support in v1: paving, concrete, tarmac, compact gravel, loose gravel, dry grass, wet grass, kerbs, shallow steps, or uneven garden edges?
10. What subsystem mass budget is required to prove or reject the less-than-10-kg dry chassis target, excluding the separately weighed carbon-fiber telescopic mast?
11. What is the carbon-fiber telescopic mast mass, center of mass, and mass distribution across extension lengths?
12. Should mast extension use a pneumatic system or an antenna-style internal-cable telescopic mechanism?
13. What are the mass, center-of-mass, stiffness, serviceability, and failure-mode differences between pneumatic and internal-cable mast extension?
14. What are the center-of-mass positions at empty, half-full, and full tank levels?
15. What are the support polygons for wheels-only, two-front-leg, and four-leg stabilization modes?
16. What pole overturning moments occur at `6.5 m` reach across expected yaw/elevation angles and wall offsets?
17. What stabilizer deployment thresholds should be used for reach, slope, wind/load, tank level, and brush force?
18. What brush type, bristle stiffness, jet pattern, and water flow rate are needed to clean without smearing dirt?
19. What cleaning-head compliance or spring mount is needed to protect glass, seals, frames, and vents?
20. What sensor strategy should estimate brush force: load cell, spring deflection, actuator current, contact switch, or a combination?
21. How should the cleaning head handle pane edges, corners, frames, Georgian bars, vents, and repeat passes?
22. Should the first prototype use manual telescopic extension before powered extension?
23. What tank capacity is useful without breaking weight and stability constraints? Is 10 L enough for the main access-reserve use case of otherwise inaccessible backyard windows?
24. Is onboard tank water always DI/purified water, and how is tank contamination controlled?
25. Are two front stabilizer legs enough for the expected cleaning envelope?
26. Is self-righting worth designing for early, or should the first prototype focus entirely on tip prevention?
