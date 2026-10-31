# Architecture deep dive: Physical machine

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
7 critical, 6 high, and 1 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# PHYS — architectural gap analysis: physical machine and lifecycle

Repository: `/home/maksym/Work/business/robot_cleaner/.worktrees/docs-cutover-shared` (read-only review).
Scope: structural, actuation, power, water, sensing, environment, manufacturing, service, transport, physical safety, sim-to-real, and the hardware/software contract.

Basis: `docs/prd.md`, `docs/hardware/{architecture,mechanism,stability,ADR}.md`, the two hardware research studies, `docs/simulation/hardware-definition/*`, `docs/development-plan.md` steps 20–22, and the control contracts in `src/robot_cleaner/contracts/control/`.

The recurring pattern: the machine is argued as a **point-mass stability problem plus a simulated kinematic tree**. What is missing is the layer between those two — the structural, tolerance, energy, and lifecycle architecture that decides whether the machine that is stable on paper can be built, powered, kept dry, serviced, and shown to represent the simulated one.

---

### PHYS-1 · No structural load path, allowables, or fatigue basis
Severity: critical

**What the architecture must decide:** the load path from brush contact, wind, and mast self-weight through head → four telescoping stages → trunnion → turntable bearing → chassis frame → outriggers and wheels; the allowables (yield, local buckling, joint slip, fatigue life) of each element; the safety factor on each; and which analysis (hand calculation, FEA, or test) discharges each element.

**What exists today:** point-mass overturning moments in `hardware/stability.md`; a one-dimensional stepped Euler–Bernoulli beam used as a *deflection* reference for simulation (`hardware-definition` ADR 03, `0.1127 m` at `5 N`); the packaging arrangement; and an inherited `40 N·m` minimum / `80 N·m` continuous note that is not assigned to any axis.

**What is missing:** every strength check. Nothing shows a `1.0 mm`-wall `50→26 mm` pultruded tube carrying the base moment (about `78 N·m` at `75°` with the `8 kg` mast case plus the head, before wind); nothing covers the trunnion clevis, the turntable bearing's moment rating, the stage collars and overlaps in bending, the chassis frame's torsional stiffness as the mast-base datum, or the leg-root bending case. There is no compression-plus-bending buckling check on a thin-wall tube, no fatigue case for the cleaning duty (order `10⁵`–`10⁶` cycles at `0.2`–`0.5 Hz` with gust reversal), no safety factor anywhere in the document set, and no owner for the analysis.

**Consequence:** the machine can be "stable" by point-mass arithmetic and still fail at the mast base or a stage collar on the first windy job. The first prototype's credible failure mode is a structural one, not a tip-over, and no element can be released to fabrication.

**Where it should live:** a structural load-path section in `docs/hardware/mechanism.md` (mast, trunnion, base) and `architecture.md` (frame, legs), with the case set in `docs/hardware/ADR.md`; reproducible arithmetic as a `hardware/research/` study, in the same shape as the reach and packaging studies.

**Recommendation:** publish a free-body diagram and one stress/fatigue case per element with explicit factors (for example `2.0` on yield and `3.0` on the alternating fatigue load), then replace the `40/80 N·m` note with axis-assigned moments.

---

### PHYS-2 · Mast deflection and vibration are not reconciled with the brush band, the pose budget, or the wind envelope
Severity: critical

**What the architecture must decide:** how much tip deflection, tip rotation, and vibration the brush can absorb; whether mast bending is compensated by compliance, by measurement, or by commanding the deflection out; whether the mast is stiffness-limited or strength-limited; how much damping is achievable; and what wind/extension envelope those answers permit.

**What exists today:** a reference lateral tip load of `5 N`, a maximum validated lateral load of `10 N`, a maximum head displacement of `0.35 m`, a curvature bound of `0.08 rad/m`, and `ζ = 0.70` (all `hardware-definition/data-models.md`); wind force as `0.209·v²` with `6 m/s = 7.5 N` and `9 m/s = 17 N`; the envelope itself in hardware ADR 10 (`6/9 m/s` at full extension).

