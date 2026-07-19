# Developer Compute, CI, And Main Health

This document owns the architecture for developer CPU offload, ordinary CI,
shared caches, and authoritative `main` health. Product qualification remains
owned by the policy and evaluation architecture; a green developer-compute job
is never policy-qualification evidence.

## Goals And Capacity

The platform gives developers and coding agents one interface for local checks
and remote CPU work without making a laptop run Genesis, rendering, broad test
selections, or CPU ML experiments. Capacity is exactly five concurrent worker
slots: one fixed four-vCPU/eight-GB OVH worker plus zero to four Hetzner burst
workers. OVH also runs the controller. The controller does not create a public
endpoint and reconciles GitHub every five seconds.

Expected interactive demand is approximately 650 burst-worker hours per month:
four workers active on average including OVH during a 50-hour development week.
At the accepted pilot rate, the controller warns at EUR 15 and stops new
Hetzner provisioning at EUR 25 per calendar month. The stop does not cancel a
busy job.

```mermaid
flowchart LR
    A["Developer or coding agent"] --> D["Development dispatcher"]
    P["PR, main, or scheduled CI"] --> Q["GitHub Actions queue"]
    D -->|"local policy"| L["One local slot"]
    D -->|"remote policy"| Q
    Q --> O["One fixed OVH slot"]
    Q --> H["Zero to four Hetzner slots"]
    C["Authenticated controller on OVH"] --> Q
    C --> API["Hetzner Cloud API"]
    API --> H
    R["R2 immutable L2"] <--> O
    R <--> H
    M["Twice-daily main health"] --> Q
    M --> I["One deduplicated GitHub incident"]
```

## Authoritative Execution Policy

| Work | Default execution |
|---|---|
| Pre-commit and `just check` | Directly local |
| Up to 100 simulator-neutral tests | One local slot |
| More than 100 general tests | Remote duration-balanced fan-out |
| Genesis tests | One sequential remote slot |
| Independent CPU renders | Remote, one job per render request |
| Full CI | Remote when policy selects it |
| Twice-daily main health | Full authoritative remote CI |
| CPU ML experiment | Remote `ml-cpu` profile |
| GPU ML experiment | Reserved `ml-gpu`; not implemented |

`just development-dispatch '<command>'` is the validation interface.
`--local-only` forces one local slot; `--remote` forces the queue. Broad
`tests/general`, `tests/genesis`, and `tests/rendering` selections are remote.
The cross-tier `tests` root is rejected because it cannot preserve the Genesis
lifecycle boundary. `just render-dispatch ...` uses the remote queue in `auto`.
Lightning is deliberately outside both dispatchers and remains available only
through its explicit manual recipes.

During the draft rollout, ordinary CI retains its existing runner labels until
repository variable `DEVELOPER_COMPUTE_ENABLED` is exactly `true`. Explicit
development canaries already require `robot-compute`. The variable is the
reviewed cutover/rollback control; it is enabled only after the tracker gates
pass and does not change job contracts or test selection.

## Versioned Boundaries

The strict Pydantic contracts live in `scripts/developer_compute/contracts.py`:

- `RemoteJobRequest` owns source identity, profile, argv, timeout, seed,
  artifact paths/prefix, and optional test plan and development overlay.
- `TestPlan` owns explicit node IDs, selection reasons, estimates, and stable
  shard assignments.
- `CacheManifest` identifies the image, OS, architecture, Python, lockfile,
  compiler, Genesis, Quadrants, Numba, CPU features, source, and scene format.
- `WorkerRecord` owns provider, billing epoch, heartbeat, lifecycle, assignment,
  completed-job count, cache identity, and estimated spend.
- `MainHealthResult` records the exact main SHA, schedule window, expected and
  received tiers, run URL, failures, signature, and terminal state.
- `MainHealthIncident` records issue deduplication, notification cadence,
  signature changes, consecutive failures, and recovery.

Unknown fields, incompatible shards, ambiguous bundles, GPU jobs, unsafe
artifact paths, and green health results with missing evidence fail closed.

## Development Source And Artifacts

A clean job checks out its pushed base revision. A dirty job additionally
creates a deterministic gzip bundle containing the base SHA, a full-index
binary tracked-file patch, permitted untracked regular files, and a content
manifest. Credential-shaped paths, `.env`, `ovh.conf`, secret directories,
symlinks, ignored files, caches, artifacts, dependency trees, runtime state,
and model weights are not accepted. The worker verifies the R2 digest,
archive paths, manifest, patch digest, and base SHA before applying the overlay.

Bundles use digest-addressed R2 objects beneath
`developer-compute/v1/development-bundles/` and require a 24-hour bucket
lifecycle. Results and requested artifacts are immutable R2 objects and also
produce short GitHub Actions result artifacts for interactive retrieval and
failure diagnosis. R2 failure makes the remote job red; it never silently
falls back to unverified bytes.

## Cache Hierarchy And Trust

Worker disks are disposable L1 caches. R2 is immutable shared L2. Namespaces
are `dependencies`, `compiled-code`, `genesis`, `quadrants`, `numba`,
`scene-materialization`, `test-selection`, `model-data`, and `results`.
Workers never mount a shared writable cache. Every lookup records the manifest,
hit/miss reason, bytes, and restore duration.

Native cache reuse requires exact CPU-feature and toolchain identity. PR and
development jobs are read-only cache consumers. Dependency and compiled cache
promotion requires a successful trusted cache-builder job. Test-selection state
is published only after a complete successful authoritative `main` run. Model
weights and datasets remain outside Git and GitHub's general cache.

## Queue Controller And Worker Lifecycle

