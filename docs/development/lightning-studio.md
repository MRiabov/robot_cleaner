# Optional Lightning Studio Development Runner

The Lightning Studio runner offloads existing repository recipes to one
persistent CPU Studio. It is developer tooling for M8/M9 rendering, simulation,
and bounded experiments. It does not select Lightning as a production runtime,
change the canonical CPU/EGL acceptance environment, or make a cloud render
accepted evidence by itself.

## Local Configuration

Install the locked development environment, then authenticate the Lightning CLI
once through its browser flow:

```bash
just setup
uv run lightning login
```

In the Studio UI, use **Connect via SSH** once. Run the generated setup command
locally; it writes a dedicated key and the `ssh.lightning.ai` profile beneath
`~/.ssh/`. Never copy the setup URL, private key, Lightning API key, or SSH
configuration into the repository.

Export the non-secret provider coordinates in the local shell:

```bash
export LIGHTNING_STUDIO_NAME=robot-cleaner
export LIGHTNING_STUDIO_TEAMSPACE=<owner>/<teamspace>
export LIGHTNING_STUDIO_SSH=<studio-id>@ssh.lightning.ai
export LIGHTNING_STUDIO_MACHINE=CPU
```

The runner reads these coordinates and optional `LIGHTNING_USER_ID` /
`LIGHTNING_API_KEY` from the process environment, an ignored `.env` in the
current worktree, or the primary checkout's ignored `.env`. Credentials are
passed to the lifecycle CLI through its child-process environment; they are not
placed in command arguments or synchronized source. Shell environment values
take precedence over `.env`.

Large render assets use the separate
[R2 development asset store](r2-asset-store.md). When `.env.r2` exists in the
primary checkout, Studio synchronization and isolated-job preparation compare
the persistent remote credential digests and provision a changed copy over SSH
stdin. The remote files contain only the R2 endpoint, S3 access key, and S3
secret; the Cloudflare account ID and management API token are excluded. Secret
values never enter Git-visible source, archives, or SSH command arguments. Both
the shared checkout and isolated-worktree parent receive mode-`0600` copies.

`LIGHTNING_STUDIO_REPO_DIR` optionally overrides the persistent remote project
directory. Its default is
`/teamspace/studios/this_studio/robot_cleaner`.

## Lifecycle And Remote Recipes

Start the named CPU Studio and install its idempotent EGL, Git, Python, and `uv`
prerequisites:

```bash
just lightning-studio-up
```

The command is non-interactive after `lightning login`. It fails when the named
Studio, teamspace, CLI authentication, or dedicated SSH key cannot be resolved.
It never creates a Studio implicitly.

Run any existing recipe against the current local worktree:

```bash
just lightning-studio-run render-m8-o4-complex-glazing
```

Recipes with parameters receive one shell-style argument string:

```bash
just lightning-studio-run render-m8-o4-complex-glazing \
  '101 tralee-multi-glazed-bungalow artifacts/milestone-8/o4-complex-glazing'
```

The runner synchronizes tracked files and non-ignored new files before every
remote invocation. This permits pre-commit visual iteration while excluding
ignored `.env`, `data/`, artifacts, virtual environments, logs, and derived
caches. The remote source manifest removes files that disappeared locally while
preserving the Studio's `.venv`, Genesis/Quadrants caches, and generated
artifacts.

Bootstrap revision v3 installs both EGL and the OpenGL dispatch library. EGL
is used by Genesis headless rendering; `libopengl0` lets the locked PyMeshLab
decimator load its CPU mesh filters during remote imported-asset preparation.
Blender itself remains a separately installed external executable, as recorded
by the M8 asset-preparation contract.

If a recipe needs intentionally ignored M8 assets, upload only the required
path explicitly:

```bash
just lightning-studio-push data/m8-runtime-assets/prepared
```

The explicit upload rejects `.env`, `.git`, `.venv`, private-key extensions,
logs, and artifact trees. It is not a general secret-transfer mechanism.
For a reviewed asset family with a tracked R2 lock, prefer
`just asset-store-fetch <manifest>` in the remote recipe. Its persistent shared
cache avoids retransferring unchanged GLBs and textures after request worktrees
expire.

The O8 development render takes the lock itself as a required argument and
materializes its portable catalog before Genesis starts:

