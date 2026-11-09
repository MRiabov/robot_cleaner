# Hardware definition

## What this is

The robot as the simulator creates it: one versioned URDF, the mechanism
description for the chassis drive, the mast, the cleaning head and brush, the
two outriggers, and the four camera frames, and the check that decides whether
the robot actually moved.

This is the simulation's description of the hardware, not the hardware document.
The physical machine, its mass budget, its stability envelope, and its drawings
belong to [hardware](../../hardware/README.md); this feature describes the
geometry, joints, limits, and parameters the simulator needs, and it claims no
production CAD parity, calibrated dynamics, or sim-to-real transfer.

## Read next

- [requirements](requirements.md)
- [architecture](architecture.md)
- [data-models](data-models.md)
- [ADR](ADR.md)
- [testing](testing.md)
- [Manual verification](manual-verification.md)
- [file-trees](file-trees.md)

## Consumes

- `ResidentialSceneSpec` and `RobotSpawnCandidate` from
  [scene](../scene/README.md) — the spawn transform, the initial joint values,
  and the robot revision a scene was qualified against.
- `SimulationObservation`, `SimulationFault`, `ActuatorId`, and `SensorId` from
  [the simulation backend contract](../architecture.md) — the measured values
  and the stable names this feature's mechanisms are read through.
- `DriveVelocityCommand` and `MastPositionCommand` from
  `src/robot_cleaner/runtime/features/command_authorization/models/` — the
  bounded actuator commands the mechanisms execute.
- Chassis dimensions, mast mass cases, support geometry, and the wind and load
  envelope from [hardware](../../hardware/architecture.md).

## Owns

- `p0_robot.urdf`: the single hand-maintained description of the robot, its link
  and joint inventory, and its visual and collision geometry. The mass and
  inertia come from `config/hardware/mass-components.json`, one row per part, so
  a part's mass is edited in one place and the mechanism and the gate both read
  it
  ([hardware ADR 18](../../hardware/ADR.md#18-one-component-list-carries-the-machines-mass)).
- The versioned mechanism parameter sets for the wheel drive, the yaw,
  elevation, extension, and outrigger controllers, the compliant brush, and the
  passive mast bending.
- The mechanism checks: wheel-driven travel, time-progressive articulation,
  brush compression and recovery, and passive mast deflection and recovery.
- The robot review: the camera views, poses, semantic and collision passes, and
  the motion sequence a description revision is accepted against.
