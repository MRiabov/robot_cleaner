# MVP Software Stack

Status: Draft

This document defines language, library, tooling, and developer-experience
choices. Architecture and product requirements belong in their respective
documents.

## Runtime

- [ ] Python 3.12 or later for all software-only validation work, including the
      application, simulation, robot runtime, AI/ML orchestration, simulated
      device interfaces, and simulated firmware/controller behavior.
- [ ] Native C/C++ robotics and numerical libraries may be consumed through
      Python bindings.
- [ ] Move a bounded component away from Python only when profiling, hardware
      support, safety requirements, or deployment constraints demonstrate the
      need.

### Language decision

Stay on Python. A 2026-10-29 review measured the portable carve-out at roughly
4.2k of 74k lines, and the modelling that looked portable is the most
Python-bound part of the repository. Go is not faster at the numerics - numpy
already calls BLAS and vectorized C - and "better typed" is
[general-architecture ADR 01](../general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool)'s
removed type checker, not a language property. A non-Python sub-step needs a
measured profiling, hardware, or deployment case, per the rule above.

### P0 Simulation Baseline

- [x] `numpy>=2.4.0` as the direct numeric scene-kernel dependency for
  structure-of-arrays bounds, collision, terrain, image, and batch-evaluation
  compute. Pydantic remains the external contract layer, not the hot-loop data
  representation.
- [ ] `mujoco==3.17.0` as the P0 physics and in-loop simulation backend, per
      [simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend).
      It runs serially on CPU, one model per process, and up to four concurrent
      environments run as separate processes. The robot loads from the canonical
      URDF through `MjSpec`. The physics scene is built directly from the
      simulator-neutral `ResidentialSceneSpec`; the neutral height field becomes
      a native `hfield`. The
      [CPU benchmark](../development/mujoco-cpu-benchmark.md) measured 4-7 ms
      scene compile and 4.5-15x real time with brush contact on the developer
      laptop. `MJ-1` adds the locked dependency, and this item is checked then.
- [x] `torch==2.13.0`, resolved from PyTorch's explicit CPU-only wheel index,
  in the `ml` extra. Nothing in `src/`, `tests/`, or `scripts/` imports it
  today; it is not a base dependency.
