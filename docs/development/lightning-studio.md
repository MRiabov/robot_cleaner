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

If a recipe needs intentionally ignored M8 assets, upload only the required
path explicitly:

```bash
just lightning-studio-push data/m8-runtime-assets/prepared
```

The explicit upload rejects `.env`, `.git`, `.venv`, private-key extensions,
logs, and artifact trees. It is not a general secret-transfer mechanism.

Retrieve only the required repository-relative output:

```bash
just lightning-studio-pull artifacts/milestone-8/o4-complex-glazing
```

Stop the Studio explicitly when the development session is complete:

```bash
just lightning-studio-stop
```

## Reproducibility And Acceptance Boundary

The remote invocation uses the locked Python 3.12 project environment and the
same CPU/EGL variables and dedicated Genesis/Quadrants cache layout as the
canonical CI boundary. The source sync may nevertheless contain uncommitted
developer changes, and Lightning's operating-system, CPU, Mesa/EGL, and kernel
revisions are not currently pinned by this repository.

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
