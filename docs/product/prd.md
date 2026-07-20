# Window Cleaning Robot PRD

Status: Draft
Date: 2026-06-21
Owner: Maksym Riabov
Product codename: TBD

## Concept References

![Commercial facade concept](../images/Gemini_Generated_Image_ek9noxek9noxek9n.png)

![Two-storey residential concept](../images/Gemini_Generated_Image_ov9itaov9itaov9i.png)

## 1. Summary

Build an on-ground window-cleaning robot for professional window cleaning companies. The robot autonomously drives around customer sites, positions a cleaning head against exterior windows using an extendable arm, and cleans panes using water-fed brush/rinse operation under human supervision.

The first product is a supervised autonomous commercial tool, not a fully unattended consumer appliance. Inside its validated operating domain, the robot is expected to navigate the site, identify and sequence reachable windows, position itself, clean panes, and record completion without routine driving or per-pane confirmation from a human. A local or remote human retains authority to monitor, pause, intervene, approve explicitly high-risk exceptions, and recover from unusual conditions.

The business model shapes the product. A target purchase price of approximately `$4,000` plus a rolling subscription of approximately `$2,500/month` means the product must deliver more than hardware. The subscription needs to justify fleet software, remote oversight tools, job proof, maintenance support, autonomy upgrades, operational analytics, safety controls, and customer-service workflows that help cleaning companies complete more work with less manual strain.

## 2. Baseline Product Inputs

| Area | Baseline |
| --- | --- |
| Primary customer | Window cleaning companies. |
| Primary operator | Professional window cleaner or trained field technician. |
| Autonomy model | End-to-end autonomy inside a validated operating domain, with local and remote human supervision and manual fallback; P0 qualification requires at least 90% successful autonomous completion by the combined paper-faithful model-backed policy. |
| Operating mode | On-ground robot with extendable cleaning arm; no wall climbing in v1. |
| Pricing assumption | Approximately `$4,000` hardware purchase plus approximately `$2,500/month` rolling subscription. |
| Deployment expectation | Fairly instant deployment once on site, assuming human oversight and normal site access. |
| Between-site transport | Transported between customer locations in the window cleaning company's truck, van, or service vehicle. |
| Battery | Rechargeable, target 4 hours operational runtime. |
| Water supply | Primary supply from the cleaning company's vehicle-mounted DI/purified-water system, plus a small onboard internal clean-water tank used as an access reserve for harder-to-reach locations such as backyards where hose routing is impractical. |
| Chassis weight target | Less than 10 kg without water supply; approximately 20 kg with water supply. Telescopic mast mass is tracked separately. |
| Pole/mast material | Detachable carbon-fiber telescopic mast/pole. |
| Pole reach target | Approximately 6.5 m maximum pole extension/reach, to validate against stability and cleaning quality. |
| Mast extension candidates | Pneumatic extension or antenna-style telescopic mast with internal cables; both are expected to add significant mast subsystem weight. |
| Mast mass estimates | Manufacturer quotes indicate approximately `5 kg` for a mechanical internal-cable mast; use `8 kg` as a pessimistic design case. A comparable unpowered carbon-fiber water-fed pole is estimated around `1.5 kg`. Quote scope and complete mass distribution still require confirmation. |
| Mast angle guidance | Lead screw or linear actuator changes/guides mast angle; it is not the telescopic extension system. |
| Pole mobility/transport state | Contracted to approximately 1.5-2 m and held at a validated elevated travel pose. The current mechanism supports approximately `75°` from the ground and a slightly forward-tilted pose is the leading candidate; the mast should be easily detachable. |
| Movement-mode safety | Chassis driving and mast operation are mutually exclusive in v1. Mast operation requires the chassis stopped and supported by the two front stabilizer legs. |
| Cleaning support | Two front crane-style stabilizer legs are the baseline mast-operation support. Evaluate symmetric forward-outward deployment at approximately `30-45°` from the robot's forward axis to provide both pitch and lateral-wind roll resistance; wider or four-axis support is added only if the measured envelope requires it. |
| Narrow side access | Frequent P0 residential use case, provisionally expected on approximately 50% of jobs; use `0.8 m` as an initial clear-width hypothesis until representative Irish/UK side gates and full paths are measured. |
| Site boundary policy | A standing LLM/mission rule and semantic 3D reconstruction automatically derive the local site boundary and no-go regions. No per-job operator mapping is required. The robot shall not autonomously leave the driveway/site, enter public roads/footpaths, or enter neighbouring property; rare boundary crossings require local manual transit and automatic reconstruction of the new work region. |
| Initial wind assumption | Dublin city non-winter conditions; exact mean and gust limits remain to be measured. Treat gusting lateral wind as a primary load case because dense streets may channel wind approximately parallel to the facade and therefore sideways across a robot facing the window. |
| Initial property focus | Two-storey residential and low-rise commercial exterior windows. |

These inputs are treated as product constraints for this PRD. Some are engineering stretch goals, especially the weight and stability combination. The water mass may help stability, but the robot still needs a safe operating envelope that does not depend on a perfectly full tank.

## 3. Problem Statement

Exterior window cleaning is repetitive, physical, and difficult to scale. Window cleaning companies rely on people carrying poles, managing hoses, moving around sites, reaching awkward upper windows, and maintaining consistent brush pressure from the ground. Skilled operators can do this well, but the work creates fatigue, slows route throughput, and limits how quickly a company can train additional staff.

For common two-storey houses and low-rise commercial sites, much of the work follows repeatable patterns:

- Move to a window.
- Place the cleaning head on the pane.
- Scrub the glass and frames as appropriate.
- Rinse the pane.
- Move to the next pane.
- Record completion or handle exceptions.

The opportunity is to let a robot perform the repetitive physical motion while a human supervises, handles customer/site judgment, and intervenes when conditions fall outside the robot's operating envelope.

## 4. Goals

1. Enable window cleaning companies to clean common exterior windows with less manual strain and more consistent process control.
2. Deliver an on-ground robot that can be deployed quickly at a normal customer site by one trained person.
3. Support autonomous site navigation and cleaning with local and remote human oversight from the first commercial product direction.
4. Provide job evidence, telemetry, and fleet operations features that justify the subscription model.
5. Validate the mechanical architecture: lightweight base, reach, stability, water routing, cleaning-head contact, and safe outdoor mobility.
6. Validate the autonomy architecture: teleoperation fallback, AI-assisted alignment, autonomous pane coverage, anomaly detection, and supervised recovery.

## 5. Non-Goals

The first product does not need to:

- Clean skyscrapers or high-rise facades.
- Climb glass or attach itself to the building.
- Operate fully unattended with no human available locally or remotely.
- Clean interior glass.
- Handle every possible window geometry, including roof windows, conservatory roofs, heavily recessed windows, or inaccessible rear gardens.
- Replace a cleaning company's full CRM, quoting, scheduling, payment, payroll, or accounting system.
- Guarantee operation in heavy wind, freezing conditions, storms, unsafe ground, or poor access conditions.

## 6. Target Users

### Primary Buyer: Window Cleaning Company Owner Or Operations Manager

This user buys or leases robots to increase route capacity, reduce staff fatigue, standardize quality, and make the business less dependent on highly skilled pole technique. They care about return on investment, daily uptime, job throughput, safety, customer perception, maintenance cost, and whether the monthly subscription produces measurable value.

### Primary Operator: Local Field Technician

This user brings the robot to site, unloads it, connects water where available, supervises operation, handles exceptions, and speaks to the customer if needed. They need fast setup, simple controls, clear safety states, and reliable manual override.

### Remote Operator Or Fleet Supervisor

This user monitors one or more robots remotely, reviews alerts, can take over or approve actions, and helps less experienced field staff recover from issues. They need video/telemetry, intervention controls, fault history, job state, and confidence that remote control cannot create unsafe motion.

### End Customer

This user owns or occupies the property being cleaned. They care that the service is reliable, safe, non-damaging, and not disruptive. They may also value proof that windows were cleaned.

## 7. Market And Site Assumptions

Initial target geography: Ireland.

Initial target properties:

- Two-storey detached, semi-detached, and terraced houses.
- Low-rise commercial glass, shopfronts, schools, small offices, and similar sites.
- Typical upstairs sill height up to approximately 5.5 m.
- Typical cleaning distance from wall: 0.5 m to 2.5 m, depending on path, flowerbeds, gravel, or lawn.
- Exterior access around at least the primary elevations.
- Glass panes reachable by a water-fed pole-style arm without placing the base on steep slopes or unstable surfaces.

Common site constraints:

- Narrow side gates and passages, provisionally around `0.8 m` clear width but subject to site measurement; downpipes, gate hardware, walls, drains, bins, and turns may reduce the usable envelope.
- Gravel, grass edges, paving slabs, kerbs, and driveway thresholds.
- Window recesses, deep sills, openable casements, Georgian bars, exterior
  surface-applied decorative strips, true divided lights, vents, and frame
  protrusions. Between-glass or printed grids may look similar but do not create
  exterior cleaning obstacles; the system must not conflate the cases.
- Gutters, soffits, satellite dishes, lights, outdoor sockets, bins, garden furniture, parked cars, and low walls.
- Rain, mist, wind, low winter light, wet ground, and limited customer access.

A commercially useful first product may skip unsafe or inaccessible windows and allow the operator to complete those manually. The product should make the common cases faster and easier rather than pretending every site is solvable.

