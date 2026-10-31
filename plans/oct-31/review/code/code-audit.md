# Code critique: the seams before the MuJoCo migration

Status (2026-10-31): open. Read-only. Nothing under `src/`, `tests/`, or
`scripts/` was changed; the code is the tree at `a16402e0`, plus plans-only
commits on this branch.

Scope: software architecture and the code seams the MuJoCo migration must cross.
This is not
[the product architecture audit](../architecture/architecture-audit.md); it does
not audit hardware, cloud, product, or the safety case. The question is
narrower: **if we start MuJoCo tomorrow, which parts of the code force the new
backend to inherit a defect or make the plan's acceptance untestable?**

The migration is [the MuJoCo plan](../../mujoco-migration.plan.md). This
critique was written before it starts, so its findings are inputs to that plan,
not a review of code that has already moved.

## The short answer

The repository has a simulator-neutral backend contract **in name, but not in
composition**:

- the runtime port and the backend port are two different interfaces that do not
  compose;
- the factory path has no production builder, so every real job bypasses it;
- the Genesis adapter is the de facto backend in the CLI, scenarios,
  qualification corpus, and tests;
- the scene specification is not physics-complete, so a new builder must invent
  mass, friction, assets, and terrain membership;
- the cleaning and navigation "results" are fake-environment workflows, not
  motion-backed acceptance;
- the general test tier already imports the Genesis package.

Building MuJoCo against this seam would move those defects into the new backend,
where they are harder to see and more expensive to undo. The plan's six-step
order is right, but several steps it calls "wiring" are contract repairs.

## Severity summary

**22 findings: 8 blockers, 14 high.** A blocker is a finding that must be
decided or repaired before the migration step that crosses it. A high finding
can be repaired in the step that owns it, but the plan must name it.

