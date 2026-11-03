# Documentation

The entry point to `docs/`. It gives the reading order and names the one
document that owns each topic. The tree itself is in
[the file trees](general-architecture/file-trees.md); this page does not repeat
it.

## What this is

The specification of the product and of the system that delivers it, written in
[the glossary](glossary.md)'s words. A document here describes what is true or
required. What is currently delivered lives in
[development context](development-context.md), and open work lives in the
owning feature's or epic's `todo.md`, indexed by
[the todo ledger](todo/README.md).

A document may end with `## Open questions`: the decisions and requirements the
owner has not settled yet, each naming what would change when it is answered.
An answered question moves to `## Resolved questions` in the same document,
with the answer and the entry or requirement that now owns it
([the rule](docs-conventions.md#open-questions)). Reading those two sections
document by document is how a review of this tree is meant to run.

## Read next

1. [Development principles](development-principles.md): how a reviewed change is
   defined, and the rules every review enforces.
2. [Docs conventions](docs-conventions.md): the per-feature document set, the
   headings, and the line caps.
3. [Glossary](glossary.md): the ubiquitous language and the Don't say table.
4. [Product requirements](prd.md): the problem, the parties, and the observable
   outcome.
5. [The development plan](development-plan.md): the build order and the check
   that closes each step.
6. The epic for the work at hand: [simulation](simulation/README.md),
   [policy](policy/README.md), [runtime](runtime/README.md), or
   [evaluation](evaluation/README.md), then the feature's own `README.md`.

## Canonical references

| Topic | Owner |
| --- | --- |
| Terms, enums, and banned words | [Glossary](glossary.md) |
| How a reviewed change is defined and reviewed | [Development principles](development-principles.md) |
| Document structure, headings, and line caps | [Docs conventions](docs-conventions.md) |
| Where each directory and document lives | [File trees](general-architecture/file-trees.md) |
| The rules that bind every epic | [General architecture](general-architecture/README.md) |
| Shared machinery: compute, assets, rendering | [Infrastructure](infrastructure/README.md) |
| Product behaviour, parties, priorities, and acceptance | [Product requirements](prd.md) |
| Build order and the check for each step | [The development plan](development-plan.md) |
| What is proven now, what is assumed, and what blocks | [Development context](development-context.md) |
| Language, libraries, and tool choices | [The stack](general-architecture/stack.md) |
| Test tiers and what a test proves | [Testing](general-architecture/testing.md) |
| The automated documentation and code checks | [Docs and code quality checks](general-architecture/verification/docs-and-code-quality-checks.md) |
| What a person must see to accept behaviour | [Manual verification](general-architecture/verification/manual-verification.md) |
| The integration jobs and how a run is planned | [CI and CD](general-architecture/ci-cd.md) |
| Data-model rules and the index of published data models | [Data models](general-architecture/data-models.md) |
| Keeping the reader views apart | [Record reader separation](general-architecture/record-readers.md) |
| The laptop, the integration runner, and where a heavy run goes | [Compute](infrastructure/compute.md) |
| The private asset store, its locks, and its licence rules | [Assets](infrastructure/assets.md) |
| The prepare, render, and release contract | [Rendering](infrastructure/rendering.md) |
| The physical machine: chassis, mast, cleaning head, power | [Hardware](hardware/README.md) |
| Mass, wind, and stability of the physical machine | [Hardware stability](hardware/stability.md) |
| Simulator contracts, the backend contract, and the scene stages | [Simulation](simulation/architecture.md) |
| The MuJoCo backend and what it builds from | [MuJoCo backend](simulation/backend-mujoco.md) |
| Simulation time, the loop rates, and the hot-loop rules | [Simulation timing](simulation/simulation-loop/timing.md) |
| The assembled scene, its content, and the review rule | [Scene](simulation/scene/README.md) |
| The URDF, the mechanism description, and the mechanism checks | [Hardware definition](simulation/hardware-definition/README.md) |
| The closed-loop policy, its proposals, feedback, and replanning | [Policy](policy/architecture.md) |
| How the mast travels between two poses on the estimated map | [Mast path planning](policy/features/mast-path-planning/README.md) |
| 2D perception, 3D detection, and the estimated map | [Perception](policy/perception.md) |
| Training and evaluation data, splits, and adequacy | [Policy data](policy/data.md) |
| Runtime state snapshot, actuator-command authority, and safety | [Runtime](runtime/architecture.md) |
| The mast guardrail, its press bound, and its keep-out | [Mast guardrail](runtime/features/mast-guardrail/README.md) |
| What a refusal records | [Safety review](runtime/safety-review.md) |
| The policy qualification suite, its quotas, and the one-run rule | [Policy qualification](evaluation/features/policy-qualification/README.md) |
| The job record and the experiment result record | [Job records](evaluation/features/job-records/README.md) |
| The names every epic uses | [Shared](shared/README.md) |
| Dublin and Tralee typology, as background | [Scene reference](simulation/scene/reference/README.md) |
| The ledger convention and the index of owner actions | [Todo](todo/README.md) |
| The manuscript and its figures | [The paper](paper/README.md) |
| Work in flight; ephemeral, never the spec | [Plans](../plans/README.md) |
