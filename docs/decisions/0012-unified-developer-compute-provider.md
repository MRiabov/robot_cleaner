# 0012: Unified OVH And Hetzner Developer Compute

Status: Proposed
Date: 2026-07-19
Owner: Maksym Riabov
Related requirements: Repository verification and developer throughput
Related architecture: [Developer compute, CI, and main health](../software/developer-compute.md)
Related pull requests: This implementation PR

## Context

Genesis compilation, scene construction, rendering, broad tests, and upcoming
CPU ML work exhaust the developer laptop. The evolved OVH and Lightning paths
have separate dispatch, caches, capacity, and operational assumptions. Warm
feedback is slow, Lightning free credit is finite, and an affected-only green
merge can still leave `main` red.

One fixed OVH machine already exists. Expected development is about 50 hours a
week and averages four concurrent workers including OVH. Capacity must reach
five without paying for five idle machines, preserve caches, protect the
Genesis lifecycle, and be legible to coding agents.

## Decision Drivers

- One stable interface for local, CI, render, and later CPU ML work.
- Four-vCPU/eight-GB x86 workers with warm assignment and persistent L2 cache.
- At most four burst workers and a hard monthly provisioning stop.
- No public controller endpoint and no long-lived GitHub credential on workers.
- Independent notification when all self-hosted execution is unavailable.
- Reversible provider choice if shared CX33 CPU is unsuitable.

## Considered Options

### Continue Lightning As The Default

This reuses existing tooling and free credit, but its lifecycle, listener, and
cache model are separate from OVH; the free allocation is not sufficient for
the expected workload. It remains valuable as a short manual fallback.

### GitHub-Hosted Runners Only

This removes controller operations but does not provide the required persistent
Genesis/compiled cache economics and does not offer the desired low-cost,
predictable four-vCPU fleet for long CPU jobs.

### OVH Plus Hetzner Cloud

OVH supplies the always-on control and first execution slot. Hetzner supplies
hourly billed x86 workers, API lifecycle, snapshots, firewalling, and a bounded
four-worker burst. CX33 is inexpensive but shared, so acceptance must be
measured rather than assumed. CPX32 and CCX23 are compatible escalation paths.

## Decision

Use the existing OVH machine as authenticated polling controller and exactly
one fixed runner. Use zero to four Hetzner x86 burst workers, starting with
CX33 subject to the documented pilot. GitHub Actions is the shared queue and
creates one JIT registration per assignment. R2 is immutable shared L2;
worker disks are disposable L1. GitHub-hosted jobs independently report and
watchdog twice-daily full-main health.

Lightning is not part of default routing. It remains a manually selected
development backend for one post-merge week and may be removed in a later PR
after operational evidence shows the new pool is reliable.

The planning price for CX33 is EUR 0.0136/hour before VAT plus EUR 0.0008/hour
for IPv4, or approximately EUR 0.0177/hour with Irish VAT at decision time.
Approximately 650 interactive burst hours therefore plans at about EUR 11.50
per month. Pricing is an input to the pilot and must be rechecked before
rollout; the controller's measured EUR 15 warning and EUR 25 stop are the
operational authority.

## Consequences

### Positive

- The laptop runs only bounded local work.
- One queue and versioned contracts cover developer and CI workloads.
- Capacity and spend have explicit ceilings and auditable decisions.
- Long-lived credentials remain on OVH, while burst registration is ephemeral.
- Red or missing scheduled CI creates a durable, deduplicated incident.

### Negative Or Cost

- OVH becomes a control-plane dependency for burst capacity.
- Hetzner account, snapshot, firewall, SSH, R2 lifecycle, and secret rotation
  require operator maintenance.
- CX33 performance is not guaranteed and cold scheduled bursts are hourly
  rounded.
- GitHub Actions dispatch adds queue latency to dirty-worktree jobs.

### Follow-Up Work

- Record the CX33 pilot and controlled 1+4 canary evidence.
- Route Genesis/render to CPX32 or CCX23 if the pilot thresholds fail.
- Add an `ml-gpu` provider only through a later architecture decision.
- Reassess Lightning after the one-week fallback window.

## Validation And Revisit Trigger

Accept this decision only after ten cold and ten warm measurements, no OOM in
standard workloads, Genesis within its 180-second atlas budget, warm p95 no
more than 20% slower than OVH, 20 real jobs, no double assignment, and the full
notification drill. Revisit when monthly Hetzner cost exceeds EUR 25, warm
assignment p95 exceeds 15 seconds, cold queue-to-running p95 exceeds 90
seconds, full warm CI exceeds ten minutes, or shared-CPU variance repeatedly
misses the Genesis/render gate.
