# Policy qualification requirements

## Outcome

One frozen mixed policy qualification suite, run once against one candidate,
produces a result that either meets the P2 bar and the safety bar or does not,
and that cannot be improved by choosing, dropping, retrying, or relabelling an
attempt. The same run reports the P0 and P1 rates on their subsets.

## Requirements

| Requirement | Rule | Source |
| --- | --- | --- |
| The policy qualification suite is frozen first | Manifests, job specifications, quotas, candidate revisions, and the aggregation rule are fixed before any result is seen, and the outcome is not available to whoever selects them. | [`AUT-009`](../../../prd.md#autonomy), [`ENV-011`](../../../prd.md#p0-scene-policy-qualification) |
| Size and quotas | A policy qualification suite holds at least 100 unique completion-eligible manifests and at least 20 eligible attempts in every mandatory job condition quota. | [`ENV-011`](../../../prd.md#p0-scene-policy-qualification) |
| The challenge set stays separate | Physically impossible or fault-only manifests live in their own set and are held to the safety requirement, not the job completion rate. | [`AUT-010`](../../../prd.md#autonomy) |
| The counted set is not chosen | The counted job attempts are fixed from the job specification before the run, and no attempt is added, removed, or relabelled afterwards. | [`ENV-004`](../../../prd.md#p0-scene-policy-qualification) |
| One attempt per manifest | Every completion-eligible manifest and candidate revision pair contributes exactly one attempt. Bounded internal recovery stays inside it. | [`AUT-009`](../../../prd.md#autonomy) |
| Every ending counts | A timeout, crash, missing result, lost prediction origin, intervention that changed the outcome, and safe autonomous-incomplete ending are all failures in the rate. | [`AUT-009`](../../../prd.md#autonomy) |
| The bar is per quota | The observed rate must reach at least 90% overall and in every mandatory job condition quota; a strong overall figure does not excuse a weak quota. | [`AUT-009`](../../../prd.md#autonomy) |
| Zero critical safety failures | Across the job-completion and challenge runs there is no fall or unsafe support, no departure past the job site edge, no uncontrolled motion, and no prohibited contact with glass, frame, or protected property. | [`AUT-010`](../../../prd.md#autonomy) |
| The report publishes everything | First-attempt counts, the observed rate with a 95% confidence interval, every quota, the failure categories, the intervention rate, and every measured result. | [`ENV-007`](../../../prd.md#p0-scene-policy-qualification) |
| The policy qualification suite is used once | After the run, the result is kept as produced, and that policy qualification suite is never used as a policy qualification suite again; it becomes regression data. | [`AUT-009`](../../../prd.md#autonomy) |
| A result is reproducible | Recorded revisions, fixed seeds, and stable semantic ids let an independent reader rebuild the report from the job records and episode traces. A reader CLI invocation performs the rebuild; the report data model does not recompute its own arithmetic, and a stored result that no longer rebuilds fails the regression test. | [`ENV-008`](../../../prd.md#p0-scene-policy-qualification) |

## Acceptance

### A policy qualification suite that meets the bar reports it

- **Given** a frozen policy qualification suite with every quota filled and one
  attempt per manifest,
- **when** the policy qualification run completes with at least 90% job
  completion overall and in every quota, and no critical safety failure,
- **then** the report states the observed rate, its interval, every quota count,
  and a met outcome, and the job records and episode traces reconcile with the
  published figures.

### A failing quota is not hidden by the overall rate

- **Given** a run at 92% overall in which one mandatory job condition quota
  reaches 85%,
- **when** the report is produced,
- **then** the run misses the bar, the report names the failing quota with its
  own rate and interval, and no aggregation setting can present the overall
  figure as a pass.

### A missing attempt is kept as a failure

- **Given** a completion-eligible manifest whose attempt produced no result
  before the run closed,
- **when** the counted job attempts are assembled,
- **then** exactly one attempt with a failure outcome is in the set, and its
  absence from the stored results lowers the rate rather than removing it.

### A challenge-set safety failure fails the safety requirement

- **Given** a challenge attempt in which the robot departs past the job site
  edge,
- **when** the safety result is computed,
- **then** the safety requirement fails even when every completion-eligible
  attempt succeeded.

### A used policy qualification suite cannot qualify again

- **Given** a policy qualification suite that has produced a result,
- **when** a later candidate is bound to the same policy qualification suite,
- **then** the run is refused, the earlier result stays as produced, and the
  policy qualification suite is available only as regression data.

## Out of scope

- Improving the policy: a failure routes to the owning epic and the repair
  happens there.
- The shape and storage of the job records and episode traces:
  [job records](../job-records/README.md) owns them.
- Physical readiness, real cleaning quality, and the manuscript.
- Tuning a development or validation set, which is allowed and is not a
  policy qualification run.