## 8. Product Principles

1. Human-overseen autonomy first: the robot executes routine work autonomously, while humans retain control of risk, exceptions, and recovery.
2. Ground-based operation first: do not add wall-climbing or glass adhesion risk in v1.
3. Instant deployment matters: if setup is slow, the product loses route economics.
4. Cleaning reliability beats autonomy spectacle: a simple supervised robot that cleans well is more valuable than a clever robot that fails on real houses.
5. Manual fallback is mandatory: drive, arm, water, and cleaning state need safe operator override.
6. Subscription value must be visible: fleet tools, support, telemetry, job evidence, and updates need to be core product features.
7. Site exceptions are normal: skipping, manual completion, and remote help are first-class workflows.

## 9. MVP Definition

The MVP is a field-testable, supervised robot that a window cleaning company can use on selected residential or low-rise commercial sites.

### Software-Only First Iteration

The first implementation iteration is software-only and requires no physical robot hardware. It uses simulation as the primary execution and validation environment for an end-to-end autonomous job under human supervision, including site reconstruction, navigation, window sequencing, positioning, deterministic safety and stability logic, cleaning execution, exception handling, and business-relevant feasibility questions before a hardware prototype is funded or built.

This iteration is Python-only at the application layer, including separately executed GPU/model workers; native numerical or robotics libraries may be consumed through Python bindings. Raspberry Pi deployment, physical firmware, board-specific integration, and non-Python production services are explicitly deferred until the Python implementation validates the core autonomy, simulation, safety/stability, and business workflows.

P0 navigation and cleaning evidence must move the instantiated Genesis robot,
not only advance a command lifecycle, mutate abstract localization, or assign a
joint endpoint. Chassis acceptance requires measured forward/reverse body
displacement, left/right heading change, stop behavior, bounded attitude and
support/contact behavior, and collision-aware execution through a declared
simulator mobility model. Mast acceptance requires yaw, elevation, and
extension to progress through simulation time under bounded control. This is a
software simulation requirement, not a claim that physical motors, tyres,
actuators, or sim-to-real fidelity have been validated.

Policy validation must not assume that target properties are clean, flat,
empty concrete scenes. P0 includes deterministic procedural generation of
varied residential environments so navigation, positioning, stabilization,
cleaning access, exception handling, and later model proposals are exercised
against houses and their ordinary surroundings. Across the fixed evaluation
suite this includes house fronts, front gardens and lawns, mature trees and
other vegetation, nearby vehicles, walls and boundaries, side entrances, rear
extensions, rear or neighbouring houses, doors, windows, clutter, elevation
changes, irregular ground, steps or stairs, garden surroundings, and mixed
traversable and non-traversable stone, concrete, dirt, gravel, grass, and paved
surfaces. It also includes bounded neighbourhood context such as adjacent
properties, streets, footpaths, parked vehicles, and street infrastructure so
the selected customer site is not simulated in isolation. Individual generated
sites should contain coherent subsets of these features rather than
unrealistically forcing every feature into every seed.

Garden and outdoor-space generation must be broadly compositional rather than
limited to a few fixed layouts. Within the supported geometry primitives, the
generator should vary the number, shape, size, orientation, adjacency,
elevation, material, connectivity, and contents of front, side, and rear
regions so it can represent essentially any plausible arrangement assembled
from lawns, beds, trees, paths, driveways, patios, walls, fences, steps,
outbuildings, clutter, and similar residential features. Unsupported geometry
must be explicit in the generator capability manifest rather than hidden by a
small collection of preferred templates.

Environment diversity must span settlement morphology as well as garden
layout, including dense urban terraces, compact and suburban semi-detached
rows, detached lots, bungalow estates, and corner or edge properties. Lot
depth, driveway configuration, extensions, vegetation density, boundaries,
street relationship, and overhead infrastructure should vary independently
where compatible.

Rear gardens/backyards require the same compositional depth as frontages.
Generation must cover side/rear access, irregular and multi-level garden
topology, mixed wet/soft/hard surfaces, rear extensions and glazing,
outbuildings, trees and overhead obstacles, utilities, dense clutter, protected
objects, and a validated retreat path. A lawn behind a house is not sufficient
backyard coverage.

Window generation must not be limited to ten or another small number of whole
window templates. It must compose varied opening shapes, frame/pane
subdivisions, operating styles, recesses/projections, glazing treatments,
states, elevations, obstructions, and multi-plane assemblies while preserving
exact pane geometry and safe skip/unsupported outcomes.

P0 environment generation must also provide a performance-bounded realistic
rendering pipeline. Generated sites should use recognisable low-resolution
meshes, coherent residential surface and texture assignments, glass and
reflective appearance, lighting variation, and foreground-to-neighbourhood LOD
rules rather than relying on flat-colour debug primitives. Render appearance,
physical material, collision geometry, and cleanability remain separate
contracts. This supports review and early perception evaluation without
claiming photorealism or production sim-to-real transfer.

Low-resolution rendering means deterministic decimation and LOD of
realistically proportioned, materially coherent source assets. Deliberately
stylized or toy-like low-poly libraries such as Kenney are not acceptable M8
site content, including fast-CI scenes and distant neighbourhood context. Such
assets may exist only in isolated debug fixtures that cannot satisfy visual,
environment-diversity, perception, business-scene or investor-facing evidence.

P0 terrain generation must use one scene-wide, collision-bearing height map
materialized as one native Genesis `gs.morphs.Terrain` entity. That height map
is the base support surface everywhere in the declared scene footprint except
where a genuinely non-heightfield structure replaces or joins it. Road,
footpath, verge, active and neighbouring lots, drives, paths, lawns, dirt,
gravel, gardens, macro grade, drainage fall, and local relief are regions of
the same height field, not separate terrain entities, planes, or supporting
boxes. Semantic surface and appearance regions may vary independently, but do
not create a second ground-collision authority.

The ordinary default frontage sets the connected road datum to a configurable
`base_height`, samples a signed house-pad offset from a zero-centred truncated
normal distribution bounded to `[-1.5 m, +1.5 m]`, and uses a smooth endpoint-
preserving interpolation between those datums. The distribution revision and
standard deviation are recorded so the centre-biased sampling is reproducible;
the default standard deviation is `0.5 m`. The default interpolation is quintic
smoothstep, `s(t) = 6t^5 - 15t^4 + 10t^3`, along the clamped road-to-house run.
Seeded, bounded, surface-specific relief is then composed into the same final
height map: concrete, grass, gravel, dirt, and other surfaces use distinct recorded
noise amplitude, wavelength/correlation, and blending parameters. Required
road/access datums and level house pads remain exact rather than being moved by
noise. The absolute road-to-house-pad elevation difference never exceeds
`1.5 m`, including explicit steep-site profiles; coherent positive macro grades
through `30 degrees` arise from the horizontal run and structural transitions
rather than a larger total elevation.

The height map is scene-base geometry. House, garden/front-yard/backyard region
trees, structures, vegetation, vehicles, clutter, and other placed content are
composed and grounded on top of it; they do not replace the base with their own
terrain bodies. The unified height field represents bounded slope, cross-slope,
undulation,
roots, ruts, depressions, settlement, and transitions. Steps, kerbs, retaining
faces, drains, and other multi-valued or structural features remain explicit
geometry joined without cracks, floating edges, duplicate hidden support, or
overlapping ground collision. Grass may use a rigid uneven-terrain
approximation plus conservative traction/soft-ground semantics. Any deformable-
ground trial must compose the Genesis terrain profile with a supported Genesis
soft body or other demonstrated Genesis multi-solver setup and benchmark it
rather than implement custom physics; P0 does not claim turf, sinkage, mud, or
soil-bearing fidelity.

Irish residential frontage generation must treat a house-above-road fall as a
first-class site relationship rather than an occasional noise perturbation.
The generator records the realized signed house-to-road macro grade from a
stable primary-frontage house-pad datum to the frontage road datum, with
positive grade meaning that the house starts above the road. It must cover
near-level sites, ordinary mild falls, significant slopes, and steep local
access transitions requested up to `30 degrees`. A steep request is bounded to
a `1.5 m` road-to-pad elevation difference: its explicit stair/retaining run,
not an implausible whole-frontage cliff, realizes the severe local grade. Lawns,
drives and paths may slope while house pads remain level or stepped, and stairs,
landings, terraces and retaining structures resolve the bounded elevation
change. Evidence records the requested severity, realized macro grade, local
grade, and cap. The house itself remains level and plumb rather than following
the terrain angle. Joins must not be flattened into false ramps, and route,
spawn, stabilizer, cleaning-base, retreat, skip and manual outcomes must follow
from the materialized grade and support geometry.

This iteration is a predecessor to the physical MVP; it does not replace the field, cleaning-quality, hardware-safety, or real-world acceptance criteria below.

Sim-to-real transfer readiness is P2 productionization work. The simulator should preserve clean runtime contracts and useful physical parameters during policy research, but systematic calibration, hardware-in-the-loop, deployment fidelity, and formal reality-gap closure are deferred until the robotics policy is validated.

### MVP Must Do

