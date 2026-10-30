# Agent Task: Brush-Pose Sensing Investigation

Status: Proposed; no production sensor selected
Owner: Maksym Riabov
Branch: `docs/brush-pose-sensing-investigation`
Base: `origin/main`

## Outcome

Determine whether a low-cost active optical marker system can measure the
cleaning brush's actual pose, including elastic mast deflection, with enough
accuracy, freshness, diagnostic coverage, and environmental robustness to be
one input to the physical robot's safety system.

The leading experiment uses one existing or low-cost mast-base/elevated camera
to observe three or four non-collinear near-infrared emitters on the cleaning
head. This is an investigation direction, not a sensor selection, a released
bill of materials, a safety-integrity claim, or physical-readiness evidence.

## Source Requirements

- Product requirements: PRD Stories 2, 4, and 5 require detection of unsafe
  reach, unexpected contact, excessive force, obstruction, and loss of contact.
- Implementation milestone: this is a P2 physical-hardware investigation and
  must not displace or qualify the P0 software-only milestone.
- Owning architecture: hardware architecture Sections 5.4, 5.5, 7, 10, 12,
  14, and 15.
- Runtime boundary: robot-runtime architecture Sections 4, 5, 6, and 12 require
  deterministic hardware state, local safety enforcement, freshness handling,
  and fail-closed behavior.
- Related decision:
  [hardware-definition ADR 03](../../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)
  establishes that mast bending can materially displace the cleaning head, but
  its simulation thresholds are not physical sensor requirements or safe working
  limits.

## Context And Current Hypothesis

Actuator feedback can reconstruct a nominal head pose from mast yaw, elevation,
and extension, but it cannot directly observe elastic mast bending, joint play,
head compliance, mechanical slip, or impact displacement. An IMU measures
acceleration and angular rate; without an independent aiding source, integrating
those signals does not provide a bounded absolute position estimate. A head IMU
may still be useful for impact, vibration, angular-rate, and short-dropout
evidence.

The current cost hypothesis is therefore a custom active optical marker channel:

- one monochrome camera, preferably reusing an already required camera and
  compute path;
- three or four non-collinear tracking emitters on the rear or top of the head;
- a common candidate spectral band around `850 nm` near infrared;
- a matching optical band-pass filter if outdoor tests show it is required;
- continuous, strobed, or individually coded emitters, to be selected by test;
- deterministic centroid/pose estimation and explicit measurement-quality
  diagnostics; and
- fusion or plausibility comparison with absolute yaw, elevation, and extension
  feedback, direct contact/force sensing, and optionally a head IMU.

The preliminary target of approximately `$5-10` applies only to the optical
electronics bill of materials at production volume, with Chinese component
sourcing and existing compute, power, camera integration, or head wiring reused
where possible. It is not a cap on enclosure, cable, connector, calibration,
assembly, incoming inspection, end-of-line test, service, or conformity work.
No supplier quote currently substantiates that target.

For comparison only, a complete retail OV9281 global-shutter USB camera was
listed at `$25.99` when this investigation was recorded. A BMI270 component was
listed at `$2.83` at 1,000 units. Retail development-module prices are not
production component quotes, and neither part has been selected.

## Technical Options Retained

### Option A: Monocular Active Optical Markers

Use one camera and at least three non-collinear emitters of a controlled
wavelength. The image measurement should be strongest for transverse head
displacement and in-image orientation. Known marker geometry may contribute a
depth estimate, while mast-extension feedback supplies a separate axial
constraint.

This is the leading cost experiment. Two emitters are insufficient for a robust
general head-pose estimate because they leave important orientation and depth
ambiguities. Three emitters provide a minimum non-collinear constellation; a
fourth may improve identification, partial-occlusion tolerance, and failed-
emitter diagnostics.

### Option B: Stereo Active Optical Markers

Use two synchronized cameras with the largest practical calibrated baseline.
This improves independent depth observability and can remove monocular pose
ambiguities, but adds a camera, optics, mounting, calibration, synchronization,
and diagnostics. Retain it as an upgrade if Option A cannot meet the derived
error bound or detect its own unsafe failures.

### Option C: Global-Shutter Camera

A global-shutter sensor exposes all image rows at the same time. A rolling-
shutter sensor exposes successive rows at different times and can skew moving
markers or turn short emitter pulses into partial-frame bands. The mast's normal
motion may be slow enough for a low-cost rolling-shutter sensor with short
exposure, continuous emitters, or compatible modulation.

Do not pay the global-shutter cost by assumption. Require it only if the
rolling- shutter experiment exceeds the derived position/orientation error or
cannot reliably diagnose motion, impact, or modulation artifacts.

### Option D: Structural Or Inertial Redundancy