```bash
just render-dispatch render-m8-o8-imported-development \
  artifacts/milestone-8/o8-imported-development \
  'config/assets/locks/m8-o8-development-v1.json artifacts/milestone-8/o8-imported-development'
```

That consumer does not contain source acquisition, Blender export, or decimation
fallbacks. Remote worktrees therefore pay only for missing locked objects and
reuse the persistent verified cache on later invocations.

Retrieve only the required repository-relative output:

```bash
just lightning-studio-pull artifacts/milestone-8/o4-complex-glazing
```

## GitHub Actions Overflow Runners

Up to three persistent CPU Studios can each expose one repository-scoped
GitHub Actions listener for CI overflow. They carry `robot-ci`,
`robot-ci-ordinary`, `robot-ci-genesis`, and `robot-ci-lightning`. Static
quality, simulator-neutral general tests, and the sequential CPU Genesis and
rendering gate may use any listener; canonical qualification remains outside
this development/ordinary-CI pool.

Define the independent fleet in the ignored local `.env`. The JSON order maps
to `lightning-ci-1` through `lightning-ci-3`, and names and SSH targets must be
unique:

```bash
LIGHTNING_CI_STUDIOS='[
  {"name":"ci-studio-1","ssh":"<studio-1-id>@ssh.lightning.ai"},
  {"name":"ci-studio-2","ssh":"<studio-2-id>@ssh.lightning.ai"},
  {"name":"ci-studio-3","ssh":"<studio-3-id>@ssh.lightning.ai"}
]'
```

Provision the pinned Linux x64 Actions runners by streaming one short-lived
repository registration token directly into the Lightning lifecycle command:

```bash
runner_version=2.335.1
runner_sha256=4ef2f25285f0ae4477f1fe1e346db76d2f3ebf03824e2ddd1973a2819bf6c8cf
gh api --method POST \
  repos/MRiabov/robot_cleaner/actions/runners/registration-token \
  --jq .token | \
  just lightning-ci-provision \
    https://github.com/MRiabov/robot_cleaner \
    "$runner_version" "$runner_sha256"
```

The local command starts and bootstraps every configured Studio, synchronizes
Git-visible source to each one, and passes the token over each SSH connection's
standard input. The token is never placed in a command argument or file. The
remote provisioner verifies the archive hash and creates exactly one mapped
listener and work directory per Studio. GitHub's generated repository-runner
credentials make every configured Studio part of the private repository's CI
trust boundary.

Provisioning also adds one marked block to
`~/.lightning_studio/on_start.sh`. The block preserves unrelated startup
commands and invokes a process-locked launcher after every Studio restart.
Starting the launcher again is safe: `flock` permits at most one listener for
that Studio's registration. GitHub's normal runner self-update behavior remains enabled;
rerun provisioning with a newly verified release when an explicit repair or
replacement is required.

Inspect the authoritative repository registration state with:

```bash
gh api repos/MRiabov/robot_cleaner/actions/runners \
  --jq '.runners[] | {name,status,busy,labels:[.labels[].name]}'
```

Each listener owns a four-vCPU Studio, so Lightning general jobs use four xdist
workers; Genesis remains one sequential process. OVH ordinary jobs retain two
workers because their host also owns the Genesis service. Each Lightning
listener keeps its own persistent `uv` cache, lockfile-keyed project
environment, Genesis scene cache, and Quadrants compilation cache beneath its
Actions tool directory. A changed `uv.lock` creates a new environment instead
of destructively replacing the active edge environment in place. Lightning
jobs disable setup-uv's GitHub dependency cache and do not round-trip Genesis
or Quadrants caches through GitHub: dependencies and compiled artifacts stay at
the edge. The machine boundary and separate paths prevent concurrent cache
mutation. The manual development dispatcher and GitHub Actions listeners do
not share one cross-system capacity lock; do not intentionally submit
development renders on a Studio whose CI listener is busy. If Lightning is
offline, required jobs remain queued for a matching OVH listener.

## Development Job Dispatcher

Focused local validation and render offload share one process-safe development
job dispatcher. Run fast quality checks or a specific pytest file/node through
the local validation profile:

```bash
just development-dispatch 'just check'
just development-dispatch \
  'uv run --locked pytest -q tests/general/test_render_dispatch.py'
just development-dispatch 'just test-general'
```

