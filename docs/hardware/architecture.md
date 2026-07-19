# Hardware Architecture

Status: Draft / Deferred  
Priority: P2 productionization  
Date: 2026-06-29  
Owner: Maksym Riabov  
Related document: [PRD](../product/prd.md)

## 1. Purpose

This document defines the first hardware implementation direction for the on-ground window-cleaning robot. It translates the PRD into a mechanical and electrical system architecture that can be prototyped, tested, and revised.

Hardware implementation is P2 and must not displace the current software-only robotics-policy work. This document preserves product constraints and future design direction; it does not authorize current procurement, fabrication, firmware, or physical integration work.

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
- Mast mass estimates: manufacturer quotes indicate approximately `5 kg` for a mechanical internal-cable mast; use `8 kg` as a pessimistic design case. A comparable unpowered carbon-fiber water-fed pole is estimated around `1.5 kg`. The included hardware and mass distribution need confirmation.
- Pole mobility/transport state: contracted to approximately 1.5-2 m and held at a defined elevated travel angle/yaw pose. The current elevation mechanism supports approximately `75°` from the ground and a slightly forward-tilted pose is the leading mobility candidate; pole should be easily detachable for between-site transport.
- Cleaning support: two front crane-style stabilizer legs are the baseline support for mast operation; wider or four-axis stabilization remains conditional on measured stability.
- Initial wind assumption: Dublin city non-winter conditions; exact mean and gust limits remain to be measured. Gusting lateral wind is a primary load case because dense streets may channel wind approximately parallel to the facade and therefore across the robot's narrow axis.
- Property focus: two-storey residential and low-rise commercial exterior windows.

### Draft Chassis Reference

![Chassis concept draft](../images/chassis_concept_draft.png)

### Mast Angle Guidance CAD Reference

![Mast angle guidance CAD draft](../images/mast_angle_guidance_cad_draft.png)

This earlier CAD draft shows the water-fed mast mounted at an angle from the chassis with a guidance/actuation linkage near the mast base. In this architecture, the lead screw is not the mast extension system. It changes or guides the mast angle/elevation.

The current design is understood to support configurable elevation up to approximately `75°` from the ground. Increasing the elevation-actuator length/stroke could extend the mechanism toward `90°`, subject to linkage travel, load, end-stop, and near-singularity validation. A slightly forward-tilted elevated pose is the current mobility candidate rather than a mast laid longitudinally along the chassis.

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
- Two front crane-style stabilizer legs for mast operation.
- Optional additional stabilization if the measured operating envelope requires it.
- Optional mast-tip thrust-support hypothesis to evaluate for unloading forward pitch moment and opposing lateral disturbances.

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
    Chassis --> Stabilizers["2 front crane-style stabilizer legs"]
    Telescope -. candidate .-> Thruster["Mast-tip thrust experiment"]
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
- Provide a parking brake or equivalent validated fail-safe drive-hold mechanism so the rear wheel supports cannot roll during stabilizer deployment and mast operation.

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

### 4.4 Narrow Side-Passage Mobility

Narrow side gates and passages are expected on approximately 50% of target residential jobs, making this a baseline mobility case. Until representative Irish/UK sites are measured, use approximately `0.8 m` as a provisional minimum clear-width test case rather than a final market requirement.

The current approximate `400 mm` chassis width would leave about `200 mm` nominal clearance per side in a perfectly straight `800 mm` corridor. Real margin will be smaller because gate hinges/latches, downpipes, wall irregularities, wheel tracking error, guards, cameras, folded stabilizers, and bodywork all occupy or intrude into the swept envelope. The narrowest gate opening is also insufficient by itself; the complete route, corners, vertical clearance, cross-slope, drains, thresholds, and protrusions must be considered.

Attached-mast traversal requirements:

- Contract the mast to its approximately `1.5-2 m` travel length.
- Hold it at a fixed validated elevated mobility pose. The initial candidate is near the current approximately `75°` maximum and slightly tilted forward; no horizontal/longitudinal two-point cradle is assumed.
- Prevent yaw, elevation, and telescopic actuation while the chassis is moving, using actuator/brake state confirmation appropriate to the final mechanism.
- Include the brush, watertight camera, mast overhang, travel height, cables, and hose in the full three-dimensional swept-envelope calculation.
- Use a very-low-speed, low-acceleration, low-jerk mobility profile with constrained steering.
- Prefer straight entry and exit; do not assume the robot can turn in place inside a narrow corridor with an attached mast.
- Provide front and rear views suitable for precise supervised driving and reversing.
- Evaluate short-range side/front/rear proximity sensing or contact-safe bump sensing for clearance that cameras cannot reliably judge.
- Keep stabilizers fully retracted and mechanically contained inside the documented travel envelope.

