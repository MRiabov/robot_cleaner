# Policy qualification file trees

## Owned

| Path | Holds |
| --- | --- |
| `src/robot_cleaner/evaluation/features/policy_qualification/manifest_reservation.py` | the manifest plan, reservation, and catalog, with their split and near-duplicate refusals |
| `src/robot_cleaner/evaluation/features/policy_qualification/procedural_qualification.py` | the per-scene policy qualification predicate, result, and summary |
| `src/robot_cleaner/evaluation/features/policy_qualification/procedural_scene_evaluator.py` | the policy qualification evaluator: it validates the stored corpus reports and writes the per-scene result |
| `src/robot_cleaner/evaluation/features/policy_qualification/scene_qualification.py` | the corpus, pane coverage, review, and manifest audit records |
| `src/robot_cleaner/evaluation/features/policy_qualification/visual_review.py` | the camera manifest, review unit, and review registry |
| `scripts/qualification/reserve_populations.py` | reserves the splits and writes the catalog |
| `tests/general/evaluation/features/policy_qualification/test_population_catalog.py` | the reservation and split tests |
| `tests/qualification/evaluation/features/policy_qualification/test_environment_checked_in_evidence.py` | the checked-in per-scene result test |

The corpus executor and the policy qualification orchestrator were deleted with
the legacy backend, so the corpus policy qualification suite has no runner until
a MuJoCo executor exists. The evaluator and its policy qualification suite
contracts remain.

Planned inside the feature, when the job-attempt policy qualification is built:

| Path | Holds |
| --- | --- |
| `src/robot_cleaner/evaluation/features/policy_qualification/` | the counted job attempt, the job condition quota, the policy qualification suite and its one-run rule, and the report |
| `scripts/evaluation/run_policy_qualification.py` | the policy qualification runner: takes the policy qualification suite, calls the simulation loop once per manifest, and writes the job records and the result |
| `tests/qualification/evaluation/features/policy_qualification/test_qualification_run.py` | the policy qualification run named in [testing](testing.md#e2e) |

## Documents

| Document | Owns |
| --- | --- |
| [README](README.md) | what the feature is |
| [Requirements](requirements.md) | the outcome, rules, and acceptance |
| [Data models](data-models.md) | the counted job attempt, the quota, the policy qualification suite, the reservation, and the report |
| [Storage](storage.md) | where each stored result is written and how long it is kept |
| [Testing](testing.md) | the integration and end-to-end tests |
| [ADR](ADR.md) | why this feature records no local decision yet |
| this file | which code belongs to which document |

## Shared

| Name | Owner |
| --- | --- |
| `JobEvaluation`, `JobOutcome`, `ExperimentResultRecord` | [job records](../job-records/README.md) |
| the job specification and its counted attempts | the scene, with the job |
| the job condition quota minima | `simulation/scene/infrastructure/corpus/synthesis.py`, where scene synthesis counts the same conditions |
| the candidate revision set | the policy, runtime, and simulation epics |

## Generated

| Path | Produced by |
| --- | --- |
| `config/procedural-environments/` | the checked-in reservation plan, capability manifest, and scene catalogs |
| `config/procedural-environments/qualification/` | the corpus and pane coverage reports, performance budget, and per-scene policy qualification result |
| the run output directory | the corpus, the per-scene results, the policy qualification report, and the job records and episode traces; never committed as a policy qualification result before the run publishes |