| Id | Area | Severity | Blocks |
| --- | --- | --- | --- |
| [SIMC-1](code-simulation.md#simc-1--the-backend-contract-and-the-runtime-port-do-not-compose) | simulation | blocker | MJ-3a, the keyboard loop |
| [SIMC-2](code-simulation.md#simc-2--command-execution-advances-simulation-time) | simulation | blocker | MJ-0, MJ-3b |
| [SIMC-3](code-simulation.md#simc-3--validation-does-not-hand-the-scene-to-the-builder) | simulation | blocker | MJ-3a |
| [SIMC-4](code-simulation.md#simc-4--the-load-result-and-policy-identity-live-inside-the-genesis-loader) | simulation | blocker | MJ-3b |
| [SIMC-5](code-simulation.md#simc-5--there-is-no-neutral-step-loop) | simulation | blocker | MJ-3b |
| [SIMC-6](code-simulation.md#simc-6--the-artifact-and-session-contracts-are-mid-transition) | simulation | high | MJ-3a, MJ-4 |
| [SCNC-1](code-scene.md#scnc-1--terrain-membership-is-still-exporter-local) | scene | blocker | MJ-0, MJ-2b |
| [SCNC-2](code-scene.md#scnc-2--the-scene-specification-is-not-physics-complete) | scene | high | MJ-0, MJ-3a |
| [SCNC-3](code-scene.md#scnc-3--prepared-assets-and-generated-scene-parity-are-outside-the-specification) | scene | high | MJ-3a |
| [SCNC-4](code-scene.md#scnc-4--the-benchmark-builder-skips-polygon-panes-and-flattens-the-hierarchy) | scene | high | MJ-0 |
| [POLC-1](code-policy-runtime.md#polc-1--the-scenarios-are-the-policy-entry-points-and-import-genesis) | policy | blocker | MJ-2a, MJ-2b, MJ-5 |
| [POLC-2](code-policy-runtime.md#polc-2--the-cleaning-acceptance-is-a-fake-environment-workflow) | policy | blocker | MJ-2a |
| [POLC-3](code-policy-runtime.md#polc-3--the-cleaning-safety-inputs-are-invented-constants) | policy/runtime | high | MJ-2a, MJ-3b |
| [POLC-4](code-policy-runtime.md#polc-4--command-bounds-are-wider-than-the-mechanism) | policy/runtime | high | MJ-1a, MJ-1b |
| [POLC-5](code-policy-runtime.md#polc-5--the-keyboard-loop-is-a-genesis-monolith-with-a-wall-clock-period) | policy/runtime | high | MJ-1a, the owner's acceptance |
| [POLC-6](code-policy-runtime.md#polc-6--navigation-acceptance-is-a-fake-or-demo-path) | policy | high | MJ-2b |
| [RUNC-1](code-policy-runtime.md#runc-1--the-runtime-has-no-production-loop) | runtime | high | MJ-3b |
| [EVALC-1](code-evaluation.md#evalc-1--the-qualification-corpus-is-genesis-only-and-pinned-to-a-genesis-backend) | evaluation | high | MJ-5, the thesis measurement |
| [EVALC-2](code-evaluation.md#evalc-2--the-plan-excludes-the-suite-its-deletion-gate-needs) | evaluation | high | the plan's MJ-5 gate |
| [TOOLC-1](code-tooling.md#toolc-1--the-import-boundary-guards-the-api-not-the-package) | tooling | high | MJ-0, MJ-5 |
| [TOOLC-2](code-tooling.md#toolc-2--the-general-test-tier-imports-genesis-modules) | tooling | high | MJ-0, MJ-5 |
| [TOOLC-3](code-tooling.md#toolc-3--the-mujoco-benchmark-scripts-are-a-second-builder) | tooling | high | MJ-0 |
| [TOOLC-4](code-tooling.md#toolc-4--the-documents-describe-a-backend-path-the-code-does-not-have) | tooling | high | the docs slide before MJ-0 |

The deep dives are [simulation](code-simulation.md), [scene](code-scene.md),
[policy and runtime](code-policy-runtime.md), [evaluation](code-evaluation.md),
and [tooling and tests](code-tooling.md).

## The eight blockers

1. **SIMC-1, the two ports.** `EnvironmentAdapter` and `EnvironmentSession` do
   not implement the `RuntimeEnvironment` the controller needs; the session has
   no clock and no `execute_mast_velocity`. The factory path cannot drive the
   runtime.
2. **SIMC-2, commands step.** The Genesis adapter advances simulation time
   inside `execute_drive`, `execute_mast`, and `execute_mast_velocity`; the
   specification says one command does not step. A MuJoCo adapter cannot satisfy
   both the old callers and the new rule.
3. **SIMC-3, validation is not the gate.** The factory checks file hashes,
   revisions, and spawn, then hands the builder a request without the parsed
   `ResidentialSceneSpec`. The builder re-parses and re-validates, so a
   semantically invalid scene passes "validation".
4. **SIMC-4, identity is trapped.** `ResidentialRuntimeBinding` and
   `ResidentialLoadResult` live in `simulation/genesis/`, while the policy
   observation binding needs the stage, sidecar, runtime-mapping, sensor-rig,
   and calibration identity. The session exposes only two request digests.
5. **SIMC-5, no neutral loop.** The high-rate step order, safety scheduling,
   profiling, and viewer scheduling are a `GenesisStepLoop` base class. The
   documented simulation loop has no implementation.
6. **SCNC-1, terrain membership.** The scene object still does not declare
   terrain membership; the exporter sets `O1`/`O5`/`O6` disagree, and a MuJoCo
   builder would create the benchmark's lips and second ground.
7. **POLC-1, the scenarios are the policy entry points.** `single_pane.py` and
   `site_navigation.py` import Genesis at module scope and mix a fake path with
   a real path. There is no neutral composition root.
8. **POLC-2, cleaning is fake.** `run_single_pane_scenario` uses
   `FakeEnvironment` and asserts `coverage_ratio == 1.0`; the cleaning
   `verification.md` says the pass was never delivered. There is no accepted
   result to re-run.

## What matters for the thesis now

The thesis can stay on frozen Genesis, but three findings still affect what it
may claim:

- **POLC-1 and POLC-2** mean there is no motion-backed cleaning result. The
  thesis's cleaning capability is a planned test and a fake workflow, not a
  measured pass.
- **POLC-3 and RUNC-1** mean the cleaning safety gate is fed constants and the
  scenario owns the loop. A qualification rate from that path is a policy
  workflow rate, not a robot-safety result.
- **EVALC-1** means the qualification corpus is Genesis-only. Freezing the
  thesis on Genesis is legitimate, but the code must keep that path runnable
  until the thesis's runs are done; MJ-5 cannot delete it first.

These are not reasons to abandon the thesis; they are reasons not to describe
the fake path as robot execution.

## What must be repaired before MJ-0

The migration plan starts with the package. The critique says start with the
seam:

1. **Make one backend port.** Decide whether `EnvironmentSession` implements
   `RuntimeEnvironment`, or whether the factory returns a runtime port. Add the
   clock and `execute_mast_velocity`. Test `RuntimeController` against a fake
   and the MuJoCo adapter.
2. **Separate command from step.** Apply targets in `execute_*`; advance time
   only in `step`. Update the keyboard loop and the scenarios; assert the step
   count.
3. **Make validation hand on the spec.** Parse and validate
   `ResidentialSceneSpec` in `validate`, return it (or a load plan) to the
   builder, and test a semantic refusal before the backend starts.
4. **Move the load identity.** Define a neutral `EnvironmentLoadIdentity` and
   semantic binding; move `ResidentialRuntimeBinding` out of Genesis; expose the
   identity on the session.
5. **Extract the loop.** A neutral loop is a prerequisite for MJ-3b; a second
   loop in the MuJoCo package is the failure mode.
6. **Land terrain membership and the P0 material/asset fields.** A builder
   cannot be written against a spec that does not carry them.
7. **Enforce the boundary.** Extend the import check to the internal backend
   packages and move the general tier off Genesis before adding
   `simulation/mujoco`.
8. **Make the keyboard surface real.** Extract the neutral input, target, and
   loop from `drive_genesis_robot.py`; the owner's acceptance is interactive.

## What this means for the plan

The plan's six-step order and its `MJ-0` to `MJ-5` split are sound. The plan
underestimates four things:

- `MJ-0` is not only a package; it is the first real test of the port. Add the
  port repair to `MJ-0` or make it a separate prerequisite.
- `MJ-3a` is not only a builder; it is the validation handoff, the load
  identity, the artifact-bundle cleanup, and the registration revision change.
- `MJ-3b` needs a neutral loop that does not exist. It cannot "call the existing
  loop" until `SIMC-5` is closed.
- `MJ-2a` and `MJ-2b` are first acceptance, not reruns; the plan now says this,
  and this critique explains why.

## Deliberately not in this critique

- Hardware, physical safety case, manufacturing, and cost. They are in
  [the product architecture audit](../architecture/architecture-audit.md) and
  are not software blockers for the thesis.
- Cloud, fleet, product, and platform gaps. Same reason.
- P2 scene breadth and physical fidelity beyond what the P0 builder needs.
- Any code change. This is a read-only critique; the plan owns the work.