If a gate, corner, or passage cannot accept the attached mast sweep safely, the intended fallback is to detach the mast, drive the base through in its smaller mobility envelope, and carry/reinstall the mast manually. The attachment and calibration workflow should therefore be quick enough for routine field use rather than treated only as a service procedure.

Narrow-passage stability validation should include attached and detached mast states, empty/full tank, cross-slope, one-wheel height changes at drains or paving edges, controlled braking/reversing, and contact or snag loads on the mast overhang. Outriggers cannot be deployed as a recovery mechanism inside the passage.

Travel-angle stability is a tradeoff, not an assumption. For a mass located distance `r` along the mast at angle `theta` from the ground, its forward offset is approximately `r * cos(theta)` and its height is approximately `r * sin(theta)`. Moving toward `90°` reduces forward gravity moment but raises the mass; a forward `75°` pose lowers it slightly while introducing a forward offset. The stability model must compare pitch margin, roll/cross-slope margin, dynamic response, clearance, and actuator geometry before the mobility angle is fixed.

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

The servo is enclosed underneath the black circular turntable. Its output
rotates that turntable, the trunnion, elevation mechanism, mast, and cleaning
head as one upper assembly about the vertical axis. The software model should
represent that output through the chassis-to-turntable yaw joint; it should not
add exterior servo geometry where the physical housing is hidden inside the
chassis.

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

Current mass evidence:

| Architecture | Preliminary mass | Interpretation |
| --- | --- | --- |
| Unpowered carbon-fiber water-fed pole | Approximately `1.5 kg` | Lightweight reference for a pole of roughly the required reach; does not include powered extension hardware. |
| Manufacturer-quoted mechanical internal-cable mast | Approximately `5 kg` | Current nominal powered-mast estimate; exact inclusion of sheaves, cable, winch/drive, locks, guides, and fittings must be confirmed. |
| Mechanical mast pessimistic case | `8 kg` | Stability and handling design case until the architecture and supplier scope are resolved. |

The additional mass should not be attributed to steel pulleys without a subsystem breakdown. Likely contributors include sheaves, cable, bearings, shafts, winch/capstan or drum, motor/gearbox, stage locks, collars/guides, fasteners, hose/camera routing, and structural reinforcement required by the extension mechanism.

Lead screw is not a mast extension candidate in the current architecture. It belongs to the mast angle/elevation guidance mechanism.

Tradeoffs to evaluate:

- Pneumatic extension may simplify distributed mast actuation, but adds compressor or pressure source decisions, valves, seals, air routing, leak modes, and control behavior under load.
- Internal-cable telescopic extension may align with antenna-style mast practice, but adds cable routing, pulleys/drums or winches, tension management, friction, backlash, and failure modes inside the mast.
- Both options affect center of mass, overturning moment, stiffness, serviceability, retraction reliability, and field repair complexity.

Internal-cable weight-reduction candidates to investigate:

- Keep the motor, gearbox, winch/capstan, and other heavy drive hardware at the mast base wherever the mechanism permits; base-mounted mass is less damaging than mass carried by an extending stage.
- Replace solid steel sheaves with appropriately rated aluminium or engineering-polymer sheaves where groove pressure, bearing fit, water exposure, wear, creep, impact, and fatigue testing permit. Steel may still be appropriate for compact shafts, bearing races, or highly loaded interfaces.
- Compare steel cable with appropriately rated lightweight synthetic line. Synthetic line can reduce moving mass but introduces abrasion, creep/elongation, bend-radius, termination, pretension, UV, contamination, and inspection questions.
- Minimize the number and diameter of moving sheaves without violating cable bend-radius and fatigue requirements.
- Separate fixed/base mass from moving-stage mass in every supplier quote and concept comparison.

These are investigation directions, not material selections. A lighter sheave alone may not materially change a `5-8 kg` complete mast if the drive, guides, locks, reinforcement, and cable system dominate.

### 5.4.1 Mast Architecture Decision Gate

The cable system remains a leading candidate for powered extension because a single base-mounted actuator can potentially coordinate multiple telescopic stages. It is not yet selected as the final architecture.

Compare at least four complete architectures:

1. Lightweight unpowered carbon-fiber pole with manual extension and locks.
2. Internal-cable mast redesigned around base-mounted drive hardware and lightweight moving components.
3. Pneumatic telescopic mast with its compressor/pressure source, valves, seals, locks, and control system included.
4. Hybrid manual coarse extension with powered fine positioning where that materially reduces moving mass and complexity.

