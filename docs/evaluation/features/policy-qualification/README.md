# Policy qualification

## What this is

The apparatus that turns job records and episode traces into the one number the
product is judged by.

| Part | What it is |
| --- | --- |
| [Policy qualification suite](data-models.md#policy-qualification-suite) | a named, frozen set of manifests with its revisions and job condition quotas, chosen before any result is seen |
| [Job condition quota](data-models.md#job-condition-quota) | the least number of eligible attempts for one way a job can be harder or easier, so the easy jobs cannot carry the result |
| [Challenge set](data-models.md#policy-qualification-suite) | a separate set of physically impossible or fault-only manifests, held to the safety requirement rather than the job completion rate |
| [Counted job attempt](data-models.md#counted-job-attempt) | the attempts the rate is computed over, fixed from the job specification before the run |
| [Policy qualification report](data-models.md#policy qualification-report) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
| The one-run rule | a policy qualification suite is used for one run and becomes regression data after it |

The feature owns the reservation, the quotas, the counted set, the report shape,
and the one-run rule. It does not own the job records and episode traces
([job records](../job-records/README.md)), the attempt itself (the simulation
loop, the runtime, and the policy), or the 90% bar
([the product requirements](../../../prd.md#autonomy)).

`architecture.md` is not separate because
[the epic architecture](../../architecture.md) holds the flow and this feature's
machinery is the reservation plus the arithmetic in the report. `contract.md` is
not separate because the feature publishes data models and no functions; the
published ones are named in [data models](data-models.md). `behaviour.md` is not
applicable: nothing here is visible to a person or moves the machine.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Storage](storage.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [Decisions](ADR.md)

## Consumes

| Data model | Producer |
| --- | --- |
| `JobEvaluation` and `ExperimentResultRecord` | [job records](../job-records/README.md) |
| the [job specification](../../../glossary.md#job-specification) | the scene, with the job |
| the candidate's revision set | the policy, runtime, and simulation epics |

## Owns

- `PopulationPlan`, `PopulationCatalog`, `PopulationReservation`, and
  `PopulationSplit`: which manifests belong to which split.
- `CountedJobAttempt` and `JobConditionQuota`: what the rate is computed over.
- `QualificationResult` and `QualificationSummary`: one per-scene policy
  qualification result and its outcome counts.
- `QualificationReport`: the published result of one policy qualification run.
- the one-run rule.
