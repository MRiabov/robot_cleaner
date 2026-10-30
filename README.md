# Robot Cleaner

Software and engineering research for a supervised autonomous, ground-based
exterior window-cleaning robot for professional window-cleaning companies.

The current development phase is P0 software-only robotics-policy validation.
The repository is building toward a representative end-to-end autonomous job in
simulation: infer and obey the site operating region, navigate between reachable
windows, stabilize, align the cleaning head, execute simulated cleaning, handle
exceptions safely, and record the result under human supervision.

No physical robot, firmware, Raspberry Pi deployment, fleet platform, or
production cleaning-quality claim is part of the current implementation
milestone.

## Start Here

Coding agents must read [AGENTS.md](./AGENTS.md) before working in the
repository.

The primary planning and architecture references are:

- [Software implementation plan](./docs/software/implementation-plan.md):
  tactical roadmap, milestone dependencies, and acceptance gates.
- [Product requirements](./docs/product/prd.md): product goals, priorities,
  stories, and global acceptance criteria.
- [Robot runtime architecture](./docs/software/robot-runtime/architecture.md):
  states, command authority, runtime safety, and integration contracts.
- [Simulation architecture](./docs/software/simulation/architecture.md):
  simulator-backend boundaries, timing, scenarios, and transfer policy.
- [Robotic policy architecture](./docs/software/robot-policy/architecture.md):
  closed-loop policy hierarchy, proposal/feedback contracts, replanning, and
  paper-capability traceability.
- [AI/ML architecture](./docs/software/ai-ml/architecture.md): proposals,
  perception, reconstruction, reasoning, and evaluation.
- [Robotic policy execution tracker](./docs/development/tasks/robotic-policy-execution-tracker.md):
  the dependency-ordered M9–M22 delivery batches, data-adequacy gates,
  reliability remediation, and sealed qualification plan.
- [M8 environment delivery tracker](./docs/development/tasks/m8-implementation-tracker.md):
  the authoritative recovery plan and acceptance evidence for procedural
  residential environments.
- [MVP software stack](./docs/software/stack.md): selected language,
  dependencies, and developer tooling.
- [Documentation index](./docs/README.md): complete documentation ownership map.

## Repository Status

The repository has deterministic, oracle-backed reference implementations for
Milestones 1–7: the typed runtime lifecycle, safety authority, a headless CPU
simulation boundary, the stability gate, single-pane cleaning, a multi-window
job workflow, and site-bounded navigation. These demonstrations establish
reproducible runtime and policy plumbing; they are not a model-backed autonomy
qualification or a physical-readiness claim.

Milestone 8 (procedural residential environments) is in recovery. Its
authoritative tracker records that no 3D object batch has been accepted and
that earlier schematic review evidence cannot be used as proof of a completed
simulation environment. The existing M8 commands remain useful for inspecting
prototype contracts and artifacts, but they do not close M8.

Milestones 9–22 define the remaining simulator-neutral data handoff,
model-backed policy, reliability-remediation, and sealed-qualification work.
The P0 outcome has not yet been qualified: it requires at least 90% successful
autonomous completion by the combined model-backed policy on a frozen held-out
simulated qualification suite, with every completion-eligible attempt included
in the result.

