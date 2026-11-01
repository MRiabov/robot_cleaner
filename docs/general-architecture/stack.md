# Software stack

Language, libraries, and tool choices. It is the one place a tool is selected;
adding a competing tool for a responsibility already covered here needs a
decision entry in [the general-architecture ADR](ADR.md).

## Language

Python 3.12 or later, for the application, the simulator adapters, the runtime,
the policy, and the evaluation code. Native numerical and robotics libraries are
consumed through Python bindings. A component moves off Python only when a
profile, a hardware interface, or a deployment constraint shows the need.

A 2026-10-29 review measured the portable part of the repository at roughly 4.2k
of 74k lines, and the part that looked portable is the most Python-bound code in
it. Go is not faster at the numerics, because NumPy already calls BLAS and
vectorized C. A non-Python sub-step needs a measured case and a decision entry.

The implementation scope stays Python-only. Packaging for a single-board
computer, microcontroller firmware, board SDKs, and native robot services are
P2.

## Dependencies

`uv` owns installation, dependency resolution, virtual environments, the
lockfile, and running the project's CLI invocations. `pyproject.toml` holds
project and tool configuration, and `uv.lock` is committed. Do not add a
parallel `pip`, Poetry, Pipenv, or Conda workflow.

There is no task runner and no wrapper CLI for development or CI verbs. An
operation is a script under `scripts/`, a pytest invocation, a pre-commit hook,
or a `uv run ...` invocation; its arguments are written where the operation is
documented. A wrapper earns its place only when it is the product's own CLI, not
when it renames an invocation that already runs.

The base install is the simulator-neutral runtime and command-line interface.
Heavy capabilities are extras, and a checkout installs only what it imports:

| Extra | Holds | Used by |
| --- | --- | --- |
| none | runtime, contracts, policy, evaluation, command-line interface | every ordinary test |
| `sim` | `genesis-world==1.2.2`, the frozen reference backend | the legacy Genesis adapter and its invocations |
| `mujoco` | `mujoco==3.17.0`, the P0 physics backend | the MuJoCo package, its tier, and the drive and cleaning entry points |
| `render` | `usd-core==26.11`, `pymeshlab==2025.7.post1`, `rtree==1.4.1`, `openimageio>=3.2.2` | the OpenUSD exporter, the asset preparation, the optional Blender worker |
| `ml` | `torch==2.15.0` (CPU wheel index), `huggingface-hub>=2.4.0` | model-backed work; nothing in `src/` imports it yet |

`numpy>=2.5.4` is a direct dependency: it carries the structure-of-arrays
bounds, collision, terrain, image, and batch-evaluation kernels. Pydantic is the
interface type, never the hot-loop representation.

A dependency refresh raises every direct requirement to its current release and
runs `uv lock --upgrade`, so the lock moves with the floors. Two requirements
stay held by the frozen Genesis reference: `pygltflib==1.16.0`, which
`genesis-world` pins exactly, and `pillow` below 12, which `moviepy` caps and
`genesis-world` pulls. Both move when the adapter leaves with the MuJoCo
cutover; nothing else waits for it. An exactly pinned heavy package is bumped by
editing its pin, because `uv lock --upgrade` never crosses an exact requirement.

`mujoco==3.17.0` is the P0 physics backend, installed by its own temporary
`mujoco` extra until the Genesis reference leaves and `sim` becomes this pin
([simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
It runs serially on CPU, one physics description per process; up to four scenes
run as separate processes. The robot loads from the canonical URDF through
`MjSpec`, and the scene is built from its specification, with the OpenUSD stage
as its render
([simulation ADR 07](../simulation/ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)).
The [benchmark](../simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md)
measured `4` to `7 ms` scene compile and `4.5` to `15` times real time with the
brush in contact.

CPU-only is the P0 development and CI baseline, not a decision against a later
GPU tier; MuJoCo's MJX and MuJoCo-Warp paths are the candidates, and such a tier
keeps the same runtime and simulator contracts.

`genesis-world` is frozen: no new feature or optimisation work. It is the
runnable reference until the cleaning and navigation acceptance passes on
MuJoCo, then it is removed with its adapter. `usd-core`, `pymeshlab`, and
`rtree` were previously transitive through Genesis and are now declared
directly, so removing Genesis cannot break the OpenUSD importer.

## Formatting and linting

| Tool | Responsibility |
| --- | --- |
| `ruff format` | formatting |
| `ruff check` | linting, import order, annotation presence |
| `pyrefly check` (`1.4.0`) | type compatibility across `src/`, `tests/`, and `scripts/`, at the `strict` preset |
| `rumdl` (`0.3.2`) | Markdown format and lint |

Ruff enforces that a function is annotated, not that the annotation is correct;
Pyrefly checks the compatibility
([general-architecture ADR 03](ADR.md#03-pyrefly-checks-type-compatibility)).
Pyrefly is pinned to an exact version because its diagnostics move between
releases, and it runs last in the quality job so a text or size failure is
reported first. The legacy Genesis adapter and the OpenUSD exporter carry a
named exemption, because the libraries they consume publish no types; that
exemption may only shrink.

`rumdl` is configured in `pyproject.toml`: prose wraps at 80 columns, tables and
fenced code are exempt, headings are checked but never wrapped, and `plans/` is
excluded. Its link rules stay on, so every relative link and heading anchor in
governed Markdown resolves.

Do not add Black, Flake8, isort, mypy, Pyright, Pylint, or a second linter for a
responsibility already covered here.

## Typed interfaces

- Pydantic at every network, model-provider, file, configuration, simulator,
  and hardware interface.
- `pydantic-settings` for typed configuration loading.
- Lightweight typed structures inside the hot path, where validation would be
  a cost with no interface to guard.

Do not route images, tensors, or simulation samples through Pydantic only to
hold a shape.

## Logging and runtime events

`structlog` is the application logging interface; standard-library `logging` is
not called directly by project code. Application logs are append-only JSONL
under `logs/`, with the native JSON renderer and file writer, so routine logs
never go to the terminal. Events carry stable names and structured fields, plus
context-bound identifiers for the run, the scenario, the robot, the job, and the
weight revision.

The application log and the runtime event are different things: the log
captures what the program did, and the runtime event is the reproducible entry
for an episode. A large image, a tensor, or a video is referenced by path and
hash; it is not embedded in a log line.

## Terminal interface

`typer` for a multi-verb interface, `rich` for readable terminal output.
Subcommands stay scriptable: non-interactive execution, meaningful exit
codes, and machine-readable output where automation reads them.

## Testing

`pytest` is the runner, with `pytest-xdist` for parallel workers,
`pytest-testmon` for affected-test selection between complete runs, and
`hypothesis` for property and stateful tests. Weights and policy quality are
measured by evaluation runs, never by how many lines a test touches.
[Testing](testing.md) owns the tiers and the budgets.

## Deferred choices

No board deployment, firmware toolchain, web framework, database, task queue,
production platform runtime, or frontend framework is selected here. A choice is
added when Python validation makes its owning architecture relevant.
