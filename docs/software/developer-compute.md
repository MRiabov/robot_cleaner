# Developer Compute, CI, And Main Health

This document owns developer CPU offload, ordinary CI, shared caches, and
authoritative `main` health. A green compute job is verification evidence, not
robot-policy qualification evidence.

## Architecture

SaladCloud is the only remote execution provider. Canonical CI and native
developer/render dispatch use separate Salad groups and scheduling contracts.
GitHub Actions schedules canonical CI directly onto ephemeral Salad-hosted
self-hosted runners. Native Job Queues schedule dirty/unpushed development work
and renders. The existing OVH host performs only lightweight planning,
content-addressed image lookup, serialized lifecycle changes, and health
reporting.

```mermaid
flowchart LR
    DEV["Developer or coding agent"] --> DISPATCH["Local/remote dispatcher"]
    PR["PR, main, or health schedule"] --> GHA["GitHub Actions scheduler"]
    GHA --> OVH["OVH plan, image, and lifecycle"]
    GHA --> CIROUTE["SQLite CI route"]
    CIROUTE --> CIA["Runner slot A"]
    CIROUTE --> CIB["Runner slot B"]
    DISPATCH -->|"small"| LOCAL["One local slot"]
    DISPATCH -->|"heavy"| ROUTE["Atomic A/B route in R2"]
    OVH --> ROUTE
    ROUTE --> QUEUEA["Slot A native queue"]
    ROUTE --> QUEUEB["Slot B native queue"]
    QUEUEA --> WORKERS["Zero to four 8-vCPU workers per active slot"]
    QUEUEB --> WORKERS
    GIT["GitHub exact commit fetch"] --> WORKERS
    R2["R2 overlays and evidence"] <--> WORKERS
    HEALTH["04:17 and 16:17 main health"] --> GHA
    HEALTH --> ISSUE["One deduplicated incident issue"]
```

OVH does not execute project checks, tests, Genesis, or renders. The five-minute
native-queue reconciler observes complete queue history. A separate Actions
runner reconciler treats GitHub runner busy/online state and queued/running jobs
as authoritative. Both return excess capacity to two after ten observed idle
minutes and stop after 25 idle minutes. The USD 40 warning and USD 60 stop are
emergency guardrails based on observed instance seconds, not a forecast.
The small credential-free accounting ledger is persisted in coordinator-only
R2 state so runner replacement cannot reset the monthly total.
Session status also records Salad's non-binding Batch and on-call availability
estimate for the exact 8-vCPU/16-GB/25-GB profile. The estimate informs cold
start expectations but never converts a queued placement into a false failure.

## Routing Policy

| Work | Default execution |
|---|---|
| Pre-commit and `just check` | Directly local |
| At most 100 simulator-neutral tests | One local slot |
| More than 100 general tests | Native queue for development; Actions matrix for canonical CI |
| Genesis tests | One sequential native or Actions job |
| CPU renders | Salad, one job per render request |
| PR and push CI | Ephemeral Salad-hosted GitHub runners |
| Twice-daily full `main` health | Ephemeral Salad-hosted GitHub runners |
| CPU ML experiment | Salad `ml-cpu` profile |
| GPU ML experiment | Deferred |

`just development-dispatch '<command>'` applies this policy. `--local-only`
forces one local slot and `--remote` forces Salad. `just render-dispatch` uses
Salad in `auto` mode. Lightning remains a manual fallback only through its
explicit recipes.

Queue submission loads only the Salad organization, project, queue/group
coordinates, and API credential. It does not require or resolve a worker-image
coordinate. `SALAD_WORKER_IMAGE` and registry configuration belong exclusively
to worker creation and replacement, so a local dispatcher can submit to an
already-ready session without carrying lifecycle configuration.

Two fixed native-queue slots provide application-level blue/green rollout because Salad
container-group updates replace one group's replicas rather than incrementally
draining them. Slot A retains the original queue/group names; slot B has fixed
`-b` names. A minimal generation-checked R2 record selects the active slot and
records only the previous slot and supported envelope schema. A lifecycle run
waits for the inactive slot's retained jobs to drain, updates only that slot,
waits for two exact-version workers, runs a real
`just check` canary through its queue, and atomically flips the route. Existing
jobs remain on the old queue, and stale dispatchers can continue using that
slot until its 25-minute idle drain completes. A failed rollout or canary never
changes the route.

