# Policy qualification data models

The reservation, the quota, the counted set, and the report. The index is
[general-architecture/data-models.md](../../../general-architecture/data-models.md).

## Models

### Counted job attempt

One job attempt a success rate is computed over. This is the only definition of
the counted job attempts; every other document links here.

| Field | Holds |
| --- | --- |
| `attempt_id`, `manifest_digest`, `candidate_revision` | the attempt, the manifest it ran, and the candidate it ran |
| `job_specification_digest` | the job specification whose expected outcomes decided eligibility |
| `job_condition_quotas` | every quota the job satisfies; one job may satisfy several |
| `job_tier`, `complications` | the `EASY`, `STANDARD`, or `HARD` tier the job belongs to, and the named complications it carries |
| `outcome` | the `JobOutcome` read from the [job record](../job-records/data-models.md#job-record) |

### Job condition quota

One way a job can be harder or easier, with the least eligible attempts a
policy qualification suite must hold for it.

| Field | Holds |
| --- | --- |
| `quota_id`, `minimum_attempts` | the condition (property form, access side, target height, ground material, terrain, frontage grade, access width, water supply, or a solvable change at the job site), and the least eligible attempts declared for it |
| `qualifying_predicate` | how a job is derived to satisfy the quota, from compiled geometry and the job specification |

### Policy qualification suite

| Field | Holds |
| --- | --- |
| `suite_id`, `suite_revision` | the name and the revision that was frozen |
| `manifest_digests`, `job_specification_digests` | exactly which jobs are in it |
| `quotas` | every mandatory `JobConditionQuota` with its minimum |
| `candidate_revision` | the software, policy, prediction-origin, simulator, generator, and asset revisions under test |
| `frozen_at_simulation_time` | when the policy qualification suite was closed to change |
| `challenge_manifests` | the separate manifests that are physically impossible or fault-only, with the declared reason each cannot be completed; they are held to the safety requirement and never to the job completion rate |

### Manifest reservation

Which job manifests belong to which split, allocated from fixed seeds before
generation or results.

| Field | Holds |
| --- | --- |
| `plan_revision`, `blocks` | the reservation rule, and per split a contiguous seed range and profile schedule |
| `entries` | manifest identity, scene digest, structural signature, job specification digest, job completion eligibility, and quotas |
| `outcomes_sealed`, `selected_without_model_or_policy_outcomes`, `catalog_revision`, `reservations` | that selection saw no model-backed or policy result, and the catalog of split reservations that can be digested as one value |

### Policy qualification result

| Field | Holds |
| --- | --- |
| `policy_qualification_revision`, `input_digest` | the predicate set and the exact inputs it was run against |
| `results`, `summary` | one outcome per policy qualification predicate, and `passed`, `failed`, `unsupported`, `deferred` counts that must equal the raw results |

### Policy qualification report

The published result of one policy qualification run.

| Field | Holds |
| --- | --- |
| `observed_rate`, `interval_low`, `interval_high` | the job completion rate and its 95% interval, as ratios |
| `attempts_by_tier`, `tier_rates` | the `EASY`, `STANDARD`, and `HARD` attempt counts and their own rates |
| `attempts_by_quota`, `quota_rates` | every mandatory job condition quota, its attempt count, and its own rate |
| `failure_categories`, `intervention_rate` | how the failed attempts ended, by reason, and the share a person changed |
| `critical_safety_failures` | falls, edge departures, uncontrolled motion, and prohibited contact |
| `revisions`, `attempt_records` | the frozen candidate and policy qualification suite revisions, and the content reference to every job record and episode trace |

## Enums

| Enum | Values |
| --- | --- |
| `PopulationSplit` | `SYNTHESIS`, `DEVELOPMENT`, `VALIDATION`, `FUTURE_POLICY_QUALIFICATION`, `CHALLENGE` |
| `QualificationStatus` | `PASS`, `FAIL`, `UNSUPPORTED`, `DEFERRED` |
| `JobOutcome` | [job records'](../job-records/data-models.md#enums) |

## Invariants

- **The counted set is fixed before the run.** Every manifest the job
  specification makes completion-eligible appears exactly once, including the
  attempts that failed, timed out, produced no result, lost a prediction origin,
  or ended safely incomplete.
- **One attempt, one entry.** A manifest and candidate revision pair cannot
  produce two counted attempts, and a bounded internal recovery is not a second
  one.
- **A quota is a floor, not a target.** A policy qualification suite that cannot
  fill every mandatory quota is refused before it is run, and a report that
  omits a failing quota is refused after.
- **Splits do not overlap.** Development, validation, future policy
  qualification, and challenge hold no shared manifest and no near-duplicate
  structural signature.
- **Selection is blind.** A reservation is chosen without any model-backed or
  policy result, and a policy qualification suite that has produced a result
  cannot be reserved again.
- **The arithmetic reconciles.** The published rate, interval, and quota counts
  are computed from the job records and episode traces, and a disagreement is a
  refusal. Only a pass counts: an unsupported or deferred predicate stays out of
  the passing count and stays visible in the summary.
- **The report is kept.** A failed run is published as produced and becomes
  regression data; nothing is rerun, dropped, or relabelled.
