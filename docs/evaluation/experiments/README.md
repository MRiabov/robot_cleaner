# Experiments

One dated record per measurement. A measurement belongs to the epic whose
question it answers, so there is no global experiments directory and no record
holds more than one result.

The file name is `experiments/<YYYY-MM-DD>-<path-label>.md`. The date is part of
the name because the numbers belong to a hardware, package, and candidate
revision; a record without a date cannot be told from a later one that replaced
it.

## What a record holds

| Part | What it states |
| --- | --- |
| Question | the one thing the measurement answers |
| Hypothesis | what was expected, and what result would refute it |
| Data and splits | the exact manifests, seeds, reservations, and which of development, validation, challenge, or a reserved qualification suite they came from |
| Configuration | the revisions in force: software, policy, prediction origin, checkpoint, prompt, threshold, simulator backend, generator, assets, and job specification |
| Recipes | the exact entry points that were run, with their arguments and working directory |
| Machine | CPU or GPU type, core count, memory, and the time each phase took |
| Outcome | the measured result, with its uncertainty and the number of attempts behind it |
| Failures | every attempt that failed, timed out, was refused, or was not evaluated, and why |
| Records produced | the paths of the job records, episode traces, qualification result, reports, and renders it created |

Stochastic work records its seeds and the parameters those seeds produced. A
result that names a model-backed prediction names its prediction origin, and the
checkpoint, prompt, and threshold revisions behind it.

## The rules

- **A decision links to the measurement; it never copies the numbers.** The
  record owns the figure, the ADR owns the choice, and a copied number is a
  second home for one fact.
- **A record is never rewritten to match a later result.** A correction is a new
  record that links to the one it supersedes.
- **Every figure says where it came from:** which machine, which seed, which
  revision, and how many attempts.
- **Failures stay in.** A record that lists only the runs that worked is a
  promotion, not a measurement.
- **A record that cannot be reproduced is not a result.** Either the recipes are
  sufficient to repeat it, or what it measured is not known.

## Read next

- [Architecture](../architecture.md): what the measurement feeds.
- [The docs conventions](../../docs-conventions.md#experiments): where an
  experiment directory belongs and how a record is named.
- [The five questions](../features/job-records/README.md#the-five-questions):
  what a model-backed experiment must answer separately.
