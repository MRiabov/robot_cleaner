# Job records testing

The integration tests for the stored results this feature produces. Unit tests
live beside the code. There is no `scripts/manual-verification/job-records/`
entry point yet, so every test below runs through pytest.

## Integration

### One attempt keeps one outcome and one reason set

#### Setup

Build a completed model-backed invocation with an output identity, a failed
target-selection assessment, a changed policy decision, and a rejected
authorization.

#### Exercise

Create the experiment result record through
`tests/general/evaluation/test_policy_evidence.py::test_completed_model_result_keeps_each_effect_independent`.

#### Verify

The five answers are independent: the invocation is completed, the capability is
failed, the policy effect is changed, the authorization is rejected, and the job
is incomplete. A timed-out invocation, exercised by
`test_timeout_preserves_transport_failure_and_unevaluated_stages`, leaves
capability, policy effect, and authorization unevaluated and fabricates no
output identity.

#### Fail

An invocation whose prediction origin is oracle truth, assessed against a
model-backed requirement, is refused with
`EVID_MODEL_ORIGIN_MISMATCH`, as proved by
`test_oracle_cannot_satisfy_model_backed_responsibility`.

### A policy observation record cannot acquire a held-back field

#### Setup

Configure four distinct stored-data roots and produce one matching policy
observation record, training pair, and evaluator record for the same step.

#### Exercise

Append each through its own store, then request an authorized training join
through `tests/environment_generation/test_truth_separation.py`.

#### Verify

Bytes exist only beneath the owning root, the join requires an identical
complete key, and the policy view refuses simulator or evaluator truth injected
into it.

#### Fail

A reference from another namespace, a mismatched join key, or a shared physical
root is refused by
`tests/general/simulation/test_separated_episode_storage.py`.

### A modified trace is refused rather than replayed

#### Setup

Write a trace, reopen it, and then produce each of the mutations: a partial
line, valid JSON with one modified entry, a duplicate sequence, a time
regression, and an actuator command reference without its result.

#### Exercise

Run the episode replay over each
`tests/general/evaluation/test_raw_trace.py::test_replay_preserves_all_raw_records_and_canonical_digest`
and
`tests/general/simulation/test_separated_episode_storage.py::test_trace_replay_fails_closed_on_partial_or_modified_jsonl`.

#### Verify

The intact trace replays to the recorded digests in the recorded order. Every
mutation is refused with a stable reason, and a refused append leaves the stream
byte-identical.

### The checked-in experiment result record regenerates byte for byte

#### Setup

Take the checked-in example at
`tests/fixtures/m10/evid1-model-boundary-rejection.json` and an empty output
directory.

#### Exercise

Run `scripts/qualification/generate_probe_fixture.py` into the directory, as
exercised by
`tests/general/evaluation/test_policy_evidence.py::test_generator_reproduces_checked_in_fixture`.

#### Verify

The generated experiment result record and its SHA-256 digest match the
checked-in example exactly, and the serialized experiment result record contains
no raw or secret-bearing field.