The decision should compare complete system mass, moving-stage mass, center-of-mass curve over extension, stiffness/deflection, backlash, extension speed, controllability, safe behavior on power loss, collapse prevention, water ingress, fatigue life, field repair, supplier risk, and cost. Pole mass alone is not a valid comparison if the competing architecture moves compressor, winch, motor, or locking hardware into the chassis.

Mast extension speed is part of the stability envelope: acceleration, deceleration, and jerk create dynamic overturning loads while the center of mass is moving. Permitted speed should decrease as stability margin shrinks, and every command must remain stable through its worst-case stopping trajectory.

Recommended prototype path:

1. Validate reach and cleaning mechanics with a simple telescopic pole.
2. Use the approximately `1.5 kg` unpowered carbon-pole reference to establish the minimum practical mast stiffness, deflection, and manual cleaning behavior.
3. Obtain or reconstruct a stage-by-stage mass breakdown for the quoted approximately `5 kg` cable mast and identify the assumptions behind the `8 kg` case.
4. Bench-test the cable and pneumatic architecture risks before selecting powered extension.
5. Add powered extension once the required stroke, stiffness, hose/camera routing, moving mass, and safe locking behavior are understood.
6. Avoid complex nested powered extension until cleaning-head force and stability are proven.

For P0 software mechanics only, [Decision 0009](../decisions/0009-genesis-elastic-mast-representation.md)
uses five `1.5 m` estimated pultruded tubes at `50, 44, 38, 32, 26 mm` outside
diameter, `1.0 mm` wall, `125 GPa` effective bending modulus, and `1550 kg/m3`
density. Successive stages retain `0.25 m` overlap at the `6.5 m` reach. This
parameter set bounds a reproducible Genesis abstraction; it is not a laminate,
supplier, safe-working-load, buckling, fatigue, or production pole decision.
Measured tube sections, collars, moving hardware, payload, hose, and damping
supersede these estimates when they become available.

R5E keeps that `1.0 mm`, approximately `1.5 kg` case as the independent
unpowered reference but integrates the quoted `5 kg` mechanical internal-cable
case. Its provisional stiffness calculation uses the same five diameters with
`2.0 mm` walls: carbon material contributes `2.630 kg`, while the remaining
`2.370 kg` is distributed through the tube-link inertials as cable, drum,
guide, collar, fitting, and drive allowance. The powered Genesis prismatic
joints abstract the cable transmission that pushes/pulls the nested sections.
No visible ballast is added. This is a software mechanics case, not a cable
layout, motor sizing, locking, buckling, or physical design decision.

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

The standard v1 working brush width is `350 mm`. This is the default compromise
between useful sweep width and clearance inside narrow residential panes; a
wider head is not assumed by the autonomous coverage policy. The rigid carrier
must remain narrower than the compliant brush face so edge cleaning does not
require rigid carrier/frame contact. The P0 reference geometry places its
`60 mm`-high carrier against the lower edge of the `120 mm`-high brush, leaving
`60 mm` of compliant top overhang for the normally dirtier top edge. This is a
reference-assembly clearance requirement, not a released mounting drawing; a
physical design may use another arrangement only if its complete rigid envelope
preserves at least the same top access.

Initial cleaning-head mass assumption:

- Expected brush-head mass: approximately `350 g`, based on previously used water-fed brushes.
- Conservative first-pass brush-only design mass: up to `500 g`.
- A watertight camera is integrated behind the brush face within the rigid cleaning-head envelope for the P0 geometry. A physical prototype may place it elsewhere only if the complete module, enclosure, lens protection, mount, connector/cable, and strain relief preserve the brush's top and side edge clearance; these parts remain a separate additional mass at the pole tip.
- Compliance hardware, water fittings, local hose/cable, sensors, and retained water also add to the pole-tip mass.
- Final stability calculations should sum these items and use the measured complete moving-head assembly. The `350-500 g` range applies only to the brush, not the complete cleaning head.

Brush force is still unknown. The prototype should measure actual brush force during manual water-fed pole cleaning and during robot-controlled passes before final actuator sizing and safety thresholds are locked.

The cleaning head should not be rigidly overconstrained. Some compliance is necessary because the robot will not perfectly estimate facade geometry. A compliant mount reduces glass/frame impact risk and helps maintain contact during small base or pole errors.

Possible cleaning-head sensors:

- Contact switch.
- Load cell.
- Spring deflection sensor.
- Motor current inference from pole/elevation load.
- Small camera near the brush.