**What is missing:** the arithmetic that shows wind plus brush side force plus hose stays inside `10 N`. At `6 m/s` the wind alone uses `75 %` of the validated lateral load, leaving about `2.5 N` for contact and hose. Nothing addresses vibration at all: gust reversal, extension start/stop, outrigger landing, and brush/glass chatter have no amplitude, frequency, or attenuation case, and `ζ = 0.70` is a simulator damping choice, not a measured structure. Above all, `0.35 m` of permitted tip motion against a `0.002`–`0.020 m` brush compression band means the deflection is twenty times the quantity the control loop is trying to hold — and the same `0.35 m` is comparable to the `0.15 m` stability clearance. The three numbers cannot all be design criteria.

**Consequence:** either the wind envelope shrinks, the mast gets much stiffer and heavier, or the machine must close a measured pose loop. That is a machine-level decision that currently exists nowhere, and the "heavy mast case" may be the symptom rather than the cause.

**Where it should live:** a stiffness/vibration subsection of `hardware/mechanism.md` with a hardware ADR entry; parameter provenance in a research study.

**Recommendation:** derive a tip-stiffness specification from the brush band and the pose budget (for example "≤ `10 mm` at `5 N`"), then re-derive the wind envelope and the mast mass cases from it instead of assuming both.

---

### PHYS-3 · Joints, bearings, seals, backlash, and the tolerance stack that sets brush pose are absent
Severity: high

**What the architecture must decide:** joint types (yaw bearing, trunnion, four sliding stages with collars and guides, head swivel, leg pivots), bearing and guide selection, sealing against spray and grit, lubrication and wear life, backlash per joint, and the tolerance chain from chassis datum to brush face.

**What exists today:** axis concepts (ADR 03/04/05); simulation arrival tolerances of `0.01 rad` / `0.01 m`; `0.25 m` (or `0.20 m`) stage overlap with no guide, clearance, or preload specified; "mechanical lock or brake" named as required for extension; a head swivel left as an open question.

**What is missing:** the stack itself. A plausible worst case — turntable runout plus trunnion play plus four stage radial clearances, each multiplied by the lever of everything above it — reaches centimetres at `6.5 m`, which is larger than the brush compression band. The architecture therefore has to choose between a preloaded/zero-backlash mechanism and a measured pose channel, and that choice is not made anywhere. Also missing: seal specification for a mast that lives in spray and telescopes; corrosion and galvanic pairing at carbon–aluminium interfaces; fastener grade and preload; bearing life; and the build alignment procedure that makes the stack reproducible.

**Consequence:** the machine's accuracy claim (`2 mm` compression resolution) and its likely mechanism (sliding fits in wet carbon tubes) are incompatible as written. Discovering this after fabrication means redesigning guides, not tuning software.

**Where it should live:** `hardware/mechanism.md`, with a tolerance-budget table computed like the stability calculation; ADR entries for the swivel and for the preload policy.

**Recommendation:** compute the stack per joint and per stage, publish the resulting tip error, and let it decide between mechanism accuracy and measured pose before the mast architecture is frozen.

---

### PHYS-4 · Outrigger deployment, locking, feet, and the drive hold exist only as a prismatic joint and a boolean
Severity: critical

**What the architecture must decide:** leg drive (actuator versus spring deploy plus over-centre lock), the holding mechanism that keeps a `100+ N` side load with power off, foot pad size/material and the ground pressure and slip case, load-cell placement, range, and calibration, the preload target and how it is confirmed, the response to leg unloading or settlement during a pass, and what physically holds the rear wheels (motor hold versus a mechanical brake).

**What exists today:** two prismatic legs `0..0.30 m`, `0.305 rad` down, `45°` outward, `0.06 m` feet, `300 N` force ceiling, support target `0.285 m`, and a `50 N` per-foot gate; `drive_hold_engaged` as a boolean backed by `500/50` position/velocity hold gains.

**What is missing:** all of the mechanism. Feet: a `0.06 m` pad at roughly `150 N` gives about `50 kPa`, which is fine on paving and sinks into grass, gravel, and wet soil — there is no bearing-area or settlement model even though "ground settlement" is named as a detection case. Load sensing: a `50 N` threshold against a working load of order `100`–`200 N` needs range, hysteresis, and thermal-drift figures that do not exist, and a single load cell per leg is the wrong sensor to gate a `MAST_OPERATION` transition. Drive hold: with no mechanical brake, "validated drive hold" is an unpowered servo holding a `40 kg` machine on a grade. Missing as well: leg-root bending, leg mass, leg retraction clearance inside the chassis shell, and the single-leg-failure response.

