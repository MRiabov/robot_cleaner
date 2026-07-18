# M9 OBS-1 Residential Runtime Binding

Status: `[-]` In progress

## Observable Outcome

This batch binds one admitted residential `LOAD-1` assembly and one
simulator-neutral runtime observation into the merged `OBS-1` policy schema.
The resulting record carries the exact environment, stage, sidecar, runtime
mapping, sensor-rig, sequence, and simulation-time identities while excluding
exact simulator pose, spawn state, task truth, and evaluator outcomes.

This is a real-source identity and measured-state integration slice. It does
not complete `OBS-1`, because the admitted assembly does not yet provide a
versioned robot-mounted Genesis sensor capture.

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

## Channel And Time Semantics

RGB, depth, semantic, and normal channels remain independently typed as
`AVAILABLE`, `MISSING`, `OCCLUDED`, `UNSUPPORTED`, or `STALE`. A configured
sensor with no capture is reported as `MISSING`; review renders are not
substituted as policy frames. Every available channel must carry a reference
and must be captured at the observation's simulation timestamp, so mixed-time
payloads cannot masquerade as one synchronized bundle.

## Acceptance Scenarios

- Given an admitted residential load result and calibrated camera context,
  when a measured runtime observation is bound, then every required source and
  mapping identity is retained and exact simulator pose is absent.
- Given missing capture, when the observation is serialized, then all four
  channel states remain explicitly `MISSING` with no payload reference.
- Given an available channel from a different simulation time, when the record
  is validated, then it fails as unsynchronized.
- Given localization in another frame or from the future, when the record is
  validated, then it fails closed.

## Verification

```bash
just check
uv run --locked pytest -n 0 -q \
  tests/general/test_policy_observation.py \
  tests/general/test_observation_binding.py \
  tests/general/test_truth_separation.py \
  tests/genesis/test_m9_residential_load_contract.py
just file-size
```

## Remaining OBS-1 Gates

- Define and validate the complete versioned robot-mounted sensor rig against
  the instantiated M3 robot transforms.
- Capture synchronized RGB/depth/semantic/normal channels where Genesis
  supports them, with stable artifact references and missingness otherwise.
- Prove calibration, semantic-ID, visibility, occlusion, staleness, and
  initial-localization behavior against every accepted compatible M8 scene.
- Preserve zero policy access to exact simulator pose and task/evaluator truth
  through the trace and dataset paths.

## Completion Checklist

- [x] Real admitted source and runtime-mapping identities reach OBS-1.
- [x] Measured robot state is mapped without exact pose leakage.
- [x] Missing and unsynchronized channel behavior is explicit and tested.
- [x] No Genesis import or lifecycle work enters the neutral binder.
- [ ] Robot-mounted Genesis capture and calibrated extrinsics are delivered.
- [ ] Every accepted compatible M8 scene passes the observation contract.