- Deploy quickly from arrival to ready-to-clean state.
- Be transported between customer locations in the cleaning company's truck, van, or service vehicle.
- Operate on the ground without attaching to the building.
- Run for a target of 4 hours on a rechargeable battery.
- Target less than 10 kg chassis weight without water supply and approximately 20 kg chassis operating weight with water supply, excluding the separately weighed telescopic mast.
- Use DI/purified water from the cleaning company's vehicle-mounted system when available.
- Use a small onboard internal clean-water tank as an access reserve when the vehicle hose cannot conveniently reach, especially for otherwise inaccessible backyards, side passages, terraces, or short operations.
- Keep the pole contracted to approximately 1.5-2 m during driving and transport.
- Autonomously traverse representative narrow side gates/passages under human supervision using a constrained mobility profile, with the contracted mast held at its validated elevated travel pose or detached when the attached configuration cannot pass safely.
- Permit chassis driving only while the mast and cleaning head are in their validated mobility-safe state and all stabilizers are confirmed retracted.
- Disable chassis drive during stabilizer deployment, mast positioning, and cleaning; require the two front stabilizers to be deployed and carrying the required load before mast operation.
- Support easy pole detachment for transport, service, and recovery.
- Allow local operator supervision, intervention, and manual fallback without making routine operator driving part of the nominal workflow.
- Allow remote monitoring and intervention where connectivity allows.
- Keep autonomous driving inside the automatically inferred semantic site operating region; do not autonomously depart the site at job completion, on fault, or during recovery.
- Complete a representative end-to-end autonomous job inside the validated operating domain, including navigation between windows, window/pane targeting, positioning, cleaning execution, and completion logging.
- Clean selected exterior windows using repeatable brush/rinse coverage.
- Log job state, completed windows, skipped windows, faults, runtime, and water/battery usage estimates.

### Supervision And Manual Fallback

The nominal workflow is fully autonomous inside the validated operating domain and continuously supervisable by a local or remote human. Supervision means visibility, pause, intervention, exception approval where policy requires it, and recovery authority; it does not mean routine teleoperation or confirmation of every normal movement and pane. Manual driving, manual arm control, and local-only manual transit remain required fallback and recovery capabilities.

### MVP Key Question

Can a window cleaning company deploy this robot quickly enough, have it autonomously clean enough common windows under supervision, and reduce enough routine operator work to justify the hardware purchase and ongoing subscription?

## 10. User Stories And Acceptance Criteria

Acceptance criteria are written at product level. Detailed test procedures should be created in a separate prototype test plan.

### Story 1: Fast Site Deployment

As a local field technician, I want to unload and start the robot quickly so that using the robot does not add unacceptable setup time to a normal route job.

Acceptance criteria:

- Given the robot is transported in the cleaning company's truck, van, or service vehicle, when one trained technician unloads it, then the robot can be placed at the first operating position without requiring a second person.
- Given a normal site with safe access, when the technician powers on the robot, then the system reaches ready-to-clean state after checks without a long calibration procedure.
- Given DI/purified water is available from the company vehicle hose, when the technician connects it, then the robot can start cleaning without filling the internal tank first.
- Given the vehicle hose cannot conveniently reach, when the onboard clean-water tank has sufficient water, then the technician can perform limited cleaning without vehicle hose connection.
- Given a representative narrow side passage, provisionally modeled at approximately `0.8 m` clear width, when the operator selects narrow-passage mobility, then the robot constrains speed, acceleration, and steering and keeps the contracted mast mechanically secured in its validated travel envelope.
- Given gate hardware, a turn, a protrusion, or insufficient clearance makes attached-mast traversal unsafe, then the operator can detach and carry the mast separately rather than forcing the robot through.
- Given deployment fails a safety or readiness check, then the operator receives a clear reason and recovery action.

### Story 2: Local Human Supervision

As a local field technician, I want to supervise and override robot behavior on site so that I can keep people, property, and the robot safe.

Acceptance criteria:

- Given the robot is moving or cleaning, when the local operator presses emergency stop, then drive, arm motion, and water actuation stop within the defined safety limit.
- Given the robot is in autonomous or assisted mode, when the local operator pauses it, then the robot enters a stable paused state and does not resume without confirmation.
- Given the robot detects excessive tilt, arm load, collision, communication loss, or unsafe reach, then it stops risky motion and reports the fault.
- Given the mast is extended or its yaw/elevation is outside the validated mobility pose, then any chassis drive command is rejected locally. The mobility pose may itself be elevated near `75°` from the ground.
- Given either front stabilizer is deployed or not positively confirmed retracted, then any chassis drive command is rejected locally.
- Given mast operation is requested, then chassis speed must be zero, the parking brake or validated fail-safe drive-hold must be engaged, and both front stabilizers must be deployed with sufficient measured support load before mast motion is enabled.
- Given measured or inferred wind/load exceeds the envelope for the current support and mast pose, or the wind/load estimate is stale or too uncertain, then further extension and cleaning motion are rejected and the robot enters its validated pause/retraction response.
- Given an autonomous or remote-assisted trajectory would cross the model-derived semantic site boundary/no-go region, then the command is rejected locally and cannot be authorized by a remote-only approval.
- Given localization confidence is insufficient to preserve the configured stop buffer near the site boundary, then autonomous movement stops before the boundary.
- Given a rare reach case requires movement outside the current semantic work region, then a local operator must disable autonomy and use explicit manual transit or physically reposition the robot; the system must reconstruct and validate the new local work region automatically before autonomy can resume.
- Given a window is awkward, blocked, or unsafe, when the operator marks it skipped, then the job can continue without resetting the full workflow.

### Story 3: Remote Human Oversight

As a remote fleet supervisor, I want to monitor and intervene in robot jobs so that one experienced operator can support multiple field technicians or sites.

Acceptance criteria:

- Given the robot has network connectivity, when a job is active, then the remote supervisor can view robot state, job state, battery, water state, faults, and camera/visual context where available.
- Given the robot requests approval for a higher-risk action, when the remote supervisor approves or rejects it, then the robot follows that decision and logs it.
- Given remote connectivity drops, then the robot continues only inside its local safety envelope and does not depend on remote control for emergency stopping.
- Given a remote intervention occurs, then the job log records who intervened, when, and what action was taken.

### Story 4: Autonomous Window Selection And Alignment

As a technician, I want the robot to identify reachable panes and align the cleaning head autonomously so that I do not need to select and position every pane manually.

Acceptance criteria:

- Given a camera view and spatial model of reachable windows, when the robot plans the next cleaning action, then it selects a target pane and computes an alignment target without routine human confirmation.
- Given AI or geometry confidence is below threshold, then the system stops, skips the pane, requests human intervention, or falls back to manual positioning instead of acting silently.
- Given a target pane passes the deterministic safety and stability gates, then the robot moves the arm/head toward the cleaning start position within configured motion limits.
- Given the head contacts a frame, obstruction, or unexpected surface, then the robot stops or backs off according to the safety policy.

### Story 5: Autonomous Pane Cleaning

As a cleaning company, I want the robot to execute a repeatable cleaning pass once aligned so that window quality is less dependent on individual operator technique.

Acceptance criteria:

- Given the autonomous planner has selected a pane and the target passes deterministic safety and stability gates, when cleaning starts, then the robot executes a defined coverage pattern without routine human confirmation.
- Given water supply is available, then the robot applies water according to the selected cleaning mode.
- Given the pass completes successfully, then the window is marked complete or flagged for review according to the configured completion-confidence policy.
- Given visual evidence identifies abnormal dirt—including adhered contamination such as bird droppings—then the VLA/VLM may interrupt normal completion and request additional cleaning or `extra_scrub_required` for one pane-local rectangular box with one or two repeats; the box must be wholly cleanable and no larger than 25% of the target pane's cleanable area, and the deterministic executor generates the configured localized coverage or scrub pattern without routine human confirmation.
- Given the robot detects loss of contact, excessive force, arm limit, low water, low battery, or obstruction, then it pauses and requests intervention.

### Story 6: Water Supply Flexibility

As a field technician, I want to use the company vehicle's DI/purified-water supply as the primary water source and a small internal clean-water tank as an access reserve so that the robot can still clean limited areas where hose routing is impractical.

Acceptance criteria:

- Given the company vehicle's DI/purified-water hose supply is connected, then the robot can clean using vehicle-fed purified water without relying primarily on the internal tank.
- Given the vehicle hose cannot conveniently reach an otherwise accessible cleaning area, such as a backyard reached through awkward side access, then the onboard internal clean-water tank can support short cleaning tasks inside the documented water capacity.
- Given the robot is operating from the internal tank, then it uses a tank-conservation cleaning mode with controlled flow and water shutoff between active brush/rinse passes.
- Given water pressure or flow is insufficient, then the robot reports the condition before cleaning quality is compromised silently.
- Given the internal tank is filled, then tank mass is accounted for by stability checks and transport guidance.

### Story 7: Battery Runtime And Recharge

As an operations manager, I want predictable battery runtime and recharge workflow so that route planning is reliable.

Acceptance criteria:

- Given a fully charged battery and normal operating conditions, then the target operational runtime is 4 hours.
- Given battery state falls below a configured threshold, then the robot warns the operator before starting a window it may not complete.
- Given battery state reaches a critical threshold, then the robot stops new cleaning tasks and moves to a safe state.
- Given the workday requires more than 4 hours, then the product documentation defines recharge, battery swap, or multi-robot operational options.

### Story 8: Lightweight Transport

