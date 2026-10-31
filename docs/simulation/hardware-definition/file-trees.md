# Hardware definition file trees

## Owned

| Path | What it is |
| --- | --- |
| `src/robot_cleaner/simulation/hardware_definition/p0_robot.urdf` | the robot description: links, joints, collision geometry, inertias |
| `src/robot_cleaner/simulation/hardware_definition/brush.py` | the brush capability mode and the versioned brush parameter set |
| `src/robot_cleaner/simulation/hardware_definition/elastic_mast.py` | the passive mast representation, section parameters, load cases, and the stepped-beam reference |
| `src/robot_cleaner/simulation/genesis/robot/locomotion/motion.py` | the versioned wheel drive parameter set and the drive conversion |
| `src/robot_cleaner/simulation/genesis/robot/manipulation/motion.py` | the versioned articulation parameter set for yaw, elevation, extension, and the outrigger pair |
| `scripts/robot/render_genesis_robot.py` | the robot review entry point (Genesis reference) |
| `scripts/robot/evaluate_genesis_wheel_motion.py` | the wheel-driven travel check (Genesis reference) |
| `scripts/robot/evaluate_genesis_articulation_motion.py` | the articulation motion check (Genesis reference) |
| `scripts/robot/demonstrate_genesis_robot_brush.py` | the brush contact and recovery check (Genesis reference) |
| `scripts/robot/evaluate_genesis_elastic_mast.py` | the passive mast check (Genesis reference) |
| `scripts/robot/demonstrate_genesis_runtime_elastic_mast.py` | the integrated mast check through the runtime (Genesis reference) |

The description, the brush parameter set, and the elastic mast moved to
`src/robot_cleaner/simulation/hardware_definition/`, so they are owned by the
feature rather than by one backend. Planned, when the P0 backend package lands:
the two Genesis parameter sets (`locomotion/motion.py` and
`manipulation/motion.py`) move there too, and the Genesis entry points are
replaced by the backend-neutral `scripts/robot/render_robot.py`,
`evaluate_wheel_motion.py`, `evaluate_articulation_motion.py`,
`demonstrate_robot_brush.py`, `evaluate_elastic_mast.py`, and
`demonstrate_runtime_elastic_mast.py` that [testing](testing.md) names.

Tests:
`tests/general/simulation/hardware_definition/test_elastic_mast_contract.py`
today; planned `test_robot_description.py`, `test_robot_motion.py`,
`test_robot_brush.py`, `test_robot_elastic_mast.py`, and `test_robot_review.py`.

## Documents

| Path | Document |
| --- | --- |
| `p0_robot.urdf` | [data-models](data-models.md#mechanism-description), [architecture](architecture.md) |
| `brush.py` | [data-models](data-models.md#brushparameters) |
| `elastic_mast.py` | [data-models](data-models.md#elasticmastparameters), [ADR 03](ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam) |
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
