# Developer Compute Operator And Agent Runbook

The [developer-compute architecture](../software/developer-compute.md) is
authoritative. This runbook covers installation, daily use, diagnosis,
rotation, cleanup, and rollout. Commands containing placeholders must be
reviewed before execution.

## Agent Routing

Use these commands without asking the laptop to run broad work:

```bash
# Direct local quality gate.
just check

# Focused simulator-neutral work; auto stays within one bounded local route.
just development-dispatch \
  'uv run --locked pytest -q tests/general/test_specific.py::test_case'

# Explicit single local slot.
just development-dispatch 'just check' --local-only

# Complete general, Genesis, CI, or an explicit remote request.
just development-dispatch 'just test-general'
just development-dispatch 'just test-genesis'
just development-dispatch 'just ci' --remote

# CPU render through the shared pool.
just render-dispatch <render-recipe> <artifact-path> '<recipe arguments>'
```

Never invoke a `render-*` recipe directly on the laptop. Never run complete
`tests/general`, `tests/genesis`, `just test-general`, `just test-genesis`, or
`just ci` locally during ordinary work. Genesis remains one sequential remote
slot. For the temporary fallback, invoke the retained Studio runner directly:

```bash
just lightning-studio-up
just lightning-studio-run <recipe> '<arguments>'
just lightning-studio-pull <artifact-path>
```

Lightning is not a dispatcher backend and does not accept GitHub Actions jobs.

### Explicit Salad experiment

Do not start Salad for local checks or ordinary development. Only after the
operator/user explicitly requests a heavy session:

```bash
just salad-session-start
just salad-session-status

# Explicit Salad provider also forces the remote route.
just development-dispatch --provider salad 'just test-general'
just render-dispatch <render-recipe> <artifact-path> '<arguments>' remote 1 salad

# Refuses active jobs unless --force is explicit.
just salad-session-stop
```

Dispatch starts consuming queued work as soon as the first requested worker is
ready; the remaining replicas continue warming asynchronously. Dispatch never
starts a session implicitly. The OVH timer checks every five minutes and stops
the group after 90 idle minutes. Cold allocation can take up to 45 minutes; use
this path for an intentional heavy batch, not a single focused test.

Build the private image using the manual `Salad worker image` workflow. The
self-hosted trigger authenticates to Google Cloud through repository-scoped
OIDC, submits the small source context to Cloud Build's default free-tier-
eligible `e2-standard-2` worker, and reports the resulting
`ghcr.io/...@sha256:...` coordinate. Salad
does not invoke Cloud Build directly; it imports that immutable GHCR image with
the separate read-only registry credential. Cloud Build imports and refreshes
the stable GHCR `build-cache` tag, so edits limited to the worker service reuse
the operating-system and locked-dependency layers. Image-push progress is
streamed into the build log. Copy the coordinate into
`salad.conf`, then install the OVH timer and stream credentials over stdin:

Salad registry authentication is write-only and must be supplied again for
every container-version update. Never patch only `container.image`. Use
`salad_session rollout-image` from the protected `salad-pilot` environment so
the complete container definition and dedicated read-only registry credential
are submitted together without entering logs or repository state.

```bash
sudo /opt/robot-cleaner/scripts/provision_developer_compute_salad.sh \
  --install-service
sudoedit /etc/developer-compute/salad.conf

ssh <ovh> sudo /opt/robot-cleaner/scripts/provision_developer_compute_salad.sh \
  --credential salad-api < <local-salad-key-file>
ssh <ovh> sudo /opt/robot-cleaner/scripts/provision_developer_compute_salad.sh \
  --credential ghcr < <local-read-only-ghcr-token-file>
```

The GHCR credential must have read-only package scope. It is exposed to the
controller as an encrypted systemd credential only while Salad imports the
private image; it is not a container environment variable. Rotate either
credential with the same stdin operation, confirm one successful status call,
then revoke the old value. Stop the timer and group immediately on suspected
compromise.

