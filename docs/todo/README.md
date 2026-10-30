# Todo

The owner-action ledger. One row per action, deleted when done. A row that has
outlived its action is a defect; a durable outcome is recorded in the document
that owns the behaviour, not here.

| Item | Owner action | Blocks |
| --- | --- | --- |
| MuJoCo backend package | Add the locked `mujoco==3.17.0` dependency and `src/robot_cleaner/simulation/mujoco/`: a URDF robot builder and a `ResidentialSceneSpec` scene builder that implement the existing simulator-neutral contracts. Add the `mujoco` import-boundary test and a `tests/mujoco/` tier with at least one end-to-end test. ([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)) | The mechanism re-proof |
| MuJoCo mechanism re-proof | Re-prove the robot on MuJoCo: geometry review, wheel drive, mast articulation, mast compliance against the `0.1127 m` analytic reference, the brush as one bounded compliant contact volume, and runtime binding. The brush measurement settles tuft array against flexible body. | The motion-backed reruns |
| Motion-backed reruns | Choose the default camera renderer per workflow from measured per-frame time and side-by-side review. Then rerun the cleaning and navigation acceptance on MuJoCo, then the scene loading stage and the policy observation binding. | Genesis removal; the validation of [simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| MuJoCo CI tier rules | Replace the Genesis CI tier rules in `AGENTS.md` with MuJoCo tier rules, and re-derive the `development` and `production` cadence on the MuJoCo step. | Genesis removal |
| Genesis removal | Delete the Genesis adapter, its recipes, its dependencies, and its scripts once the motion-backed reruns pass. | none |
| Prediction request probes | Validate [policy ADR 01](../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task) against real model-backed origins: input history length, input media, task variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a task needs unrelated optional fields. | The prediction request contract |
| Cleaning policy carried from July 2026 | Port the simulator-neutral part of `archive/2026-07/pr-233-m5-ground-floor` when pane cleaning resumes on MuJoCo: `policy/cleaning/base_standoff.py`, `mounted_clearance.py`, `window_coverage.py`, and the cleaning contracts. Add the reach-feasibility gate that no attempt contained, so an unreachable window is refused instead of swept. ([triage record](../../plans/oct-29/abandoned-pr-triage-2026-07.md)) | Pane cleaning acceptance on MuJoCo |
| Residential site duplicate generation | Remove the second generation path in the MuJoCo terrain builder. The July 2026 attempt (`archive/2026-07/pr-225-single-terrain`) passed CI but rewrote the Genesis terrain builder the migration replaces. ([triage record](../../plans/oct-29/abandoned-pr-triage-2026-07.md)) | Scene parity with the Genesis builder |
| A runtime port for the policy | Publish a narrow runtime interface for the event log and the controller, so `orchestration/jobs/sequencing.py`, `orchestration/jobs/pane_cleaning.py`, and `policy/navigation/authorization.py` stop importing runtime internals. | The epic import rule |
| The freshness-bound reason code | Return `WATCHDOG_EXPIRED` from the actuator-command check, or change the glossary and the check to the reason it actually records. The check currently records `runtime.watchdog_timeout` with `timeout_s` and no reason code. | The refusal record |
| The stability refusal record | Write the margin, the limiting support edge, and the parameter revision beside the stability refusal event, so a person can recompute the refusal from the episode trace. | The safety review |
| Uncovered refusal reasons | Add tests for `DRIVE_PRECONDITION_FAILED`, `MAST_PRECONDITION_FAILED`, and `SEQUENCE_OUT_OF_ORDER`. | The command-authorization check |
| The counted field | Add the required `counted` field to `JobEvaluation`, with the value fixed by qualification. | The job record |
| Episode storage location | Move `src/robot_cleaner/simulation/evaluation/episode_storage.py` to the evaluation feature path it belongs to. | The evaluation file trees |
| Banned names in stored fields | Rename the stored field names that carry a banned bare term: `environment_configuration_digest`, `observation_reference`, `command_reference`, `decision_kind`, `stage_inventory_digest`. | The code scan in the docs check |
| The dry chassis mass | Decide what meets PHY-001. The packaging study reaches `21.8 kg` dry against a sub-`10 kg` target: removable tank, cartridge exchange, less reserve water, a heavier base with defined handling, lower power, or different actuators. | The bench prototype |
| The mast extension architecture | Choose among the four complete extension cases, starting from a stage-by-stage mass breakdown of the quoted `5 kg` mast and the `8 kg` case. | The bench prototype |
| The brush pose limits | Preregister the error, latency, age, stopping, and fault-detection limits for brush pose sensing before the marker experiment. | The brush pose experiment |
| The second-pass box | Implement the bounded re-clean box of CLN-008 and its refusal cases. It is required behaviour with a planned test and no implementation. | Cleaning acceptance |
| The scene test paths | Move the scene tests to the mirrored `tests/simulation/scene/features/<feature>/` paths and add the `scripts/verification/scene/` entry points that each `testing.md` names. | The scene acceptance checks |
| The recipe names | Rename the recipes that carry a delivery code (`render-m8-*`, `synthesize-m8-neutral-corpus`, `capture-m8-genesis-corpus`) to the capability they exercise. | The script-to-document bijection |
| The distributed render helpers | Delete `scripts/assets/render_distributed_asset_catalog.py` and `render_distributed_residential_textures.py`; a scene render exercises a published family, and the distributed transport no longer exists. | none |
| The dead source-safety helper | Delete `scripts/development/source_safety.py`; its importers went with the compute platform. | none |
| The qualification corpus control | Re-home the corpus ordering detail from the deleted qualification task document: the four sets, the review selection, and the `10 GiB` budget. | The scene qualification run |
| The held-back refactor document | Delete `plans/oct-29/python-package-hierarchy-refactor.md` once the module inventory it carries has been used to write the move map. | The package restructure |