Retain a head IMU, mast-base/support load measurements, direct contact-force or
compliance-deflection sensing, and fiber Bragg grating strain sensing as
complementary candidates. None is currently selected as a complete substitute
for actual head-pose observation. Fiber sensing is attractive for passive,
multiplexed strain measurements over distance but adds temperature compensation,
shape reconstruction, telescoping-stage routing, and interrogator cost.

## In Scope

- Derive brush-pose accuracy, update-rate, latency, availability, and diagnostic
  requirements from a physical hazard analysis and stopping/recovery envelope.
- Prototype the monocular three- or four-emitter optical channel.
- Compare rolling- and global-shutter capture only if the initial evidence makes
  the comparison necessary.
- Measure actual error against independent ground truth across contracted,
  partial, and full mast extension.
- Inject environmental, mechanical, optical, electrical, calibration, and
  supplier-variation failures.
- Produce a costed component, installed-system, calibration, and service model.
- Decide whether to retain, upgrade, supplement, or reject active optical
  tracking.

## Out Of Scope

- Selecting a production camera, emitter, IMU, load cell, optical filter,
  connector, or supplier before the experiment.
- Treating an approximate `$5-10` electronics BOM as a complete installed-system
  price or safety argument.
- Implementing physical firmware, production wiring, certification, or a final
  safety-related control system during P0.
- Treating brush pose as a substitute for direct contact force, support load,
  collision detection, mechanical compliance, speed/force limitation, or an
  emergency stop.
- Claiming that a successful bench demonstration satisfies ISO 13849, EU
  conformity assessment, field reliability, or physical safety qualification.

## Contracts And Invariants

- The estimator reports brush position and, where observable, orientation in a
  documented robot-relative frame with timestamp, age, source set, calibration
  revision, and a conservative error/uncertainty bound.
- Measurement state distinguishes at least `valid`, `degraded`, and `unknown`.
  "Known at all times" means the controller always knows whether the estimate
  is usable; it does not mean stale values remain authoritative.
- Missing, stale, non-finite, geometrically impossible, insufficient-marker, or
  over-error-bound observations cannot authorize continued hazardous motion.
- Optical pose is compared with actuator kinematics and available inertial,
  contact, compliance, and load evidence. A disagreement outside the validated
  envelope produces a named fault rather than silent averaging.
- Loss of the optical channel turns water off and stops or holds mast motion.
  Any automatic retraction must have a separately validated trajectory and
  sufficient surviving state; retraction is not assumed safe merely because
  tracking failed.
- The optical channel is not the sole protection against excessive glass/frame
  force, over-extension, instability, collision, or uncontrolled motion.
- Emitter identity must remain deterministic under partial visibility. Marker
  geometry, temporal codes, or both must detect swaps and failed emitters.
- Calibration movement, camera-mount displacement, lens obstruction, and
  emitter displacement must either be detected before motion authorization or
  bounded by an independent safety measure.
- Component price, origin, or brand reputation does not establish safety
  integrity. Evidence must cover the complete measurement and diagnostic chain.

## Acceptance Scenarios

Before data collection, the investigation must preregister numerical limits for
position/orientation error, latency, observation age, stopping distance, and
fault-detection time from the hazard analysis. Limits must not be relaxed after
examining failures merely to preserve the low-cost option.

### Scenario: nominal full-envelope tracking

- Given the camera and marker constellation are calibrated,
- when the mast moves through contracted, partial, and full extension and every
  permitted yaw/elevation/head orientation,
- then measured pose stays inside the preregistered error and latency bounds
  against independent ground truth.

### Scenario: sunlight, reflections, and water exposure

- Given representative direct sun, backlighting, reflective glazing, water
  spray, droplets, and progressive lens/marker contamination,
- when tracking quality degrades,
- then the estimator either remains inside its error bound or enters a degraded
  or unknown state within the preregistered fault-detection time; it never emits
  an undiagnosed plausible-but-unsafe pose in the test set.

### Scenario: movement and impact

- Given maximum commanded mast motion, bounded oscillation, and representative
  impact transients,
- when a rolling-shutter camera captures continuous and candidate modulated
  emitters,
- then distortion stays inside the preregistered bound or is diagnosed. A
  global-shutter upgrade is required if no rolling-shutter configuration passes.

### Scenario: marker or camera failure

- Given one emitter fails, a marker moves, visibility becomes partial, the
  camera freezes/disconnects, or calibration is perturbed,
- when the controller evaluates the next observation,
- then it detects the condition within the preregistered deadline and prevents
  new hazardous motion.

### Scenario: cross-channel disagreement

- Given optical pose disagrees with actuator kinematics, contact state, head
  IMU, or measured structural load beyond the validated residual envelope,
