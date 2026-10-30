# Developer Compute Operator And Agent Runbook

The [architecture](../software/developer-compute.md) is authoritative. This
runbook covers daily use, installation, rollout, rollback, and acceptance.

## Daily Use

```bash
just check
just development-dispatch 'uv run --locked pytest -q tests/general/path.py::test_case'
just development-dispatch 'just test-general' --remote
just development-dispatch 'just test-genesis' --remote
just render-dispatch <render-recipe> <artifact-path> '<arguments>'
```

Focused simulator-neutral work may remain local. Broad general, Genesis,
renders, and canonical CI use the same GitHub Actions Salad label. Do not invoke
a render recipe directly on the laptop. GitHub is the queue, cancellation,
log, artifact, and result UI. Never manually stop a runner group for ordinary
idle cleanup; the controller reduces four to two after ten idle minutes and
stops core after 25 total idle minutes.

The legacy native queue is rollback-only during acceptance. Do not run its
reconciler or lifecycle workflow concurrently with this pool. Its image
supervises both the localhost execution server and Salad queue bridge: either
process exiting terminates the container. `/live` represents process health;
`/ready` is unavailable while the single execution slot is busy. Unexpected
exceptions after a valid envelope become one terminal failed queue result.
The coordinator reads only the immutable claim's Salad instance UUID and
cancels a running job after two provider observations prove that instance was
replaced. The native reconciler also cancels a non-terminal orphan after that
job's own signed-envelope expiry. Neither path guesses a shorter runtime or
retries the job.

## Temporary Repository PAT

The protected `salad` environment stores `SALAD_GITHUB_RUNNER_ADMIN_TOKEN`,
copied from local `GITHUB_API_KEY_ADMINISTRATION`. It must be repository-scoped
with Administration read/write. Lifecycle jobs materialize it in a mode-0600
run-specific `/tmp` file and delete it in `always()`. New Salad instances see
the PAT only while PID 1 exchanges it for a registration token; PID 1 clears it
before starting the runner child. Fork workflows remain rejected before
self-hosted assignment.

This is a documented temporary security regression. Salad may observe startup
environment, and a compromised supervisor before the exchange could read the
PAT. Never expose it to a repository job, command argument, log, artifact,
workspace, or cache. Use `GITHUB_API_KEY_PACKAGES_READ_ONLY` for Salad pulls and
the existing write-only build secret for GHCR publication. Rotate the admin PAT
after cutover and replace it with a repository GitHub App.

Dirty overlays and render results use two-hour signed R2 URLs in manual
workflow-dispatch inputs. GitHub stores those inputs; mask each URL before
transfer and never print the event payload. Revoke/rotate R2 keys immediately
if a URL appears in logs.

## Clean-Room Deployment

New compute workflows invoke the same reconciler beside their queued work; the
five-minute schedule is the idle and failure safety net. There is no controller
daemon, broker, DNS record, SSH installation, or manual
Salad group creation. A repository agent with the shared ignored `.env`, `gh`,
and ordinary push access can deploy the pool entirely through the tracked
workflows.

From the primary checkout, install the three protected environment secrets
without printing them:

```bash
set -a
source .env
printf %s "$SALAD_API_KEY" | gh secret set SALAD_API_KEY --env salad
printf %s "$GITHUB_API_KEY_PACKAGES_READ_ONLY" | gh secret set SALAD_GHCR_READ_TOKEN --env salad
printf %s "$GITHUB_API_KEY_ADMINISTRATION" | gh secret set SALAD_GITHUB_RUNNER_ADMIN_TOKEN --env salad
set +a
```

Confirm secret names—not values—and required variables:

```bash
gh secret list --env salad
gh variable list --env salad
```

The environment must contain `SALAD_API_KEY`, `SALAD_GHCR_READ_TOKEN`, and
`SALAD_GITHUB_RUNNER_ADMIN_TOKEN`. Variables must include
`SALAD_ORGANIZATION`, `SALAD_PROJECT`, `SALAD_REGISTRY_USERNAME`, and the four
existing `GCP_*` image-build coordinates. Cloud Build reads its GHCR write
credential from Secret Manager; it is not a GitHub environment secret.

Push the deployment branch or merge it. `ci.yml` then performs the deployment:

1. Resolve or build the immutable runner image.
2. Materialize run-specific mode-0600 credentials on `robot-ci-control`.
3. Create two inactive-slot core instances, never touching a busy slot.
4. Wait for exact instance-to-runner registration.
5. Run two concurrent real `just check` canaries.
6. Activate one generation and run selected CI on that label.
7. Delete every temporary credential file in `always()`.