Actual brush-pose sensing remains an open P2 hardware decision. The leading
low-cost experiment uses one camera to observe three or four non-collinear
near-infrared emitters on the cleaning head, while actuator feedback, direct
contact/force sensing, and optional inertial evidence remain independent
inputs. The [brush-pose sensing investigation](../development/tasks/p2-brush-pose-sensing-investigation.md)
owns the candidate architecture, cost hypothesis, failure injections, and
decision gate. It does not select a production sensor or authorize safety-
critical motion from optical tracking alone.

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

A watertight camera integrated behind the brush face without protruding beyond
the rigid edge-clearance envelope is part of the current concept. It is valuable for:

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
- Added pole-tip mass from the camera, sealed enclosure, mount, connector, and strain relief.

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

### 10.1 Physical Movement Modes And Interlocks

The robot should use explicit physical movement modes. These modes are separate from operator authority or workflow states such as manual, assisted, paused, or cleaning.

| Physical mode | Allowed movement | Required configuration |
| --- | --- | --- |
| `TRANSPORT` | No powered site movement | Mast detached or contracted and mechanically secured; system disabled for vehicle transport. |
| `MOBILITY` | Chassis drive only | Mast fully contracted and held at its validated elevated travel pose, cleaning head parked, elevation and yaw actuation inhibited, stabilizers fully retracted, and water off. |
| `STABILIZING` | Stabilizer deployment and preload only | Chassis stopped and parking brake or validated fail-safe drive-hold engaged; mast remains in its mobility-safe configuration. |
| `MAST_OPERATION` | Yaw, elevation, extension, and cleaning-head motion | Chassis drive hard-inhibited; two front stabilizers deployed, ground contact confirmed, and required preload measured. |
| `CONTROLLED_RECOVERY` | Only the bounded movements selected for the active fault | Chassis drive remains inhibited unless a specific recovery procedure explicitly allows it. |
| `FAULT_LOCKOUT` | No powered movement except the separately validated emergency response | Fault reason latched until the required local reset and readiness checks pass. |

For v1, chassis driving and mast operation are mutually exclusive. Firmware must reject drive commands whenever any of the following is true:

- Mast extension is outside its contracted home range.
- Mast elevation or yaw is outside the validated mobility window.
- Cleaning head is not in its parked travel state.
- A stabilizer is deployed or is not positively confirmed retracted.
- The physical movement mode is not `MOBILITY`.

Conversely, firmware must reject mast elevation, yaw, and extension commands until chassis speed is zero, the parking brake or validated fail-safe drive-hold is engaged, the robot has entered `STABILIZING` or `MAST_OPERATION`, and the required support checks have passed. This mutual exclusion must be enforced by the low-level controller even if the Raspberry Pi, remote operator, or AI/ML layer requests an invalid command.

`NARROW_PASSAGE` is a constrained profile inside `MOBILITY`, not a separate physical mode. It retains every `MOBILITY` interlock while applying tighter speed, acceleration, jerk, steering, proximity, and mast-swept-envelope limits.

### 10.2 Baseline Stability

The baseline stability strategy should include:

- Low center of gravity.
- Water and battery mass placed low.
- Wide-enough wheelbase for the working envelope.
- No chassis driving while the mast is extended or outside its validated elevated mobility pose; no mast actuation while the chassis is moving.
- Interlocks based on tilt, extension length, yaw/elevation angle, and tank fill state.
- Conservative software limits before maximum theoretical reach.

The initial environmental assumption is Dublin city non-winter operation. That is a useful commercial starting point, but it is not a stability spec. The prototype still needs measured wind/load thresholds before field operation limits can be finalized.

The robot should never assume that software correction can fully compensate for poor mechanical stability. Mechanical stability comes first.

### 10.3 Wind And Gust Stability

Wind is a high-priority feasibility and simulation input, not a final operating-limit checkbox. The target-site hypothesis is that dense UK/Ireland housing can channel wind along the street, approximately parallel to the facade and lateral to a robot positioned facing the window. Direction, shielding, and turbulence will vary around corners, gaps, roofs, and neighbouring buildings, so a single forecast wind speed is insufficient.

For preliminary analysis, aerodynamic force may be approximated as `F = 0.5 * rho * Cd * A * v^2`, where `rho` is air density, `Cd` is drag coefficient, `A` is projected area, and `v` is relative wind speed. Because force scales with `v^2`, gusts are disproportionately important. The stability model should integrate distributed load and moment along the telescopic stages and add concentrated drag from the brush, watertight camera/enclosure, hose/cable, and other projected pole-tip area. It must evaluate the wind vector against every support-polygon edge; lateral wind may make roll about a side edge more limiting than forward pitch.

