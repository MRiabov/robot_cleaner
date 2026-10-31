# Policy qualification storage

## Records

| Stored result | Writer | Reader |
| --- | --- | --- |
| Manifest reservation and catalog | `scripts/qualification/reserve_populations.py` | the policy qualification run, and the reviewer who checks the quota minima |
| Policy qualification suite | the run that freezes it | the policy qualification run, and the report |
| Per-scene policy qualification result | `evaluate_procedural_environments` in `src/robot_cleaner/evaluation/features/policy_qualification/procedural_scene_evaluator.py` | the report, and the regression check |
| Policy qualification report | the policy qualification run | the product decision, the reliability loop, and the manuscript |

## Paths

| Stored data | Stored as |
| --- | --- |
| reservation and catalog | checked-in JSON under `config/procedural-environments/`, with the scene and job specification digests written into it |
| policy qualification suite | one frozen file beneath the run's output directory, carrying the candidate revision, the manifest digests, and the quotas |
| per-scene result | one result beneath the run's output directory, referenced by its input digest |
| report | one report per policy qualification run, beside the job records and episode traces it summarises |
| checked-in corpus result | the capability manifest and result under `config/procedural-environments/`, checked by `tests/qualification/evaluation/features/policy_qualification/test_environment_checked_in_evidence.py` |

The output directory is configured per run. A report is not committed as a
policy qualification result until the run that produced it publishes; a
development prefix stays in the run output.

## Retention

- A reservation is kept once made. Its seeds and profile schedule are never
  edited, because editing them would change what the policy qualification suite
  measures.
- A policy qualification suite is frozen before the run and kept after it. It is
  never reserved again once it has produced a result.
- A report is kept as produced, including a failing one. The next candidate is
  measured on a different policy qualification suite, and the previous one is
  regression data.
- A per-scene result is kept with the input digest it was computed from, so a
  changed scene, predicate, or input shows as a new digest rather than as an
  edited result.
- The stored-result set is kept under one root digest, written when it was
  generated, so stored results moved between machines are checked once against
  that root instead of being re-read result by result on every evaluation.
- Deleting a stored result is allowed only when nothing reads it. A result that
  a product decision cites is read forever.
