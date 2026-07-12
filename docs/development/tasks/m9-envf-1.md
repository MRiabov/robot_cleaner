# Agent Task: M9 ENVF-1 OpenUSD Artifact Admission

Status: In progress; not accepted
Owner: Maksym Riabov
Branch: `feature/m9-openusd-admission`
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
semantic-root/prim/runtime mapping. It cannot begin until M8 P2 has delivered
the actual exporter/sidecar and M8 has a qualified spawn source. `OBS-1` then
owns policy-visible observations; raw M3 adapter snapshots in this batch remain
explicitly internal.

## Source Requirements

- [Milestone 9](../../software/implementation-plan.md#milestone-9-policy-ready-simulation-and-data-handoff).
- [`ENVF-1` and `LOAD-1`](./robotic-policy-execution-tracker.md#m9-batches-policy-ready-simulation-and-data-handoff).
- [OpenUSD delivery boundary](../../decisions/0004-aggregate-scene-composition.md#openusd-delivery-boundary).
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
PYOPENGL_PLATFORM=egl uv run --locked pytest tests/genesis/test_genesis_environment.py tests/genesis/test_procedural_environment.py -q
```

## Demonstration Or Evaluation Artifacts

The unit fixture produces a closed content-addressed bundle with stage, sidecar
and asset-closure files. It is contract evidence only—not an M8 OpenUSD export,
Genesis stage-load demonstration, policy data source or model-quality claim.

## Documentation Impact

The M9 execution tracker splits admission from materialization so dependency
order matches M8's OpenUSD P2 delivery. The milestone objective and numbering
are unchanged.
