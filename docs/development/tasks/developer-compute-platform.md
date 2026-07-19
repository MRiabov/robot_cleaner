# Agent Task: Unified Developer Compute, CI, And Main Health

Status: Implemented in draft; external pilot and canary acceptance pending
Owner: Maksym Riabov
Branch: `feature/developer-compute-platform`
Base: `origin/main`

## Outcome

One documented and implemented platform routes bounded work locally and heavy
work through one OVH plus up to four Hetzner workers, preserves immutable R2
state, executes exhaustive twice-daily `main` CI, and opens one deduplicated
GitHub incident when `main` is red or the health run is missing.

## Source Requirements

- Product requirement: Not applicable; developer infrastructure does not change robot behavior.
- Implementation milestone: Repository-wide P0 verification throughput.
- Owning architecture: [Developer compute](../../software/developer-compute.md).
- Related decisions: [ADR 0012](../../decisions/0012-unified-developer-compute-provider.md).

## Dependencies

- Existing Ubuntu 24.04 x86_64 OVH host and one repository runner slot.
- Repository administrator GitHub token with Actions read, Administration
  write, and Metadata read.
- Hetzner project token, accepted x86 snapshot, controller SSH key, firewall,
  placement group, and billing authority.
- R2 credentials and lifecycle-management authority.

## In Scope

- Versioned job, test-plan, cache, worker, health, and incident contracts.
- Polling controller, JIT registration, bounded Hetzner lifecycle, billing stop,
  secure credentials, worker wipe, and dry-run mode.
- Dirty-source bundles, immutable R2 objects, cache trust/compatibility, and
  remote artifact return.
- Unified validation/render dispatch and manual Lightning fallback.
- Reusable CI, twice-daily main health, reporter, watchdog, and GitHub issue notification.
- Deterministic affected selection, sharding, and known-failure retention.
- Provisioning, unit/integration/fault tests, architecture, and runbook.

## Out Of Scope

- GPU compute, ARM, production deployment, physical robot infrastructure,
  Slack/email paging, merge queues, and branch-protection policy.

## Contracts And Invariants

- Total execution capacity never exceeds five; Hetzner never exceeds four.
- OVH owns exactly one execution slot and the only persistent GitHub key.
- Workers accept short-lived JIT configuration through stdin and wipe job state.
- EUR 15 warns and EUR 25 stops provisioning without cancelling busy work.
- PR/development caches are read-only; native cache CPU identity is exact.
- General completes before one-process Genesis.
- Scheduled full runs never select affected-only tests or retry red into green.
- Notification runs independently of self-hosted capacity.

## Acceptance Scenarios

### Scenario: controlled five-worker load

- Given: OVH is online and four accepted Hetzner workers can be provisioned.
- When: Five independent jobs are queued.
- Then: Each job receives one assignment, no sixth worker appears, and cleanup
  leaves no orphan beyond its deadline.

### Scenario: credentials or permissions are invalid

- Given: The controller credential is missing, revoked, or lacks JIT authority.
- When: Reconciliation starts.
- Then: It emits `GITHUB_AUTH_REJECTED`, provisions nothing, and exposes no token.

### Scenario: scheduled execution infrastructure is absent

- Given: No corresponding health run or reporter completes by the watchdog.
- When: The 05:17 or 17:17 watchdog runs.
- Then: One assigned `ci-main-health` incident describes missing infrastructure.

## Required Verification

```bash
just development-dispatch 'just check' --local-only
just development-dispatch 'uv run --locked pytest -q tests/general/test_developer_compute_*.py' --local-only
bash -n scripts/provision_developer_compute_controller.sh
bash -n scripts/provision_hetzner_worker_image.sh
```

## Rollout And Evidence Ledger

Code-complete stages:

- [x] Contracts, fakes, fault tests, and controller dry-run.
- [x] Secure OVH systemd credential and worker-image automation.
- [x] Shared development/CI workflows, health reporter, and watchdog.
- [x] Default shared dispatch with explicit Lightning fallback.

External evidence required before ready-for-review:

- [ ] Record ten CX33 cold runs and ten warm runs in a pilot artifact.
- [ ] Cold queue-to-running p95 <= 90 seconds.
- [ ] Warm assignment p95 <= 15 seconds.
- [ ] No standard workload OOM; Genesis atlas <= 180 seconds.
- [ ] Representative warm p95 <= 120% of OVH.
- [ ] Run OVH controller observation-only without unexplained demand differences.
- [ ] Complete a one-worker Hetzner canary, then expand cap to four.
- [ ] Complete a controlled one-OVH-plus-four load without double assignment.
- [ ] Complete at least 20 real jobs through the route.
- [ ] Compare branch CI with the existing route without unexplained differences.
- [ ] Warm affected non-Genesis and full-general p95 <= five minutes.
- [ ] Warm full general-plus-Genesis p95 <= ten minutes.
- [ ] Force failure, identical failure, changed failure, and green recovery issue flow.
- [ ] Simulate a missing schedule and observe watchdog reporting.
- [ ] Verify no secret in Git, argv, logs, cloud-init, artifacts, or workers.
- [ ] Verify no orphan survives its cleanup deadline.

If CX33 passes general but fails Genesis/render, test CPX32 for those profiles.
If CPX32 fails, test CCX23 dedicated CPU while retaining CX33 for general.

## Model And Data Work

No model responsibility is implemented. `ml-cpu` reserves bounded CPU execution
for future experiments; every later ML task still must document model, data,
split, training, evaluation, latency, cost, and downstream policy effects.

## Documentation Impact

This task adds the canonical architecture, ADR, operator/agent runbook, and
updates repository execution and quality instructions. Historical OVH and
Lightning task records remain as history and are not rewritten as current state.

## Completion Checklist

- [x] Observable implementation and failure tests exist.
- [x] Canonical documentation matches the intended deployed behavior.
- [x] No committed credentials, cache contents, or runtime artifacts.
- [ ] External pilot/canary evidence passes every gate above.
- [ ] Draft PR is marked ready only after all external gates pass.
