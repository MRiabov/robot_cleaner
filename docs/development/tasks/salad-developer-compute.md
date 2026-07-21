# Agent Task: SaladCloud Native-Queue Developer Compute

Canonical CI moved to the separate [Salad-hosted GitHub Actions runner
task](salad-github-actions-runners.md). This completed tracker retains the
native developer/render queue delivery and its historical CI acceptance.

Status: Live CI accepted; four-shard DQA render acceptance pending
Owner: Maksym Riabov
Delivery: PR #189
Base: `main`

## Outcome

Two warm Salad CPU workers, with explicit scale to four, execute native developer and render jobs; historical PR CI and authoritative main
health through the native Job Queue. One fixed OVH self-hosted runner coordinates only.
Workers consume short-lived object capabilities, claim attempts immutably,
preserve disposable L1 caches, and return complete terminal evidence.

## Scope And Invariants

- Existing behavioral coverage remains in place. One obsolete static contract
  that required Lightning labels in the active CI workflow now asserts the
  inverse Salad-only boundary; Salad behavior has separate `test_salad_*.py`
  coverage.
- Development session start is explicit; CI starts or reuses two warm workers.
- Each slot supports up to four Batch replicas at 8 vCPU, 16 GB RAM, and 25 GB
  disk; desired replicas across the two slots never exceed six.
- Image rollout warms two workers in the inactive slot, passes a real canary,
  atomically flips routing, and drains the old slot without replacing active work.
- Idle capacity scales to zero after 25 minutes with no active or queued work.
- USD 40 warns and USD 60 stops a new session; neither is expected spend.
- One worker runs one job in a fresh source directory.
- The first command execution creates one immutable claim. Only that claim
  owner may execute or publish the immutable terminal result. A duplicate
  delivery joins and returns the owner's result without executing or writing
  evidence; command/test failures use HTTP 200 result data so Salad cannot
  retry them into green.
- Workers receive the persistent read-only GitHub source PAT through their
  container environment for Git fetches; they have no Salad, GHCR, or durable
  R2 credential, and repository commands do not inherit the token.
- Ordinary CI and main health select Salad. Lightning is manual fallback only.

## Delivered Boundaries

- `salad_api.py`: credential-file-only, rate-aware container/instance/queue/job API.
- `salad_contracts.py`: versioned envelope, result, and session state.
- `salad_source.py`: deterministic patch/untracked overlay and safe application
  over an exact Git-fetched commit.
- `salad_worker.py`: single-slot execution, immutable claim, L1 and artifact handling.
- `salad_session.py`: explicit start/status/stop and measured instance accounting.
- `salad_blue_green.py`: bounded two-slot rollout, canary, capacity, and reconcile policy.
- `salad_routing.py`: atomic generation-checked active-slot route in R2.
- `salad_dispatch.py`: R2 capabilities, native queue polling, verified restoration.
- `salad_ci.py`: one-source native-queue fan-out and terminal aggregation.
- `ci.yml`: OVH coordination, conditional Cloud Build, rollout, and Salad CI.
- `salad-reconcile.yml`: five-minute OVH idle reconciler.
- `main-health*.yml`: twice-daily authoritative CI, incident reporter, and watchdog.
- `salad-manual.yml`: manual commands plus four-worker, whole-seed DQA
  render and restored-channel acceptance.

## Required Acceptance Evidence

Store raw session-state and dispatch JSON outside Git under
`artifacts/development/salad/<session-id>/`. Never hand-edit provider
timestamps. Each job record must retain queue/command time, instance and machine
IDs, CPU model/features, RSS, terminal status, worker time,
and restored artifact identity. Session records retain each instance allocation
time, aggregate running seconds, compute seconds, idle tail, and measured cost.

Run and record:

- [ ] Three scale-zero-to-four starts with four allocation observations each.
- [ ] At least 20 real jobs and at least 10 labelled warm observations.
- [ ] `just check`, four-way general fan-out, sequential Genesis, and one CPU render.
- [ ] A four-vCPU/eight-GB control group using a separately named comparison group.
- [ ] One idle-worker replacement followed by warm-up evidence.
- [ ] One active-worker interruption with a terminal interrupted attempt.
- [ ] Secret scan across Git, image history, logs, queue results, and artifacts.

## Acceptance Gates

- [ ] Warm queue-to-execution p95 <= 15 seconds.
- [ ] Four concurrent jobs and no duplicate command execution.
- [ ] Warm full-general fan-out p95 <= five minutes.
- [ ] Warm general-plus-Genesis p95 <= ten minutes.
- [ ] Genesis atlas construction <= 180 seconds.
- [ ] No representative OOM.
- [ ] No interrupted or failed attempt becomes green.
- [ ] A replacement worker warms successfully without stale source or cache state.
- [ ] General throughput improves at least 20% over the former route, or queue
      contention disappears without a per-job p95 regression above 10%.
- [ ] Genesis and rendering p95 stay within 10% of the recorded former baseline.

The PR stays draft until real credentials and evidence complete the ledger. A
failed performance gate requires an explicit provider decision; it does not
permit retrying authoritative failures into green.

## Verification

```bash
just development-dispatch 'just check'
just development-dispatch \
  'uv run --locked pytest -q tests/general/test_salad_*.py'
docker build --check -f deploy/developer-compute-salad/Dockerfile .
```

## Configured External Inputs

- [x] Salad API key is available through the primary checkout's ignored
      `SALAD_CLOUD_API_KEY` dotenv entry and returns an authenticated provider
      response without entering argv or process environment.
- [x] Salad organization and project identifiers are protected environment variables.
- [x] A dedicated GHCR username/token with read-only package scope is stored in
      the protected `salad` environment.
- [x] Published worker image:
      `ghcr.io/mriabov/robot_cleaner/salad-worker@sha256:565abf3ad7e8d9501bb9a3acaa73a3f037a53d97d7c04925affe970e12eb44dc`.
- [x] Existing R2 credentials have the developer-compute prefix permissions.
