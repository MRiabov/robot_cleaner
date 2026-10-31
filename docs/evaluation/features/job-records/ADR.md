# Job records decisions

Numbered decisions owned by the job-records feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. One experiment record carries a discriminated prediction origin

**Decided:** an experiment record holds a prediction-origin identity variant for
`MODEL`, `ORACLE`, `DETERMINISTIC`, `REPLAY`, `STUB`, or `HYBRID` prediction,
discriminated by its type. Fields that belong to one variant cannot be populated
on another, and a model-backed requirement is checked against the variant rather
than against a free-text note.

**Why:** the record is the only place where "who answered this question" is
stored, and a single optional string would let an oracle-truth run be read as a
model-backed one by editing one field.

**Rejected:** one flat record with an origin name and optional origin fields,
which makes the invalid combinations representable.

2026-10-30

## Open questions

- [01](#01-one-experiment-record-carries-a-discriminated-prediction-origin) is
  one record per attempt. A combined policy uses several origins in one attempt:
  is one record enough to attribute a job outcome, or is a record per origin
  needed?
- The episode trace is built by the simulation handoff from
  `robot_cleaner.evaluation.evidence.trace`, so the producer imports the
  consumer's record, and the model is absent from
  [the data-model index](../../../general-architecture/data-models.md). Does the
  trace belong to the runtime and simulation that write it, with evaluation
  reading a versioned record, or does it stay here as a published contract
  because the reader must survive a backend change? The answer moves the model,
  the store, and the index.