The normal rollout overlap is two old plus two new workers. Across both slots,
desired replicas are capped at six. A busy four-worker old slot is never scaled
down; the new slot remains at two until the old queue drains. Once safe, the old
slot returns to two only after ten observed idle minutes, while an explicitly
large render or batch workload may then grow the active slot to four.

Canonical CI has independent groups `robot-ci-salad-a` and
`robot-ci-salad-b`, labeled `salad-ci-a` and `salad-ci-b`. SQLite on the OVH
lifecycle host stores only route generation, image digests, and timestamps.
GitHub owns runner assignment and job state. A rollout creates two
inactive-slot runners, waits for exact Salad readiness and GitHub registration,
runs two real Actions canaries, and atomically activates the new label. The old
slot is retained for ten minutes and is stopped only when no busy runner or
queued/running job targets it. Full general may burst the active slot to four;
desired A+B runner replicas never exceed six.

## Source And Job Boundary

Each worker retains a bare repository at `/cache/git/robot-cleaner.git`, fetches
the requested ref over HTTPS with the current repository-read token, verifies the exact
40-character commit identity, and creates a fresh detached worktree per job.
Clean CI sends no source archive. A development job based on unpushed commits or
dirty files sends only a deterministic binary patch plus permitted untracked
files through an expiring R2 URL. The worker applies that overlay to a fetchable
base commit and verifies the whole-source SHA-256 before claiming execution.

Ignored paths, credentials, `.env` files, caches, artifacts, dependency trees,
runtime state, symlinks, and model weights are omitted or rejected. The worker
exposes the token to Git only through an ephemeral `GIT_ASKPASS` helper. The
credential never appears in the remote URL, command arguments, queue request,
or repository command environment. Fork pull requests fail closed before
entering the credential-bearing route. CI, manual commands, and direct local
sessions use the same protected persistent read-only source credential.

`RemoteJobRequest` and `SaladJobEnvelope` bind source identity, origin,
execution profile, shell-free argv, timeout, artifact paths, immutable claim,
and expiring R2 capabilities. A worker creates the claim immediately before
running the command. The claim owner is the only worker authorized to execute
the command or create the immutable terminal result. A redelivered request that
finds the claim waits for and returns that owner's result without executing or
writing result evidence. If the owner never publishes before the bounded join
deadline, the duplicate fails at the queue boundary without inventing a
terminal job result. Command and test failures are terminal result data and can
never be retried into green.

The coordinator enqueues all four general shard requests before waiting and
then restores every result. Those jobs reuse each worker's warm Git object cache.
Genesis is submitted only after general succeeds and always uses one
process-scoped atlas.

## Worker Image And Caches

The native-queue digest-pinned image contains Ubuntu 24.04, the complete locked
Python environment, Genesis prerequisites, `just`, Salad's checksum-pinned
queue bridge, and the small worker service. `UV_NO_SYNC=1` and a read-only baked
environment make dependency drift fail closed. Changes to the lockfile or
worker runtime select a content-addressed image input digest. CI resolves that
digest to an existing immutable image coordinate and invokes Google Cloud Build
only on a cache miss. Test selection remains independently based on the PR diff,
so follow-up commits and the eventual `main` merge can rerun affected tests
without rebuilding an identical image. Ordinary source changes do not rebuild
the image.

Workers keep disposable dependency, Genesis, Numba, scene, testmon, and Git object L1
caches. They are intentionally best-effort and disappear with an instance.
Shared L2 cache promotion is not implemented; R2 carries source overlays,
results, artifacts, the two accounting ledgers, and the tiny A/B route record.

The separate `salad-actions-runner` image pins the GitHub runner checksum and
disables automatic updates. Its supervisor requests a short-lived registration
token, removes the management PAT before any job child exists, registers one
ephemeral job, wipes runner credentials/workspace, retains `/cache`, and
registers again. Canonical CI uses standard Actions logs and artifacts; it does
not use native claim/result envelopes or R2 CI evidence.

