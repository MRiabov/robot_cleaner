# M9 OBS-1 Residential Runtime Binding

Status: `[-]` In progress

## Observable Outcome

This batch binds one admitted residential `LOAD-1` assembly and one
simulator-neutral runtime observation into the merged `OBS-1` policy schema.
The resulting record carries the exact environment, stage, sidecar, runtime
mapping, sensor-rig, sequence, and simulation-time identities while excluding
exact simulator pose, spawn state, task truth, and evaluator outcomes.

This now includes both the real-source identity/measured-state integration
slice and a complete versioned four-role robot-mounted Genesis development
capture. It does not complete `OBS-1`: the visual-only capture deliberately
does not invent measured robot state or emit a `PolicyObservation`, the rear
mount fails the current scene's reversing-visibility review, and every accepted
compatible M8 scene is not yet available.

## Dependencies And Scope

- Depends on the active residential `ENVF-1` and `LOAD-1A/1B` development
  branches and the merged `OBS-1` schemas from PR #95.
- Does not require the blocked full-scene stationary-reset gate to pass: it
  transforms an existing simulator-neutral observation and starts no backend,
  scene, build, step, or renderer.
- Does not consume the neutral manifest's spawn, route, pane, reachability,
  qualification, or task-oracle fields.
- Does not claim sensor quality, perception, localization quality, policy
  behavior, M8 acceptance, or M9 acceptance.

## Delivered Contract

`ObservationBindingContext` owns the immutable policy-safe inputs for one
calibrated sensor:

- environment-configuration digest derived from the exact artifact, revision,
  seed, and resolved-spawn configuration;
- canonical stage-inventory and sidecar-inventory digests;
- runtime-mapping revision and digest;
- sensor-rig revision and opaque scene identity; and
- calibrated sensor, robot, and site frame identifiers plus intrinsics and
  versioned robot-to-sensor extrinsics.

`bind_policy_observation` copies only measured linear/angular velocity, joint
positions, and contacts from `SimulationObservation`. The exact Genesis chassis
position, quaternion, joint limits, and non-observation runtime controls are
intentionally dropped. Localization remains a separately supplied estimate and
must use the calibration's site frame and a non-future timestamp.

The LOAD result now computes its runtime-mapping digest once. Development load
and controller-smoke reports reuse that value rather than independently hashing
the binding list.

## Robot-Mounted Development Capture

Rig revision `m9-sensor-rig-development-v1` defines the four architecture-owned
roles `front_drive`, `rear_drive`, `elevated_context`, and `cleaning_head`.
Each role binds a stable sensor and optical-frame ID to one named M3 robot link,
declares resolution, vertical field of view, clipping range, and the modeled
link-to-lens translation, and rejects incomplete or duplicate role/frame/link
sets.

The capture command consumes an already admitted registration, recreates its
exact visual-only stage and native terrain, adds one kinematic articulated
robot, attaches all four cameras before the sole build, and captures all roles
at one visual-only simulation step. Calibration uses the instantiated chassis
and camera-link transforms; the optical origin is placed `0.045 m` along the
camera link's `+X` axis at the modeled lens face rather than inside its visual
housing.

Storage is intentionally asymmetric:

- `ROLE/policy/rgb.png` and `ROLE/policy/depth.npy` are unprivileged raster
  payload candidates;
- `ROLE/training-truth/semantic.npy` and `ROLE/training-truth/normal.npy` retain
  exact simulator truth outside the policy path; and
- `ROLE/review/*.png` and `robot-view-contact-sheet.png` are labeled visual
  inspection aids, not policy or physics evidence.

Transient Genesis entity segmentation indices are normalized to stable
semantic labels before writing. Unknown renderer IDs fail closed. The manifest
records artifact digests, stable semantic indices, visible labels, calibrated
extrinsics, exact admitted-source identities, build/render timing, zero rigid
entities, `policy_observation_emitted=false`, and
`measured_robot_state=NOT_EVALUATED`.

## Seed-0 Visual Review

The inspected O1--O6 seed-0 development run measured 1.98 seconds for the sole
`Scene.build()` and 85.27 seconds total. Front, elevated, and cleaning-head RGB,
depth, semantic, and normal outputs were internally consistent and free of
camera-housing occlusion after moving the optical origins to the lens faces.

