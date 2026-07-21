# 0013: Salad Native-Queue Developer Compute

Status: Accepted for native development/render queues; canonical CI superseded by [0015](0015-salad-hosted-github-actions-runners.md)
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

Use Salad as the sole remote developer-compute provider. The native Job Queue
remains the transport for dirty/unpushed development work and renders. Its
worker, source-overlay, claim/result, evidence, and A/B queue contracts remain
governed by this decision. Canonical PR/main CI moved to standard ephemeral
GitHub runners hosted on separate Salad groups under [decision
0015](0015-salad-hosted-github-actions-runners.md).

Native queue workers are not GitHub self-hosted runners. They have no Salad,
registry, or durable object-store credential. The group receives a persistent
read-only GitHub source PAT through its container environment, and workers use
Git's non-interactive askpass interface over HTTPS to incrementally fetch an
exact commit into a warm bare cache. The token is absent from the remote URL,
queue request, command arguments, and repository command environment. Only
dirty or unpushed development state uses
a deterministic patch and safe-untracked overlay plus expiring R2 capabilities. An immutable
claim is created before execution. Only its owner may execute or publish the
immutable terminal result; redelivery joins that result without a competing
write. Command failures are returned as terminal data.

Build the private worker image in Google Cloud Build only when its locked
environment or worker runtime changes. Ordinary commits travel in the source
overlay. Every container update resubmits the complete container definition and
write-only registry authentication.

Retire Hetzner, provider adapters, JIT provisioning, and hourly-boundary logic.
Retain the existing OVH runner only as the event bridge, queue coordinator,
reconciler, and health reporter. Retain Lightning as a manual emergency fallback.

Use two fixed Salad queue/group slots for image and credential rollout. Keep
two workers warm on the active slot. Deploy two workers to the inactive slot,
prove them with a real canary, and atomically switch a minimal R2 route record;
never update the group serving active work. Preserve the prior slot until its
queue drains and the 25-minute idle window expires. Desired replicas across
both slots must not exceed six: a four-worker busy old slot limits the new slot
to two, while an old slot may return to two after ten observed idle minutes so
explicit large work can grow the active slot to four.

## Consequences

Positive:

- The heavy path has one provider, one queue contract, and one lifecycle.
- Two warm workers cover ordinary CI; explicit workloads can use four.
- Blue/green rollout does not interrupt jobs using the prior worker image.
- Native queue transport avoids IPv4/IPv6 ingress and GitHub runner credentials.
- Per-second accounting and a 25-minute idle tail match measured use.
- An interrupted or failed authoritative attempt cannot be retried into green.

Negative:

- Cold allocation can be too slow for interactive work.
- Batch CPU is interruptible and hardware identity varies.
- A dependency change requires an image build and rollout before CI execution.
- Rollout temporarily keeps two slots billable, normally two plus two workers.
- L1 caches disappear with workers; shared L2 cache promotion is deferred.
- Main-health reporting shares the OVH failure domain and may be delayed by an
  OVH outage.

## Validation

The [Salad delivery tracker](../development/tasks/salad-developer-compute.md)
records rollout evidence and remaining acceptance work. Failure of a
performance gate triggers an explicit provider decision; it does not authorize
hiding failures or retrying authoritative attempts.