Workers run one command at a time in a fresh source directory. Requested
artifacts, JUnit, and sanitized stdout/stderr are uploaded even when the command
fails. Source and runtime state are removed after every attempt; L1 data is
evicted before free disk falls below 5 GB.

The worker acquires the immutable attempt claim before source preparation. A
duplicate delivery therefore joins the claim owner's result without fetching
source, while a claimed source-preparation failure publishes terminal result
data. Every Git subprocess has a 120-second deadline, so a stalled fetch cannot
leave a native queue delivery indefinitely running before command execution.
Overlapping deliveries to one instance claim independently and wait on its
single execution slot; they never escape through a non-terminal busy exception.

Worker commands use the tools baked into the immutable image. In particular,
render envelopes invoke bare `just render-*`; `uv tool run` is a coordinator or
developer-host bootstrap only and never performs a job-time tool installation.

The worker service writes ordinary Python exception logs to container stderr.
SaladCloud container logs therefore retain the complete traceback and native
validation message for request parsing, source preparation, and worker-service
failures. Do not replace those diagnostics with exception-class-only summaries
or a second stable-error taxonomy. Repository command output remains a separate
restored artifact, and the Git source token is neither part of the queue
envelope nor inherited by repository commands.

## CI And Main Health

`.github/workflows/ci.yml` uses OVH for planning, image lookup, and the short
runner lifecycle lock. Static quality and general execute as standard GitHub
jobs on the selected Salad slot. Full general is a four-job matrix; Genesis is
one job after successful general coverage. Testmon selects affected tests from
a warm runner-local database and runs the
complete selected tier on a cold cache miss. An immutable cross-worker baseline
is deferred and is not claimed.
Ordinary failures are not rerun.

Planning keeps orchestration validation separate from project-test breadth.
Workflow and image-cache metadata changes resolve the worker image but do not
by themselves request full general or Genesis. Changes confined to
`tests/general` run affected general coverage without Genesis. Lockfile,
repository task-runner, and actual Genesis/runtime changes retain their broader
gates.

`.github/workflows/main-health.yml` requests complete general and Genesis tiers
at 04:17 and 16:17 `Europe/Dublin`. Its final reporter evaluates every required
step plus restored JUnit. A watchdog at 05:17 and 17:17 treats a missing, stuck,
cancelled, incomplete, or unreported run as red. Both use OVH, so an OVH outage
delays notification until the runner returns; GitHub-hosted independence is not
claimed while the repository has no hosted Actions capacity.

At most one open issue has label `ci-main-health`. The first failure assigns and
mentions `CI_HEALTH_NOTIFY_LOGIN` (repository owner by default). Identical
failures update without repeated mentions, reminders occur at most every 24
hours, changed signatures notify immediately, and the first complete recovery
closes the issue with run evidence.

## Security And Failure Rules

- Salad API, GHCR read, R2, and runner-management credentials exist only in the
  protected GitHub environment and lifecycle coordinator credential files.
- `SALAD_GITHUB_RUNNER_ADMIN_TOKEN` is repository-restricted with
  Administration write. The supervisor uses it only to request registration
  tokens and removes it before job children exist. Canonical jobs receive no
  protected environment, Salad, GHCR, R2, source, or runner-management secret.
- Fork pull requests are rejected before self-hosted execution.
- The persistent GitHub source PAT is read-only and is never put in a queue
  request, Git URL, command argv, or repository command environment.
- Salad receives GHCR authentication only as registry configuration. Registry
  authentication is write-only and must accompany every full container update.
- Apart from the read-only source token in container configuration, workers
  receive only the native queue envelope and short-lived object URLs.
- Authorization headers and signed URLs never enter logs, queue metadata, source,
  artifacts, or argv.
- Missing artifacts, malformed queue responses, R2 failures, interrupted jobs,
  timeouts, and notification failures are red.
- Neither slot is scaled down, replaced, or stopped while its queue has active
  work unless an operator uses the explicit force path.

See the [operator and agent runbook](../development/developer-compute-runbook.md),
[native-queue decision](../decisions/0013-salad-developer-compute.md),
[canonical-CI decision](../decisions/0015-salad-hosted-github-actions-runners.md),
and [delivery tracker](../development/tasks/salad-developer-compute.md).
