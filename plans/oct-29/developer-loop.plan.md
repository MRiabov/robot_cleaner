# Developer loop plan

Status (2026-10-29): nothing written yet. CI cannot run - zero self-hosted
runners are registered, 10 of 16 job definitions require a label that does not
exist, and the last 40 runs contain zero successes. `ubuntu-latest` appears
nowhere in `.github/workflows/`. The local environment resolves 144 packages for
a lint run.

Context and decisions:
- [CI and CD](../../docs/general-architecture/ci-cd.md) - to be written by PR 3.
- [Decision 0018](../../docs/pipeline/ADR.md) - MuJoCo replaces Genesis; the CI
  topology exists to pay for Genesis and is deleted with it.

## PR 1 - Delete Genesis from CI and the test tree

Goal: the Genesis job is gone, its tests are gone, and what remains is a gate
that actually runs.

In scope:
- Delete `tests/genesis/` (9,883 lines) and `tests/rendering/` (287 lines).
- Delete the Genesis CI job, the rendering job, the Genesis cache
  (`manage_genesis_cache.py`), and `check_genesis_lifecycle.py`, which currently
  runs as the first step of the `plan` job and gates the lifecycle AST rules.
- Delete the recipes that now point at nothing: `test-genesis`,
  `test-genesis-qualification`, `test-rendering`, `ci-genesis*`,
  `salad-ci-genesis*`, `salad-ci-robotics*`, `ci-rendering`, and the genesis
  paths in the `general_test_paths` / `environment_generation_test_paths`
  variables.
- Strip the Genesis fixtures and atlas teardown out of `tests/conftest.py`, and
  drop the `genesis` and `genesis_qualification` markers.
- Replace the dead workflows with one `.github/workflows/ci.yml` on
  `ubuntu-latest` running `uv sync --locked`, lint, file size, the general tier,
  and the environment-generation tier.
- Disable the schedules for the Salad reconciler, main-health watchdog,
  main-health, and qualification evidence.

Out of scope:
- Deleting the Salad and Lightning scripts, and the `deploy/` images. That is
  PR 3, once the hosted gate has proven itself.
- Deleting Genesis production code. That is the MuJoCo migration's final PR; this
  one only removes the test tree that cannot pass.
- Any MuJoCo work.

Note - before deleting the tests, keep what they assert. A one-off script that
prints each test module, test name, and the behaviour it checks, into
`docs/pipeline/testing/03-robot.md`, turns the MuJoCo re-proof into a checklist
instead of archaeology. It is a ten-minute mechanical extraction and it is the
only copy of those mechanism claims.

Acceptance:
- `.github/workflows/` contains one file.
- A trivial PR gets a completed verdict in under 15 minutes.
- The general and environment-generation tiers pass unchanged.
- `rg -i genesis tests .github Justfile` returns nothing.

## PR 2 - One command surface, layered dependencies

Goal: `robot-cleaner` is the only entry point, and a base install is small.

In scope:
- Consolidate the three command surfaces onto the one that already exists:
  `robot-cleaner` (Typer, 34 commands, already a console script). Add the dev
  verbs `check` (format + lint + file size), `test` (the simulator-neutral
  tier), `test-env` (environment generation), and `docs`.
- Delete the `Justfile`, or reduce it to a five-line shim that delegates to
  `robot-cleaner` for one release.
- Fold the standalone `scripts/*.py` entry points that a recipe calls directly
  into `robot-cleaner` commands, so they are importable and testable instead of
  invoked as programs.
- Split `[project.dependencies]` into a base set plus `sim` and `ml` extras.
  `torch` is imported by zero `src/` files and one test; it is transitive from
  `genesis-world` and leaves the base set now.

Out of scope:
- Removing `genesis-world` from the lock; that happens in the MuJoCo migration.
- Deleting the milestone-named commands (`genesis-demo`, `render-m8-*`). They go
  with the Genesis deletion and the docs cutover, not here.

Acceptance:
- `robot-cleaner --help` lists every command a developer or CI needs; there is
  no fourth entry point and no `run` script.
- CI invokes `robot-cleaner` and nothing else.
- A cold base install is under a minute and does not fetch `torch`,
  `usd-core`, `openimageio`, or `genesis-world`.
- The `just ci*` and `salad-ci-*` recipe families no longer exist.

## PR 3 - Delete the CI apparatus

Goal: one workflow remains, and the compute platform is gone.

In scope:
- Delete `.github/workflows/{salad-manual,salad-reconcile,main-health,main-health-watchdog,qualification-evidence}.yml`.
- Delete `scripts/development/compute/`, `lightning_studio.py`,
  `lightning_worktrees.py`, `development_dispatch.py`, `render_dispatch.py`.
- Delete `deploy/ci-salad-runner/` and `deploy/developer-compute-salad/`.
- Delete the empty sharded-test machinery: `ci_shard.py`, `test_planner.py`,
  and `config/developer-compute/test-durations-v1.json`, whose
  `durations_seconds` is `{}`.
- Rewrite `AGENTS.md` pre-commit instructions to point at `robot-cleaner`.

Out of scope:
- The R2 asset store, which serves a real purpose and is not part of the pool.

Acceptance:
- `rg -i 'salad|lightning' .github scripts deploy` returns nothing but
  historical ADR text.
- `.github/workflows/` contains one file.
- The repository still passes `robot-cleaner check` and `robot-cleaner test`.

## Order and handoff

PR 1 → PR 2 → PR 3, in that order and no other. PR 1 must land before any other
work in this repository is validated, because nothing else can be verified until
a gate exists. Do not repair the Salad pool to unblock PR 1: the pool cannot
bootstrap itself, since the reconciler that creates runners runs on the runner
label it creates.
