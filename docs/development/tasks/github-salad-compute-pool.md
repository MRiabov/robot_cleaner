# GitHub-Scheduled Salad Compute Delivery

Status: Emergency PAT cutover pending live pilot
Owner: Maksym Riabov
Branch: `feature/github-salad-compute-pool`
Base: `main`

## Outcome

GitHub Actions is the only scheduler and authoritative result ledger for CI,
development checks, Genesis, and renders. Persistent Salad-hosted runners share
one active-slot label, self-heal, drain without interrupting work, and roll
images blue/green. The native queue remains disabled rollback until acceptance.

## Scope

- Four fixed A/B core/burst groups; two warm/on-demand core and two burst.
- Immutable runner image, bounded cleanup, quarantine, and persistent
  registration.
- Repository-scoped administration PAT consumed during runner startup.
- SQLite generation route, six-replica ceiling, 10/25-minute idle policy.
- Direct canonical CI plus GitHub-dispatched development/render work.
- Two-hour signed R2 transfers for dirty overlays and large artifacts.
- ADR/runbook supersession and a temporary 1,666-line combined emergency gate.

## Dependencies And External Authority

- Store the existing repository-scoped administration PAT only in the protected
  `salad` environment and rotate it after cutover.
- Retain the GitHub App and OIDC broker design as the security restoration path.

## Acceptance

The executable fault matrix is owned by the
[developer-compute runbook](../developer-compute-runbook.md). Required live
evidence includes two concurrent canaries, rollout and rollback, lifecycle
outage, replacement registration, drain arrival, cleanup quarantine,
cancellation, runner loss, two PRs plus a render sharing capacity, signed-URL
expiry, secret scanning, complete main-health artifacts, expected labels,
signed-URL leakage checks, and the emergency line-budget result.

Cutover requires three green PR runs and two green `main`/main-health runs.
Only then close superseded experiments and schedule removal of CI-only native
queue/result/evidence code.

## Validation Status

Deterministic validation previously passed 92 focused controller,
runner, workflow, deployment, dispatch, pagination, and compatibility tests;
`just check`; workflow YAML parsing; cleanup-script syntax; Git diff hygiene;
and Dockerfile build checks. The tests exercise incomplete API pagination,
concurrent route activation, jobs arriving during
drain, stale identity rejection, cleanup quarantine, registration recovery, the
six-replica ceiling, and rollback generation checks.

This is not live acceptance. The PAT cutover must prove registration,
concurrent canaries, cancellation, runner
replacement, cache retention, shared CI/render scheduling, blue/green rollout
and rollback, and post-cutover health evidence. The owner explicitly authorized
the temporary PAT and 1,499-line emergency exception on 2026-07-21, then the
1,666-line combined ceiling after stacked PR #219 on 2026-07-22. Both
regressions require cleanup follow-ups.
