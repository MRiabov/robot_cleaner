# Test Tiers

The test tree is organised by ownership tier. The directory a test lives in is
the primary signal: it names the one suite that executes it, and it keeps CI
selection obvious without markers or test-name routing.

- `general/` is the always-on gate. It holds simulator-neutral unit and
  integration coverage: runtime and safety contracts, telemetry, scene models,
  geometry kernels, validators, and repository tooling. It runs on every pull
  request and at pre-commit and must finish in minutes, not tens of minutes.
- `environment_generation/` constructs or compiles complete residential scene
  specifications and validates generated corpora. It is slower than `general`
  because it materialises whole environments, but it is still simulator-neutral:
  it needs no physics engine and no GPU. CI runs it as one four-worker job.
- `qualification/` holds checked-in derived evidence whose input digest must
  match the current generators and configuration. It is not part of the
  always-on pull-request gate; run it explicitly when changing the inputs to
  the evidence it verifies.

## Simulator-neutral means no simulator

`general/` and `environment_generation/` must not import or initialise a
simulator, generate or mesh simulator terrain, construct or build a scene, step
physics, render, or perform simulator teardown. Static gates under
`general/scene/` and `general/simulation/` enforce the import boundary. A test
that needs a physics engine belongs in a simulator tier, not in these two.

The Genesis and rendering test tiers, their markers, fixtures, and
process-scoped scene catalog were deleted when
[simulation ADR 03](../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
replaced Genesis with MuJoCo. The mechanism claims those tests made are recorded
in
[the mechanism acceptance](../docs/simulation/hardware-definition/testing.md);
that document is the checklist a future simulator tier must satisfy, and it is
not evidence that anything is currently verified.

## Rules for adding tests

- Put a test under the folder for the one suite that executes it, and mirror
  production responsibility boundaries where practical.
- Do not add a mixed file whose test nodes would be divided between tiers by
  markers or test names.
- Put reusable helpers in support modules without collected test nodes.
- Place a test in the narrowest tier that owns its expensive runtime
  dependencies. Shared simulator-neutral logic and static boundary enforcement
  belong in `general/`.
- Name tests after the observable requirement or safety invariant they pin.
- Every stochastic test uses a fixed seed and records its parameters.

A new tier needs an owning document, a CI job, and explicit worker, timeout,
lifecycle, and artifact budgets before it is added. Do not create a tier by
adding a marker to the existing ones.
