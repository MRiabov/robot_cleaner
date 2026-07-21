# M8 Final Corpus Qualification

## Context

Milestone 8 already ships the neutral residential generator, O1--O9 OpenUSD and
Genesis visual materializer, non-flat terrain compiler, stable semantic sidecars,
qualified spawn/reset contracts, and LOAD-1 rigid robot runtime. The remaining
code gap is an acceptance orchestrator which applies those capabilities to the
entire preregistered population without replacing failures and proves the
cross-corpus gates owned by `ENV-011`, `ENV-012`, and `M8-FINAL`.

This task does not add or replace an O1--O9 object family. In particular,
pane-local abnormal-soiling geometry and truth remain owned by the shipped O3
contracts.

## Scope

- Consume the exact 1,000-entry synthesis plan once, retaining generation,
  validation, export, Genesis build/reset, route/retreat, render, identity,
  digest, and budget failures against their original unit IDs.
- Execute every authored O5/O6 route independently from the qualified reset
  state through runtime safety authority. Require measured waypoint arrival,
  four-wheel support, no unintended chassis contact, declared approach visits,
  and return to the safe completion pose; retain authored blocked routes as
  explicit non-motion outcomes.
- Bind each unit's rigid LOAD-1 evidence and O1--O9 overview-render evidence to
  the same immutable scene digest.
- Validate complete task-oracle truth, including the qualified default spawn,
  reset state, routes, approaches, safe completion, targets, protected objects,
  water mode, dynamic outcomes, and pane-local soiling truth.
- Derive categorical, compatible-pair, continuous-bin, mandatory-stratum, and
  terrain-grade coverage from compiled scene data.
- Deterministically select at least 100 review units, including two per coverage
  bucket, named fixed profiles, metric extrema, and detected performance
  outliers, without marking them reviewed.
- Produce disjoint sealed validation, future-qualification, and challenge
  reservations with immutable task-truth digests and abnormal-soiling strata.
- Replace the placeholder four-suite evaluator with an artifact-driven,
  fail-closed orchestrator.
- Keep development and acceptance ordinary-asset consumers explicit: local
  renders use `QUICK_PIPELINE_REVIEW`, while corpus qualification requires the
  fail-closed `M8_REVIEW` profile and can never inherit a development profile.
- Bind independent reviewer decisions to the exact deterministic selection and
  exact render-manifest digests; a selection file alone is never review closure.

## Out of Scope

- Executing the complete 1,000-scene qualification corpus on a laptop or in
  ordinary PR CI.
- Treating kinematic preview entities as reset, contact, or physics evidence.
- Model training, model/policy outcome selection, M9 DQA acceptance, or M22
  sealed qualification.
- New asset families, detailed soil/fluid dynamics, or physical-hardware claims.

## Observable Outcome

`just evaluate-procedural-environments` evaluates all four M8 suites from
content-addressed corpus, runtime, render, review, and population artifacts. It
returns success only when the full preregistered corpus and every required gate
pass. Development prefixes remain executable but are explicitly incomplete.
`just render-dispatch render-m8-final-qualification ...` is the end-to-end
machine entry point: it regenerates the neutral corpus, executes the renderer
and LOAD-1 path, reserves populations, optionally imports an independent review
submission, and then runs the evaluator even when an upstream stage fails.

## Acceptance Scenarios

1. A complete synthetic fixture with 1,000 unique units, passing runtime/render
   evidence, closed coverage, valid task truth, adequate review selection, and
   disjoint reservations passes all four suites.
2. A missing or failed original unit remains in the denominator and fails the
   neutral-property or Genesis suite without retry or replacement.
3. Stale scene, runtime, render, task-truth, or reservation digests fail closed.
4. Missing categorical values, compatible pairs, bins, terrain strata, review
   representatives, extrema, or outliers fail reference closure.
5. Missing/partial reset state, route, target, protected-object, soiling, or
   expected-outcome truth fails business-job qualification.
6. Overlapping, unsealed, undersized, near-duplicate, or outcome-selected
   reservations fail business-job qualification.
7. Identical inputs produce byte-identical simulator-neutral reports and
   selections; Genesis images and timings use the documented tolerances and
   budgets rather than byte identity.
8. A development O8 profile remains explicitly blocked, while all 13
   acceptance-selected families are imported and validated under `M8_REVIEW`.
   Optional local van and wheelie-bin manifests are ignored and do not affect
   render eligibility.
9. A review submission with missing units, extra units, stale selection digest,
   or stale render-manifest digest is rejected rather than converted to closure.
10. A reset followed by one or more uncommanded simulation steps cannot satisfy
    runtime qualification. Missing route motion, approach visits, wheel support,
    or safe retreat fails the original unit at the `ROUTE` stage.

## Dependencies And Claim Boundary

The orchestrator depends on the O1--O9 renderer and LOAD-1 runtime already on
`main`. The simulator-neutral analysis and evaluator do not import Genesis.
Genesis lifecycle work remains in the Genesis adapter/worker, and the full run
must be dispatched through `just render-dispatch` or a qualification runner.
Generated reports are acceptance inputs only after the actual 1,000-scene run
and independent visual review complete.

The coverage specification names every bounded topology, terrain, water and
soiling categorical value in scope, catches newly observed undeclared values,
and accounts for every derived continuous measurement as either a preregistered
coverage axis or an explicitly monitored diagnostic. Continuous axes use ten
task-relevant bins unless their finite generator domain is documented in the
checked-in specification.
The exact 12 business handoff unit IDs are preregistered separately from the
profile representatives. The executor copies the coverage specification into
the evidence bundle, and the evaluator verifies its digest before recomputing
both the coverage report and deterministic review selection from scene facts.
The evaluator's cost artifact carries the measured corpus aggregate rather than
a synthetic suite-count placeholder.

## Verification

- Focused simulator-neutral unit and CLI tests through `just development-dispatch`.
- Genesis lifecycle static gate.
- One focused dispatched runtime/render worker smoke when the locked assets are
  available.
- Canonical server CI after the branch is pushed.

The initial integrated one-unit measurement peaked at `8,790,368 KiB` while
sequentially running the dressed O1--O9 render and rigid LOAD-1 build in one
qualification process. The separate qualification budget is therefore fixed at
`10 GiB`; this does not change the ordinary-CI eight-GB atlas rules or timeouts.
