# Record reader separation

Every stored result has one reader: the policy, training, or the evaluator. The
stored results are the job record, the episode trace, the experiment result
record, the policy observation record, the training pair, and the evaluator
record. The reader owns the type, its storage, and its serializer, because an
internal answer that reached the policy would end the experiment before it
started.

There are three readers.

| Reader | May read | May not read |
| --- | --- | --- |
| the policy | what the policy is given at one step: channels, calibration, frames, the localization estimate, measured robot values, semantic identity, and an explicit note for every channel that is missing, occluded, unsupported, stale, or failed | the exact simulated pose, the expected outcome, the counted job attempts, or any target the evaluator holds back |
| training | paired inputs and their answers, including the exact simulated pose, for fitting and adaptation | the held-out policy qualification manifests and their outcomes |
| the evaluator | the job specification, the expected outcome, the counted job attempts, and the job record and episode trace of every attempt | nothing it needs to report; it is the last reader |

## The rule

**Three readers, three stores.** The separation is physical: three types, three
paths, and three serializers. It is not one type with a field that
says who is looking, and naming a field "internal" is not a separation. A type
that two readers can both read is a defect unless it is on the authorized join.

**One authorized join.** The readers meet at stable scene, frame, time, and
attempt identity — a scene id, a semantic id, a step index, and an attempt id —
and only through a key the evaluator issues. The join answers "what did the
policy see at the step this happened"; it never reconstructs a hidden answer for
the policy.

**A serializer is a reader.** If a file writer can write a held-back field, the
policy can read it through the file. The writer belongs with the reader that
owns the type.

**The trace is append-only.** An episode trace records what happened and is
replayable to the same digests. An episode trace that can be edited after the
fact cannot support a result.

## Where it is enforced

- The scene handoff keeps the policy-visible channel, the training pair, and the
  evaluator's job specification as three separate stored results, and tests
  prove that the policy path cannot acquire a held-back field by serialization
  or by an adapter setting.
- The experiment result record names its prediction origin, so an oracle-truth
  result cannot be read as a model-backed one.
- The policy qualification report is produced from the evaluator's job records
  and episode traces and cannot be recomputed from a policy observation record.

The data models themselves are owned by the feature that produces them; see
[the data-model index](data-models.md).
