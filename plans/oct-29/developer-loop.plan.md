# Developer loop plan

Execution order across the plans is in [the build order](../../docs/development-plan.md#the-build-order).

Status (2026-10-31): PR 1 and PR 3 are partly in the tree. There is one
workflow on `ubuntu-latest`, `tests/genesis/` and `tests/rendering/` are gone,
the pre-commit hook runs `tests/general`, and `ci_plan.py` is gone. Left over:
the `sim` extra and the dead runner label in `.github/actionlint.yaml`, both of
which wait for MuJoCo step 6 because Genesis is still the runnable reference.

PR 2 is delivered on the code and documentation side: the `Justfile` is
deleted, `AGENTS.md`, `README.md`, and the canonical documents name
`uv run --locked pre-commit run --all-files` or the underlying script instead of
a recipe, and `scripts/assets/asset_store.py` finds the repository root by
`pyproject.toml` and `uv.lock` rather than by the `Justfile`. The scripts
re-judgement in `plans/oct-29/scripts-inventory.md` is still open: deleting the
`Justfile` removed the recipe invocation that had kept twenty-one files alive.

At the start (2026-10-29): CI could not run - zero self-hosted runners were
registered, 10 of 16 job definitions required a label that did not exist, and
the last 40 runs contained zero successes. `ubuntu-latest` appeared nowhere in
`.github/workflows/`. The local environment resolved 144 packages for a lint
run.

Context and decisions:
- [CI and CD](../../docs/general-architecture/ci-cd.md) - to be written by PR 3.
- [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) - MuJoCo replaces Genesis; the CI
  topology exists to pay for Genesis and is deleted with it.

## PR 1 - Delete Genesis from CI and the test tree

Goal: the Genesis job is gone, its tests are gone, and what remains is a gate
that actually runs.

In scope:
- Delete `tests/genesis/` (9,883 lines) and `tests/rendering/` (287 lines).
- Delete the Genesis CI job, the rendering job, the Genesis cache
  (`manage_genesis_cache.py`), and `check_genesis_lifecycle.py`, which currently
  runs as the first step of the `plan` job and gates the lifecycle AST rules.
- Delete the tests for those two scripts:
  `tests/general/tooling/test_manage_genesis_cache.py` and
  `tests/general/simulation/test_check_genesis_lifecycle.py`. PR 3 does not own
  them, and a test for a deleted script leaves the tree red.
- Delete the recipes that now point at nothing: `test-genesis`,
  `test-genesis-qualification`, `test-rendering`, `ci-genesis*`,
  `salad-ci-genesis*`, `salad-ci-robotics*`, `ci-rendering`, and the genesis
  paths in the `general_test_paths` / `environment_generation_test_paths`
  variables.
- Strip the Genesis fixtures and atlas teardown out of `tests/conftest.py`, and
  drop the `genesis` and `genesis_qualification` markers.
- Rewrite the existing `.github/workflows/ci.yml` into one workflow on
  `ubuntu-latest` running `uv sync --locked`, lint, file size, the general tier,
  and the environment-generation tier. It replaces the self-hosted control,
  image, prepare, activate, and shard jobs in place.
- Do not carry over the `plan` job or a path-routing script. RunAudit needs one
  because it is a monorepo whose services can be built independently; this is
  one Python package, so the only split is general and environment-generation,
  and both are fixed jobs. Where the environment tier should skip a docs-only
  change, use the workflow's `paths` filter. `ci_plan.py` is deleted in PR 3 and
  is not replaced.
- Point the pre-commit `pytest` hook at the general tier
  (`pytest tests/general`) instead of bare `pytest`. That is what makes every
  gate in this plan - `docs-check` included - run at pre-commit as well as in
  CI, through one test suite rather than a second entry point.
- Disable the schedules for the Salad reconciler, main-health watchdog,
  main-health, and qualification evidence.
- Drop all four Genesis markers from `pyproject.toml` (`genesis`,
  `genesis_qualification`, `genesis_case`, `genesis_robot_mode`). The `ANN401`
  exclusion and the wheel data entry for `simulation/genesis/assets/*.urdf` stay
  until the Genesis code is deleted: that code is still imported and packaged in
  this PR.
- Rewrite `tests/README.md`, the root `README.md` sections that describe the
  deleted tiers and Genesis quickstarts, and the `just check` line in
  `.github/pull_request_template.md`. None of these are in any other PR, and
  each one names a tier or a command that this PR removes.

Out of scope:
- Deleting the Salad and Lightning scripts, and the `deploy/` images. That is
  PR 3, once the hosted gate has proven itself.
- Deleting Genesis production code. That is the MuJoCo migration's final PR; this
  one only removes the test tree that cannot pass.
- Any MuJoCo work.

Note - before deleting the tests, keep what they assert. A one-off script that
prints each test module, test name, and the behaviour it checks, into
`docs/mechanism-test-inventory.md`, turns the MuJoCo re-proof into a checklist
instead of archaeology. It is a ten-minute mechanical extraction and it is the
only copy of those mechanism claims. It cannot go into
`simulation/hardware-definition/testing/` yet: that directory is created by
code restructure PR 9, long after this PR. Docs cutover PR 4 re-homes it.

Resolved in PR 1's gate-fix commit:
`scripts/rendering/blender_worker.py` was 1,229 lines against the 1,199 limit, so
`check_python_file_size.py --all-tracked` already exited 1 on `main`. Its digest
helpers moved to `scripts/rendering/blender_worker_digests.py` (1,149 + 100
lines), with no exclusion. Ruff now excludes `docs/`, because it formats Python
fences inside Markdown and flagged an unrelated plan document. PR 1 also deletes
two tests that asserted the old CI shape: `test_ci_pytest_configuration.py` and
`test_salad_workflows.py`.

Acceptance:
- Only `.github/workflows/ci.yml` triggers on `pull_request` and `push`. The
  remaining workflow files still exist with their schedules disabled and are
  deleted in PR 3.
- A trivial PR gets a completed verdict in under 15 minutes on the first real
  pull request. `config/developer-compute/test-durations-v1.json` is empty, so
  this is a target until a run records the number; if it is missed, the target
  is replaced by the measurement, not by a longer timeout.
- The general and environment-generation tiers pass unchanged.
- No test imports or invokes Genesis, and no workflow or recipe does. Revision
  labels such as `genesis-1.2.2-cpu` and `m8-o1-genesis-terrain-v10` may stay
  where they are scene-truth identifiers; rewriting them changes corpus
  identity, which is not this PR's job.

## PR 2 - Scripts instead of a task runner, and layered dependencies

Goal: a base install is small, and every action is a script you run directly.

In scope:
- Delete the `Justfile`. No task runner, no dispatcher, no wrapper CLI for dev
  or CI verbs.
- Every operation a developer or CI needs is a file under `scripts/`, invoked as
  `uv run python scripts/<area>/<name>.py`. Add whatever is missing there - a
  format/lint/file-size check and the two test invocations - rather than
  inventing a tool.
- Shared logic lives in `src/` and is imported by the script. A script is an
  entry point, not a place to put behaviour.
- Rewrite the PR 1 workflow to call those scripts. It is the one file that
  necessarily changes twice, and that is why the two PRs are separate: PR 1
  proves a hosted gate runs, PR 2 decides what it runs.
- A script earns its place only by one of three claims: it **reproduces a named
  acceptance result or evidence artifact**, it **is a gate** (lint, file size,
  docs), or it **is an operational tool that an owning document explains**. A
  one-off that produced a picture once, or that nothing invokes and nothing
  documents, is deleted. Git keeps it.
- Scripts that exist to prove a stage behaves are separated into
  `scripts/verification/<epic>/.../<stage>/`, the stage document's own path
  with its stem as the directory, beside the stage's `testing/<stage>.md`
  mirror. That directory is the canonical
  verification of that stage: the stage document names its scripts, and
  `docs-check` fails on drift in either direction. A verification script that
  belongs to no stage is either a gate, an evidence run, or dead.
- The first population is the M8 building-modelling and scene-review entry
  points, which today are `render-m8-o2-house-structural`, `index-m8-o2-*`,
  `render-m8-o1-*` on the Typer app. They move to
  `scripts/verification/01-environment-source/`: the review content (what to
  look at, the camera portfolios, the defect criteria) survives, the Genesis
  renderer plumbing does not.
- Do not invent further buckets now. Verification is separated because it binds
  to a stage document; the rest stay in their area directory until one of them
  earns a second justification.
- The inventory is `plans/oct-29/scripts-inventory.md`: 79 files, 18,107 lines.
  The earlier "delete now" list in this plan was wrong. The ten named files total
  1,310 lines, not 1,389, and five are invoked: `run_final_scene_qualification.py`
  by a recipe, the four `prepare_*.py` by four recipes, and `render_dispatch.py`
  by recipes and tests. `validate_dqa_render_acceptance.py` is imported by a live
  general-tier test, so it cannot be deleted without deleting that test.
- Only two files are deletable before the Justfile dies:
  `scripts/assets/export_blender_glb.py` (202) and
  `scripts/development/benchmark_scene_content_cull.py` (181).
- The Justfile is the unlock, not the rule. Thirty-five scripts are invoked by a
  recipe; twenty-one of those are kept by nothing else. Deleting the Justfile
  turns them dead, which is why the scripts cleanup and the Justfile deletion are
  one PR, not two.
- `validate_dqa_render_acceptance.py` is deleted with its test
  `tests/general/simulation/test_validate_dqa_render_acceptance.py`. A live test
  import is an invocation.
- Everything else is judged by the same three claims, one file at a time, in
  this PR. The acceptance is the inventory, not a line count: every file either
  passes a claim and names the document that justifies it, or is deleted.
- Produce the inventory before deleting: every file in `scripts/`, its lines,
  its claim (reproduction, gate, documented operation), the document that names
  it, and its fate. This is the same rule PR 6 of the restructure applies to
  code. There is deliberately no directory-size target: a line budget would
  reward deleting a working gate to hit a number, which is the opposite of the
  rule.
- Split `[project.dependencies]` into `base` plus `sim`, `ml`, and `render`
  extras. The current environment is 3.7 GB and 324 site-packages directories;
  the base target is roughly 250 MB, because scipy (87 MB), numpy (34 MB), and
  the typed/CLI stack are the only heavy base packages.
- `torch` (711 MB), `huggingface-hub`, and `seaborn` have **zero** imports in
  `src/`, `tests/`, and `scripts/`; `torch` is also not required by
  `genesis-world`. They are direct dependencies today and leave the base
  immediately. `torch` and `huggingface-hub` go to `ml`.
- `genesis-world[usd]` is a `sim` extra, not base. Drop the `[usd]` extra and
  make `usd-core`/`pxr` and `openimageio` a `render` extra, where the Blender
  worker is their only consumer. `openimageio` is imported as `OpenImageIO`,
  which a package-name grep misses.
- The Typer app imports Genesis today. Until those commands leave with Genesis,
  the base cannot import `robot_cleaner.orchestration.cli.main`; either the CLI
  tests install `sim`, or the Genesis command imports become lazy. That is a
  known base/CLI boundary, not a reason to keep Genesis in base.
- Delivered 2026-10-29, with the following corrections from measurement:
  - `rtree` and `pymeshlab` were Genesis transitives used by the OpenUSD
    decimator (`trimesh.proximity` and the MeshLab fallback), so they join
    `render` explicitly. `usd-core` and `openimageio` also stay in `render`.
  - `pygltflib` was only a test import and `matplotlib` only a development
    layout-study import; both join the `dev` group rather than an extra.
  - `genesis.vis.keybindings` was the single module-scope Genesis import, in
    `viewer_controls`. It is now resolved inside registration, so the general
    and environment-generation tiers run with `--extra render` and never
    install `sim`. `pre-commit` and `ci.yml` use that same selection.
  - The base install resolves 21 packages; it contains no torch, Genesis,
    OpenUSD, `pymeshlab`, `rtree`, or `openimageio`.

Out of scope:
- Removing `genesis-world` from the lock; that happens in the MuJoCo migration.
- The `robot-cleaner` Typer app. Its milestone-named commands leave with Genesis
  and the docs cutover; nothing in this PR adds a command to it.

Acceptance:
- `Justfile` does not exist, and no workflow, script, or document invokes
  `just <recipe>`. Do not check this with `rg 'just '`: it matches the English
  adverb in prose and proves nothing.
- Every command CI runs is `uv run python scripts/...`.
- Running any action needs no tool beyond `uv run`.
- Every remaining script is named in an owning document, and `docs-check` fails
  a script that is not. No script in `scripts/` is unreferenced.
- Every `scripts/verification/<epic>/.../<stage>/` script appears in
  the stage's `testing/<stage>.md` mirror, and every script that document names
  exists. Both directions fail the check.
- Most of the bucket is empty on merge, because almost all current verification
  is Genesis-bound. It is populated by the MuJoCo re-proof, and that is the
  point: the directory states honestly what has been verified and what has not.
- A cold base install does not fetch `torch`, `genesis-world`, `usd-core`, or
  `openimageio`. The last two are fetched by the `render` extra. The package set
  is the acceptance; wall-clock time is recorded on the first run rather than
  asserted here.

## PR 3 - Delete the CI apparatus

Goal: one workflow remains, and the compute platform is gone.

In scope:
- Delete `.github/workflows/{salad-manual,salad-reconcile,main-health,main-health-watchdog,qualification-evidence}.yml`.
- Delete `scripts/development/compute/`, `lightning_studio.py`,
  `lightning_worktrees.py`, `development_dispatch.py`, `render_dispatch.py`.
- Delete `deploy/ci-salad-runner/` and `deploy/developer-compute-salad/`.
- Delete the R2 transport that only exists to serve this pool:
  `scripts/development/compute/object_store.py` ("immutable R2 storage for
  source overlays and CI artifacts"), the overlay archive in `salad_source.py`,
  the presigned overlay/artifact URLs in `github_dispatch.py` and
  `salad_dispatch.py`, and the `overlay_*` / `artifact_*` inputs in
  `salad-manual.yml`. Hosted runners replace all of it with
  `actions/upload-artifact` and `actions/cache`, which need no bucket and no
  credentials. The development *asset* store is separate and is kept by
  [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store).
- Delete the empty sharded-test machinery: `ci_shard.py`, `test_planner.py`,
  and `config/developer-compute/test-durations-v1.json`, whose
  `durations_seconds` is `{}`.
- Delete the compute-platform tests: 23 of the 35 files under
  `tests/general/tooling/` cover the Salad pool, Lightning Studio, the
  dispatchers, and the CI planner. They go with the code they test, which drops
  that directory from 6,534 lines to roughly 1,000 and leaves the static gates.
  `test_ci_plan.py` goes with `ci_plan.py`; there is no planner to test.
- Rewrite `AGENTS.md` pre-commit instructions to point at the scripts.

Out of scope:
- The R2 development asset store. It is kept by
  [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store); only its CI
  transport is deleted here. CI state lives in GitHub cache and artifacts.

Acceptance:
- `rg -i 'salad|lightning' .github scripts deploy` returns nothing but
  historical ADR text.
- `.github/workflows/` contains one file.
- The gate script created in PR 2 (format, lint, file size) and the two test
  scripts both pass, invoked as `uv run python scripts/...`.

## Parallel execution

The work splits by file ownership, not by plan section:

| Workstream | Owns | Does not touch |
| --- | --- | --- |
| PR 1 | `tests/`, `tests/README.md`, root `README.md`, `.pre-commit-config.yaml`, `Justfile`, `ci.yml`, `docs/mechanism-test-inventory.md` | `pyproject.toml`, `scripts/development/compute/`, `deploy/`, the other workflows |
| PR 3 | the other `.github/workflows/`, `deploy/`, `scripts/development/compute/`, the Lightning and dispatch scripts, their tests | `ci.yml`, `Justfile`, `pyproject.toml`, `tests/` |
| PR 2, scripts half | `scripts/` outside `compute/`, the inventory report | `Justfile`, `ci.yml`, `pyproject.toml` |

PR 2's dependency split edits `pyproject.toml` and `uv.lock`, which changes what
`ci.yml` must install. It lands after PR 1, not beside it. The scripts inventory
and the deletions it justifies are independent and can run alongside.

## Order and handoff

PR 1 → PR 2 → PR 3, in that order and no other. PR 1 must land before any other
work in this repository is validated, because nothing else can be verified until
a gate exists. Do not repair the Salad pool to unblock PR 1: the pool cannot
bootstrap itself, since the reconciler that creates runners runs on the runner
label it creates.

Cross-plan: PR 1 lands before docs-cutover PR 1, because it is the only change
that produces a working gate; the glossary work cannot be verified without one.
docs-cutover PR 5 lands last, because it rewrites `AGENTS.md` after PR 3 edits it.
