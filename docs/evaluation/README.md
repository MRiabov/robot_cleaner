# Evaluation

The epic that answers two questions about a job attempt: did it count, and did
it succeed. It owns the job record, the experiment result record, the episode
trace, the three readers, the policy qualification suite with its job condition
quotas, and the policy qualification result.

It does not decide what to do next. A failed attempt routes to the epic that
owns the earliest cause, and the repair happens there.

## Closes when

One policy qualification run, over every counted job attempt in a frozen mixed
policy qualification suite that was never tuned against, publishes a result at
the P2 tier: at least 90% successful autonomous job completion overall and in
every mandatory job condition quota, with zero critical safety failures across
the job-completion and challenge policy qualification sets. The same report
gives the P0 and P1 rates on their subsets.

The exit condition is the result, not the number of runs. A policy qualification
run that misses it is a kept result that closes nothing, becomes regression
data, and is followed by a fresh, preregistered policy qualification suite.

## Read next

- [Architecture](architecture.md): the job attempt, its job record and episode
  trace, the three readers, the reliability loop, and the one-run rule.
- [Features](features/README.md): [job records](features/job-records/README.md)
  and [policy qualification](features/policy-qualification/README.md).
- [Experiments](experiments/README.md): the dated experiment record of a
  measurement and what it must contain.
- [Decisions](ADR.md).
- [Counted job attempts](features/policy-qualification/data-models.md#counted-job-attempt):
  the one definition, which every other document links to.
- [The three readers](../general-architecture/record-readers.md): the
  conventions that keep the three views apart.
