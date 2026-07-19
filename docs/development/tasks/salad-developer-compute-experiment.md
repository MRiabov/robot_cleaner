# Agent Task: SaladCloud Developer-Compute Experiment

Status: Implemented in draft; real provider pilot pending provider coordinates and image
Owner: Maksym Riabov
Branch: `experiment/salad-developer-compute`
Base: `feature/developer-compute-platform`

## Outcome

An isolated, stacked experiment can explicitly warm four Salad CPU workers and
send heavy development jobs through Salad's native Job Queue without changing
the OVH/Hetzner GitHub Actions route. Workers consume short-lived object
capabilities, claim an attempt immutably, preserve only compatible caches, and
return complete terminal evidence.

## Scope And Invariants

- All inherited tests remain byte-for-byte unchanged; Salad coverage is in new
  `test_salad_*.py` files.
- Session start is explicit. Dispatch and the five-minute reconciler never
  scale from zero to nonzero.
- The group is exactly four Batch replicas at 8 vCPU, 16 GB RAM, and 25 GB disk.
- Idle capacity scales to zero after 90 minutes with no active or queued work.
- USD 40 warns and USD 60 stops a new session; neither is expected spend.
- One worker runs one job in a fresh source directory.
- The first command execution creates one immutable claim. A duplicate claim is
  terminal `SALAD_WORKER_INTERRUPTED`; command/test failures use HTTP 200 result
  data so Salad cannot retry them into green.
- Workers have no GitHub, Salad, GHCR, or durable R2 credential.
- Ordinary CI, main health, Hetzner lifecycle, and Lightning fallback do not
  select Salad.

## Delivered Boundaries

- `salad_api.py`: credential-file-only, rate-aware container/instance/queue/job API.
- `salad_contracts.py`: versioned envelope, result, and session state.
- `salad_source.py`: deterministic full-source archive and safe extraction.
- `salad_worker.py`: single-slot execution, immutable claim, cache and artifact handling.
- `salad_session.py`: explicit start/status/stop and measured instance accounting.
- `salad_dispatch.py`: R2 capabilities, native queue polling, verified restoration.
- `deploy/developer-compute-salad/`: pinned private image and OVH systemd timer.
- Operator-gated `salad-worker-image` and `salad-pilot` workflows only. Before
  merge, applying the `salad-pilot-image` label to a same-repository PR permits
  the image workflow to exchange GitHub OIDC for a short-lived, repository-
  restricted Google identity. The existing self-hosted `robot-ci` pool uploads
  only the source context; Cloud Build's default free-tier-eligible
  `e2-standard-2` worker builds and publishes to private GHCR using its Secret
  Manager
  credential. Fork pull requests and ordinary PR events cannot publish images,
  and no Google service-account key is stored in GitHub.

## Required Pilot Evidence

Store raw session-state and dispatch JSON outside Git under
`artifacts/development/salad-pilot/<pilot-id>/`. Never hand-edit provider
timestamps. Each job record must retain queue/command time, instance and machine
IDs, CPU model/features, RSS, cache observations, terminal status, worker time,
and restored artifact identity. Session records retain each instance allocation
time, aggregate running seconds, compute seconds, idle tail, and measured cost.

Run and record:

- [ ] Three scale-zero-to-four starts with four allocation observations each.
- [ ] At least 20 real jobs and at least 10 labelled warm observations.
- [ ] `just check`, four-way general fan-out, sequential Genesis, and one CPU render.
- [ ] A four-vCPU/eight-GB control group using a separately named pilot group.
- [ ] One idle-worker replacement followed by compatible L2 restoration.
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
- [ ] Compatible L2 restores after worker replacement.
- [ ] General throughput improves at least 20%, or queue contention disappears
      while Salad per-job p95 stays within 10% of OVH.
- [ ] Genesis and rendering p95 stay within 10% of OVH.

If any gate fails, mark this tracker unsuitable for authoritative CI and leave
OVH/Hetzner unchanged. The PR stays draft until real credentials and evidence
complete the ledger.

## Verification

```bash
just development-dispatch 'just check'
just development-dispatch \
  'uv run --locked pytest -q tests/general/test_salad_contracts.py tests/general/test_salad_api.py tests/general/test_salad_source.py tests/general/test_salad_worker.py tests/general/test_salad_session.py tests/general/test_salad_dispatch.py tests/general/test_salad_deployment.py tests/general/test_salad_workflows.py tests/general/test_salad_render_dispatch.py'
docker build --check -f deploy/developer-compute-salad/Dockerfile .
gcloud builds submit --config deploy/developer-compute-salad/cloudbuild.publish.yaml
```

## External Inputs Still Required

- [x] Salad API key is available through the primary checkout's ignored
      `SALAD_CLOUD_API_KEY` dotenv entry and returns an authenticated provider
      response without entering argv or process environment.
- Salad organization and project identifiers.
- [x] A dedicated GHCR username/token with read-only package scope is stored in
      the protected `salad-pilot` environment.
- [x] Published pilot image:
      `ghcr.io/mriabov/robot_cleaner/salad-worker@sha256:380bc3d2ac9849fe634564499f0d32443bfaa19e1d4066e0f8ba006fc298a61a`.
- Existing R2 credentials with the experiment prefix permissions.
