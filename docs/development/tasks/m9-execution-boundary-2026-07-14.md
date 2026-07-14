# M9 Execution Boundary — 2026-07-14 06:54 IST

Status: active implementation boundary recorded at `2026-07-14T06:54+01:00`

## Purpose

This note defines which Milestone 9 work may proceed in parallel while M8 and
the reopened Genesis mobility gate remain incomplete. It exists so an
implementation agent can make useful, mergeable progress now without treating
fixture-backed contracts as final environment, motion, data, or policy
evidence.

The authoritative batch definitions remain in the [robotic policy execution
tracker](./robotic-policy-execution-tracker.md#m9-batches-policy-ready-simulation-and-data-handoff).
This dated note narrows their current execution boundary; it does not weaken or
replace their acceptance criteria.

## State At This Boundary

At the timestamp above:

- M8 `P1`-`P4` are accepted. They provide the shared geometry/composition
  foundation, generated OpenUSD delivery contract, actual Genesis runtime-mesh
  review path, and normalized runtime asset/material path.
- M8 `O1`-`O9`, the qualified-spawn source introduced by `O5`, the complete
  task-oracle portfolio, the 1,000-environment corpus, and `M8-FINAL` are not
  accepted.
- `M3-R1` is reopened and not accepted. Existing reset/step, adapter, command,
  semantic-ID, and headless-CI boundaries remain usable, but current chassis
  and mast behavior cannot supply motion-qualified M9 evidence.
- Merged PRs `#63` and `#68` provide a substantial `ENVF-1` foundation:
  immutable artifact/revision bundles, request and configuration digests,
  requested/default spawn-ID admission, structured rejections, and a neutral
  lifecycle facade. The focused synthetic-artifact test suite currently passes,
  but `ENVF-1` remains recorded as in progress and not accepted.

## Work Authorized Now

The following code, tests, documentation, and fixture-backed demonstrations may
be implemented and merged now in dependency order. Each batch must preserve its
final interface and explicitly label evidence that still uses controlled
fixtures.

| Batch | Work that may proceed now | Evidence that still does not count |
| --- | --- | --- |
| `ENVF-1` | Complete artifact-reference, revision, registry, canonical-digest, request/configuration-identity, structured-admission, private spawn-selection, and lifecycle contracts. Bind tests to accepted M8 P2/P4 fixture artifacts where available. Prove that backend initialization never occurs after admission failure and that sessions expose no artifact paths, sidecar geometry, spawn qualification, task truth, or full request. | A manually constructed registry or synthetic spawn list does not prove admission of every completed M8 environment. File existence or matching caller-supplied metadata does not substitute for verification against the registered artifact closure. |
| `LOAD-1` | Implement the loader boundary, pre-initialization compatibility checks, no-re-export/no-repair behavior, OpenUSD stage plus native-terrain plus URDF assembly, interaction-role materialization, and semantic-root/prim/runtime mapping against accepted P2-P4 fixtures. Before scene build, materialize every `KINEMATIC_VISUAL` object through `gs.materials.Kinematic()` as a kinematic-solver-owned `KinematicEntity`; reject fixed/collision-disabled `RigidEntity` fallback. Add deterministic failure tests for mapping, role, runtime entity/solver type, asset, revision, and unsupported-content disagreement. | A P2/P3 fixture reset does not prove qualified spawn instantiation, complete initial-state application, collision/support clearance, every-scene loading, or measured drive/mast motion. Pixel equivalence does not excuse rigid materialization of visual-only context. Do not add fallback relocation, direct-pose repair, fake localization motion, or joint teleport as acceptance evidence. |
| `OBS-1` | Define policy-observation schemas for sensor-rig revision, RGB/depth/semantic/normal channel references, camera calibration, site/robot/sensor frames, simulation timestamps, policy-visible localization, measured robot state, semantic identity, missingness, occlusion, unsupported channels, and staleness. Implement deterministic fixture capture and cross-view/frame/time validation. | The raw internal M3 `SimulationObservation`, including its exact simulator chassis pose, is not the policy-visible observation API. Fixture calibration does not qualify final robot extrinsics, real M8 visibility coverage, or sensor throughput. |
| `TRUTH-1` | Implement physically separate policy-visible, training-only, and evaluator-only record types, storage paths, serialization permissions, authorized join keys, and mutation tests proving that exact simulator pose, spawn qualification, targets, routes, expected outcomes, and completion denominators cannot enter policy inputs. | Naming a field or module `internal` is not an access or serialization boundary. Synthetic oracle fixtures do not demonstrate complete M8 task truth or policy-safe joins across the final scene set. |
| `TRACE-1` | Implement append-only raw record schemas and readers/writers for observations, bounded commands/results, faults, revisions, dynamic events, separately held evaluator truth, canonical trace digests, deterministic replay, and frame/time/action-alignment failures. Exercise them with deterministic neutral and static-Genesis fixtures. | A fake-adapter episode, direct free-base velocity write, fake localization update, direct mast endpoint assignment, or static scene replay is not a motion-qualified job trace or representative M8 episode. No model-ready transformation belongs in this batch. |
| `POP-1` | Implement population-entry and reservation schemas, provenance and digest checks, development/validation/future-qualification/challenge separation, exact duplicate and versioned near-duplicate detection, sealed-outcome access rules, catalog determinism, and throughput-accounting interfaces using controlled manifests. | Fixture populations do not satisfy the M8 synthesis corpus, `ENV-011` reservation sizes/strata, real diversity, representative-consumer, or measured throughput requirements. No model or policy result may select, drop, replace, or relabel entries. |
| `DQA-9` | Implement the common-source audit schema, requirement-to-artifact mapping, structured failure and earliest-owner routing, mutation-test framework, invalidation semantics, and downstream-derivability checks for later DQA gates. Run it on available fixtures to validate the audit machinery. | `DQA-9` cannot pass, and M9 cannot close, until the accepted M8/M9 sources, real population reservations, representative traces, and required motion-backed evidence exist. A schema-complete or fixture-green audit is not data adequacy. |

## Work That Remains Blocked

The following outcomes must remain open regardless of how much foundation code
passes locally:

1. Loading **every accepted M8 scene** and proving neutral-manifest,
   stage-inventory, sidecar, asset-closure, terrain, robot, task, and runtime
   mapping compatibility requires the corresponding accepted M8 sources.
2. Requested/default spawn reset, complete initial-state application,
   post-materialization support/clearance validation, and no-relocation evidence
   require the accepted M8 qualified-spawn source introduced by `O5`.
3. Bounded chassis and mast command episodes, motion-derived observations, and
   motion-qualified replay require accepted `M3-R1`; current direct/free-base or
   endpoint behavior cannot fill the gap.
4. Representative RGB/depth/semantic/normal observations, final semantic
   persistence, visibility/missingness coverage, terrain/support truth, dynamic
   events, and evaluator task truth require the relevant accepted M8 object and
   final-qualification batches.
5. Population minima, split isolation, structural diversity, near-duplicate
   results, sealed reservations, and representative throughput require the
   accepted M8 1,000-environment corpus and `ENV-011` populations.
6. `LOAD-1`, `OBS-1`, `TRUTH-1`, `TRACE-1`, `POP-1`, `DQA-9`, and M9 final
   acceptance cannot be closed from fixture-only evidence. Any provisional
   implementation must be rerun against the exact accepted dependency
   revisions.

## Parallel-Implementation Rules

- Work in the tracker order and keep one coherent PR per batch or explicitly
  named sub-batch. A later contract may be designed against the prior public
  interface, but its acceptance status cannot jump the dependency graph.
- Consume M8 manifest, OpenUSD, sidecar, terrain, asset, semantic-ID, and spawn
  contracts; do not create an M9 scene parser, exporter, geometry authority, or
  second task oracle.
- Keep policy/runtime code independent of Genesis and `pxr`. Genesis-specific
  materialization and sensor capture remain under the simulation adapter.
- Do not modify the Genesis robot/motion implementation in parallel with
  `M3-R1` unless the work is based on that dependency branch and its merge order
  is explicit. Neutral schemas and fixture adapters should remain independently
  mergeable.
- Preserve three physical data views. Exact simulator transforms and semantic
  training truth are not made policy-visible merely because the final M8 data
  is unavailable.
- Every fixture-backed PR states the exact deferred real-source rerun and the
  dependency revision that will trigger it. Tracker checkboxes remain unchecked
  until their complete acceptance evidence exists.
- A newly accepted M8 or `M3-R1` revision invalidates affected fixture-derived
  assumptions. Rebase, bind the real source, rerun mutation/integration tests,
  and update evidence digests rather than grandfathering old results.

## Closure Pass After Dependencies Merge

Once the required M8 sources and `M3-R1` are accepted, resume from the latest
merged M9 foundation and perform one dependency-bound closure pass:

1. Register and verify the exact accepted M8 artifact bundles and qualified
   spawn candidates.
2. Materialize every compatible scene without re-export, repair, fallback
   relocation, or semantic remapping.
3. Reset the complete robot state and execute bounded drive/mast smoke using
   measured Genesis state.
4. Capture calibrated multi-channel observations and prove policy/training/
   evaluator separation against real M8 identities and task truth.
5. Record and deterministically replay representative nominal, exception,
   dynamic, terrain, fault, and recovery episodes.
6. Import the real population reservations, run leakage/diversity and throughput
   checks, and execute the representative non-learning consumer.
7. Run `DQA-9` against the exact artifacts. Route every inadequacy to its
   earliest M8, M9, or M3 source and regenerate invalidated dependents.

## Claim Boundary At The Recorded Time

As of `2026-07-14T06:54+01:00`, it is accurate to say that most M9 contract,
loader-foundation, observation-schema, truth-separation, recording/replay,
population-catalog, and audit machinery can be implemented and merged. It is
not accurate to say that M9, its real environment handoff, its motion episodes,
its populations, or `DQA-9` are accepted until the blocked closure evidence
above passes.
