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
reconciler or lifecycle workflow concurrently with this pool.

## GitHub App

Create and install one GitHub App on this repository only:

- Administration: write (registration tokens, labels, stale runner deletion)
- Actions: read (complete jobs/runs inspection)
- Issues: write (one actionable lifecycle incident)

Store its App ID and installation ID in `/etc/robot-ci/salad-pool.env`. Store
the private key only at `/etc/robot-ci/secrets/github-app.pem`, mode `0600`.
It must never be a GitHub secret or enter Salad. Fork PR execution stays disabled.

The protected `salad` environment needs only the controller bearer secret
`SALAD_POOL_CONTROL_TOKEN` plus the existing GCP image-build variables. The
same random value is stored at `/etc/robot-ci/secrets/control-token`. Do not
substitute a user PAT or source token.

## OVH Installation

Install the tracked units and Caddy route, then create root-owned mode-`0600`
credential files:

- `salad-api-key`
- `ghcr-read-token` scoped only to pull this package
- `github-app.pem`
- `bootstrap-token` (at least 32 random bytes)
- `control-token` (at least 32 random bytes)
- `r2.env` with the three repository development-bucket S3 values

Copy `salad-pool.env.example` to `/etc/robot-ci/salad-pool.env` and set the
organization, project, App coordinates, repository owner, bucket, registry
username, and public broker URL. Configure `SALAD_BROKER_HOST` for Caddy. The
broker listener is loopback-only; Caddy owns HTTPS and the 16-KB body limit.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now salad-pool salad-broker caddy
sudo systemctl status salad-pool salad-broker caddy
```

Both services use `Restart=always`, credential mounts, `NoNewPrivileges`, and
private temporary directories. Logs contain event names and exception classes,
not headers, tokens, URLs, or bodies.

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

Rollback while previous core is healthy by calling loopback `/v1/activate` with
the current generation, previous slot, and previous immutable image. Never
guess the generation. Do not stop old-slot work; already-planned workflows drain
on their pinned label.

Three consecutive controller failures create or update `Salad runner pool needs
attention`. Registered workers continue accepting jobs during an OVH control
outage. Provider loss leaves work queued. Genuine command/test failures are not
rerun. Rotate the App key, bootstrap secret, Salad key, registry token, and R2
keys independently; restart the corresponding OVH service after rotation.

## Required Acceptance Matrix

- Restart controller and broker; registered workers continue and services recover.
- Stop broker; existing workers execute; a replacement registers after recovery.
- Queue work during drain; it remains queued and capacity returns.
- Prove no busy runner stops during downscale, rollout, or rollback.
- Force cleanup failure; readiness fails and the runner terminates.
- Cancel a job and kill a runner; each has one authoritative GitHub result.
- Fail one blue/green canary; route generation and active slot remain unchanged.
- Drain old/new pinned workflows without contention; desired replicas stay at most six.
- Run two PRs and a render concurrently; inspect shared active-slot balancing.
- Reject wrong repository, workflow, run ID, expired OIDC, and capability replay.
- Scan environment, argv, logs, workspace, and artifacts for every durable secret.
- Verify complete main-health JUnit and tier-result artifacts.
- Verify every compute job's expected Salad label and absence of `ubuntu-*`.
- Run the formatted production/config line gate; it must report at most 999 additions.

Retain native-queue rollback until three green PR runs and two green
`main`/main-health runs. Close superseded experiment PRs only after this matrix
passes. Remove CI-only queue/result/R2-evidence code in the cleanup follow-up;
preserve developer asset storage and non-CI behavior still in use.
