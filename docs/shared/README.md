# Shared

The names every epic uses and no epic owns. Nothing here has behaviour, and
nothing here has an exit condition.

## What belongs here

A name belongs in `shared/` only if it would make sense in a generic library
that knows nothing about cleaning robots:

- [geometry primitives](geometry/primitives/README.md): a vector, a point, a
  polygon, bounds, an oriented box, a transform;
- the unit suffixes and what they mean;
- a seed, and the step index;
- dimensionless scalars: a confidence, a probability, a budget.

Anything with a producer belongs to the epic that produces it. A name that three
epics happen to need is not a reason to move it here; it is a reason for one
epic to publish it and three to declare the dependency.

| In `shared/` | Published by its producer |
| --- | --- |
| [geometry primitives](geometry/primitives/README.md) | `SceneObject`, `ResidentialSceneSpec` |
| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code sets |
| confidence, probability, budget as a dimensionless scalar | anything named after a pane, a front elevation, or a plinth |

## Rules

- A `shared/` name carries no behaviour and no exit condition.
- A `shared/` name is not validated at an interface; the interface validates its
  own data model.
- Wrapping data in a `shared/` type is not a refactor. Moving a name here is a
  decision about ownership, and the owner is whoever must keep it true.

The terms themselves are in [the glossary](../glossary.md#shared-names). The
models are indexed in
[the data-model index](../general-architecture/data-models.md).

## Read next

- [Geometry](geometry/README.md): the shapes every epic composes from, grouped
  by family.
- [Geometry primitives](geometry/primitives/README.md)
- [The glossary](../glossary.md)
- [The data-model index](../general-architecture/data-models.md)
