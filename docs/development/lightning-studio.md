# Manual Lightning Studio Fallback

Lightning is retained temporarily as a manually operated development fallback.
The [OVH/Hetzner developer-compute platform](../software/developer-compute.md)
owns normal development jobs, renders, and CI. Lightning is intentionally not
a dispatcher backend and does not host GitHub Actions listeners.

Lightning results are development evidence only and do not count toward the
Hetzner pilot, canary, ordinary CI, Genesis qualification, or policy
qualification.

## Configure One Studio

Install the locked development environment and authenticate once:

```bash
just setup
uv run lightning login
```

Use **Connect via SSH** in the Studio UI once, then export its non-secret
coordinates locally or place them in the primary checkout's ignored `.env`:

```bash
export LIGHTNING_STUDIO_NAME=robot-cleaner
export LIGHTNING_STUDIO_TEAMSPACE=<owner>/<teamspace>
export LIGHTNING_STUDIO_SSH=<studio-id>@ssh.lightning.ai
export LIGHTNING_STUDIO_MACHINE=CPU
```

Optional `LIGHTNING_USER_ID` and `LIGHTNING_API_KEY` values are passed only to
the lifecycle child process. Never commit them or copy the SSH private key,
setup URL, or provider credentials into a worktree.

The persistent project defaults to
`/teamspace/studios/this_studio/robot_cleaner`; override it only with
`LIGHTNING_STUDIO_REPO_DIR` in ignored local configuration.

## Run The Fallback Explicitly

Start and bootstrap the configured CPU Studio:

```bash
just lightning-studio-up
```

Run an existing Just recipe against the current Git-visible worktree:

```bash
just lightning-studio-run render-m8-o4-complex-glazing \
  '101 tralee-multi-glazed-bungalow artifacts/milestone-8/o4-complex-glazing'
```

The runner synchronizes tracked and non-ignored files while excluding `.env`,
Git state, virtual environments, logs, caches, and artifacts. It preserves the
Studio's dependency and Genesis/Quadrants caches between invocations. An
ignored data path must be uploaded explicitly:

```bash
just lightning-studio-push data/m8-runtime-assets/prepared
```

Prefer a reviewed R2 asset lock and `just asset-store-fetch` when one exists.
The narrowed `.env.r2` sync contains only the endpoint and S3 object
credentials; Cloudflare account-management credentials are excluded.

Retrieve only the required repository-relative output:

```bash
just lightning-studio-pull artifacts/milestone-8/o4-complex-glazing
```

Stop the Studio when the fallback session ends:

```bash
just lightning-studio-stop
```

Do not use this route merely because shared capacity is queued. Diagnose the
OVH controller or worker pool first.

## Security And Evidence Boundary

- Source sync rejects credential-shaped paths and does not include ignored
  files.
- Explicit upload rejects `.env`, `.git`, `.venv`, private-key files, logs, and
  artifact roots.
- R2 credentials travel over SSH standard input and are stored mode `0600`.
- Provider image, renderer, Mesa/EGL, and kernel revisions are not pinned by
  this repository; do not compare their pixel hashes or performance with the
  canonical pool without recording that execution profile.
- A GPU Studio is a separate execution profile and is not authorized by this
  fallback.

## Failure Recovery

- `Permission denied (publickey)`: start the Studio, repeat **Connect via
  SSH**, and copy the exact displayed SSH target into ignored configuration.
- Lightning CLI authentication failure: rerun `uv run lightning login`.
- Missing ignored asset: upload only its narrow owning path or fetch its R2
  lock.
- EGL or Genesis bootstrap failure: run `just lightning-studio-bootstrap` after
  restoring provider availability.
- Missing download: verify the repository-relative remote path; pull fails
  rather than returning an empty tree.

The historical Lightning CI experiment is archived in
[its superseded task](tasks/ci-lightning-overflow-runners.md).
