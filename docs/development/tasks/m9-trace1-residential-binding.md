# M9 TRACE-1 Residential Observation Binding

Status: `[-]` In progress

## Observable Outcome

This batch binds policy-safe residential `OBS-1` frames into the merged
append-only `TRACE-1` schema. Every raw record retains enough immutable source,
mapping, sensor, frame, sequence, and simulation-time identity to reject an
episode that silently changes its materialized environment or observation
frame.

The batch implements record construction and alignment rules only. It does not
claim a representative motion-qualified Genesis episode while the exact
full-scene reset remains outside the accepted stationary envelope.

## Dependencies And Scope

- Depends on the active residential `OBS-1` and `TRUTH-1` integration slices
  and the merged TRACE schemas from PR #97.
- Consumes `PolicyObservation`, not raw Genesis state or evaluator truth.
- Starts no backend, scene, build, step, renderer, or CI Genesis job.
- Performs no model-ready transformation, feature extraction, resampling,
  repair, dropped-record filtering, or outcome relabelling.

## Delivered Contract

`TraceIdentity` now carries:

- environment-configuration, stage-inventory, sidecar-inventory, and
  runtime-mapping digests;
- runtime-mapping and sensor-rig revisions;
- scene, sensor, sensor-frame, and site-frame identities.

`policy_observation_trace_record` copies that identity plus the observation's
sequence and simulation time into one raw record. Payloads remain immutable
references to observation, command, result, faults, or dynamic events.

Command and result references are required as a pair because the current
runtime command boundary is synchronous. A record with no observation,
command, fault, or dynamic-event reference fails as unobservable. A trace still
rejects reordered sequence/time or any identity change, including a runtime
mapping change within one episode.

The [physically separated episode storage](./m9-separated-episode-storage.md)
writes raw records to a dedicated trace root. Each append exclusively locks the
stream, validates the complete resulting `RawTrace`, and writes one canonical
hash-chained JSONL envelope. Replay fails on schema, identity, sequence, time,
partial-write, record-digest, or chain disagreement; it never repairs or drops
a record.

## Acceptance Scenarios

- Given consecutive residential observations, when raw records are appended,
  then complete provenance and deterministic trace digest are retained.
- Given a command without its result, when a record is validated, then it fails
  as action/result misalignment.
- Given a record with no observable payload reference, when it is validated,
  then it fails rather than disappearing from the episode denominator.
- Given a runtime-mapping, environment, sensor, or frame change inside one
  trace, when replay is validated, then the trace fails as identity mismatch.

## Verification

```bash
just check
uv run --locked pytest -n 0 -q \
  tests/general/evaluation/test_raw_trace.py \
  tests/general/simulation/test_residential_trace_binding.py \
  tests/environment_generation/test_residential_truth_binding.py
just file-size
```

## Remaining TRACE-1 Gates

- Record a representative measured Genesis episode with actual bounded M3
  commands/results, faults, and policy observations after the full-scene reset
  boundary is remediated.
- Populate the physically separate stores with representative measured
  policy/training/evaluator/trace records and exercise authorized joins.
- Exercise dynamic-site events and safe incomplete/failure outcomes without
  dropping, repairing, or relabelling records.
- Replay every accepted compatible M8 scene family and prove stable outcome
  digests under the documented revisions.

## Completion Checklist

- [x] Complete OBS provenance enters every constructed raw record.
- [x] Command/result and observable-payload alignment fail closed.
- [x] Mapping/frame/time/sequence changes are rejected.
- [x] No evaluator truth or model-ready transform enters TRACE-1.
- [x] Raw records have a physically separate locked, hash-chained append-only
  writer and fail-closed replay reader.
- [ ] Representative measured Genesis episodes are recorded and replayed.
- [ ] Every accepted compatible M8 scene passes the trace contract.