Required wind/load representation:

- Mean wind vector at the robot.
- Gust amplitude, rise time, duration, and repetition.
- Rapid direction changes and lateral load reversal.
- Street-channelled lateral flow and turbulent/corner cases.
- Projected area and drag uncertainty for every mast extension, yaw, and elevation pose.
- Combined cases with slope, empty/full tank, brush contact/loss of contact, hose drag, and mast movement.
- Sensor latency, filtering delay, stale data, under-reading, and disagreement between wind estimate and measured structural/support loads.

The safety controller should use wind estimates to prevent entry into an unsafe pose, while direct mast/support load measurements detect the actual resulting disturbance. Weather services are planning inputs only. A local or handheld anemometer can support pre-job checks; mast-height or mast-tip wind sensing may be useful during instrumented trials, but any production sensor must justify its pole-tip mass, water exposure, wall-flow bias, and maintenance burden.

Wind response should be staged and hysteretic so gust noise does not repeatedly change state:

- Reduce permitted extension and mast speed as wind/load uncertainty or measured overturning moment increases.
- Reject new extension or cleaning passes above the pose-specific operating threshold.
- Pause cleaning and follow a validated low-moment retraction/lowering trajectory before the emergency threshold is reached.
- Enter fault lockout if measurements are stale, contradictory, or remain above the recovery envelope.

The robot must remain stable if brush contact disappears during the wind event. Retraction is not automatically safe: its acceleration and changing mass distribution must remain inside the predicted stability envelope throughout the stopping and recovery trajectory.

### 10.4 Stabilizer Legs

Two front crane-style stabilizer legs are the baseline support arrangement for mast operation. They create the forward support needed to resist the mast overturning moment; the chassis must not drive while they are deployed.

The baseline plan-view geometry should deploy the legs symmetrically forward and outward rather than parallel to the robot centerline. Evaluate each leg at approximately `30-45°` from the robot's forward axis: for deployed length `L` and angle `theta`, forward reach is `L * cos(theta)` and lateral spread per side is `L * sin(theta)`. A `30°` leg emphasizes forward support, while `45°` gives equal forward and lateral components. The final angle and length must come from the required support polygon, wind envelope, leg loads, collision sweep, ground conditions, and available site clearance.

Recommended staged approach:

1. Measure the wheels-only stability envelope on a restrained test rig for model calibration and limited bench operation.
2. Validate mast operation using two front stabilizer legs and the braked rear-wheel supports.
3. Add wider or four-axis stabilization only if two front legs and constrained yaw do not provide enough measured margin.

Two front legs are attractive because:

- They add less cost and complexity than four.
- They address forward tipping during facade contact.
- They may be enough if the robot mostly cleans in front of itself.

Four-leg stabilization may be needed if:

- Side loads dominate.
- Lateral wind load exceeds the roll margin provided by the two front legs and rear wheel supports.
- The yaw range is large.
- The robot must clean windows offset far to the side.
- Ground is uneven enough that two legs do not stabilize roll.

Leg requirements:

- Fast deployment.
- Fixed or measured plan-view deployment geometry within the validated approximately `30-45°` forward-outward range.
- Simple foot pads.
- Positive position confirmation and direct support-load sensing.
- Measured preload before mast operation is enabled.
- Continuous detection of leg unloading or ground settlement.
- Mechanical robustness on paving, grass, and gravel.
- Interlock so mast operation cannot start unless both front stabilizers are deployed and carrying the required load.
- Interlock so chassis drive cannot start unless all stabilizers are fully retracted.

The two front legs should be evaluated at multiple angles and extension lengths within the provisional `30-45°` range. If passage width, property obstacles, or leg kinematics prevent sufficient lateral spread, the operating envelope may require constrained mast yaw/reach or additional rear/side support.

### 10.5 Stability Sensing And Packaging

A bulky multi-axis force/torque sensor directly under the mast is useful on a test rig but is not assumed to fit the production turret. Candidate measurements should be evaluated in this order:

1. Direct load sensing at the front stabilizer feet and selected wheel or axle supports. These measurements show support unloading and allow the current center of pressure to be estimated directly.
2. Elevation-actuator force measurement using an inline load cell, instrumented clevis pin, or calibrated actuator current. Combined with elevation geometry, this estimates a major component of the mast-base moment.
3. Strain gauges bonded to a deliberately defined mast bracket, trunnion support, or narrow structural load path. A full bridge can add little packaging volume, but requires calibration, temperature compensation, waterproofing, and protection from assembly preload.
4. An instrumented mast trunnion or pivot pin. This can replace an existing pin with little additional envelope, although pivot reaction and actuator force may both be required to reconstruct the complete external moment.
5. A multi-axis force/torque sensor or instrumented turret plate for prototype correlation if packaging and budget permit.

