# Agent Task: M9 ENVF-1 OpenUSD Artifact Admission

Status: `[-]` Fixture foundation complete; real-source closure pending; not
accepted Owner: Maksym Riabov Branch: `feature/m9-envf1-complete-admission`
Base: `origin/main`

## Outcome

`ENVF-1` admits one immutable M8 build bundle before any simulator backend can
start. The request contains content-addressed neutral-manifest, OpenUSD stage,
sidecar, asset-closure and resolver-context artifacts; their exporter, loader,
schema and runtime revisions; and an optional spawn-candidate selection. It
creates separate request and equivalent-environment identities and exposes only
the latter provenance, never the scene, stage paths, sidecar geometry, spawn
qualification, or exact simulator state to a policy-facing consumer.

`LOAD-1` owns the next step: stage loading, native terrain/robot assembly,
qualified-spawn instantiation, initial-state application and the resolved
semantic-root/prim/runtime mapping. Its accepted P2 fixture foundation exists,
but its complete-scene closure still requires the accepted M8 qualified-spawn
source and motion-backed M3-R1 rerun. `OBS-1` owns policy-visible observations;
raw M3 adapter snapshots in this batch remain explicitly internal.

## Source Requirements

- [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff).
- [`ENVF-1` and `LOAD-1`](./m9-implementation-tracker.md#delivery-map).
- [OpenUSD delivery boundary](../../simulation/scene/ADR.md#0004-scenes-compose-from-aggregates-region-trees-and-asset-leaves).
- [M8 P2 delivery contract](./m8-implementation-tracker.md#p2--openusd-delivery-and-genesis-stage-import-foundation).
- [M8 spawn contract](../../software/simulation/architecture.md#51-p0-procedural-residential-environment-generation).

## Contracts And Invariants

- Every file artifact is addressed by immutable SHA-256 bytes. The stage also
  has a canonical resolved-stage inventory digest, so semantically equivalent
  USDA/USDC serializations are not mistaken for distinct environments.
- An asset-closure artifact and resolver-context digest are mandatory. A root
  stage hash alone cannot admit a dependency graph whose references resolve
  differently on another machine.
- Canonical digests use sorted-key, compact JSON with standard finite JSON
  numbers only. `request_id` belongs to `request_digest` but is excluded from
  `environment_configuration_digest`.
- The factory verifies registered artifact metadata, exact file bytes, supported
  revisions and qualified/default spawn selection before it calls a backend
  builder. It does not re-export, repair, relocate or select an alternate spawn.
- The P2 sidecar carries its sidecar and resolved-stage-inventory schema
  revisions. Admission parses that simulator-neutral contract, recomputes its
  semantic inventory digest, and binds its exporter and stage-inventory claims
  to the registered bundle without importing `pxr`.
- The P4 asset closure records each authored reference, resolved file, and exact
  digest in canonical order. Admission recomputes the resolver-context digest
  and verifies every closure member, so an unchanged closure file cannot conceal
  changed referenced bytes.
- A lifecycle session exposes only its two digests. It has no public factory
  request. Its current raw M3 observation envelope is explicitly internal and
  must not be used as the eventual policy-observation API.
- `ENVF-1` has no Genesis or `pxr` dependency. `LOAD-1` will own the adapter and
  may consume the private admitted request plus resolved spawn ID.

## Acceptance Scenarios

### Equivalent configuration, distinct request

Given two request IDs naming the same registered files, metadata, revisions and
spawn selection, then both requests have different request digests and the same
environment-configuration digest; the admitted lifecycle session exposes only
those identities.

### Artifact or closure mutation

Given a different stage, inventory, sidecar/schema, asset closure/resolver
context, or changed file bytes, then admission fails with the narrow structured
reason before the builder is called.

### Spawn and revision disagreement

Given an unsupported backend/robot/etc. revision or a spawn not qualified for
the registered bundle, then admission fails without an alternate-spawn fallback.

## Required Verification

```bash
just check
just file-size
just test-general
uv run --locked pytest tests/general/simulation/test_environment_factory.py tests/general/simulation/test_runtime_assets.py tests/genesis/geometry/test_openusd_export.py tests/genesis/environment/test_residential_load_fixture.py -q
```

## Demonstration Or Evaluation Artifacts

The evidence now exercises the accepted M8 P2 exporter/sidecar contract and a
prepared P4 runtime GLB/USD/texture closure in addition to mutation-focused
unit fixtures. It proves fixture-level artifact admission only—not admission of
every current M8 environment, qualified-spawn initialization, a motion-backed
Genesis episode, policy data, or model quality. The mandatory closure rerun must
register every exact accepted M8 bundle and its accepted qualified spawn source.

## Documentation Impact

The M9 execution tracker keeps `ENVF-1` unchecked and records the fixture
foundation plus its mandatory complete-M8 rerun. The milestone objective and
numbering are unchanged.
