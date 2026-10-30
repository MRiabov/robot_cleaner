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
