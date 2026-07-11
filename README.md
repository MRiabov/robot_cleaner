# Robot Cleaner

Software and engineering research for a supervised autonomous, ground-based exterior window-cleaning robot for professional window-cleaning companies.

The current development phase is P0 software-only robotics-policy validation. The repository is building toward a representative end-to-end autonomous job in Genesis: infer and obey the site operating region, navigate between reachable windows, stabilize, align the cleaning head, execute simulated cleaning, handle exceptions safely, and record the result under human supervision.

No physical robot, firmware, Raspberry Pi deployment, fleet platform, or production cleaning-quality claim is part of the current implementation milestone.

## Start Here

Coding agents must read [AGENTS.md](./AGENTS.md) before working in the repository.

The primary planning and architecture references are:

- [Software implementation plan](./docs/software/implementation-plan.md): tactical roadmap, milestone dependencies, and acceptance gates.
- [Product requirements](./docs/product/prd.md): product goals, priorities, stories, and global acceptance criteria.
- [Robot runtime architecture](./docs/software/robot-runtime/architecture.md): states, command authority, runtime safety, and integration contracts.
- [Simulation architecture](./docs/software/simulation/architecture.md): Genesis boundaries, timing, scenarios, and transfer policy.
- [AI/ML architecture](./docs/software/ai-ml/architecture.md): proposals, perception, reconstruction, reasoning, and evaluation.
- [MVP software stack](./docs/software/stack.md): selected language, dependencies, and developer tooling.
- [Documentation index](./docs/README.md): complete documentation ownership map.

## Repository Status

Milestone 1, **Robot Runtime And Command Lifecycle**, is implemented on `feature/p0-robot-runtime`. It provides typed workflow and physical-mode contracts, a bounded drive-command safety gate, deterministic fake clock/environment, append-only structured events, and a runnable command-lifecycle demonstration. Later P0 milestones remain planned.

See the [implementation plan](./docs/software/implementation-plan.md#5-delivery-roadmap) for the complete sequence and scope.

Run the first runtime demonstration after setup:

```bash
uv run --locked robot-cleaner demo --seed 0
```

The command records its fixed seed, boots, enables manual mobility, executes a bounded drive command, and explicitly stops it. It appends native `structlog` application records to `logs/application.jsonl` and deterministic replay events to `logs/runtime-events.jsonl`; routine logs are not written to the terminal. Use `--logs-dir <path>` to select another local log directory or `--events-path <path>` to override the event-artifact destination. The runtime controller is simulator-neutral; Genesis integration remains the next simulation foundation milestone.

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

Run the complete local quality gate:

```bash
just check
```

Reproduce the CI setup and quality sequence:

```bash
just ci
```

List all available tasks:

```bash
just --list
```

## Worktree Workflow

Keep the primary checkout on `main`. Create production-bound work in a dedicated feature worktree:

```bash
scripts/create_worktree.sh feature/example-change
cd .worktrees/feature-example-change
```

The helper fetches `origin`, creates the branch from `origin/main` by default, and links the primary checkout's existing `.venv` when available. Pass an explicit second argument only for a documented dependent branch:

```bash
scripts/create_worktree.sh feature/dependent-change feature/prerequisite
```

Do not commit the linked environment, secrets, caches, simulation output, or other local runtime state.

## Working With Coding Agents

Substantial tasks should provide the information in the [task template](./docs/development/task-template.md): outcome, source requirements, dependencies, scope, contracts, acceptance scenarios, verification, documentation impact, and unresolved decisions.

Consequential architectural choices should use the [decision-record template](./docs/decisions/template.md). Ordinary implementation choices should remain in code and tests rather than creating unnecessary process documents.

## Current Quality Gate

The required gate runs:

- Ruff formatting checks.
- Ruff linting and import checks.
- Strict basedpyright.
- Python file-size enforcement.
- Pytest.

Genesis smoke tests and scenario-evaluation recipes will be added when their owning milestones begin. The normal pull-request gate should remain fast; expensive simulation evaluations will use a separate CI tier.