**Consequence:** the outriggers carry the entire stability argument. As specified they could pass every simulated stability scenario and still walk, sink, or drop a leg in service — and the safety transition that authorises mast operation rests on one unqualified sensor.

**Where it should live:** `hardware/stability.md` (support legs) with the mechanism moved to `mechanism.md`; an ADR choosing lock-and-hold versus actuator-hold, and mechanical brake plus motor hold for the wheels.

**Recommendation:** decide the lock type and the foot pressure limit, specify dual or plausibility-checked leg sensing, and add a mechanical parking brake to the drive hold.

---

### PHYS-5 · Actuation, power, thermal, and electrical protection form no coherent architecture
Severity: critical

**What the architecture must decide:** motor and gearbox selection from measured duty (continuous versus peak), bus voltage and peak-power strategy, connector family for a wet machine, protection coordination (fuse/breaker ratings and breaking capacity), precharge and regeneration/back-EMF handling, bonding and residual-current protection where water meets electricity, the emergency-stop architecture (channels, category, and how energy is removed from a holding servo and a battery), charging, and the thermal path for every heat source.

**What exists today:** a `24 V` prototype bus, three `25.6 V / 10 Ah` cartridges, a `117.8 W` average load, "fuses per subsystem", a yaw-servo heat path with `10 mm` battery clearance, contactors with a non-hot-swap exchange, and an E-stop as requirement and contract boolean.

**What is missing:** the peak budget. Four drive motors at `35 N·m`, a yaw axis quoted at `40`–`80 N·m`, `200 N` extension, and two `300 N` legs make simultaneous demand kilowatts, not the `500 W` the cartridge implies; the study's `20 A` continuous / `60 A` surge are explicitly placeholders. Lowering a `6.5 m` mast under gravity and driving down a grade both feed energy back into a bus with no stated sink, so over-voltage is unaddressed. There is no precharge, no protection coordination, and no thermal duty cycle for drive motors (skid-steer scrubbing on paving is a continuous heat load) or for the battery in a sealed chassis. There is no charger specification, no rule for charging a wet machine, no E-stop category or channel architecture, and no ingress rating on any connector.

**Consequence:** the four-hour runtime, the cartridge current rating, the wiring gauge, the fuse selection, and the cooling design all derive from an average that no peak case supports, and the electrical safety case for a wet outdoor machine with a `24 V` bus and a metal mast does not exist.

**Where it should live:** the power section of `hardware/architecture.md` needs a dedicated electrical/power document plus ADR entries; peak and continuous figures belong in the packaging study's measurement list.

**Recommendation:** measure duty traces first, then publish a two-column power/thermal budget (continuous and peak) and a protection-coordination table, and pick an E-stop architecture before the harness is designed.

---

### PHYS-6 · The water system is a component list, and the hose silently defines the operating domain
Severity: critical

**What the architecture must decide:** supply pressure and flow control (pump curve versus vehicle pressure versus tank), jet pattern and flow target at the head, filtration and water-quality control, leak detection and wet-zone containment, freeze and purge rules, backflow prevention toward the vehicle's purified tank, run-off management, and — the largest one — hose routing up the mast, hose management on the ground, tether force limits, and whether the robot is tethered for the normal case.

**What exists today:** a `10 L` tank, `1.0`–`1.5 L/min`, a rear-starboard quick-connect, a changeover/check-valve manifold, a strainer, a "flow or low-flow sensing" intention, a wet bay with a drain, tank baffles and `3 %` headspace, hose strain reacted at the rear port, and a `LOW_WATER` fault code. The simulation uses `0.15 N/m` hose drag as a constant.

