# M9 TRUTH-1 Residential Policy/Training/Evaluator Binding

Status: `[-]` In progress

## Observable Outcome

This batch connects active residential `OBS-1` identities to the `TRUTH-1`
storage schemas without combining policy, training, and evaluator payloads. It
derives one authorized join key from a policy observation, emits the policy
storage record without reading scene truth, independently loads the exact
registered neutral manifest for evaluator truth, and binds verified private
robot-camera semantic rasters and exact site-frame sensor poses for training.

## Dependencies And Scope

- Depends on the active residential `ENVF-1`, `LOAD-1`, and `OBS-1` development
  slices and the merged `TRUTH-1` schemas from PR #96.
- Uses the registered neutral manifest only inside the evaluator-source
  function. Policy-record construction has no registration path, scene, spawn,
  task, or expected-outcome input.
- Starts no Genesis backend, scene, build, step, or renderer and does not depend
  on the blocked full-scene stationary reset.
- Accepts an externally supplied complete observation join key. It does not
  manufacture a policy observation from the current visual-only sensor capture.
- Does not claim measured training episodes, task execution, policy behavior,
  model data, M8 acceptance, or M9 acceptance.

## Delivered Contract

`observation_join_key` derives the only cross-store identity from the policy
frame: environment-configuration digest, opaque scene ID, sensor and
sensor-frame IDs, sequence ID, and simulation timestamp.

`policy_observation_record` accepts only the policy observation plus policy and
localization payload references. It cannot inspect or serialize spawn
qualification, exact sensor pose, target panes, task truth, completion
denominators, or evaluator outcomes.

`residential_evaluator_truth_record` separately reloads and verifies the exact
registered artifact bundle. It rejects an unknown resolved spawn, a join key
from another environment configuration, or a different scene identity. Its
references address exact neutral-manifest bytes plus JSON fragments rather than
leaking a local filesystem path. The completion denominator is the canonical
digest of the typed residential task truth.

`residential_training_truth_record` verifies the capture manifest against the
admitted environment configuration, stage and sidecar inventories, scene,
sensor-rig and robot revisions, selected spawn, camera role, and complete frame
identity. It verifies the private semantic raster's canonical training-only
path, media type, availability, and SHA-256 bytes before returning an opaque
content address. It composes `T_site_sensor = T_site_robot * T_robot_sensor`
from the admitted spawn and calibrated camera extrinsic. The convention is owned
by
[evaluation ADR 01](../../evaluation/ADR.md#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame).

The [physically separated episode storage](./m9-separated-episode-storage.md)
persists policy, training, and evaluator schemas beneath distinct roots. Each
writer validates its exact runtime record type before creating immutable,
content-addressed bytes. Training and evaluator joins require explicit
privileged reader capabilities and exact complete join-key equality; the policy
store has neither a truth-store dependency nor a join API.

## Acceptance Scenarios

- Given one policy observation, when its policy and evaluator records are
  produced independently, then their complete join keys agree and no other
  payload crosses the storage boundary.
- Given a join key from another environment configuration, when evaluator truth
  is requested, then the join fails closed.
- Given an unknown spawn candidate, when evaluator truth is requested, then it
  fails before an evaluator record exists.
- Given an exact registered qualified spawn, when evaluator truth is produced,
  then qualification, task-reference, expected-target-reference, and canonical
  denominator identity come only from the private neutral source.
- Given a matching camera capture and externally supplied frame key, when
  training truth is produced, then its exact site-frame pose and semantic
  content address derive only from verified private sources.
- Given a cross-frame key or modified semantic bytes, training truth fails
  closed before a record exists.

## Verification

```bash
just check
uv run --locked pytest -n 0 -q \
  tests/environment_generation/test_truth_separation.py \
  tests/environment_generation/test_residential_truth_binding.py \
  tests/general/simulation/test_observation_binding.py
just file-size
```

## Remaining TRUTH-1 Gates

- Repeat training binding after rear-camera remediation and against measured,
  motion-qualified frames rather than visual-only development input.
- Define accepted expected-outcome artifacts beyond the current immutable task
  target/denominator source where scenario outcomes require richer truth.
- Populate the separated stores from representative measured episodes and
  prove downstream dataset/evaluator materialization uses only its authorized
  join capability.
- Run the same truth binding for every accepted compatible M8 source and
  dynamic-site-change scenario.

## Completion Checklist

- [x] Policy and evaluator records are produced by separate functions.
- [x] The join key derives from the policy frame and is fully checked.
- [x] Evaluator references bind exact registered bytes without local paths.
- [x] Cross-environment and unknown-spawn joins fail closed.
- [x] Policy, training, and evaluator schemas have physically separate typed
  writers/readers and authorized joins.
- [x] Training-only sensor transform and semantic-label records bind verified
  development captures without entering policy serialization.
- [ ] Every accepted compatible M8 source passes the truth contract.
