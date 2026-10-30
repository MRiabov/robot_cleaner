# 0010: Training-Truth Sensor Pose Frame

Status: Proposed Date: 2026-07-18 Owner: Maksym Riabov Related requirements: M9
`TRUTH-1` Related architecture:
[AI/ML architecture](../software/ai-ml/architecture.md),
[simulation architecture](../software/simulation/architecture.md) Related pull
requests: Pending

## Context

M9 training truth must record the exact simulator pose of each robot-mounted
sensor while policy receives only estimated localization and measured robot
state. The initial schema called its transform `sensor_from_site`, although the
required and naturally composed quantity is the sensor pose expressed in the
site frame. Leaving that ambiguity would permit later dataset consumers to
invert translations and orientations silently.

The admitted spawn provides `T_site_robot`. Camera calibration provides
`T_robot_sensor`. Both use translation of the child origin in the parent frame
and a quaternion that rotates child-frame vectors into the parent frame.

## Decision Drivers

- Make transform direction mechanically visible in field names.
- Preserve the exact admitted spawn and instantiated calibration provenance.
- Avoid simulator-specific transform objects in the neutral data contract.
- Keep exact pose exclusively in the training/evaluator boundary.

## Considered Options

### Option 1: Store `T_site_sensor`

Compose `T_site_robot * T_robot_sensor` and name the fields
`exact_site_from_sensor_*`. This directly represents the sensor pose in the
site frame used by reconstruction and multi-view label consumers.

### Option 2: Store `T_sensor_site`

Invert the composed world pose to retain the original field spelling. This is
mathematically valid but makes the stored translation the site origin expressed
in the sensor frame, which is not the requested sensor world pose and is easier
for consumers to misuse.

## Decision

M9 training truth stores `T_site_sensor` as
`exact_site_from_sensor_translation_m` and
`exact_site_from_sensor_quaternion_wxyz`. It is composed as
`T_site_robot * T_robot_sensor`. Quaternions use normalized WXYZ ordering in
the stored contract; the O5 spawn's XYZW value is converted explicitly.

The `m9-training-truth-v1` schema revision establishes this convention. The
earlier unversioned, unaccepted `sensor_from_site` fixture fields are replaced,
not supported as aliases.

## Consequences

### Positive

- Field names, equations, and downstream meaning agree.
- Consumers can reconstruct site-frame sensor origins without an implicit
  inverse.
- Exact pose remains visibly distinct from policy localization.

### Negative Or Cost

- Existing development fixtures using the unaccepted field spelling must be
  regenerated.
- Consumers needing `T_sensor_site` must explicitly invert the stored pose.

### Follow-Up Work

- Carry the schema revision into derived dataset manifests.
- Validate the convention against measured rigid robot state when `LOAD-1B`
  produces representative episodes.

## Validation And Revisit Trigger

Unit tests compose a non-zero camera offset through the admitted spawn
quaternion and compare the resulting site-frame translation and orientation.
Revisit only if the repository adopts a different global transform naming or
quaternion convention through an architecture decision.
