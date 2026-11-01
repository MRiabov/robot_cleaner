# Simulation todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Motion-backed reruns | Choose the default camera renderer per workflow from measured per-frame time and side-by-side review. Then rerun the cleaning and navigation acceptance on MuJoCo, then the scene loading stage and the policy observation binding. | The validation of [simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| MuJoCo CI tier rules | Add the MuJoCo tier to [CI and CD](../general-architecture/ci-cd.md) with its own measured time and memory budget, confirm the `100 Hz` mechanism rate on the MuJoCo substeps, and write the measured per-tick cost in [testing](../general-architecture/testing.md). | none |
| The benchmark scene builder | `scripts/benchmarks/mujoco/residential_scene.py` maps every scene object to a body, so the ground regions the legacy backend aliased into one terrain become `0.10` to `0.15 m` lips, and the seed-811 drive stops at `0.76 m` with the wheels still down. Build it from the terrain-region declaration and re-run the drive before citing a travel distance. (reviews `SIM-1`, `SIM-5`) | The recorded drive result |
| The simulation loop | Build the loop as the simulation epic's published entry point: one iteration of policy observation binding, the policy cycle, authorization, execution, and recording, ending in the episode trace and job record. The policy qualification runner calls it once per manifest, and a demo or verification script calls the same entry point. ([simulation loop](simulation-loop/README.md)) | One recorded episode end to end; the policy qualification run |