The validation profile accepts the fast quality recipes, complete test/CI
recipes, and pytest commands naming at least one specific `tests/**/*.py` file
or node. In `auto` mode, focused pytest and fast checks use one of at most two
shared local slots. Complete recipes such as `test-general`, `test-genesis`, and
`ci` always use an isolated Lightning worktree, even if `local` was requested;
they never consume laptop test capacity. The remote `ci` profile skips its
redundant dependency-setup prerequisite because the isolated worker has already
synchronized `uv.lock` with `--no-install-project`. Arbitrary shell commands and
broad direct pytest directories remain rejected.

Local validation sets `PYTHONPATH` plus `UV_NO_SYNC=1`, so concurrent worktrees
use their own source without repeatedly replacing the shared environment's
editable project. Set `DEVELOPMENT_DISPATCH_MODE=remote` to offload focused
checks too; the default is `auto` with two local and three remote slots.

Both profiles write per-job JSON and append-only `structlog` lifecycle events to
the primary checkout's `artifacts/development/job-dispatch/` directory. Local
validation emits `development.validation_dispatch.*`; rendering emits
`development.render_dispatch.*`.
Historical render-only records are not migrated from the former
`artifacts/development/render-dispatch/` directory.

### Render Dispatch Experiment

The reusable render dispatcher bounds laptop rendering to one or two concurrent
workers and sends overflow to at most three independent CPU Studios. The
development fleet reuses the ordered `LIGHTNING_CI_STUDIOS` coordinates: remote
slot 0 maps to the first Studio, slot 1 to the second, and slot 2 to the third.
Each selected Studio starts and bootstraps on demand, retains its repository,
dependency environment, and Genesis caches at the edge, and remains available
for warm follow-up work until Lightning auto-sleep or an explicit stop.
The bootstrap includes `p7zip-full` because the pinned O7 bush and hedge source
is a `.7z` archive; a cold render worker can therefore materialize vegetation
without relying on a laptop-prepared cache.
It accepts only existing
`render-*` recipes; CI, qualification, deployment, and arbitrary commands are
outside this routing boundary and continue to use their owning execution
environment.

Pass the repository-relative artifact path separately so a remote result can be
retrieved and its transfer cost measured:

```bash
just render-dispatch \
  render-m8-o4-complex-glazing \
  artifacts/milestone-8/o4-complex-glazing \
  '101 tralee-multi-glazed-bungalow artifacts/milestone-8/o4-complex-glazing'
```

The default `auto` policy attempts to acquire one local process-shared slot. If
all configured local slots are occupied, it uses one of three Studio workers.
When both tiers are occupied, the waiting render rechecks both pools and
uses whichever slot becomes available first; overflow cannot pile up behind the
Studio while later local capacity sits idle. Set the last two recipe arguments
to select another policy or allow two local renders:

```bash
# Force the fleet regardless of local capacity (last argument: three remote slots).
just render-dispatch render-m8-p1-fixture \
  artifacts/milestone-8/p1-fixture '' remote 1 3

# Permit up to two local renders before overflow uses the Studio.
just render-dispatch render-m8-p1-fixture \
  artifacts/milestone-8/p1-fixture '' auto 2 3
```

The equivalent local-only mode is `local`. Configuration can also be kept in
the ignored `.env` with `RENDER_DISPATCH_MODE`,
`RENDER_DISPATCH_LOCAL_SLOTS`, `RENDER_DISPATCH_START_REMOTE`, and
`RENDER_DISPATCH_REMOTE_SLOTS`, `RENDER_DISPATCH_REMOTE_JOB_TTL_SECONDS`, and
`RENDER_DISPATCH_STOP_REMOTE_AFTER`. The dispatcher starts and bootstraps the
selected Studio by default. It leaves the Studio available for warm follow-up
work unless explicit stop-after behavior is enabled; Lightning auto-sleep
remains the cost backstop. Studio readiness, startup, bootstrap, and shutdown
use one process-level lifecycle lock per fleet member across linked local
worktrees, so separate machines can wake concurrently. Repository preparation
is likewise serialized per Studio rather than across the fleet. After a
provider start error, the dispatcher performs bounded SSH/bootstrap probes and
accepts the start only when the Studio proves ready. Stop-after is restricted
to one requested remote slot and uses the selected Studio's lifecycle lock, so
another request cannot race its restart.