- when mast motion is requested,
- then authorization fails with a structured reason and no channel silently
  overrides the disagreement.

### Scenario: sourced-batch variation

- Given samples from each candidate supplier and multiple production batches,
- when focus, exposure response, wavelength sensitivity, timing, temperature,
  vibration, and ingress-related tests run,
- then every accepted unit passes the same end-of-line calibration and
  diagnostic limits without undocumented component substitution.

## Model And Data Work

No learned model is currently proposed. The baseline is deterministic marker
detection, calibrated projective geometry, and bounded sensor fusion. Test data
must retain raw frames, ground-truth pose, actuator/contact/load observations,
timestamps, calibration and component revisions, environmental condition, and
injected-fault labels. If a learned detector is later proposed, a separate task
must own its data, model provenance, deterministic baseline, oracle, failure
slices, latency, and safety-authority boundary.

## Required Verification

For this documentation-only proposal:

```bash
just development-dispatch 'just check'
```

The eventual physical investigation must additionally provide reproducible
capture, calibration, evaluation, and failure-injection commands before its
results can close the decision gate.

## Demonstration Or Evaluation Artifacts

The investigation must produce:

- a versioned hardware and calibration manifest;
- raw synchronized observations and independent ground truth;
- accuracy, latency, availability, and diagnostic-coverage reports by pose and
  environmental stratum;
- every injected failure, including unsafe-undetected failures rather than only
  successful detections;
- a rolling- versus global-shutter comparison if escalation is triggered;
- electronics-BOM, complete installed cost, calibration/test cost, supplier and
  batch assumptions, and expected service cost; and
- a recommendation to retain, upgrade, supplement, or reject the candidate.

## Documentation Impact

The hardware architecture links this investigation from its cleaning-head
sensor discussion and open-question register. No canonical sensor choice,
runtime contract, bill of materials, or physical acceptance criterion changes
until the decision gate is closed with measured evidence.

## Open Decisions And Escalation Points

- Required pose components and numerical error, latency, freshness, stopping,
  and diagnostic-coverage bounds from the hazard analysis.
- Camera placement and whether an already required elevated camera preserves
  marker visibility throughout the mast envelope.
- Three versus four emitters; constellation dimensions and protection from
  impact, water, dirt, and accidental movement.
- `850 nm` versus another wavelength, continuous versus modulated illumination,
  and whether a band-pass filter is required outdoors.
- Rolling versus global shutter and monocular versus stereo observation.
- Whether a head IMU and which contact/load channels provide sufficient
  independent plausibility coverage.
- Supplier controls, approved substitutions, incoming inspection, end-of-line
  calibration, service calibration, and replacement workflow.
- Required safety functions and performance levels under the applicable risk
  assessment and machinery-safety standards.
- Stop and request direction if the evidence requires weakening an existing
  deterministic safety invariant or if brush-pose sensing is proposed as the
  sole authority for a hazardous movement.

## Reference Inputs

These references are feasibility inputs, not selected suppliers or compliance
evidence:

- [VectorNav: an IMU alone accumulates drift](https://www.vectornav.com/solutions/ins)
- [Waveshare OV9281 retail module](https://www.waveshare.com/OV9281-1MP-USB-Camera-A.htm)
- [DigiKey BMI270 quantity pricing](https://www.digikey.com/en/products/detail/bosch-sensortec/BMI270/9974488)
- [Analog Devices RS-485 distance/data-rate context](https://www.analog.com/en/resources/reference-designs/circuits-from-the-lab/cn0416.html)
- [Qualisys outdoor active/passive optical tracking](https://www.qualisys.com/weatherproof-motion-capture/)
- [HBK fiber Bragg grating sensing context](https://www.hbkworld.com/en/knowledge/resource-center/articles/choosing-fbg-optical-sensors-interrogators-and-software)
- [ISO 13849-1:2023 overview](https://www.iso.org/standard/73481.html)
- [EU Machinery Regulation 2023/1230](https://eur-lex.europa.eu/eli/reg/2023/1230/oj/eng)

Prices were observed on 2026-07-21 and must be refreshed before procurement or
any cost decision.

## Completion Checklist

- [ ] Hazard-derived measurement and diagnostic requirements are preregistered.
- [ ] The low-cost monocular active-marker prototype is built and calibrated.
- [ ] Nominal and meaningful failure scenarios are measured against ground
      truth.
- [ ] Supplier/batch and complete installed-cost evidence is recorded.
- [ ] A retain, upgrade, supplement, or reject recommendation is reviewed.
- [ ] Any selected architecture is recorded in the narrow owning canonical
  document or decision record.
- [ ] No P0 or physical-safety qualification claim is made from the
      investigation.