The worker bridge remains private on IPv4 localhost because Salad's queue
binary is colocated in the same container. Startup and readiness use exec
probes against `127.0.0.1`; no gateway or public listener is required. The
startup probe uses Salad's maximum 20 failures at 90-second intervals so a
distributed cold allocation may take up to 30 minutes without using an invalid
failure threshold.

Local pilot commands also recognize the existing ignored
`SALAD_CLOUD_API_KEY` entry in the primary checkout's `.env`. The client reads
that named value directly from the file at request time; it does not export it
or serialize the rest of `.env`. An explicit `SALAD_CREDENTIAL_PATH` raw file,
including the OVH systemd credential, takes precedence.

Local session accounting is shared across worktrees at
`${XDG_STATE_HOME:-$HOME/.local/state}/robot-cleaner/salad-session.json`. The
OVH service sets `SALAD_STATE_PATH=/var/lib/developer-compute-salad/state.json`
explicitly so its persistent state remains inside the systemd write boundary.

## OVH Controller Installation

Place the reviewed checkout and locked environment at `/opt/robot-cleaner`.
Install the service, edit only non-secret coordinates, and validate permissions:

```bash
sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh \
  --install-service
sudoedit /etc/developer-compute/controller.conf
sudo stat -c '%U %G %a %n' \
  /var/lib/developer-compute-controller \
  /etc/credstore.encrypted
```

Create a dedicated controller SSH key. Register only its public half in the
Hetzner project. Restrict the Hetzner firewall's SSH source to the OVH address.
Then stream each secret; do not paste it into an argument:

```bash
gh auth token | ssh <ovh> \
  sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh \
  --credential github

ssh <ovh> \
  sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh \
  --credential hetzner < <local-hetzner-token-file>

ssh <ovh> \
  sudo /opt/robot-cleaner/scripts/provision_developer_compute_controller.sh \
  --credential ssh < <controller-private-key-file>
```

The GitHub token requires Actions read, Administration write, and Metadata
read for this private repository. Validate observation mode first:

```bash
sudo -u developer-compute \
  DEVELOPER_COMPUTE_DRY_RUN=true \
  /opt/robot-cleaner/.venv/bin/python -m scripts.developer_compute --once --dry-run
sudo systemctl start developer-compute-controller
sudo journalctl -u developer-compute-controller --since '-10 minutes'
```

Expected steady output is `capacity_decision` with `CAPACITY_STABLE` or bounded
`QUEUED_DEMAND`. Stop if output contains credential text, unexpected queued
jobs, more than four desired burst workers, or an unexplained spend estimate.

## Worker Image And Canary

Build the Ubuntu 24.04 x86 snapshot from a temporary server whose SSH firewall
already permits only OVH:

```bash
sudo /opt/robot-cleaner/scripts/provision_hetzner_worker_image.sh \
  --runner-version <pinned-version> \
  --runner-sha256 <verified-linux-x64-sha256>
sudo systemctl start robot-compute-worker
sudo systemctl status robot-compute-worker
```

Shut down the builder, snapshot it, put the snapshot ID into
`/etc/developer-compute/controller.conf`, and destroy the builder. The snapshot
must contain no `.runner`, `.credentials`, worktree, JIT file, R2 secret, GitHub
token, or job artifact.

For the first canary set `DEVELOPER_COMPUTE_MAXIMUM_BURST_WORKERS=1`, restart
the controller, and submit one focused remote job. Inspect GitHub runner state,
controller events, worker journal, cleanup, and provider inventory. Raise the
cap one worker at a time, then perform the controlled 1+4 load.

Ordinary branch CI continues using the existing labels while repository
variable `DEVELOPER_COMPUTE_ENABLED` is absent or not `true`. After the route
comparison and every acceptance gate passes, set it to `true`; the same
workflow then requires `robot-compute` and profile labels without another code
change. Clear the variable to roll ordinary CI back while keeping explicit
development canaries available.

## R2 Setup And Lifecycle

