# Infrastructure decisions

Numbered decisions owned by `infrastructure/`. The entry format is in
[the docs conventions](../docs-conventions.md#decisions).

### 01. CI runs on the Salad native job queue

**Decided:** Salad is the only remote compute for CI and development; four Batch
replicas each run one native-queue job, coordinated by one fixed OVH machine
that runs no heavy job. Workers hold no Salad, registry, or storage
credential; they fetch exact commits with a read-only token, and the group
scales to zero after 25 idle minutes.

**Why:** one provider, one queue, and per-second billing replace the OVH and
Hetzner runner fleet and its provisioning code.

**Rejected:** Salad containers as GitHub self-hosted runners; keeping the OVH
and Hetzner fleet.

Superseded 2026-07-21 by
[02](#02-github-actions-schedules-persistent-salad-runners).

2026-07-19

### 02. GitHub Actions schedules persistent Salad runners

**Decided:** GitHub Actions is the only scheduler; persistent Salad instances
register as repository runners in two blue-green slots of two core and two burst
runners, at most six replicas. Each instance wipes everything but `/cache`
between jobs and quarantines itself when cleanup fails. A repository-scoped
administration token is exposed only to OVH lifecycle jobs and cleared before a
runner starts; this is a recorded temporary regression until a GitHub App
replaces it.

**Why:** GitHub then owns assignment, logs, cancellation, and results, which the
native queue had to rebuild.

**Rejected:** the native queue (01); Kubernetes jobs through Virtual Kubelet,
which cold-start every short job; ARC with KEDA; four separate fixed pools.

Superseded in part 2026-10-29 by
[04](#04-ci-keeps-its-artifacts-in-github-caches-not-r2): R2 signed URLs no
longer carry CI overlays or artifacts.

2026-07-21

### 03. The R2 asset store stays as the development asset store

**Decided:** the private `robot-cleaner-development-assets` R2 bucket stays as
the development asset store. `.env.r2` is the only credential file, the lock
manifests stay tracked, and runtime, ordinary tests, and CI never fetch from R2
implicitly.

**Why:** the assets are still too large for Git and shared across worktrees.

**Rejected:** deleting the store, which forces assets into Git or ad hoc copies.

2026-10-29

### 04. CI keeps its artifacts in GitHub caches, not R2

**Decided:** GitHub Actions cache and job artifacts carry everything CI has to
keep between jobs. CI does not use R2 as a transport.

**Why:** the R2 CI transport existed only for the distributed pool, and GitHub
already provides the cache, logs, and artifacts.

**Rejected:** keeping R2 as CI transport, which adds credentials and a network
hop GitHub already provides.

2026-10-29
