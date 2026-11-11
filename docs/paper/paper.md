<!--
Drafting copy of the preliminary IEEE-style paper. The manuscript is written in
Markdown first and converted to IEEEtran LaTeX later. The HTML comments hold
the exhaustive source notes mined from `docs/`; they are raw material and
instructions, not prose. Keep every number in sync with its owning document.

Status: preliminary system paper, 2026-11-07. No end-to-end policy
qualification result exists and no physical result exists. This file is exempt
from the 800-line documentation cap because it is a drafting copy whose
comments carry the source notes; see
`scripts/development/checks/docs/check_docs_structure.py`.
-->

# WindowCleaner: A Ground Robot for Supervised Water-Fed Window Cleaning

## A Preliminary System Design and Simulation Evaluation Protocol

**Author:** Maksym Riabov

**Affiliation:** National College of Ireland, Dublin, Ireland

**Correspondence:** <maksymriabov2004@gmail.com>

**Status:** Drafting copy, 2026-11-07

---

<!-- Front matter, claim boundary, and title material -->

<!--
### What the paper can honestly be

- A system paper: the machine, the policy architecture, the runtime authority, the simulation stack, and the evaluation protocol.
- A protocol paper: how a job-completion rate is frozen, counted, reported, and kept from being improved after the fact.
- A preliminary measurement paper: component and simulator measurements that exist today.
- A negative-results paper: the failures that currently block end-to-end qualification.

### What it cannot be yet

