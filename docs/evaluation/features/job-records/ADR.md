# Job records decisions

Numbered decisions owned by the job-records feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. One experiment result record carries a discriminated prediction origin

**Decided:** an experiment result record holds a prediction-origin identity
variant for `MODEL_PROVIDER`, `ORACLE_REFERENCE_POLICY`, `RULE_BASED`,
`EPISODE_REPLAY`, `STUB`, or `HYBRID` prediction, discriminated by its type.
Fields that belong to one variant cannot be populated on another, and a
model-backed requirement is checked against the variant rather than against a
free-text note.

**Why:** the experiment result record is the only place where "who answered this
question" is stored, and a single optional string would let an oracle-truth run
be read as a model-backed one by editing one field.

**Rejected:** one flat experiment result record with an origin name and optional
origin fields, which makes the invalid combinations representable.

2026-10-30

### 02. The evaluator owns the stored-result format

**Decided:** the episode trace, the job record, and the experiment result
record are this feature's stored-result contract. A producer imports that
contract and fills in the stored result; it does not define the shape itself.
The simulation handoff writes the trace from the events the runtime produces,
and it uses the published data models. The reader separation is unchanged.

**Why:** the experiment result record is the evaluator's input, and a producer
that defines its own stored results can shape what they show. The
[data-model conventions](../../../general-architecture/data-models.md#the-rules)
give the shape to the producer; the experiment result record is the exception,
because the consumer is the one that has to be able to measure the producer. The
simulation handoff already imports
`robot_cleaner.evaluation.features.job_records.trace`, so the dependency exists
in fact; this entry makes that dependency part of the published contract, and
[the file trees](file-trees.md) move the data model to it.

**Rejected:** moving the trace to the runtime and simulation and letting the
evaluator read a versioned stored result. That follows the producer rule, but
it lets the measured side decide what counts as a stored result and couples
the evaluator to whatever each producer chooses to write.

2026-10-31

### 03. Serialized names change without an alias

**Decided:** a serialized field, enum value, or reason code takes its glossary
name in one change. No reader accepts the old key, no alias is written, and an
old-format stored result stops parsing. Every fixture, lock manifest, and
derivation revision that depends on the changed keys is regenerated rather than
migrated.

**Why:** the recorded formats are the project's contract with its future
readers, and a compatibility layer would keep the old vocabulary alive in every
reader for the life of the repository. The clean break makes the rename one
reviewable format change instead of two formats maintained indefinitely. Genesis
era records are already historical because MuJoCo replaced Genesis as the
simulator backend
([simulation ADR 03](../../../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).

**Rejected:** an aliasing reader that accepts both names, which hides the old
vocabulary in every parser and keeps two schemas to test.

2026-10-31

## Open questions

- [01](#01-one-experiment-result-record-carries-a-discriminated-prediction-origin)
  is one experiment result record per attempt. A combined policy uses several
  origins in one attempt: is one experiment result record enough to attribute a
  job outcome, or is an experiment result record per origin needed?

## Resolved questions

- The episode trace is built by the simulation handoff from
  `robot_cleaner.evaluation.features.job_records.trace`, so the producer imports
  the consumer's experiment result record, and the data model was absent from
  [the data-model index](../../../general-architecture/data-models.md). Does the
  trace belong to the runtime and simulation that write it, with evaluation
  reading a versioned stored result, or does it stay here as a published
  contract because the reader must survive a backend change? The answer moves
  the data model, the store, and the index. *Answered (owner, 2026-10-31):* it
  stays here as a published contract. The evaluator owns the stored-result
  format because the measured side must not shape its own stored results
  ([02](#02-the-evaluator-owns-the-stored-result-format)); the data model moves
  to this feature's published contract, the store moves with it, and the index
  lists it.
