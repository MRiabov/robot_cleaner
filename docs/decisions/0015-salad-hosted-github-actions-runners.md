# 0015: Salad-Hosted Ephemeral GitHub Actions Runners

Status: Accepted
Date: 2026-07-21
Owner: Maksym Riabov
Related architecture: [Developer compute, CI, and main health](../software/developer-compute.md)
Supersedes: the canonical-CI portion of [0013](0013-salad-developer-compute.md)

## Context

The native Salad queue proved inexpensive remote compute, but canonical CI had
to reimplement assignment, cancellation, duplicate delivery ownership,
pagination, evidence restoration, job state, and lifecycle coordination. Those
are scheduler responsibilities already provided by GitHub Actions. The
repository has no GitHub-hosted Actions capacity, but self-hosted jobs do not
consume hosted minutes.

The repository is private and its PR source is trusted. Fork PRs are rejected
before any self-hosted route. A repository-restricted fine-grained PAT with
Administration write is acceptable solely for acquiring short-lived runner
registration tokens.

## Decision

Run canonical PR, `main`, and main-health compute as ordinary GitHub Actions
jobs on two dedicated Salad container groups: `robot-ci-salad-a` and
`robot-ci-salad-b`. Keep OVH self-hosted runners for lightweight diff planning,
content-addressed image lookup, the short lifecycle lock, and health reporting.
Keep the native Salad queues and [decision 0013](0013-salad-developer-compute.md)
for dirty/unpushed development and rendering. The two schedulers never share
container groups.

The checksum-pinned `salad-actions-runner` image contains Ubuntu 24.04, the
locked Python environment, Genesis prerequisites, uv, Just, and a pinned GitHub
runner. Each instance:

1. uses `SALAD_GITHUB_RUNNER_ADMIN_TOKEN` to request a short-lived repository
   registration token;
2. removes the PAT from its process environment;
3. registers with `--ephemeral --disableupdate` and one fixed slot label;
4. accepts exactly one GitHub job;
5. removes credentials and workspace while retaining `/cache`; and
6. registers again.

The protected PAT is present only in the supervisor process. It is absent from
job environments, Git URLs, command arguments, workspaces, logs, artifacts,
and repository commands. It is not a general GitHub token. Runner and Actions
API calls use separate least-privilege credentials: the PAT administers runner
registrations, while the workflow token reads queued/running job state.

One SQLite database on the lifecycle OVH host stores only active slot,
generation, current/previous image, activation time, and last activity. GitHub
is authoritative for queued/running jobs and runner online/busy state; Salad is
authoritative for group image and instance readiness. Route activation is a
SQLite `BEGIN IMMEDIATE` compare-and-swap after two real candidate-slot canary
jobs succeed. SQLite is not a job queue or scheduler.

Normal capacity is two active and zero inactive runners. An image rollout
starts two inactive runners while old jobs continue, requires two exact-version
ready instances and two online GitHub runners, executes both canaries, and then
flips the label route. The old slot is retained for ten minutes. Full general
may grow the active slot to four; desired A+B replicas never exceed six. No
slot is replaced, stopped, or downscaled while GitHub reports a busy runner or
a queued/running job targeting its label. After ten idle minutes excess active
capacity returns to two; after 25 idle minutes all capacity stops.

Static quality and selective general are independent GitHub jobs. Full general
is a four-job matrix. Genesis remains one job after successful general
coverage. Standard Actions logs, cancellation, conclusions, JUnit artifacts,
and main-health artifacts are authoritative. No canonical compute job uses an
`ubuntu-*` hosted runner.

## Consequences

Positive:

- GitHub owns assignment, cancellation, logs, artifacts, and job conclusions.
- Unrelated PRs can use separate warm runners without an OVH scheduler
  bottleneck.
- Duplicate queue delivery and custom CI result envelopes leave canonical CI.
- Warm selective feedback targets one to three minutes.
- Image rollout is isolated from old jobs and has an explicit six-instance cap.
- Native development/render dispatch and rollback remain available.

Negative:

- The trusted-private-repository boundary is mandatory; untrusted fork source
  cannot execute.
- Runner registration requires a repository Administration-write PAT and a
  documented rotation procedure.
- The OVH lifecycle host and SQLite file remain a small availability boundary.
- Cold Salad allocation and image rollout remain separate multi-minute costs.
- Each warm instance has an independent best-effort cache.

## Validation

The owning [migration task](../development/tasks/salad-github-actions-runners.md)
records live acceptance. Required evidence includes concurrent unrelated PRs,
two-runner pilot canaries, four-way full general, sequential Genesis,
cancellation and re-registration, idle-runner replacement, A/B image rollout
under the six-instance ceiling, complete main-health artifacts, PAT absence,
and rollback availability through multiple green PR and `main` runs.
