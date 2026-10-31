# Policy experiments

One experiment record per measurement, named `YYYY-MM-DD-<label>.md`. An
experiment record states the question, the hypothesis, the data and splits, the
configuration, the exact CLI invocations, the machine, the outcome, the
failures, and the paths of the job records, episode traces, and other outputs it
produced. A decision links to an experiment record; it never copies its numbers.

An experiment record is written when a measurement has actually run. A question
that has been preregistered but not run gets an experiment record too, and that
experiment record says `Not run` and carries no numbers. Inventing a result is
worse than having none: a number that cannot be reproduced from the invocation
in the experiment record and a revision is not a measurement.

The policy has three questions it needs answered, in this order.

## What this is

| Question | Experiment record | Status |
| --- | --- | --- |
| Can the data the four real-weights probes need carry that claim at all? | [2026-10-30-model-input-audit](2026-10-30-model-input-audit.md) | Run; the audit fails on 24 findings |
| Does a model-backed answer change a policy decision beside an oracle-backed one? | [2026-10-30-paired-prediction-origin-comparison](2026-10-30-paired-prediction-origin-comparison.md) | Not run |
| What do real weights require of the interface, the data, and the latency budget? | [2026-10-30-real-model-probes](2026-10-30-real-model-probes.md) | Not run |

The first question has to be answered yes before the other two mean anything: a
probe run on data that cannot support the claim produces an interface opinion,
not a capability result. The larger measurement, whether the combined
model-backed policy reaches the 90% bar, is a
[policy qualification](../../glossary.md#policy-qualification) result and
belongs to [evaluation](../../evaluation/README.md); this directory does not
hold it.

Every stochastic run records its seed and the revisions it ran under: software,
scene generator, assets, simulator backend, parameters, prediction origin, base
weights, fine-tuning dataset, checkpoint, prompt, and policy. A measurement
without them is not repeatable, and a result that is not repeatable cannot be
compared with the next candidate.

## Read next

- [architecture](../architecture.md) for the loop a measurement exercises
- [perception](../perception.md) for the responsibility each experiment record
  tests
- [data](../data.md) for the audit rules an experiment record obeys
- [evaluation](../../evaluation/README.md) for how a qualified result is counted
