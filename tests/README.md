# Test Tiers

The test tree is organised by ownership tier. The directory a test lives in is
the primary signal: it names the one test selection that executes it, and it
keeps CI selection obvious without markers or test-name routing.

- `general/` is the always-on gate. It holds simulator-neutral unit and
  integration tests: runtime and safety contracts, telemetry, scene data models,
  geometry kernels, validators, and the unit tests that pin repository tooling.
  It runs on every pull request and must finish in minutes, not tens of
  minutes.
- `environment_generation/` constructs or compiles complete residential scene
  specifications and validates generated corpora. It is slower than `general`
  because it creates whole scenes, but it is still simulator-neutral: it needs
  no physics simulator and no GPU. CI runs it as one four-worker job.
- `qualification/` holds checked-in derived policy qualification results whose
  input digest must match the current generators and configuration. It is not
  part of the always-on pull-request gate; run it explicitly when changing the
  inputs to the results it verifies.
- `mujoco/` is the physics tier. It installs the `mujoco` extra, mirrors
  `src/robot_cleaner/` below the tier, runs one worker with a 20-minute job
  timeout and a 60-second per-test timeout, and writes no generated output. It
  does not render: OpenGL rendering is an owner-run review surface, never a CI
  gate. The owning document is
  [the MuJoCo backend](../docs/simulation/backend-mujoco.md).

## Simulator-neutral means no simulator

`general/` and `environment_generation/` must not import or initialise a
simulator, generate or mesh simulator terrain, construct or build a scene, step
physics, render, or perform simulator teardown.
`scripts/development/checks/folder_structure/check_import_boundaries.py`
applies the import rules between modules. A test that needs a physics
simulator belongs in a simulator tier, not in these two.

The Genesis and rendering test tiers, their markers, fixtures, and
process-scoped scene catalog were deleted when
[simulation ADR 03](../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
replaced Genesis with MuJoCo. The mechanism claims those tests made are recorded
in
[the mechanism acceptance](../docs/simulation/hardware-definition/testing.md);
that document is the checklist a future simulator tier must satisfy, and it does
not show that anything is currently verified.

## Rules for adding tests

- Put a test under the folder for the one test selection that executes it.
  Below that tier the path is the source path with `src/robot_cleaner/`
  dropped, segment for segment: `src/robot_cleaner/policy/reference/oracle.py`
  is tested by `tests/general/policy/reference/test_oracle.py`, not by
  `tests/general/policy/test_oracle.py`. The rule is
  [the conventions' verticality](../docs/docs-conventions.md#epics-and-features).
- Do not add a mixed file whose test nodes would be divided between tiers by
  markers or test names.
- Put reusable helpers in support modules without collected test nodes.
- Place a test in the narrowest tier that owns its expensive runtime
  dependencies. Shared simulator-neutral logic belongs in `general/`; static
  enforcement of the import rules is a repository check under
  `scripts/development/`.
- Name tests after the observable requirement or safety invariant they pin.
- Every stochastic test uses a fixed seed and stores its parameters.

A new tier needs an owning document, a CI job, and explicit worker, timeout,
lifecycle, and generated-output budgets before it is added. Do not create a tier
by adding a marker to the existing ones.
