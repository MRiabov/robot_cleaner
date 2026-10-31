# Record readers

A record has one reader. The reader decides the record's type, where it is
stored, and what may serialize it, because an internal answer that reached the
policy would end the experiment before it started.

There are three readers.

| Reader | May read | May not read |
| --- | --- | --- |
| the policy | what the policy is given at one step: channels, calibration, frames, the localization estimate, measured robot values, semantic identity, and an explicit note for every channel that is missing, occluded, unsupported, stale, or failed | the exact simulated pose, the expected outcome, the counted job attempts, or any target the evaluator holds back |
| training | paired inputs and their answers, including the exact simulated pose, for fitting and adaptation | the held-out qualification manifests and their outcomes |
| the evaluator | the job specification, the expected outcome, the counted job attempts, and every per-attempt record | nothing it needs to report; it is the last reader |

## The rule

**Three readers, three records.** The separation is physical: three types, three
paths, three things that may serialize one. It is not one type with a field that
says who is looking, and naming a field "internal" is not a separation. A record
that two readers can both read is a defect unless it is on the authorized join.

**One authorized join.** The readers meet at stable scene, frame, time, and
attempt identity — a scene id, a semantic id, a step index, and an attempt id —
and only through a key the evaluator issues. The join answers "what did the
policy see at the step this happened"; it never reconstructs a hidden answer for
the policy.

**A serializer is a reader.** If a file writer can write a held-back field, the
policy can read it through the file. The writer belongs with the reader that
owns the record.

**The trace is append-only.** An episode trace records what happened and is
replayable to the same digests. A record that can be edited after the fact
cannot support a result.

## Where it is enforced

- The scene handoff keeps the policy-visible channel, the training pair, and the
  evaluator's job specification as three separate records, and tests prove that
  the policy path cannot acquire a held-back field by serialization or by an
  adapter setting.
- The experiment record names its prediction origin, so an oracle-truth result
  cannot be read as a model-backed one.
- The qualification report is produced from the evaluator's per-attempt records
  and cannot be recomputed from a policy-visible record.

The models themselves are owned by the feature that produces them; see
[the data-model index](data-models.md).