The rear view failed adequacy: it contains only `site.driveway.crossing`, with
no reversing context. This is not repaired by moving the scene, tilting the
camera only in M9, or hiding terrain. The physical camera-frame height or
orientation belongs to the M3 robot description and must be revised there,
then this exact capture rerun. The result is useful defect evidence, not an
accepted sensor rig.

## Channel And Time Semantics

RGB, depth, semantic, and normal channels remain independently typed as
`AVAILABLE`, `MISSING`, `OCCLUDED`, `UNSUPPORTED`, `STALE`, or `FAILED`. A
configured sensor with no capture is reported as `MISSING`; an adapter failure
is `FAILED` with a required bounded policy-safe reason code; raw adapter
exceptions cannot enter the observation. Review renders are not substituted as
policy frames. Every available capture must carry a reference and timestamp. A
past capture is converted to `STALE` without retaining its payload reference,
while a future capture rejects rather than being repaired.

`PolicySensorFrame` now binds those resolved channel states to the complete
environment, stage, sidecar, runtime mapping, rig, scene, sensor calibration,
sequence, and simulation-time identity. It can join measured runtime state only
when that entire identity and calibration exactly match the runtime binding
context. The envelope and resulting observation explicitly identify
`m9-policy-sensor-frame-v1` and `m9-policy-observation-v1`. The joined
`PolicyObservation` retains measured velocity, joints, and contacts while
continuing to omit exact chassis pose and other simulator truth. The current
fast visual-only capture manifest cannot pass this boundary because it
deliberately contains no measured runtime state.

## Acceptance Scenarios

- Given an admitted residential load result and calibrated camera context,
  when a measured runtime observation is bound, then every required source and
  mapping identity is retained and exact simulator pose is absent.
- Given missing capture, when the observation is serialized, then all four
  channel states remain explicitly `MISSING` with no payload reference.
- Given an available channel from a different simulation time, when the record
  is resolved, then an older capture becomes reference-free `STALE` and a
  future capture rejects.
- Given missing, occluded, unsupported, and failed adapter outcomes, when the
  sensor frame is produced, then all four states remain distinguishable and a
  failed state retains its structured reason without a payload reference.
- Given a sensor frame whose source identity, sequence, time, or calibration
  differs from measured runtime, when binding is attempted, then it fails
  before a policy observation exists.
- Given localization in another frame or from the future, when the record is
  validated, then it fails closed.

## Verification

```bash
just check
uv run --locked pytest -n 0 -q \
  tests/general/contracts/test_policy_observation.py \
  tests/general/simulation/test_observation_binding.py \
  tests/general/contracts/test_robot_sensor_rig.py \
  tests/environment_generation/test_truth_separation.py \
  tests/genesis/environment/test_residential_load_contract.py \
  tests/genesis/robot/test_robot_sensor_capture_contract.py
just render-dispatch render-m9-robot-sensor-rig \
  artifacts/milestone-9/robot-sensor-capture \
  'artifacts/milestone-9/environment-source/environment-registration.json artifacts/milestone-9/robot-sensor-capture'
just file-size
```

## Remaining OBS-1 Gates

- Repair the rear-camera mount through M3 and repeat robot-view visual review.
- Emit synchronized policy-safe capture frames from the measured Genesis
  runtime path; retain exact semantic/normal simulator rasters only as training
  truth.
- Prove calibration, semantic-ID, visibility, occlusion, staleness, and
  initial-localization behavior against every accepted compatible M8 scene.
- Preserve zero policy access to exact simulator pose and task/evaluator truth
  through the trace and dataset paths.

## Completion Checklist

- [x] Real admitted source and runtime-mapping identities reach OBS-1.
- [x] Measured robot state is mapped without exact pose leakage.
- [x] Missing and unsynchronized channel behavior is explicit and tested.
- [x] No Genesis import or lifecycle work enters the neutral binder.
- [x] Complete robot-mounted development capture and calibrated instantiated
      extrinsics are delivered with policy/training storage separation.
- [x] Missing, occluded, unsupported, stale, and failed capture outcomes bind
      through an exact-identity sensor-frame contract without pose leakage.
- [ ] Rear-camera visibility passes the reversing-context requirement.
- [ ] Captures are bound to measured runtime observations with explicit channel
      failure states.
- [ ] Every accepted compatible M8 scene passes the observation contract.