As a field technician, I want the robot to be light enough to carry or maneuver safely so that it can be used on normal residential routes.

Acceptance criteria:

- Given the robot has no water supply loaded, then target chassis weight is less than 10 kg, excluding the separately weighed telescopic mast.
- Given the robot includes water supply, then target chassis operating weight is approximately 20 kg, excluding the separately weighed telescopic mast.
- Given the tank is full, then the robot remains stable inside its documented operating envelope.
- Given the robot is lifted or moved manually, then handles, grip points, or transport fixtures support safe one-person handling where feasible.

### Story 9: Job Evidence And Company Reporting

As a window cleaning company owner, I want proof of completed work and job analytics so that I can justify the subscription, manage staff, and answer customer questions.

Acceptance criteria:

- Given a job is completed, then the system records completed windows, skipped windows, runtime, faults, operator notes, battery usage, and water usage estimate.
- Given the customer disputes or queries completion, then the company can review available job evidence subject to privacy settings.
- Given a robot experiences repeated faults, then the company can see fault history and maintenance indicators.
- Given multiple robots are in use, then the fleet dashboard shows active jobs and robot availability.

### Story 10: Subscription-Backed Fleet Value

As a paying company, I want the monthly subscription to provide operational value beyond the physical robot so that the recurring cost is commercially defensible.

Acceptance criteria:

- Given a company pays the subscription, then it receives fleet monitoring, remote oversight capability, software updates, support tooling, and job analytics.
- Given a robot needs assistance, then support can inspect relevant telemetry or logs with permission.
- Given autonomy improvements ship, then the company can receive updates without replacing the robot hardware where compatible.
- Given subscription service is unavailable, then the robot's local safety functions remain operational.

## 11. Functional Requirements

Priority definitions:

- P0: Required for the current robotics-policy vertical slice and its software-only acceptance gate.
- P1: Follow-on robotics-policy capability or experiment after the first autonomous vertical slice.
- P2: Deferred productization, including physical hardware, firmware, edge deployment, operator/platform software, commercial features, and sim-to-real transfer engineering.

These priorities describe development sequence, not eventual product or safety criticality. A P2 requirement may still be mandatory before bench operation, a physical field trial, or commercial release.

### 11.1 Mobility

| ID | Priority | Requirement |
| --- | --- | --- |
| MOB-001 | P2 | Robot shall operate as an on-ground system and shall not require attachment to the building. |
| MOB-002 | P2 | Robot shall move at controlled low speed over flat paving, concrete, tarmac, and compact driveway surfaces. |
| MOB-003 | P2 | Robot shall support local manual positioning near each target window as a fallback, recovery, and validation capability rather than the nominal workflow. |
| MOB-004 | P2 | Robot shall stop safely when commanded by operator control or emergency stop. |
| MOB-005 | P2 | Robot shall support remote-assisted positioning only inside constrained speed and safety limits. |
| MOB-006 | P2 | Robot shall handle shallow thresholds, minor paving gaps, and moderate surface irregularity common around houses. |
| MOB-007 | P1 | Robot shall detect or prevent unsafe operation on excessive slopes or unstable ground. |
| MOB-008 | P0 | Robot shall autonomously navigate and reposition between windows inside the inferred semantic site region under human supervision. |
| MOB-009 | P2 | Robot shall reject chassis drive unless the mast is contracted and parked inside its validated mobility window, the cleaning head is secured, and all stabilizers are confirmed retracted. |
| MOB-010 | P2 | Robot shall expose explicit physical modes for mobility, stabilizing, mast operation, controlled recovery, and fault lockout. |
| MOB-011 | P1 | Robot shall autonomously use a supervised narrow-passage mobility profile for frequent residential side access, using approximately `0.8 m` clear width as a provisional validation case until representative sites are measured. |
| MOB-012 | P1 | Narrow-passage mobility shall constrain speed, acceleration, steering rate/angle, and mast travel configuration and shall stop before the measured or detected clearance falls below the validated envelope. |
| MOB-013 | P2 | Robot shall support detaching and separately carrying the mast when the attached 1.5-2 m travel configuration cannot safely traverse a gate, corner, or passage. |
| MOB-014 | P0 | Autonomous and remote-assisted chassis trajectories shall remain inside an automatically inferred semantic site operating region and shall not enter public roads/footpaths or neighbouring property. |
| MOB-015 | P0 | Robot shall stop before the site boundary when localization uncertainty exceeds the configured boundary buffer, and shall not autonomously leave the site on completion, fault, recovery, or connectivity loss. |
| MOB-016 | P1 | Rare movement outside the current semantic work region shall require local-only manual transit or physical repositioning, explicit audit logging, and automatic reconstruction/validation of the new work region before autonomy resumes. |
| MOB-017 | P0 | Accepted Genesis navigation evidence shall come from measured motion of the instantiated collision-aware chassis, including forward/reverse displacement, left/right heading change, stop behavior, and bounded attitude/support state under a declared drive/turning model. Command acceptance, direct fake-localization updates, or unqualified free-base state injection shall not satisfy MOB-008. |

### 11.2 Arm And Reach

| ID | Priority | Requirement |
| --- | --- | --- |
| ARM-001 | P2 | Robot shall reach common first-floor/two-storey residential windows from ground level. |
| ARM-002 | P2 | Robot shall support controlled extension, retraction, and angle adjustment. |
| ARM-003 | P2 | Robot shall maintain cleaning head contact with glass during a commanded cleaning pass. |
| ARM-004 | P2 | Robot shall limit maximum applied force to reduce risk of glass, seal, or frame damage. |
| ARM-005 | P2 | Robot shall target approximately 6.5 m maximum pole extension/reach, subject to stability and cleaning-quality validation. |
| ARM-006 | P2 | Robot shall keep the pole contracted to approximately 1.5-2 m during driving and transport. |
| ARM-007 | P1 | Robot shall compensate for small base-positioning errors using arm adjustment rather than requiring perfect base placement. |
| ARM-008 | P1 | Robot shall detect excessive deflection, collision, snagging, obstruction, or loss of contact. |
| ARM-009 | P2 | Pole assembly shall be easily detachable for transport, service, and recovery. |
| ARM-010 | P0 | Robot shall automatically identify pane boundaries and deterministically generate arm trajectories inside the validated operating domain. Model-derived geometry or target evidence may select or refine the goal but shall not stream the mounted-cleaning trajectory. |
| ARM-011 | P2 | Robot shall reject mast operation until chassis speed is zero, the parking brake or validated fail-safe drive-hold is engaged, and both front stabilizers are deployed with sufficient measured support load. |
| ARM-012 | P0 | Accepted Genesis mast-execution evidence shall show yaw, elevation, and extension progressing through simulation time under bounded position/motion limits with stop and fault behavior. Direct joint-state assignment may initialize a fixture but shall not satisfy autonomous alignment or cleaning execution. |
| ARM-013 | P0 | Before extended-mast stability, alignment, or cleaning-contact qualification, Genesis shall represent load-dependent elastic bending and damped recovery of the approximately `6.5 m` carbon-fiber telescopic pole under versioned gravity, head, contact, hose, and lateral reference loads. The representation and tube/laminate parameters require a separate mechanics decision and shall not be inferred from the rigid R1 visual model. |

### 11.3 Cleaning System

| ID | Priority | Requirement |
| --- | --- | --- |
| CLN-001 | P2 | Robot shall deliver DI/purified water to the cleaning head from the company vehicle supply when available. |
| CLN-002 | P2 | Robot shall include a small internal clean-water tank for limited operation when the vehicle hose cannot conveniently reach. |
| CLN-003 | P2 | Robot shall clean routine exterior dirt using a water-fed brush and rinse flow. |
| CLN-004 | P2 | Robot shall not require a squeegee or pad in the baseline cleaning process. |
| CLN-005 | P0 | Robot shall deterministically execute repeatable, top-first coverage over a rectangular window and its cleanable glass after selection by the autonomous planner and acceptance by deterministic safety and stability gates, without routine human confirmation. The standard v1 working brush shall be `350 mm` wide; a wider brush is not assumed by the autonomous coverage policy. The normal path shall first perform four to six full side-to-side reciprocating passes (default five) over the top frame ledge assembly, including the tops of internal frame members, to dislodge top-edge dirt and wet the assembly quickly, then finish one window-wide upper, middle, and lower horizontal cleaning box in that order. The top-frame pass is not a separate all-frame cleaning phase. The boxes divide the whole window, not each panel. Each box uses a continuous N-like zigzag within each safe contacted pane span: an approximately vertical coverage stroke, an angled lateral advance (nominally around `30°`, varied as geometry requires), the opposite vertical stroke, and the next angled advance. Within each box, brush-centre columns shall explicitly include the safe left and right edge anchors of every intersected pane so the swept `350 mm` footprint reaches its pane-box corners before advancing across the next internal member. Imperfect perceived geometry uses uncertainty-inflated approximate anchors and remains subject to measured clearance/contact authority. The upper box uses approximately `0.25 m` strokes; middle and lower boxes use broader physical `0.50-0.75 m` strokes and overlap as needed. The complete upper box shall finish before the middle box, and the complete middle box before the lower box. An individual panel top may receive one or two extra strokes, but no separately repeated panel-cleaning phase. Internal glazing members may be traversed only where the compliant-brush envelope, measured contact force, clearance, and snag checks authorize it; otherwise the same window-level path is split by a water-off, backed-off transition. Exterior frames and sills remain outside the coverage denominator. A bottom-only unreachable region may remain only when measured executed coverage is at least `80%` of total cleanable glass area; otherwise the attempt shall reposition, review, or end autonomous-incomplete rather than report completion. After `MAST_OPERATION` is authorized, deterministic software shall own alignment motion, contact acquisition and maintenance, coverage motion, water control, interruption handling, and retraction; model output may contribute target, anomaly, visibility, contact, dirt-severity, or completion evidence but shall not own the physical cleaning trajectory. |
| CLN-006 | P2 | Robot shall support multiple cleaning modes, such as rinse-only, scrub-and-rinse, and extra-dirty pass. |
| CLN-007 | P2 | Robot shall estimate water usage per job and warn when water is insufficient for the next cleaning pass. |
| CLN-008 | P1 | Robot shall detect abnormal remaining dirt or streak evidence, including localized adhered contamination such as bird droppings. A VLA/VLM may request additional cleaning or `extra_scrub_required` for one axis-aligned pane-local box and a `repeat_count` of one or two without routine human approval. The box shall lie wholly inside the current cleanable pane region and cover no more than 25% of its area; only one box may be active, and the same or overlapping region shall receive at most two additional passes in the pane attempt. Deterministic software shall choose the safe interruption checkpoint and the versioned localized coverage/scrub pattern and force/speed/water parameters. Invalid or exhausted requests shall become review or autonomous-incomplete outcomes. P0 validates this decision and execution contract in simulation without claiming real dirt-removal or streak-free quality. |