**What is missing:** pump/valve selection and its control law; measured pressure at the brush (`6.5 m` of lift alone is `0.64 bar`); water-quality instrumentation — there is no conductivity/TDS measurement and no de-ionising resin life model, although "purified water is the baseline" is the entire quality argument; leak detection (a constraint today, not a sensor and a response); freeze protection and a purge procedure (the PRD excludes *working* in freezing weather, not *storing and transporting* through an Irish winter); the backflow standard and approval for connecting to a company's potable tank; run-off volume and destination (customer paving, planters, a neighbour's car); and hose length, wet-hose mass (order `0.1 kg/m` plus water), snag points, and a breakaway coupling. Crucially, the hose is either carried up the mast — adding perhaps `0.5`–`1 kg` of moving mass and invalidating the `5 kg`/`8 kg` mast cases — or trailed, which applies an unmodelled side load and puts a trip hazard across a footpath. Nothing interlocks mobility against "hose still connected".

**Consequence:** for most jobs the product is a tethered machine whose tether is absent from the model, the scenes, the route planner, and the safety case, and whose water-quality claim has no instrument.

**Where it should live:** its own water-systems document under `docs/hardware/`, with the tether represented in the operating domain and in the job specification (which today records only a water-supply *mode*).

**Recommendation:** decide carried-versus-trailed hose and a maximum hose length, add tether geometry and a hose-connected interlock to the operating domain and the job specification, and specify water-quality sensing.

---

### PHYS-7 · Sensing hardware is unspecified, the wind input has no instrument, and mast refit has no recalibration path
Severity: high

**What the architecture must decide:** per-sensor type, placement, rate, latency, range, and accuracy; environmental protection and lens cleaning; mounting and service access; calibration procedure, fixtures, and retention; redundancy for safety inputs; and where the wind measurement the stability gate needs actually comes from.

**What exists today:** four camera roles with purposes; "an inertial unit for tilt and fall detection"; a ranked candidate list for support/actuator load sensing; marker-based head pose as an experiment; a handheld anemometer as a pre-job check and a mast sensor that must justify its tip mass.

**What is missing:** camera resolution, field of view, frame rate, shutter type, lens cleaning against spray and dust, anti-fog, ingress rating, and connector; IMU class, range, bias stability, and mounting — and it is the single input for tilt and fall detection; wheel odometry and slip; the force sensor is still a candidate list while ARM-004 needs a force limit; no time synchronisation across cameras, IMU, and load cells; no sensor self-test or health model. The calibration gap is structural: MOB-013 makes mast detach and refit a **routine field action**, which changes head-camera and elevated-camera extrinsics, yet there is no fiducial set, no refit procedure, and no post-refit accuracy check. And the stability gate consumes a wind speed that no onboard instrument provides, so "measured or forecast wind" is an operator judgement standing in for a safety input.

**Consequence:** the safety case depends on measurements that are either undefined (force) or non-existent (wind), and the workflow the docs require — detach the mast to pass a gate — silently corrupts the pose chain the cleaning pass depends on.

**Where it should live:** the sensing section of `hardware/architecture.md` plus a calibration section in `mechanism.md`; the simulated frames in `hardware-definition` must be the same list.

**Recommendation:** publish a sensor table (rate, latency, accuracy, ingress, calibration interval), decide the wind input explicitly (onboard sensor, or operator reading with a documented derating), and add a mast-refit calibration check to the field procedure.

---

### PHYS-8 · The environmental envelope has no numbers and no validation method
Severity: high

**What the architecture must decide:** ingress rating per zone and connector, operating and storage temperature range, rain/dust/UV exposure rules, EMC and the CE route, transport shock and drop, condensation management, and how each claim is validated.

**What exists today:** "Dublin non-winter weather" as a wind assumption; a "watertight" head camera; a wet bay and dry tray separated by a sealed bulkhead; conformal coating "appropriate to the final servicing strategy"; PRD exclusions for heavy wind, storms, and freezing conditions.

**What is missing:** any ingress target — no IP code appears anywhere in the document set; any temperature range for battery, motors, cameras, or lens behaviour; a rain policy (may it clean in drizzle? what happens to a wet machine left in a van overnight?); dust, cut grass, and hose spray; UV ageing of carbon, polycarbonate, and seals; EMC, where PWM drives sit beside cameras and a cellular modem and CE marking is a legal prerequisite for sale in Ireland; transport shock and drop for a `37 kg` machine in a van; and storage. There is also no validation method for any of them: the P2 field-trial acceptance list contains no ingress, thermal, or EMC line.

