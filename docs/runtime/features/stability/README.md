# Stability

## What this is

The part of runtime safety that answers whether the machine is physically able:
mass, slope, support, wind load, and the margin between the current load and the
limit. Stability does not authorize. It refuses, with a
[stability reason](../../../glossary.md#stability-reason) and a signed margin in
`g` on each support edge, so a refusal names the limiting support edge rather
than a vague doubt.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [ADR](ADR.md)
- [Testing](testing.md)
- [Manual verification](manual-verification.md)
- [File trees](file-trees.md)

## Consumes

- `MastTargetPose` from
  [cleaning](../../../policy/features/cleaning/data-models.md): the extension,
  yaw, and elevation a proposed pose asks for.
- The measured support loads and chassis attitude from the simulator backend
  adapter, through the [control loop](../control-loop/README.md).
- The tank, mast, and cleaning-head mass and geometry from
  [the hardware architecture](../../../hardware/architecture.md).
- The chassis height and the machine's component mass list from the simulation
  epic's `hardware_definition/mass_components.py`: one row per part, the list
  the mechanism build and the gate both read, so neither can describe a
  different machine.

## Owns

- `StabilityInput`, `StabilityAssessment`, `StabilityParameters`, and the
  support, wind, and mass data models around them.
- `StabilityReason`, `StabilityEvaluator`, and the versioned parameter set at
  `config/stability/p0-feasibility-v1.json`.
- The review figures and the summary rows under
  `docs/evaluations/milestone-4-stability/`.

There is no `architecture.md`: the calculation is the decision in
[ADR 03](ADR.md#03-the-gate-reports-a-tipping-acceleration-per-support-edge).
There
is no `contract.md`: this feature publishes data models and no functions, and
[the data models](data-models.md) mark which of them another feature imports.
There is no `storage.md`: an assessment is returned, not stored, and the refusal
it produces is a runtime event owned by [safety review](../../safety-review.md).
There is no `behaviour.md`: the machine behaviour a refusal causes is the halt
in the [runtime architecture](../../architecture.md#failure-behaviour).