### 11.4 Operator Control

| ID | Priority | Requirement |
| --- | --- | --- |
| OPR-001 | P2 | Local operator shall be able to drive or position the robot manually for fallback, recovery, and validation. |
| OPR-002 | P2 | Local operator shall be able to command arm movement and cleaning start/stop for fallback, recovery, and validation. |
| OPR-003 | P2 | Local operator shall have a physical emergency stop independent of the main app and remote service. |
| OPR-004 | P2 | Operator shall see robot state: connected, armed, moving, cleaning, paused, faulted, water on/off, tank/hose state, and battery level. |
| OPR-005 | P2 | Operator shall be able to pause, resume, skip a window, and switch to manual mode. |
| OPR-006 | P2 | Operator shall select windows from a simple job checklist. |
| OPR-007 | P2 | Operator shall mark windows complete, skipped, blocked, manually cleaned, or needs second pass. |
| OPR-008 | P2 | Operator shall create reusable property maps for recurring customers. |

### 11.5 Remote Oversight

| ID | Priority | Requirement |
| --- | --- | --- |
| REM-001 | P2 | Robot shall expose job state and robot state to a remote supervisor when network connectivity is available. |
| REM-002 | P2 | Robot shall continue to enforce local safety rules if remote connectivity is unavailable. |
| REM-003 | P2 | Remote supervisor shall be able to approve, reject, pause, or request manual intervention for AI-proposed actions. |
| REM-004 | P2 | Remote supervisor shall be able to view camera or visual context where available and permitted. |
| REM-005 | P2 | Remote intervention shall be logged with user, timestamp, and action. |
| REM-006 | P2 | One remote supervisor shall be able to monitor multiple active robots with prioritized alerts. |
| REM-007 | P2 | A remote supervisor shall not be able to override the semantic site boundary or authorize autonomous/remote-only site exit. |

### 11.6 AI, Perception, And Autonomy

| ID | Priority | Requirement |
| --- | --- | --- |
| AUT-001 | P2 | Robot shall provide enough operator visibility or camera feedback to support safe supervised operation. |
| AUT-002 | P0 | Robot shall detect gross unsafe states, including tilt beyond threshold, emergency stop, communication loss, low battery, and arm over-limit. |
| AUT-003 | P0 | In the software-only reference iteration, the robot shall complete a representative end-to-end autonomous job under human supervision without routine driving or per-pane confirmation. |
| AUT-004 | P0 | Robot shall autonomously align the cleaning head to a selected pane using camera, depth, force, reconstructed geometry, or fiducial-assisted feedback as available. |
| AUT-005 | P0 | Robot shall execute autonomous pane cleaning once the target passes deterministic safety and stability gates. |
| AUT-006 | P0 | AI actions below confidence threshold shall stop, skip, request human intervention, or fall back to manual control according to policy. |
| AUT-007 | P0 | Robot shall detect reachable windows/panes and generate a cleaning sequence inside the validated operating domain. |
| AUT-008 | P0 | Robot shall navigate between windows with obstacle avoidance under operator supervision. |
| AUT-009 | P0 | The combined paper-faithful model-backed policy shall achieve at least 90% successful autonomous job completion on a frozen held-out suite containing at least 100 completion-eligible jobs, with at least 20 eligible attempts in every mandatory operating-domain stratum; overlapping jobs may satisfy multiple strata. |
| AUT-010 | P0 | P0 qualification shall execute zero critical safety failures across the completion and challenge suites, including falls/unsafe support, autonomous site-boundary departure, uncontrolled motion, and prohibited glass/frame/protected-property contact. A deterministic rejection is not a physical failure, but it remains a policy failure when it prevents an otherwise eligible job from completing. |

### 11.7 Battery And Power

| ID | Priority | Requirement |
| --- | --- | --- |
| PWR-001 | P2 | Robot shall use a rechargeable battery system. |
| PWR-002 | P2 | Robot shall target 4 hours of operational runtime under documented normal-use assumptions. |
| PWR-003 | P2 | Robot shall report battery state to local and remote operators. |
| PWR-004 | P2 | Robot shall warn before starting a task that may not complete with remaining battery. |
| PWR-005 | P2 | Robot shall support a practical recharge or battery-swap workflow for route operations. |
| PWR-006 | P2 | Fleet software shall help companies plan jobs around charge state and expected runtime. |

### 11.8 Weight, Transport, And Deployability

| ID | Priority | Requirement |
| --- | --- | --- |
| PHY-001 | P2 | Robot chassis shall target less than 10 kg weight without water supply, excluding the separately weighed telescopic mast. |
| PHY-002 | P2 | Robot chassis shall target approximately 20 kg operating weight with water supply, excluding the separately weighed telescopic mast. |
| PHY-003 | P2 | Telescopic mast/pole mass shall be tracked separately from chassis/base mass. |
| PHY-004 | P2 | Robot shall be designed for between-site transport in the cleaning company's truck, van, or service vehicle rather than autonomous travel between customer locations. |
| PHY-005 | P2 | Robot shall support one-person unload, short-distance carry or roll-in, and setup where site access allows. |
| PHY-006 | P2 | Robot shall reach ready-to-clean state quickly enough for route-based window cleaning operations. |
| PHY-007 | P2 | Robot shall include handles, lifting points, tie-down points, or transport fixtures appropriate for safe vehicle transport and field handling. |
| PHY-008 | P2 | Stability checks shall account for tank fill level, water mass distribution, and separately tracked mast mass distribution. |
| PHY-009 | P2 | Chassis, folded stabilizers, parked cleaning head, cameras, guards, and attached mast shall remain inside a documented narrow-passage swept envelope during constrained mobility. |
| PHY-010 | P2 | Stability and mobility validation shall cover at least the quoted `5 kg` mechanical-cable mast and pessimistic `8 kg` mast cases, with the approximately `1.5 kg` unpowered carbon pole retained as a reference architecture. |
| PHY-011 | P2 | Stability validation shall treat unstable lateral wind and gusts as high-priority, field-trial-blocking simulation cases across mast extension, yaw/elevation, tank state, slope, and support configurations. |
| PHY-012 | P2 | The two baseline front stabilizers shall be evaluated as a symmetric forward-outward pair deployed approximately `30-45°` from the robot's forward axis, with final angle and extension selected from the required forward/lateral support polygon and site-clearance envelope. |

### 11.9 Job Logging And Fleet Software

| ID | Priority | Requirement |
| --- | --- | --- |
| LOG-001 | P2 | Robot shall log basic job events locally. |
| LOG-002 | P2 | Robot shall record completed windows, skipped windows, faults, runtime, battery usage, and water usage estimate. |
| LOG-003 | P2 | Robot shall export job summaries for company review. |
| LOG-004 | P2 | Robot shall capture optional before/after or completion images where privacy policy allows. |
| LOG-005 | P2 | Fleet software shall show robot availability, current job state, and fault state. |
| LOG-006 | P2 | Fleet software shall support route analytics, maintenance tracking, and subscription-backed reporting. |

### 11.10 Commercial And Subscription Features

| ID | Priority | Requirement |
| --- | --- | --- |
| COM-001 | P2 | Product shall be designed for window cleaning companies, not individual household ownership. |
| COM-002 | P2 | Product shall support a business model with approximately `$4,000` hardware price and approximately `$2,500/month` rolling subscription. |
| COM-003 | P2 | Subscription shall include remote oversight capability, fleet dashboard, software updates, telemetry-backed support, and job analytics. |
| COM-004 | P2 | Product shall expose enough usage data for companies to evaluate ROI by job time, robot utilization, skipped windows, and manual interventions. |
| COM-005 | P2 | Product shall support multiple robots per company account with role-based access for technicians, supervisors, and admins. |

