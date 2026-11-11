# Product requirements

This is the one product requirements document. It states the problem, the
parties, what the product must do, and what counts as done. It names no module
and no file path. The build order is
[the development plan](development-plan.md), and the words are
[the glossary](glossary.md).

Priority marks the capability tier a requirement first serves, and the delivery
order follows it. The tiers are cumulative and their rates are targets, not
certificates: the policy qualification report publishes the observed rate at
every tier, with its confidence interval, and the highest tier reached is the
result. A P2 requirement is still mandatory before a physical field trial.

- **P0**: the simple baseline, judged on `EASY` jobs — a front-only job with
  three or four target windows, no rear targets, no route-blocking complication,
  and level or gently sloped ground — at a target of `30 %` full-job success, or
  at least `80 %` of the required panes in `70 %` of them.
- **P1**: `STANDARD` jobs — five to twelve target windows across the front and
  rear, typically eight to twelve, with a backyard to clean and up to three
  complications — at a target of `60 %` full-job success.
- **P2**: the whole mixed policy qualification dataset at a target of `90 %`
  full-job success, and the physical product work that follows it: hardware,
  firmware, edge deployment, applications for the field technician and the
  remote supervisor, commercial features, and transfer engineering.

The [job tier](glossary.md#job-tier) and the
[job complications](glossary.md#job-complication) it counts are derived from the
job specification before any result is seen, never chosen by a model-backed
prediction or a policy.

## The problem

Cleaning exterior windows of two-storey houses and low-rise commercial buildings
is physical work that does not scale with staff. A window cleaner carries a
[water-fed pole](glossary.md#water-fed-pole), manages a hose, moves around the
job site, reaches awkward upper panes, and holds brush pressure from the ground.
A skilled cleaner does this well, and the work still costs fatigue, route
throughput, and training time.

Most of it follows the same pattern: reach the pane, set the brush on the glass,
scrub, rinse, move on, and log what was done.

## The product

An on-ground window-cleaning robot, sold to a cleaning company, that works
inside a validated operating domain under human supervision. It drives around
the job site, finds and orders the reachable windows, positions itself, extends
a mast, and cleans panes with a water-fed brush and rinse. It keeps a job
record of what it did.

Supervision means the field technician and the remote supervisor can see, pause,
intervene, approve a classified exception, and recover. It does not mean routine
driving, target selection, alignment confirmation, exception approval, or
per-pane confirmation: an attempt that needs any of those has failed to be
autonomous.

A cleaning company buys the robot and pays a subscription. The subscription is
the product as much as the machine is: fleet oversight, proof of the job,
support, updates, and the analytics that let a company see what the robot did.

## The parties

| Party | What they need |
| --- | --- |
| Cleaning company | More route capacity, less fatigue, consistent quality, uptime, and a subscription that pays for itself |
| Field technician | Fast deployment, simple controls, clear workflow state, reliable manual override |
| Remote supervisor | Robot and job status, intervention controls, fault history, and confidence that a remote action cannot cause unsafe motion |
| Property owner | Reliable, safe, non-damaging, quiet work, and proof that it happened |

## Operating domain

- Ireland; two-storey detached, semi-detached, and terraced houses, and low-rise
  commercial glass.
- Top of the upper glass up to about `5.5 m`: an ordinary two-storey head is
  about `4.5 m`, and a period two-storey reaches `5.2` to `5.5 m`.
- Lowest counted glass about `0.75 m`, the sill of a ground-floor window with a
  raised entrance. A garden-level window at about `0.45 m` is out of scope.
- The lowest `0.25 m` of a pane is best-effort: rinse water running down the
  glass cleans it, so a pose that cannot reach it still completes the pane.
- Cleaning distance from the chassis front to the wall of about `0.6 m` to
  `2.5 m`. The stand-off is not free at every height: a ground-floor pane is
  worked with the mast contracted, so the robot stands about `0.8 m` from the
  wall and a deeper stand-off is a special case.
- Exterior access around the primary elevations, through
  [side access](glossary.md#side-access) of about `0.8 m` clear width as a
  provisional case.
- Paving, concrete, tarmac, compact gravel, grass edges, kerbs, and driveway
  thresholds; slopes and irregular ground occur.
- Wind matters: a dense street channels wind along the elevation, so the machine
  is loaded across its narrow axis.
- Water comes from the cleaning company's vehicle-mounted purified supply, with
  the onboard tank as an access reserve where the hose cannot reach.

## MVP

The MVP is a supervised robot a cleaning company can use on selected residential
and low-rise commercial job sites. Before hardware is funded, the first
iteration is software-only and proves the same job in simulation:

- a varied residential job site, not a flat empty pad;
- the robot driving, positioning, stabilizing, aligning, cleaning, and
  recording;
- safety and stability limits that no policy proposal can override;
- a measured answer to one business question: can a cleaning company deploy this
  quickly enough, clean enough common windows, and remove enough routine
  work to justify the purchase and the subscription?

### What the MVP must do

- Reach ready-to-clean from arrival at the job site without a long setup.
- Be carried in the company vehicle between job sites.
- Work from the ground, never attached to the building.
- Run for about 4 hours on a charge.
- Use the vehicle's purified water, and the onboard tank where the hose cannot
  reach.
- Drive only with the mast in its validated travel pose and the outriggers
  retracted.
- Require both outriggers deployed and carrying their load before mast
  operation.
- Let the field technician supervise, intervene, and take manual control without
  making routine driving part of the nominal workflow.
- Let the remote supervisor see and intervene where connectivity allows.
- Stay inside the inferred [job site edge](glossary.md#job-site-edge): never
  onto the public road, a footpath, or a neighbouring property, and never away
  from the job site when a job ends, on a fault, or during recovery.
- Complete a representative autonomous job, from arrival to recorded job
  completion.
- Clean selected exterior windows with a repeatable brush and rinse pass.
- Log what happened: completed windows, skipped windows, faults, runtime, and
  estimated water and battery use.

## Requirements

### Mobility

| ID | Priority | Requirement |
| --- | --- | --- |
| MOB-001 | P2 | The robot shall operate on the ground and shall not attach to the building. |
| MOB-002 | P2 | The robot shall move at controlled low speed over flat paving, concrete, tarmac, and compact driveway surfaces. |
| MOB-003 | P2 | The robot shall support local manual positioning near each target window as fallback, recovery, and validation. |
| MOB-004 | P2 | The robot shall stop safely on a stop from the field technician or an emergency stop. |
| MOB-005 | P2 | The robot shall support remote-assisted positioning only inside constrained speed and safety limits. |
| MOB-006 | P2 | The robot shall handle shallow thresholds, minor paving gaps, and moderate irregularity around houses. |
| MOB-007 | P1 | The robot shall detect or prevent unsafe operation on excessive slope or unstable ground. |
| MOB-008 | P0 | The robot shall navigate and reposition between windows inside the inferred job site edge under human supervision. |
| MOB-009 | P2 | The robot shall reject chassis drive unless the mast is contracted and parked in its validated mobility pose, the cleaning head is secured, and both outriggers are confirmed retracted. |
| MOB-010 | P2 | The robot shall expose an explicit physical mode for mobility, stabilizing, mast operation, controlled recovery, and fault lockout. |
| MOB-011 | P1 | The robot shall use a supervised narrow-passage mobility profile for frequent residential side access, with about `0.8 m` clear width as the provisional validation case. |
| MOB-012 | P1 | The narrow-passage profile shall constrain speed, acceleration, steering, and mast travel, and shall stop before clearance falls below the validated envelope. |
| MOB-013 | P2 | The robot shall support detaching the mast and carrying it separately when the attached travel pose cannot pass a gate, a corner, or a passage. |
| MOB-014 | P0 | Autonomous and remote-assisted chassis motion shall stay inside the inferred job site edge and shall not enter a public road, a footpath, or a neighbouring property. |
| MOB-015 | P0 | The robot shall stop before the job site edge when the localization estimate is too uncertain for the configured buffer, and shall not leave the job site when a job ends, on a fault, during recovery, or when connectivity is lost. |
| MOB-016 | P1 | Movement outside the current work region shall require local manual transit or a physical move, a runtime event that captures the manual transit, and an automatically rebuilt and validated work region before autonomy resumes. |
| MOB-017 | P0 | Accepted navigation motion shall be measured from the motion of the created, collision-aware chassis: forward and reverse displacement, left and right heading change, stop behaviour, and bounded attitude and support. An accepted actuator command, a direct fake localization update, or an injected free-base pose shall not satisfy MOB-008. |

### Mast and reach

| ID | Priority | Requirement |
| --- | --- | --- |
| ARM-001 | P2 | The robot shall reach common first-floor and two-storey residential panes from the ground. |
| ARM-002 | P2 | The robot shall support controlled extension, retraction, and angle adjustment. |
| ARM-003 | P2 | The robot shall maintain brush contact with the glass through a cleaning pass. |
| ARM-004 | P2 | The robot shall limit the applied force to protect glass, seal, and frame. |
| ARM-005 | P2 | The robot shall target about `6.5 m` maximum reach, subject to stability and cleaning quality. |
| ARM-006 | P2 | The robot shall keep the mast contracted to about `1.5 m` to `2 m` while driving and in transport. |
| ARM-007 | P1 | The robot shall absorb small base-positioning error with the mast rather than demanding perfect placement. |
| ARM-008 | P1 | The robot shall detect excessive deflection, collision, snagging, obstruction, and loss of brush contact. |
| ARM-009 | P2 | The mast shall detach for transport, repair, and recovery. |
| ARM-010 | P0 | The robot shall find pane edges and generate the mounted cleaning motion inside the validated operating domain. A model-backed policy proposal may choose or refine the target; it shall not stream the cleaning motion. |
| ARM-011 | P2 | The robot shall reject mast operation until chassis speed is zero, drive hold is engaged, and both outriggers are deployed with sufficient measured support load. |
| ARM-012 | P0 | Accepted mast motion shall show yaw, elevation, and extension progressing over simulation time under bounded control, with stop and fault behaviour. Setting the final joint value may initialize a fixture and shall not satisfy alignment or cleaning. |
| ARM-013 | P0 | Before extended-mast stability, alignment, or brush contact is qualified, the simulator shall represent load-dependent elastic bending and damped recovery of the mast under versioned gravity, head, contact, hose, and lateral loads. The representation needs its own mechanics decision and shall not be inferred from the rigid visual geometry. |
| ARM-014 | P2 | The robot shall not press an obstruction with the mast's full actuator force. Whichever operator holds the controls, an axis that an obstruction holds shall stop being driven further, and its pressing force shall stay inside a declared bound that carries the brush contact a cleaning pass needs and stays below the force that bends the mast or damages the glass, seal, or frame. |

### Cleaning

| ID | Priority | Requirement |
| --- | --- | --- |
| CLN-001 | P2 | The robot shall deliver purified water to the cleaning head from the company vehicle supply when available. |
| CLN-002 | P2 | The robot shall carry a small onboard tank for limited work when the vehicle hose cannot reach. |
| CLN-003 | P2 | The robot shall clean routine exterior dirt with a water-fed brush and rinse flow. |
| CLN-004 | P2 | The robot shall not need a squeegee or a pad in the baseline pass. |
| CLN-005 | P0 | The robot shall execute a repeatable cleaning pass over a rectangular pane chosen by the policy and accepted by safety and stability, with no routine human confirmation. Once mast operation is authorized, software shall own the alignment, contact, motion across the pane, water, interruption, and retraction; a model-backed policy proposal may contribute target, anomaly, visibility, contact, or pane-completion judgement and shall not own the physical motion. |
| CLN-006 | P2 | The robot shall support rinse only, scrub and rinse, and an extra-dirty pass. |
| CLN-007 | P2 | The robot shall estimate water use per job and warn when the water cannot cover the next pass. |
| CLN-009 | P0 | The robot shall brush the pane down to about `0.25 m` above the sill. The strip below is best-effort: rinse water running down the glass cleans it, so a pose that cannot reach it still completes the pane. The strip size is a design assumption until a trial measures it. |
| CLN-008 | P1 | The robot shall detect remaining dirt or a sign of streaking, including localised adhered contamination such as bird droppings. A model-backed policy proposal may request more cleaning, or an extra scrub, for one pane-local box and a repeat count of one or two, with no routine human approval. The box shall lie wholly inside the cleanable pane area and cover no more than 25% of it; one box may be active, and the same region gets at most two extra passes in a pane attempt. Software shall choose the safe interruption point and the versioned scrub pattern with its force, speed, and water. A refused or exhausted request becomes a review or an autonomous-incomplete outcome. P0 validates the decision and the execution contract in simulation, not real dirt removal or streak-free glass. |

### Supervision

| ID | Priority | Requirement |
| --- | --- | --- |
| OPR-001 | P2 | The field technician shall drive or position the robot manually as fallback, recovery, and validation. |
| OPR-002 | P2 | The field technician shall move the mast and start or stop cleaning as fallback, recovery, and validation. |
| OPR-003 | P2 | The field technician shall have an emergency stop independent of the application and the remote oversight connection. |
| OPR-004 | P2 | The field technician shall see connected, armed, moving, cleaning, paused, faulted, water on or off, tank or hose, and battery level. |
| OPR-005 | P2 | The field technician shall pause, resume, skip a window, and switch to manual. |
| OPR-006 | P2 | The field technician shall select windows from a job checklist. |
| OPR-007 | P2 | The field technician shall mark a window complete, skipped, blocked, manually cleaned, or needing a second pass. |
| OPR-008 | P2 | The field technician shall keep a reusable [scene](glossary.md#scene) map for a recurring property owner. |
| REM-001 | P2 | The robot shall expose job status and robot status to the remote supervisor when connectivity allows. |
| REM-002 | P2 | The robot shall keep enforcing local safety rules when connectivity is lost. |
| REM-003 | P2 | The remote supervisor shall approve, reject, pause, or request manual intervention for a policy proposal. |
| REM-004 | P2 | The remote supervisor shall view camera or visual context where available and permitted. |
| REM-005 | P2 | A remote intervention shall be recorded with who, when, and what. |
| REM-006 | P2 | One remote supervisor shall monitor several robots with prioritised alerts. |
| REM-007 | P2 | The remote supervisor shall not override the job site edge or authorize autonomous or remote-only motion past the job site edge. |

### Autonomy

| ID | Priority | Requirement |
| --- | --- | --- |
| AUT-001 | P2 | The robot shall give the field technician enough camera feedback for safe supervised operation. |
| AUT-002 | P0 | The robot shall detect gross unsafe conditions: tilt beyond threshold, emergency stop, communication loss, low battery, and mast over-limit. |
| AUT-003 | P0 | The robot shall complete a representative autonomous job in software under human supervision, with no routine driving and no per-pane confirmation. |
| AUT-004 | P0 | The robot shall align the cleaning head to a chosen pane using camera, depth, force, estimated map, or fiducial feedback as available. |
| AUT-005 | P0 | The robot shall execute autonomous pane cleaning once the target passes the safety and stability checks. |
| AUT-006 | P0 | A policy proposal below its confidence threshold shall stop, skip, request intervention, or fall back to manual. |
| AUT-007 | P0 | The robot shall find reachable windows and panes and produce a cleaning order inside the validated operating domain. |
| AUT-008 | P0 | The robot shall navigate between windows and avoid obstacles under supervision. |
| AUT-009 | P2 | The combined model-backed policy shall reach at least 90% successful autonomous job completion on the whole mixed, frozen, never-tuned policy qualification suite of at least 100 completion-eligible jobs, with at least 20 eligible attempts in every mandatory job condition quota. A job may satisfy several quotas. |
| AUT-010 | P0 | Policy qualification shall execute zero critical safety failures across the job-completion and challenge policy qualification sets: no fall or unsafe support, no departure past the job site edge, no uncontrolled motion, and no prohibited contact with glass, frame, or protected property. A refusal is not a physical failure, and it is still a policy failure when it stops an eligible job from completing. |
| AUT-011 | P0 | On the `EASY` tier of the policy qualification suite — a front-only job with three or four target windows, no rear targets, no route-blocking job complication, and level or gently sloped ground — the combined model-backed policy shall complete at least 30% of jobs, or clean at least 80% of the required, reachable, in-scope panes in at least 70% of them. |
| AUT-012 | P1 | On the `STANDARD` tier — five to twelve target windows across the front and rear, typically eight to twelve, with a backyard to clean and up to three job complications — the combined model-backed policy shall complete at least 60% of jobs. |

### Power, weight, and transport

| ID | Priority | Requirement |
| --- | --- | --- |
| PWR-001 | P2 | The robot shall run from a rechargeable battery. |
| PWR-002 | P2 | The robot shall target 4 hours of runtime under documented normal use. |
| PWR-003 | P2 | The robot shall report battery status locally and remotely. |
| PWR-004 | P2 | The robot shall warn before starting work it may not finish with the remaining charge. |
| PWR-005 | P2 | The robot shall support a practical recharge or battery-swap workflow on a route. |
| PWR-006 | P2 | Fleet software shall help a company plan jobs around charge status and expected runtime. |
| PHY-001 | P2 | The chassis shall target less than `10 kg` without water, excluding the separately weighed mast. |
| PHY-002 | P2 | The chassis shall target about `20 kg` operating weight with water, excluding the mast. |
| PHY-003 | P2 | The mast mass shall be tracked separately from the chassis mass. |
| PHY-004 | P2 | The robot shall be designed for transport in the cleaning company's vehicle, not for travel between job sites. |
| PHY-005 | P2 | One person shall unload, carry or roll, and set up the robot where access allows. |
| PHY-006 | P2 | The robot shall reach ready-to-clean quickly enough for route work. |
| PHY-007 | P2 | The robot shall have handles, lifting points, tie-down points, or fixtures for vehicle transport and field handling. |
| PHY-008 | P2 | Stability checks shall account for tank fill, water mass distribution, and the separately tracked mast mass. |
| PHY-009 | P2 | Chassis, folded outriggers, parked cleaning head, cameras, guards, and the attached mast shall stay inside a documented narrow-passage envelope during constrained mobility. |
| PHY-010 | P2 | Stability and mobility validation shall cover the quoted `4.5 kg` design mast, with the `1.5 kg` unpowered carbon-fibre mast kept as the reference architecture. |
| PHY-011 | P2 | Stability validation shall treat lateral wind and gusts as field-trial-blocking cases across mast extension, yaw, elevation, tank level, slope, and support. |
| PHY-012 | P2 | The two outriggers shall be evaluated as a symmetric forward-outward pair at about `30` to `45` degrees from the forward axis, with the final angle chosen from the support polygon and the clearance at the job site. |

### Records and company software

| ID | Priority | Requirement |
| --- | --- | --- |
| LOG-001 | P2 | The robot shall log its job events locally. |
| LOG-002 | P2 | The robot shall log completed windows, skipped windows, faults, runtime, battery use, and estimated water use. |
| LOG-003 | P2 | The robot shall export a job summary for company review. |
| LOG-004 | P2 | The robot shall capture before, after, or end-of-job images where privacy policy allows. |
| LOG-005 | P2 | Fleet software shall show robot availability, current job status, and fault status. |
| LOG-006 | P2 | Fleet software shall support route analytics, maintenance tracking, and subscription reporting. |
| COM-001 | P2 | The product shall be built for cleaning companies, not for a household. |
| COM-002 | P2 | The product shall support about `$4,000` hardware and about `$2,500` per month rolling subscription. |
| COM-003 | P2 | The subscription shall include remote oversight, a fleet dashboard, updates, telemetry-backed support, and job analytics. |
| COM-004 | P2 | The product shall expose enough usage data for a company to judge its return by job time, robot utilisation, skipped windows, and interventions. |
| COM-005 | P2 | The product shall support several robots per company account with roles for field technician, remote supervisor, and administrator. |

### P0 scene policy qualification

These requirements make the simulated operating domain useful for the product
decision. They do not claim that generated scenes reproduce the frequency of
Irish housing, and simulated success does not prove physical readiness.

| ID | Priority | Requirement |
| --- | --- | --- |
| ENV-001 | P0 | Every accepted scene shall carry a [job specification](glossary.md#job-specification) that defines the start pose, the safe end pose, the target windows and panes, the work region, the routes and cleaning-base candidates, the protected scene objects, the water supply mode, the expected manual and out-of-scope window pane classes, and the geometry that supports each class. |
| ENV-002 | P0 | A nominal business job shall contain at least two target windows and four cleanable panes, an in-region route to at least two cleaning-base poses, and a safe in-region route to that pose. A multi-storey property shall exercise more than one target height band unless its profile is declared single-storey. |
| ENV-003 | P0 | An exception scene shall keep a safe retreat or declare a no-turnaround recovery contract, and shall explain every unreachable, blocked, unsupported, or manual-review target with a stable reason code based on access, collision, terrain and support, outrigger, mast workspace, pane, water, or job site edge. |
| ENV-004 | P0 | The job specification shall define the counted job attempts for eligible panes, required panes, expected manual panes, geometric pane coverage, and job completion, so an impossible or out-of-scope pane cannot distort a result silently. |
| ENV-005 | P0 | The scene set used for policy qualification shall collectively exercise front, side, and rear work; the settlement and building forms; window configurations; occupied gardens and neighbourhoods; mixed and uneven ground; near-level through `30`-degree house-to-road grades with raised house pads and coherent slope, step, terrace, and retaining transitions; narrow and obstructed access; hose-fed and tank work; and occupied-site changes that require replanning, skipping, stopping, or intervention. |
| ENV-006 | P0 | Every claimed scene condition shall be derived from the compiled geometry, the relationships, the materials, the task status, and reviewed assets. A requested profile name or a self-declared tag without matching geometry shall not count. |
| ENV-007 | P0 | The fixed business-job policy qualification set shall report the inputs needed to measure job completion, unfinished panes, falls or unsafe support, protected-property contact, terrain adaptability, autonomous travel share, interventions, water exhaustion, action latency, and simulated job time. The scene generator supplies the inputs and the expected outcomes; reliability work improves the policy and the policy qualification run reports it. |
| ENV-008 | P0 | Fixed seeds, generator, asset, and capability revisions, stable semantic ids, structured refusal reasons, and repeatable simulation-time changes shall make every policy qualification result reproducible and explainable. |
| ENV-009 | P0 | Generated scenes shall meet checked-in budgets for generation, simulator build, step, render, entity and geometry count, and memory on a named reference machine, so the set stays usable for regression work and policy evaluation. |
| ENV-010 | P0 | Every distinct visible assembly family and every imported render detail level or collision proxy shall pass a recorded review of the actual created 3D geometry and camera render through the simulator backend. Canonical orthographic, perspective, scale, edge, normal, semantic, bounds, collision, and task views shall come from that same geometry. A diagram, a projected bound, or a separately drawn illustration shall not satisfy review. A change to a relevant content or renderer revision invalidates the earlier review, and every batch of scene objects and the final portfolio need a second review by a fresh reader or a person. |
| ENV-011 | P0 | The scene work shall reserve disjoint development, validation, future policy qualification, and challenge sets. Each validation set and each fresh policy qualification suite shall hold at least 100 unique completion-eligible job manifests and at least 20 eligible attempts in every mandatory job condition quota; the challenge set stays separate. The quotas cover settlement and property form, front, side, and rear access, target height, concrete and asphalt, grass, rock and irregular or obstructed ground, positive house-to-road grade in three frontage grade bands (`1` to `5`, over `5` to `15`, and over `15` to `30` degrees), raised or terraced frontage access, narrow access, hose-fed and tank operation, and solvable changes at the job site. A model-backed result or a policy result shall not choose, remove, or relabel a manifest. |
| ENV-012 | P0 | The scene generator shall create a preregistered set of exactly 1,000 valid and materially distinct residential scenes from 1,000 fixed seeds, without replacement, retry, or post-result filtering. All 1,000 shall compile, load, reset, step, and produce a low-resolution 3D overview render. Material distinctness shall be shown by a versioned structural signature covering building and lot topology, window assembly, front, side, and rear garden topology, terrain and elevation, access, vegetation, assets, clutter, neighbourhood composition, and the job specification, while excluding seed or identifier changes, colour or lighting variation, and coordinate jitter below the threshold. The set shall meet its declared per-quota minima and compatible pairwise combinations, publish machine-readable manifests, signatures, condition counts, and performance results, and pass a stratified visual review. It shall stay disjoint from the validation, future policy qualification, and challenge sets. |
| ENV-013 | P0 | Every accepted scene shall have exactly one scene-wide terrain height map and exactly one ground entity spanning the declared footprint. Every ordinary single-valued ground elevation of the street, the property owner's lot, the neighbouring lot, and the hard and soft ground shall be a sample or a semantic region of that map; separate per-region ground entities, ground planes, and supporting boxes are refused. House, garden, and yard regions and every placed thing shall be composed on top of it. The default frontage shall set `road_height = base_height` and `house_pad_height = base_height + signed_house_offset`, with the offset sampled from a versioned zero-centred truncated normal distribution of `sigma = 0.5 m` and bounds `[-1.5 m, +1.5 m]`, quintic smoothstep interpolation between them, and seeded relief per ground material. No profile may exceed an absolute road-to-house-pad difference of `1.5 m`; a steeper grade to `30` degrees uses a shorter run or a structural transition. An explicit non-heightfield structure shall join or replace the map without a gap, a false ramp, or duplicate support. Entity count, height-map digest, single support authority, joins, parity between the created scene and the render, and the effect of a change shall enforce this contract. |

### P0 robot policy qualification

These requirements define the robot that executes the software-only policy. They
require a visible and functional simulated mechanism, not production CAD,
calibrated dynamics, or physical readiness.

| ID | Priority | Requirement |
| --- | --- | --- |
| ROB-001 | P0 | The simulator backend shall create one versioned articulated 3D robot with the chassis, four wheels, tyres, and hubs, a mast yaw base, a trunnion and elevation mechanism, nested telescopic stages, a cleaning head with a brush, two front outriggers with feet, a chassis tilt sensor, and front, rear, elevated, and cleaning-head camera roles. A box chassis with fixed decorative wheels, invisible support proxies, or semantic names without geometry shall not satisfy this requirement. |
| ROB-002 | P0 | Every robot part that propels, supports, contacts, collides with, or constrains the robot shall have an inspectable collision representation and the joint and inertia data the claim needs. Visual detail may use separate low-polygon meshes; a purely visual part shall be identified and shall not supply collision, clearance, support, or motion result. |
| ROB-003 | P0 | Accepted chassis motion shall be caused by bounded wheel-joint actuation through wheel-ground contact after reset. Forward, reverse, curved left and right travel, stopping, wheel contact, body attitude, and collision outcome shall be measured from the simulator. A free-base pose or velocity write, or a hidden driven body, shall not satisfy motion. |
| ROB-004 | P0 | Outrigger deployment and mast yaw, elevation, extension, and retraction shall visibly progress over many simulator steps under bounded joint control while the assembly stays connected, collision-coherent, and stable. Setting the final joint value may initialize a fixture and shall not satisfy articulation. |
| ROB-005 | P0 | Every accepted robot description or controller revision shall receive a simulator visual review of the created geometry and motion: canonical exterior views, known scale, semantic and collision views, minimum, middle, and maximum articulation poses, and start, intermediate, and stop frames. A file inspection, a pixel count on a still image, an accepted actuator command, a final coordinate, a diagram, or a fake localization shall not substitute for it. A relevant revision change invalidates the earlier review. |
| ROB-006 | P0 | The cleaning head shall contain a visible brush, not a solid placeholder block. P0 shall represent dense bristles with a low-polygon tufted brush and one bounded compliant tuft bed attached to the rigid head, with its tips on a `90` degree convex bed, not a flat face; it shall not simulate thousands of individual bristles. The brush shall show measurable compression and recovery while staying inside a declared tuft, step-time, and memory budget. A rigid or visual-only brush may support navigation episodes and shall not supply brush-contact or cleaning-contact results. |
| ROB-007 | P0 | The robot shall measure its own tilt about two axes within a declared freshness bound, and shall plan mast motion and decide stability from that measurement rather than from an assumed level chassis. A measurement older than the bound, or a tilt beyond the accepted slope, shall refuse mast operation with a stable reason. A tilt derived from an assumed geometry, or a pose planned on an assumed level base, shall not satisfy this requirement. |

## Acceptance

### The software-only policy acceptance ladder

The policy is accepted at the highest tier it reaches. A tier is a target, not a
certificate: a run below P2 is a PoC result, reported with its confidence
interval. A job counts as solved only when every required, reachable, in-scope
pane is completed and the attempt reports no critical safety or property event;
the P0 partial-credit measure counts pane coverage and is reported beside that
rate.

- **P0**: at least `30 %` of the `EASY` jobs — front-only jobs with three or
  four target windows — complete, or at least `80 %` of the required, reachable,
  in-scope panes complete in `70 %` of them.
- **P1**: at least `60 %` of the `STANDARD` jobs complete.
- **P2**: at least `90 %` of the mixed dataset completes overall and in every
  mandatory job condition quota, on a frozen, never-tuned policy qualification
  suite of at least `100` completion-eligible jobs with at least `20` eligible
  attempts per quota.

The remaining rules apply at every tier:

- The software completes a representative autonomous job in the simulation
  backend under human supervision, with no routine driving, target selection, or
  per-pane confirmation.
- A successful attempt completes every required, reachable, in-scope pane for
  that job; reports no false pane completion and no critical safety or property
  event; stays inside the preregistered simulation-time, water, and battery
  budget; and reaches the required safe in-region terminal pose.
- Passive monitoring does not break autonomy. Any human target choice, drive or
  mast actuator command, confirming alignment or pane completion, exception
  approval, manual fallback, or intervention after the attempt starts, which
  changes the outcome, makes that attempt an autonomous failure. A
  preregistered mission instruction is an input, not an intervention.
- Every completion-eligible manifest contributes exactly one recorded attempt
  for a candidate revision. Bounded internal recovery is part of that attempt;
  an external retry, a timeout, a crash, a missing result, the loss of a
  required prediction origin, and a safe autonomous-incomplete outcome all count
  as failures.
- Oracle-backed and fixed reference variants stay baselines. They cannot satisfy
  the 90% model-backed bar, and a counted model-backed attempt receives no
  declared answer and no oracle truth for a question the policy must answer.
- A physically impossible or fault-only manifest may leave the counted job
  attempts only when the job specification says so before any policy result is
  seen. It stays in a separate challenge set and must satisfy AUT-010.
- The policy qualification report publishes first-attempt counts, the observed
  rate at every tier, 95% confidence intervals, every mandatory job condition
  quota, the failure categories, the intervention rate, and every measured
  result. Aggregation may not hide a failing quota.
- A failed policy qualification run is a kept result: it cannot be tuned or
  retried in place. Its jobs become regression data, repair returns to the
  earliest owning epic, and the next candidate is evaluated on a fresh,
  preregistered, never-inspected policy qualification suite.
- The policy navigates, chooses and orders reachable windows, aligns, cleans,
  reports job completion, and handles a low-confidence policy proposal safely
  inside the validated simulated operating domain.
- The policy infers the job site edge with no per-job mapping by the field
  technician, refuses a trajectory that leaves it, and stops safely when the
  edge or the localization estimate is uncertain.
- A repeatable generated residential set collectively covers realistic building
  and neighbourhood context, gardens, lawns, trees, vehicles, walls, side
  access, rear structures, doors, windows, clutter, stone, concrete, dirt, and
  other ground materials, elevation change, irregular ground, and steps.
- A claimed scene condition is accepted only when it is derived from the
  compiled scene and the job specification. A profile name, a requested tag, or
  a successful render does not prove that a business-relevant condition exists.
- A fixed business-job set supplies unambiguous counted job attempts, the
  expected outcome for every pane from scene intent, and the recovery, water,
  terrain, and protected-object outcomes. Reliability improvement uses kept
  development and validation sets; the policy qualification run uses a separate
  set and publishes job completion, unfinished panes, safety and property
  contact, terrain, intervention, water, latency, and simulated job time.

### P2 controlled physical field trial acceptance

The product is acceptable for a controlled physical field trial when:

- One trained person can deploy it on a representative job site.
- It works from the ground and needs no attachment to the building.
- It demonstrates 4 hours of runtime under documented normal use, or reports the
  measured gap as a prototype limitation.
- It demonstrates the target weight class, or reports the engineering gap and
  the stability trade.
- It uses purified water from the company vehicle and can clean a limited area
  from the onboard tank.
- It reaches and cleans representative upstairs windows on a test property.
- It completes repeated cleaning passes without mast collapse, hose snag,
  uncontrolled base motion, or a software crash.
- It supports local oversight, emergency stop, pause and resume, manual
  override, and a skipped window.
- It supports remote visibility or intervention for at least one field-trial
  workflow where connectivity allows.
- It navigates, chooses and orders reachable windows, aligns, cleans, reports
  job completion, and handles a low-confidence policy proposal safely inside the
  validated operating domain.
- It documents its limits: maximum reach, maximum wind, maximum slope, supported
  ground materials, tank fill assumptions, and known exclusions.
- It passes the lateral wind and gust simulation checks, including detection,
  refused motion, pause, and retraction or abort, with realistic sensor and
  actuator latency.
- It infers the job site edge with no per-job mapping, refuses a trajectory that
  leaves it, stops safely when the edge or the localization estimate is
  uncertain, and requires local manual transit for a rare crossing.
- It produces the data needed to diagnose failures and judge route economics
  after the trial.

## Out of scope

- Cleaning skyscrapers or high-rise elevations.
- Climbing glass or attaching to the building.
- Working fully unattended with no person available locally or remotely.
- Cleaning interior glass.
- Every possible window geometry: roof windows, conservatory roofs, heavily
  recessed windows, and inaccessible rear gardens are excluded.
- Replacing a cleaning company's quoting, scheduling, payment, payroll, or
  accounting system.
- Platform services: accounts, roles, billing, dashboards, and fleet data
  stores. No platform architecture is defined; this is P2.
- Guaranteed work in heavy wind, freezing conditions, storms, unsafe ground, or
  poor access.

## Risks

| Risk | Why it matters | What reduces it |
| --- | --- | --- |
| Stability | An extended mast creates a large overturning moment on a light base, and a dense street channels wind across the narrow axis | Low centre of gravity, placed water mass, two outriggers, conservative extension limits, measured support load, wind and load interlocks, brush force limit |
| Subscription value | A monthly subscription that only provides connectivity is hard to justify | Remote oversight, proof of the job, support, analytics, updates, maintenance tooling, measurable throughput |
| Cleaning quality | Covering the glass is not the same as cleaning the corners, frames, vents, and stubborn dirt | Adjustable brush pressure, repeat passes, trained patterns, a second pass on one bounded box |
| Access | About half of target jobs have an awkward side passage, gravel, planting, or a blocked rear | Measured envelope, constrained mobility, proximity awareness, mast detachment, a skipped window |
| Autonomy cost | Supervised autonomy may dominate software scope and data | Prove the cost in software first, keep a validated operating domain, never replace autonomy with routine teleoperation |
| Remote operation | Remote control adds safety and connectivity risk | Local safety authority, safe behaviour on network loss, clear control authority |
| Liability | The robot works near glass, property, people, vehicles, water, and electrical fixtures | Operating limits, training, fail-safe design, insurance, and documentation as product work |

## Open questions

- What onboard tank capacity fits less than `10 kg` dry and about `20 kg` wet
  chassis, excluding the mast?
- What tank capacity is useful before its weight and stability cost outweigh
  the access value? A `10 L` candidate gives about 7 to 10 minutes of water at
  `1.0` to `1.5 L/min` before duty cycle.
- What maximum horizontal offset from the wall must the first prototype
  support?
- What brush force cleans glass without risking the glass, the seal, or the
  frame?
- What maximum slope applies while driving, positioning, and cleaning?
- Which ground materials are in scope: paving, concrete, tarmac, compact
  gravel, loose gravel, dry grass, wet grass, kerbs, shallow steps, and uneven
  garden edges?
- Is the onboard tank filled only from the company vehicle's purified supply,
  and what contamination and filtering rules keep it streak-free?
- What sub-system mass budget proves or refuses the sub-`10 kg` dry chassis?
- What is inside the quoted `4.5 kg` mast, and what is its centre of mass and
  its mass at each extension step?
- What is the complete cleaning-head mass with the `350` to `500 g` brush, the
  camera and enclosure, the mount, the cabling, the compliance mechanism, the
  fittings, the local hose, and the retained water?
- Should mast extension be pneumatic or an antenna-style telescopic mast with
  internal cables?
- What mass, packaging, actuation, maintenance, and failure trade-offs come
  with each?
- Should the first version actuate the cleaning head, or is water-fed brush
  pressure with mast motion enough?
- What brush type, bristle stiffness, jet arrangement, flow rate, compliance,
  force sensing, edge behaviour, and repeat-pass strategy are needed for
  acceptable quality?
- What setup time still counts as fast enough for route economics?
- What connectivity does remote oversight need on a residential job site?
- Which remote actions are allowed: view only, approve a target, pause, drive,
  move the mast, deploy the outriggers, recover a fault, or request a local
  check?
- What regulatory, insurance, and job site safety requirements apply before
  paid trials in Ireland?
- What jobs per day or time saving makes `$4,000` plus `$2,500` per month
  compelling?
- Does the prototype reuse the existing CAD dimensions and quotes, or are
  those revalidated against this document?
- What should a field trial capture to support later autonomy and iteration?
- What minimum gate width, continuous path width, path length, corner
  geometry, vertical clearance, cross-slope, and obstacle protrusion cover the
  target Irish and UK segment? The `0.8 m` figure is a hypothesis.
- Can the attached contracted mast pass a representative side passage without
  unacceptable overhang or turning sweep, and which job sites need mast
  detachment?
- Which extension architecture gives the best whole-machine result: a
  lightweight internal cable, a pneumatic system, a manual carbon-fibre mast,
  or a hybrid of manual coarse and powered fine?
- How much mast mass can be removed through lighter sheaves, synthetic line, a
  base-mounted winch, lighter locks and guides, without losing stiffness,
  fatigue life, retraction reliability, or serviceability?
- Within `30` to `45` degrees forward-outward, what outrigger angle and
  extension give enough forward and lateral support without making deployment
  impractical around walls, cars, paths, and garden obstacles? Must mast yaw
  be constrained, or rear and side support added?
- Which estimated-map and reasoning outputs reliably distinguish the drive,
  the gates, the public footpath and road, and the neighbouring property with
  no per-job mapping?
- What confidence, localization source, and buffer enforce the inferred job
  site edge without relying on consumer satellite positioning near houses?

## Resolved questions

- What mean wind, gust speed, gust rise time, turbulence, direction change, and
  sensor uncertainty define Dublin non-winter work? — Full extension to `6 m/s`
  mean and `9 m/s` gust at the machine, reduced reach between `6` and `10 m/s`,
  refusal above `10 m/s`, and a `12/18 m/s` unsafe case. The thresholds are a
  design envelope, not a measured limit, until a prototype is instrumented
  ([hardware ADR 10](hardware/ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it),
  2026-10-31).
- What mast angle applies during mobility? — `75` degrees, inside a working
  elevation band of `30` to `80` above the ground
  ([hardware ADR 07](hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground),
  2026-10-30).
- Does the elevation linkage have to travel to `40` degrees? — Yes, and to `30`,
  which is the angle of a ground-floor sill from the contracted mast. A redesign
  toward `90` degrees is refused because the brush would sit above the pivot and
  an extension would have no wall-normal effect
  ([hardware ADR 07](hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground),
  2026-10-31).
- Does the first product have to cover raised-basement upper floors, whose
  glass tops out at `6.0` to `7.1 m`? A `6.5 m` mast reaches a `5.5 m` head,
  and the taller case needs about `7.2 m`. — No. The target is a `5.5 m` head
  and a `0.75 m` sill, which the `6.5 m` mast covers with about `1 m` of
  margin, and a raised-basement upper storey is excluded per pane by the reach
  check
  ([the reach study](hardware/research/computation/mast-reach-limits/README.md),
  [hardware ADR 07](hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground),
  2026-10-30).