See the
[implementation plan](./docs/software/implementation-plan.md#5-delivery-roadmap)
for the complete sequence and scope.

## Runnable Evidence

Run the first runtime demonstration after setup:

```bash
uv run --locked --extra render robot-cleaner demo --seed 0
```

The command records its fixed seed, boots, enables manual mobility, executes a
bounded drive command, and explicitly stops it. It appends native `structlog`
application records to `logs/application.jsonl` and deterministic replay events
to `logs/runtime-events.jsonl`; routine logs are not written to the terminal.
Use `--logs-dir <path>` to select another local log directory or
`--events-path <path>` to override the event-artifact destination.

Evaluate a deterministic stability feasibility snapshot from the checked-in
parameter revision:

```bash
uv run --locked --extra render robot-cleaner stability-demo --mast-case mast_5kg --wind-force-n 20
```

The JSON result includes its parameter revision, signed support-edge margin,
bounded operating limits, and fail-closed reasons. It is a P0
scenario-feasibility model, not physical stability validation.

Run the initial deterministic single-pane cleaning workflow:

```bash
uv run --locked --extra render robot-cleaner single-pane-demo --seed 17
```

This M5 implementation uses exact fixed scenario geometry, a deterministic
vertical coverage plan, and the same runtime command authority used by the
foundations. Its final acceptance scenario is evaluated against M4's versioned
stability gate rather than an independent cleaning-policy stability calculation.

Run a deterministic multi-window job workflow and write its replayable event
stream and machine-readable summary:

```bash
uv run --locked --extra render robot-cleaner job-demo
```

The M6 demonstration completes reachable panes in a deterministic priority and
cost order, skips the explicitly unreachable pane without resetting the job, and
writes `logs/job-events.jsonl` with `logs/job-summary.json` by default.

Run M7's fixed-seed, site-bounded two-window navigation evidence scenario:

```bash
uv run --locked --extra render robot-cleaner site-navigation-demo --seed 23
```

It validates each autonomous trajectory against current oracle site geometry,
no-go geometry, confidence/freshness, and stop buffers before forwarding a drive
command. It writes separate navigation and job JSONL streams with a summary and
manifest to `logs/` by default.

Generate the current seeded M8 prototype manifest, validation report, coverage
matrix, and overview image:

```bash
uv run --locked --extra sim --extra render robot-cleaner residential-environment-demo --seed 202 \
  --profile rear-family-clutter --output-dir /tmp/p0-residential-scene
```

The command records versioned neutral geometry, stable semantic identities,
interaction roles, task ground truth, and generation decisions. Its artifacts
are prototype inspection inputs, not accepted M8 3D evidence or a photorealism,
real-cleaning-quality, or sim-to-real claim. Consult the
[M8 delivery tracker](./docs/development/tasks/m8-implementation-tracker.md)
before treating any M8 artifact as acceptance evidence.

Run the M8 qualification runner to write its deterministic artifact index and
explicit completion result:

```bash
uv run --locked --extra render robot-cleaner evaluate-procedural-environments \
  --output-dir /tmp/m8-evaluation
```

Until M8's required evidence is accepted, this command intentionally exits with
code 20 and reports `M8_INCOMPLETE`; it does not manufacture a passing result.

## Development Setup

Requirements:

- Git.
- Python 3.12 or later.
- [`uv`](https://docs.astral.sh/uv/).
- [`just`](https://just.systems/).

Synchronize the locked development environment:

```bash
just setup
```

`just setup` installs the `sim` and `render` extras. A base-only install
(`uv sync --locked`) omits the legacy Genesis backend, OpenUSD, the Blender
worker, and the `ml` stack; add `--extra sim`, `--extra render`, or
`--extra ml` when a command needs one of them.

Run the fast local formatting, lint, and file-size check:

```bash
just check
```

The `just ci` recipe defines the complete local gate: dependency sync,
formatting, lint, annotation and file-size enforcement, and both remaining test
tiers. CI runs the same gate on hosted `ubuntu-latest` runners; see
`.github/workflows/ci.yml`.

Large prepared simulation assets use the private, hash-locked
[R2 development asset store](./docs/development/r2-asset-store.md). Fetching is
always explicit; ordinary setup, tests, and runtime commands do not perform
network asset downloads. Asset-owning development render recipes may make the
tracked lock an explicit required argument, materialize it into the shared
verified cache, and then render without rerunning preparation or decimation.

Run the two simulator-neutral tiers directly when a focused run is not enough:

```bash
just test-general
just test-environment-generation
```

List all available tasks:

```bash
just --list
```

## Worktree Workflow

Keep the primary checkout on `main`. Create production-bound work in a dedicated
feature worktree:

```bash
scripts/create_worktree.sh feature/example-change
cd .worktrees/feature-example-change
```

The helper fetches `origin`, creates the branch from `origin/main` by default,
and links the primary checkout's existing `.venv` when available. Pass an
explicit second argument only for a documented dependent branch:

```bash
scripts/create_worktree.sh feature/dependent-change feature/prerequisite
```

Do not commit the linked environment, secrets, caches, simulation output, or
other local runtime state.

## Working With Coding Agents

Substantial tasks should provide the information in the
[task template](./docs/development/task-template.md): outcome, source
requirements, dependencies, scope, contracts, acceptance scenarios,
verification, documentation impact, and unresolved decisions.

Consequential architectural choices are recorded as a numbered entry in the
`ADR.md` of the area that owns them, in [the decision
format](docs/docs-conventions.md#decisions). Ordinary
implementation choices should remain in code and tests rather than creating
unnecessary process documents.

## Current Quality Gate

The required gate runs on hosted `ubuntu-latest` runners in
[`.github/workflows/ci.yml`](./.github/workflows/ci.yml):

- Ruff formatting checks.
- Ruff linting, import-order, and function-annotation checks.
- Python file-size enforcement.
- The simulator-neutral general tier.
- The environment-generation tier.

The general tier also runs at pre-commit. Simulator dynamics and rendering tests
are not part of the current tree: the Genesis tier was deleted with the
simulator decision, and its mechanism claims are recorded in the
[mechanism test inventory](./docs/mechanism-test-inventory.md) for re-proof on
the MuJoCo backend. An always-on static test prevents direct simulator API
imports outside the simulator backend.
