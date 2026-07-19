# Optional Lightning Studio Development Fallback

Lightning is a manual fallback for an operator who needs an existing persistent
Studio. It is not part of ordinary CI, authoritative main health, automatic
development routing, or Salad capacity management. The canonical execution
policy is the [developer-compute architecture](../software/developer-compute.md).

## Configuration

Install the locked development environment, authenticate the Lightning CLI,
and keep the Studio coordinates in the ignored local `.env`:

```bash
LIGHTNING_STUDIO_NAME='<studio-name>'
LIGHTNING_STUDIO_TEAMSPACE='<owner>/<teamspace>'
LIGHTNING_STUDIO_SSH='<studio-id>@ssh.lightning.ai'
LIGHTNING_STUDIO_MACHINE='CPU'
```

The optional `LIGHTNING_USER_ID` and `LIGHTNING_API_KEY` values are consumed
only by the provider lifecycle CLI. Never commit the dotenv file, SSH material,
API key, setup URL, or copied provider configuration.

## Explicit Operator Commands

```bash
just lightning-studio-up
just lightning-studio-bootstrap
just lightning-studio-sync
just lightning-studio-run <recipe> '<arguments>'
just lightning-studio-pull <repository-relative-artifact-path>
just lightning-studio-stop
```

Source synchronization includes tracked and non-ignored regular files while
rejecting credentials, `.env` files, caches, artifacts, dependency trees, and
runtime state. An explicitly ignored asset may be copied only with
`just lightning-studio-push <path>` after the same safety checks.

The Studio retains its dependency and compilation caches for warm follow-up
commands. A remote request runs in an isolated worktree and uses the exact
captured source identity. Returned artifacts remain development evidence; they
do not become qualification evidence merely because they ran remotely.

## Deliberate Non-Integration

- Do not register a GitHub Actions listener in Lightning.
- Do not give Lightning a repository token, Salad API key, GHCR credential, or
  durable developer-compute R2 credential.
- Do not configure `development-dispatch` or `render-dispatch` to select
  Lightning automatically. Their only remote provider is Salad.
- Do not use Lightning results as a substitute for the authoritative Salad CI
  or the frozen qualification suite.

The former Lightning GitHub-runner fleet and automatic overflow dispatcher were
retired by [ADR 0013](../decisions/0013-experimental-salad-developer-compute.md).
The remaining commands are isolated compatibility tools and can be removed
once the Salad pilot has completed its post-cutover observation period.

## Faults

- Authentication failure: rerun `uv run lightning login`; never print the API
  key or place it in argv.
- SSH unavailable after a provider start: inspect the Studio state and retry
  the explicit bootstrap. Do not redirect CI to Lightning.
- Source rejection: remove the unsafe path; do not bypass the source filter.
- Artifact retrieval failure: keep the Studio running until the explicit pull
  is retried or the output is declared disposable.