Missing secrets fail before provider mutation with
`SALAD_POOL_API_KEY_MISSING`, `SALAD_POOL_GHCR_TOKEN_MISSING`, or
`SALAD_POOL_GITHUB_ADMIN_MISSING`. Never rerun those failures until the named
secret exists. The route database is created automatically at
`/home/github-runner/.local/state/robot-ci/salad-pool.sqlite3`.

After the first green run, verify:

```bash
gh api --paginate repos/MRiabov/robot_cleaner/actions/runners \
  --jq '.runners[] | select(.name | startswith("salad-")) | [.name,.status,.busy,([.labels[].name]|join(","))] | @tsv'
gh run list --workflow ci.yml --limit 5
gh run list --workflow salad-reconcile.yml --limit 5
```

Exactly two active-slot core runners must be online initially. No runner may
contain the administration PAT in its job environment, workspace, arguments,
logs, artifacts, or cache. Trigger `salad-manual.yml` once with a clean pushed
revision, then once through `just render-dispatch` to prove signed download and
upload. A second agent should need only this section and normal repository
credentials; any additional host-local step is a deployment defect.

## Image And Pilot

The CI planner hashes `deploy/ci-salad-runner/image-inputs.txt`. A known digest
reuses the immutable Cloud Build result; a cache miss builds and pushes once.
Private Salad image caching remains enabled. Do not patch an image field alone:
the controller submits the full container and registry configuration.

Before canonical cutover, manually dispatch `ci.yml` from the feature ref. It
must create only the inactive slot's two core runners, wait for two exact-image
online registrations, run two concurrent `just check` canaries, and then flip
one expected route generation. Inspect all four fixed groups and repository
runners. Desired A+B must never exceed six.

Run two unrelated feature workflows and one manual render together. Verify the
same active label, concurrent assignment, normal GitHub logs/cancellation, the
render's R2 artifact index, and no hosted runner. A warm selective run should
finish in one to three minutes; report image allocation separately.

## Drain, Rollback, And Incidents

For scale-down the controller must observe all queued/running jobs and all
runners, map every targeted runner name to a live Salad instance, require
online+idle, remove the slot label, and repeat the observations. Any incomplete
page, authentication error, missing runner, busy transition, or new job aborts
mutation and restores labels. Stale GitHub registrations are deleted only after
Salad proves the instance absent.

Rollback while previous core is healthy by manually dispatching the lifecycle
workflow with the observed generation, previous slot, and previous immutable
image. Never guess the generation. Do not stop old-slot work; already-planned
workflows drain on their pinned label.

Registered workers continue accepting jobs when lifecycle workflows are
unavailable. Provider loss leaves work queued. Genuine command/test failures
are not rerun. Rotate the admin PAT, Salad key, registry token, and R2 keys
independently.

## Required Acceptance Matrix

- Disable lifecycle workflows; registered workers continue executing.
- Restore GitHub access; a replacement instance registers automatically.
- Queue work during drain; it remains queued and capacity returns.
- Prove no busy runner stops during downscale, rollout, or rollback.
- Force cleanup failure; liveness/readiness fail and the runner terminates.
- While a job runs, verify `/live` succeeds and `/ready` reports unavailable.
- Replace a runner and verify the remote Genesis/Quadrants cache is restored.
- Cancel a job and kill a runner; each has one authoritative GitHub result.
- Fail one blue/green canary; route generation and active slot remain unchanged.
- Drain old/new pinned workflows without contention; desired replicas stay at
  most six.
- Run two PRs and a render concurrently; inspect shared active-slot balancing.
- Prove signed URLs expire and never appear in job logs or artifacts.
- Scan environment, argv, logs, workspace, and artifacts for every durable
  secret.
- Verify complete main-health JUnit and tier-result artifacts.
- Verify every compute job's expected Salad label and absence of `ubuntu-*`.
- Run the emergency production/config line gate; it must report at most 1,666
  additions after stacked environment-generation PR #219 added 167 lines.
  Restore the original 999-line target in the cleanup follow-up.

Retain native-queue rollback until three green PR runs and two green
`main`/main-health runs. Close superseded experiment PRs only after this matrix
passes. Remove CI-only queue/result/R2-evidence code in the cleanup follow-up;
preserve developer asset storage and non-CI behavior still in use.
