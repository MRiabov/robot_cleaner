# Hardware definition file trees

## Owned

| Path | What it is |
| --- | --- |
| `src/robot_cleaner/simulation/hardware_definition/p0_robot.urdf` | the robot description: links, joints, collision geometry, inertias |
| `src/robot_cleaner/simulation/hardware_definition/brush.py` | the brush capability mode and the versioned brush parameter set |
| `src/robot_cleaner/simulation/hardware_definition/elastic_mast.py` | the passive mast representation, section parameters, load cases, and the stepped-beam reference |
| `src/robot_cleaner/simulation/hardware_definition/kinematics.py` | the mast inverse kinematics and the one-coordinate-to-four-joints extension split |

The description, the brush parameter set, the elastic mast, and the mast
kinematics live in `src/robot_cleaner/simulation/hardware_definition/`, so they
are owned by the feature rather than by one backend. The legacy backend's
parameter sets and scripts were deleted with that backend. The backend-neutral
entry points that [testing](testing.md) names do not exist yet; the interactive
entry point is `scripts/manual-verification/review_scene.py`, and
`scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`
remains the runtime-authority drive.

Tests:
`tests/general/simulation/hardware_definition/test_elastic_mast_contract.py`
and `test_mast_extension_sections.py` today; planned
`test_robot_description.py`, `test_robot_motion.py`,
`test_robot_brush.py`, `test_robot_elastic_mast.py`, and `test_robot_review.py`.

## Documents

| Path | Document |
| --- | --- |
| `p0_robot.urdf` | [data-models](data-models.md#mechanism-description), [architecture](architecture.md) |
| `brush.py` | [data-models](data-models.md#brushparameters) |
| `elastic_mast.py` | [data-models](data-models.md#elasticmastparameters), [ADR 03](ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam) |
| `kinematics.py` | [architecture](architecture.md#flow), [ADR 07](ADR.md#07-the-simulated-mast-spends-the-tip-section-first) |
| `locomotion/motion.py` | [data-models](data-models.md#wheeldriveparameters), [ADR 02](ADR.md#02-the-p0-drive-is-skid-steer) |
| `manipulation/motion.py` | [data-models](data-models.md#articulationparameters), [architecture](architecture.md) |
| `scripts/robot/*` | [testing](testing.md) |

## Shared

| Path | Owner |
| --- | --- |
| `src/robot_cleaner/simulation/models.py` — `ActuatorId`, `SensorId`, `SimulationFaultCode`, `SimulationObservation`, `SimulationFault` | the [simulation epic](../architecture.md) |
| `src/robot_cleaner/runtime/features/command_authorization/models/` — `DriveVelocityCommand`, `MastPositionCommand`, `ActuatorCommandResult` | the runtime epic |
| `src/robot_cleaner/simulation/scene/features/backyard/access_models.py` — `RobotSpawnCandidate`, the initial robot values | the [scene nested epic](../scene/README.md) |
| `src/robot_cleaner/evaluation/infrastructure/corpus/robot_sensor_rig.py` — `CameraRole`, `RobotMountedCameraSpec`, `RobotMountedSensorRig` | the evaluation epic |

## Generated

Nothing is committed. The review renders, the motion frames, and the check
manifests are written to a directory the caller chooses, and each one carries
the description revision and the parameter revisions it was produced from. A
committed file would go stale against the description it claims to show.
