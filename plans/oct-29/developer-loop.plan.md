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

## PR 1 - A gate that runs

Goal: every PR gets a real pass/fail in under 15 minutes on a GitHub-hosted
runner.

In scope:
- A new `.github/workflows/ci.yml` on `ubuntu-latest`: `uv sync --locked`,
  lint, file size, the general tier, the environment-generation tier.
- Disable the schedules for the Salad reconciler, main-health watchdog,
  main-health, and qualification evidence.
- Move the Genesis and rendering lanes behind `workflow_dispatch` so they stop
  sitting in `queued`.
- Keep the existing quality commands; do not invent new ones yet.

Out of scope:
- Deleting the Salad scripts. That is PR 3, after the hosted gate is proven.
- Any MuJoCo work.

Acceptance:
- A trivial PR shows a completed run with a verdict in under 15 minutes.
- The general and environment-generation tiers pass unchanged.

## PR 2 - One command surface, layered dependencies

Goal: `./run test`, `./run lint`, `./run scene` are the only entry points, and a
base install is small.

In scope:
- One `scripts/run` entrypoint with subcommands; keep a five-line `Justfile`
  shim for one release so CI and muscle memory survive the cut.
- Split `[project.dependencies]` into a base set plus `sim` and `ml` extras.
  `torch` is imported by zero `src/` files and one test; it is transitive from
  `genesis-world` and leaves the base set now.
- Collapse the `just ci*` and `salad-ci-*` recipe pairs into one set.

Out of scope:
- Removing `genesis-world` from the lock; that happens in the MuJoCo migration.

Acceptance:
- A cold base install is under a minute and does not fetch `torch`,
  `usd-core`, `openimageio`, or `genesis-world`.
- CI invokes `./run` and nothing else.
- The two recipe families no longer exist.

## PR 3 - Delete the CI apparatus

Goal: two workflows remain, and the compute platform is gone.

In scope:
- Delete `.github/workflows/{salad-manual,salad-reconcile,main-health,main-health-watchdog,qualification-evidence}.yml`.
- Delete `scripts/development/compute/`, `lightning_studio.py`,
  `lightning_worktrees.py`, `development_dispatch.py`, `render_dispatch.py`.
- Delete `deploy/ci-salad-runner/` and `deploy/developer-compute-salad/`.
- Delete the empty sharded-test machinery: `ci_shard.py`, `test_planner.py`,
  and `config/developer-compute/test-durations-v1.json`, whose
  `durations_seconds` is `{}`.
- Rewrite `AGENTS.md` pre-commit instructions to point at `./run`.

Out of scope:
- The R2 asset store, which serves a real purpose and is not part of the pool.

Acceptance:
- `rg -i 'salad|lightning' .github scripts deploy` returns nothing but
  historical ADR text.
- `.github/workflows/` contains two files.
- The repository still passes `./run check` and `./run test`.

## Order and handoff

PR 1 → PR 2 → PR 3, in that order and no other. PR 1 must land before any other
work in this repository is validated, because nothing else can be verified until
a gate exists. Do not repair the Salad pool to unblock PR 1: the pool cannot
bootstrap itself, since the reconciler that creates runners runs on the runner
label it creates.