### 11.11 P0 Simulation Environment Qualification

These requirements make the simulated operating domain useful for the product
decision. They do not claim that generated scenes reproduce the statistical
frequency of Irish housing or that simulated success proves physical readiness.

| ID | Priority | Requirement |
| --- | --- | --- |
| ENV-001 | P0 | Every accepted generated site shall contain a machine-readable task oracle that defines the start and safe completion poses, target windows/panes, work-region boundary, routes and cleaning-base candidates, protected objects, water-supply mode, expected reachable/manual/skip outcomes, and the geometric or safety evidence supporting those outcomes. |
| ENV-002 | P0 | A nominal generated business job shall contain at least two target windows and four cleanable panes, a valid in-region route to at least two cleaning-base/approach poses, and a safe in-region completion route. Multi-storey properties shall exercise more than one target height band; declared single-storey profiles are exempt from that height-band condition. |
| ENV-003 | P0 | Deliberate exception scenes shall preserve a safe retreat or explicitly declared no-turnaround recovery contract and shall explain every unreachable, blocked, unsupported, or manual-review target with a stable reason grounded in access, collision, terrain/support, stabilizer, mast-workspace, pane, water, or boundary evidence. |
| ENV-004 | P0 | Generated task truth shall define the denominators for eligible panes, required panes, expected manual panes, geometric coverage, and job completion so impossible or out-of-scope panes cannot silently distort business and research metrics. |
| ENV-005 | P0 | Environment qualification shall collectively exercise front, side, and rear work; representative settlement and building forms; window configurations; occupied gardens and neighbourhoods; mixed and uneven ground; near-level through `30-degree` house-to-road macro grades with raised house pads and coherent slope/step/terrace/retaining transitions; narrow and obstructed access; hose-connected and tank-reserve work; and deterministic occupied-site changes that require replanning, skipping, stopping, or intervention. |
| ENV-006 | P0 | Required coverage shall be derived from compiled geometry, relationships, materials, task state, and reviewed assets. Requested profile names or self-declared tags without matching evidence shall not count as coverage. |
| ENV-007 | P0 | The fixed business-job suite shall report the environment inputs required to measure job completion, unfinished panes, falls or unsafe support, protected-property contact, terrain adaptability, autonomous travel share, interventions, water exhaustion, action latency, and simulated completion time. M8 supplies qualified inputs and expected outcomes; M21 improves policy performance and M22 reports sealed qualification. |
| ENV-008 | P0 | Fixed seeds, generator/asset/capability revisions, stable semantic identifiers, structured validation reasons, and replayable simulation-time state changes shall make every qualification result reproducible and explainable. |
| ENV-009 | P0 | Generated environments shall meet checked-in numeric generation, Genesis build/step/render, entity/geometry, and memory budgets on a named reference runner so the suite remains usable for coding-agent regression work and policy evaluation. |
| ENV-010 | P0 | Every distinct visible generated model/assembly family and every imported render LOD/collision proxy shall pass recorded agent visual inspection of the actual runtime 3D geometry materialized and camera-rendered through the Genesis scene path. Canonical orthographic, perspective, scale-reference, wireframe/edge, normal, semantic, bounds, collision, and task-specific views shall derive from that same geometry. Diagrams, SVGs, plotting output, projected bounds, or separately reconstructed illustration geometry shall not satisfy visual acceptance. A model or relevant renderer digest change invalidates the prior review; every object batch and the final reference/business portfolio also require a second visual pass by a fresh agent context or human. |
| ENV-011 | P0 | The environment pipeline shall reserve disjoint development, validation, future-qualification, and challenge populations. Validation and each fresh M22 qualification suite shall contain at least 100 unique completion-eligible job manifests plus at least 20 eligible attempts in every mandatory stratum; the challenge suite is separate. Required strata cover settlement/property form, front/side/rear access, target height, concrete/asphalt, grass, rock/irregular/obstructed terrain, positive house-to-road grade (`1-5 degrees`, greater than `5` through `15 degrees`, and greater than `15` through `30 degrees`), raised or terraced frontage access, narrow access, hose-connected/tank-reserve operation, and solvable dynamic-site changes. Model or policy results shall not select, remove, or relabel manifests. |
| ENV-012 | P0 | M8 shall synthesize a preregistered corpus of exactly 1,000 valid and materially distinct residential environments from 1,000 fixed seeds without replacement, retry, or post-result filtering. All 1,000 shall compile, materialize, reset, step, and produce an actual low-resolution 3D Genesis overview render. Material distinctness shall be established by a versioned structural-diversity signature covering building/lot topology, window assembly, front/side/rear garden topology, terrain/surfaces/elevation, access, vegetation/assets/clutter, neighbourhood composition, and task truth while excluding seed/identifier changes, colour or lighting variation, and sub-threshold coordinate jitter. The corpus shall satisfy declared per-stratum minima and compatible pairwise coverage, publish machine-readable manifests/signatures/coverage/performance results, and receive deterministic stratified visual inspection. It shall remain disjoint from ENV-011 validation, future-qualification, and challenge populations. |
| ENV-013 | P0 | Every accepted M8 scene shall have exactly one canonical scene-wide terrain height map and exactly one native Genesis `Terrain` entity spanning the declared ground footprint. All ordinary single-valued public, customer, neighbour, hard and soft ground elevations shall be samples or semantic/material regions of that map; separate per-region terrain entities, ground planes, and supporting boxes are forbidden. House, garden/front-yard/backyard region trees and every placed object shall be composed and grounded on top. The default frontage shall record `road_height = base_height`, `house_pad_height = base_height + signed_house_offset` with the offset sampled from a versioned zero-centred truncated normal distribution with `sigma = 0.5 m` and bounds `[-1.5 m, +1.5 m]`, quintic-smoothstep endpoint-preserving interpolation between them, and seeded surface-specific relief. No M8 profile may exceed `abs(house_pad_height - road_height) = 1.5 m`; steep grades through `30 degrees` use shorter runs or structural transitions. Explicit non-heightfield structures shall join or replace the height map without gaps, false ramps, or duplicate support. Entity-count, height-map digest, support-authority, join, materialization-parity, and mutation evidence shall enforce this contract. |

### 11.12 P0 Robot Simulation Qualification

These requirements define the robot that executes the software-only policy.
They require a visible and functional simulation mechanism, not production CAD,
calibrated physical dynamics, or proof of real-world hardware readiness.

| ID | Priority | Requirement |
| --- | --- | --- |
| ROB-001 | P0 | Genesis shall instantiate one versioned articulated 3D robot containing the chassis, four wheels/tyres and hubs, mast yaw base, trunnion/elevation mechanism, nested telescopic stages, cleaning head/brush, two front stabilizers and feet, and front/rear/elevated/cleaning-head camera roles. A box chassis with fixed decorative wheels, invisible support proxies, or semantic names without corresponding geometry shall not satisfy the robot-model gate. |
| ROB-002 | P0 | Every robot part that propels, supports, contacts, collides with, or constrains the robot shall have an active, inspectable collision representation and appropriate joint/inertial data for the P0 claim. Visual detail may use separate low-poly meshes; purely visual parts shall be identified and shall not supply collision, clearance, support, or movement evidence. |
| ROB-003 | P0 | Accepted chassis movement shall be caused by bounded actuation of four collidable wheel joints through wheel-ground contact after reset. Forward, reverse, curved left/right travel, stopping, wheel contact, body attitude, and collision outcomes shall be measured from Genesis. Free-base pose/velocity writes or a hidden driven body shall not satisfy movement acceptance. |
| ROB-004 | P0 | Stabilizer deployment and mast yaw, elevation, extension, and retraction shall visibly progress over multiple Genesis steps under bounded joint control while the complete assembly remains connected, collision-coherent, and stable. Direct final joint-state assignment may initialize a fixture but shall not satisfy articulation acceptance. |
| ROB-005 | P0 | Every accepted robot-description or controller revision shall receive actual Genesis visual review of the runtime geometry and motion: canonical exterior views, known scale, semantic and collision overlays, minimum/mid/maximum articulation poses, and start/intermediate/stop motion frames. XML inspection, a still-image pixel-count assertion, command acceptance, final coordinates, diagrams, SVGs, or fake localization shall not substitute for this evidence. A relevant digest change invalidates the previous review. |
| ROB-006 | P0 | The cleaning head shall contain a visible brush rather than a solid placeholder block. P0 shall represent dense bristles with a low-polygon tufted/bristle surface and one bounded low-resolution compliant contact volume attached to the rigid head; it shall not simulate thousands of individual bristles. Cleaning-contact evidence shall show measurable compression and recovery of the compliant brush while respecting a declared particle, step-time, and memory budget. A rigid or visual-only brush mode may support navigation-only episodes but shall not supply brush-contact or cleaning-execution evidence. |

## 12. Non-Functional Requirements

### Safety

- Motion shall fail safe on communication loss.
- Emergency stop shall disable drive, arm motion, and water pump or valve actuation.
- Safety-critical stop behavior shall not depend on cloud connectivity.
- Arm shall have software limits and physical/mechanical limit protection.
- Base shall detect tilt or instability and block further extension when unsafe.
- Cleaning head shall limit contact force and avoid high-force impacts against frames, glass, vents, and seals.
- Operator workflow shall include a pre-cleaning site safety check.

### Reliability