- [x] `huggingface-hub>=1.23.0` in the `ml` extra for later model-backed work.
- [x] `genesis-world==1.2.2` (legacy) in the `sim` extra. It is frozen by
      [simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
      no new Genesis feature work. It remains the runnable reference until the
      MuJoCo M5/M7 reruns pass, then is removed with its adapter in `MJ-5`.
- [x] `usd-core==25.11`, `pymeshlab==2025.7.post1`, `rtree==1.4.1`, and
  `openimageio>=3.0` in the `render` extra for M8's generated OpenUSD
  environment stage exporter, validator, and the optional Blender worker.
  `usd-core` previously arrived only through `genesis-world[usd]`, and
  `pymeshlab` and `rtree` only through `genesis-world`; all are declared
  directly so deleting Genesis cannot silently break the OpenUSD importer. The
  accepted P2 evidence is historical and is not re-proven by the dependency
  split.

The CPU-only selection is the P0 development and normal-CI baseline, not a
decision against later GPU simulation. MuJoCo's MJX or MuJoCo-Warp paths are the
candidate GPU tier. A separate GPU execution tier may use a deliberately
selected accelerator wheel once scenario scale or performance measurements
require it; that tier must preserve the same runtime and environment contracts.

The current implementation boundary is deliberately Python-only. Raspberry Pi
packaging, MCU firmware, board-specific SDKs, native robot services, and
non-Python application components are deferred until the Python simulation
validates the autonomy architecture, safety/stability behavior, and
business-relevant workflows. Introducing them earlier would be productionization
without a validated product core.

OpenUSD is a generated environment delivery format rather than an application
data model. It is delivered one way to offline renderers. The MuJoCo physics
scene does not consume it; it is built from the neutral scene specification.
`pxr` imports are allowed only in the M8 exporter/validator and the legacy
Genesis adapter boundary. Policy, runtime, task, navigation, and
generator-domain modules continue to use typed simulator-neutral contracts. The
robot remains URDF/Xacro, and collision-bearing continuous terrain remains the
neutral height field, materialized as a native MuJoCo `hfield` (legacy: native
Genesis Terrain). The exporter/validator lives under
`src/robot_cleaner/simulation/openusd/`. The MuJoCo backend will live under
`src/robot_cleaner/simulation/mujoco/` (`MJ-1`), and the legacy Genesis importer
remains under `src/robot_cleaner/simulation/genesis/` until `MJ-5`. Static
checks enforce both import boundaries.

Typed Python protocols and simulator adapters should preserve likely hardware
boundaries without implementing the deployment stack. The first physical
prototype may later require C/C++ firmware or a different bounded runtime, but
language and board selection must follow measured requirements rather than lead
the software-only prototype.

## Project And Dependency Management

- [ ] `uv` for Python installation, dependency management, environments,
      lockfiles, builds, and command execution.
- [ ] `pyproject.toml` as the canonical project and tool configuration file
      where supported.
- [ ] A committed `uv.lock` for reproducible local and CI environments once
      dependencies are added.
- [ ] `pre-commit` for fast local checks.
- [ ] `just` as the discoverable repository task runner for common development
      and CI commands.

Do not add a parallel `pip`, Poetry, Pipenv, or Conda workflow without a
demonstrated requirement.

`Justfile` recipes should be thin aliases around canonical `uv` and repository
commands. Dependency management, environment resolution, and application logic
do not belong in the `Justfile`.

The base install is the simulator-neutral runtime and CLI stack. Heavy
capabilities are explicit extras: `sim` for the legacy Genesis backend,
`render` for OpenUSD, `pymeshlab`, `rtree`, and the Blender worker's
OpenImageIO, and `ml` for torch and huggingface-hub. CI installs only the
extras a tier imports; a base `uv sync --locked` fetches none of them.

The locked development group includes the Lightning SDK for the optional
[Lightning Studio development runner](../development/lightning-studio.md).
That runner starts/stops one developer-owned Studio and executes existing
CPU/EGL recipes over a locally configured SSH profile. It does not add a
production deployment boundary, move Genesis behind a service interface, or
make model-provider-specific output canonical acceptance evidence.

## Formatting, Linting, And Annotations

- [ ] `ruff format` for formatting.
- [ ] `ruff check` for linting, import ordering, and function-annotation
      presence.
- [ ] `pyrefly check` for type compatibility across `src/`, `tests/`, and
      `scripts`, at the `strict` preset. It is not installed yet;
      part-restructure PR 13 adds it, once the glossary renames have landed.
- [x] `rumdl` (pinned `rumdl==0.2.78` in the `dev` group) for Markdown
  formatting and linting.

rumdl is configured in `pyproject.toml` under `[tool.rumdl]`: prose wraps at 80
columns, tables and fenced code are exempt, headings are checked but never
wrapped, and `plans/` is excluded. MD051 and MD057 (link targets) are disabled
because internal link resolution belongs to docs-check. No code-block formatter
runs inside Markdown; Ruff excludes `docs/` on purpose. The pre-commit hook runs
`rumdl check --fix` on staged Markdown, and `just lint` and the CI `quality` job
run `rumdl check .` as the gate.

Ruff enforces annotation presence, not type compatibility.
[general-architecture ADR 01](../general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool)
records that boundary, and
[general-architecture ADR 03](../general-architecture/ADR.md#03-pyrefly-checks-type-compatibility)
adds the tool that checks the compatibility itself.

Ruff formats and lints, and Pyrefly checks type compatibility across `src/`,
`tests/`, and `scripts/` at its `strict` preset. Pyrefly is pinned to an exact
version: its diagnostics move between releases, so the pin and `uv.lock` are the
check's identity, the way `rumdl` is pinned. It runs last in the quality check,
after formatting, linting, and the file-size limit, so a text or size failure is
reported first. The two boundaries that consume libraries with no type
information, the legacy Genesis adapter and the OpenUSD exporter, carry a named
exemption, and that exemption may only shrink.

Do not add Black, Flake8, isort, mypy, Pyright, Pylint, or another linter for
responsibilities already covered by this toolchain without a demonstrated gap.

## Data Validation And Configuration

- [ ] `pydantic` for runtime validation at network, model, file, configuration,
      and hardware boundaries.
- [ ] `pydantic-settings` for typed environment and configuration loading when
      runtime configuration is introduced.
- [ ] Typed dataclasses or equivalent lightweight types for trusted internal
      state where runtime validation is unnecessary.

Do not route high-rate image, tensor, or simulation data through Pydantic solely
for internal type structure.

## Logging

- [ ] `structlog` as the structured application logging API.
- [ ] Application code must use `structlog` rather than calling Python's
      standard-library `logging` API directly.
- [ ] Append-only JSONL files under `logs/` for local application logs and
      deterministic runtime-event artifacts.
- [ ] `structlog`'s native JSON renderer and file writer for application-log
      persistence; routine application logs do not write to the terminal.
- [ ] Context-bound identifiers where available, including simulation run,
      scenario, robot, job, request, and model revision.

Logs should use stable event names and structured fields rather than encoding
state only in formatted message strings. The application log is append-only;
each runtime-event artifact begins with `runtime.run_started`, which identifies
the seed and run boundary. Large images, tensors, and raw video do not belong in
logs; log artifact references and metadata instead.

Standard-library `logging` may remain behind the configured `structlog` pipeline
for compatibility with dependencies and log handlers, but it is not the
application-facing logging API. Do not introduce direct `logging.getLogger(...)`
call sites in project application code.

## Testing And Evaluation

- [ ] `pytest` as the test runner.
- [ ] `pytest-xdist` for parallel test execution with explicit sequential groups
      for simulator integrations that own process-global state.
- [ ] `pytest-testmon==2.2.0` for execution-coverage-based affected-test
      selection between authoritative full runs.
- [ ] `hypothesis` for property-based and stateful testing where state machines,
      geometry, stability calculations, or generated scenarios benefit from it.
- [ ] `pytest-cov` for measuring deterministic software coverage without
      treating line coverage as an AI/ML quality metric.
- [ ] Capability-specific evaluation runners for model and policy quality.
- [ ] Fixed seeds and recorded parameters for reproducible stochastic tests and
      simulation runs.

The standard suite uses `pytest-xdist` with automatic worker count and
`loadgroup` distribution. Tests that share process-global simulator state use a
named `xdist_group`; the headless Genesis integration and rendering suites use
separate sequential groups while independent simulator-neutral tests run in
parallel. Genesis-marked tests are excluded from `test-general` even when their
source module remains under `tests/general/`.

Pull-request CI uses `pytest-testmon` for the general tier, with its database in
the GitHub Actions cache; environment generation runs complete because tracing
nearly doubles its runtime. Pushes to `main` run every tier and save the
baseline; pull requests restore the newest `main`
baseline and never save one. A cold or missing database runs the complete tier.
Native pytest `--last-failed` is not a default because rerunning an
authoritative failure into green is forbidden. The production Genesis
implementation is isolated under `src/robot_cleaner/simulation/genesis/`;
dynamics and rendering have separate path-filtered jobs within that boundary.
See the
[simulation CI strategy](simulation/architecture.md#71-milestone-3-ci-strategy).

## Command-Line Developer Experience

- [ ] `typer` for typed project command-line interfaces when a multi-command CLI
      is introduced.
- [ ] `rich` for readable terminal output, tables, progress, and local exception
      rendering.
- [ ] CLI commands must remain scriptable: support non-interactive execution,
      meaningful exit codes, and plain or machine-readable output where
      automation requires it.

## Canonical Quality Commands

Once the corresponding tools are configured, the standard local and CI commands
are:

```bash
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run --locked rumdl check .
uv run --locked --extra render pytest tests/general
```

The Genesis recipes below are legacy. `MJ-4` replaces them with MuJoCo-tier
recipes, and `MJ-5` removes them.

Once configured, the `Justfile` should expose at least:

- `just setup`: create or synchronize the locked development environment.
- `just format`: apply repository formatting.
- `just lint`: run formatting checks and linting.
- `just test`: run the deterministic test suite.
- `just test-general`: run fast tests that do not construct a complete
  residential scene or initialize Genesis.
- `just test-environment-generation`: construct and validate complete
  simulator-neutral residential scenes on four workers.
- `just test-genesis`: run the sequential headless Genesis integration group.
- `just test-rendering`: run the sequential headless camera/rendering group.
- `just check`: run the sub-second formatting and lint checks.
- `just ci`: reproduce all currently implemented CI tiers locally.
- `just ci-quality`: run formatting, lint, annotation, and file-size checks.
- `just ci-general-affected`: run dependency-affected and previously failing
  general tests.
- `just ci-general-full`: run every general test and refresh testmon data.
- `just ci-general`: run the complete legacy general quality and test tier.
- `just ci-environment-generation`: run the complete environment-generation tier
  without testmon.
- `just ci-genesis`: run the conditionally triggered Genesis tier.
- `just ci-genesis-affected`: run dependency-affected and previously failing
  Genesis tests.
- `just ci-genesis-full`: run every Genesis test and refresh testmon data.
- `just ci-rendering`: run the conditionally triggered rendering tier.

## Deferred Choices

No Raspberry Pi deployment, MCU/firmware toolchain, web framework, database,
task queue, production platform runtime, frontend framework, or deployment
platform is selected by this document. The optional Lightning Studio runner is
developer compute offload rather than a production platform selection. Add a
runtime/deployment choice only when Python validation has made the owning
architecture and measured constraint relevant.