The production safety decision does not require a single sensor named "mast moment." It can fuse support loads, actuator force, mast geometry, IMU state, and the mass model. For the early prototype, temporary strain instrumentation around the mast mount is still valuable for validating the calculated model even if it is removed from the production design.

### 10.6 Parameterized Stability Model And Mass Budget

The immediate engineering deliverable is a parameterized stability model backed by a component mass budget. Existing chassis dimensions, CAD, quoted platform data, and previously recorded component parameters should seed the model; undocumented parameters should be imported from the earlier project material or measured.

The model should represent:

- Wheel, rear-wheel/front-stabilizer, and any later support polygons.
- Component mass and center-of-mass position, including the separately tracked telescopic mast stages.
- Mast architecture cases using approximately `1.5 kg` for the unpowered carbon-pole reference, `5 kg` for the quoted mechanical-cable mast, and `8 kg` for the pessimistic mechanical-mast case; each requires its own extension-dependent mass distribution rather than a single point mass.
- Brush-only mass using `350 g` nominal and `500 g` conservative cases until measured.
- Watertight cleaning-head camera-package mass as a separate pole-tip parameter, including enclosure, mount, connector/cable, and strain relief.
- Remaining cleaning-head mass from compliance hardware, fittings, sensors, local hose/cable, and retained water; the model should sum all head parameters into the complete moving-head assembly.
- Mast extension, yaw, elevation, and horizontal wall offset.
- Mobility travel-angle cases around the current `75°` capability and a possible future `90°` mechanism, including forward pitch moment, elevated center of mass, and cross-slope roll margin.
- Empty, half-full, and full tank states, including an uncertainty allowance for slosh.
- Chassis slope and acceleration during mobility.
- Narrow-passage attached/detached mast configurations, cross-slope, wheel-height disturbances, braking/reversing, and overhang contact or snag cases.
- Brush contact force, distributed and pole-tip aerodynamic loads, mean/gust wind vectors, hose drag, and other external load cases.
- Optional mast-tip thrust magnitude, direction, application point, unit mass/drag, power state, control latency, and failure state.
- Sensor and parameter uncertainty.

For each configuration and proposed movement, it should calculate the restoring and overturning moment around every support-polygon edge, identify the limiting edge, and expose a signed stability margin. Brush contact with the building must not be required to keep that margin positive; loss of brush contact should remain a safe load case.

### 10.7 High-Priority Wind Simulation Gate

Wind scenarios are field-trial blocking at the relevant mast envelope. Early Genesis work does not require CFD: apply equivalent distributed mast loads and concentrated head loads with realistic force profiles, timing, direction, uncertainty, and control/sensor latency.

The minimum matrix should cross:

- `1.5 kg`, `5 kg`, and `8 kg` mast architecture cases and their extension-dependent mass distributions.
- Contracted, partial, and full extension; representative yaw/elevation poses.
- Wheels-only restrained bench cases, baseline front stabilizers, and any wider/four-support candidate.
- Front stabilizer angles and extension lengths spanning the provisional `30-45°` forward-outward geometry.
- Empty and full tank; level ground and allowed cross-slope.
- Steady lateral wind, ramp gust, step gust, repeated gusts, direction reversal, and turbulent/channelled profiles.
- Normal sensing, delayed/filtered sensing, stale/under-reading wind estimate, and support/mast-load disagreement.
- Cleaning contact, sudden brush-contact loss, mast motion, and commanded pause/retraction.
- Mast-tip thrust disabled, upward unloading, lateral counterforce, and combined/vectoring cases where the candidate mechanism supports them.
- Nominal thrust, partial thrust, saturation, delayed response, erroneous direction, and sudden total thrust loss at the least favorable point in a gust or mast movement.

Each scenario should verify support loads, side-edge stability margin, actuator loads, mast deflection proxy, command rejection, warning timing, and whether the full abort/retraction trajectory remains safe. A failed high-priority wind scenario blocks the corresponding physical field-trial envelope until the mechanical design, support geometry, sensing, controller, or operating limit is changed.

### 10.8 Mast-Tip Thrust-Support Hypothesis