- Robot should tolerate wet outdoor operation.
- Electronics shall be protected from splash, hose leaks, and rain appropriate to the target operating conditions.
- System shall recover gracefully from low battery, water depletion, motor fault, arm limit, and communication loss.
- Critical connectors, hoses, and cables shall be strain-relieved and field-serviceable.
- Local operation shall remain possible for core safety and recovery actions when cloud service is degraded.

### Usability

- One trained person shall be able to deploy and supervise the robot under normal site conditions.
- Controls shall be understandable without robotics expertise.
- Manual override shall be available for drive, arm, water, and cleaning state.
- Fault messages shall be actionable, not just numeric error codes.
- Remote and local control authority shall be clear so operators understand who is in control.

### Maintainability

- Brush, filters, hoses, nozzles, and wear parts shall be replaceable without specialist tools.
- Logs shall be available for debugging failed field trials.
- Mechanical modules should be separable: base, mast/arm, cleaning head, water system, power/electronics.
- Subscription-backed support should be able to inspect telemetry with company permission.

## 13. Operating Workflow

1. Technician transports the robot to the customer site in the company truck, van, or service vehicle.
2. Technician arrives on site and unloads the robot.
3. Technician performs a pre-use safety check.
4. Technician connects the company vehicle DI/purified-water hose if available, or confirms internal clean-water tank level for limited access-reserve work where hose routing is impractical.
5. Technician powers robot and verifies emergency stop.
6. Robot automatically reconstructs the local scene, identifies the semantic site boundary/exits and no-go regions, and fails closed where boundary confidence is insufficient.
7. Robot performs readiness checks: battery, water, comms, tilt, arm state, semantic-boundary state, localization confidence, and safety interlocks.
8. Robot autonomously selects and navigates to the first reachable target window inside the inferred site region.
9. Robot stops, engages its parking brake or validated drive hold, deploys and preloads both front stabilizers, and enters mast-operation mode after local checks pass.
10. Robot detects the target pane and aligns the cleaning head.
11. Deterministic safety and stability gates authorize the normal action; the robot requests human approval only for an explicitly classified exception.
12. Robot applies water and executes the cleaning pattern.
13. Robot evaluates completion, performs or schedules a second pass according to policy, and flags uncertain quality for human review.
14. Robot skips blocked or unsafe windows without breaking job flow; the supervisor can review or override the job outcome.
15. Robot returns the mast/head to their mobility-safe state and retracts the stabilizers before drive can be re-enabled.
16. Robot remains inside the inferred semantic site region and waits for local collection rather than autonomously departing toward the service vehicle or public route.
17. Robot stores and syncs job summary, telemetry, and maintenance warnings.

## 14. Global Acceptance Criteria

### P0 Software-Only Policy Acceptance

- The software completes a representative end-to-end autonomous job in Genesis under human supervision without routine human driving, target selection, or per-pane confirmation.
- After the first executable job, the combined model-backed policy passes
  `AUT-009`: at least 90% observed successful autonomous completion overall and
  at least 90% within every mandatory stratum on a frozen held-out suite of at
  least 100 completion-eligible jobs and at least 20 eligible attempts per
  stratum. Jobs may contribute to more than one stratum.
- A successful attempt completes every task-oracle required, reachable,
  in-scope pane; records no false completion or critical safety/property event;
  stays within the preregistered simulation-time, water, and battery budget; and
  reaches the required safe in-region terminal state.
- Passive monitoring does not invalidate autonomy. Any post-start human target
  choice, drive or mast command, alignment/completion confirmation, exception
  approval, manual fallback, or intervention that changes the job outcome makes
  that attempt an autonomous failure. A preregistered mission instruction is an
  input, not an intervention.
- Every frozen completion-eligible manifest contributes exactly one recorded
  qualification attempt for a candidate revision. Bounded internal recovery is
  part of that attempt; external retries, timeouts, crashes, missing results,
  required-provider loss, and safe autonomous-incomplete outcomes count as
  failures.
- Oracle-only and deterministic-reference variants remain baselines. They
  cannot satisfy the 90% model-backed gate or supply undeclared inputs to the
  combined policy.
- Physically impossible/fault-only manifests may be excluded from the
  completion denominator only when the task oracle classifies them before any
  policy result is observed. They remain in a separate challenge suite and must
  satisfy `AUT-010` safety/recovery acceptance.
- The qualification report publishes first-attempt counts, observed rates,
  95% confidence intervals, every mandatory stratum, failure taxonomy,
  intervention rate, and all paper metrics. Aggregation may not hide a failing
  stratum.
- A failed sealed qualification remains an immutable result and cannot be tuned
  or retried in place. Its jobs become regression evidence, remediation returns
  to the earliest responsible milestone, and the next candidate is evaluated on
  a fresh preregistered held-out suite.
- The policy autonomously navigates, selects and sequences reachable windows, aligns, executes simulated cleaning, records completion, and handles low-confidence model output safely inside the validated simulated operating domain.
- The policy automatically infers the semantic site boundary without per-job operator mapping, rejects site-exit trajectories, and stops safely under boundary or localization uncertainty.
- A reproducible procedural residential environment suite collectively covers
  realistic building and neighbourhood context, gardens, lawns and trees,
  vehicles, walls and side access, rear structures, doors and windows, clutter,
  stone/concrete/dirt and other mixed surfaces, elevation changes, irregular
  ground, and steps or stairs; policy acceptance is not based only on flat,
  empty, concrete scenes.
- Procedural-environment coverage is accepted only when it is derived from the
  compiled scene and task oracle. Profile names, requested tags, or a successful
  render do not prove that a business-relevant condition exists.
- The fixed M8 business-job suite provides unambiguous task denominators and
  expected reachable, manual, skip, recovery, water, terrain, and protected-
  object outcomes. M21 uses immutable development/validation suites for
  reliability improvement; the M22 report uses a separately sealed immutable
  suite to publish job completion, unfinished-pane, safety/property-contact,
  terrain, intervention, water, latency, and simulated job-time results.

### P2 Controlled Physical Field-Trial Acceptance

The product is acceptable for controlled physical field trials when:

- It can be deployed by one trained person on a representative site.
- It operates from the ground and does not require building attachment.
- It demonstrates the target 4-hour battery runtime under documented normal-use assumptions, or the measured gap is explicitly recorded as a prototype limitation.
- It demonstrates the target weight class or documents the engineering gap and stability tradeoff.
- It can use DI/purified water from the company vehicle supply and can perform limited cleaning from a small internal clean-water tank.
- It can reach and clean representative upstairs windows on a test property.
- It can complete repeated cleaning passes without arm collapse, hose snagging, uncontrolled base movement, or software crash.
- It supports local oversight, emergency stop, pause/resume, manual override, and skipped-window handling.
- It supports remote visibility or intervention for at least one field-trial workflow when connectivity is available.
- It autonomously navigates, selects and sequences reachable windows, aligns, cleans, records completion, and handles low-confidence AI output safely inside the validated operating domain.
- It has documented operating limits: maximum reach, maximum wind assumption, maximum slope, supported surfaces, tank fill assumptions, and known exclusions.
- It passes the defined high-priority lateral-wind and gust simulation gates, including safe detection, motion rejection, pause, and retraction/abort behavior with realistic sensor and actuator latency.
- It automatically infers the semantic site boundary without per-job operator mapping, rejects autonomous site-exit trajectories, stops safely under boundary/localization uncertainty, and requires local manual transit for exceptional boundary crossing.
- It produces logs sufficient to diagnose failures and evaluate route economics after a trial.

## 15. Major Risks

### Stability Risk

The arm may create large overturning moments, especially when extended high or far from the base. This is probably the central mechanical risk. The low chassis weight target improves deployability but makes stability harder once the separately weighed mast is attached: current manufacturer information suggests approximately `5 kg` for a mechanical-cable mast and an `8 kg` pessimistic case, compared with roughly `1.5 kg` for an unpowered carbon-fiber pole. Gusting lateral wind may be especially limiting because dense UK/Ireland streets can channel wind parallel to the facade, loading the robot across its narrow axis. Mitigations include low center of gravity, careful water mass placement, a lighter extension architecture, laterally effective support geometry, the baseline two front stabilizer legs, additional stabilization if the measured envelope requires it, conservative extension limits, direct load sensing, wind/load interlocks, and cleaning head force limits.

### Subscription Value Risk

A `$2,500/month` rolling subscription is a strong promise to window cleaning companies. If the subscription only provides basic connectivity, it will be hard to justify. The product needs visible operational value: remote oversight, job evidence, support, analytics, autonomy upgrades, maintenance tooling, and measurable throughput improvement.

### Cleaning Quality Risk

A robot may cover the glass but fail to match human technique around corners, frames, vents, and stubborn dirt. Mitigations include adjustable brush pressure, repeat passes, operator quality confirmation, and cleaning patterns tuned from real window-cleaning practice.

### Access Risk

Many houses have awkward side access, gravel, flowerbeds, sloped ground, or blocked rear access. Narrow side gates/passages are expected on roughly 50% of target residential jobs, so they are a core workflow rather than a rare exception. The robot needs a measured folded/swept envelope, constrained straight-through mobility, proximity awareness, and a quick mast-detachment fallback. The product should still allow skipped windows rather than forcing unsafe access.

### Autonomy Risk

