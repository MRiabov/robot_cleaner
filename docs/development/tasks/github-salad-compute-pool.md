# GitHub-Scheduled Salad Compute Delivery

Status: Implementation; live pilot blocked on GitHub App and OVH deployment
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
- Immutable runner image, bounded cleanup, quarantine, and persistent registration.
- Repository GitHub App, loopback lifecycle control, and narrow TLS broker.
- SQLite generation route, six-replica ceiling, 10/25-minute idle policy.
- Direct canonical CI plus GitHub-dispatched development/render work.
- Exact-identity dirty overlay and large-artifact capabilities through R2.
- ADR/runbook supersession and a 999-added-line production/config gate.

## Dependencies And External Authority

- Install a repository-restricted GitHub App with Administration-write,
  Actions-read, and Issues-write permissions.
- Install its private key and narrow Salad/GHCR/R2/bootstrap/control credentials
  on OVH; configure Caddy TLS for the broker.
- The implementation must not create, infer, or substitute those credentials.

## Acceptance

The executable fault matrix is owned by the
[developer-compute runbook](../developer-compute-runbook.md). Required live
evidence includes two concurrent canaries, rollout and rollback, controller and
broker outage, replacement registration, drain arrival, cleanup quarantine,
cancellation, runner loss, two PRs plus a render sharing capacity, OIDC/replay
rejection, secret scanning, complete main-health artifacts, expected labels,
and the line-budget result.

Cutover requires three green PR runs and two green `main`/main-health runs.
Only then close superseded experiments and schedule removal of CI-only native
queue/result/evidence code.

## Validation Status

Deterministic validation currently passes 92 focused controller, broker,
runner, workflow, deployment, dispatch, pagination, and compatibility tests;
`just check`; workflow YAML parsing; cleanup-script syntax; Git diff hygiene;
and Dockerfile build checks. The tests exercise incomplete API pagination,
concurrent route activation and capability exchange, jobs arriving during
drain, stale identity rejection, cleanup quarantine, broker recovery, the
six-replica ceiling, and rollback generation checks.

This is not live acceptance. The GitHub App and OVH deployment are still
required to prove registration, concurrent canaries, cancellation, runner
replacement, cache retention, shared CI/render scheduling, blue/green rollout
and rollback, and post-cutover health evidence. The executable 999-line gate
also currently fails at 1,928 production/config additions; cutover and PR
publication remain blocked until the implementation meets that contract or an
explicitly approved scope decision changes it.
