# 0013: Experimental Salad Native-Queue Developer Compute

Status: Proposed experiment
Date: 2026-07-19
Owner: Maksym Riabov
Related requirements: Repository verification and developer throughput
Related architecture: [Developer compute, CI, and main health](../software/developer-compute.md)
Related pull requests: Stacked Salad experiment PR

## Context

The proposed OVH/Hetzner platform gives CI a conventional GitHub Actions
runner pool, but shared CPU performance remains unproven. SaladCloud offers
materially more CPU per worker at low per-second pricing and has existing
project credit. Its distributed network can take tens of minutes to allocate,
CPU Batch instances are interruptible, and public ingress is IPv6-only. Those
properties make it a poor drop-in GitHub runner but a plausible explicit warm
development accelerator.

The cost question is empirical utilization, not fifty development hours times
four workers. Four 8-vCPU/16-GB workers cost USD 0.192 only while all four are
running. No expected monthly spend is declared until measured worker and idle
seconds exist.

## Decision Drivers

- Maximum warm CPU throughput for general tests, Genesis, and rendering.
- No change to authoritative CI while provider behavior is unproven.
- No public ingress and no GitHub credential on interruptible workers.
- Failed or interrupted attempts can never be retried into green.
- Explicit allocation, 90-minute idle shutdown, and measured per-second cost.
- A reproducible private worker image and immutable shared cache boundary.

## Considered Options

### Salad As GitHub Self-Hosted Runners

This would reuse existing workflows, but long allocation, interruption, and
short-lived runner registration compound each other. IPv6-only public ingress
also adds a network boundary that the workload does not need.

### Salad Job Queue For Explicit Heavy Sessions

The native queue reaches a localhost HTTP worker without public ingress. A
four-replica session can absorb fan-out once warm. The queue retries transient
HTTP failures, so an immutable R2 execution claim is required before command
start and every post-claim outcome must be returned as terminal data.

### Keep Only OVH And Hetzner

This has fewer providers and remains the default. It does not answer whether a
warm 8-vCPU Salad pool materially improves the CPU-bound development loop.

## Decision

Run Salad only as a stacked, opt-in experiment. Use one Batch-priority native
Job Queue and a four-replica 8-vCPU/16-GB/25-GB group. An operator explicitly
starts a session; dispatch never allocates it. OVH observes the group every five
minutes and scales it to zero after 90 idle minutes. USD 40 warning and USD 60
stop are emergency guardrails, not a forecast.

Workers receive deterministic full-source archives and expiring R2 GET/PUT
capabilities. They receive no GitHub token, Salad API key, registry token, or
durable R2 credential. A private digest-pinned GHCR image is pulled using a
read-only token supplied to Salad's registry-authentication boundary at group
creation. One worker executes one command at a time. R2 execution claims make
redelivery after command start terminal `SALAD_WORKER_INTERRUPTED`; only
pre-execution preparation failures remain queue-retryable.

OVH/Hetzner, ordinary PR CI, main health, and CPU-only PyTorch remain unchanged.
GPU use is deferred.

## Consequences

### Positive

- Four warm workers offer up to 32 vCPU and 64 GB aggregate memory.
- Native queue transport avoids public IPv4/IPv6 ingress entirely.
- Per-second instance accounting and explicit sessions bound the experiment.
- Provider interruption cannot erase or convert an authoritative failure.

### Negative Or Cost

- Cold allocation can be too slow for interactive use.
- Batch CPU is interruptible and hardware identity varies across workers.
- The private image and two controller credentials add operator work.
- L1 cache disappears with a worker; R2 compatibility must be exact.

### Follow-Up Work

- Execute the cold, warm, control, replacement, and interruption pilot ledger.
- Promote no authoritative route unless every acceptance gate passes.
- Evaluate GPUs only in a later decision with a revised PyTorch lock.

## Validation And Revisit Trigger

The experiment is suitable only if the [Salad tracker](../development/tasks/salad-developer-compute-experiment.md)
records at least 12 cold allocation observations and 20 real jobs, meets the
warm latency and CI duration gates, preserves Genesis's 180-second atlas limit,
has no representative OOM, restores L2 after replacement, and either improves
general throughput by 20% or removes contention without regressing per-job p95
more than 10%. Genesis and rendering must remain within 10% of OVH. A failed
gate records Salad as unsuitable and leaves the existing route unchanged.