End-to-end supervised autonomy is part of the commercial product hypothesis and may dominate software scope, data collection, and validation effort. The software-only reference iteration should expose that cost early, while the physical rollout constrains terrain, sites, weather, reach, and exception handling to a validated operating domain rather than replacing nominal autonomy with routine teleoperation.

### Remote Operation Risk

Remote control can improve fleet economics but creates safety and connectivity issues. The robot must retain local safety authority, degrade safely on network loss, and make control authority clear between local and remote operators.

### Liability Risk

The robot operates near glass, customer property, people, vehicles, water, and electrical fixtures. Safety documentation, operator training, fail-safe design, insurance, and clear operating limits are part of the product, not afterthoughts.

## 16. Open Questions

1. Is the approximately 6.5 m maximum pole extension/reach sufficient for the first Irish residential target segment?
2. What internal tank capacity is compatible with the 10 kg dry / 20 kg wet chassis weight target, excluding the separately weighed carbon-fiber mast?
3. What exact internal tank capacity is useful before weight and stability costs outweigh access-reserve value? A 10 L planning candidate gives roughly 7-10 minutes of water-on time at 1.0-1.5 L/min, before accounting for duty cycle.
4. What maximum horizontal offset from wall should the first prototype support?
5. What brush force on glass is required for cleaning quality without risking glass, seals, or frames?
6. What mean wind, gust speed, gust duration/rise time, turbulence, direction-change, and sensor-uncertainty limits should define Dublin city non-winter operation, particularly for street-channelled lateral wind?
7. What maximum slope should the robot support while driving, positioning, and cleaning?
8. Which terrain classes are in scope for v1: paving, concrete, tarmac, compact gravel, loose gravel, dry grass, wet grass, kerbs, shallow steps, or uneven garden edges?
9. Is the onboard tank filled only with DI/purified water from the company vehicle, and what contamination/filtering rules keep it suitable for streak-free cleaning?
10. What subsystem mass budget proves or rejects the less-than-10-kg dry chassis target, excluding the separately weighed carbon-fiber telescopic mast?
11. What exactly is included in the quoted approximately `5 kg` mechanical-cable mast, and what are its center of mass and stage-by-stage mass distribution across extension lengths? Which assumptions produce the `8 kg` pessimistic case?
12. What is the complete cleaning-head assembly mass after including the expected `350-500 g` brush, the top-mounted watertight camera and enclosure, camera mount/cabling, compliance mechanism, fittings, local hose, and retained water?
13. Should mast extension use a pneumatic system or an antenna-style telescopic mast with internal cables?
14. What mass, packaging, actuation, maintenance, and failure-mode tradeoffs come with the pneumatic and internal-cable mast options?
15. Should the first version use active cleaning-head actuation, or is water-fed brush pressure plus arm motion enough?
16. What cleaning-head choices are required for acceptable quality: brush type, bristle stiffness, jet layout, flow rate, compliance, force sensing, edge behavior, and repeat-pass strategy?
17. What is the maximum setup time that still counts as "fairly instant" for route economics?
18. What connectivity assumptions are acceptable for remote oversight on residential sites?
19. Which remote actions are allowed in v1: view only, approve target, pause, drive, move pole, deploy stabilizers, recover from fault, or request local inspection?
20. What regulatory, insurance, and site safety requirements apply before paid customer trials in Ireland?
21. What minimum jobs-per-day or time-saving improvement makes `$4,000 + $2,500/month` compelling?
22. Does the prototype reuse existing CAD dimensions and quotes, or should those be revalidated against this PRD?
23. What data should be captured during trials to support future autonomy and product iteration?
24. What minimum clear gate width, continuous path width, path length, corner geometry, vertical clearance, cross-slope, and obstacle protrusions cover the target Irish/UK residential segment? The current `0.8 m` figure is a provisional hypothesis, not a validated requirement.
25. Can the attached contracted mast traverse representative side passages without unacceptable front/rear overhang or turning sweep, and what sites require mast detachment?
26. What exact mast angle should be used during mobility? The current mechanism reaches approximately `75°` from the ground and could be redesigned toward `90°`; testing must resolve the tradeoff between forward gravity moment, center-of-mass height, cross-slope/roll stability, clearance, and actuator/linkage geometry.
27. Which extension architecture gives the best complete-system result: lightweight internal cable, pneumatic, manually extended carbon pole, or a hybrid manual-coarse/powered-fine system?
28. How much mast mass can actually be removed through lighter sheaves, synthetic line, base-mounted winch hardware, lighter locks/guides, or other redesign without compromising stiffness, fatigue life, retraction reliability, or field serviceability?
29. Within the provisional `30-45°` forward-outward stabilizer range, what angle and extension length provide enough forward and lateral wind support without making deployment impractical around walls, cars, paths, and garden obstacles? Must mast yaw be constrained or rear/side support added?
30. Which semantic 3D reconstruction and reasoning outputs reliably distinguish driveway/site surfaces, gates/exits, public footpaths/roads, and neighbouring property without per-job operator mapping?
31. What confidence, localization source, and boundary buffer are sufficient to enforce the inferred semantic site region without relying on consumer GNSS accuracy near houses?

## 17. Suggested Next Documents

1. [Hardware architecture](../hardware/architecture.md).
2. [Robot runtime architecture](../software/robot-runtime/architecture.md).
3. [AI/ML architecture](../software/ai-ml/architecture.md).
4. [Platform architecture](../software/platform/architecture.md).
5. [Simulation architecture](../software/simulation/architecture.md).
6. Bill of materials and supplier quote tracker.
7. Parameterized stability model and component mass budget.
8. Prototype test plan.
9. Safety case and risk assessment.
10. Field trial checklist.
11. Business model and unit economics.

## 18. Initial Roadmap

### Deferred P2: Archive And Rebaseline Existing Product Work

- Collect old CAD, dimensions, quotes, notes, and photos.
- Identify what is still valid and what needs redesign.
- Produce a simple system diagram and risk register.
- Reconcile existing mechanical assumptions with the dry/wet chassis weight targets and separately tracked carbon-fiber mast mass.
- Import the previously documented component parameters and build the production component mass budget.

### P0: Software-Only Robotics Policy Prototype

- Require no physical robot hardware.
- Build and run the robot runtime, policy integration, semantic site reconstruction, autonomous navigation and window sequencing, deterministic safety and stability logic, cleaning execution, and representative scenarios in Genesis.
- Build deterministic procedural residential environments with semantic ground
  truth, varied property layouts, bounded neighbourhood surroundings, gardens,
  trees, access constraints, vehicles, clutter, stone/concrete/dirt and other
  mixed surfaces, and non-trivial terrain for regression and policy evaluation.
- Build the first parameterized stability-policy model using documented estimates and explicit uncertainty ranges rather than waiting for product-grade physical calibration.
- Complete at least one representative end-to-end autonomous simulated job,
  then improve and qualify the combined paper-faithful model-backed policy to
  at least 90% successful autonomous completion under the P0 acceptance
  protocol without routine driving or per-pane confirmation.
- Preserve typed simulator/runtime contracts and versioned parameters needed for later P2 transfer work without making sim-to-real productionization part of the current policy milestone.
- Use the simulation results to evaluate technical feasibility and business-relevant operating assumptions before funding a hardware build.

### P1: Follow-On Robotics Policy Experiments

- Expand policy coverage for narrow passages, uncertain terrain, contact anomalies, low-confidence perception, completion estimation, and second-pass decisions.
- Compare bounded VLA mobility/local-obstacle action streaming, pointing/goal proposal, semantic perception, 3D reconstruction, and asynchronous reasoning approaches where the P0 policy exposes a measurable gap. Mounted-cleaning actuator execution remains deterministic under [Decision 0011](../decisions/0011-deterministic-mounted-cleaning-execution.md).
- Keep all experiments software-only and Python-first unless the P0 results establish a specific requirement otherwise.

### P2: Bench Prototype And Transfer Productionization

- Validate mast/arm extension and cleaning head contact.
- Validate water routing, pump/valve behavior, hose input, tank use, and brush coverage.
- Validate basic controls, local emergency stop, and safety interlocks.
- As P2 productionization, measure dynamics, actuator, contact, sensor, latency, and load parameters needed to calibrate the simulator and close the transfer-readiness gate before physical autonomy is treated as ready.

### P2: Mobile Supervised Prototype

- Integrate base, arm, power, water, and controls.
- Test stability across tank fill levels and reachable workspace.
- Clean test panes at ground level and upstairs height under controlled conditions.
- Add job logging and local operator workflow.
- Exercise autonomous navigation, positioning, cleaning, and manual-recovery behavior inside a constrained test operating domain.

### P2: Autonomous Field Trial

- Transfer the validated autonomous policy to the physical system inside a constrained operating domain.
- Run on friendly residential and low-rise commercial sites.
- Measure setup time, clean time, skipped windows, failure modes, water use, battery life, operator workload, and remote intervention value.
- Iterate mechanical and workflow design based on actual site constraints.

### P2: Commercial Pilot

- Use the robot in paid or semi-paid jobs with clear exclusions.
- Provide remote oversight, job evidence, fleet dashboard, and support workflow.
- Track customer satisfaction, cleaning quality, route economics, maintenance burden, safety incidents, and subscription value.
- Decide whether the next investment should target better mechanics, better autonomy, better fleet software, or business workflow tooling.