**Consequence:** the decisions that follow from an environmental envelope — sealed versus vented, heaters, connector family, coating, drain paths — are all upstream of the packaging that already exists, and the product cannot be legally sold or warrantied without the EMC and ingress basis.

**Where it should live:** an environmental-envelope section and ADR in `docs/hardware/`, with a validation row per claim beside the PRD's P2 field-trial acceptance.

**Recommendation:** set an ingress target per zone (for example IP65 chassis, IP67 head camera, IP68 wet bay) and a temperature range, then add one acceptance line per claim so the envelope is testable.

---

### PHYS-9 · Physical safety has no hazard analysis: glass force, mast collapse, pinch, and wet-electric limits are unnumbered
Severity: critical

**What the architecture must decide:** the hazard list and its risk assessment; the mechanical safety factors; the protective measures (secondary retention, slip clutch, force/torque limit, guarded stow); and the glass, seal, and frame force limit that ARM-004 needs.

**What exists today:** "limit the applied force to protect glass, seal and frame" (ARM-004) with no number; stability margins and interlocks; a self-righting note that the structure must tolerate those loads; liability named as a product risk.

**What is missing:** any hazard analysis. No glass load case — annealed versus toughened, edge impact versus face pressure, seal and frame deformation, what a `4 mm` pane and a PVC frame tolerate, and what the brush's `2`–`20 mm` compression implies. No mast-collapse case: if a cable, lock, or collar fails at full extension, what is the fall path, and what stops `6.5 m` of tube from reaching a person or a car — no secondary retention, arrester, or slip clutch is described. No pinch/crush assessment at the legs, turntable, and head stow. No wet-electrics shock protection or residual-current decision (crossing PHYS-5 and PHYS-6). No safety factors, and no residual-risk statement for the field technician.

**Consequence:** the product's liability position rests on limits nobody has quantified. A force limit invented during the field trial will be either unsafe for glass or too low to clean, and a mast that can fall onto a passer-by without secondary retention is not a shippable residential product.

**Where it should live:** a hardware safety document crossing `hardware/` and `runtime/`, with a numbered hazard log referenced from the PRD's field-trial acceptance.

**Recommendation:** run a hazard workshop into a numbered log, derive the brush force limit from glass and seal data, and add a mechanical secondary-retention case to the mast architecture decision.

---

### PHYS-10 · The ground interface (tyres, suspension, slope) contradicts the scene grades and the slope interlock
Severity: high

**What the architecture must decide:** tyre type, pressure, and friction on wet paving, gravel, and grass; whether any wheel compliance or suspension exists; the maximum drive and cleaning slope and cross-slope; skid-steer scrub torque and tyre wear; and how wheel support and load are sensed.

**What exists today:** pneumatic or semi-pneumatic tyres, `0.55 m` track, `0.42 m` wheelbase, `0.10 m` radius, `35 N·m` per wheel, an assumed friction coefficient of `0.30`, a `2 mm` support tolerance, hold gains as the parking brake; scene grades from near level to `30°`; MOB-007 requiring detection of excessive slope; suspension explicitly out of scope for the simulation.

**What is missing:** the slope envelope as a physical number. With `μ = 0.30` the tractive limit is `atan(0.30) ≈ 17°`, so a `30°` scene grade is neither drivable nor holdable with the assumed tyres, and wet paving or grass is worse. No suspension makes four-wheel contact statically indeterminate on uneven ground: a wheel lifts, load transfers diagonally, and that is exactly the load pattern the outrigger preload and the `50 N` support gate see. There is no tyre pressure or deflection model, no scrub torque or wear estimate, no wheel or axle load sensing (the docs offer "selected wheel or axle supports" without choosing), and the paving-edge or jacking case exists only as a stability bullet.

**Consequence:** the scene set's grades, the slope interlock, the tyre assumption, and the outrigger preload cannot all be true at once, and the machine has no way to know whether it is standing on four wheels or two.

**Where it should live:** the chassis section of `hardware/architecture.md` and the support polygon in `stability.md`; a slope-envelope ADR.

**Recommendation:** measure tyre friction on wet paving, gravel, and grass, derive the slope envelope, and add wheel or axle load sensing (or an explicit four-wheel-contact detection method) to the support check.

