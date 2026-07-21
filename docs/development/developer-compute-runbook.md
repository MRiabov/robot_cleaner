# Developer Compute Operator And Agent Runbook

The [developer-compute architecture](../software/developer-compute.md) is
authoritative. This runbook covers daily routing, GitHub configuration,
credentials, image rollout, diagnosis, and cleanup.

## Agent Use

```bash
# Local, fast, and bounded.
just check
just development-dispatch \
  'uv run --locked pytest -q tests/general/test_specific.py::test_case'
just development-dispatch 'just check' --local-only

# Automatically remote because these are broad or simulator-backed.
just development-dispatch 'just test-general'
just development-dispatch 'just test-genesis'
just development-dispatch 'just ci' --remote

# Remote render with artifact restoration.
just render-dispatch <render-recipe> <artifact-path> '<arguments>'
```

Do not invoke a `render-*` recipe directly on the laptop. Do not run complete
general, Genesis, rendering, or CI tiers locally during ordinary work. A focused
selection at or below 100 simulator-neutral nodes uses one local slot; broader
work uses Salad. Genesis remains one sequential remote job.

`just salad-session-start`, `status`, and `stop` are operator controls. The
active slot keeps two replicas warm by default. Explicit large render or batch
work may request four within the six-replica cross-slot budget. Do not
stop a session another job is using. The scheduled reconciler handles the
normal 25-minute idle shutdown. Status includes the provider's current Batch
and on-call availability estimates for this exact CPU/memory/disk profile; they
are planning signals, not readiness or capacity guarantees.

Lightning is a manual emergency fallback and is not part of CI routing:

```bash
just lightning-studio-up
just lightning-studio-run <recipe> '<arguments>'
just lightning-studio-pull <artifact-path>
```

## Protected GitHub Environment

Create the protected `salad` environment with:

Variables:

- `SALAD_ORGANIZATION`
- `SALAD_PROJECT`
- `SALAD_WORKER_IMAGE` (immutable `ghcr.io/...@sha256:...` coordinate)
- `SALAD_ACTIONS_RUNNER_IMAGE` (last accepted immutable runner coordinate;
  optional first-build cache seed)