A propeller or other thrust unit mounted near the upper end of the water-fed pole is a hypothesis to test, not an assumed source of stability. In an idealized model, force applied near the tip acts through a long moment arm: an upward component could unload forward pitch moment from mast/head weight, while a lateral component could oppose wind-induced roll or mast deflection. Whether the complete installed system provides any net benefit remains unknown once its mass, projected area, vibration, power system, response, and failure modes are included.

No product architecture should depend on this concept until simulation and restrained-rig tests demonstrate a repeatable net improvement over passive alternatives. The first test article should prefer a guarded or ducted unit mounted below or behind the cleaning head, with its thrust vector and airflow kept away from the glass, water jets, camera view, hose, gutters, cables, and people. Fixed-axis upward assist is mechanically simpler; lateral or combined assistance requires either multiple units or a validated vectoring mechanism.

Hypothesized effects to measure:

- Change in effective gravity-induced pitch moment for a `5-8 kg` powered mast at long extension.
- Change in lateral-wind and gust moment when counterforce is applied near the mast tip.
- Change in mast deflection and base/elevation-actuator load in selected poses.
- Net change in usable reach/wind envelope after all added mass, drag, power, and control constraints are included.

Risks:

- Added pole-tip mass, projected area, vibration, and drag may erase part of the stability benefit when the unit is off or saturated.
- Safety hazard near people, windows, gutters, and cables.
- Noise.
- Peak and sustained power draw, battery impact, and high-current cabling along the mast.
- Water exposure.
- Propeller wash disturbing water delivery, the camera image, loose debris, or the local wall-flow field used for wind estimation.
- Debris ingestion.
- Control latency, thrust-estimation error, actuator saturation, and oscillation when responding to turbulent lateral wind.
- Sudden thrust loss becoming an immediate overturning load step at maximum extension.
- Certification and insurance complications.

Decision and safety rules:

- Keep it outside the baseline architecture unless complete-system simulation and restrained testing show a material net benefit.
- Define separate passive and thrust-assisted operating envelopes only if the experiment passes that decision gate.
- The baseline commercial envelope should remain stable with thrust disabled.
- An extended thrust-assisted envelope may be investigated only if the support polygon retains a positive failure margin long enough for a validated stop/lower/retract response after sudden thrust loss; active thrust must not be the sole barrier preventing an immediate unrecoverable tip.
- Loss of thrust telemetry, command freshness, power margin, or directional authority must block entry into the assisted envelope and trigger its validated recovery trajectory.

Evaluation path:

- Do not make thrust assist part of the baseline commercial architecture.
- Evaluate it as a restrained test-rig experiment alongside the `5 kg` and `8 kg` mast cases, where the tip-applied unloading hypothesis is most relevant.
- Measure complete installed mass, thrust vector, force-versus-power curve, response time, vibration, mast deflection, and net base/support moment rather than evaluating free-air thrust alone.
- Compare its complete mass, cost, fragility, power, and maintenance burden against longer/wider stabilizers, four-point support, reduced reach, and mast weight reduction.
- Prefer stabilizer legs, better chassis geometry, lower center of gravity, and conservative reach limits until the assisted design demonstrates a net benefit and safe failure behavior.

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
- Recover the mast supplier quotes and identify exactly what is included in the approximately `5 kg` figure, including stage masses, cable/sheaves, drive hardware, locks/guides, and center-of-mass information if available.
- Add the internal tank, pump, cameras, battery, and stabilizer volume into the CAD envelope.
- Import previously documented component parameters and create the first subsystem mass budget.
- Build the parameterized stability model from the existing approximate `750 mm x 400 mm` chassis geometry, measured mass properties, mast configurations, and support geometry.

### Phase H1: Chassis And Drive Prototype

- Validate wheeled movement on paving, concrete, grass edge, gravel, and shallow thresholds.
- Validate one-person unload and handling.
- Validate battery mounting and basic electronics enclosure.
- Validate local emergency stop and motor disable behavior.
- Validate the `MOBILITY` interlock with the mast contracted at its elevated travel pose; verify that drive is rejected for extension, yaw/elevation outside the mobility window, attempted mast actuation, or stabilizer-deployed states.
- Validate attached- and detached-mast traversal through an approximately `0.8 m` provisional test corridor with representative gate protrusions, corners, drains, cross-slope, reversing, and reduced-clearance stop conditions.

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
- Complete the mast architecture decision gate using full-system and moving-stage mass budgets, including the `5 kg` quoted and `8 kg` pessimistic cable-mast cases.
- Validate hose/cable routing.
- Validate extension stiffness and cleaning-head stability.
- Measure stability at empty/half/full tank states.

### Phase H5: Cameras And Retractable Mast