---

### PHYS-11 · Manufacturing, cost, service, and end-of-life have no architecture
Severity: high

**What the architecture must decide:** BOM structure and cost roll-up against the `$4,000` target; make-versus-buy per assembly; assembly sequence, alignment fixtures, and end-of-line test; the wear-part list and service intervals; field diagnostics and access; spares and warranty economics; and end-of-life for battery and carbon.

**What exists today:** a `$4,000` hardware target and `$2,500/month` subscription (COM-002), a roughly `$2.5k` chassis quote, a `5 kg` mast quote with unconfirmed scope, three cartridges, four cameras; serviceability intentions in the packaging study (battery drawer, tank extraction, wet-bay drain, frame-mounted handles); "maintenance tracking" in LOG-006; "field repair" as a mast comparison criterion.

**What is missing:** a costed BOM and any make/buy decision — the two existing quotes already approach the whole hardware target before batteries, cameras, compute, water, legs, and assembly. No per-unit end-of-line test or acceptance fixture, so a field failure cannot be separated from a build defect. No assembly sequence or alignment jig, although the pose budget in PHYS-3 depends on build alignment. No supplier qualification or second source for the mast. No wear-part list or interval (brush, tyres, seals, hose, strainers, resin, lens shield, battery), no diagnostics beyond runtime fault codes, no access panels or service procedures, no spares, no warranty or repair economics, and no end-of-life route for cells or composite.

**Consequence:** the cost target is a hypothesis with no arithmetic, and the first prototype will be assembled without a fixture or an EOL test — which is also why no measured parameter can later be trusted as representative. The subscription promises uptime with no maintenance architecture behind it.

**Where it should live:** a manufacturability-and-lifecycle document under `docs/hardware/`, with owner actions in `hardware/todo.md`; the EOL test belongs with the bench plan in PHYS-13.

**Recommendation:** build a costed prototype-quantity BOM and a one-page EOL test, publish the wear-part table with intervals, and revise the `$4,000` target before step 20 rather than after.

---

### PHYS-12 · Transport and handling have no design case and already contradict the mass
Severity: medium

**What the architecture must decide:** the stow configuration (mast detached or contracted and locked, head parked, legs retracted, elevated camera down), lifting points and their rating, one-person versus two-person handling and the ramp/roll method, tie-down points and the van-fit envelope, drop and crash protection, and the mast transport case.

**What exists today:** PHY-004/005/007, a `750 × 400 mm` footprint, "handles attach to the structural frame", a documented travel-envelope requirement (PHY-009), and one-person unload in the prototype acceptance list.

**What is missing:** a handling design. The machine is `37.5 kg` with the retracted `5 kg` mast and `31.8 kg` wet without it — against a "one person unloads, carries or rolls" requirement and against the design's own statement that the wet base is not a routine manual lift until a manual-handling assessment exists. No lift-point rating, no two-person procedure, no ramp, no van-fit drawing, no tie-down load case (typically about `0.8 g` forward for road transport), no drop case for the mast tip or cameras, and no transport lock. The mast — `1.5 m` contracted, `5`–`8 kg`, fragile carbon — has no transport solution at all, although moving it daily is a routine technician action and MOB-013 makes detaching it a field action.

**Consequence:** the handling claim in the acceptance list is contradicted by the mass study, and the most fragile, longest item has no carriage or protection case.

**Where it should live:** the mass and transport section of `hardware/architecture.md` plus an ADR on handling class.

**Recommendation:** define the handling class (two-person lift, roll-on ramp, or detachable modules) and design lift/tie-down points and a mast case to it; if the class changes, change PHY-005 rather than pretending the mass fits.

---

### PHYS-13 · Steps 20–22 have no acceptance and no bench-identification plan, so nothing can claim representativeness
Severity: critical

**What the architecture must decide:** which physical parameters must be measured and on what rig; the calibration procedure and uncertainty for each; how measured values replace simulated ones; what "the simulated machine is representative" means quantitatively; and which measurement gates each of steps 20 (bench), 21 (supervised prototype), and 22 (field trial).

