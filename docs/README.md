# Documentation

## What this is

The entry point to `docs/`. It gives the reading order and maps each topic to
the one document that owns it. It does not repeat the tree; the target layout is
in [the docs conventions](docs-conventions.md#the-tree).

The content move has not landed. The epic and cross-cutting directories exist
but are mostly empty, so most topics are still owned by their documents under
`software/`, `product/`, and `development/`. When a topic moves,
its row below changes in the same pull request.

## Read next

### Reading order

1. [Development principles](development-principles.md): how a reviewed
   development task is defined, and the rules every review enforces.
2. [Docs conventions](docs-conventions.md): how documents are laid out and
   written, and which checks enforce it.
3. [Glossary](glossary.md): the ubiquitous language, and the Don't say table.
4. [Product requirements](product/prd.md): the problem, the roles, and the
   observable outcome.
5. [Software implementation plan](software/implementation-plan.md): delivery
   order, milestones, and their acceptance checks.
6. The epic for the work at hand: [simulation](simulation/README.md),
   [policy](policy/README.md), [runtime](runtime/README.md), or
   [evaluation](evaluation/README.md), then the topic's owner below.

### Canonical references

| Topic | Owner |
| --- | --- |
| Development task definition and review rules | [Development principles](development-principles.md) |
| Document layout, headings, line caps, and doc checks | [Docs conventions](docs-conventions.md) |
| Terms, enums, and banned words | [Glossary](glossary.md) |
| Product behaviour, roles, priorities, and acceptance criteria | [Product requirements](product/prd.md) |
| Delivery order, milestone scope, and acceptance checks | [Software implementation plan](software/implementation-plan.md) |
| Policy state, hierarchy, policy proposals, feedback, and replanning | [Robotic policy architecture](software/robot-policy/architecture.md) |
| Learned perception, estimated maps, reasoning, data, and model evaluation | [AI/ML architecture](software/ai-ml/architecture.md) |
| Runtime state, actuator-command authority, safety, and hardware-facing contracts | [Robot runtime architecture](software/robot-runtime/architecture.md) |
| Simulator backend, simulation timing, scenarios, and dynamics | [Simulation architecture](software/simulation/architecture.md) |
| Simulator selection and the Genesis-to-MuJoCo migration | [simulation ADR 03](simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| MuJoCo CPU measurements behind [simulation ADR 03](simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) | [MuJoCo CPU benchmark](development/mujoco-cpu-benchmark.md) |
| Physical geometry, mass, stability inputs, and hardware constraints | [Hardware architecture](hardware/architecture.md) |
| Language, libraries, and tooling | [MVP software stack](software/stack.md) |
| Repository-wide verification expectations | [Software quality standards](software/quality-standards.md) |
| Where a numbered decision lives and its entry format | [Decisions](docs-conventions.md#decisions) |
| Scope, acceptance scenarios, and completion of one agent task | [Agent task template](development/task-template.md) |
| Robot model, wheel and mast movement, and compliant-brush checks | [Robot model and motion remediation](development/tasks/p0-genesis-robot-mobility.md) |
| Residential scene delivery order and its 3D acceptance records | [Scene delivery tracker](development/tasks/m8-implementation-tracker.md) |
| Policy-ready simulation and data handoff | [Data handoff tracker](development/tasks/m9-implementation-tracker.md) |
| Model-backed policy route through the sealed 90% qualification | [Robotic policy execution tracker](development/tasks/robotic-policy-execution-tracker.md) |
| Imported asset storage and its lock manifest | [R2 asset store](development/r2-asset-store.md) |
| Rules that bind every epic | [General architecture](general-architecture/README.md) |
| Compute, assets, and rendering shared by every epic | [Infrastructure](infrastructure/README.md) |
| Geometry primitives, units, seeds, and the step index | [Shared names](shared/README.md) |
| Dublin and Tralee residential typology, as a source of terms | [Reference](reference/README.md) |
| Owner actions that block delivery | [Todo](todo/README.md) |
| Platform: no platform work is defined yet | [Platform architecture](software/platform/architecture.md) |
| The WindowCleaner manuscript and its design figures | [WindowCleaner paper](paper/README.md) |
| Plans in flight; ephemeral, never the spec | [Plans](../plans/README.md) |