- Add chassis cameras.
- Add elevated retractable camera.
- Add pole/cleaning-head camera.
- Validate field of view, water exposure, vibration, and cable routing.

### Phase H6: Stabilization And Recovery

- Measure the restrained wheels-only envelope for model validation.
- Validate mast operation on the baseline two front stabilizer legs with direct support-load sensing.
- Add wider or four-leg stabilization only if the two-front-leg envelope is insufficient.
- Test self-righting as a recovery experiment.
- If the heavy powered-mast cases remain limiting, test guarded mast-tip thrust assist on a restrained rig and compare net support moment, gust response, and sudden-loss behavior against passive alternatives.

## 14. Hardware Acceptance Criteria

The first hardware prototype is ready for integrated software testing when:

- It can be transported in a company vehicle and unloaded by one trained person.
- It can drive slowly on representative house-side terrain.
- It prevents chassis driving unless the mast and cleaning head are in their validated mobility-safe state and every stabilizer is confirmed retracted.
- It can support the water-fed pole assembly in a controlled raised position.
- It prevents mast operation until chassis motion is stopped, the parking brake or validated fail-safe drive-hold is engaged, and both front stabilizers are deployed with confirmed support load.
- It verifies the deployed front-leg angle/geometry and support loads before using the corresponding forward/lateral stability envelope.
- It can traverse the validated narrow-passage test envelope in the constrained mobility profile without collision, mast sweep outside the envelope, uncontrolled steering, or loss of stability.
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
25. What yaw, extension, slope, and external-load envelope can the baseline two front stabilizer legs safely support before wider or four-axis stabilization is required?
26. Which compact stability-sensing combination gives sufficient independent coverage: stabilizer/wheel support loads, elevation-actuator force, strain-gauged bracket, instrumented trunnion pin, or temporary multi-axis prototype instrumentation?
27. Can a guarded mast-tip thrust unit provide a net stability benefit after its installed mass, drag, vibration, power system, and failure margin are included, particularly for the `5 kg` and `8 kg` mast cases?
28. Is fixed upward unloading sufficient, or would lateral/combined thrust or vectoring be required to address street-channelled wind without introducing unacceptable control complexity and fragility?
29. Is self-righting worth designing for early, or should the first prototype focus entirely on tip prevention?
30. What minimum clear gate width and continuous passage geometry should define the product envelope, given the provisional `0.8 m` hypothesis and expected use on approximately 50% of residential jobs?
31. What maximum attached-mast overhang and steering angle are safe in the narrow-passage profile, and when must the mast be detached?
32. Which proximity or contact sensors provide reliable short-range wall, gate-post, downpipe, and mast-overhang clearance outdoors?
33. Should the mobility pose remain near the current approximately `75°` limit or should actuator length/stroke be increased toward `90°`, after comparing pitch moment, center-of-mass height, cross-slope roll margin, clearance, linkage loads, and actuator behavior?
34. What exact components and scope are included in the manufacturer-quoted approximately `5 kg` mechanical-cable mast, and what drives the `8 kg` pessimistic case?
35. How is mass distributed by telescopic stage for the approximately `1.5 kg`, `5 kg`, and `8 kg` mast cases at contracted, partial, and full extension?
36. Can the cable mast use lighter sheaves or synthetic line, and what groove pressure, bend radius, abrasion, creep, fatigue, termination, water, and service-life constraints govern those choices?
37. Does a base-driven cable mast, pneumatic mast, manual pole, or hybrid architecture provide the best full-system stability, stiffness, reliability, serviceability, and cost?
38. What front-leg angle and deployed length within the provisional `30-45°` forward-outward range satisfy both forward pitch and lateral-wind roll margins across realistic site-clearance constraints?
39. What stage-specific outside diameters, wall thicknesses, laminate schedules,
    overlap lengths, collar stiffness, and boundary conditions define the
    carbon-fiber mast's bending, damping, buckling, and recovery behavior?
40. Which representation—one-dimensional beam/FEM, reduced rigid segments with
    compliance, or a Genesis-native deformable body—preserves the required
    elastic behavior and 3D collision/contact coherence inside the P0 CPU
    budget? This is the separate
    [elastic-mast task](development/tasks/p0-genesis-elastic-mast.md); the R1
    rigid visual model does not answer it.
41. Can the proposed low-cost monocular active optical marker channel meet the
    hazard-derived brush-pose error, latency, availability, and diagnostic
    bounds outdoors, or must it be upgraded with global shutter, stereo,
    structural sensing, or another independent channel? See the
    [brush-pose sensing investigation](../development/tasks/p2-brush-pose-sensing-investigation.md).
