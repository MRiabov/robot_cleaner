# Todo

The owner-action ledger convention. Open actions live beside the feature, epic,
or cross-cutting area that owns them, in its `todo.md`; this directory describes
the rule and indexes the ledgers. It holds no actions.

## The rule

An action belongs to the narrowest owner: a feature's `todo.md` for feature
work, an epic's `todo.md` for work that spans its features, and
`general-architecture/todo.md` or `infrastructure/todo.md` for cross-cutting
work. Each ledger is one table: `Item | Owner action | Blocks`. A row is
deleted when done, and its durable outcome is recorded in the document that
owns the behaviour.

Debt that belongs to no single feature, epic, or area gets its own document
here, in the same table, named for the debt. It is indexed below with the
ledgers. The decisions behind this convention are in [ADR.md](ADR.md).

## Ledgers

| Area | Ledger |
| --- | --- |
| General architecture | [general-architecture/todo.md](../general-architecture/todo.md) |
| Infrastructure | [infrastructure/todo.md](../infrastructure/todo.md) |
| Hardware | [hardware/todo.md](../hardware/todo.md) |
| Simulation | [simulation/todo.md](../simulation/todo.md) |
| Scene build steps | [simulation/steps/todo.md](../simulation/steps/todo.md) |
| Scene | [simulation/scene/todo.md](../simulation/scene/todo.md) |
| Hardware definition | [simulation/hardware-definition/todo.md](../simulation/hardware-definition/todo.md) |
| Terrain | [simulation/scene/features/terrain/todo.md](../simulation/scene/features/terrain/todo.md) |
| Imported assets | [simulation/scene/features/imported-assets/todo.md](../simulation/scene/features/imported-assets/todo.md) |
| Policy | [policy/todo.md](../policy/todo.md) |
| Cleaning | [policy/features/cleaning/todo.md](../policy/features/cleaning/todo.md) |
| Runtime | [runtime/todo.md](../runtime/todo.md) |
| Command authorization | [runtime/features/command-authorization/todo.md](../runtime/features/command-authorization/todo.md) |
| Stability | [runtime/features/stability/todo.md](../runtime/features/stability/todo.md) |
| Mast guardrail | [runtime/features/mast-guardrail/todo.md](../runtime/features/mast-guardrail/todo.md) |
| Job records | [evaluation/features/job-records/todo.md](../evaluation/features/job-records/todo.md) |
| Policy qualification | [evaluation/features/policy-qualification/todo.md](../evaluation/features/policy-qualification/todo.md) |
| Implementation naming | [implementation-naming.md](implementation-naming.md) |
