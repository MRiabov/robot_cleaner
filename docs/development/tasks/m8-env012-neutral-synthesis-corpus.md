# Agent Task: M8 ENV-012 Neutral Synthesis Corpus

Status: Implemented and measured; Genesis/runtime acceptance remains open
Owner: Maksym Riabov
Branch: `feature/m8-synthesis-corpus`
Base: `origin/feature/m9-dqa9-consumer-source-coverage`

## Outcome

Implement the earliest missing ENV-012 producer: consume a committed ordered
1,000-entry synthesis plan exactly once, retain every failure, write the exact
neutral scene manifests, compute manifest and coarse structural-diversity
digests, derive coverage only from compiled scene evidence, and register the
result as M9 `IMPLEMENTED_UNACCEPTED` source supply.

## Claim Boundary

This batch does not satisfy ENV-012 by itself. The canonical
`synthesize-m8-environments` command must additionally materialize, reset, step,
and render every scene through Genesis, collect performance evidence, enforce
all distribution/pairwise quotas, and complete deterministic visual review.
Those stages may consume this exact plan and neutral report but may not retry,
replace, filter, or relabel its entries.

## Observable Acceptance

- The committed plan contains 1,000 unique ordered seeds and only registered
  residential profiles.
- A requested prefix is consumed in plan order with no retry or replacement.
- Generation and validation failures remain in the report at their original
  ordinal.
- Complete manifest identity is distinct from the structural signature.
- Structural identity excludes seed, profile name, semantic identifiers,
  ordering, colour, lighting, and sub-0.10-m/sub-2-degree variation.
- Exact unique scene units and derived stratum membership feed the M9 source
  catalog without acquiring accepted maturity.

## Measured Result — 2026-07-17

The pinned 1,000-entry plan completed without retry or replacement:

- 1,000 consumed, generated, and validated scenes;
- 1,000 unique complete manifests and structural-diversity signatures;
- every checked core ENV-012 family, access, terrain, grade, water, target and
  dynamic-site quota passed;
- 23 sites in the explicitly preregistered 27–30-degree near-maximum band;
- 54.91 seconds wall time and 58,768 KiB peak RSS;
- 374,791,404 bytes across 1,002 ignored corpus artifacts.

The compact digest-bound evidence is checked in at
`docs/evaluations/milestone-8/env012-neutral-corpus-v1-summary.json`. The full
generated corpus remains an ignored evaluation artifact rather than source.

## Verification

```bash
just check
uv run --locked pytest tests/environment_generation/test_synthesis_corpus.py -q
just synthesize-m8-neutral-corpus count=1000 output_dir=<ignored-artifact-path>
just test-general
just ci
```