- `SALAD_REGISTRY_USERNAME`
- `GCP_PROJECT_ID`
- `GCP_CLOUD_BUILD_REGION`
- `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `GCP_CLOUD_BUILD_SERVICE_ACCOUNT`

Secrets:

- `SALAD_API_KEY`
- `SALAD_GHCR_READ_TOKEN` (dedicated package-read credential)
- `SALAD_GITHUB_SOURCE_TOKEN` (persistent read-only Git source PAT)
- `SALAD_GITHUB_RUNNER_ADMIN_TOKEN` (fine-grained PAT restricted to this
  repository with Administration write; runner registration only)
- `CLOUDFLARE_S3_API_ENDPOINT`
- `CLOUDFLARE_R2_ACCESS_KEY_ID`
- `CLOUDFLARE_SECRET_ACCESS_KEY`

Google Cloud Build reads its GHCR write credential from Google Secret Manager;
that credential is not stored in GitHub. GitHub OIDC must restrict the Cloud
Build service-account binding to this repository. Workers receive none of these
durable provider credentials. CI, manual commands, and direct remote dispatch use
the protected persistent read-only `SALAD_GITHUB_SOURCE_TOKEN` as the Git source
credential. Salad injects it into the container environment. Workers expose it
to Git only through `GIT_ASKPASS` over HTTPS, never in a clone URL, command
argument, or queue request, and remove it from the environment used to execute
repository code.

Direct local provider sessions use the same persistent credential through
`SALAD_SOURCE_CREDENTIAL_PATH`; they must never put it in argv or a Git URL.

## Canonical GitHub Actions Runners

Canonical CI uses `robot-ci-salad-a` and `robot-ci-salad-b`; native development
and render queues never attach to these groups. The lifecycle controller stores
its credential-free SQLite route at
`/home/github-runner/.local/state/robot-ci/salad-actions.sqlite3`. Do not copy that file
between hosts while a lifecycle job is running. GitHub runner/job state and
Salad group state remain authoritative; SQLite contains no job records.

Build or resolve the immutable runner image through canonical CI. For explicit
acceptance after the workflow exists on `main`, dispatch
`salad-actions-pilot.yml` with that digest. The pilot must produce two
concurrent `salad-ci-<slot>` jobs, two uploaded artifacts, and a successful
route activation. Confirm the repository runner page shows ephemeral names
`salad-<slot>-<instance>` and that no runner auto-updated.

Normal runner capacity is active two/inactive zero. A rollout temporarily uses
two old plus two new. Full general may request four active runners, but desired
A+B replicas must remain at or below six. The five-minute
`salad-actions-reconcile.yml` retains the old slot for ten minutes, returns
excess active capacity to two after ten idle minutes, and stops idle runner
capacity after 25 minutes. It must observe both GitHub busy runner state and
queued/running jobs targeting the slot label before any stop or downscale.

The runner supervisor requests a short-lived registration token with the PAT,
then removes the PAT from its environment. Repository jobs have no protected
`salad` environment and must not contain Salad, GHCR, R2, source, or runner
management credentials. Inspect GitHub logs/artifacts and Salad supervisor logs
for the PAT name and known value before acceptance; any match blocks rollout.
Fork PRs are unsupported and fail before lifecycle access.

Cancellation is a GitHub operation. Cancel a pilot job, verify one authoritative
job conclusion, and observe that the same Salad instance registers a new
ephemeral runner without retaining `_work` or runner credentials. To test loss,
stop one idle candidate instance only when GitHub reports it non-busy and no job
targets its label; verify Salad replaces capacity and stale offline registration
is removed. Never kill a busy runner as a replacement test.

Rollback remains available by reverting canonical `ci.yml` to the native queue
coordinator until multiple PR and `main` runs are green. Do not remove native
CI-only claim/result/evidence plumbing until that rollback window closes.
Direct queue submission does not require `SALAD_WORKER_IMAGE` or registry
configuration. Those values are mandatory only for commands that create or
replace a worker slot. Direct dispatch reads the minimal active-slot route from
R2 and otherwise has no lifecycle authority.

## Worker Image

Every code CI resolves the committed worker-input digest before touching Salad.
CI rebuilds the worker only when `uv.lock`, `pyproject.toml`, the Dockerfile,
startup script, worker service, command policy, source safety, or boundary
contracts change. `image-inputs.txt` owns that exact set and `.gcloudignore`
limits upload to it. CI hashes the committed input blobs and resolves the
digest in the Cloud Build result bucket on every code run. A cache hit reuses the recorded
immutable image coordinate; only a cache miss invokes Cloud Build. This image
decision is independent of PR-diff-based test selection, so a later docs commit
may rerun required tests without rebuilding the same container. Cloud Build
pushes a content-digest tag and reports an immutable registry digest. A short,
serialized lifecycle job waits for only the inactive slot's retained queue to
drain, then deploys that slot. It waits for two
exact-version workers, runs `just check` through that slot's queue, and
atomically flips the generation-checked R2 route. The previous slot continues
draining and remains available for rollback or stale dispatchers until the
25-minute reconciler stops it. The manual workflow passes `rollout --force`
when an operator intentionally needs to refresh persistent source or registry
credentials without changing the image digest.

Salad registry authentication is write-only. Never patch only
`container.image`; submit the complete container definition and registry
authentication together. A successful rollout requires the inactive group
image to match, two ready instances to run its current version, and a passing
real canary before route activation.

Ordinary pushed code and test changes are fetched from Git and do not rebuild
the image or upload an archive. Dirty or unpushed development dispatch uploads
only a deterministic patch and safe-untracked overlay. A lockfile change must
never run on an older baked environment.

The coordinator may use `uv tool run --from rust-just==1.56.0 just` only as an
outer bootstrap on a host that does not install Just. Salad job envelopes send
bare `just ...` commands. The worker image pins and installs Just 1.56.0, so a
render never installs a tool at job time, needs a writable uv tool directory,
or depends on package-network access before its recipe can start.

## CI Lifecycle

Ordinary PR and `main` pushes run `.github/workflows/ci.yml`:

1. A lightweight `robot-ci-queue-coordinator` detects affected tiers and hashes the image inputs
   independently.
2. A queue coordinator invokes Cloud Build only when the exact image-input
   digest has no recorded immutable coordinate.
3. The OVH `robot-ci-control` runner briefly acquires the
   `salad-worker-lifecycle` lock. It proves the inactive slot queue idle,
   deploys two workers there, runs a real canary, and atomically flips the route.
   The active slot and its jobs are never replaced. Before provider access, it
   compares the run's source SHA with the remote branch head and drops
   superseded runs.
4. The lifecycle runner deletes its registry and source credentials and
   releases the lock before tests begin.
5. A queue coordinator submits work independently of the lifecycle
   runner. Multiple stable-image CI runs may enqueue concurrently; Salad owns
   scheduling across the active slot's two warm workers. Explicit large
   workloads can request four without exceeding six replicas across both slots.
6. Quality runs first. Full general CI enqueues four duration-balanced jobs
   before waiting; affected general CI uses one worker's warm testmon cache.
7. Genesis is submitted only after general succeeds and uses one worker.
8. JUnit, result JSON, and worker stdout/stderr are restored and uploaded.
9. The queue API credential is deleted. Workers remain warm for later development.

The workflow has no run-wide concurrency lock or cancellation because a run may
already own native provider jobs that GitHub cannot safely interrupt.
Superseded runs that have not reached Salad are discarded by the serialized
lifecycle head check; runs already executing provider jobs drain normally while
a newer run may enqueue against the same stable worker image.

Workflow/cache metadata and coordinator-only Salad API/session code do not
expand project-test selection to Genesis. A `tests/general`-only or Salad
control-plane-only change runs affected general coverage without Genesis.
Runtime, lockfile, task-runner, and Genesis changes retain the broader gates.

The manual `salad-manual.yml` workflow's `dqa-render-acceptance` workload is the
reproducible render acceptance route. One OVH coordinator refreshes the current
repository-read token once, rolls and activates the inactive slot, requests
four active-slot workers within the six-replica budget, and dispatches four
concurrent whole-seed Salad jobs for seeds `0-9` and ten calibrated views per
seed. It restores the four artifact roots, verifies exact
100-request/100-capture/zero-failure accounting, deterministic seed ownership,
all RGB/depth/semantic/normal file digests, and camera calibration, then stops
the group. Only the compact summary and shard reports are uploaded to GitHub;
the coordinator performs validation against the fully restored files before
cleanup.

If a newly active slot later proves unhealthy, an operator may run
`python -m scripts.development.compute.salad_blue_green rollback`. Rollback
starts the recorded previous slot if necessary, requires two ready workers,
runs the same real canary, and only then conditionally flips the route. A failed
rollback canary leaves routing unchanged.

The five-minute `salad-reconcile.yml` workflow derives recent activity for
both slots from provider instances and each complete paginated queue history,
refuses to scale down active work, returns a four-worker slot to two only after
ten observed idle minutes, and stops either slot after 25 observed idle
minutes. Reading only
the first queue-history page is forbidden because older queues can place current
active work on a later provider page. The reconciler uses the Salad API key plus
the R2 credentials needed to restore and persist the small monthly accounting
ledger; it does not need the registry credential.

## Main Health And Notifications

Full authoritative CI runs at 04:17 and 16:17 Dublin time. Configure optional
repository variable `CI_HEALTH_NOTIFY_LOGIN`; otherwise the repository owner is
assigned. The reporter maintains one `ci-main-health` issue. The watchdog runs
one hour later and treats absence, a stuck run, missing tier evidence, or a
failed reporter as red.

Exercise before making the PR ready:

1. Dispatch `main-health.yml` with `force_failure=true`; verify one assigned issue.
2. Repeat; verify no duplicate and no repeated mention.
3. Change the signature; verify an immediate update.
4. Run green; verify recovery evidence and closure.
5. Exercise the watchdog against a missing/incomplete scheduled run.

## Rotation And Incident Response

Rotate the Salad API key and GHCR token after the diagnostic exposure recorded
during this rollout. Update the protected GitHub environment first, verify one
status call and one authenticated image pull, then revoke the old credential.
Update local ignored dotenv files only if local operator commands still need
them. Delete the retired source deploy key and protected environment secret
after the HTTPS rollout succeeds. Never print a source token or pass one through
argv.

On suspected compromise: stop new dispatch, force-stop the Salad group if safe,
revoke the affected credential, inspect queue and R2 audit history, replace the
secret, and run the secret scan before resuming. A busy worker has no durable
provider credential, but its unexpired object capabilities must still be
treated as exposed.

## Stable Faults

For a provider job that fails without queue output, inspect the SaladCloud
container logs first. The worker service uses standard exception logging, so
the container log contains the full traceback and native Pydantic validation
message. A queue status of `failed` alone is not sufficient diagnosis; do not
reduce worker exceptions to an exception class or invent a parallel error-code
mapping.

| Fault | Meaning and action |
|---|---|
| `SALAD_AUTH_REJECTED` | Rotate/repair the protected API key. |
| `SALAD_RATE_LIMITED` | Honor retry/reset; do not shorten polling. |
| `SALAD_SESSION_NOT_READY` | Start/reuse the group and wait for one current-version worker. |
| `SALAD_IMAGE_ROLLOUT_TIMEOUT` | Inspect group version, image, registry auth, and system events. |
| `SALAD_GITHUB_SOURCE_AUTH_MISSING` | Refresh the full container configuration with a repository-read-only source token. |
| `SALAD_GIT_FETCH_*` | Use the stable DNS/network/auth/ref/timeout suffix to repair the exact HTTPS fetch boundary; every Git subprocess is bounded to 120 seconds, and raw stderr or tokens must never enter URLs or arguments. |
| `SALAD_SOURCE_*` | Repair exact Git identity or the safe overlay; never bypass validation. |
| `SALAD_CLAIM_OWNER_RESULT_TIMEOUT` | A duplicate delivery found an existing immutable claim, but its owner did not publish before the bounded join deadline. Inspect the owner attempt and provider logs; the duplicate intentionally publishes no terminal evidence. |
| `SALAD_QUEUE_JOB_TIMEOUT` | Cancellation was requested; inspect provider state and evidence. |
| `SALAD_MONTHLY_SPEND_STOP` | No new session until measured usage is reconciled. |

## Acceptance Evidence

Keep provider timestamps and queue results outside Git under
`artifacts/development/salad/`. Record cold allocation, warm queue wait,
execution duration, CPU identity/features, peak RSS, worker-seconds, idle
seconds, and cost. Required gates remain in the
[delivery tracker](tasks/salad-developer-compute.md). Unit tests prove
contracts; they do not replace real four-worker, Genesis, rendering,
interruption, worker-replacement, and notification demonstrations.
