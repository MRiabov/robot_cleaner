# Developer Compute, CI, And Main Health

This document owns remote developer CPU offload, ordinary CI, shared caches,
and authoritative `main` health. Verification is not policy qualification.

## Architecture

GitHub Actions is the only scheduler. The fixed OVH runner plans changes,
resolves immutable images, calls the loopback lifecycle API, and reports health;
it never runs project checks. Heavy work executes on persistent GitHub runners
in four fixed Salad groups:

| Slot | Role | Replicas | Purpose |
|---|---|---:|---|
| A/B | core | 2 | Warm capacity and durable L1 caches |
| A/B | burst | 2 | Backlog/full-CI capacity |

Only one slot label is active for new workflows. GitHub balances CI,
development tests, Genesis, and renders across that label. Core starts at two,
burst grows total active capacity to four, burst drains after ten idle minutes,
and core stops after 25 total idle minutes. Rollout may retain two old plus four
new runners but desired A+B replicas may never exceed six.

The controller reconciles every 25 seconds from exhaustively paginated GitHub
jobs/runners and Salad groups/instances. SQLite WAL stores route generation,
active/previous slot, image digests, and timestamps only. Missing, truncated,
or unauthenticated state stops mutation. A controller outage leaves registered
runners accepting work and GitHub retaining queued work.

## Runner And Credential Boundary

The private digest-pinned image bakes the checksum-pinned GitHub runner,
Ubuntu 24.04, the locked Python environment, Genesis prerequisites, uv, and
Just. It never self-updates. Each instance registers once and remains
persistent. Runner names encode slot, core/burst role, and Salad instance ID.

Before and after each job, a 55-second hook kills leftover job processes and
removes workspace, temporary files, checkout credentials, and job state.
`/cache` alone survives. Failure creates a quarantine marker; readiness fails
and PID 1 terminates the runner before it can accept another job.

The repository GitHub App private key, Salad API key, GHCR read credential, R2
credentials, and SQLite state exist only on OVH. Salad receives GHCR registry
authentication and a narrow bootstrap environment value; PID 1 consumes that
value before starting the unprivileged runner. Repository jobs receive only the
ordinary short-lived `GITHUB_TOKEN`.

The public TLS broker can mint a repository registration token only for the
fixed repository and declared A/B core/burst identity. Dirty overlay and
artifact exchange requires a one-use capability plus GitHub's signed OIDC
identity for the exact repository, `salad-manual.yml` on `main`, and run ID.
Capabilities expire in one hour and produce a 15-minute object URL. Uploads
use `If-None-Match: *`; replay, wrong workflow, wrong repository, wrong run,
expired identity, and paths outside `developer-compute/v1/` fail closed.

## Workflows And Source

`.github/workflows/ci.yml` plans on OVH, resolves or builds the immutable runner
image, prepares the inactive slot when required, runs two concurrent real
canaries, and generation-checks activation. Quality runs on one worker,
selective general on one, full general on four shards, and Genesis sequentially
after general. All compute jobs prove the selected `salad-ci-a` or
`salad-ci-b` label; no `ubuntu-*` job is allowed. GitHub owns logs, JUnit,
summaries, cancellation, artifacts, and the sole terminal result.

`salad-manual.yml` is the common queue for focused tests, broad development
checks, Genesis, and renders. `just development-dispatch` and
`just render-dispatch` submit it through `gh`, wait for its authoritative run,
and restore a requested large artifact from R2. Normal pushed work uses checkout
of the exact commit. Dirty work reuses the deterministic safe overlay and sends
only the compressed delta and permitted untracked files. Workflow inputs carry
opaque object keys, never credentials or signed URLs.

An image change starts two inactive core workers while the active slot keeps
accepting work. Both canaries must pass before the generation-checked flip.
Already-planned runs remain pinned to the old label. Old capacity stays for ten
minutes, then loses its label and is stopped only after a second complete idle
observation and exact instance mapping. Rollback is the same generation-checked
flip while previous core remains healthy.

## Failure Rules

- Test failures are never retried automatically.
- Runner loss yields GitHub's single interrupted/failed job; no result envelope exists.
- GitHub or Salad uncertainty pauses scaling, draining, rollout, and stale cleanup.
- No busy, offline, missing, or ambiguously mapped runner is scaled down.
- Work arriving during drain remains queued and restores capacity.
- Three consecutive reconciliation failures create/update one health issue.
- Fork PRs are rejected before any self-hosted compute job.
- Main health remains twice daily and uploads complete tier evidence.

See the [operator runbook](../development/developer-compute-runbook.md) and
[ADR 0015](../decisions/0015-github-scheduled-salad-compute.md).