Each remote request runs in a detached Git worktree at the exact local commit.
A persistent bare repository receives a Git bundle only when that commit is not
already present; the bundle excludes objects already retained by the Studio.
Uncommitted tracked and non-ignored source changes are sent separately as a
compressed overlay, including a manifest of tracked deletions. This avoids
temporary remote branches and prevents concurrent requests from changing one
shared checkout. The dispatcher refreshes source provenance immediately before
capture and verifies it again afterward; an edit during capture fails the job
closed instead of associating the render with a stale digest.

Both remote worktrees normally share one dependency environment because its
path is keyed by the `uv.lock` digest. Dependencies are synchronized with
`--no-install-project`, and each request supplies its own project source through
`PYTHONPATH`; one editable project install therefore cannot replace another
worktree's code. A different environment is created only when the lock actually
changes. Genesis and Quadrants compilation caches remain machine-local. With
one leased development job per Studio, concurrent jobs never mutate the same
cache.

Finished and abandoned request worktrees are retained briefly for diagnostics.
At the beginning of a later request, worktrees and dependency environments with
no activity for 24 hours are removed and stale Git worktree metadata is pruned.
Cleanup is activation-driven: if the Studio is asleep and receives no later
request, expired files remain until its next activation instead of a daemon
keeping billable compute awake.

Every attempt, including a failure, writes a JSON record beneath the primary
checkout's `artifacts/development/job-dispatch/` directory. The dispatcher
resolves Git's common directory, so invocations from every linked development
worktree converge on this one ignored local directory. An append-only
`invocations.jsonl` in the same directory mirrors `started` and `finished`
events through the repository's `structlog` JSON pipeline. Each event identifies
the originating worktree, selected route, Git revision, dirty-source digest,
recipe arguments, Studio CPU profile, per-stage preparation/render/artifact-pull
timings, status, total time, and retrieved artifact bytes. An absolute
`RENDER_DISPATCH_RECORD_DIR` remains an explicit override. Locks live in a
per-user temporary directory so independent Git worktrees on the same laptop
share the capacity limit, Studio lifecycle, and serialized invocation-log
writes. Render artifact targets also have path-specific locks, preventing a
local render and remote artifact extraction from writing the same destination
concurrently.

This experiment is accepted only when it saves developer time. For `N` local
slots, compare at least three warm submissions of `N + 1` representative
renders in these two conditions:

1. all renders use the `N` local slots, so one waits for local capacity;
2. the same `N` local slots run alongside the configured CPU Studio overflow
   workers, including readiness check, worktree preparation, and artifact
   download.

Keep the dispatcher only if the median offloaded render completion time or the
median queue makespan improves by at least 10%, while produced artifact
inventory remains equivalent and CI remains passing. Record cold-start time
separately. A result that merely moves compute, increases aggregate waiting, or
depends on omitting image-transfer time does not pass this gate.

### Initial CPU Result

The 2026-07-17 experiment used the real `render-m8-p1-fixture` CPU/EGL recipe,
the `robotics-experimentation-devbox` CPU Studio, and the same dirty-source
digest for paired local and remote samples. Three simultaneous renders were
submitted in each condition. The local condition had two local slots and queued
the third render locally; the dispatch condition had the same two local slots
plus one Studio overflow worker.

| Condition | Three-job makespan samples (s) | Median (s) |
| --- | --- | --- |
| Two local slots only | 29.72, 30.55, 28.60 | 29.72 |
| Two local slots plus CPU Studio overflow | 28.66, 23.41, 23.81 | 23.81 |

The stabilized median improvement was 19.9%, so bounded overflow passed the 10%
development-time gate for this representative queue. Both routes produced the
same manifest keys and values except for the renderer-dependent image hash, and
both PNGs were 960 by 720. Retrieved remote artifacts were approximately 24 KB;
artifact download took 1.61–1.65 seconds.

