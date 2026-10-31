# Policy data

Where the data the policy is trained and evaluated on comes from, who may read
each stored result, how the splits stay separate, and the audit that must pass
before any of it carries a claim. The closed loop that consumes it is in
[architecture](architecture.md); the estimator it feeds is in
[perception](perception.md).

## Where the data comes from

The data is generated. A scene is created from a
[scene manifest](../glossary.md#scene-manifest) with a fixed seed, and every
stored result below belongs to that scene and that manifest revision. Nothing
comes from a physical job site; a field capture is product work with its own
privacy decision.

A generated scene contributes:

- The scene manifest, the [OpenUSD stage](../glossary.md#openusd-stage), and
  the [sidecar](../glossary.md#openusd-stage-sidecar), each by location and
  content hash, validated together before a backend may load them.
- One [terrain height map](../glossary.md#terrain-height-map) and the job site
  topology above it.
- The [job specification](../glossary.md#job-specification): target panes,
  expected manual and out-of-scope panes, the work region, the cleaning-base
  candidates, the water supply mode, and the geometry that supports each
  outcome.
- Rendered images and the semantic, normal, and bounds views that come from the
  same created geometry.

A run of that scene contributes:

- The [policy observation](../glossary.md#policy-observation) for every captured
  step: versioned sensor channels by camera role, calibration, frames,
  simulation time, semantic identity, measured chassis and joint values, and the
  reason for every channel that is not available.
- Every accepted [actuator command](../glossary.md#actuator-command) and its
  result, the faults, the events, the dynamic changes, and the job transitions,
  aligned on simulation time.
- The [episode trace](../glossary.md#episode-trace): the append-only trace of
  the episode, replayable to the same digests.
- The [job record](../glossary.md#job-record): how the attempt ended and whether
  it counts.

The training pair and the evaluator record are held away from the policy and
joined only by an authorized key. The training pair holds the exact sensor pose
in the job site frame and the labels derived from the created geometry. The
evaluator record holds the qualified spawn, the expected outcomes, and the job
record. Neither may be serialized into a policy observation, a prediction
request, or an episode trace.

For an embodied sequence the data must hold each policy observation and the
action it led to, in order, with the history the policy actually receives. An
actuator-command time that follows its result, or a channel set that mixes
capture times, makes the sequence unusable rather than merely noisy.

A fine-tuning run reads the policy observations and the actions they led to from
the development reservation, together with the training truth for the panes it
trained on. It never reads the validation, policy qualification, or challenge
reservations, and a checkpoint selected on any of them is leakage, not a result.

## The three readers

A stored result belongs to exactly one reader: the policy, training, or the
evaluator. The reader decides the type, where it is stored, and what may
serialize it. The three are physically separate directories and schemas, not one
type with a field that names who is looking; naming a field "internal" separates
nothing.

| Reader | May read | Must never read |
| --- | --- | --- |
| Policy | Policy observation, job specification, runtime state snapshot, its own history | Training pair, evaluator record, expected outcomes, exact simulated pose |
| Training | Policy observation record, training pair, scene geometry and labels, the job specification | Evaluator outcomes, policy qualification results, a held-out split |
| Evaluator | Episode trace, job record, evaluator record, the job specification, the policy qualification protocol | Nothing is withheld; it is the only reader that may compute an outcome |

A join between readers needs a stable scene, frame, and simulation-time key, and
the key is recorded on both sides. A stored result that only joins because two
files happen to have the same row order is not joined.

## Splits and leakage

Four reservations are made before any result is seen: development, validation,
future policy qualification, and challenge. They are disjoint at the manifest
level, and a manifest is never moved between them after a result exists.

Each validation set and each fresh policy qualification suite holds at least 100
unique completion-eligible job manifests and at least 20 eligible attempts in
every mandatory [job condition quota](../glossary.md#job-condition-quota). The
quotas cover property form and settlement, front, side, and rear access, target
height, ground material, the house-to-road grade bands, raised and terraced
frontage access, narrow access, hose-fed and tank operation, and a solvable
change at the job site. A job may belong to several quotas.

Leakage is checked at the scene, seed, and view level, from the scene artifacts
themselves and not from a flag a producer sets. The audit walks the policy,
training, and evaluator roots and fails when the same unit appears in two views,
when a reservation holds a result written before its run, or when an entry is
counted eligible without its job specification saying so. Duplicate and
near-duplicate manifests, the same seed reserved twice, and many views of one
scene counted as several scenes are all leakage. The challenge set stays
separate from every other reservation and is never used to select a checkpoint,
a prompt, a threshold, or a manifest.

A model-backed result or a policy result never chooses, removes, or relabels a
manifest. A physically impossible or fault-only manifest may leave the counted
job attempts only when the job specification said so before any result was seen,
and it then belongs to the challenge set.

## Seeds and revisions

Every generated scene has one integer [seed](../glossary.md#seed) and one
manifest that records the seed, the profile, the generator revision, the asset
catalogue revision, the terrain, the simulator backend revision, the sensor rig,
the robot revision, and the job revision. An omission resolves to the recorded
default, and the resolved value is recorded. One seed maps to one scene.

Every experiment record carries the revisions it was produced under: software,
generator, assets, simulator backend, parameters, prediction origin, weights,
prompt, and policy. A fine-tuned model-backed predictor records its base
weights, the fine-tuning dataset revision, the training configuration, and the
checkpoint digest; a checkpoint without those is not a revision. A stochastic
test or scenario records its seed and its parameters beside its result. A number
without those revisions is an anecdote.

## The data-adequacy audit

The audit answers whether the exact data a consumer is about to use can carry
the claim about to be made. It is not established once at the start of the work:
it is rerun whenever a schema, renderer, label set, calibration, scene
distribution, action representation, or observed failure changes.

The audit builds the set it judges; it does not read a declaration of it. For
one consumer it:

- enumerates samples by iterating a fixed seed range, or an exhaustive grid over
  the declared condition cells, so the same request produces the same samples;
- records one row per sample: the seed, the manifest and data revisions, the
  policy observation record or the scene artifacts, the training or evaluator
  label, and the capability the consumer will ask for;
- filters the rows to the consumer's accepted set — the capability, the
  operating slice, and the outcomes the consumer may see — and records the
  filter beside the result; and
- runs the checks below over the filtered set.

A declared source that cannot be opened at its recorded revision is
`SOURCE_UNVERIFIABLE`. A sample the filter removed is counted and reported
against the check it failed; it is never silently dropped, and the audit never
passes because a list was written to say so.

A field a producer can set to the passing value is not a measurement: the audit
computes the condition from the stored files and does not read a boolean that
defaults to `true`.

It checks, where each applies:

- where the data came from, that its revisions are kept and never overwritten,
  and that generation is reproducible from the recorded seed and manifest;
- schema, units, coordinate frames, timestamps, calibration, and semantic ids;
- label correctness, ambiguity, missingness, visibility, and negative examples;
- separation of the development, validation, and held-out splits, including
  duplicates and near duplicates;
- the isolation of the policy qualification splits, computed from the scene
  artifacts rather than read from a declaration: no result exists for a split
  before its run, and nothing was selected against a model-backed or policy
  outcome;
- how much of the declared operating domain and its failure conditions is
  represented, and how evenly;
- temporal continuity and observation-to-action alignment for embodied
  sequences;
- agreement between the render, the geometry, the dynamics, the job
  specification, the runtime events, and the counted job attempts;
- volume and effective diversity, including several seeds and scene families
  rather than one scene seen many times;
- the downstream target, route, authorization, job, and safety decisions the
  data is meant to support; and
- the error clusters the latest model-backed or policy attempt actually
  produced, including conditions no checklist anticipated.

A failed audit returns a structured failure and the earliest source that has to
change: `SOURCE_UNVERIFIABLE`, `SOURCE_COVERAGE_INADEQUATE`,
`LABEL_OR_TRUTH_INVALID`, `SCHEMA_OR_PLUMBING_INVALID`,
`CALIBRATION_OR_FRAME_INVALID`, `TEMPORAL_ALIGNMENT_INVALID`, `SPLIT_LEAKAGE`,
`DIVERSITY_INADEQUATE`, `TASK_EVIDENCE_INADEQUATE`, or
`STATISTICAL_POWER_INADEQUATE`. Every failure names the source revision and the
results that the repair invalidates.

The audit is per consumer, not per programme. A common-source audit covers what
every later consumer needs, and each consumer then audits the exact samples it
will read. The target decision and the execution pass first, because they are
the required capabilities. The current model-program audit is recorded in
[the input-audit experiment](experiments/2026-10-30-model-input-audit.md); it
fails on an empty sample set, and no probe is ready to claim a data basis.

## When the data is inadequate

An inadequate audit stops the downstream work. The repair happens at the
earliest owning source: scene generation, rendering, asset preparation,
policy-observation capture, record-reader separation, episode capture, scene-set
reservation, or the export that produced the labels.

The order is fixed: fix and test the source, regenerate what it produced,
invalidate the dependent checkpoints, results, and measurements, and rerun every
invalidated audit before the downstream work resumes. A route may therefore move
from an estimator back to the scene that feeds it.

These are not repairs, and each one invalidates the claim it was used to
support:

- filtering difficult or failing examples so a rate improves;
- filling a missing prediction input with oracle truth or a stored answer;
- hand-editing generated data instead of fixing its source;
- hard-coding a seed, scene, camera, pane, route, label, or expected answer;
- narrowing the operating slice after failures are seen, without changing
  [the product requirements](../prd.md) and
  [the development plan](../development-plan.md) first;
- training on held-out seeds or selecting a checkpoint on policy qualification
  data;
- counting repeated views or parameter variations of one scene as scene
  diversity; and
- recording a label, calibration, or missing-condition defect as ordinary
  uncertainty.

A previously passing audit can fail later, when error analysis of a model-backed
prediction exposes a missing condition or a broken correlation. That is the
audit doing its job. The downstream work pauses, the source is repaired through
a named batch, and the audit is rerun against the new revision.
