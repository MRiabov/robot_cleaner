# 0013: Salad Native-Queue Developer Compute

Status: Accepted for implementation; performance acceptance pending
Date: 2026-07-19
Owner: Maksym Riabov
Related architecture: [Developer compute, CI, and main health](../software/developer-compute.md)

## Context

The previous design used an OVH controller and fixed worker plus Hetzner burst
VMs registered as GitHub self-hosted runners. That design added a provider
controller, JIT registration, SSH, snapshots, firewall rules, two billing
models, and duplicate lifecycle code before its CPU performance was proven.

SaladCloud offers inexpensive 8-vCPU/16-GB CPU containers and a native Job
Queue that reaches a colocated localhost worker without public ingress. Its
distributed capacity may take tens of minutes to allocate and Batch instances
are interruptible. These traits favor a warm queue session, not ephemeral
GitHub runner registration.

## Decision

Use Salad as the sole remote developer-compute and CI provider. Keep one fixed
OVH machine as a lightweight GitHub Actions coordinator; it never executes the
CPU-heavy commands. Four Batch
replicas run one native-queue job each. General CI enqueues up to four shards;
Genesis remains one sequential job. The group stays warm and scales to zero
after 25 observed idle minutes only when no queue job is pending or running.

Do not make Salad containers GitHub self-hosted runners. Workers have no Salad,
registry, or durable object-store credential. Each GitHub coordinator run gives
the group its short-lived, repository-read-only workflow token, and workers use
Git's non-interactive askpass interface over HTTPS to incrementally fetch an
exact commit into a warm bare cache. The token is absent from the remote URL,
queue request, command arguments, and repository command environment. Every
coordinator run refreshes the full container configuration before dispatch so
an expired token is never reused. Only dirty or unpushed development state uses
a deterministic patch and safe-untracked overlay plus expiring R2 capabilities. An immutable
claim is created before execution; redelivery after the claim is terminal
`SALAD_WORKER_INTERRUPTED`, and command failures are returned as terminal data.

Build the private worker image in Google Cloud Build only when its locked
environment or worker runtime changes. Ordinary commits travel in the source
overlay. Every container update resubmits the complete container definition and
write-only registry authentication.

Retire Hetzner, provider adapters, JIT provisioning, and hourly-boundary logic.
Retain the existing OVH runner only as the event bridge, queue coordinator,
reconciler, and health reporter. Retain Lightning as a manual emergency fallback.

## Consequences

Positive:

- The heavy path has one provider, one queue contract, and one lifecycle.
- Four warm workers provide up to 32 vCPU and 64 GB aggregate memory.
- Native queue transport avoids IPv4/IPv6 ingress and GitHub runner credentials.
- Per-second accounting and a 25-minute idle tail match measured use.
- An interrupted or failed authoritative attempt cannot be retried into green.

Negative:

- Cold allocation can be too slow for interactive work.
- Batch CPU is interruptible and hardware identity varies.
- A dependency change requires an image build and rollout before CI execution.
- L1 caches disappear with workers; shared L2 cache promotion is deferred.
- Main-health reporting shares the OVH failure domain and may be delayed by an
  OVH outage.

## Validation

The route remains draft until the [Salad delivery tracker](../development/tasks/salad-developer-compute-experiment.md)
records the required cold/warm observations, at least 20 real jobs, four-way
fan-out without duplicate execution, Genesis and rendering comparisons, worker
replacement, interruption behavior, and notification tests.
Failure of a performance gate triggers an explicit provider decision; it does
not authorize hiding failures or retrying authoritative attempts.