**What exists today:** one row in the build order — "a bench prototype and transfer calibration — a bench measurement"; the packaging study's eight "required measurements before revision 2"; the simulation's own out-of-scope list explicitly excluding system identification and formal sim-to-real; and the development-context line "physical dynamics: not calibrated against hardware; transfer is P2".

**What is missing:** an owning document. No rig design, no parameter list with target accuracy, no procedure, no acceptance, and no mapping from a measurement to a parameter revision — although the simulator requires a versioned parameter set bound to a measurement, nothing says which measurement identifies which field. The eight items are a procurement list, not an identification plan: quantities without fixtures, instrumentation, uncertainty, or pass criteria. Nothing states which of the simulation's parameters actually matter for policy transfer (friction, damping, actuator response, hose drag, brush compliance, mass and centre of mass, latency), so the fidelity argument is unbounded.

**Consequence:** the policy result is a simulation claim, and the only bridge to the physical product is one row of a table. The first prototype cannot be said to represent the simulated machine, and a field failure cannot be attributed to model error rather than design error.

**Where it should live:** a bench-and-transfer document under `docs/hardware/` that owns steps 20–22, with `development-plan.md` rows 20–22 pointing at its acceptance instead of "a bench measurement".

**Recommendation:** publish the parameter table (value, simulated source, rig, instrument, target accuracy, gate), seed it with the eight existing items, and make step 20 close on that table.

---

### PHYS-14 · The hardware/software contract cannot express the machine, and has no abstraction for a second prototype
Severity: high

**What the architecture must decide:** the sensor and actuator contract's units, frames, ranges, rates, and calibration revision; which physical quantities cross the boundary; where authority over range limits sits; the bus/protocol and time base; the hardware fault taxonomy; and the abstraction boundary that lets a second prototype (different mast, different support count, different sensors) reuse the runtime unchanged.

**What exists today:** `ActuatorId` and `SensorId` enumerations, and `p0_robot.urdf` names as "the mapping to later hardware" (hardware-definition ADR 01); `SafetyInputs` with eight booleans and two foot loads plus `observed_at_s`; commands with ranges written into the contract; `SimulationFaultCode` as the only fault set.

**What is missing:** the safety input cannot represent what the hardware documents require — no wind, no tilt or fall state, no mast pose, no brush force, no water level, no battery state, no wheel or axle load, no drive-brake state — so the boundary is thinner than the safety case (PHYS-4, PHYS-7, PHYS-10). There is no water or battery state anywhere in the contracts, although PWR-003/004 and CLN-007 promise both. Command ranges are copies of one mechanism revision and are wider than the described machine (yaw `±3.14` versus `±1.57 rad`, extension to `6 m` versus `5 m`, elevation to `1.57` versus `1.04 rad`), so the contract cannot be the authority and the adapter must be. Nothing carries units or frames per channel, no calibration revision travels with a sensor value, there is no rate/latency declaration, no time base or synchronisation, no physical fault taxonomy below `FORCE_SPIKE`/`ACTUATOR_LIMIT`, and no bus or protocol choice. The abstraction is "one URDF plus stable names", which does not survive a second prototype with a different support arrangement.

**Consequence:** a wire from the real machine cannot be plugged into this contract without inventing fields, and the safety layer would be enforcing a subset of the physical safety functions while believing it is complete.

**Where it should live:** the control contracts in `src/robot_cleaner/contracts/control/`, with the hardware side stated in `docs/hardware/` and the boundary rules in `docs/runtime/architecture.md`; an ADR on the hardware abstraction and on range authority.

**Recommendation:** define a versioned hardware-description contract (channels, units, frames, ranges, rates, calibration revision) separate from the URDF, populate the safety input from the physical safety functions, and move range authority to the described hardware rather than the command schema.

---

## Ordering note

PHYS-1, PHYS-2, and PHYS-4 are the blocking trio for step 20: nothing can be fabricated or instrumented until the load path, the tip-stiffness specification, and the support/brake mechanism are decided, and PHYS-13's parameter table is what makes the bench prototype meaningful. PHYS-5, PHYS-6, and PHYS-9 decide whether the machine is a product at all — the peak-power and tether answers change the operating domain, and the hazard log is a legal prerequisite rather than documentation polish. PHYS-14 should be settled before the first wire, because every later sensor choice is cheaper than re-cutting the contract.
