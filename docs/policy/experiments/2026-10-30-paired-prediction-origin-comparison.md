# Paired prediction-origin comparison, 2026-10-30

## Question

When a model-backed origin answers the same prediction request as an
oracle-backed or rule-based origin, does the difference change a policy
decision? Not "is the prediction accurate" — that is a separate question with a
separate experiment record. The job outcome is measured by the policy
qualification suite, not here.

## Hypothesis

A model-backed answer is worth its latency and cost only when it changes what
the policy does: the pane it chooses, the base pose it drives to, the route it
takes, the pass it repeats, or the recovery it attempts. A model-backed origin
that agrees with the rule-based answer on every paired sample has added cost and
no capability, and that result is recorded as such rather than reported as
agreement.

## Method

Not run. The design is fixed here so the first run cannot choose its own
comparison after seeing the answers.

Revised 2026-10-31 before any run: the fifth result, "what the job outcome was
under each", is removed. The comparison-only rule excludes the candidate from
controlling the robot, so no job outcome under the candidate exists. At the
first run the choice would have been between reporting it unmeasurable and
letting the candidate drive, and neither is a measurement.

Here the candidate is the model-backed origin under evaluation, and the baseline
is the rule-based or oracle-backed origin it is compared with. It is not the
software revision that the policy qualification documents call a candidate.

One prediction request is built from one revision of the belief state and sent
to at least two origins. The request digest is identical across invocations;
each invocation carries its own origin, weights, prompt, configuration, and
timeout, and its own digest. Candidate output is comparison-only in this
measurement: it may not control the robot.

For each pair the experiment record holds four separate results:

1. Whether the invocation completed, failed, timed out, or was unsupported.
2. Whether the output was correct for the declared responsibility.
3. Whether the output changed the policy decision.
4. Whether the runtime would have accepted either resulting policy proposal.

The pair is usable only when both invocations read the same policy observation,
belief-state, job, and instruction revisions. A pair whose inputs differ, or
whose candidate input contains oracle truth, is a plumbing defect and is
discarded before any comparison is drawn.

## What would be compared

The first comparison is pane selection and cleaning-start refinement over a
fixed set of scenes: the rule-based plan against a model-backed target, with the
oracle-backed target as the upper bound. The second is the cleaning-base pose
and the route to it. Both are chosen because a difference there changes which
window is attempted and which bounded pass is proposed, which is a downstream
decision rather than a metric.

## What is missing before it can run

- A reference loop that produces the same request from the same revisions for
  every origin. The loop is described in [architecture](../architecture.md) and
  is not built.
- Audited paired input. The current input audit fails, so any pair today would
  be built on supply that cannot support the claim; see
  [2026-10-30-model-input-audit](2026-10-30-model-input-audit.md).
- A model-backed origin with a frozen weights revision. None exists.

## Failures and limits

Not run, so there is nothing to reproduce and no number to quote. An experiment
record that claims a paired result before the input audit passes would be
measuring the fixture, not the policy.

## Records

None. This experiment record is a preregistration, not a measurement.
