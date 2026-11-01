# CI and CD

Continuous integration is GitHub Actions on GitHub-hosted `ubuntu-latest`
machines. There is no runner pool, no dispatch endpoint, no container registry
for runners, and no deployment workflow: this repository ships software and
documents, and P0 has no deployed target.

## The jobs

`.github/workflows/ci.yml` has two jobs.

**`quality`** plans the run and holds every cheap check:

1. Plan the tiers from the changed paths.
2. `rumdl check .` for Markdown.
3. The repository checks: the glossary's own terms, links, and code pointers;
   package import boundaries; the package, test, and script structure; the
   documentation tree and its line caps; the dependency extras; the directory
   fan-out; and the owner-action ledgers
   ([docs and code quality checks](verification/docs-and-code-quality-checks.md)
   names each invocation and what it proves).
4. The Don't say scan over governed Markdown.
5. `ruff format --check .` and `ruff check .`.
6. The Python file-size check.
7. The documentation image-size check.
8. `pyrefly check` at the `strict` preset, last, so a text or size failure is
   reported before a type failure.

`quality` installs the locked default dependency set, base plus the `dev`
group, because `pyrefly` resolves the annotations of the imports it checks: the
third-party libraries in `src/`, `pytest` in `tests/`, and the tooling packages
in `scripts/`. The simulator, render, and machine-learning extras stay in
`tests`; the boundaries that import an untyped library declare it in
`[tool.pyrefly]` instead, and an entry that stops applying fails the check.

It publishes two outputs, `python` and `full`, which the test job consumes.

**`tests`** is a matrix over the tiers:

| Tier | Paths | Workers | Affected-test selection |
| --- | --- | --- | --- |
| general | `tests/general` | automatic | `pytest-testmon`, against the newest `main` baseline |
| environment-generation | `tests/environment_generation` | four | none; the tier always runs complete |

Both restore the locked dependency set with `uv sync --locked --extra render`
and run with a 30-second per-phase timeout. The general tier saves its testmon
database only on a push outside a pull request; a pull request restores the
newest `main` baseline and never writes one, so a partial or failing branch
cannot corrupt it. A cold or missing database runs the complete tier.

## Repository checks are not product tests

A check on the repository itself is tooling, not product behaviour. The
glossary, the document tree, links, file sizes, import rules, and package
structure are checked by programs under `scripts/development/`, run by a
pre-commit hook and a CI step. They are not pytest tests under `tests/`.

Pytest proves product behaviour: runtime, policy, evaluation, simulation, and
their failure paths. A test that only reads documents or source structure
makes the check depend on the test runner, hides it in a tier that may be
skipped, and gives a documentation rule the same weight as a product
guarantee. A new repository check starts as a script.

A unit test of a tooling script is the exception. It may live under
`tests/general/tooling/` when it pins the script's logic, and the script
remains the gate. A check that reads the repository is not such a unit test.

The repository checks that used to live under `tests/general/tooling/` now live
under `scripts/development/checks/`, grouped by subject: `docs/` for the ones
that read `docs/`, and `folder_structure/` for the tracked tree, imports,
dependencies, file sizes, the code move map, and the fan-out limit. A test left
in `tests/general/tooling/` pins a script or a product behaviour; a check that
reads the repository does not belong there.

## Planning the run

The plan is twelve lines of shell inside the `quality` job, not a script:

- A pull request that changes only Markdown sets `python=false`, and the test
  job is skipped.
- A pull request that changes only Markdown and Python sets `full=false`, and
  general runs the tests the baseline selects.
- Any other change, and every push to `main` or manual dispatch, runs every tier
  complete.

There is no custom planner program. This repository is one package, the tiers
are fixed jobs, and path filtering is GitHub's. The plan decides the test tiers
only: `quality` runs on every pull request, so a Markdown-only change still gets
every repository check, including the directory fan-out.

## The simulator tier

The MuJoCo tier is a separate job because starting a simulator is not
simulator-neutral work. It installs the `sim` extra, runs on the same hosted
runner, and keeps its own measured time and memory budget. The general and
environment-generation tiers remain simulator-neutral and never initialize a
simulator; the general tier runs before the MuJoCo tier so a cheap failure is
reported first.

The tier is a failure containment, not a performance target, and a green run is
not an acceptance. The legacy simulator tier and its machinery were deleted with
the backend they served.

## What CI does not do

- It does not qualify the policy. A policy qualification run is a named
  invocation with a frozen candidate and a frozen policy qualification suite,
  run deliberately and reported with its counts. A green CI run is not a result.
- It does not substitute for the failure-path test. A test that cannot fail is
  decoration.
- It does not deploy. P2 packaging and field deployment are outside P0.

## Cache and budget rules

- The uv cache key hashes `pyproject.toml` and `uv.lock`, not the step that
  syncs them. `quality` therefore uses the `checks` suffix and the test matrix
  uses `tests`; otherwise the first job to save would store only its subset
  under the shared key, and every later job would restore that subset and skip
  saving.
- Only the `general` matrix entry writes the shared test cache. Both entries
  install the same dependency set, and a second writer of the same key fails
  the cache reservation.
- The testmon database is per tier, restored by prefix, and written only from a
  complete run.
- A change to dependencies, data, configuration, workflow, or assets forces the
  complete tiers, because testmon sees only executed Python.
- A tier that would exceed its budget is split by responsibility, not given a
  longer timeout. A timeout is failure containment.
- CI reports every phase that takes more than sixty seconds.
