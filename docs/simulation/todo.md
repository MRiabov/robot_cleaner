# Simulation todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| MuJoCo backend package | Add the locked `mujoco==3.17.0` dependency and `src/robot_cleaner/simulation/mujoco/`: a URDF robot builder and a `ResidentialSceneSpec` scene builder that implement the existing simulator-neutral contracts. Add the `mujoco` import-boundary test and a `tests/mujoco/` tier with at least one end-to-end test. ([simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)) | The mechanism re-proof |
| Motion-backed reruns | Choose the default camera renderer per workflow from measured per-frame time and side-by-side review. Then rerun the cleaning and navigation acceptance on MuJoCo, then the scene loading stage and the policy observation binding. | Genesis removal; the validation of [simulation ADR 03](ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| MuJoCo CI tier rules | Add the MuJoCo tier to [CI and CD](../general-architecture/ci-cd.md) with its own measured time and memory budget, confirm the `100 Hz` mechanism rate on the MuJoCo substeps, and write the measured per-tick cost in [testing](../general-architecture/testing.md). | Genesis removal |
| Genesis removal | Delete the Genesis adapter, its invocations, its dependencies, and its scripts once the motion-backed reruns pass. | none |
| The entry point names | Rename the CLI entry points that carry a delivery code (`render-m8-*`, `synthesize-m8-neutral-corpus`, `capture-m8-genesis-corpus`) to the capability they exercise. | The script-to-document bijection |
| The benchmark scene builder | `scripts/benchmarks/mujoco/residential_scene.py` maps every scene object to a body, so the ground regions Genesis aliases into one terrain become `0.10` to `0.15 m` lips, and the seed-811 drive stops at `0.76 m` with the wheels still down. Build it from the terrain-region declaration and re-run the drive before citing a travel distance. (reviews `SIM-1`, `SIM-5`) | The recorded drive result |
| The runtime scene output | `execute_m8_genesis_scene` regenerates the scene from the seed, compares only four fields, and discards the caller's digest of the task's oracle truth. Create the runtime scene once at assembly from the accepted manifest, write its manifest and digest, load it by digest, delete the regeneration and the subset comparison, and add the create-twice digest test. ([end to end](steps/00-end-to-end.md), review `VER-8`) | The corpus execution; scene identity |