Use the existing private development bucket or set
`DEVELOPER_COMPUTE_R2_BUCKET`. Add repository Actions secrets for the S3
endpoint, R2 access key, and R2 secret. The worker key should have object access
only to `developer-compute/v1/`; lifecycle-management authority belongs to the
operator, not workers.

Configure and verify a 24-hour expiration for
`developer-compute/v1/development-bundles/`. Results, caches, model/data, and
review evidence use separately reviewed retention. Never give PR or
development jobs permission to overwrite promoted cache aliases; all data
objects are digest addressed.

```bash
uv run --locked python scripts/configure_developer_compute_r2.py
uv run --locked python scripts/configure_developer_compute_r2.py --apply
```

The first command prints the exact rule without mutation. The second applies
and reads it back, and therefore requires operator lifecycle authority that is
not granted to workers.

## GitHub Main-Health Setup

Set repository variable `CI_HEALTH_NOTIFY_LOGIN` to the assignee/login, or
leave it unset to use the repository owner. Enable personal Actions
notifications for failed workflows only. The issue is the authoritative alert.

Exercise from `main-health.yml` workflow dispatch:

1. Run with `force_failure=true`; confirm one assigned `ci-main-health` issue.
2. Repeat; confirm no duplicate and no repeated mention.
3. Produce a different failure signature; confirm immediate update/comment.
4. Run green; confirm recovery comment and closure.
5. Dispatch the watchdog after withholding/simulating the scheduled run;
   confirm missing-run reporting.

Do not mark the implementation PR ready based on unit fakes alone.

## Rotation And Revocation

Create the replacement credential before revoking the old one. Stream it with
the same `--credential` operation, confirm `systemd-creds decrypt` succeeds,
restart the controller, and observe one successful reconciliation. Then revoke
the old provider credential. Rotation replaces the encrypted file atomically;
the plaintext temporary is shredded by the provisioning trap.

For GitHub compromise, revoke immediately, stop the controller, delete any
unexpected repository runners, rotate the controller SSH key if its boundary
is uncertain, inspect Hetzner inventory and R2 audit logs, then reinstall the
minimum-scope token. `GITHUB_AUTH_REJECTED` is expected until replacement.

## Diagnosis And Cleanup

Stable faults and actions:

| Fault | Meaning and response |
|---|---|
| `GITHUB_AUTH_REJECTED` | Token missing/revoked/wrong scope; provisioning is closed. |
| `GITHUB_RATE_LIMITED` | Honor retry/reset; do not shorten polling. |
| `HETZNER_AUTH_REJECTED` | Rotate provider token; verify no mutation occurred. |
| `WORKER_BOOTSTRAP_TIMEOUT` | Inspect cloud-init/image, then allow reaper deletion. |
| `WORKER_HEARTBEAT_STALE` | Inspect private SSH/firewall and worker service. |
| `MONTHLY_SPEND_STOP` | No new workers; reconcile invoice before changing cap. |
| `DEVELOPMENT_DISPATCH_BASE_NOT_PUSHED` | Push the base commit; bundles are overlays, not full repositories. |
| `SOURCE_BUNDLE_CREDENTIAL_PATH` | Remove the secret-shaped untracked path; never override. |

List exact controller-owned provider resources by the `owner=robot-cleaner`
label before deleting anything. Busy jobs finish unless the resource is
confirmed compromised. Failed, stale, and idle-boundary deletion is normally
controller-owned; manual deletion is an incident action and must be recorded.

## Pilot Measurements

Record at least ten cold and ten warm rows with provider/server type, image,
queue time, provisioning, SSH readiness, JIT registration, R2 restore bytes and
seconds, `just check`, general tests, Genesis atlas/test, CPU render, peak RSS,
teardown, billed hours, and cost. Store the machine-readable report under the
PR's ignored artifact tree and link it from the tracker/PR. Apply the exact
acceptance thresholds in the tracker; do not average away a p95 or OOM failure.
