# Architecture gap register

Status (2026-10-31): open. **Product scope.** The project is a master's thesis;
[the P2 split](../thesis/thesis-p2-split.md) says which of these 97 gaps matter for it,
and [the thesis audit](../thesis/thesis-audit.md) is the primary review. This register is
the future-work reference.

**97 gaps: 38 critical, 51 high, 8 medium**, found by
seven parallel architectural reviews of the product, autonomy, safety, physical
machine, data/ML, software platform, and simulation/evidence. This register is
the index; the evidence, options, and recommendation for each gap are in the
deep dive linked from its id.

This is not the document audit. The 70 mechanical bugs and 90 textual decisions
are in [bugs.md](../bugs.md) and [open-questions.md](../open-questions.md). A gap here
is a **missing architectural decision or component**, not a sentence that is
wrong.

## The twelve areas you forgot

In the order I would refuse to start a hardware programme without them:

1. **The safety case.** There is no hazard log, no severity classes, no safety
   goals, no safe state per hazard, no independence argument, no standards
   mapping, and no safety evidence beyond "the runtime refuses". The safety gate
   even takes its input from the adapter that executes the command
   ([SAFE-1](arch-safety.md#safe-1--there-is-no-hazard-analysis-no-safety-goals-and-no-safety-case),
   [SAFE-2](arch-safety.md#safe-2--there-is-no-safe-state-per-hazard-one-generic-halt-is-claimed-for-all-of-them),
   [SAFE-3](arch-safety.md#safe-3--the-safety-gate-has-no-independence-from-the-thing-it-gates)).
2. **Supervision as a system.** The product is sold as "a person watching",
   but there is no console, no view model, no latency budget, no escalation
   taxonomy, no handback protocol, and no record of who held authority
   ([PROD-2](arch-product.md#prod-2--a-person-watching-rather-than-driving-has-no-console),
   [AUTO-10](arch-autonomy.md#auto-10--the-supervision-boundary-escalation-handback-and-intent-are-undefined)).
   The acceptance rule also makes the supervisor's intervention a failure, so
   the safety function and the metric pull in opposite directions.
3. **The robot–cloud seam, identity, and fleet.** The PRD says platform
   services are P2, which is fine; what is missing is the seam: no device id,
   company id, wire schema, offline buffer, tenancy, or role model, while the
   required fast policy role already assumes a `400–700 ms` cloud call
   ([PLAT-5](arch-platform.md#plat-5--the-robot-to-cloud-seam-is-undefined-while-the-requirements-depend-on-it),
   [PROD-1](arch-product.md#prod-1--no-actor-role-permission-or-tenancy-model),
   [PROD-8](arch-product.md#prod-8--the-fleetcloud-data-plane-is-absent-not-seamed)).
4. **Sensor reality.** The policy observation carries `depth`, `semantic`, and
   `normal` channels, but no physical depth sensor is specified and the
   semantic/normal renders are simulator-only. Calibration is a per-frame value,
   not a lifecycle, and mast detach/refit is a routine field action with no
   recalibration check
   ([AUTO-1](arch-autonomy.md#auto-1--the-sensor-suite-is-a-renderer-contract-not-a-sensor-architecture),
   [AUTO-2](arch-autonomy.md#auto-2--calibration-and-sensor-health-are-not-a-subsystem)).
5. **State estimation and uncertainty.** There is a localization *point* with a
   scalar confidence, not a state estimate: no heading, velocity, attitude,
   covariance, slip, fusion, consistency check, or divergence handling. The
   confidence thresholds that gate safety are uncalibrated constants
   ([AUTO-3](arch-autonomy.md#auto-3--there-is-no-state-estimator-only-per-field-providers),
   [AUTO-9](arch-autonomy.md#auto-9--confidence-is-an-uncalibrated-scalar-that-gates-every-safety-rule)).
6. **Planning and control.** A "spatial goal" is passed to "a planner" that does
   not exist; navigation only validates a caller-supplied polyline and cannot
   avoid an obstacle; and control stops at actuator bounds with no tracking
   loop, force loop, braking model, or deflection compensation
   ([AUTO-6](arch-autonomy.md#auto-6--nobody-plans-the-only-route-check-refuses-and-cannot-replan),
   [AUTO-7](arch-autonomy.md#auto-7--the-controller-architecture-stops-at-actuator-bounds)).
7. **The data and ML platform.** No dataset artifact exists, so "dataset
   revision" is a free string; there is no labelling pipeline, model registry,
   hosted-model pinning, drift monitoring, or release authority, and the
   qualification design cannot support the published bar
   ([DATA-4](arch-data-ml.md#data-4--no-dataset-artifact-so-dataset-revision-cannot-exist),
   [DATA-9](arch-data-ml.md#data-9--no-model-registry-no-hosted-model-pinning-no-origin-retirement),
   [DATA-12](arch-data-ml.md#data-12--the-qualification-design-cannot-support-the-bar-it-publishes)).
8. **Edge deployment.** "Real time" exists only in simulation seconds. There is
   no target OS, process model, scheduling guarantee, crash recovery, persistent
   logging, OTA update, rollback, or release target
   ([SAFE-9](arch-safety.md#safe-9--there-is-no-edge-runtime-architecture-process-model-real-time-persistence-crash-recovery-update),
   [PLAT-8](arch-platform.md#plat-8--the-real-time-and-release-target-is-undefined-and-the-safety-contract-is-expressed-only-in-simulation-time),
   [PLAT-1](arch-platform.md#plat-1--there-is-no-composition-root-and-the-only-assembly-point-cannot-be-imported)).
9. **The physical engineering basis.** The machine is a point-mass stability
   model plus a simulated kinematic tree: no structural load path, no fatigue,
   no tolerance stack, no outrigger lock, no peak-power or thermal budget, no
   water-system control or tether model, no ingress or EMC target
   ([PHYS-1](arch-physical.md#phys-1--no-structural-load-path-allowables-or-fatigue-basis),
   [PHYS-4](arch-physical.md#phys-4--outrigger-deployment-locking-feet-and-the-drive-hold-exist-only-as-a-prismatic-joint-and-a-boolean),
   [PHYS-5](arch-physical.md#phys-5--actuation-power-thermal-and-electrical-protection-form-no-coherent-architecture),
   [PHYS-6](arch-physical.md#phys-6--the-water-system-is-a-component-list-and-the-hose-silently-defines-the-operating-domain)).
10. **Service, manufacturing, and compliance.** No costed BOM, make/buy,
    assembly fixture, end-of-line test, wear-part list, service procedure, spares,
    warranty economics, or end-of-life route; the regulatory route is an open
    question with no gate before the first field trial
    ([PHYS-11](arch-physical.md#phys-11--manufacturing-cost-service-and-end-of-life-have-no-architecture),
    [PROD-12](arch-product.md#prod-12--regulatory-insurance-and-pre-trial-compliance-is-an-open-question-with-no-owner)).
11. **Simulation fidelity and sim-to-real.** No fidelity requirements, no
    claim-to-phenomenon map, no parameter identification or sensitivity
    analysis, no deterministic definition, and the wind, hose, water, and
    battery the safety case depends on are inputs rather than simulated physics
    ([SIMA-1](arch-simulation-evidence.md#sima-1--there-is-no-fidelity-requirements-document-or-claim-to-phenomenon-map),
    [SIMA-2](arch-simulation-evidence.md#sima-2--no-parameter-identification-plan-and-no-sensitivity-analysis-of-the-rate),
    [SIMA-4](arch-simulation-evidence.md#sima-4--wind-hose-drag-and-external-loads-are-safety-inputs-not-simulated-physics)).
12. **Privacy and data protection.** Household and bystander imagery has no
    classification, lawful basis, redaction, egress rule, retention, or
    deletion path, although the fast policy role is budgeted around sending
    media to a cloud provider
    ([DATA-2](arch-data-ml.md#data-2--no-data-protection-architecture-for-home-imagery-and-model-egress),
    [PROD-7](arch-product.md#prod-7--proof-of-the-job-and-household-imagery-have-no-artifact-and-no-policy)).

## What the chart says

| Area | Critical | High | Medium | Total |
| --- | --- | --- | --- | --- |
| Product and operating model | 4 | 8 | 2 | 14 |
| Autonomy | 6 | 7 | 0 | 13 |
| Safety and assurance | 5 | 8 | 1 | 14 |
| Physical machine | 7 | 6 | 1 | 14 |
| Data and machine learning | 6 | 7 | 1 | 14 |
| Software platform | 5 | 7 | 2 | 14 |
| Simulation and evidence | 5 | 8 | 1 | 14 |
| **Total** | **38** | **51** | **8** | **97** |

Every area has at least four critical gaps. Nothing here is a long tail: the
concentration is in the parts of the system the build order reaches *after* the
P0 policy gate — which is exactly why they are easy to forget now.

## Cross-cutting themes

These are the same omission seen from several domains. Fixing them once closes
many entries.

### The simulated robot has senses the real one does not

`depth`, `semantic`, and `normal` are first-class policy channels; no physical
depth source is named, and the semantic and normal channels are renderer
outputs. If a counted attempt may read them, the perception claim is an oracle
claim. The same seam recurs in calibration, sensor health, the wind instrument,
and the hardware contract
([AUTO-1](arch-autonomy.md#auto-1--the-sensor-suite-is-a-renderer-contract-not-a-sensor-architecture),
[AUTO-2](arch-autonomy.md#auto-2--calibration-and-sensor-health-are-not-a-subsystem),
[PHYS-7](arch-physical.md#phys-7--sensing-hardware-is-unspecified-the-wind-input-has-no-instrument-and-mast-refit-has-no-recalibration-path),
[PHYS-14](arch-physical.md#phys-14--the-hardwaresoftware-contract-cannot-express-the-machine-and-has-no-abstraction-for-a-second-prototype)).

### Safety is a decision procedure, not a safety system

The authority chain is unusually well specified, and it lives inside one
process. There is no independent watchdog, no separate stop function, no hazard
log, no safe state per hazard, and no rule that the thing producing a safety
input cannot also execute the command. The test model cannot see a missed
real-time deadline by construction
([SAFE-1](arch-safety.md#safe-1--there-is-no-hazard-analysis-no-safety-goals-and-no-safety-case),
[SAFE-3](arch-safety.md#safe-3--the-safety-gate-has-no-independence-from-the-thing-it-gates),
[SAFE-4](arch-safety.md#safe-4--the-watchdog-is-a-freshness-rule-inside-the-deciding-process-not-a-watch-on-it),
[SAFE-5](arch-safety.md#safe-5--the-emergency-stop-is-a-software-state-not-an-architected-safety-function)).

### The product has no outside

The documents model the robot and the evaluator, not the cleaning company, the
supervisor, the property owner, the cloud, the service technician, or the
regulator. The PRD calls platform services P2, which is legitimate; the missing
part is the seam that would let P2 attach without rewriting the P0 contracts
([PROD-1](arch-product.md#prod-1--no-actor-role-permission-or-tenancy-model),
[PROD-8](arch-product.md#prod-8--the-fleetcloud-data-plane-is-absent-not-seamed),
[PLAT-5](arch-platform.md#plat-5--the-robot-to-cloud-seam-is-undefined-while-the-requirements-depend-on-it),
[PLAT-11](arch-platform.md#plat-11--identity-and-multi-tenancy-are-absent-from-the-data-model-and-the-evidence-store-cannot-be-retrofitted)).

### Ownership is missing where the work is new

Data, ML, safety, platform, and service have no epic, no ledger, and no
approver. The repository's rule that the instrument must not be owned by the
thing it measures is applied to evaluation but not to data or models; the team
that trains a checkpoint can also declare its data adequate and run its own
qualification suite
([DATA-1](arch-data-ml.md#data-1--no-owner-or-release-authority-for-the-data-and-ml-platform),
[PROD-14](arch-product.md#prod-14--the-p2-product-layer-has-no-epic-no-ledger-no-acceptance-and-no-economics),
[SAFE-1](arch-safety.md#safe-1--there-is-no-hazard-analysis-no-safety-goals-and-no-safety-case)).

### Two clocks

Simulation time is the right time base for reproducibility; it is the wrong
base for every commercial and real-time claim. Job duration, battery runtime,
route economics, supervision latency, and the four-hour target are wall-clock
quantities with no model, no measurement, and no place in the event schema
([PROD-9](arch-product.md#prod-9--only-simulation-time-exists-and-every-commercial-measure-is-wall-clock),
[PLAT-8](arch-platform.md#plat-8--the-real-time-and-release-target-is-undefined-and-the-safety-contract-is-expressed-only-in-simulation-time),
[SIMA-9](arch-simulation-evidence.md#sima-9--same-result-is-undefined-across-machines-threads-and-backends)).

### The evidence cannot be audited

The result chain names revisions as free strings, the runtime event is
unversioned and buffered in memory until the run ends, the report has no
custody or audit procedure, and the statistics cannot support the bar: 18 of 20
attempts is "90%" with a Wilson interval of about 0.70–0.97, and sixteen quota
checks at 95% give a family-wise error near 56%
([PLAT-3](arch-platform.md#plat-3--revision-provenance-is-a-free-string-so-evidence-cannot-be-resolved-back-to-a-build),
[PLAT-6](arch-platform.md#plat-6--the-runtime-event-is-unversioned-free-form-data-and-it-is-held-in-memory-until-the-run-ends),
[SIMA-11](arch-simulation-evidence.md#sima-11--the-report-has-no-identity-custody-or-audit-procedure),
[DATA-12](arch-data-ml.md#data-12--the-qualification-design-cannot-support-the-bar-it-publishes),
[SIMA-8](arch-simulation-evidence.md#sima-8--the-statistical-design-of-the-qualification-suite-is-unresolved-and-internally-inconsistent)).

### The physical machine is a point mass plus a kinematic tree

The layer between them — structure, joints, tolerances, power peaks, thermal
paths, water, seals, ingress, service — is absent. A plausible tolerance stack
reaches centimetres at `6.5 m`, while the brush band is `2–20 mm`; the wind
alone at `6 m/s` uses most of the validated lateral load; and a `0.06 m` foot at
working load is about `50 kPa`, which sinks in wet grass
([PHYS-2](arch-physical.md#phys-2--mast-deflection-and-vibration-are-not-reconciled-with-the-brush-band-the-pose-budget-or-the-wind-envelope),
[PHYS-3](arch-physical.md#phys-3--joints-bearings-seals-backlash-and-the-tolerance-stack-that-sets-brush-pose-are-absent),
[PHYS-4](arch-physical.md#phys-4--outrigger-deployment-locking-feet-and-the-drive-hold-exist-only-as-a-prismatic-joint-and-a-boolean),
[PHYS-10](arch-physical.md#phys-10--the-ground-interface-tyres-suspension-slope-contradicts-the-scene-grades-and-the-slope-interlock)).

## The register

### Product and operating model

| Id | Severity | Gap |
| --- | --- | --- |
| [PROD-1](arch-product.md#prod-1--no-actor-role-permission-or-tenancy-model) | critical | No actor, role, permission, or tenancy model |
| [PROD-2](arch-product.md#prod-2--a-person-watching-rather-than-driving-has-no-console) | critical | "A person watching rather than driving" has no console |
| [PROD-3](arch-product.md#prod-3--exceptions-are-never-classified-and-supervision-contradicts-the-acceptance-rule) | critical | Exceptions are never classified, and supervision contradicts the acceptance rule |
| [PROD-4](arch-product.md#prod-4--the-job-specification-has-no-author-and-no-way-to-reach-the-robot) | critical | The job specification has no author, and no way to reach the robot |
| [PROD-5](arch-product.md#prod-5--no-end-to-end-job-life-cycle-or-dispatch-seam) | high | No end-to-end job life cycle or dispatch seam |
| [PROD-6](arch-product.md#prod-6--a-job-the-robot-cannot-finish-has-no-product-behaviour) | high | A job the robot cannot finish has no product behaviour |
| [PROD-7](arch-product.md#prod-7--proof-of-the-job-and-household-imagery-have-no-artifact-and-no-policy) | high | "Proof of the job" and household imagery have no artifact and no policy |
| [PROD-8](arch-product.md#prod-8--the-fleetcloud-data-plane-is-absent-not-seamed) | high | The fleet/cloud data plane is absent, not seamed |
| [PROD-9](arch-product.md#prod-9--only-simulation-time-exists-and-every-commercial-measure-is-wall-clock) | high | Only simulation time exists, and every commercial measure is wall clock |
| [PROD-10](arch-product.md#prod-10--the-reusable-property-map-has-no-owner-life-cycle-or-privacy-basis) | high | The reusable property map has no owner, life cycle, or privacy basis |
| [PROD-11](arch-product.md#prod-11--service-maintenance-and-consumables-have-no-model) | high | Service, maintenance, and consumables have no model |
| [PROD-12](arch-product.md#prod-12--regulatory-insurance-and-pre-trial-compliance-is-an-open-question-with-no-owner) | high | Regulatory, insurance, and pre-trial compliance is an open question with no owner |
| [PROD-13](arch-product.md#prod-13--the-vehicle-hose-is-a-tether-the-operating-model-ignores) | medium | The vehicle hose is a tether the operating model ignores |
| [PROD-14](arch-product.md#prod-14--the-p2-product-layer-has-no-epic-no-ledger-no-acceptance-and-no-economics) | medium | The P2 product layer has no epic, no ledger, no acceptance, and no economics |

### Autonomy

| Id | Severity | Gap |
| --- | --- | --- |
| [AUTO-1](arch-autonomy.md#auto-1--the-sensor-suite-is-a-renderer-contract-not-a-sensor-architecture) | critical | The sensor suite is a renderer contract, not a sensor architecture |
| [AUTO-2](arch-autonomy.md#auto-2--calibration-and-sensor-health-are-not-a-subsystem) | critical | Calibration and sensor health are not a subsystem |
| [AUTO-3](arch-autonomy.md#auto-3--there-is-no-state-estimator-only-per-field-providers) | critical | There is no state estimator, only per-field providers |
| [AUTO-4](arch-autonomy.md#auto-4--the-job-site-edge-and-stay-region-are-given-not-inferred) | critical | The job site edge and stay region are given, not inferred |
| [AUTO-5](arch-autonomy.md#auto-5--the-estimated-map-has-no-representation-query-contract-or-lifecycle) | critical | The estimated map has no representation, query contract, or lifecycle |
| [AUTO-6](arch-autonomy.md#auto-6--nobody-plans-the-only-route-check-refuses-and-cannot-replan) | critical | Nobody plans; the only route check refuses and cannot replan |
| [AUTO-7](arch-autonomy.md#auto-7--the-controller-architecture-stops-at-actuator-bounds) | high | The controller architecture stops at actuator bounds |
| [AUTO-8](arch-autonomy.md#auto-8--alignment-is-a-one-line-requirement-with-no-servoing-contract) | high | Alignment is a one-line requirement with no servoing contract |
| [AUTO-9](arch-autonomy.md#auto-9--confidence-is-an-uncalibrated-scalar-that-gates-every-safety-rule) | high | "Confidence" is an uncalibrated scalar that gates every safety rule |
| [AUTO-10](arch-autonomy.md#auto-10--the-supervision-boundary-escalation-handback-and-intent-are-undefined) | high | The supervision boundary, escalation, handback, and intent are undefined |
| [AUTO-11](arch-autonomy.md#auto-11--symptoms-are-enumerated-causes-diagnosis-and-belief-revision-are-not) | high | Symptoms are enumerated; causes, diagnosis, and belief revision are not |
| [AUTO-12](arch-autonomy.md#auto-12--compute-latency-and-connectivity-have-no-architecture) | high | Compute, latency, and connectivity have no architecture |
| [AUTO-13](arch-autonomy.md#auto-13--degraded-operation-and-recovery-have-modes-but-no-behaviour) | high | Degraded operation and recovery have modes but no behaviour |

### Safety and assurance

| Id | Severity | Gap |
| --- | --- | --- |
| [SAFE-1](arch-safety.md#safe-1--there-is-no-hazard-analysis-no-safety-goals-and-no-safety-case) | critical | There is no hazard analysis, no safety goals, and no safety case |
| [SAFE-2](arch-safety.md#safe-2--there-is-no-safe-state-per-hazard-one-generic-halt-is-claimed-for-all-of-them) | critical | There is no safe state per hazard; one generic halt is claimed for all of them |
| [SAFE-3](arch-safety.md#safe-3--the-safety-gate-has-no-independence-from-the-thing-it-gates) | critical | The safety gate has no independence from the thing it gates |
| [SAFE-4](arch-safety.md#safe-4--the-watchdog-is-a-freshness-rule-inside-the-deciding-process-not-a-watch-on-it) | critical | The watchdog is a freshness rule inside the deciding process, not a watch on it |
| [SAFE-5](arch-safety.md#safe-5--the-emergency-stop-is-a-software-state-not-an-architected-safety-function) | critical | The emergency stop is a software state, not an architected safety function |
| [SAFE-6](arch-safety.md#safe-6--the-human-supervisor-is-assumed-not-architected-as-a-safety-function) | high | The human supervisor is assumed, not architected as a safety function |
| [SAFE-7](arch-safety.md#safe-7--no-failure-taxonomy-no-detection-containment-terminal-state-or-degraded-mode-per-fault) | high | No failure taxonomy: no detection, containment, terminal state, or degraded mode per fault |
| [SAFE-8](arch-safety.md#safe-8--no-threat-model-and-control-authority-is-an-unauthenticated-label) | high | No threat model, and control authority is an unauthenticated label |
| [SAFE-9](arch-safety.md#safe-9--there-is-no-edge-runtime-architecture-process-model-real-time-persistence-crash-recovery-update) | high | There is no edge runtime architecture: process model, real time, persistence, crash recovery, update |
| [SAFE-10](arch-safety.md#safe-10--observability-records-decisions-not-the-physical-incident) | high | Observability records decisions, not the physical incident |
| [SAFE-11](arch-safety.md#safe-11--no-regulatory-route-no-standards-mapping-no-separation-of-simulation-from-physical-evidence) | high | No regulatory route, no standards mapping, no separation of simulation from physical evidence |
| [SAFE-12](arch-safety.md#safe-12--safety-verification-has-no-fault-injection-no-independent-checker-and-no-physical-criteria) | high | Safety verification has no fault injection, no independent checker, and no physical criteria |
| [SAFE-13](arch-safety.md#safe-13--a-person-in-the-work-area-is-not-a-protected-object) | high | A person in the work area is not a protected object |
| [SAFE-14](arch-safety.md#safe-14--glass-and-property-damage-has-no-numeric-limit-no-measurement-and-no-severity-class) | medium | Glass and property damage has no numeric limit, no measurement, and no severity class |

### Physical machine

| Id | Severity | Gap |
| --- | --- | --- |
| [PHYS-1](arch-physical.md#phys-1--no-structural-load-path-allowables-or-fatigue-basis) | critical | No structural load path, allowables, or fatigue basis |
| [PHYS-2](arch-physical.md#phys-2--mast-deflection-and-vibration-are-not-reconciled-with-the-brush-band-the-pose-budget-or-the-wind-envelope) | critical | Mast deflection and vibration are not reconciled with the brush band, the pose budget, or the wind envelope |
| [PHYS-3](arch-physical.md#phys-3--joints-bearings-seals-backlash-and-the-tolerance-stack-that-sets-brush-pose-are-absent) | high | Joints, bearings, seals, backlash, and the tolerance stack that sets brush pose are absent |
| [PHYS-4](arch-physical.md#phys-4--outrigger-deployment-locking-feet-and-the-drive-hold-exist-only-as-a-prismatic-joint-and-a-boolean) | critical | Outrigger deployment, locking, feet, and the drive hold exist only as a prismatic joint and a boolean |
| [PHYS-5](arch-physical.md#phys-5--actuation-power-thermal-and-electrical-protection-form-no-coherent-architecture) | critical | Actuation, power, thermal, and electrical protection form no coherent architecture |
| [PHYS-6](arch-physical.md#phys-6--the-water-system-is-a-component-list-and-the-hose-silently-defines-the-operating-domain) | critical | The water system is a component list, and the hose silently defines the operating domain |
| [PHYS-7](arch-physical.md#phys-7--sensing-hardware-is-unspecified-the-wind-input-has-no-instrument-and-mast-refit-has-no-recalibration-path) | high | Sensing hardware is unspecified, the wind input has no instrument, and mast refit has no recalibration path |
| [PHYS-8](arch-physical.md#phys-8--the-environmental-envelope-has-no-numbers-and-no-validation-method) | high | The environmental envelope has no numbers and no validation method |
| [PHYS-9](arch-physical.md#phys-9--physical-safety-has-no-hazard-analysis-glass-force-mast-collapse-pinch-and-wet-electric-limits-are-unnumbered) | critical | Physical safety has no hazard analysis: glass force, mast collapse, pinch, and wet-electric limits are unnumbered |
| [PHYS-10](arch-physical.md#phys-10--the-ground-interface-tyres-suspension-slope-contradicts-the-scene-grades-and-the-slope-interlock) | high | The ground interface (tyres, suspension, slope) contradicts the scene grades and the slope interlock |
| [PHYS-11](arch-physical.md#phys-11--manufacturing-cost-service-and-end-of-life-have-no-architecture) | high | Manufacturing, cost, service, and end-of-life have no architecture |
| [PHYS-12](arch-physical.md#phys-12--transport-and-handling-have-no-design-case-and-already-contradict-the-mass) | medium | Transport and handling have no design case and already contradict the mass |
| [PHYS-13](arch-physical.md#phys-13--steps-2022-have-no-acceptance-and-no-bench-identification-plan-so-nothing-can-claim-representativeness) | critical | Steps 20–22 have no acceptance and no bench-identification plan, so nothing can claim representativeness |
| [PHYS-14](arch-physical.md#phys-14--the-hardwaresoftware-contract-cannot-express-the-machine-and-has-no-abstraction-for-a-second-prototype) | high | The hardware/software contract cannot express the machine, and has no abstraction for a second prototype |

### Data and machine learning

| Id | Severity | Gap |
| --- | --- | --- |
| [DATA-1](arch-data-ml.md#data-1--no-owner-or-release-authority-for-the-data-and-ml-platform) | critical | No owner or release authority for the data and ML platform |
| [DATA-2](arch-data-ml.md#data-2--no-data-protection-architecture-for-home-imagery-and-model-egress) | critical | No data-protection architecture for home imagery and model egress |
| [DATA-3](arch-data-ml.md#data-3--field-capture-is-an-undefined-producer) | high | Field capture is an undefined producer |
| [DATA-4](arch-data-ml.md#data-4--no-dataset-artifact-so-dataset-revision-cannot-exist) | critical | No dataset artifact, so "dataset revision" cannot exist |
| [DATA-5](arch-data-ml.md#data-5--no-labelling-or-annotation-pipeline-and-no-inter-rater-agreement) | high | No labelling or annotation pipeline, and no inter-rater agreement |
| [DATA-6](arch-data-ml.md#data-6--split-governance-has-no-near-duplicate-metric-no-exhaustion-budget-and-no-revision-policy) | high | Split governance has no near-duplicate metric, no exhaustion budget, and no revision policy |
| [DATA-7](arch-data-ml.md#data-7--data-adequacy-is-a-declaration-check-not-a-measured-gate) | high | "Data adequacy" is a declaration check, not a measured gate |
| [DATA-8](arch-data-ml.md#data-8--no-training-infrastructure-run-tracking-or-spend-control) | high | No training infrastructure, run tracking, or spend control |
| [DATA-9](arch-data-ml.md#data-9--no-model-registry-no-hosted-model-pinning-no-origin-retirement) | critical | No model registry, no hosted-model pinning, no origin retirement |
| [DATA-10](arch-data-ml.md#data-10--inference-architecture-has-no-placement-decision-and-no-connectivity-contract) | critical | Inference architecture has no placement decision and no connectivity contract |
| [DATA-11](arch-data-ml.md#data-11--no-production-monitoring-drift-detection-or-data-flywheel) | high | No production monitoring, drift detection, or data flywheel |
| [DATA-12](arch-data-ml.md#data-12--the-qualification-design-cannot-support-the-bar-it-publishes) | critical | The qualification design cannot support the bar it publishes |
| [DATA-13](arch-data-ml.md#data-13--the-human-expert-baseline-has-no-methodology) | high | The human-expert baseline has no methodology |
| [DATA-14](arch-data-ml.md#data-14--no-data-operations-capacity-cost-backup-or-archival) | medium | No data operations: capacity, cost, backup, or archival |

### Software platform

| Id | Severity | Gap |
| --- | --- | --- |
| [PLAT-1](arch-platform.md#plat-1--there-is-no-composition-root-and-the-only-assembly-point-cannot-be-imported) | critical | There is no composition root, and the only assembly point cannot be imported |
| [PLAT-2](arch-platform.md#plat-2--stored-contracts-are-immutable-and-closed-with-no-evolution-or-migration-rule) | critical | Stored contracts are immutable and closed, with no evolution or migration rule |
| [PLAT-3](arch-platform.md#plat-3--revision-provenance-is-a-free-string-so-evidence-cannot-be-resolved-back-to-a-build) | critical | Revision provenance is a free string, so evidence cannot be resolved back to a build |
| [PLAT-4](arch-platform.md#plat-4--configuration-has-no-ownership-model-no-environments-and-no-reproduction-rule) | high | Configuration has no ownership model, no environments, and no reproduction rule |
| [PLAT-5](arch-platform.md#plat-5--the-robot-to-cloud-seam-is-undefined-while-the-requirements-depend-on-it) | critical | The robot-to-cloud seam is undefined while the requirements depend on it |
| [PLAT-6](arch-platform.md#plat-6--the-runtime-event-is-unversioned-free-form-data-and-it-is-held-in-memory-until-the-run-ends) | high | The runtime event is unversioned free-form data, and it is held in memory until the run ends |
| [PLAT-7](arch-platform.md#plat-7--there-is-no-security-architecture-and-no-threat-model) | critical | There is no security architecture and no threat model |
| [PLAT-8](arch-platform.md#plat-8--the-real-time-and-release-target-is-undefined-and-the-safety-contract-is-expressed-only-in-simulation-time) | high | The real-time and release target is undefined, and the safety contract is expressed only in simulation time |
| [PLAT-9](arch-platform.md#plat-9--no-operations-model-no-slos-no-durability-for-the-products-number-no-capacity-or-cost-budget) | high | No operations model: no SLOs, no durability for the product's number, no capacity or cost budget |
| [PLAT-10](arch-platform.md#plat-10--extensibility-rests-on-ad-hoc-protocols-with-no-registry-no-conformance-suite-and-closed-sets-where-variants-belong) | high | Extensibility rests on ad-hoc Protocols with no registry, no conformance suite, and closed sets where variants belong |
| [PLAT-11](arch-platform.md#plat-11--identity-and-multi-tenancy-are-absent-from-the-data-model-and-the-evidence-store-cannot-be-retrofitted) | high | Identity and multi-tenancy are absent from the data model, and the evidence store cannot be retrofitted |
| [PLAT-12](arch-platform.md#plat-12--product-observability-is-one-stream-for-three-audiences-with-no-data-protection-rule) | medium | Product observability is one stream for three audiences, with no data-protection rule |
| [PLAT-13](arch-platform.md#plat-13--the-code-and-model-supply-chain-has-no-licence-provenance-or-vulnerability-gate) | medium | The code and model supply chain has no licence, provenance or vulnerability gate |
| [PLAT-14](arch-platform.md#plat-14--the-merge-authority-cannot-run-the-thing-the-product-is-built-on) | high | The merge authority cannot run the thing the product is built on |

### Simulation and evidence

| Id | Severity | Gap |
| --- | --- | --- |
| [SIMA-1](arch-simulation-evidence.md#sima-1--there-is-no-fidelity-requirements-document-or-claim-to-phenomenon-map) | critical | There is no fidelity requirements document or claim-to-phenomenon map |
| [SIMA-2](arch-simulation-evidence.md#sima-2--no-parameter-identification-plan-and-no-sensitivity-analysis-of-the-rate) | high | No parameter-identification plan and no sensitivity analysis of the rate |
| [SIMA-3](arch-simulation-evidence.md#sima-3--no-sensor-actuation-or-domain-randomisation-policy) | high | No sensor, actuation, or domain-randomisation policy |
| [SIMA-4](arch-simulation-evidence.md#sima-4--wind-hose-drag-and-external-loads-are-safety-inputs-not-simulated-physics) | critical | Wind, hose drag, and external loads are safety inputs, not simulated physics |
| [SIMA-5](arch-simulation-evidence.md#sima-5--water-battery-and-time-budgets-have-no-simulated-source) | high | Water, battery, and time budgets have no simulated source |
| [SIMA-6](arch-simulation-evidence.md#sima-6--the-job-specification-and-expected-outcomes-are-self-declared-and-the-challenge-set-has-no-producer) | critical | The job specification and expected outcomes are self-declared, and the challenge set has no producer |
| [SIMA-7](arch-simulation-evidence.md#sima-7--coverage-is-quota-counts-not-a-measured-condition-space) | high | Coverage is quota counts, not a measured condition space |
| [SIMA-8](arch-simulation-evidence.md#sima-8--the-statistical-design-of-the-qualification-suite-is-unresolved-and-internally-inconsistent) | critical | The statistical design of the qualification suite is unresolved and internally inconsistent |
| [SIMA-9](arch-simulation-evidence.md#sima-9--same-result-is-undefined-across-machines-threads-and-backends) | high | “Same result” is undefined across machines, threads, and backends |
| [SIMA-10](arch-simulation-evidence.md#sima-10--no-end-to-end-capacity-cost-or-interrupted-run-protocol) | high | No end-to-end capacity, cost, or interrupted-run protocol |
| [SIMA-11](arch-simulation-evidence.md#sima-11--the-report-has-no-identity-custody-or-audit-procedure) | high | The report has no identity, custody, or audit procedure |
| [SIMA-12](arch-simulation-evidence.md#sima-12--the-backend-contract-has-no-capability-declaration-or-cross-backend-qualification) | high | The backend contract has no capability declaration or cross-backend qualification |
| [SIMA-13](arch-simulation-evidence.md#sima-13--the-human-expert-baseline-has-no-capture-scoring-or-fairness-protocol) | medium | The human-expert baseline has no capture, scoring, or fairness protocol |
| [SIMA-14](arch-simulation-evidence.md#sima-14--the-boundary-of-what-simulation-can-prove-is-disclaimed-not-owned-or-enforced) | critical | The boundary of what simulation can prove is disclaimed, not owned or enforced |

## What is deliberately deferred, and what that means

The PRD defers platform services, billing/dashboards, firmware, board packaging,
applications, transfer engineering, high-rise/interior work, unattended
operation, and severe weather. Those are not gaps. The gaps are the ones where a
deferral left **no seam**:

- **Deferred with a seam:** Blender behind the render contract; Genesis behind
  the simulator contract; the asset store behind the lock manifest. These can be
  replaced without changing the callers.
- **Deferred with no seam:** cloud/fleet, supervision, identity, data/ML, safety
  case, service, deployment, calibration, planning/control. A P2 team would have
  to change the P0 contracts to attach them, which is the definition of a gap
  this register records.

## Reading order

1. [The decision backlog](architecture-decisions.md) — 20 decisions that close
   most of the register, in dependency order.
2. The deep dive for the area you own:
   [product](arch-product.md), [autonomy](arch-autonomy.md),
   [safety](arch-safety.md), [physical](arch-physical.md),
   [data/ML](arch-data-ml.md), [platform](arch-platform.md),
   [simulation/evidence](arch-simulation-evidence.md).
3. The coverage chart (`architecture-audit.md#the-coverage-chart`) for the
   one-screen view.