The boundary matters. One idle local render took 14.70 seconds, while stabilized
warm remote renders took 23.61–24.78 seconds end to end. Therefore an available
local slot remains preferred. The first unoptimized remote attempt took 213.33
seconds, including 93.30 seconds to upload all 47 MB of Git-visible source. The
runner now seeds a persistent bare repository once, reuses retained Git objects,
and sends only a compressed dirty overlay when the requested commit is already
present. The cold result remains evidence that short one-off renders should not
wake a Studio solely to move compute.

### Two-Worktree CPU Result

The same date's follow-up measured the isolated two-slot implementation after
both slot-specific Genesis/Quadrants caches and the shared lock-digest dependency
environment were warm. Each sample submitted two real `render-m8-p1-fixture`
requests with source digest
`48f70e2971e0f682d0fb4f83120843e2c61309f2bd49d3dcec770f4c4003cf61`.
The sequential baseline let both jobs use remote slot 0; the concurrent condition
started both together so slots 0 and 1 rendered in separate Git worktrees.

| Condition | Two-job makespan samples (s) | Median (s) |
| --- | --- | --- |
| One remote slot used sequentially | 60.255, 60.434, 60.559 | 60.434 |
| Two isolated remote slots concurrently | 36.223, 36.475, 36.730 | 36.475 |

Concurrent execution improved median two-job makespan by 39.6%, including the
serialized repository-preparation section, dependency verification, rendering,
artifact download, and finish marker. It therefore passes the 10% developer-time
gate. Across the 12 sequential and concurrent benchmark outputs, normalized
manifest contents matched, logs were non-empty, and every PNG was 960 by 720.

The initial object-store seed took 91.53 seconds, and the first dependency and
compiler-cache preparation was also materially slower than a warm request. These
remain one-time transition costs rather than evidence for waking a cold Studio
for a single short render. With the normal unchanged `uv.lock`, later worktrees
verify and reuse the same environment instead of reinstalling it.

Stop the Studio explicitly when the development session is complete:

```bash
just lightning-studio-stop
```

## Reproducibility And Acceptance Boundary

The remote development invocation uses the locked Python 3.12 project
environment and the same CPU/EGL variables and dedicated Genesis/Quadrants
cache layout as the canonical CI boundary. Its source sync may nevertheless
contain uncommitted developer changes, and Lightning's operating-system, CPU,
Mesa/EGL, and kernel revisions are not currently pinned by this repository.
GitHub Actions jobs are different: Actions checks out the requested commit and
Lightning is accepted for the static-quality and simulator-neutral general
tiers only. It is not accepted for Genesis, rendering, or qualification.

Therefore:

- Studio output is development evidence unless its source revision, dirty
  state, provider image, machine, renderer/backend, dependency lock, seeds, and
  artifact hashes are recorded by an owning milestone command.
- Do not mix pixel hashes or performance measurements from materially different
  renderer/driver profiles.
- Reproduce acceptance-critical output on the milestone's documented canonical
  runner until a separately measured Lightning execution profile is accepted.
- A GPU switch is a separate execution profile. The current Genesis adapter and
  ordinary CI baseline remain CPU-only.

The Studio's ignored caches and artifact directories persist across source
syncs. Bound or clear derived caches deliberately when measurements require a
cold run; do not treat an unrecorded warm cache as cold-start evidence.

## Failure Recovery

- `Permission denied (publickey)`: ensure the Studio is running, regenerate the
  **Connect via SSH** setup command, and confirm `LIGHTNING_STUDIO_SSH` uses the
  exact displayed target.
- Lightning CLI authentication failure: rerun `uv run lightning login`; never
  put the resulting API key in a tracked file.
- Missing ignored asset: upload its narrow `data/...` owner path with
  `lightning-studio-push` and rerun the recipe.
- EGL or Genesis bootstrap failure: run `just lightning-studio-bootstrap` after
  correcting Studio availability; the bootstrap marker is written only after
  all prerequisite commands succeed.
- Missing download: pass the repository-relative path as it exists inside the
  remote project; the pull command fails rather than returning an empty tree.
- Offline `lightning-ci-*` listener: start the Studio and inspect
  `~/.robot-cleaner-github-actions/*/logs/listener.log`; the managed on-start
  hook should relaunch configured listeners without a new registration token.
- A registration removed in GitHub cannot be repaired by the retained local
  credentials. Remove only that runner directory, request a fresh short-lived
  token, and rerun `lightning-ci-provision`.
