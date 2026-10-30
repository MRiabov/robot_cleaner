# 0015: GitHub-Scheduled Salad Compute

Status: Accepted with temporary credential regression
Date: 2026-07-21
Owner: Maksym Riabov
Related architecture: [Developer compute](../software/developer-compute.md)

## Context

ADR 0013 put canonical CI behind Salad's native queue. That required a second
scheduler, immutable claim/result ownership, queue pagination, custom log and
artifact restoration, and lifecycle exclusion between unrelated workflows.
The result was operationally fragile even though the provider compute was fast.
GitHub Actions is already the repository's authoritative job ledger and does
not consume hosted minutes when every compute job is explicitly self-hosted.

Salad instances take roughly three minutes to allocate, while many checks and
renders finish faster. Per-job containers and Virtual Kubelet Jobs therefore do
not meet the interactive latency target. Persistent runners do, provided that
their credentials, cleanup, draining, and image rollout fail closed.

## Decision Drivers

- One authoritative result and cancellation surface per execution.
- Shared capacity for CI, focused development work, Genesis, and renders.
- Keep administration authority repository-scoped and out of job processes.
- Warm one-to-three-minute selective CI, safe six-replica maximum, and bounded
  cost.
- Continued execution while the OVH lifecycle service is temporarily
  unavailable.

## Considered Options

Native Salad queue retains warm workers but duplicates GitHub scheduling and
result ownership. Kubernetes Jobs through Virtual Kubelet remove the custom
queue but cold-start every short job. ARC/KEDA adds Kubernetes and another
autoscaling boundary. Four unrelated fixed pools avoid routing but fragment
warm caches and prevent CI/render balancing.

## Decision

Use GitHub Actions as the only scheduler. Four fixed native Salad groups form
two blue/green slots, each with two core and two burst runners. One active-slot
label is shared by all compute workloads. Two core instances start on demand;
burst adds two under backlog. Burst drains after ten continuously idle minutes
and core after 25 total idle minutes. A+B desired replicas never exceed six.

Each instance registers one persistent repository runner from an immutable,
checksum-pinned image. A supervisor preflight before the first job and a
completed-job hook between jobs kill job processes and wipe all state except
`/cache`; cleanup failure quarantines the instance.

For the 2026-07-21 overnight continuity cutover, use the existing
repository-scoped Administration PAT instead of a GitHub App. The protected
`salad` environment exposes it only to OVH lifecycle jobs. A new Salad instance
receives it as startup environment, exchanges it once for GitHub's short-lived
runner registration token, clears it before starting `run.sh`, and never makes
it available to repository jobs. This is a deliberate regression: Salad can
observe startup environment and Actions retains encrypted workflow secrets.
Rotate the PAT after cutover and replace it with a GitHub App when unattended
continuity no longer requires the temporary path.

Dirty overlays and large artifacts temporarily use two-hour R2 signed URLs in
manual workflow inputs. The workflow masks them before transfer, but GitHub
retains dispatch inputs and repository administrators can read them during
their validity. Pushed work uses ordinary checkout. The previous OIDC broker is
removed so there is no second always-on service to provision overnight.

OVH lifecycle workflows store only route generation, slot/image identity, and
timestamps in SQLite WAL. They reconstruct GitHub and Salad state before every
mutation, remove labels, re-observe all jobs/runners, and prove exact
runner-to-instance mapping before stopping capacity. API uncertainty prevents
mutation. Registered workers do not depend on lifecycle jobs between jobs.

Rollout creates two inactive-slot core runners, requires two concurrent real
Actions canaries, and generation-checks the route flip. Already-planned work
stays pinned to the old label. The previous core remains rollback capacity for
ten minutes and drains only after exhaustive idle proof.

The native queue remains a disabled rollback path until three PR runs and two
`main`/main-health runs pass. Its CI-only protocol is removed in a follow-up;
developer asset storage remains.

## Consequences

GitHub now owns assignment, queue visibility, logs, cancellation, artifacts,
and terminal state. CI and renders balance across the same warm capacity, and
an OVH control outage cannot interrupt registered workers. The temporary cost
is a repository-scoped administration PAT in the protected environment and
Salad startup environment, plus short-lived signed URLs in manual dispatch
metadata. Trusted repository code is required; fork PRs remain rejected.

## Validation And Revisit Trigger

The emergency merge limit is 1,666 production/config additions after stacked
environment-generation PR #219 added 167 lines; the original 999-line target
remains a mandatory cleanup follow-up after overnight continuity is restored.
The cutover still requires the fault-acceptance matrix,
two unrelated PRs
and a render share capacity, and a complete rollout plus rollback preserves all
old-slot work. Revisit immediately if the PAT appears in a job, log, artifact,
or workspace, or if measured warm selective CI exceeds three minutes routinely.
