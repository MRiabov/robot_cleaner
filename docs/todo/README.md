# Todo

The owner-action ledger.

| Item | Owner action | Blocks |
| --- | --- | --- |
| MuJoCo backend package | Add the locked `mujoco==3.17.0` dependency and `src/robot_cleaner/simulation/mujoco/`: a URDF robot builder and a `ResidentialSceneSpec` scene builder implementing the existing simulator-neutral contracts. Add the `mujoco` import-boundary test and a `tests/mujoco/` tier with at least one end-to-end test. ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)) | MuJoCo mechanism re-proof |
| MuJoCo mechanism re-proof | Re-prove the robot mechanism on MuJoCo: model review, wheel drive, mast articulation, mast compliance against the 0.1127 m analytic reference, the compliant brush as a tuft array, and runtime binding. The brush evidence settles tuft array against flex body. | Motion-backed reruns |
| Motion-backed reruns | Choose the default camera renderer per workflow from measured per-frame time and side-by-side image review. Then rerun autonomous pane cleaning and job site navigation acceptance on MuJoCo, then the scene loading stage and policy observation binding. | Genesis removal; the validation of [simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| MuJoCo CI tier rules | Replace the Genesis CI tier and its `AGENTS.md` lifecycle and performance rules with MuJoCo tier rules. | Genesis removal |
| Genesis removal | Delete the Genesis adapter, its tests, its dependencies, and Genesis-only scripts once the motion-backed reruns pass. | none |
| Prediction request probes | Validate [policy ADR 01](../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task) against real model providers: input history length, input media, task variants, latency, and output limits. Revise the entry if a model provider cannot use detached inputs or a task needs unrelated optional fields. | The prediction request boundary |
| Cleaning policy carried from July 2026 | Port the simulator-neutral part of `archive/2026-07/pr-233-m5-ground-floor` when pane cleaning resumes on MuJoCo: `policy/cleaning/base_standoff.py`, `mounted_clearance.py`, `window_coverage.py`, and the cleaning contracts. Add the reach-feasibility gate that no attempt contained, so an unreachable window is refused instead of swept. ([triage record](../development/tasks/abandoned-pr-triage-2026-07.md)) | Pane cleaning acceptance on MuJoCo |
| Residential site duplicate generation | Remove the second generation path in the MuJoCo terrain builder. The July 2026 attempt (`archive/2026-07/pr-225-single-terrain`) passed CI but rewrote the Genesis terrain builder the migration replaces. ([triage record](../development/tasks/abandoned-pr-triage-2026-07.md)) | Scene parity with the Genesis builder |
