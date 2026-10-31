# Simulation

The epic that builds and runs a scene. It generates a residential job site,
turns it into checked scene artifacts, admits them, loads them into the P0
simulator backend beside the articulated robot, and runs the
[simulation loop](simulation-loop/README.md) that produces the motion, policy
observations, and the episode traces the rest of the application consumes.

The epic exists because P0 is software only: the simulated job is the only place
where a policy proposal can be shown to move a real articulated mechanism
through contact, and the only place where a job attempt can be counted without a
physical machine. It claims nothing about physical readiness or real cleaning
quality.

## Closes when

Every accepted scene family is generated, validated, and loaded into the
simulation backend with the articulated robot at the P0 tier and every higher
tier, and the loaded scene supplies the measured robot motion, policy
observations, and episode traces on which the policy qualification suite counts
job attempts — through the simulator-neutral contracts, with no policy or
runtime module importing a simulator API.

## Read next

- [architecture](architecture.md)
- [backend-mujoco](backend-mujoco.md)
- [timing](simulation-loop/timing.md)
- [simulation loop](simulation-loop/README.md)
- [steps](steps/00-end-to-end.md)
- [experiments](experiments/README.md)
- [scene](scene/README.md)
- [hardware-definition](hardware-definition/README.md)
- [decisions](ADR.md)
