# Policy qualification testing

The integration and end-to-end tests for the policy qualification suite, the
quotas, the counted job attempts, and the one-run rule. Unit tests live beside
the code. The manual acceptance is the owner reading the published report, and
it has no entry point yet.

## Integration

### A manifest set chosen in advance is fixed and disjoint from every other split

#### Setup

Build a manifest plan with development, validation, future policy qualification,
and challenge blocks, then a catalog whose reservations carry structural
signatures.

#### Exercise

Reserve the splits through
`tests/general/evaluation/test_population_catalog.py::test_catalog_preserves_sealed_split_reservations`.

#### Verify

The separator is computed from the reservation set: no result exists for a
reservation before its run, no unit appears in two views, and no unit is counted
eligible except by the job specification. The catalog digest covers every
reservation.

#### Fail

`test_reservation_rejects_duplicate_selection` and
`test_catalog_rejects_entry_overlap_across_splits` prove that a duplicated
entry, a shared manifest, or a repeated structural signature is refused instead
of counted twice.

### A per-scene policy qualification result reproduces its exact inputs

#### Setup

Take the checked-in corpus facts and the predicate set they were qualified
against.

#### Exercise

Recompute the result through
`tests/qualification/evaluation/features/policy_qualification/test_environment_checked_in_evidence.py::test_checked_in_qualification_result_matches_current_inputs`.

#### Verify

The rebuild CLI invocation reconstructs the result from the checked-in inputs,
and its digest and outcome counts match the stored result. The result data model
does not recompute its own arithmetic
([general ADR 04](../../../general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail)).

#### Fail

A changed scene fact, predicate, or input digest produces a different digest and
the test refuses the mismatch rather than accepting the stale result.

## E2E

### The policy qualification run meets every quota

Planned, because no policy episode can be run until the articulated robot moves
through contact. The test will live in
`tests/qualification/qualification/test_qualification_run.py`.

#### Setup

A frozen policy qualification suite of at least 100 completion-eligible
manifests with at least 20 eligible attempts in every mandatory job condition
quota, a separate challenge set, and one candidate revision.

#### Exercise

Run the policy qualification once, with the runtime executing every attempt and
no human input after the start.

#### Verify

Every manifest contributes exactly one attempt in the report, the observed rate
meets `AUT-009` overall and in every quota, the challenge run records no
critical safety failure, and the job records and episode traces reconcile with
the published figures.

#### Fail

A timeout, crash, missing result, lost prediction origin, intervention, or safe
autonomous-incomplete ending appears as one failed attempt and lowers the rate;
a reused policy qualification suite, an under-filled quota, or a modified job
record or episode trace makes the report refuse to publish.

#### Mocked

The model provider is the only external paid dependency and is recorded through
its prediction origin. The simulator, the runtime, the storage roots, and the
report are real.
