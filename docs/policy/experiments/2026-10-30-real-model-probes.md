# Real-model probes, 2026-10-30

## Question

What do real weights require of the prediction request, the data, the output
forms, the latency budget, and the compute, before the interface is frozen? The
probe is the cheapest moment to find out; after the interface is fixed, the same
discovery costs a migration.

## Hypothesis

At least one of the four paths will not fit the first interface: a detector that
needs history rather than one frame, a 3D path whose uncertainty cannot become a
collision margin, a slow policy whose latency rules it out of the decision
envelope, or an action representation that cannot be bounded without changing
its meaning. A probe that fails this way has done its job; it is not a
capability result.

The working latency envelope is `400` to `700 ms` per call (owner estimate,
2026-10-31). It is a latency inside a one-second action chunk, not a decision
cadence: a path whose measured `p95` exceeds the chunk it feeds cannot supply a
counted decision without a bounded hold, and a path below it is not required to
spend the whole budget.

## Method

Not run. One candidate robotics predictor is probed along four paths. The probe
asks what the same weights require of each path, not which predictor to choose:
the policy is a composition of task-specific model-backed predictors, and within
a role one predictor answers unless a measured failure forces a second one
([policy ADR 03](../ADR.md#03-the-policy-composes-task-specific-model-backed-predictors)).
Four probes are preregistered, one per path:

| Probe | Reads | Returns | What it must establish |
| --- | --- | --- | --- |
| Image-space perception | Policy-visible RGB by camera role, calibrated | A region, mask, keypoint, or pointing result with a class and a confidence | Whether one frame is enough, and how the output survives reflection, spray, and partial occlusion |
| Learned 3D placement | Synchronized RGB and depth, calibration, policy-safe localization | A site-frame placement, extent, or conservative occupied region with an uncertainty | Whether the uncertainty can be turned into a collision or reach margin |
| Slow reasoning | Belief state, job specification, instruction, policy history, selected images | Mission constraints, priorities, semantic subgoals, a recovery choice, or a clarification | Whether the context fits, and what latency and cost a low-rate policy carries |
| Fast embodied action | An ordered policy-observation history, localization, slow context | A bounded action chunk or a spatial goal for navigation, or target and supervision outputs for alignment and cleaning | Whether the action can be bounded, attributed to a revision of the belief state, and refused when stale |

No probe may emit a mast, contact, water, or brush-coverage actuator command;
the alignment and cleaning probe stops at the target and the supervision output.
This is
[cleaning ADR 01](../features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)
applied to the probe.

## What each probe records

Each probe records the responsibility it tests and why that responsibility
matters to job completion; the model provider, weights, licence, and where they
came from; the inputs and the history order; the output form; the dataset,
labels, split, and preprocessing revisions; whether the weights are frozen,
prompted, adapted, or fine-tuned; the compute, memory, latency, cadence, and
cost; the rule-based baseline and the oracle-backed upper bound; the ablations;
the capability result; and the effect of an error on the target, the route, the
authorization, and the job outcome.

A probe result that cannot fill all of those fields is an exploratory note, not
a capability result.

## Why it has not run

The input audit fails. Fourteen input roles are missing from the audited supply
and ten required conditions are uncovered, so a probe today would run on data
that cannot support the claim it is meant to make. See
[2026-10-30-model-input-audit](2026-10-30-model-input-audit.md).

Running the probes on the excluded pane-selection fixtures would answer a
question about a fixture, and would then be quoted as if it were a question
about the policy. That is the failure this sequencing exists to prevent.

## What the probes decide

Together the four results say which capabilities the one predictor actually
carries, as opposed to approving an answer software computed first, and which
path needs a different input or output form. That commitment is fixed before
later capability results are inspected, and it cannot be narrowed after a
failure.

## Failures and limits

Not run. No weights revision, model provider, licence, latency, or cost figure
is recorded here, because none has been measured. The probe design is a
preregistration.

## Records

None yet. Each probe will write its own experiment record with its weights
revision, its CLI invocations, and its result paths when it runs.