The controller runs unprivileged on OVH. GitHub, Hetzner, and controller SSH
credentials are encrypted by the OVH host key and exposed through systemd
`LoadCredentialEncrypted`. The GitHub credential is read from the credential
file for HTTPS authorization only. It is never sent to Hetzner, argv, an
environment file, cloud-init, R2, source bundles, logs, or artifacts. Required
repository permissions are Actions read, Administration write for JIT runner
configuration, and Metadata read.

Authenticated GitHub polling begins at five seconds, uses ETags, and queries
job details only through conditional responses. Below 1,000 remaining requests
the interval becomes 15 seconds; below 250 it becomes 60 seconds. `403`, `429`,
`Retry-After`, and reset headers suspend non-critical work. Authentication or
scope failure emits `GITHUB_AUTH_REJECTED` and stops reconciliation.

OVH is one persistent execution slot. The controller provisions only unmet
demand and caps burst capacity at four. Scheduled jobs sort after interactive
jobs. A fresh repository JIT registration is generated for each assignment and
sent to a worker over stdin through SSH restricted by the Hetzner firewall to
OVH. The persistent GitHub credential never crosses that boundary. A warm VM
may accept another JIT job only after its previous runner exits and the worker
wipes `_work` and registration state.

Idle excess is deleted five minutes before the next whole-hour boundary.
Failed bootstrap, three-minute stale heartbeat, unhealthy provider state, and
idle sessions beyond eight hours are reaped. Busy work is not deleted merely
to avoid a new billing hour. State is written atomically with mode `0600`, and
every decision records its capacity, spend estimate, reason, and dry-run state.

## Test Selection And Genesis

Node collection uses pytest collection-only mode and must not construct
Genesis. Affected selection starts from the last immutable successful full-main
baseline and includes changed tests, explicit source dependencies, safety
canaries, and the known-failure ledger. Lockfiles, pytest/CI configuration,
`conftest.py`, lifecycle code, dynamic loading, dispatch, and Genesis
materialization force the complete affected tier.

General tests use deterministic longest-processing-time packing from historical
durations, with at most four shards. Genesis is always one sequential process
with the process-scoped atlas, and its workflow depends on general. A failure
is recorded; it is never rerun into green. A known failing node remains selected
until two later complete authoritative `main` runs pass it.

## Authoritative Main Health

`.github/workflows/main-health.yml` starts at 04:17 and 16:17
`Europe/Dublin`. It pins the workflow SHA, requests a complete general and
Genesis run, never uses affected-only selection, and does not cancel an older
health run. The final reporter runs on `ubuntu-24.04`, outside the self-hosted
pool, with only contents read, actions read, and issues write. It aggregates
success, failure, cancellation, timeout, missing jobs, and JUnit failure nodes,
writes `main-health-v1` JSON, and then updates notification state.

The watchdog starts at 05:17 and 17:17 on a GitHub-hosted runner. A missing
schedule, non-terminal run, missing reporter, failed reporter, absent tier, or
notification-permission failure is red `main`. This covers controller failure
and a completely unavailable worker pool.

At most one open issue carries `ci-main-health`. The first failure creates and
assigns `[CI] main is red at <sha>` and mentions `CI_HEALTH_NOTIFY_LOGIN`, which
defaults to the repository owner. Identical failures update without another
mention, remind once per 24 hours, and comment immediately when SHA/signature
changes. The first complete green run comments with duration and closes the
issue. A later regression creates a new issue.

## Evidence Boundary

Unit tests and dry-run controller output prove contracts and failure handling,
not provider suitability. CX33 remains provisional until the pilot in the
[implementation tracker](../development/tasks/developer-compute-platform.md)
passes. The PR remains draft through observation mode and the OVH/Hetzner
canary. Genesis or rendering may be routed to CPX32, then CCX23, without
changing the general-test pool if measured p95 or memory gates fail.

See the [operator and agent runbook](../development/developer-compute-runbook.md)
and [provider decision](../decisions/0012-unified-developer-compute-provider.md).

## Opt-In Salad Experiment

The stacked [Salad experiment](../development/tasks/salad-developer-compute-experiment.md)
adds a native Job Queue path for explicitly requested heavy sessions. It is not
part of the five-slot authoritative pool, does not change CI labels or default
dispatch, and never starts from ordinary local work. Four 8-vCPU/16-GB workers
are requested together only by `salad-session-start`; OVH scales an inactive
session to zero after 90 minutes. The experiment's USD 40 warning and USD 60
stop are emergency ceilings based on observed instance seconds, not projected
developer hours.

Salad uses a deterministic full-source archive rather than the Git patch
overlay used by GitHub jobs. Workers receive expiring R2 object capabilities
and a queue envelope, not durable credentials. Queue redelivery after an
immutable execution claim returns terminal `SALAD_WORKER_INTERRUPTED`. See
[ADR 0013](../decisions/0013-experimental-salad-developer-compute.md); no
authoritative route changes unless its measured pilot passes.

## External References

- [Hetzner cost-optimized server specifications](https://www.hetzner.com/cloud/cost-optimized)
- [Hetzner server pricing](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/)
- [Hetzner primary IPv4 pricing](https://docs.hetzner.com/cloud/servers/primary-ips/overview/)
- [Hetzner shared-resource behavior](https://docs.hetzner.com/cloud/servers/faq/)
- [Hetzner hourly billing](https://docs.hetzner.com/cloud/billing/faq/)
- [GitHub repository JIT runner permissions](https://docs.github.com/en/rest/actions/self-hosted-runners)
- [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- [GitHub scheduled workflow behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