- Not an end-to-end results paper. No policy qualification run exists ([development context](../development-context.md#where-the-work-stands)).
- Not a model-backed policy paper. No model-backed origin has been measured ([policy architecture](../policy/architecture.md#context)).
- Not a physical-robot paper. The assembled machine does not exist; hardware is P2 ([hardware](../hardware/README.md#what-this-is)).
- Not a sim-to-real paper. Physical dynamics are simulator parameters, not calibrated against hardware ([development context](../development-context.md#what-is-assumed-not-verified)).
- Not a cleaning-quality paper. P0 validates the decision and execution contract in simulation, not real dirt removal or streak-free glass ([CLN-008](../prd.md#cleaning)).
- Not a scene-representativeness paper. The Dublin and Tralee typology is background, never an acceptance criterion ([scene reference](../simulation/scene/reference/README.md)).
- Not an "accepted mechanism" paper. No acceptance has ever happened for real ([development context](../development-context.md#no-acceptance-has-happened)).

### Phrases to use carefully

- Use "preliminary", "component-level", "system design", "evaluation protocol", "simulated", "design target", "assumed until measured".
- Use "target" for 30 %, 60 %, and 90 %; never "achieved".
- Use "the paper reports a protocol and preliminary measurements", not "the paper demonstrates a 90 % system".
- Use "supervised autonomy" only with the PRD definition: passive monitoring is allowed, but any post-start target choice, motion command, alignment or completion confirmation, exception approval, manual fallback, or intervention that changes the outcome makes the attempt non-autonomous ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Use "water-fed pole", "brush", "rinse", "pane", "window face", "cleaning pass", "job specification", "job completion" as the glossary defines them ([glossary](../glossary.md)).
- Avoid "fully autonomous", "unattended", "general-purpose", "first", "novel", "state of the art", "human-level", and "physical validation" unless a source in this repository supports the exact claim.

### Author and affiliation (from the earlier manuscript)

- Maksym Riabov.
- National College of Ireland, Dublin, Ireland.
- `maksymriabov2004@gmail.com`.
- The earlier `.tex` also identifies the paper as an IEEE conference paper with `\documentclass[conference]{IEEEtran}` ([old manuscript](window-cleaner-paper.tex)).

### Title candidates

- WindowCleaner: A Ground Robot for Supervised Water-Fed Window Cleaning.
- Supervised Autonomous Window Cleaning with a Long-Reach Ground Robot: System Design and a Simulation Evaluation Protocol.
- From Water-Fed Pole to Ground Robot: Architecture and Evaluation Protocol for Supervised Window Cleaning.
- WindowCleaner: System Design and Preliminary Measurements for Supervised Autonomous Window Cleaning.
- A Ground Robot for Water-Fed Exterior Window Cleaning: System, Simulator, and Qualification Protocol.
- Long-Reach Contact Cleaning on Residential Frontages: A Preliminary System and Evaluation Design.

### Abstract ingredients

- Exterior window cleaning of two-storey houses is repetitive, fatigue-heavy work that does not scale with staff ([problem](../prd.md#the-problem)).
- Water-fed pole work is the commercial baseline: brush, purified water, hose, and a person holding the pole from the ground ([problem](../prd.md#the-problem)).
- Existing glass-facade automation mostly climbs, attaches to the building, or uses a gondola; those assumptions fit high-rise, not ordinary residential frontages ([related work](#ii-related-work)).
- We propose a ground robot that never attaches to the building: a four-wheeled chassis, a 6.5 m telescopic mast, a brush head, two front outriggers, four cameras, and a water system ([machine](#iii-problem-and-system-overview)).
- The policy is a closed loop with a slow target decision, a fast execution decision, and fixed-rule layers for safety, work-face feasibility, cleaning motion, and coverage accounting ([policy](#iv-policy-architecture)).
- The runtime, not the policy, owns actuator authority; every command is checked for operator, workflow state, physical mode, freshness, sequence, stability, and preconditions ([runtime](#v-runtime-and-safety-authority)).
- A model-backed proposal is an input, never an authorization ([policy architecture](../policy/architecture.md#where-authority-sits)).
- The simulator is MuJoCo on CPU, behind simulator-neutral contracts, with a generated residential scene and a versioned URDF robot ([simulation](#vi-simulation-stack)).
- The evaluation protocol freezes a suite, counts one attempt per eligible manifest, keeps every failure, reports every quota, and uses one run ([evaluation](#vii-evaluation-protocol)).
- The paper reports preliminary component measurements: simulator cost, planning cost, mast kinematics, brush-pose channel, and mechanism failures.
- It reports no end-to-end policy qualification result and no physical result.

### Keyword candidates

- field robotics; service robotics; window cleaning; water-fed pole; long-reach manipulation; contact cleaning; embodied AI; vision-language-action models; simulation; evaluation protocol; reproducibility.

### One-sentence pitches

- "We design a ground robot and a simulated qualification protocol for supervised water-fed exterior window cleaning, and report preliminary component measurements rather than an end-to-end result."
- "The paper argues that residential window cleaning is better served by a deterministic long-reach contact executor under a model-backed decision layer than by an end-to-end vision-language-action controller."
- "The main contribution is not a success rate but a measurement apparatus that makes a future success rate hard to fake."
-->

## Abstract

Robotics is advancing rapidly, yet its applicability in the trades remains
limited. Drone-based approaches are becoming widespread, but their use for
domestic window cleaning, as in Ireland and the UK, remains constrained by the
environment: narrow spaces and trees leave little room to fly. We propose a
robotic system that executes a real-world home service task, window cleaning,
under human supervision. We evaluate the system in simulation, on terrain that
reproduces realistic deployment constraints. We achieve robust motion planning
by combining 2D and 3D environment reconstruction, and we build a policy that
navigates around the job site without being stopped by complex terrain and
cleans windows autonomously.

**Keywords:** field robotics; service robotics; window cleaning; water-fed
pole; long-reach manipulation; contact cleaning; embodied AI;
vision-language-action models; simulation; evaluation protocol; reproducibility

## I. Introduction

Autonomous driving has covered 10 billion miles in Tesla cars, and ground and
aerial delivery drones operate in cities around the world. Trades such as
construction and home services, however, attract less attention than
general-purpose assistants, even though several companies already offer
commercial products in these areas.

Window cleaning matters commercially because a window cleaner's efficiency
determines the business's margin. In Irish and UK settings a window cleaner can
complete only 6 to 10 jobs a day, and in US and Australian settings only 2 to 3
houses, because of the time a single house takes to clean. Speeding up the
process would therefore increase margins.

We are introducing a design of a robot and a robotic policy proven in simulation
capable of executing the challenging task - it is challenging due to cost
constraints, rough terrain, wind, surrounding equipment such as cars, soft
surface such as mud or grass, and visibility constraints.

Our main research question is: how to design a robot and a policy for it that
would be capable of executing at least a half of the job without human
assistance?

Two secondary questions follow:

- How should the policy command an elongated mast, given beam deflection and the
  complexity of technique requiring so many steps of cleaning a single window
  correctly?
- How to keep the robot stable when it frequently operates on grass and other
  uneven surfaces?

The work has five objectives:

- Design such a embodiment that would be suitable for window cleaning as well as
  being operable by modern machine learning policies,
- Design such a policy that would be capable of operating it despite the
  complexities of real-world environments as outlined in [environment] and being
  capable of successfully and safely execute it.

Our study has two limitations:

- We do not construct the robot or prove it in the real world. We do, however,
  address sim-to-real constraints [citation required] as environmental
  adjustments, as described by [source required].
- Some mechanical components are simplified so that we can focus on the policy;
  in practice, however, all realistic requirements of operating a robot are met.

The paper is organised as follows:

- Section [Related work] reviews related work.
- Section [Environment description] outlines the specific environment the domain
  requires. It also states our assumptions when modelling the environment.
- Section [Hardware design] describes the modelling of the robot and the unique
  constraints introduced by the reachability requirements. We describe all
  actuators and sensors, and why they are placed where they are.
- Section [Policy] outlines how the robot is commanded and navigates the
  environment. We describe environmental reconstruction and guardrails, and when
  a rule-based policy is preferable to an ML-based one.
- Section [Evaluation] outlines how the system is evaluated.
- Section [Results] presents our results and the level of automation reached.
- Section [Future work] discusses how the design and its control policy could be
  improved.

## Related work

<!--
### The labour problem

- A window cleaner carries a water-fed pole, manages a hose, moves around the job site, reaches awkward upper panes, and holds brush pressure from the ground ([problem](../prd.md#the-problem)).
- The work still costs fatigue, route throughput, and training time ([problem](../prd.md#the-problem)).
- Most of the job follows one pattern: reach the pane, set the brush, scrub, rinse, move on, and log what was done ([problem](../prd.md#the-problem)).
- A cleaning company buys capacity, consistency, uptime, and proof of the job, not a robot as such ([parties](../prd.md#the-parties)).
- The field technician needs fast deployment, simple controls, clear workflow state, and reliable manual override ([parties](../prd.md#the-parties)).
- The remote supervisor needs status, intervention controls, fault history, and confidence that a remote action cannot cause unsafe motion ([parties](../prd.md#the-parties)).
- The property owner needs safe, non-damaging, quiet work and proof that it happened ([parties](../prd.md#the-parties)).

### Why this task is hard

- The mast is a long lever: stability, wind, and contact force all scale with reach ([stability](../hardware/stability.md#baseline-stability)).
- Wind in a dense street is lateral to the narrow axis, and force scales with the square of speed ([wind](../hardware/stability.md#wind-and-gust)).
- The brush must stay on glass across a 50° pitch range; a flat face would be parallel at one angle only ([head](../hardware/mechanism.md#cleaning-head)).
- The mast bends more than the contact window can absorb, so joint feedback alone cannot place the brush ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- The work surface is glass, frame, seal, reveals, lintels, sills, and projections; touching the wrong one is a property failure ([PRD](../prd.md#acceptance)).
- Residential access is narrow, uneven, and obstructed; about half of target jobs have an awkward side passage, gravel, planting, or a blocked rear ([risks](../prd.md#risks)).
- Water is a consumable with mass; the vehicle hose is primary and the onboard tank is an access reserve ([water](../hardware/architecture.md#water-system)).

### Why not simply use a general VLA

- Vision-language-action models transfer web knowledge to robotic control ([RT-2](https://arxiv.org/abs/2307.15818), [OpenVLA](https://arxiv.org/abs/2406.09246)).
- Open X-Embodiment aggregates robot learning datasets ([OXE](https://arxiv.org/abs/2310.08864)).
- π0.5 generalises across homes and performs long-horizon dexterous cleaning ([π0.5](https://arxiv.org/abs/2504.16054)).
- But the policy architecture here separates the part that must be exact and repeatable from the part that benefits from learned judgement ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- The mounted cleaning executor owns alignment, contact, motion across the pane, water, interruption, and retraction; a model-backed proposal may not stream that motion ([cleaning ADR 01](../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)).
- The safety envelope, the workable-window-face decision, the sweep, and the coverage accounting are fixed rules ([policy architecture](../policy/architecture.md#fixed-rule-layers)).
- The two required model-backed roles are only the target decision and the execution; the other perception responsibilities are supporting levers ([perception](../policy/perception.md#what-each-responsibility-must-report)).
- A model-backed answer that only endorses a fixed answer owns nothing ([perception](../policy/perception.md#the-rule-every-estimator-follows)).

### Why simulation first

- The software-only iteration proves the same job in simulation before hardware is funded ([MVP](../prd.md#mvp)).
- The simulator allows faster ML iteration and a higher volume of data than a physical prototype ([build order](../development-plan.md#the-build-order)).
- The policy qualification suite is a frozen simulated suite, run once ([policy qualification](../evaluation/features/policy-qualification/README.md)).
- A simulated rate is not a claim about physical operation ([README](../../README.md)).

### Contribution candidates

1. A product-grounded operating domain and machine concept for ground-based water-fed residential window cleaning.
2. A policy architecture that composes a slow target decision, a fast execution decision, and deterministic contact execution, rather than one end-to-end controller.
3. A runtime authority layer that makes every operator, including the policy, pass the same safety and stability gate.
4. A simulation stack built on MuJoCo with simulator-neutral contracts, a generated residential scene, and a versioned URDF robot.
5. A frozen-suite evaluation protocol that counts every eligible attempt, reports every quota, and cannot be improved after the result.
6. Preliminary component measurements and a documented list of what still blocks end-to-end qualification.
-->

## II. Related Work

<!--
### Glass-facade and window-cleaning robots

- Fraunhofer IFF built a family of facade-cleaning robots, including SIRIUSc for a high-rise in Munich and a system for the Leipzig Trade Fair glass hall; motion systems included walking, wheeled, and balloon-based concepts ([Elkmann et al., IROS 2002](https://ieeexplore.ieee.org/document/1041481)).
- Sky Cleaner 3 is a pneumatic climbing robot for glass-curtain-wall cleaning, developed for the curved Shanghai Science and Technology Museum facade; it carries suction, brush, and pneumatic axes on the glass ([Zhang et al., IEEE RAM 2006](https://ieeexplore.ieee.org/document/1598051)).
- Adhesion-aware facade robots address vacuum-suction reliability and attachment safety ([Muthugala et al., IROS 2019](https://doi.org/10.1109/IROS40897.2019.8967978)).
- SkyBot proposes an autonomous window-cleaning drone for high-rise glass ([Al Hulaibi et al., ICECCE 2023](https://doi.org/10.1109/ICECCE61019.2023.10442126)).
- Positioning for this paper: those systems assume a high-rise facade, a gondola, a crane, a rail, or attachment to the building; this paper assumes an ordinary two-storey house, a ground stance, and no attachment ([operating domain](../prd.md#operating-domain)).
- The ground robot still uses the trade's own water-fed brush and rinse, which makes the cleaning end effector a known quantity rather than a new one ([water-fed head](../hardware/mechanism.md#cleaning-head)).

### Vision-language-action and embodied AI

- SayCan grounds language in robotic affordances by combining a language model with learned skills ([Ahn et al., 2022](https://arxiv.org/abs/2204.01691)).
- RT-2 transfers web knowledge to robotic control through a vision-language-action model ([Brohan et al., 2023](https://arxiv.org/abs/2307.15818)).
- Open X-Embodiment pools robot learning datasets and trains RT-X models ([Open X-Embodiment, 2023](https://arxiv.org/abs/2310.08864)).
- OpenVLA is an open-source vision-language-action model ([Kim et al., 2024](https://arxiv.org/abs/2406.09246)).
- Gemini Robotics brings a multimodal model into the physical world ([Gemini Robotics Team, 2025](https://arxiv.org/abs/2503.20020)).
- π0.5 combines heterogeneous co-training, semantic subtask prediction, and low-level actions for open-world generalization ([Black et al., CoRL 2025](https://arxiv.org/abs/2504.16054)).
- Real-time chunking executes the next action chunk while the current one runs, which turns inference latency into a scheduling problem rather than a pause ([Black, Galliker, Levine, NeurIPS 2025](https://arxiv.org/abs/2506.07339)).
- Positioning for this paper: the architecture borrows the slow/fast and action-chunk framing, but does not put a VLA in the contact loop ([fast responsibility](../policy/architecture.md#fast-responsibility)).
- The reference shape is a 50-step chunk at about 1 s, or a 400–700 ms cloud call inside a one-second chunk; a 1.4–2.5 Hz decision rate is the wrong reading of that latency ([fast responsibility](../policy/architecture.md#fast-responsibility)).

### Simulation and benchmarks

- MuJoCo is a physics engine for model-based control with contact dynamics computed by a velocity-stepping approach ([Todorov, Erez, Tassa, IROS 2012](https://doi.org/10.1109/IROS.2012.6386109)).
- Orbit is a unified simulation framework for interactive robot learning ([Mittal et al., 2023](https://arxiv.org/abs/2301.04195)).
- BEHAVIOR-1K is a human-centered embodied AI benchmark with 1,000 everyday activities and realistic simulation ([Li et al., 2024](https://arxiv.org/abs/2403.09227)).
- Genesis was the earlier GPU-batched backend in this repository; it was frozen and removed after the MuJoCo benchmark ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- The Genesis project describes a generative physics engine for robotics ([Genesis project, 2024](https://genesis-embodied-ai.github.io/)).
- Positioning for this paper: the workload is a few large, heterogeneous scenes with one articulated robot, not thousands of small GPU-batched environments ([simulation context](../simulation/architecture.md#context)).

### Mapping, detection, and reconstruction

- ORB-SLAM3 is a visual, visual-inertial, and multi-map SLAM library ([Campos et al., IEEE T-RO 2021](https://arxiv.org/abs/2007.11898)).
- NeRF represents scenes as neural radiance fields ([Mildenhall et al., ECCV 2020](https://arxiv.org/abs/2003.08934)).
- 3D Gaussian Splatting enables real-time radiance-field rendering ([Kerbl et al., ACM TOG 2023](https://arxiv.org/abs/2308.04079)).
- YOLO-World is a real-time open-vocabulary object detector ([Cheng et al., CVPR 2024](https://arxiv.org/abs/2401.17270)).
- TOPGN detects transparent obstacles from LiDAR intensity for robot navigation ([Weerakoon et al., 2024](https://arxiv.org/abs/2408.05608)).
- Positioning for this paper: these are candidate supporting levers, not measured capabilities here; no model-backed origin answers any perception responsibility today ([perception](../policy/perception.md)).

### What not to cite as current fact

- Do not cite Genesis as the current simulator; MuJoCo replaced it ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- Do not cite the old paper's "10 billion miles" or "10 billion hours of video vs 120k frames" claims; they are not sourced in this repository.
- Do not cite the old paper's "5x torque increase" wind claim; the current wind analysis is the `F = 0.5 · rho · Cd · A · v²` calculation and the 6/9/10 m/s envelope ([wind](../hardware/stability.md#wind-and-gust)).
-->

## III. Problem and System Overview

### A. Product, parties, and operating domain

<!--
### Product definition

- An on-ground window-cleaning robot, sold to a cleaning company, that works inside a validated operating domain under human supervision ([product](../prd.md#the-product)).
- It drives around the job site, finds and orders reachable windows, positions itself, extends a mast, cleans panes with a water-fed brush and rinse, and keeps a job record ([product](../prd.md#the-product)).
- Supervision means the field technician and remote supervisor can see, pause, intervene, approve a classified exception, and recover ([product](../prd.md#the-product)).
- Supervision does not mean routine driving, target selection, alignment confirmation, exception approval, or per-pane confirmation ([product](../prd.md#the-product)).
- The subscription is part of the product: fleet oversight, proof of the job, support, updates, and analytics ([product](../prd.md#the-product)).
- Price hypothesis: about `$4,000` hardware and about `$2,500` per month subscription ([COM-002](../prd.md#records-and-company-software)).
- These are business hypotheses, not measured economics ([development context](../development-context.md#what-is-assumed-not-verified)).

### Operating domain

- Ireland; two-storey detached, semi-detached, and terraced houses, and low-rise commercial glass ([domain](../prd.md#operating-domain)).
- Top of the upper glass up to about `5.5 m`; an ordinary two-storey head is about `4.5 m`, and a period two-storey reaches `5.2` to `5.5 m` ([domain](../prd.md#operating-domain)).
- Lowest counted glass about `0.75 m`, the sill of a ground-floor window with a raised entrance; a garden-level window at about `0.45 m` is out of scope ([domain](../prd.md#operating-domain)).
- The lowest `0.25 m` of a pane is best-effort: rinse water running down the glass cleans it, so a pose that cannot reach it still completes the pane ([domain](../prd.md#operating-domain), [CLN-009](../prd.md#cleaning)).
- Cleaning distance from the chassis front to the wall is about `0.6 m` to `2.5 m`; a ground-floor pane is worked with the mast contracted, so the robot stands about `0.8 m` from the wall ([domain](../prd.md#operating-domain)).
- Exterior access through side access of about `0.8 m` clear width is a provisional case ([domain](../prd.md#operating-domain)).
- Surfaces: paving, concrete, tarmac, compact gravel, grass edges, kerbs, and driveway thresholds; slopes and irregular ground occur ([domain](../prd.md#operating-domain)).
- Wind: a dense street channels wind along the elevation, across the machine's narrow axis ([domain](../prd.md#operating-domain)).
- Water: vehicle-mounted purified supply primary, onboard tank as access reserve ([domain](../prd.md#operating-domain)).
- Out of scope: skyscrapers, high-rise elevations, climbing glass, attaching to the building, fully unattended work, interior glass, roof windows, conservatory roofs, heavily recessed windows, and inaccessible rear gardens ([out of scope](../prd.md#out-of-scope)).

### Job tiers

- `EASY`: front-only, three or four target windows, no rear targets, no route-blocking complication, level or gently sloped ground ([tiers](../prd.md#requirements)).
- `STANDARD`: five to twelve target windows across front and rear, typically eight to twelve, a backyard, and up to three complications ([tiers](../prd.md#requirements)).
- Mixed: the whole mixed policy qualification dataset ([tiers](../prd.md#requirements)).
- The job tier and its complications are derived from the job specification before any result is seen, never chosen by a model-backed prediction or a policy ([tiers](../prd.md#requirements)).

### Product objectives

- Reach ready-to-clean from arrival without a long setup.
- Be carried in the company vehicle between job sites.
- Work from the ground, never attached to the building.
- Run for about 4 hours on a charge.
- Use the vehicle's purified water, and the onboard tank where the hose cannot reach.
- Drive only with the mast in its validated travel pose and the outriggers retracted.
- Require both outriggers deployed and carrying their load before mast operation.
- Let the field technician supervise, intervene, and take manual control.
- Let the remote supervisor see and intervene where connectivity allows.
- Stay inside the inferred job site edge: never onto the public road, a footpath, or a neighbouring property.
- Complete a representative autonomous job, from arrival to recorded job completion.
- Clean selected exterior windows with a repeatable brush and rinse pass.
- Log completed windows, skipped windows, faults, runtime, and estimated water and battery use ([MVP](../prd.md#what-the-mvp-must-do)).

### Risks to mention in the paper

- Stability: an extended mast creates a large overturning moment on a light base; a dense street channels wind across the narrow axis ([risks](../prd.md#risks)).
- Subscription value: connectivity alone is hard to justify ([risks](../prd.md#risks)).
- Cleaning quality: covering the glass is not the same as cleaning corners, frames, vents, and stubborn dirt ([risks](../prd.md#risks)).
- Access: about half of target jobs have an awkward side passage, gravel, planting, or a blocked rear ([risks](../prd.md#risks)).
- Autonomy cost: supervised autonomy may dominate software scope and data ([risks](../prd.md#risks)).
- Remote operation: safety and connectivity risk ([risks](../prd.md#risks)).
- Liability: glass, property, people, vehicles, water, and electrical fixtures ([risks](../prd.md#risks)).
-->

### B. Machine design

<!--
### Chassis

- Four-wheeled ground platform, target footprint `750 mm` by `400 mm`, target clearance `60 mm` ([machine](../hardware/architecture.md#the-machine)).
- Wheels, not tracks: cheaper, simpler to source and maintain, more efficient on paving and tarmac, easier to clean after a wet job, fit a company vehicle ([chassis](../hardware/architecture.md#chassis)).
- The trade: weaker on mud, deep gravel, wet grass, and uneven garden ground; easier to wedge between paving edges, loose stones, and lawn borders ([chassis](../hardware/architecture.md#chassis)).
- Rubber pneumatic or semi-pneumatic tyres, not small hard wheels ([chassis](../hardware/architecture.md#chassis)).
- The machine runs slowly: it is a positioning platform, not a transit vehicle ([chassis](../hardware/architecture.md#chassis)).
- Heavy parts sit low and central: battery, water tank, pump, and actuator base ([chassis](../hardware/architecture.md#chassis)).
- The footprint is a packaging argument, not a measured optimum ([chassis](../hardware/architecture.md#chassis)).
- At `400 mm` chassis width, a straight `800 mm` corridor leaves about `200 mm` nominal per side; gate hinges, downpipes, wall irregularity, wheel tracking error, guards, folded legs, and bodywork intrude ([narrow passage](../hardware/architecture.md#narrow-passage-mobility)).
- The attached-mast case adds four rules: travel contracted and held at the validated pose; yaw, elevation, and extension inhibited while moving; brush, camera package, mast overhang, cables, and hose count in the swept envelope; entry and exit straight and slow ([narrow passage](../hardware/architecture.md#narrow-passage-mobility)).
- Where the attached sweep cannot pass, the mast detaches, the base drives through, and the mast is carried and refitted by hand ([narrow passage](../hardware/architecture.md#narrow-passage-mobility)).

### Mast

- Three degrees of freedom: yaw, elevation, extension ([mast](../hardware/mechanism.md#the-mast)).
- Yaw: powered horizontal base under the turntable; selects a window from a fixed base position ([yaw](../hardware/mechanism.md#yaw)).
- Elevation: nut-and-bolt lead-screw linear actuator between two swivels; raises and lowers by rotating the mast, not extending it ([elevation](../hardware/mechanism.md#elevation)).
- Extension: telescopic carbon-fibre mast; contracts for transport and driving, extends for upper-storey work ([extension](../hardware/mechanism.md#extension)).
- Maximum extension and reach: about `6.5 m` ([extension](../hardware/mechanism.md#extension)).
- Contracted length for driving and transport: about `1.5` to `2 m` ([extension](../hardware/mechanism.md#extension)).
- The `6.5 m` is the whole mast: about `1.5 m` contracted plus `5 m` of stroke ([extension](../hardware/mechanism.md#extension)).
- At `75°`, the brush is about `6.5 m` above the ground, which reaches the `5.5 m` head of a period two-storey ([extension](../hardware/mechanism.md#extension)).
- Full stroke is available only from about `46°`; below that, forward stability limits the stroke, down to about `4.2 m` at the bottom of the working elevation band ([extension](../hardware/mechanism.md#extension)).
- Mass cases: `1.5 kg` unpowered carbon reference; `4.5 kg` mechanical internal-cable design case ([extension](../hardware/mechanism.md#extension)).
- The `4.5 kg` is a specification, not a weighed assembly ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- The mast is detachable for transport, maintenance, and recovery ([extension](../hardware/mechanism.md#extension)).
- Working elevation band: `30°` to `80°` above the ground; `75°` is the mobility pose ([elevation](../hardware/mechanism.md#elevation)).
- The top is `acos((0.6 + 0.525) / 6.5) = 80.0°`; the bottom is the linkage floor at `30°` ([reach study](../hardware/research/computation/mast-reach-limits/README.md#the-two-ends-of-the-working-elevation-band)).
- A contracted mast reaches the sill at `asin(0.51 / 1.5) = 20°`, but the linkage stops at `30°`; the last ten degrees need a longer elevation stroke and a stronger linkage ([reach study](../hardware/research/computation/mast-reach-limits/README.md#the-two-ends-of-the-working-elevation-band)).
- At `30°`, the robot stands about `0.8 m` from the wall and the brush reaches about `1.0 m`; the `0.25 m` below that is the best-effort strip ([reach study](../hardware/research/computation/mast-reach-limits/README.md#the-two-ends-of-the-working-elevation-band)).
- The elevation drive ceiling is `100 N·m` ([elevation](../hardware/mechanism.md#elevation)).
- Gravity moment alone reached `58 N·m` at `0.82 rad` in the measured run and saturates the servo before full extension ([elevation](../hardware/mechanism.md#elevation)).
- At a `10 m/s` lateral wind on a full mast, the elevation joint sees about `68 N·m` against the `100 N·m` P0 allowance ([elevation](../hardware/mechanism.md#elevation)).
- The elevation stop at each end of the working band is a rated structural part, not the thread ([elevation](../hardware/mechanism.md#elevation)).
- The trunnion stands `0.139 m` from the yaw axis, so a yaw carries the elevation pivot around a circle ([yaw](../hardware/mechanism.md#yaw)).
- A fixed-pivot description misses the measured brush by `21.7 mm` at `0.18 rad`, `26.4 mm` at `0.22 rad`, and `59.4 mm` at `0.5 rad` ([yaw](../hardware/mechanism.md#yaw)).
- Turning the pivot first leaves `4.9 mm`, `5.6 mm`, and `10.6 mm` at those yaws ([mast kinematics ADR 12](../simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret)).
- The error matters because the cleaning stiles sit at yaw `0.18` to `0.22 rad`, against a credit margin of `20 mm` ([mast kinematics ADR 12](../simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret)).
- Yaw first-pass sizing references: `40 N·m` minimum torque, `80 N·m` continuous upward load torque, `0.65 RPM`; these are references, not requirements ([yaw](../hardware/mechanism.md#yaw)).
- The lead screw is self-locking below its friction angle, so it holds the mast on power loss without a brake ([elevation](../hardware/mechanism.md#elevation)).

### Cleaning head and brush

- Baseline: brush, rinse jets, hose-fed purified water, passive compliance, and an optional contact sensor or force estimate ([head](../hardware/mechanism.md#cleaning-head)).
- No squeegee and no pad unless testing shows the water-fed brush cannot meet the cleaning-quality target ([head](../hardware/mechanism.md#cleaning-head)).
- Compliance is not optional: the robot will not know the front elevation perfectly, so a compliant mount reduces the risk of striking glass or frame and keeps contact through small base and mast error ([head](../hardware/mechanism.md#cleaning-head)).
- The brush has to stay on glass across the working elevation band, `73°` of pitch; at `30°` above the ground the head is `60°` off the glass, and at `80°` it is `10°` ([head](../hardware/mechanism.md#cleaning-head)).
- The tips lie on a quarter-cylinder bed of radius `0.127 m`, with tufts on the curved face, so the tangent point moves around the arc as the mast pitches ([head](../hardware/mechanism.md#cleaning-head)).
- The two end faces also carry tufts, which cover the pane edge ([head](../hardware/mechanism.md#cleaning-head)).
- Head mass: brush `350 g` expected, `500 g` conservative first-pass design; compliance hardware, fittings, sensors, local hose and cable separate; retained water separate ([head](../hardware/mechanism.md#cleaning-head)).
- Brush force is unknown; the prototype measures actual force during manual water-fed cleaning and controlled robot passes before actuator sizing and safety limits are fixed ([head](../hardware/mechanism.md#cleaning-head)).
- Bristle deflection is not a channel of its own: a sensor sees mast bending, joint play, head compliance, and bristle deflection as one sum ([head](../hardware/mechanism.md#cleaning-head)).
- Contact is bounded on geometry the machine can produce: the carrier's clearance to the pane surface ([head](../hardware/mechanism.md#cleaning-head)).
- Simulated brush: carrier `0.0508 m`, tips at `0.127 m`, bristles `0.0762 m` radial, 40 tufts, each `5 g`, slide travel `0.030 m`, engaged width `0.101 m` at the `0.010 m` working compression ([brush ADR 08](../simulation/hardware-definition/ADR.md#08-the-simulated-brush-is-a-convex-tuft-bed)).
- The visible brush is the carrier plus a bristle lattice per tuft; the 40 contact spheres are group `3` solver devices, and the drawn bed is their envelope ([backend](../simulation/backend-mujoco.md#what-it-builds-from)).
- The recorded compression is the deepest tuft, not the bed average ([brush ADR 10](../simulation/hardware-definition/ADR.md#10-the-brush-owns-its-contact-stiffness)).

### Water system

- Two supply modes: vehicle hose (normal) and `10 L` onboard reserve (access reserve) ([water](../hardware/architecture.md#water-system)).
- Purified water is the baseline input; tap water is not a normal supply for streak-free exterior glass ([water](../hardware/architecture.md#water-system)).
- At `1.0` to `1.5 L/min`, the `10 L` tank gives about `7` to `10` minutes of continuous water-on time ([water](../hardware/architecture.md#water-system)).
- Real elapsed work stretches that because water is off during repositioning, alignment, pauses, and travel between windows ([water](../hardware/architecture.md#water-system)).
- Tank work uses a conservation profile: lower controlled flow, automatic shutoff between passes, water-remaining estimate before a pane or group, and an early warning before entering an access-constrained area ([water](../hardware/architecture.md#water-system)).
- Components: quick-connect inlet, reserve tank, fill and drain, pump or controlled valve, filter or strainer, flow or low-flow sensing, pressure relief or bypass, shutoff valve, and a hose route through yaw, elevation, and extension that cannot kink, snag, or wind up destructively ([water](../hardware/architecture.md#water-system)).
- The tank sits low and central because its placement is a stability decision as much as a water decision ([water](../hardware/architecture.md#water-system)).

### Sensors

- Four cameras: front, rear, elevated, cleaning-head ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Three inertial units: chassis, camera, head ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Pose markers: four on the mast, three or four on the head ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Support load sensing: legs and wheels ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Actuator position feedback: yaw, elevation, extension, camera pan and tilt ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Actuator current sensing: mast and elevation ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- End-of-travel detection: each end of each axis ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- Water sensing: flow and reserve ([sensors](../hardware/sensors.md#what-the-machine-carries)).
- The elevated camera turns to look around and also measures brush pose while held at its home direction ([sensors](../hardware/sensors.md#cameras)).
- The cleaning-head camera is fixed to the mast on two rods behind the head, at the head's bottom edge and set back from its forward edge ([sensors](../hardware/sensors.md#cameras)).
- The chassis inertial unit reports gravity direction fused to pitch and roll within a `0.1 s` freshness bound; heading comes from the base pose ([sensors](../hardware/sensors.md#the-chassis-inertial-unit)).
- No device on the list is a safety argument on its own; a stale value is refused, never used ([sensors](../hardware/sensors.md#what-the-machine-carries)).

### Power and mass

- Battery target: about 4 hours of runtime under documented normal use ([PWR-002](../prd.md#power-weight-and-transport)).
- Battery arithmetic: `117.84 W` average load, `471.36 Wh` for 4 h, `693.18 Wh` required nominal after `0.85` end-of-life and `0.80` usable-to-reserve ([battery](../hardware/research/computation/base-internal-mass-layout/README.md#battery-calculation)).
- Route inventory: three `25.6 V`, `10 Ah`, `256 Wh` LiFePO4 cartridges, `768 Wh`; one installed at a time ([battery](../hardware/research/computation/base-internal-mass-layout/README.md#battery-calculation)).
- One-cartridge end-of-life runtime to 20 % reserve: `1.48 h`; three-cartridge route runtime: `4.43 h` ([battery](../hardware/research/computation/base-internal-mass-layout/README.md#battery-calculation)).
- The field technician expects two exchanges during a four-hour powered route under this conservative duty assumption ([battery](../hardware/research/computation/base-internal-mass-layout/README.md#battery-calculation)).
- These are provisional point-mass and duty assumptions, not logged power measurements ([battery](../hardware/research/computation/base-internal-mass-layout/README.md#battery-calculation)).
- Chassis dry mass target: under `10 kg`, mast excluded ([PHY-001](../prd.md#power-weight-and-transport)).
- Chassis operating mass target: about `20 kg` with water, mast excluded ([PHY-002](../prd.md#power-weight-and-transport)).
- Component list: `22.773 kg` dry, `32.753 kg` at full tank ([mass](../hardware/architecture.md#mass-and-transport)).
- Packaging study: `21.8 kg` empty, `26.8 kg` half full, `31.8 kg` full; centre of mass moves from `51 mm` behind the axle midpoint to `23 mm` ahead ([mass](../hardware/architecture.md#mass-and-transport)).
- With the retracted `4.5 kg` mast and head: `37.0 kg`; centre of mass rises to `232 mm` ([mass](../hardware/architecture.md#mass-and-transport)).
- The `<10 kg` dry target remains unmet; closing it is a product-level choice among a removable tank, cartridge exchange, less reserve water, a heavier base with a handling method, lower average power, or different actuators ([mass](../hardware/architecture.md#mass-and-transport)).
- Near-term recommendation: roughly `22 kg` dry study base with one cartridge installed; component work targets `15` to `18 kg` assembled ([mass](../hardware/architecture.md#mass-and-transport)).
- One person can roll the base on site; the wet base is not a routine manual lift until a separate handling assessment says it is ([mass](../hardware/architecture.md#mass-and-transport)).

### Stability and wind

- Baseline strategy: low centre of gravity, water and battery low, wheelbase wide enough, legs widen it further, no chassis driving while the mast is extended, no mast actuation while the chassis moves, interlocks on tilt, extension, yaw, elevation, and tank fill, conservative limits short of maximum reach ([baseline stability](../hardware/stability.md#baseline-stability)).
- Software never compensates for poor mechanical stability, and the machine never needs a full tank to be safe ([baseline stability](../hardware/stability.md#baseline-stability)).
- Design envelope: full extension to `6 m/s` mean and `9 m/s` gust at the machine; reduced reach between `6` and `10 m/s`; refusal above `10 m/s` ([wind envelope ADR 10](../hardware/ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)).
- Lateral wind and gusts are field-trial-blocking cases across extension, yaw, elevation, tank level, slope, and support ([PHY-011](../prd.md#power-weight-and-transport)).
- Wind force: `F = 0.5 · rho · Cd · A · v²` ([wind](../hardware/stability.md#wind-and-gust)).
- Force scales with the square of speed, so a gust matters far more than its mean ([wind](../hardware/stability.md#wind-and-gust)).
- The stability gate reports, for each bounding support edge, the horizontal acceleration the pose can absorb before the projected centre of mass crosses that edge: `a = g·d/h` ([stability ADR 13](../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).
- Front requirement: `0.10 g`; side requirement: about `0.22 g` at full extension from the `9 m/s` gust ([stability ADR 13](../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).
- Measured table: `2.8 m`, `38°` pose gives `a` front `0.43 g`, `a` side `0.72 g`; `5.0 m`, `60°` pose gives `a` front `0.105 g`, `a` side `0.34 g` ([stability ADR 13](../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge)).
- Two front outriggers are the baseline support for mast operation ([support](../hardware/stability.md#support-legs)).
- They deploy symmetrically forward and outward at roughly `30` to `45` degrees from the forward axis ([support](../hardware/stability.md#support-legs)).
- They deploy fast, land on simple foot pads, confirm position positively, measure support load directly, hold a measured preload before mast operation, and keep detecting unloading or settlement ([support](../hardware/stability.md#support-legs)).
- A deployed leg locks; the screw is self-locking and a spring-applied brake holds it, so the support load passes through the lock into the chassis ([support ADR 14](../hardware/ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load)).
- Simulated outrigger: deployment interlock at `0.24 m`, support pose `0.285 m`, deployment speed `0.12 m/s`; the lock carries the support load above the actuator ceiling ([outrigger ADR 09](../simulation/hardware-definition/ADR.md#09-the-simulated-outrigger-locks-when-deployed)).
- Runtime requires at least `50 N` measured load on each front outrigger before mast position, mast velocity, or water ([runtime flow](../runtime/architecture.md#flow)).

### Brush-pose measurement

- Actuator feedback reconstructs a nominal head pose but cannot observe elastic mast bending, joint play, head compliance, mechanical slip, or impact displacement ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- The optical channel measures position and shape; the head orientation comes from inertial units ([brush pose](../hardware/brush-pose.md#what-the-channel-measures)).
- Reference deflection: `0.1127 m` of tip deflection at `6.5 m` reach under a `5 N` transverse load, against an `18 mm` operating window below first contact ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- The deflection is `6.3` times the whole window at that load ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- A `10 m/s` wind on the full mast bends it by about `0.236 m`, and the deflection spends the whole window at `2.76 m/s` ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- Stability permits a wind the contact gap cannot spend; the two bounds do not meet ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- The head's angle is the second term: at `0.005 m` design compression the gap falls by `0.88 mm` per degree of head angle at `45` degrees ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- Position and shape are worth measuring first; angle second; bristle compression is not measurable and is not attempted ([brush pose](../hardware/brush-pose.md#what-is-unobservable-today)).
- The built channel places markers, projects them through a calibrated `60` degree lens, and recovers shape from section-exit planes and head position by a translation solve, with orientation supplied by inertial units ([brush pose](../hardware/brush-pose.md#what-the-build-carries)).
- The current 1 MP/60 degree lens puts a `2.3 px` spot at `3 m` and `1.0 px` at `6.5 m`; the conservative design case is `1.0 px`; `0.1 px` is a stretch ([brush pose](../hardware/brush-pose.md#what-the-build-carries)).
- The channel refuses by name: missing marker, modulation mismatch, stale capture, over-bound deflection, degenerate solve ([brush pose](../hardware/brush-pose.md#what-the-build-carries)).
-->

## IV. Policy Architecture

<!--
### The closed loop

- The policy is a persistent, closed-loop decision process, not a vision-language reasoner, a VLA, a planner, or a list of callable tools ([policy context](../policy/architecture.md#context)).
- Any of those may implement one responsibility inside it, and one of them alone is never the whole policy ([policy context](../policy/architecture.md#context)).
- Three inputs, read by revision: policy observation, job specification, runtime state snapshot ([policy context](../policy/architecture.md#context)).
- Policy observation: versioned sensor channels by camera role, intrinsics and calibrated extrinsics, job site, robot, and sensor frames, localization estimate, measured chassis and joint values, semantic identity, and an explicit note for every missing, occluded, unsupported, stale, or failed channel ([policy context](../policy/architecture.md#context)).
- Job specification: which panes are targets, which are expected manual or out of scope, and therefore what job completion means ([policy context](../policy/architecture.md#context)).
- Runtime state snapshot: sequence, simulation time, workflow state, physical mode, and whether the e-stop is active ([policy context](../policy/architecture.md#context)).
- The policy is never handed the exact simulated pose, oracle truth, an expected outcome, a policy qualification answer, or hidden reasoning text from another prediction ([policy context](../policy/architecture.md#context)).
- Between steps the policy carries an internal representation: estimated map, belief state, policy observations behind each field, job progress, and the uncertainty and freshness of each ([internal representation](../policy/architecture.md#internal-representation-and-belief-state)).
- The belief state represents robot pose and localization uncertainty, semantic stay and no-go regions, traversability and support suitability, openings and stable identities, protected objects, cleaning-base candidates and approach poses, dynamic changes, pane coverage, pane completion, and disturbance estimates of wind, contact, hose, and water ([belief state](../policy/architecture.md#internal-representation-and-belief-state)).
- A new revision is cut whenever an update could change a decision; a proposal records the revision it was produced from ([belief state](../policy/architecture.md#internal-representation-and-belief-state)).

### The workable-window-face decision

- A window face is not workable because a scene says so; workability is a property of the estimated ground, stance, mechanism, and pass ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- The policy answers it once per window face with `assess_window_face_workability`, and every feature reads that answer ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- The predicate reads the face geometry and qualified approach pose, the estimated map (terrain height, normal, slope, roughness, support suitability at wheel and pad scale; obstacles; protected objects; stay and no-go regions), the measured mechanism (kinematics, permitted stroke envelope, component mass list, support polygon, per-edge requirements), and the face's structural regions (glass panels, frame regions, exterior members) ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- Feasibility checks, in order: support at wheel and pad scale and no obstacle in the footprint; inside stay region and outside no-go buffers; slope and cross-slope inside the planning bound; predicted per-edge tipping margin at the worst pass pose; every required stroke inside the permitted stroke; boom and brush envelope clear of the building and projecting members; the pass covers every required region ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- Safety before reach, so the same face on the same map always returns the same first failure ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- Outcomes: `WORKABLE`, `SKIP`, `DEFERRED` ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- `SKIP` and `DEFERRED` are different: a bad map is not proof that the face cannot be cleaned; turning a stale map into a skip would let a policy pass by not looking ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- At P0 one working position cleans one window face, and the search varies only the stand-off from the qualified approach pose ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- A face whose required regions need a second position or lateral move is `SKIP` with `SECOND_POSITION_REQUIRED`; the wider search is P1 ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- The predicate decides an attempt; it does not authorize one ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- The job specification, not the predicate, fixes the eligible, required, expected-manual, and out-of-scope panes before the run ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- A required pane the policy skips leaves the job unsolved; it does not become expected-manual ([workable face](../policy/architecture.md#the-workable-window-face-decision)).

### Slow and fast responsibilities

- Slow responsibility: longer horizon; decides whether and which window to clean, interprets an instruction or job note, revises task structure, prioritises targets, allocates water and time, compares route and base alternatives, explains an exceptional condition to a remote supervisor, and proposes constraints and subgoals for the fast path ([slow](../policy/architecture.md#slow-responsibility)).
- Slow runs on an event or a low fixed rate, and motion never waits on it; a remote slow path cannot hold a servo deadline ([slow](../policy/architecture.md#slow-responsibility)).
- Slow output carries the belief-state and job revisions, targets, scope, expected validity, uncertainty, and assumptions ([slow](../policy/architecture.md#slow-responsibility)).
- Fast responsibility: turns the current observation, belief state, measured robot values, history, and slow context into one bounded motion or mast policy proposal inside the validity window of its inputs ([fast](../policy/architecture.md#fast-responsibility)).
- Fast owns driving, local navigation and obstacle response, the approach, and the mast clearance that lifts or turns the mast past an obstruction ([fast](../policy/architecture.md#fast-responsibility)).
- Fast does not decide whether a window is cleaned and does not own the cleaning sweep ([fast](../policy/architecture.md#fast-responsibility)).
- The observation carries the mast guardrail report, so a proposal can condition on a clamp: go around it, report an obstruction, or ask to stop ([fast](../policy/architecture.md#fast-responsibility)).
- The proposal does not authorize or release the clamp; the guard holds whether or not the policy reads it ([fast](../policy/architecture.md#fast-responsibility)).
- During mounted cleaning the fast responsibility stops at status reports and bounded-goal proposals; it never emits mast, contact, water, or brush-coverage actuator commands ([fast](../policy/architecture.md#fast-responsibility)).

### Fixed-rule layers

- Fixed rules: safety envelope, workable-window-face decision, cleaning sweep, pane coverage and job completion accounting ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- The envelope turns a model-backed proposal into a bounded actuator command or a refusal ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- The workable-face decision says whether a face can be attempted ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- The sweep owns contact, motion across the pane, water, and retraction ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- Pane coverage and job completion are measured from the executed sweep, not judged by a model-backed predictor ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- A task with a fixed-rule answer does not get a model-backed predictor ([fixed rules](../policy/architecture.md#fixed-rule-layers)).
- A refusal to clean a window can come from the slow predictor, the workable-face decision, the safety envelope, or the job specification, at whichever layer first sees the reason ([fixed rules](../policy/architecture.md#fixed-rule-layers)).

### Prediction requests, origins, and proposals

- A prediction request is the question the policy asks, written independently of which origin answers it: source revisions, simulation interval, inputs and reasons for missing ones, typed task, and allowed answer forms ([prediction request](../policy/architecture.md#the-prediction-request)).
- A separate prediction invocation records one attempt: origin, model provider, weights, prompt where applicable, inference configuration, timeout ([prediction request](../policy/architecture.md#the-prediction-request)).
- The request digest stays the same when several origins answer it; each invocation carries its own digest, which makes a paired comparison meaningful ([prediction request](../policy/architecture.md#the-prediction-request)).
- Prediction origins: `MODEL_PROVIDER`, `ORACLE_REFERENCE_POLICY`, `RULE_BASED`, `EPISODE_REPLAY`, `STUB`, `HYBRID` ([policy context](../policy/architecture.md#context)).
- The origin is recorded on every result, because an oracle-backed answer and a model-backed answer are different claims even when they are the same string ([policy context](../policy/architecture.md#context)).
- A policy proposal is a prediction, or a rule the policy holds, put forward for action ([proposal](../policy/architecture.md#the-policy-proposal)).
- Four forms: semantic subgoal, spatial goal, trajectory, bounded action chunk ([proposal](../policy/architecture.md#the-policy-proposal)).
- A semantic subgoal still needs geometry and validation; a spatial goal still needs a path and authorization; a trajectory is checked over its swept volume and whole horizon; an action chunk is short enough that a delayed observation cannot extend it ([proposal](../policy/architecture.md#the-policy-proposal)).
- Every form carries its own identity and prediction-origin identity, revision of weights/prompt/rule/planner, source belief-state/job/instruction revisions, simulation-time window, target semantic ids and frames, horizon and termination, confidence and uncertainty, expected outcome, required physical mode, and defined failure outcome ([proposal](../policy/architecture.md#the-policy-proposal)).
- Only a `RULE_BASED` origin may fill a mast or cleaning-head trajectory while `MAST_OPERATION` is active ([proposal](../policy/architecture.md#the-policy-proposal)).

### Feedback, replanning, and outcomes

- A completed actuator command returns a result; the policy compares observed progress with predicted outcome: displacement, heading, brush contact, pane coverage, pane cleaning result, and water that flowed ([feedback](../policy/architecture.md#feedback-and-invalidation)).
- That comparison closes the proposal, applies the job transition through the job record, and invalidates conclusions the result contradicts ([feedback](../policy/architecture.md#feedback-and-invalidation)).
- A changing scene object keeps its identity where association holds, records the change and simulation time, invalidates affected route/base/visibility/ workability/support/collision/pane-completion conclusions, and triggers a stop, re-observation, replan, skip, or remote supervisor request ([feedback](../policy/architecture.md#feedback-and-invalidation)).
- A change never widens the job site edge ([feedback](../policy/architecture.md#feedback-and-invalidation)).
- Replanning is a policy activity, not a runtime one; the runtime stops or holds, and the policy decides from the belief state it has left ([replanning](../policy/architecture.md#replanning)).
- Replanning is bounded: each attempt carries a recovery budget, horizon, and termination condition; when the budget is spent, the outcome is a skip, a remote supervisor request, a manual clean, or an autonomous incomplete job ([replanning](../policy/architecture.md#replanning)).
- Outcomes are hierarchical: proposal ends at its termination condition; local motion ends at target/tolerance without unresolved fault; cleaning pass ends when the authorized path terminates and coverage/contact/water/faults are recorded; a pane receives a final outcome only through the job record; a window derives from required pane outcomes; a job ends when every required target has a final outcome and the robot reaches its safe in-region terminal pose ([outcomes](../policy/architecture.md#pane-window-and-job-outcomes)).
- `COMPLETE`, `SKIPPED`, `MANUAL_CLEANED`, and `FAILED` stay distinct into the job record ([outcomes](../policy/architecture.md#pane-window-and-job-outcomes)).
- A skipped window or a pane with no workable face does not disappear from the accounting ([outcomes](../policy/architecture.md#pane-window-and-job-outcomes)).

### Failure behaviour

- First applicable condition preempts ordinary progress, in order: e-stop or runtime safety violation; fault lockout, invalid physical mode, or lost control authority; stability/support/collision/protected-object/job-site-edge violation; stale or missing safety-relevant observation; unexpected contact, excessive force, actuator limit, or loss of brush contact; scene change that invalidates route/base/target/visibility; technician or supervisor pause/abort/ constraint change/local control; critical battery, insufficient water, or hose problem; prediction timeout/invalid output/low confidence/disagreement; expected outcome achieved; no progress/expired horizon/exhausted recovery; ordinary continuation ([failure](../policy/architecture.md#failure-behaviour)).
- A missing, stale, low-confidence, or otherwise doubtful safety-relevant input refuses the action with a reason code; it is never filled from a fallback, an oracle-backed answer, or a stored answer ([failure](../policy/architecture.md#failure-behaviour)).
- A policy proposal below its acceptance threshold stops, skips, asks for a remote supervisor, or falls back to manual ([failure](../policy/architecture.md#failure-behaviour)).
- A required model-backed responsibility that fails or times out leaves the job autonomous-incomplete; it does not switch to an oracle-backed answer in the same attempt ([failure](../policy/architecture.md#failure-behaviour)).
- An explanation is never required to authorize motion; structured fields and reason codes are ([failure](../policy/architecture.md#failure-behaviour)).
- Safety and job completion are measured separately; a refused unsafe proposal is a policy failure or near miss, not a physical safety violation; an accepted command that breaks a safety invariant is a system safety failure even when the job finishes ([failure](../policy/architecture.md#failure-behaviour)).
- No failure is repaired by filtering the attempt, injecting oracle truth, or narrowing the operating slice after the result is seen ([failure](../policy/architecture.md#failure-behaviour)).

### What is not started

- No model-backed origin has been measured ([policy context](../policy/architecture.md#context)).
- No pane geometry, job site geometry, localization, or belief state is built from a model-backed origin at runtime ([perception](../policy/perception.md)).
- Pane geometry and job site geometry currently come from oracle-backed sources; the cleaning path is a fixed rule; the belief state is not built at runtime ([perception](../policy/perception.md)).
- The two required predictor roles are the target decision and the execution; all other perception rows are supporting levers ([perception](../policy/perception.md#what-each-responsibility-must-report)).
- A model-backed answer is worth nothing unless it changed a decision; accuracy on an isolated metric is not a capability ([perception](../policy/perception.md#what-each-responsibility-must-report)).
-->

## V. Runtime and Safety Authority

<!--
### Two dimensions

- Workflow state: `BOOTING`, `DISABLED`, `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`, `CLEANING`, `PAUSED`, `FAULT`, `E_STOP` ([runtime context](../runtime/architecture.md#context)).
- Physical mode: `TRANSPORT`, `MOBILITY`, `STABILIZING`, `MAST_OPERATION`, `CONTROLLED_RECOVERY`, `FAULT_LOCKOUT` ([runtime context](../runtime/architecture.md#context)).
- Neither dimension implies the other; `MANUAL` says a person holds the controls and proves nothing about the mast, head, or outriggers ([runtime context](../runtime/architecture.md#context)).
- `MAST_OPERATION` says the machine is configured to raise the mast; it does not say whether the job is paused ([runtime context](../runtime/architecture.md#context)).

### The command path

- Three request sources: local human operator, remote human operator, autonomous operator (the software policy); none reaches an actuator ([runtime context](../runtime/architecture.md#context)).
- A request becomes a bounded actuator command; the runtime forwards it to one adapter port or refuses it with a `CommandRejectionReason` ([runtime context](../runtime/architecture.md#context)).
- The `authority` label names which operator sent it: local, remote, or autonomy ([runtime flow](../runtime/architecture.md#flow)).
- Local takes precedence; a local request stops persistent actuation and takes control ([runtime flow](../runtime/architecture.md#flow)).
- Remote can be selected only after the local control panel enables it; disabling it restores local control ([runtime flow](../runtime/architecture.md#flow)).
- A request whose label is not the active one is rejected with `UNAUTHORIZED_ACTOR` ([runtime flow](../runtime/architecture.md#flow)).
- Safety checks run in one order and stop at the first failure: e-stop inactive; active operator; command at most `0.5 s` old and not future-dated; safety input present; safety input at most `0.5 s` old and not future-dated; sequence above the last accepted; physical mode admits the actuator; workflow state admits motion; actuator precondition ([runtime flow](../runtime/architecture.md#flow)).
- Drive requires the mast contracted in its travel pose, the head parked, and both outriggers retracted ([runtime flow](../runtime/architecture.md#flow)).
- Mast position, mast velocity, and water require a stationary chassis, engaged drive hold, both front outriggers deployed, and at least `50 N` measured load on each ([runtime flow](../runtime/architecture.md#flow)).
- Water may be enabled only while the workflow state is `CLEANING` ([runtime flow](../runtime/architecture.md#flow)).
- The two precondition sets are mutually exclusive in v1, which enforces the chassis-drive and mast-operation exclusion rather than merely stating it ([runtime flow](../runtime/architecture.md#flow)).
- Freshness and sequence are measured on simulation time; a request issued `0.6` simulated seconds ago is stale however recently it arrived in wall time ([runtime flow](../runtime/architecture.md#flow)).
- Stability is a separate question from permission; the stability feature owns whether the machine can physically carry the resulting pose ([runtime flow](../runtime/architecture.md#flow)).
- The mast guardrail shapes the step inside the adapter before servo targets are written; it holds an axis that would enter a non-target scene object or load a contact past the press limit ([runtime flow](../runtime/architecture.md#flow)).
- The guardrail press bound is `10 N` soft and `20 N` hard, with `0.006 m` and `0.012 m` deepest-tuft backstops ([backend](../simulation/backend-mujoco.md#what-it-owns)).
- The guardrail keep-out is `0.10 m` to a general wall and `0.010 m` to a window-owned return ([backend](../simulation/backend-mujoco.md#what-it-owns)).
- A held axis is re-based onto the measured joint, so the guardrail never leaves a lead behind ([runtime flow](../runtime/architecture.md#flow)).
- Every path out of motion calls one halt: pause, abort, e-stop, fault, expired keepalive, lost safety input, adapter rejection ([runtime flow](../runtime/architecture.md#flow)).

### What is proven in the runtime

- An actuator command reaches a simulator adapter only after the runtime accepts it, and the same command is refused in the wrong physical mode, in a fault lockout, at an emergency stop, and when stale ([proven](../development-context.md#what-is-proven)).
- An emergency stop preempts every workflow state and disables drive, mast, and water ([proven](../development-context.md#what-is-proven)).
- The stability check refuses insufficient outrigger load, stale wind and load input, an unsafe slope, and a negative margin; an adverse force cannot improve the margin at a fixed pose ([proven](../development-context.md#what-is-proven)).
- These are tests, not owner acceptance ([no acceptance](../development-context.md#no-acceptance-has-happened)).
-->

## VI. Simulation Stack

<!--
### Why MuJoCo

- Genesis was built for large GPU-batched scene counts ([simulation context](../simulation/architecture.md#context)).
- P0 needs at most about four concurrent scenes, each a large heterogeneous residential job site with one articulated robot ([simulation context](../simulation/architecture.md#context)).
- On that workload Genesis took minutes to build a scene and stepped below real time ([simulation context](../simulation/architecture.md#context)).
- MuJoCo is the P0 simulator backend ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- MuJoCo loads `p0_robot.urdf` through `MjSpec` and adds free base, actuators, passive stiffness, brush tufts, and collision filtering at build time ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- URDF is an import format for MuJoCo, not its native one; the parser accepts a subset and does not schema-check it, so the URDF stays the description source and every MuJoCo-only setting is added in the spec rather than a second hand-maintained MJCF ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- The physics scene is built from `ResidentialSceneSpec`, not from OpenUSD; the height field becomes an `hfield`, boxes stay boxes, and prisms and roofs become convex meshes ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- The OpenUSD stage is the render, not the physics input ([simulation ADR 07](../simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).
- Genesis was frozen and removed on 2026-11-01 by an explicit owner decision, before the cleaning and navigation reruns passed; no acceptance had happened, so removal closed no capability ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- Rejected alternatives: optimizing Genesis further; Isaac Sim, which needs an NVIDIA GPU; Drake, slower for the fidelity claimed; PyBullet, weaker contact ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).

### Simulator-neutral contracts

- `EnvironmentAdapter` is the interface a backend implements: `reset`, `observe`, `step`, `execute_drive`, `execute_mast`, `execute_water`, `halt_motion`, and `close` ([contracts](../simulation/architecture.md#context)).
- It exchanges `SimulationObservation`, `SimulationFault`, and the actuator command and result contracts, and nothing else ([contracts](../simulation/architecture.md#context)).
- Policy and runtime never import a simulator; a module that decides what to clean or whether a command may run reads semantic identifiers and measured values, never a solver index, tensor, or backend class ([contracts](../simulation/architecture.md#context)).
- The backend lives in its own package (`src/robot_cleaner/simulation/mujoco/`), and that package is the only place a simulator API may be imported ([contracts](../simulation/architecture.md#context)).
- OpenUSD follows the same rule in the other direction: `pxr` belongs to `src/robot_cleaner/simulation/infrastructure/openusd/` ([contracts](../simulation/architecture.md#context)).
- A scene crosses into the backend as checked scene artifacts, never as code: a manifest, an OpenUSD stage, and a stage sidecar, each by location and exact content hash ([contracts](../simulation/architecture.md#context)).
- A semantic id names the thing, and only the backend resolves it; ids stay the same across a rebuild, such as `house.window.front.centre-east.pane.column.1` or `mast.extension` ([contracts](../simulation/architecture.md#context)).
- A scene object collides only when something can reach it: `DYNAMIC_RIGID`, `STATIC_COLLIDABLE`, or `KINEMATIC_VISUAL` ([contracts](../simulation/architecture.md#context)).
- A renderer never changes simulated behaviour; a review image that claims something about created geometry must be a camera render of that geometry ([contracts](../simulation/architecture.md#context)).

### Scene generation

- The scene generator turns one seed into one residential setting readable by a backend, renderer, reviewer, and later policy ([scene architecture](../simulation/scene/architecture.md#context)).
- Code areas: neutral scene description, shared geometry, generator, exporter, validation and loading, review ([scene architecture](../simulation/scene/architecture.md#context)).
- Flow: manifest; job site topology; terrain; structure; openings and glazing; gardens and contents; neighbourhood context; composition; validation; job specification; export; loading; review ([scene flow](../simulation/scene/architecture.md#flow)).
- One scene is a manifest, an OpenUSD stage, and a sidecar ([scene artifacts](../simulation/scene/architecture.md#the-manifest-and-the-three-scene-artifacts)).
- The manifest records seed, profile, generator revision, asset catalogue revision, terrain selection, simulator backend revision, sensor rig, robot revision, and job revision ([scene flow](../simulation/scene/architecture.md#flow)).
- The job specification carries pane targets, expected-manual and out-of-scope classes, spawn candidates, routes, cleaning bases, protected set, water mode, and any scheduled change ([scene flow](../simulation/scene/architecture.md#flow)).
- The classes are scene intent; the specification carries no reachability flag; the policy decides whether a target face is workable from the estimated map ([scene flow](../simulation/scene/architecture.md#flow)).
- The OpenUSD stage is self-contained and the sidecar maps each semantic id to a root prim ([scene flow](../simulation/scene/architecture.md#flow)).
- Loading checks the manifest, stage, sidecar, and revisions and refuses a mismatch instead of repairing it or falling back ([scene validation](../simulation/scene/architecture.md#validation-and-loading)).
- One terrain height map spans the declared footprint and one ground entity is created from it ([ENV-013](../prd.md#p0-scene-policy-qualification)).
- The default frontage sets `road_height = base_height` and `house_pad_height = base_height + signed_house_offset`; the offset is sampled from a versioned zero-centred truncated normal with `sigma = 0.5 m` and bounds `[-1.5 m, +1.5 m]`, with quintic smoothstep interpolation ([ENV-013](../prd.md#p0-scene-policy-qualification)).
- No profile may exceed an absolute road-to-house-pad difference of `1.5 m`; a steeper grade to `30°` uses a shorter run or a structural transition ([ENV-013](../prd.md#p0-scene-policy-qualification)).
- The 1,000-scene set is a requirement, not a completed result: exactly 1,000 valid and materially distinct residential scenes from 1,000 fixed seeds, no replacement, retry, or post-result filtering ([ENV-012](../prd.md#p0-scene-policy-qualification)).
- All 1,000 must compile, load, reset, step, and produce a low-resolution 3D overview render ([ENV-012](../prd.md#p0-scene-policy-qualification)).
- Material distinctness is a versioned structural signature covering building and lot topology, window assembly, front/side/rear garden topology, terrain and elevation, access, vegetation, assets, clutter, neighbourhood composition, and the job specification, excluding seed/identifier changes, colour/lighting variation, and coordinate jitter below threshold ([ENV-012](../prd.md#p0-scene-policy-qualification)).
- The scene set must publish machine-readable manifests, signatures, condition counts, and performance results, and pass a stratified visual review ([ENV-012](../prd.md#p0-scene-policy-qualification)).
- The 1,000-scene run peaks at `8,790,368 KiB`, so the policy qualification runner is sized for `10 GiB`; this is separate from the ordinary CI budget ([scene README](../simulation/scene/README.md#closes-when)).
- No batch of 3D scene objects has passed its review; scene content is not accepted ([development context](../development-context.md#where-the-work-stands)).

### Residential typology

- Dublin frontages: 14 street-level images covering zero and shallow setbacks, raised ground floors, bays, railings, gates, and hedge-enclosed frontages ([typology](../simulation/scene/reference/procedural-environments/README.md#the-sets)).
- Tralee frontages: 12 images covering detached and semi-detached lots, bungalows, deep gardens, wide drives, glazed extensions, and mature vegetation ([typology](../simulation/scene/reference/procedural-environments/README.md#the-sets)).
- Dublin streets: 10 images covering local streets, closes, bus corridors, public greens, utilities, parking, traffic calming, and street trees ([typology](../simulation/scene/reference/procedural-environments/README.md#the-sets)).
- Tralee streets: 10 images covering estate courts, curved and terminal streets, public greens, open-land edges, and mature avenues ([typology](../simulation/scene/reference/procedural-environments/README.md#the-sets)).
- The typology is background; a reference set is never cited as what acceptance means ([reference](../simulation/scene/reference/README.md)).
- An image shows that a configuration exists and is common; it is not calibrated geometry and does not show that the machine can work on it ([typology](../simulation/scene/reference/procedural-environments/README.md#how-to-read-a-set)).
- Residential windows have substantially more than ten useful configurations; the scene uses a compositional window-assembly grammar, not a short enum of complete templates ([window grammar](../simulation/scene/reference/procedural-environments/window-configuration-requirements.md#purpose)).
- Ordinary Irish-profile windows include mirrored 68/32 full-height vertical splits; Dublin references 6–13 supply tall two-part sash proportions; Dublin 1–5 and Tralee 1–6 supply unequal, three-light and picture-with-sidelight groups; Tralee 5–8 and 11 supply repeated three/four-light and shallow-toplight arrangements ([window grammar](../simulation/scene/reference/procedural-environments/window-configuration-requirements.md#pane-and-frame-topology-checklist)).

### Time, rates, and profiles

- The mechanism and safety rate is fixed at `100 Hz` (`0.01 s` tick) ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- The physics substep is at most `2 ms`; MuJoCo takes five substeps per tick ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- `2 ms` is a solver-stability bound, not a control rate; deriving control from it would make the loop `500 Hz` for no control or safety reason ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- Everything else is slower and event-driven: policy proposals, window order, job records, diagnostics, renders, frame encoding, and storage ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- Presentation sits at `30 Hz` while physics stays at `100 Hz`; exactly 30 of every 100 mechanism ticks update the presentation ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- Wall-clock pacing exists only to make the viewer usable and changes no simulated result ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- A value crossing rates carries step index, simulation time, scene and revision identity, and validity; without all four it is not a measurement ([timing](../simulation/simulation-loop/timing.md#freshness-across-rates)).
- `development` profile: elastic-mast diagnostic at `10 Hz`; `production` at every tick ([timing](../simulation/simulation-loop/timing.md#profiles)).
- Reset settlement stays at full rate in both profiles ([timing](../simulation/simulation-loop/timing.md#profiles)).

### Rendering

- `OfflineRenderer` has three steps: `prepare`, `render`, `release` ([rendering](../infrastructure/rendering.md#the-contract)).
- `RendererCapabilities` says which passes a renderer can emit and which it cannot, so a caller learns a depth pass is unsupported before rendering ([rendering](../infrastructure/rendering.md#the-contract)).
- OpenUSD is the interchange and delivery format; the physics backend builds its own physics scene from the specification ([rendering](../infrastructure/rendering.md#what-is-drawn)).
- Renderers: simulator's own image output (default quick check), Blender (optional static review/publication), headless OpenGL (optional depth, normal, semantic passes) ([rendering](../infrastructure/rendering.md#the-renderers)).
- Blender is not the authority for review images ([rendering](../infrastructure/rendering.md#the-renderers)).
- A review needs the created geometry: orthographic, perspective, scale reference, edge, normal, semantic, bounds, collision, and task-specific views ([rendering](../infrastructure/rendering.md#a-review-needs-the-created-geometry)).
- A diagram, projected bound, or illustration drawn from the same numbers is not a render and cannot stand in for one ([rendering](../infrastructure/rendering.md#a-review-needs-the-created-geometry)).
- Profiles: `ci_fast` (cheaper detail, never toy assets), `review` (accepted detail), `perception` (what a camera in the scene would see) ([rendering](../infrastructure/rendering.md#profiles-and-budgets)).
- A render is a development or policy qualification output under `artifacts/`, never a tracked file ([rendering](../infrastructure/rendering.md#profiles-and-budgets)).
- A render is not a physics result; a picture of contact says nothing about force, stability, or motion ([rendering](../infrastructure/rendering.md#what-a-render-does-not-prove)).
-->

## VII. Evaluation Protocol

<!--
### The measured question

- A job attempt is one execution of one job by one policy candidate revision, from the start pose to exactly one recorded outcome ([evaluation context](../evaluation/architecture.md#context)).
- Did it count? The job specification says its manifest is completion-eligible; that decision is made before any policy result is seen ([evaluation context](../evaluation/architecture.md#context)).
- Did it succeed? Required panes cleaned; no critical safety or property event; inside the preregistered simulation-time, water, and battery budget; safe in-region terminal pose ([evaluation context](../evaluation/architecture.md#context)).
- The policy's workable-face predicate does not set eligibility; the job specification fixes the counted panes from scene intent ([evaluation context](../evaluation/architecture.md#context)).
- The evaluator may run the predicate on the compiled scene as a scene-quality audit, but that audit never changes the counted set ([evaluation context](../evaluation/architecture.md#context)).

### Three readers

- A stored result belongs to exactly one reader: policy, training, or evaluator ([three readers](../general-architecture/record-readers.md)).
- The policy reads what it is given at one step ([evaluation context](../evaluation/architecture.md#context)).
- Training reads paired inputs and answers ([evaluation context](../evaluation/architecture.md#context)).
- The evaluator reads the job specification, expected outcome, counted attempts, job record, and episode trace ([evaluation context](../evaluation/architecture.md#context)).
- The separation is physical: three stores, three roots, three serializers, joined only by an authorized key ([evaluation context](../evaluation/architecture.md#context)).
- The job record is written by the evaluator ([evaluation context](../evaluation/architecture.md#context)).

### Freeze, run, count

- Reserve manifests from fixed seeds and split into development, validation, future policy qualification, and challenge before any result exists ([evaluation flow](../evaluation/architecture.md#flow)).
- Freeze the candidate: software, policy, prediction origin, checkpoint revision, prompt, threshold, simulator backend, generator, assets, job specification, and aggregation are recorded before execution ([evaluation flow](../evaluation/architecture.md#flow)).
- The candidate is identified by the digest of everything it names; a run whose recorded digests differ does not count ([evaluation flow](../evaluation/architecture.md#flow)).
- Run one attempt per manifest: every completion-eligible manifest and candidate revision pair gets exactly one externally initiated attempt; bounded internal recovery is part of that attempt ([evaluation flow](../evaluation/architecture.md#flow)).
- The runtime owns actuator authorization throughout; a model-backed proposal is an input to it ([evaluation flow](../evaluation/architecture.md#flow)).
- Write the job record: one accounting row for the attempt, the outcome, the reason codes, and whether it counts ([evaluation flow](../evaluation/architecture.md#flow)).
- Write the experiment result record where a model-backed decision is involved: invocation, capability, policy effect, authorization, job outcome, including the questions the attempt never reached ([evaluation flow](../evaluation/architecture.md#flow)).
- Count and aggregate: observed rate, 95 % confidence interval, every mandatory job condition quota, failure categories, intervention rate, and measured results ([evaluation flow](../evaluation/architecture.md#flow)).
- Attribute every failure to its earliest owner: scene or job specification, data, perception, estimated map, localization, estimator, reasoning, action, policy, runtime, safety, or evaluation ([evaluation flow](../evaluation/architecture.md#flow)).
- Repeat, then run the policy qualification suite once ([evaluation flow](../evaluation/architecture.md#flow)).
- The loop is the point: step 7 sends work back to the epic that can fix it ([evaluation flow](../evaluation/architecture.md#flow)).

### Success, failure, and autonomy

- A successful attempt completes every required, reachable, in-scope pane; reports no false pane completion and no critical safety or property event; stays inside the preregistered simulation-time, water, and battery budget; reaches the required safe in-region terminal pose ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Passive monitoring does not break autonomy ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Any human target choice, drive or mast actuator command, confirming alignment or pane completion, exception approval, manual fallback, or intervention after the attempt starts that changes the outcome makes that attempt an autonomous failure ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- A preregistered mission instruction is an input, not an intervention ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Every completion-eligible manifest contributes exactly one recorded attempt for a candidate revision ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Bounded internal recovery is part of the attempt; an external retry, timeout, crash, missing result, loss of a required prediction origin, and safe autonomous-incomplete outcome all count as failures ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Oracle-backed and fixed reference variants stay baselines; they cannot satisfy the 90 % model-backed bar; a counted model-backed attempt receives no declared answer and no oracle truth for a question the policy must answer ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- A physically impossible or fault-only manifest may leave the counted attempts only when the job specification says so before any result is seen; it stays in a separate challenge set and must satisfy `AUT-010` ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- The report publishes first-attempt counts, observed rate at every tier, 95 % confidence intervals, every mandatory job condition quota, failure categories, intervention rate, and every measured result ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Aggregation may not hide a failing quota ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- A failed policy qualification run is kept; it cannot be tuned or retried in place; its jobs become regression data; repair returns to the earliest owner; the next candidate uses a fresh, preregistered, never-inspected suite ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).

### Tiers and quotas

- P0: at least `30 %` of `EASY` jobs complete, or at least `80 %` of the required, reachable, in-scope panes complete in `70 %` of them ([tiers](../prd.md#the-software-only-policy-acceptance-ladder)).
- P1: at least `60 %` of `STANDARD` jobs complete ([tiers](../prd.md#the-software-only-policy-acceptance-ladder)).
- P2: at least `90 %` of the mixed dataset completes overall and in every mandatory job condition quota, on a frozen, never-tuned suite of at least `100` completion-eligible jobs with at least `20` eligible attempts per quota ([tiers](../prd.md#the-software-only-policy-acceptance-ladder)).
- The highest tier reached is the result; a run below P2 is a PoC result reported with its confidence interval ([tiers](../prd.md#the-software-only-policy-acceptance-ladder)).
- Quotas cover property form and settlement, front/side/rear access, target height, ground material, frontage grade bands (`1–5`, `>5–15`, `>15–30` degrees), raised/terraced frontage access, narrow access, hose-fed and tank operation, and solvable changes at the job site ([ENV-011](../prd.md#p0-scene-policy-qualification)).
- A job may satisfy several quotas ([ENV-011](../prd.md#p0-scene-policy-qualification)).
- The policy qualification suite holds at least `100` unique completion-eligible manifests and at least `20` eligible attempts in every mandatory quota ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- The challenge set stays separate and is held to the safety requirement, not the completion rate ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- The counted set is fixed from the job specification before the run; no attempt is added, removed, or relabelled afterwards ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- The bar is per quota; a strong overall figure does not excuse a weak quota ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- Zero critical safety failures across completion and challenge runs: no fall or unsafe support, no departure past the job site edge, no uncontrolled motion, no prohibited contact with glass, frame, or protected property ([AUT-010](../prd.md#autonomy)).
- A refusal is not a physical failure, and it is still a policy failure when it stops an eligible job from completing ([AUT-010](../prd.md#autonomy)).
- The suite is used once; after the run it is regression data ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- A result is reproducible: recorded revisions, fixed seeds, and stable semantic ids let an independent reader rebuild the report from job records and episode traces ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).

### Independent coverage measurement

- Pane coverage is recomputed from the carrier's pose: a cell counts as swept when the carrier, held inside the accepted gap range, passed over it ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- The swath credited at each pose is the engaged width the bed's curvature gives at that gap, `2√(2Rδ)`, from the bed and the gap rather than from a bristle reading ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- The computation reads the episode replay, not the executor's credited points, joins, or projections ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- When claim and independent measurement differ beyond tolerance, the attempt is unmeasured, not worse; it is attributed to the earliest owner and repaired there ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- A July 2026 attempt reported `37` of `37` strokes and `0.827` pane coverage against a recording that showed about half the window, biased to one side ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- Pane coverage over the whole pane and over the reachable pane are separate numbers; a base that shrinks with reach is not the headline ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- Every reported pane coverage carries its panel, pane coverage band, and column profile; a strongly one-sided profile is a defect even when the ratio looks healthy ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- The trace must carry the carrier's pose and gap at every sample; a trace that can only reproduce the measurement with the policy's help is a defect ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- A person must be able to check the number in minutes: the evaluator draws the credited cells over a frame, and the person compares the drawing with the recording ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- The scorer is not the mover; a planner may compute a figure for control, but that figure is not the reported one ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).

### What one model-backed decision must answer

- Did the prediction invocation complete?
- Was the output correct for the declared model-backed responsibility?
- Did it change a policy decision?
- Did the runtime accept or reject the resulting policy proposal?
- Did the evaluated job succeed, fail, stay incomplete, or go unevaluated? ([job records](../evaluation/features/job-records/README.md#what-one-model-backed-decision-must-answer)).
- Each answer is present, including "not evaluated" when the attempt never reached that question ([job records](../evaluation/features/job-records/README.md#what-one-model-backed-decision-must-answer)).
- A timed-out invocation records the timeout, leaves quality and policy effect unevaluated, and still records how the job ended ([job records](../evaluation/features/job-records/README.md#what-one-model-backed-decision-must-answer)).

### Data adequacy

- The data-adequacy audit asks whether the exact data a consumer is about to use can carry the claim about to be made ([data audit](../policy/data.md#the-data-adequacy-audit)).
- It is rerun whenever a schema, renderer, label set, calibration, scene distribution, action representation, or observed failure changes ([data audit](../policy/data.md#the-data-adequacy-audit)).
- A declared source that cannot be opened at its recorded revision is `SOURCE_UNVERIFIABLE` ([data audit](../policy/data.md#the-data-adequacy-audit)).
- A sample the filter removed is counted and reported, never silently dropped ([data audit](../policy/data.md#the-data-adequacy-audit)).
- A field a producer can set to the passing value is not a measurement ([data audit](../policy/data.md#the-data-adequacy-audit)).
- The audit checks revisions, schema/units/frames/timestamps/calibration/ids, labels and ambiguity, split separation, isolation of the policy qualification splits, operating-domain coverage, temporal continuity, agreement between render/geometry/dynamics/job specification/runtime events/counted attempts, volume and diversity, downstream decisions, and the latest error clusters ([data audit](../policy/data.md#the-data-adequacy-audit)).
- Failure codes: `SOURCE_UNVERIFIABLE`, `SOURCE_COVERAGE_INADEQUATE`, `LABEL_OR_TRUTH_INVALID`, `SCHEMA_OR_PLUMBING_INVALID`, `CALIBRATION_OR_FRAME_INVALID`, `TEMPORAL_ALIGNMENT_INVALID`, `SPLIT_LEAKAGE`, `DIVERSITY_INADEQUATE`, `TASK_EVIDENCE_INADEQUATE`, `STATISTICAL_POWER_INADEQUATE` ([data audit](../policy/data.md#the-data-adequacy-audit)).
- An inadequate audit stops downstream work; the repair happens at the earliest owning source ([data inadequate](../policy/data.md#when-the-data-is-inadequate)).
- Not repairs: filtering difficult examples, filling a missing input with oracle truth, hand-editing generated data, hard-coding a seed/scene/camera/pane/route/ label/answer, narrowing the operating slice after failures without changing the PRD and plan first, training on held-out seeds, selecting a checkpoint on policy qualification data, counting repeated views as scene diversity, recording a label/calibration/missing-condition defect as ordinary uncertainty ([data inadequate](../policy/data.md#when-the-data-is-inadequate)).

### Current evaluation status

- Evaluation exists as contracts: job record, episode trace, the three readers, policy qualification and challenge sets, counted job attempts ([status](../development-context.md#where-the-work-stands)).
- No policy qualification run exists.
- No owner acceptance exists.
- The model-backed policy is not started.
- The current model-program input audit fails with 24 findings: 14 `SOURCE_MISSING` and 10 `DIVERSITY_INADEQUATE` ([input audit](../policy/experiments/2026-10-30-model-input-audit.md#outcome)).
- The audit digest is `db3f0ecf771688c7cd48c65ba06d10e761988ecaabbef4939bff771940e18353` for the report; the program digest is `6c96664ec848bd613e68fcacd119b583acfa0dda975374cbe7744d00e67842b2`; the source catalogue digest is `29ab341e33f2dd853812cc03ca40563c1a5145fb83b49ea5d1f18a842baf4112` ([input audit](../policy/experiments/2026-10-30-model-input-audit.md#outcome)).
- The real-model probes are **not run**; no weights revision, model provider, licence, latency, or cost figure is recorded ([probes](../policy/experiments/2026-10-30-real-model-probes.md#failures-and-limits)).
- Why not: a probe today would run on data that cannot support the claim; the pane-selection fixtures are excluded for six reasons ([probes](../policy/experiments/2026-10-30-real-model-probes.md#why-it-has-not-run)).
- The working latency envelope is `400` to `700 ms` per call, an owner estimate dated 2026-10-31; the probes replace it with a measured distribution ([probes](../policy/experiments/2026-10-30-real-model-probes.md#question)).
-->

## VIII. Preliminary Measurements

<!--
### Simulator benchmark: the headline table

Source: [MuJoCo CPU benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md). Machine: Dell Latitude 5410, Intel i5-10210U (4 cores, 8 threads), integrated Intel UHD graphics, no discrete GPU, Linux.

| Measure | Genesis (recorded) | MuJoCo |
| --- | ---: | ---: |
| Collidable and visual-only scene objects | 509 rigid, 1,645 visual-only | 506 static plus 5 dynamic, 1,621 visual-only |
| Scene build or compile | 98.7 to 220.6 s | **7.4 ms**, with 1.3 s of scene generation |
| Stepping, times real time | 0.837 | **7.1** driving at a finer 2 ms step |
| Peak memory | 7.5 to 7.9 GB | **129 MB** for the whole process |
| Whole diagnostic run | 228 s | **9.8 s**: generation, compile, probes, and 40 simulated seconds |

- The hypothesis held on every count: compile fell from minutes to milliseconds, stepping went from below real time to 4.5 to 15 times real time on CPU with contact, memory fell by about 60 times, and four concurrent processes ran without a measurable slowdown ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#outcomes)).
- Seed 811, `dublin-street-close`, like-for-like table is the one above.
- The automatic cleaning placement found no valid brush pose on seed 811, so its clean phase is not a brush-contact measurement ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#like-for-like-seed-811-dublin-street-close)).
- Seed 801, `dublin-operable-windows`: 622 static colliders, 5 dynamic bodies, 128 visual-only scene objects, 101 by 101 height field at 0.5 m ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#a-real-scene-with-brush-contact-seed-801-dublin-operable-windows)).
- The brush presses on `house.window.front.centre-east.pane.column.1`; the top tuft row stays in contact throughout; the head bears on both real mullions, which are 388 mm apart against a 420 mm head ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#a-real-scene-with-brush-contact-seed-801-dublin-operable-windows)).
- Timestep table: 2 ms -> compile 5.3 ms, drive 6.2x, clean 4.5x, contacts mean 42.8 / max 47; 3.3 ms -> 5.3 ms, 10.5x, 7.6x, 42.2/47; 5 ms -> 4.4 ms, 15.2x, 11.9x, 41.2/47; 2 ms with 4 processes -> 4.4–4.7 ms, 6.4–6.6x each, 5.4–5.5x each, 42.8/47 ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#a-real-scene-with-brush-contact-seed-801-dublin-operable-windows)).
- Repeated runs and all four parallel processes produced identical final-pose hashes ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#a-real-scene-with-brush-contact-seed-801-dublin-operable-windows)).
- Three further profiles (`dublin-reference-01`, `tralee-mature-tree-avenue`, `rear-family-clutter`) compiled in 4.4 to 6.9 ms and drove at 5.1 to 7.9 times real time with up to 84 contacts; their automatic clean poses were invalid, so only drive and compile numbers count ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#a-real-scene-with-brush-contact-seed-801-dublin-operable-windows)).
- Synthetic sweep: URDF mast 2 ms -> compile 3.5–4.0 ms, drive 9.1x, clean 4.1x; 3.3 ms -> 3.8 ms, 14.4x, 6.5x; 5 ms -> 3.5 ms, 19.9x, 9.2x; 26-segment beam 2 ms -> 5.1 ms, 6.1x, 4.0x; heavy scene 657 geoms, 300 meshes of 2,000 vertices, 2 ms -> 65 ms, 6.0x, 3.5x ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#synthetic-sweep)).
- The 26-segment beam diverged at a 3.3 ms step; it needs the 2 ms step ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#synthetic-sweep)).
- Ground cost: at rest the full scene costs 3.59 ms; every ground slab removed 3.58 ms; height field and robot only 1.22 ms; plane and robot only 1.23 ms; full scene at 0.1 m height field 3.88 ms ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#what-the-ground-costs)).
- At rest a height field and a plane cost the same within 0.01 ms; the ground slabs cost nothing measurable; the 511 non-ground scene objects cost 2.37 ms; a 25-fold finer height field adds 0.29 ms ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#what-the-ground-costs)).
- The terrain is not the computational load; the objects are, and the mesh-heavy 3.5x row is the relevant upper bound if objects become meshes ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#what-the-ground-costs)).
- Visual stability: drive rolls along the footpath, climbs the raised lawn edge with a peak tilt of 21 degrees that settles near 11 degrees, and stops against the brick gate pier; clean holds still with a peak base speed of 0.06 m/s and a height that varies by 1 cm ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#visual-stability)).
- Re-inspection on 2026-10-31 put the drive stop on a ground slab edge rather than the pier, and the run in "What the ground costs" rears and falls over at 1.35 m ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#visual-stability)).
- Rendering: basic OpenGL flat colours 6.8 ms median frame, Filament 11.5 ms; 1K textures 8.6/14.4 ms; 1K + detail meshes 9.8/15.5 ms; 2K + detail 11.6/14.6 ms; peak memory 0.23–1.28 GB ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#camera-rendering)).
- Sustained 5 simulated-second drive at 25 fps, 640 by 480, physics 2 ms: 1K textures physics 1.26 s, rendering 2.94 s, loop 4.2 s, encode 1.4 s, total 6.3 s, median frame 22.2 ms, peak memory 945 MB; 256 px total 5.7 s, median frame 19.5–20.3 ms, peak 719 MB ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#camera-rendering)).
- Rendering every frame kept pace with real time: simulation plus a 25 fps camera ran at about 1.2 to 1.4 times real time, and frame time did not drift ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#camera-rendering)).
- Texture resolution barely changed frame time at 640 by 480; view content drove cost, not textures ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#camera-rendering)).

### Production-scene measurement

Source: [MuJoCo production-scene compile and step measurement](../simulation/experiments/2026-11-01-mujoco-production-scene.md). Seed 801, profile `dublin-operable-windows`, whole generated residential scene and canonical `p0_robot.urdf`.

| Quantity | Value |
| --- | ---: |
| Scene generation, simulator-neutral | 0.18 s |
| Scene and robot build into `MjSpec` | 0.34 s |
| Compile | 0.007 s |
| Bodies | 66 |
| Geoms | 846 (612 static, 129 visual, 5 dynamic scene objects) |
| Degrees of freedom | 83 (53 robot) |
| Terrain height samples | 101 by 101 |
| Terrain regions declared by the scene | 11 |
| 100 control ticks | 0.183 s, about 5.5 times real time |

- Flat-ground robot alone: 0.13 s build, 61 bodies, 98 geoms, 53 DOF ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#what-was-measured)).
- A 0.20 m/s forward actuator command for 1.0 s moved the chassis 0.2015 m along +x and 0.00006 m laterally ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#motion-checks)).
- A +0.30 rad/s turn produced a positive yaw ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#motion-checks)).
- A repeated reset and 40 drive ticks produced an identical `qpos` hash ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#motion-checks)).
- A single mast target on the pane reached within about 1 mm, with 20 mm of measured tuft compression ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#motion-checks)).
- Failure found: outrigger legs do not reach the support plane with the URDF's 0.3 m stroke, and a rigid position-controlled leg cannot preload the ground; the build adds spring foot pads, a parking brake, and an outrigger anchor, and the support loads are still under-modelled, so the executor records a declared support oracle truth beside the measured loads ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#failures-found)).
- A full cleaning pass is not accepted ([production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md#failures-found)).

### Planning cost

Source: [development context](../development-context.md#what-is-measured-and-what-it-was-measured-on).

- `plan_working_position` takes about `0.35 s` per call after `efb6343d` made the search one batch of array operations ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- Before that change the same search took `49.2 s` over 12,245 mast pose solves, with 3.43 million scalar `MastKinematics.brush_point` calls of about `15 µs` each ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- It tries 49 stand-offs (`-4.0` to `+0.8 m` in `0.1 m` steps) ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- At each stand-off it samples the pane every `2 cm` up from the sill, solving the mast pose by an iterative Newton method from several starting poses (up to 40 iterations, numerical Jacobian of 4 evaluations each) ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- Probe builds take about `1.5 s` each and the stroke plan about `0.3 s` ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- The review's `P`, `Y`, and `G` pay this every press, and `plan_supported` pays it once more for a stand-off that then fails outrigger preparation ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- Navigation ADR 03 decides the position is searched, but no document decides the search grid or the mast pose solver; both arrived with the code ([planning cost](../development-context.md#what-is-measured-and-what-it-was-measured-on)).

### Mast kinematics and deflection

- Mast static deflection under the reference head, contact, hose, and lateral loads matches a closed-form carbon-tube reference at `0.1127 m` ([measured](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- That is a check on the mechanism description, not on a physical mast ([measured](../development-context.md#what-is-measured-and-what-it-was-measured-on)).
- The measured mast kinematics used to hold the elevation pivot at one point of the world frame while the turret turned ([development context](../development-context.md#where-the-work-stands)).
- The trunnion stands `0.139 m` from the yaw axis, so the pivot swings on that circle; a fixed point is wrong by `21.7 mm` at `0.18 rad` and `59.4 mm` at `0.5 rad` ([development context](../development-context.md#where-the-work-stands)).
- The kinematics turn the pivot now; what remains between the kinematics and the measured tip is the boom's own bend and weight: `4.9 mm` at a stile's yaw and `10.6 mm` at `0.5 rad` ([development context](../development-context.md#where-the-work-stands)).

### Brush-pose channel

- The optical channel recovers the simulator's head position and its pivot-referenced deflection on the `3.0 m`, `0.8 rad` case ([proven](../development-context.md#what-is-proven)).
- The simulated projection is exact, so the measured residual is at the micrometre scale there, while the estimator reports the conservative `2.9 mm` gap bound the `1.0 px` centroid precision implies ([proven](../development-context.md#what-is-proven)).
- The cleaning run closes on it and records `brush_pose_channel`; the test's bounds are `2 mm` and `20 mm` ([proven](../development-context.md#what-is-proven)).

### Caster yaw transient

Source: [Passive-caster yaw transients under the manual drive](../simulation/experiments/2026-11-03-caster-yaw-transient.md).

- `0.20 m/s` with `+0.30 rad/s` turns `0.611 rad` in `2.0 s`, `0.306 rad/s` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-held-curve-reaches-the-target-the-onset-does-not)).
- During the first `0.3 s` the measured yaw rate peaks at `+0.655 rad/s` before it settles near `0.30 rad/s`; the two swivel angles swing through `0.4` to `0.7 rad` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-held-curve-reaches-the-target-the-onset-does-not)).
- A reversal of the yaw target at speed peaks at `+0.71` and `-0.73 rad/s` against the `0.30 rad/s` target ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-held-curve-reaches-the-target-the-onset-does-not)).
- After `2.0 s` of `W`+`D`, an `S`+`A` phase: `0.2 s` -> `-0.057 rad`, `+0.001 m`, `-0.012 m`; `0.4 s` -> `-0.070 rad`, `-0.026 m`, `-0.013 m`; `0.6 s` -> `-0.003 rad`, `-0.068 m`, `+0.003 m`; `1.0 s` -> `+0.119 rad`, `-0.149 m`, `+0.024 m`; `2.0 s` -> `+0.420 rad`, `-0.358 m`, `+0.033 m` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-short-reverse-turn-turns-the-old-way)).
- The `S`+`D` control at the same durations measures `-0.057`, `-0.118`, `-0.179`, `-0.300`, and `-0.602 rad` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-short-reverse-turn-turns-the-old-way)).
- The first `0.2 s` of `S`+`A` and `S`+`D` are identical, because both wheel targets move the same way; the angular key has no effect until the first wheel reaches its own setpoint ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-short-reverse-turn-turns-the-old-way)).
- The yaw the rear-wheel targets ask for crosses zero `0.40 s` after the target changes; the measured yaw crosses zero at `0.33 s`, then peaks at `+0.423 rad/s` at `0.60 s` against the `0.30 rad/s` target ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#the-ramp-and-the-caster-cross-zero-at-different-times)).
- The caster enters the phase at `-0.400` and `-0.843 rad` from the `W`+`D` turn and spends the phase swinging to about `-3.5` and `-3.7 rad` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#the-ramp-and-the-caster-cross-zero-at-different-times)).
- A `0.2 s` turn tap measures `0.084 rad` of heading; the kinematic wheel differential asks for about `0.048 rad`; the `0.1 s` tap measures `0.032 rad`, the `0.3 s` tap `0.106 rad`, the `0.5 s` tap `0.166 rad` ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#a-tap-turns-further-than-the-wheel-differential-asks)).
- Meaning: the yaw the machine delivers is not a function of the current velocity target alone; the per-wheel ramp keeps the old differential for about `0.4 s`, and the passive caster's swivel angle is not in the runtime state snapshot ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#what-it-means)).
- A held key converges, a tap or a reversal inside the swing does not ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#what-it-means)).
- Limits: flat plane, seed 41, standard mechanism, no added mass; the generated residential scene is not part of this measurement; no tyre force and no yaw-rate loop ([caster](../simulation/experiments/2026-11-03-caster-yaw-transient.md#limits)).

### Seed 801 support and reach failures

Source: [development context](../development-context.md#where-the-work-stands).

- At seed `801` on `house.window.front.centre-east`, at a `+0.40 m` stand-off, the front planter stops the left outrigger at `0.164 m`, below its `0.24 m` interlock ([dev context](../development-context.md#where-the-work-stands)).
- At `+0.20 m` both outriggers deploy, but the loaded mast reaches the `1.047 rad` elevation stop with the top-frame waypoint still `0.14 m` short ([dev context](../development-context.md#where-the-work-stands)).
- At `+0.30 m` the top pass stops against the lintel: `cleaning_head`, `tuft_2_5`, and `tuft_3_5` are in contact with `house.window.front.centre-east.lintel`, and the stroke refuses ([dev context](../development-context.md#where-the-work-stands)).
- The reported `reachable_upper_y_m` of `1.53 m` is measured on the unloaded kinematics and checks the boom line, not the bed's tip envelope, so it is optimistic on both counts ([dev context](../development-context.md#where-the-work-stands)).
- At the same position the reachable floor is `0.262 m`, and the plastic bottom rail's lane sits at `-0.055 m`, below it: the plan emits no bottom-rail stroke, records the region best-effort, and `frame_pass_complete` is false ([dev context](../development-context.md#where-the-work-stands)).
- The stiles and mullions are swept from the floor up, and the east stile's lowest waypoint still misses joint travel by `0.067 m` ([dev context](../development-context.md#where-the-work-stands)).
- The bed meets the pane at an angle, and the angle sets the press; the mast has no wrist, so the quarter cylinder carries the working elevation band ([dev context](../development-context.md#where-the-work-stands)).
- On the seed `801` stile the measured presentation runs `35` to `58` degrees from the pane normal, against the `5` degrees the brush table calls `maximum_tilt_rad` ([dev context](../development-context.md#where-the-work-stands)).
- The design `0.010 m` press needs a gap of `0.047` to `0.055 m` along that stroke; the tracked loop reaches `0.040` at the top waypoints but leaves `0.052` to `0.063 m` at the rest ([dev context](../development-context.md#where-the-work-stands)).
- Two waypoints seat at `19` to `20 mm` of compression; the others hold `0` to `3 mm` and stay uncredited on `CARRIED` ([dev context](../development-context.md#where-the-work-stands)).
- Where the press does land, the bed is wedged and the in-plane error stops converging (`35` to `51 mm`), so those waypoints fail `ON_PLAN` ([dev context](../development-context.md#where-the-work-stands)).
- A window cleaner cleans downward or side to side; up is only a return ([dev context](../development-context.md#where-the-work-stands)).
- The pane coverage bands currently sweep upward because a loaded downward pass asks the extension axis to retract, which it cannot do; that is a mechanism workaround, not the intended direction ([dev context](../development-context.md#where-the-work-stands)).
- Credit and measurement are not yet the area the brush covers: a pass is judged by `ON_PLAN` on a single carrier point against a `0.020 m` margin, and the point is the mean of every tuft tip, which the convex bed puts about `0.081 m` behind the tangent point ([dev context](../development-context.md#where-the-work-stands)).
- At a `45` degree presentation the measured point reads roughly `100 mm` from the commanded boom-axis point even when the joints sit at the commanded pose ([dev context](../development-context.md#where-the-work-stands)).
- `swept_fraction` exists and is truthful; the waypoint gate in front of it is not ([dev context](../development-context.md#where-the-work-stands)).
- The press is not yet preloaded: nothing sets a floor above the head's wobble, and the wobble and restitution of the mast and bristles have not been measured ([dev context](../development-context.md#where-the-work-stands)).
- The frame strokes also ran into the wall returns: the reveals stand `60 mm` in front of the frame face and the lintel `250 mm`, so a `0.38 m` bed centred on a `110 mm` stile reaches across the reveal, and the top pass ran under the lintel ([dev context](../development-context.md#where-the-work-stands)).
- Moving the stiles inboard to `u = 0.160` and `1.152` and lowering the top pass to `v = 1.440` keeps the head's box clear in the pane plane and leaves the bed's end tufts `96 mm` into the stile ([dev context](../development-context.md#where-the-work-stands)).
- That placement is necessary but not sufficient: the head still touched the lintel for `1871` ticks and `reveal.west` for `144` ticks, because the in-plane tracking error at a stile waypoint is larger than the clearance between the member and the return ([dev context](../development-context.md#where-the-work-stands)).
- The contact is also why the press never seats: actual tuft compression peaked at `0.6 mm` while the carrier-gap channel reported up to `24.6 mm`, because the head rested on the lintel instead of the pane ([dev context](../development-context.md#where-the-work-stands)).
- A 30 mm plan clearance did not remove the contact (`1480` lintel ticks, `93` reveal ticks) ([dev context](../development-context.md#where-the-work-stands)).
- A measured wall contact is a failure ([dev context](../development-context.md#where-the-work-stands)).

### Contact-solver failure

Source: [MuJoCo backend: scene contact is not configured](../simulation/backend-mujoco.md#scene-contact-is-not-configured).

- `p0-scene-physics-v1` copied MuJoCo's default contact softness into every material and flipped the sign of `solref`, so `(-0.02, -1.0)` meant `0.02 N/m` and `1 N·s/m` ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- Every `STATIC_COLLIDABLE` box behaved as if absent; the head passed into window members and the robot through the building on a run that looked merely badly framed ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- A `1 kg` sphere falls through a plane carrying that pair and reaches `5.09 m` below it in `4.0 s` of simulated time ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- Measured on seed 801 with `clean_window`: the cleaning head pressed `24.1 mm` into a window-frame member, the outrigger leg sat `70.9 mm` inside a scene member, and the bicycle rested `149.9 mm` into one ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- The fix is deletion, not better numbers: `MaterialPhysics` keeps friction and density; the backend leaves MuJoCo's default contact in place ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- The default is the soft pair the table meant to write: the same `1 kg` sphere rests at `0.37 mm` penetration ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- The brush is the one part that declares its own contact pair, because its compliance is a mechanism requirement ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- Until the fix is implemented, no contact result from this backend is a mechanism result ([dev context](../development-context.md#where-the-work-stands)).
- The fix is specified but not implemented ([dev context](../development-context.md#where-the-work-stands)).

### Wheel traction and drive

- MuJoCo's contact uses one friction coefficient for both tangent directions ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- A four-wheel skid steer needs the opposite: grip along rolling, give way sideways ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- With isotropic `μ = 1.0`, a `0.30 rad/s` target reaches `2.2°/s` against the `18°/s` that `1.5 rad` in `5.0 s` needs ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- All four wheels touch, reach their `±0.825 rad/s` targets, the servo uses under `1 N·m` of its `35 N·m`, the yaw inertia is `1.32 kg·m²`, and the net yaw moment from contacts stays inside `±4 N·m` ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- The measured rate tracks wheel slip: `2.2`, `5.7`, `13.1`, and `29.7°/s` at 1, 2, 4, and 8 times the kinematic wheel rate ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- A tyre force was prototyped and is not part of the backend: the curve and in-place pivot break into a `-2.7 rad/s` transient, and the force law needs a `0.5 ms` substep ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- The simulated drive is differential with a swivelling front pair ([drive ADR 06](../simulation/hardware-definition/ADR.md#06-the-simulated-drive-is-differential-with-a-swivelling-front-pair)).
- The built mechanism drives only the rear pair; the front pair is a passive caster with a `0.04 m` trail and a `0.63 m` track against the rear `0.55 m` ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- Every wheel is built with a rounded tread ellipsoid of the same radius and width in place of the flat cylinder; the rounded contact is what lets the turn through ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- At seed 41 on the flat plane, `0.15 m/s` with `+0.30 rad/s` reaches `1.479 rad` in `5.0 s`, and `0.20 m/s` for `2.0 s` travels `0.402 m` ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- At seed 41, `0.20 m/s` with `0.30 rad/s` turns `0.611 rad` in `2.0 s`, `0.306 rad/s` ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- The wheel target is walked toward its actuator command at `10 rad/s²`, so the first tick does not pitch the rigid chassis enough to lift a caster ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- The backend uses neither the tyre force nor a yaw-rate loop; the two swivel joints are not in the snapshot and no actuator command carries their angle ([traction](../simulation/backend-mujoco.md#wheel-traction)).
- The wheel-motion acceptance measures a `2.0 s` displacement and a `5.0 s` heading, so it does not see either transient ([traction](../simulation/backend-mujoco.md#wheel-traction)).
-->

## IX. Negative Results and Threats to Validity

<!--
### No acceptance

- As of 2026-11-01 the owner has not watched a recorded run and recorded a verdict for any case in any feature's `verification.md` ([no acceptance](../development-context.md#no-acceptance-has-happened)).
- No acceptance has ever happened for real ([no acceptance](../development-context.md#no-acceptance-has-happened)).
- Earlier statements that a case was "accepted" were agents reporting their own runs as if they were owner verdicts; they are false positives and carry no weight ([no acceptance](../development-context.md#no-acceptance-has-happened)).
- A green test, a recording, a plan, and a report are not acceptance ([no acceptance](../development-context.md#no-acceptance-has-happened)).
- The only acceptance verdict is an owner verdict kept with the output, and no such verdict exists ([no acceptance](../development-context.md#no-acceptance-has-happened)).

### What is built but not accepted

- Runtime and actuator command path: built ([status](../development-context.md#where-the-work-stands)).
- Safety and stability: built ([status](../development-context.md#where-the-work-stands)).
- Reference policy: built as a fixed-rule planner: window order, cleaning path, and navigation against the job specification; no motion-backed acceptance has passed for any of them ([status](../development-context.md#where-the-work-stands)).
- Scene generation: built: residential scene specification, one terrain height map, OpenUSD export with sidecar, imported-asset preparation, review harness ([status](../development-context.md#where-the-work-stands)).
- Evaluation: built as contracts: job record, episode trace, three readers, policy qualification and challenge sets, counted job attempts ([status](../development-context.md#where-the-work-stands)).
- Articulated robot: **built, not accepted**; simulator builds the versioned URDF with four collidable wheels; rear pair driven through axle velocity actuators; front pair on passive swivels with rounded tread contact; mast, outriggers, brush, cameras built; wheel-motion test passes; articulation, brush, and passive-bending cases not accepted ([status](../development-context.md#where-the-work-stands)).
- MuJoCo backend: **built, not accepted**; builds URDF and generated scene, resets settled, steps, observes, drives from keyboard, executes a whole-window plan; mechanism, cleaning, and navigation cases not accepted ([status](../development-context.md#where-the-work-stands)).
- Brush pose channel: **built, not accepted**; camera measures position and shape; head orientation from head inertial unit; constellation is a translation solve; head group is four coplanar markers on the bottom face; section markers pinned at section exits; estimator bounds the solve at `1.0 px` centroid, with `0.1 px` as the stretch; simulator projects exact centroids and supplies camera and head orientations from the mechanism's own frames, standing in for the inertial units; camera does not turn in the simulator, so measured-direction path is not exercised; estimator spends the direct head-group bound rather than section-shape fusion; marker bench is P2 ([status](../development-context.md#where-the-work-stands)).
- Scene content: **not accepted**; no batch of 3D scene objects has passed its review; earlier schematic reviews are not scene measurements ([status](../development-context.md#where-the-work-stands)).
- Policy-ready data handoff: **in progress, nothing accepted**; scene validation, policy observation binding, reader separation, and raw episode recording exist as contracts behind the runtime contract ([status](../development-context.md#where-the-work-stands)).
- Prediction-origin contracts: **not started** ([status](../development-context.md#where-the-work-stands)).
- Model-backed policy: **not started**; no weight, dataset, or capability has been measured ([status](../development-context.md#where-the-work-stands)).

### The one rule until the robot moves

- Until the articulated robot moves through contact on the P0 simulator backend, no policy result counts as robot execution ([rule](../development-context.md#where-the-work-stands)).
- Contract, scene, generator, and fake-environment work may continue; none of it may be reported as a robot doing a job ([rule](../development-context.md#where-the-work-stands)).

### Assumptions not verified

- Side access clear width: `0.8 m`; a hypothesis until representative Irish and UK gates and paths are measured ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Mast mass: `4.5 kg` design, `1.5 kg` unpowered reference; section breakdown and mass at each extension unknown ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Cleaning head mass: `350` to `500 g` brush plus mount, hose, and retained water; not assembled or weighed ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Chassis mass target: under `10 kg` dry, about `20 kg` wet, mast excluded; a P2/P3 mass-reduction target, not the P0/P1 machine ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Chassis mass P0/P1: `22.773 kg` dry plus a `9.98 kg` tank, one component list; masses are study arithmetic, not a scale measurement ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Water use: `1.0` to `1.5 L/min`; planning figure ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Onboard tank: `10 L` candidate, chosen to fit the mass target, not measured ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Battery runtime: 4 hours; a target ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Wind limits: Dublin non-winter, lateral gusts; no measurement at a real job site; the limit is a simulation input ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- House-to-road grade: near level to `30` degrees within `1.5 m` of elevation; a scene range derived from typology research, not a survey ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Price and subscription: about `$4,000` and about `$2,500` per month; a business hypothesis ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Physical dynamics: simulator parameters; not calibrated against hardware; transfer is P2 ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- Brush pose detection chain: every marker found, no false marker, and a `1.0 px` centroid precision the estimate is bounded at; the ideal chain the simulator and estimator share; the marker bench and real detection chain are P2 ([assumptions](../development-context.md#what-is-assumed-not-verified)).

### Gaps and risks

- The robot can drive but cannot yet prove the cleaning mechanism; wheel-motion covers travel and stopping through contact; mast, outrigger, brush, and passive-bending cases are not accepted ([gaps](../development-context.md#gaps-and-risks)).
- The backend migration is unfinished: MuJoCo is the only simulator, but the mechanism re-proof, first motion-backed cleaning and navigation acceptance, and scene loading stage wait on measured acceptance ([gaps](../development-context.md#gaps-and-risks)).
- Scene content is behind: the generator produces structure; the scene-object families and the review that accepts them are not delivered ([gaps](../development-context.md#gaps-and-risks)).
- The policy is oracle-backed: every belief-state field the policy reads is supplied by the job specification or a fixed rule; nothing is measured against a model-backed prediction ([gaps](../development-context.md#gaps-and-risks)).
- Data adequacy is unproven at the consumer: the common data audit passes on the sources it was run against; no consumer-specific audit exists because no consumer dataset exists ([gaps](../development-context.md#gaps-and-risks)).
- The policy qualification bar is far away: it needs an accepted scene set, an accepted robot, accepted policy-ready data, and a model-backed policy that has never been measured ([gaps](../development-context.md#gaps-and-risks)).
- Physical parameters are guesses: stability, wind, and cleaning force rest on estimates with wide uncertainty ([gaps](../development-context.md#gaps-and-risks)).
-->

## X. Discussion

<!--
### Design rationale to argue

- The long-reach contact task is a poor fit for end-to-end action streaming: the mast has to press glass within a millimetre-scale gap while carrying metres of lever, and a model-backed policy cannot be the authority for that motion ([cleaning ADR 01](../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)).
- The task is a good fit for a composition: learned judgement where the scene is ambiguous, deterministic control where the geometry and safety are known ([policy ADR 03](../policy/ADR.md#03-the-policy-composes-task-specific-model-backed-predictors)).
- The runtime separation makes the safety argument independent of the policy quality; a worse policy should produce more failures, not less safety ([runtime](../runtime/architecture.md#context)).
- The evaluation protocol is part of the contribution because a robotics paper can otherwise hide a weak operating slice in an aggregate rate ([evaluation](../evaluation/architecture.md)).
- The simulator choice is a workload argument, not a generic "MuJoCo is faster" claim: four large heterogeneous scenes on CPU, not thousands of GPU-batched scenes ([simulation context](../simulation/architecture.md#context)).
- The ground robot avoids attachment, gondolas, and high-rise access, which is the gap between the facade-robot literature and ordinary residential work ([operating domain](../prd.md#operating-domain)).
- The water-fed brush and rinse are the trade's own process, so the paper does not have to invent a cleaning end effector ([head](../hardware/mechanism.md#cleaning-head)).

### Tradeoffs to name

- Ground robot vs climbing robot: no attachment and simpler deployment, but the mast length, stability, and wind become the hard constraints ([machine](#iii-problem-and-system-overview)).
- Four wheels vs tracks: efficient on paving and tarmac, weaker on mud, gravel, wet grass, and uneven ground ([chassis](../hardware/architecture.md#chassis)).
- Electric lead screw vs hydraulic/pneumatic elevation: simpler and self-locking, but the press force trades against stroke and speed ([elevation](../hardware/mechanism.md#elevation)).
- Fixed-rule execution vs learned execution: reliable and inspectable, but it cannot adapt to arbitrary window geometry; the wider search and perception are P1 ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- One working position per face at P0 vs multiple positions at P1: simpler, but a face needing a lateral move is a skip ([workable face](../policy/architecture.md#the-workable-window-face-decision)).
- One-run policy qualification vs iterative tuning: reproducible, but expensive and final; a failed run becomes regression data ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).
- Passive supervision vs teleoperation: autonomy claim is meaningful, but any intervention that changes the outcome is a failure ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- Simulated rate vs physical readiness: cheap and reproducible, but not a claim about a real machine ([README](../../README.md)).

### Threats to validity

- Single laptop measurements; numbers belong to this machine and these revisions ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#configuration)).
- The benchmark loop is a minimal control loop, not the full runtime ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- Genesis figures are recorded runs, not a re-run on the same harness ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- Brush representation differs between the benchmark and the shipped brush, so brush-contact checks must be re-expressed and re-proven ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- Compliance is not tuned: a commanded 25 mm press produced only 0.5 to 1.0 mm of tuft compression on the five-section URDF mast because the elastic mast absorbed the rest; the 26-segment beam produced 6.4 mm ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- The base creeps under brush load: it slid 25 to 50 mm in 20 s, held only by the wheel velocity servo; no static friction or brake was represented ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- Camera rendering was measured separately from contact runs; the scene's real imported meshes were not mapped, only stand-in canopy meshes, and physics runs include no wind and no robot self-collision ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- Cleaning poses were automatic and valid on seed 801 only ([benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md#failures)).
- The scene is generated, not surveyed; typology is background ([scene reference](../simulation/scene/reference/README.md)).
- Physical dynamics are simulator parameters, not calibrated hardware ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- No physical cleaning quality is claimed; P0 validates the decision and execution contract in simulation ([CLN-008](../prd.md#cleaning)).
- No owner acceptance; a green test is not a job result ([no acceptance](../development-context.md#no-acceptance-has-happened)).
-->

## XI. Conclusion and Future Work

<!--
### What the paper can conclude

- The system design is coherent: a ground robot, a long-reach water-fed brush, a composed policy, a runtime authority, and a frozen-suite evaluation protocol.
- The simulator cost is not the bottleneck: MuJoCo compiles a representative scene in milliseconds and steps above real time with brush contact.
- The contact, reach, and perception failures are now specific and measurable, which is progress even though they are not solved.
- The evaluation protocol is ready as a contract, but it has no result yet.
- The next work is mechanism acceptance, scene content, data adequacy, model probes, and then the policy qualification run.

### Next steps by build order

- Fix scene contact configuration and the brush's contact pair ([contact](../simulation/backend-mujoco.md#scene-contact-is-not-configured)).
- Accept the articulated robot: wheel-driven travel, time-progressive articulation, brush compression and recovery, passive mast deflection and recovery ([hardware definition](../simulation/hardware-definition/README.md)).
- Accept the MuJoCo backend: mechanism, cleaning, and navigation cases ([status](../development-context.md#where-the-work-stands)).
- Complete scene content and the review that accepts it ([status](../development-context.md#where-the-work-stands)).
- Run the model-program input audit after the sources exist ([input audit](../policy/experiments/2026-10-30-model-input-audit.md)).
- Run the real-model probes and record weights, licence, latency, and cost ([probes](../policy/experiments/2026-10-30-real-model-probes.md)).
- Freeze the `EASY` policy qualification suite and run the P0 gate ([build order](../development-plan.md#the-build-order)).
- If P0 passes, build P1 scene breadth and perception, then the P1 gate, then the P2 reliability loop ([build order](../development-plan.md#the-build-order)).
- Only then consider a bench prototype, transfer calibration, a supervised field prototype, and an autonomous field trial ([build order](../development-plan.md#the-build-order)).

### Sentence-level conclusions to adapt

- "The contribution is the apparatus and the architecture, not a success rate."
- "The measurements show that simulation is cheap enough to be the iteration substrate; they do not show that the policy completes jobs."
- "The failures are informative: the mast can reach the pane but not yet hold the press, and the drive can move but not yet prove a turn."
- "The evaluation protocol is designed so that a future 90 % claim can be checked, not so that a current 90 % claim can be made."
- "The next paper can report a rate; this one reports the conditions under which that rate will mean something."
-->

## Appendix A. Figures and Tables

<!--
### Existing figures

- `figures/chassis_concept_draft.png`: early chassis concept drawing with a rotating top and base assembly, wheel positioning, camera location, and dimensions, excluding the water-fed pole mount ([old manuscript](window-cleaner-paper.tex)).
- `figures/mast_angle_guidance_cad_draft.png`: rough CAD draft of the mast angle guidance arrangement on the wheeled base; the old caption says "slightly broken due to recent changes" ([old manuscript](window-cleaner-paper.tex)).
- `figures/robot_cleaner_residential_concept.jpg`: AI-assisted image showing residential operation ([old manuscript](window-cleaner-paper.tex)).
- `figures/robot_cleaner_commercial_concept.jpg`: AI-assisted image showing commercial operation ([old manuscript](window-cleaner-paper.tex)).
- Use the CAD draft as a design illustration, not as a measurement; the AI images are illustrations, not evidence ([hardware images](../hardware/README.md#where-a-number-comes-from)).

### Missing figures worth drawing

- A system block diagram: sensors -> runtime -> policy -> actuator commands -> MuJoCo, with the three readers and the evaluator separated.
- A policy loop diagram: observation, belief state, slow, fast, proposal, authorization, execution, feedback, replan.
- A workable-window-face decision flow: support, stay/no-go, slope, tipping, stroke, clearance, coverage, then `WORKABLE`/`SKIP`/`DEFERRED`.
- A scene render from the MuJoCo backend: robot at a window, mast extended, outriggers deployed, with the pane and frame visible.
- A benchmark bar chart: Genesis vs MuJoCo compile, step rate, memory.
- A coverage diagram: credited swath `2√(2Rδ)` and the carrier path.
- A timeline: May 2026 concept -> Oct 2026 MuJoCo -> Nov 2026 mechanism measurements -> future policy qualification.

### Table candidates

- Table I: operating domain (height, sill, stand-off, access, slope, wind, water).
- Table II: machine parameters (footprint, reach, mass cases, battery, tank, cameras, outriggers).
- Table III: policy roles and fixed-rule layers.
- Table IV: runtime safety checks and reason codes.
- Table V: MuJoCo vs Genesis benchmark.
- Table VI: preliminary component measurements and their status.
- Table VII: evaluation tiers, suite size, quotas, and bar.
- Table VIII: claim status (proven, measured, assumed, not started, not accepted).
-->

## Appendix B. Terminology and Wording

<!--
### Terms to use

- `job completion`
- `job specification`
- `job record`
- `episode trace`
- `policy observation`
- `belief state`
- `estimated map`
- `workable window face`
- `working position`
- `cleaning pass`
- `pane coverage`
- `prediction origin`
- `policy proposal`
- `counted job attempt`
- `job condition quota`
- `policy qualification suite`
- `challenge set`
- `oracle truth`
- `simulated rate`
- `water-fed pole`
- `brush`
- `rinse`
- `outrigger`
- `mast`
- `pane`
- `window face` ([glossary](../glossary.md)).

### Terms to avoid or define first

- "2.5D" — in vision it means a depth map, in machining it means planar islands at different depths; a reader takes it as the wrong one ([cleaning map](../policy/architecture.md#the-cleaning-map-is-window-faces-and-regions)).
- "autonomous" without the PRD's intervention rule ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
- "accepted" unless an owner verdict exists ([no acceptance](../development-context.md#no-acceptance-has-happened)).
- "real-time" unless naming the rate; the control tick is `100 Hz` and the presentation is `30 Hz` ([timing](../simulation/simulation-loop/timing.md#two-rates)).
- "sim-to-real" unless naming the transfer work, which is P2 ([assumptions](../development-context.md#what-is-assumed-not-verified)).
- "cleaned" as a synonym for "covered"; pane coverage is a geometric measure, not dirt removal ([measurement](../evaluation/architecture.md#the-measurement-is-not-the-policys-claim)).
- "success rate" without the counted set, the suite, and the quotas ([qualification requirements](../evaluation/features/policy-qualification/requirements.md)).

### Definitions to quote or paraphrase

- Job completion: every window on the list is cleaned, skipped, or manually cleaned, and the job record says which ([glossary](../glossary.md#job-completion)).
- Cleaning pass: one traversal of a pane by the brush, from brush contact acquisition to retraction ([glossary](../glossary.md#cleaning-pass)).
- Workable window face: a face the policy will attempt because at least one feasible working position exists on the current estimated map ([glossary](../glossary.md#workable-window-face)).
- Estimated map: the robot's own estimate of the job site, built from observations and kept up to date as more arrive ([glossary](../glossary.md#estimated-map)).
- Job specification: the scene's own definition of what the job is, including target, expected-manual, and out-of-scope panes ([glossary](../glossary.md#job-specification)).
- Oracle truth: task answers held away from the policy: exact target, expected outcome, spawn transform, and which attempts count ([glossary](../glossary.md#oracle-truth)).
- Policy qualification: the one run that measures the policy's job completion rate against the bar its tier requires ([glossary](../glossary.md#policy-qualification)).
- Counted job attempts: attempts fixed from the job specification before the run; every failed, timed-out, prediction-origin-failed, and safely-incomplete attempt is included ([glossary](../glossary.md#counted-job-attempts)).
-->

## Appendix C. Corrections to the Earlier Manuscript

<!--
Do not copy these without correction.

- The earlier `.tex` says the simulator is Genesis and lists Genesis reasons: ease of setup, CPU/GPU, route planning, sensor diversity, programmatic environments. Current: MuJoCo is the only simulator; Genesis was removed ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- The earlier `.tex` describes "two spider-crane legs". Current: two front outriggers with load-sensed feet, deployed forward and outward ([support](../hardware/stability.md#support-legs)).
- The earlier `.tex` describes the vertical angle and horizontal angle of the water-fed pole as linear actuators. Current: yaw is a powered turntable; elevation is a lead-screw actuator; extension is the telescopic mast ([mechanism](../hardware/mechanism.md)).
- The earlier `.tex` says the pole can be up to 30 m decompressed. Current: about `6.5 m` reach, `1.5` to `2 m` contracted ([extension](../hardware/mechanism.md#extension)).
- The earlier `.tex` says the industry purifies 100 L overnight. Current: vehicle hose is primary; `10 L` onboard reserve; `1.0` to `1.5 L/min` ([water](../hardware/architecture.md#water-system)).
- The earlier `.tex` says "lateral wind requires as much as 5x torque increase". Current: `F = 0.5 · rho · Cd · A · v²`, `6/9/10 m/s` envelope, `68 N·m` at the elevation joint for `10 m/s` ([wind](../hardware/stability.md#wind-and-gust)).
- The earlier `.tex` opens with Tesla's 10 billion miles and delivery drones. Those claims are not sourced in this repository; omit or source them separately.
- The earlier `.tex` says "10 billion hours of video vs 120k frames of robotic operation". Not sourced here; omit or replace with the Open X-Embodiment and OpenVLA citations.
- The earlier `.tex` says "we demonstrate the applicability using a simulated environment". Current: no end-to-end demonstration; only component measurements ([status](../development-context.md#where-the-work-stands)).
- The earlier `.tex` lists evaluation metrics but does not define counted attempts, quotas, or the one-run rule. Current protocol adds all three ([evaluation](#vii-evaluation-protocol)).
- The earlier `.tex` has a 90 % target. Keep it as a target, not a result ([AUT-009](../prd.md#autonomy)).
- The earlier `.tex` uses the title "WindowCleaner: applying a robot towards window-cleaning tasks". The current paper can use a more precise title.
- The earlier `.tex` says "we intentionally omit the intricate design of the hardware". The current paper can include the machine because hardware documents now exist, but every number is a design target or study arithmetic, not a measurement ([hardware](../hardware/README.md#what-this-is)).
- The earlier `.tex` calls the work "autonomous or supervised" without the PRD intervention rule. Use "supervised autonomy" with the rule ([acceptance](../prd.md#the-software-only-policy-acceptance-ladder)).
-->

## Appendix D. Source Map

<!--
### Primary sources for the paper

- [Product requirements](../prd.md): problem, product, parties, domain, MVP, requirements, tiers, acceptance, out of scope, risks.
- [Development context](../development-context.md): what is built, proven, measured, assumed, and blocking.
- [Development plan](../development-plan.md): build order and what closes each step.
- [Policy architecture](../policy/architecture.md): closed loop, inputs, belief state, workable face, slow/fast, proposals, feedback, authority, failures.
- [Policy perception](../policy/perception.md): responsibilities and what each must report.
- [Policy data](../policy/data.md): sources, readers, splits, audit, inadequate data.
- [Evaluation architecture](../evaluation/architecture.md): job record, readers, freeze/run/count, independent coverage.
- [Policy qualification](../evaluation/features/policy-qualification/README.md): suite, quotas, one-run rule.
- [Job records](../evaluation/features/job-records/README.md): what one model-backed decision must answer.
- [Simulation architecture](../simulation/architecture.md): contracts, stages, flow.
- [MuJoCo backend](../simulation/backend-mujoco.md): build, contact, traction, guardrail, timing.
- [Scene architecture](../simulation/scene/architecture.md): generator, manifest, OpenUSD, validation, loading.
- [Scene reference](../simulation/scene/reference/README.md): Dublin and Tralee typology, background only.
- [Hardware architecture](../hardware/architecture.md): chassis, water, cameras, power, mass, transport.
- [Mechanism](../hardware/mechanism.md): mast, yaw, elevation, extension, head.
- [Stability](../hardware/stability.md): modes, wind, support, mass, tipping.
- [Brush pose](../hardware/brush-pose.md): optical channel and its bounds.
- [Sensors](../hardware/sensors.md): every camera, inertial unit, marker, load and actuator sensor.
- [Runtime architecture](../runtime/architecture.md): command path, checks, refusal, halt.
- [Testing](../general-architecture/testing.md): tiers, what a test proves, timeouts, data adequacy.
- [Stack](../general-architecture/stack.md): Python, MuJoCo, extras, CPU.
- [Rendering](../infrastructure/rendering.md): contract, profiles, what a render does not prove.
- [Record readers](../general-architecture/record-readers.md): policy/training/ evaluator separation.

### Experiment records

- [MuJoCo CPU benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md).
- [MuJoCo production scene](../simulation/experiments/2026-11-01-mujoco-production-scene.md).
- [Passive-caster yaw transients](../simulation/experiments/2026-11-03-caster-yaw-transient.md).
- [Model input audit](../policy/experiments/2026-10-30-model-input-audit.md).
- [Real-model probes](../policy/experiments/2026-10-30-real-model-probes.md).
- [Paired prediction-origin comparison](../policy/experiments/2026-10-30-paired-prediction-origin-comparison.md) — check whether it has a result before citing.

### Decisions worth citing by number

- [Simulation ADR 03: MuJoCo replaces Genesis](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend).
- [Simulation ADR 04: OpenUSD stays](../simulation/ADR.md#04-openusd-stays-as-the-scene-interchange-format).
- [Simulation ADR 07: specification is physics, OpenUSD is render](../simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render).
- [Simulation ADR 09: fixed control tick, physics substeps](../simulation/ADR.md#09-the-control-tick-is-fixed-and-physics-substeps-under-it).
- [Hardware ADR 07: working elevation band 30 to 80 degrees](../hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground).
- [Hardware ADR 10: wind envelope and reach trade](../hardware/ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it).
- [Hardware ADR 12: convex brush bed](../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face).
- [Hardware ADR 13: tipping margin per support edge](../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge).
- [Hardware ADR 15: structural elevation stop](../hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band).
- [Hardware ADR 17: machine measures its own tilt](../hardware/ADR.md#17-the-machine-measures-its-own-tilt).
- [Hardware ADR 18: one component list carries mass](../hardware/ADR.md#18-one-component-list-carries-the-machines-mass).
- [Policy ADR 01: prediction requests share one envelope](../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task).
- [Policy ADR 03: task-specific model-backed predictors](../policy/ADR.md#03-the-policy-composes-task-specific-model-backed-predictors).
- [Policy ADR 04: workable face is a policy decision](../policy/ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map).
- [Runtime ADR 01: workflow state and physical mode are separate](../runtime/ADR.md#01-workflow-state-and-physical-mode-are-separate-dimensions).
- [Runtime ADR 03: human and autonomous operators drive the same machine](../runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine).
- [Runtime ADR 04: command answered against measured machine](../runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine).
- [Runtime ADR 05: mast guardrail bounds press and keep-out](../runtime/ADR.md#05-the-mast-guardrail-bounds-the-press-and-keep-out-below-every-operator).
- [Cleaning ADR 01: mounted executor owns mast motion](../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion).
- [Cleaning ADR 06: contact bound is carrier clearance](../policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression).
- [Cleaning ADR 11: cleaning pass goes down or across](../policy/features/cleaning/ADR.md#11-a-cleaning-pass-goes-down-or-across-up-is-a-return).
- [Navigation ADR 03: working position is derived](../policy/features/navigation/ADR.md#03-the-working-position-is-derived-not-a-constant).

### Numbers to re-check before submission

- Every number in this file, against its linked owning document.
- Whether a later commit changed a number; this file is a snapshot at `8144a667`.
- Whether the `paired-prediction-origin-comparison` experiment has a result; the input audit excludes it today.
- Whether the scene content review has passed; development context says no.
- Whether the contact-solver fix has landed; development context says no.
- Whether any owner acceptance has happened; development context says no.
- The exact IEEE reference details for the facade-cleaning and VLA citations.
-->

## References

<!--
Build the IEEE reference list from the citation material in Section II and
Appendix D. Verify every entry before submission; do not invent volume, page,
or DOI details. Candidate entries:

[1] N. Elkmann, T. Felsch, M. Sack, J. Saenz, and J. Hortig, "Innovative
    service robot systems for facade cleaning of difficult-to-access areas,"
    in Proc. IEEE/RSJ Int. Conf. Intell. Robots Syst. (IROS), Lausanne,
    Switzerland, 2002, pp. 756–762.

[2] H. Zhang, J. Zhang, G. Zong, W. Wang, and R. Liu, "Sky Cleaner 3: A real
    pneumatic climbing robot for glass-wall cleaning," IEEE Robot. Autom.
    Mag., vol. 13, no. 1, pp. 32–41, Mar. 2006.

[3] M. A. V. J. Muthugala, M. Vega-Heredia, A. Vengadesh, G. Sriharsha, and
    M. R. Elara, "Design of an adhesion-aware façade cleaning robot," in Proc.
    IEEE/RSJ Int. Conf. Intell. Robots Syst. (IROS), Macau, China, 2019.

[4] A. Al Hulaibi et al., "SkyBot – A novel autonomous window cleaning drone,"
    in Proc. Int. Conf. Electr. Commun. Comput. Eng. (ICECCE), Dubai, UAE,
    2023.

[5] M. Ahn et al., "Do as I can, not as I say: Grounding language in robotic
    affordances," arXiv:2204.01691, 2022.

[6] A. Brohan et al., "RT-2: Vision-language-action models transfer web
    knowledge to robotic control," arXiv:2307.15818, 2023.

[7] Open X-Embodiment Collaboration, "Open X-Embodiment: Robotic learning
    datasets and RT-X models," arXiv:2310.08864, 2023.

[8] M. J. Kim et al., "OpenVLA: An open-source vision-language-action model,"
    arXiv:2406.09246, 2024.

[9] Gemini Robotics Team, "Gemini Robotics: Bringing AI into the physical
    world," arXiv:2503.20020, 2025.

[10] K. Black et al., "π0.5: A vision-language-action model with open-world
     generalization," in Proc. Conf. Robot Learn. (CoRL), 2025.

[11] K. Black, M. Y. Galliker, and S. Levine, "Real-time execution of action
     chunking flow policies," in Proc. Adv. Neural Inf. Process. Syst.
     (NeurIPS), 2025.

[12] E. Todorov, T. Erez, and Y. Tassa, "MuJoCo: A physics engine for
     model-based control," in Proc. IEEE/RSJ Int. Conf. Intell. Robots Syst.
     (IROS), Vilamoura, Portugal, 2012, pp. 5026–5033.

[13] M. Mittal et al., "Orbit: A unified simulation framework for interactive
     robot learning environments," arXiv:2301.04195, 2023.

[14] C. Li et al., "BEHAVIOR-1K: A human-centered, embodied AI benchmark with
     1,000 everyday activities and realistic simulation," arXiv:2403.09227,
     2024.

[15] C. Campos, R. Elvira, J. J. Gómez Rodríguez, J. M. M. Montiel, and
     J. D. Tardós, "ORB-SLAM3: An accurate open-source library for visual,
     visual-inertial and multi-map SLAM," IEEE Trans. Robot., vol. 37, no. 6,
     pp. 1874–1890, Dec. 2021.

[16] B. Mildenhall, P. P. Srinivasan, M. Tancik, J. T. Barron,
     R. Ramamoorthi, and R. Ng, "NeRF: Representing scenes as neural radiance
     fields for view synthesis," in Proc. Eur. Conf. Comput. Vis. (ECCV),
     2020.

[17] B. Kerbl, G. Kopanas, T. Leimkühler, and G. Drettakis, "3D Gaussian
     splatting for real-time radiance field rendering," ACM Trans. Graph.,
     vol. 42, no. 4, 2023.

[18] T. Cheng, L. Song, Y. Ge, W. Liu, X. Wang, and Y. Shan, "YOLO-World:
     Real-time open-vocabulary object detection," in Proc. IEEE/CVF Conf.
     Comput. Vis. Pattern Recognit. (CVPR), 2024.

[19] K. Weerakoon, A. Jagan Sathyamoorthy, M. Elnoor, A. Zore, and D. Manocha,
     "TOPGN: Real-time transparent obstacle detection using LiDAR point cloud
     intensity for autonomous robot navigation," arXiv:2408.05608, 2024.

[20] Genesis Authors, "Genesis: A universal and generative physics engine for
     robotics and beyond," 2024. [Online]. Available:
     https://genesis-embodied-ai.github.io/
-->
