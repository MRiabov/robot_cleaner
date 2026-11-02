# Evaluation architecture

Evaluation produces the number the product is judged by, and it is built so that
the number cannot be improved after the fact. This document describes how one
job attempt becomes a job record, how job records become a policy qualification
result, and what happens when something is missing.

The job record, the experiment result record, and the episode trace are owned by
[job records](features/job-records/README.md), and the policy qualification
suite and the one-run rule by
[policy qualification](features/policy-qualification/README.md).

## Context

A [job attempt](../glossary.md#job-attempt) is one execution of one job by one
policy candidate revision, from the start pose to exactly one recorded outcome.
Evaluation sits at the end of the attempt and asks two questions.

1. **Did it count?** The attempt counts if the
   [job specification](../glossary.md#job-specification) says its manifest is
   completion-eligible. That decision is made before any policy result is seen.
2. **Did it succeed?** The attempt succeeded if it meets the job completion test
   in
   [the product acceptance](../prd.md#the-software-only-policy-acceptance-ladder):
   required panes cleaned, no critical safety or property event, inside the
   preregistered simulation-time, water, and battery budget, and a safe
   in-region terminal pose.

The policy's
[window face workability predicate](../policy/architecture.md#the-workable-window-face-decision)
does not set eligibility. The job specification fixes the counted panes from
scene intent, and a required pane the policy skips leaves the attempt unsolved.
The evaluator may run the predicate on the compiled scene as a scene-quality
audit, but that audit never changes the counted set.

Three readers keep the answer away from the policy
([the three readers](../general-architecture/record-readers.md)). The policy
reads what it is given at one step. Training reads paired inputs and answers.
The evaluator reads the job specification, the expected outcome, the counted
job attempts, and the job record and episode trace of every attempt. The
separation is physical: three stores, three roots, three serializers, joined
only by an authorized key. The episode trace and the experiment result record
are imported by the producers that write them, not defined by those producers.
The job record is written by the evaluator. The simulation handoff already
writes the episode trace this way, and
[job records ADR 02](features/job-records/ADR.md) owns the decision.

The evaluator's inputs are the frozen set of manifests and their job
specifications, the candidate revisions under test, the policy observations, the
actuator commands and their results, the faults and events, and the prediction
origin of every model-backed answer. Its output is a job record per attempt and,
at the end, one policy qualification report.

The epic exists because the claim is a rate over attempts, not the behaviour of
one attempt. A rate needs a fixed set, a fixed counting rule, and a way to show
that nothing was removed.

It is a top-level epic rather than a policy feature for two reasons. What the
evaluation measures is the whole candidate (scene, runtime, safety, and policy),
so a failure is attributed to whichever of them produced it, not to the policy
by default. And the instrument must not be owned by the thing it measures: the
three readers are that separation, and a policy qualification suite and its
one-run rule under `policy/` would sit inside the ownership line they exist to
keep.

Keeping the instrument here does not move any epic's acceptance out of it.
Scene, runtime, and policy still prove their own behaviour with their own tests
and manual cases; evaluation records the attempt, attributes the failure from
the stored results the owner wrote, and routes the repair. What it adds is the
shared basis for the count, the counting rule, and the single use of the policy
qualification suite: the three things a measured epic cannot decide for itself.

## Flow

1. **Reserve the manifests.** Manifests are drawn from fixed seeds and split
   into development, validation, future policy qualification, and challenge
   before any result exists. A reservation records its manifests, their
   structural signatures, and their job condition quotas, and the splits are
   disjoint. See
   [the manifest reservation](features/policy-qualification/data-models.md#manifest-reservation).
2. **Freeze the candidate.** Software, policy, prediction origin, checkpoint
   revision, prompt, threshold, simulator backend, generator, assets, job
   specification, and aggregation are recorded before execution, and the
   candidate is identified by the digest of everything it names: the checkpoint,
   the prompt, the scene set, and one backend-and-scene digest over the backend,
   generator, assets, and job specification. A run whose recorded digests differ
   from the frozen candidate does not count, and the digest decides, not the
   revision string
   ([general ADR 04](../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).
   A revision string is a human-readable note of where that digest came from.
3. **Run one attempt per manifest.** Every completion-eligible manifest and
   candidate revision pair gets exactly one externally initiated attempt.
   Bounded internal recovery is part of that attempt. The runtime owns actuator
   authorization throughout; a model-backed policy proposal is an input to it.
   The [policy qualification
   runner](../glossary.md#policy-qualification-runner) is the external
   initiator: it calls
   [the simulation loop](../simulation/simulation-loop/README.md) once per
   manifest with the frozen candidate, and records the returned episode trace
   and job record. The loop is the system under test; the runner owns the
   setup.
4. **Write the job record.** The episode trace is append-only and hash-chained,
   aligned on simulation time, and it replays to the same digests. The
   job record is one accounting row for the attempt: the outcome, the reason
   codes, and whether it counts.
5. **Write the experiment result record.** Where a model-backed decision is
   involved, one experiment result record keeps its answers separate: the
   invocation, the capability, the policy effect, the authorization, and the
   job outcome, including the ones the attempt never reached. See
   [what one model-backed decision must answer](features/job-records/README.md#what-one-model-backed-decision-must-answer).
6. **Count and aggregate.** The counted job attempts are the attempts the job
   specification made eligible, fixed before the run. Aggregation produces the
   observed rate, a 95% confidence interval, every mandatory job condition
   quota, the failure categories, the intervention rate, and the measured
   results.
7. **Attribute every failure.** Each failure is classified by its earliest
   owner: scene or job specification, data, perception, estimated map,
   localization, estimator, reasoning, action, policy, runtime, safety, or
   evaluation. A repeatable cluster becomes a named repair at that owner.
8. **Repeat, then run the policy qualification suite once.** Development and
   validation runs are tuned against. When the combined model-backed candidate
   is ready, one policy qualification run is executed on the chosen policy
   qualification suite, and the result is final.

The loop is the point. Step 7 is not a report; it is the instruction that sends
work back to the epic that can fix it, and the loop repeats until the candidate
meets the bar or the product scope changes deliberately.

## The measurement is not the policy's claim

An attempt produces a number about itself: the policy's pane coverage. That
number is a claim, and this epic never reads it as the measurement. The
evaluator measures from the episode trace, whose samples carry the carrier's
pose and the gap it held, in the world frame, and the claim is kept beside it.

1. **Independent truth.** Pane coverage is recomputed from the carrier's pose: a
   cell of the pane counts as swept when the carrier, held inside the accepted
   gap range, passed over it. The swath credited at each pose is the engaged
   width the bed's curvature gives at that gap, `2√(2Rδ)`, which follows from
   the bed and the gap rather than from any bristle reading. The computation
   reads the episode replay, not the executor's credited points, joins, or
   projections.
2. **A disagreement invalidates the attempt.** When the claim and the
   independent measurement differ beyond the recorded tolerance, the attempt is
   unmeasured, not worse. It is attributed to its earliest owner — the
   projection, the join rule, the base of the ratio, or the frame — and repaired
   there. This is not hypothetical: a July 2026 attempt reported `37` of `37`
   strokes and `0.827` pane coverage against a recording that showed about half
   the window, biased to one side.
3. **Both bases are named.** Pane coverage over the whole pane and pane coverage
   over the reachable pane are separate numbers, reported separately. A base
   that shrinks with reach is not allowed to become the headline.
4. **A ratio is not a result.** Every reported pane coverage carries its panel,
   pane coverage band, and column profile, because one ratio cannot show a
   gradient. A strongly one-sided profile is a defect even when the ratio looks
   healthy.
5. **The trace must carry what the measurement needs.** It carries the
   carrier's pose and the gap at every sample. A trace that can only reproduce
   the measurement with the policy's help is a defect in the trace, not a reason
   to trust the policy.

A person must be able to check the number in minutes: the evaluator draws the
credited cells over a frame from the recording, and the person compares the
drawing with the recording. A drawing that cannot be read against the recording
is a defect in the evaluator.

The scorer is not the mover. Pane coverage that decides an outcome is computed
in this epic; a planner may compute a figure for its own control, and that
figure is not the one reported.

## Failure behaviour

An outcome is never inferred from the absence of a job record. A missing result,
a timeout, a crash, a lost prediction origin, an intervention that changed the
outcome, or a safe autonomous-incomplete ending is a recorded failure. So is an
external retry, which is not part of the attempt.

A refused actuator command or a refused policy proposal is not a physical
failure. It is still a policy failure when it stops an eligible job from
completing, because the product claim is job completion, not the absence of
motion.

The report refuses to publish when it cannot stand behind the number:

- an attempt is missing, duplicated, or recorded against a manifest the job
  specification did not make eligible;
- the trace cannot be replayed to its recorded digests, or a trace entry was
  modified, reordered, or truncated;
- a mandatory job condition quota holds fewer eligible attempts than its
  declared minimum, so one easy condition could carry the result;
- the recorded backend-and-scene digest does not match the frozen candidate, or
  the aggregation would omit a failing quota from the overall figure;
- the stored-result root does not reproduce the root written when those stored
  results were generated;
- a counted job attempt was produced with oracle truth or another held-back
  input available to the policy.

Before the run, the manifests, quotas, and revisions are frozen and the outcomes
are not available to whoever selects them. After the run, the result is kept
exactly as produced and that policy qualification suite is never used as a
policy qualification suite again: it becomes regression data for the reliability
loop, repair returns to the earliest owner, and the next candidate is measured
on a fresh, preregistered, never-inspected policy qualification suite.

A failed policy qualification run does not get a second attempt on the same
policy qualification suite, an adjusted counting rule, or a relabelled outcome.
It gets a repair and a new policy qualification suite.
