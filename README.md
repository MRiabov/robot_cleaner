# Robot Cleaner

A four-wheeled robot cleans house windows with a mast-mounted brush. This
repository is the software: the model-backed policy that decides and executes a
job, the runtime and safety that bound it, the simulated house, and the
policy qualification that measures the result.

The work is P0, software only. No physical robot, firmware, or production
deployment is part of it, and a simulated rate is not a claim about physical
operation.

## Start here

- [Docs router](docs/README.md): every canonical document and the reading order.
- [Development principles](docs/development-principles.md): how a change is
  specified, reviewed, and verified.
- [Development context](docs/development-context.md#where-the-work-stands): what
  is proven, what is assumed, and what blocks the next step.
- [The build order](docs/development-plan.md#the-build-order): what is built
  next and what closes each step.
- [Product requirements](docs/prd.md): what the product must do.
- [AGENTS.md](AGENTS.md): the rules for implementing assistants.

## Status

The runtime, the safety layer, the reference planner, and the scene generator
exist. The robot's simulated motion is the open blocker: the articulated robot
is a placeholder, the MuJoCo backend is not started, and no scene batch is
accepted. The model-backed policy is not started. The detail behind each is in
[development context](docs/development-context.md#where-the-work-stands).

## Setup

Requirements: Git, Python 3.12 or later, and
[`uv`](https://docs.astral.sh/uv/).

Synchronize the locked development dependencies:

```bash
uv sync --locked --all-groups --extra sim --extra render
```

The `sim` and `render` extras carry the simulator backend, the renderer, and the
Blender worker. A base-only `uv sync --locked` omits those and the `ml` stack;
add `--extra sim`, `--extra render`, or `--extra ml` when an invocation needs
one.

The `pre-commit` hook runs the docs and code quality checks on the staged files
of every commit and refuses the commit on a failure; a fresh checkout installs
it once with `uv run --locked pre-commit install`. The whole-tree form, for
files that changed outside a commit:

```bash
uv run --locked pre-commit run --all-files
```

CI runs the same checks on hosted `ubuntu-latest` runners, plus the test tiers
the changed paths reach; see `.github/workflows/ci.yml`. What each check
proves is in
[docs and code quality checks](docs/general-architecture/verification/docs-and-code-quality-checks.md).

## Demos

Fixed-seed demos, not acceptance for the build order. Each keeps its seed, and
writes its runtime events and a summary under `logs/` unless told otherwise.

```bash
robot-cleaner demo --seed 0                  # bounded drive through the runtime
robot-cleaner stability-demo --mast-case mast_5kg --wind-force-n 20
robot-cleaner single-pane-demo --seed 17     # pane-coverage plan
robot-cleaner job-demo                       # multi-window job
robot-cleaner site-navigation-demo --seed 23 # two-window route
robot-cleaner residential-environment-demo --seed 202 \
  --profile rear-family-clutter --output-dir /tmp/p0-residential-scene
```

The scene demo writes a prototype manifest and overview, and neither is an
accepted scene; [the scene tracker](docs/simulation/scene/README.md) says what
is accepted. `evaluate-procedural-environments` reports the scene result as
incomplete and exits `20` rather than manufacturing a pass.

## Tests

```bash
uv run --locked --extra render pytest tests/general -n auto -q --timeout=30
uv run --locked --extra render pytest tests/environment_generation -n 4 -q --timeout=30
```

The first tier is simulator-neutral; the second builds and validates complete
generated scenes. CI runs the tier a change reaches on hosted `ubuntu-latest`
runners, and the MuJoCo tier when the change touches the backend
(`.github/workflows/ci.yml`).

## Assets

Large prepared assets live in the private, hash-locked R2 store
([guide](docs/infrastructure/assets.md)). Fetching is explicit; setup, tests,
and the runtime never download.

## Worktrees

```bash
scripts/create_worktree.sh feature/example-change
```

It fetches `origin` and branches from `origin/main` by default. Pass a second
argument only for a documented dependent branch.

## Decisions

Consequential choices are numbered entries in the `ADR.md` of the area that owns
them ([format](docs/docs-conventions.md#decisions)). A change is defined by its
owning documents and acceptance scenario, not by a new process file
([how a change is delivered](docs/development-principles.md#how-a-change-is-delivered)).
