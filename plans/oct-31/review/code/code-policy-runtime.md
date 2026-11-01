# Policy and runtime code critique

Status (2026-10-31): open. Read-only. Code at `a16402e0`; nothing under `src/`
or `scripts/` was changed.

Scope: the policy entry points, the scenario layer, the runtime authority path,
the manual/keyboard surface, and the safety input plumbing. The backend contract
and step loop are in [simulation](code-simulation.md); the scene is in
[scene](code-scene.md).

The short answer: the policy features are small and testable, but the code that
actually runs them is the demo scenario layer. That layer imports Genesis,
mixes a fake path with a real path, and owns the loop and the safety inputs. The
runtime is a clean authority chain with no production loop of its own. The
keyboard loop that the owner needs for manual acceptance is a Genesis monolith.

## POLC-1 · The scenarios are the policy entry points and import Genesis

**Severity:** blocker.

**Where:** `src/robot_cleaner/orchestration/scenarios/single_pane.py:49` imports
`simulation.genesis.robot.cleaning.geometry`, `:53` imports `GenesisEnvironment`
and `single_pane_description_path`, `:58` imports `GenesisExecutionProfile`;
`src/robot_cleaner/orchestration/scenarios/site_navigation.py:49` imports
`GenesisEnvironment`, `:50` imports `GenesisExecutionProfile`;
`src/robot_cleaner/orchestration/cli/main.py:54` and the following imports pull
in the Genesis review modules.

**What the code does.** The scenario module is both a fake-environment policy
workflow and a Genesis runner. `run_single_pane_scenario` uses
`FakeEnvironment`; `run_single_pane_genesis_scenario` uses `GenesisEnvironment`;
both live in the same file. The CLI imports the scenario and many Genesis review
functions. The policy feature modules do not import Genesis, but the only code
that composes them does.

**Why it matters.** The architecture rule is "policy and runtime never import a
simulator". The feature packages satisfy it; the composition root does not. The
MuJoCo migration has no neutral place to put a runner: if it adds one, it either
copies the scenario layer or leaves the CLI on Genesis. The `MJ-5` deletion
cannot pass while the CLI and scenarios import Genesis.

**Recommendation.** Split the scenario into (a) a neutral policy workflow in the
policy feature or a neutral orchestration module, and (b) one backend runner per
backend under `scripts/verification/`. The CLI should call the runner by name,
not import a Genesis class. This is also the condition for `POLC-2` and
`POLC-6`.

## POLC-2 · The cleaning acceptance is a fake-environment workflow

**Severity:** blocker.

**Where:** `src/robot_cleaner/orchestration/scenarios/single_pane.py:97`
(`run_single_pane_scenario`), `:103` (`FakeEnvironment`), `:117` asserts the
workflow completes;
`tests/general/policy/features/cleaning/test_single_pane_scenario.py:22` asserts
`coverage_ratio == 1.0`; `docs/policy/features/cleaning/verification.md` says
"The pane sweep itself has no entry point: the cleaning pass was never
delivered."

**What the code does.** The scenario that the tests and the demo call is a
policy workflow over a fake actuator. It proves ordering, refusal, and event
production. It does not move a robot, contact a pane, or sweep glass. The real
path is `run_single_pane_genesis_scenario`, and it is not the tested entry
point. The July 2026 ground-floor pass (`#233`, containing `#232`) was closed
unmerged on the placeholder robot; its own description reports the second floor
at 9 of 32 strokes, the wind unplumbed, and a target carrying no soil.

**Why it matters.** There is no accepted cleaning result to re-run on MuJoCo.
`MJ-2a` is the first motion-backed cleaning acceptance, not a regression run.
The thesis's cleaning capability is currently a planned test and a fake
workflow. A green `coverage_ratio == 1.0` is not evidence that the robot cleaned
a pane.

**Recommendation.** Keep the fake workflow as a unit/integration test, and stop
describing it as cleaning. `MJ-2a` should port only the simulator-neutral policy
lines named in `docs/policy/features/cleaning/todo.md`, drive the accepted
MuJoCo robot and brush, and record an independent coverage measurement. The
owner's verdict goes in the cleaning `verification.md`.

## POLC-3 · The cleaning safety inputs are invented constants

**Severity:** high.

**Where:** `src/robot_cleaner/orchestration/scenarios/single_pane.py:272`
(`SinglePaneStabilityInputProvider`), `:294` sets every support load to
`minimum + 50 N`, `:305` sets the wind profile to zero;
`src/robot_cleaner/runtime/features/control_loop/models/runtime_snapshot.py:26`
(`SafetyInputs`), with permissive defaults at `:32` to `:38`.

**What the code does.** The cleaning workflow's stability gate receives a
constructed `StabilityInput`: every support carries at least the minimum load
plus 50 N, the tank fill is `0.5`, and the wind force is zero. The runtime's
`SafetyInputs` defaults `mast_head_mobility_safe`, `stabilizers_retracted`, and
`chassis_stationary` to `True` and both support loads to `0.0`. A caller can
construct `SafetyInputs(observed_at_s=...)` and look safe.

**Why it matters.** The safety gate is independent of the simulator, which is
good. But its input is a constant, so it tests the gate arithmetic, not the
robot. On MuJoCo the same provider would still say "safe", and a cleaning run
would be recorded at zero wind and a fictitious support load. The requirement
says a missing or uncertain safety input stops the action; a permissive default
does the opposite. The support model is also duplicated: `SafetyInputs` has a
left/right load, while `StabilityInput` has a tuple of four supports.

**Recommendation.** Make `SafetyInputs` fields required or fail-safe (`False`,
not `True`), and make the missing case a refusal test. Define one support-load
source: either a measured MuJoCo support load (the observation contract needs a
force, not only a boolean contact) or a declared oracle with its prediction
origin in the record. Do not let `MJ-2a` record a safety result from constants.

## POLC-4 · Command bounds are wider than the mechanism

**Severity:** high.

**Where:**
`src/robot_cleaner/runtime/features/command_authorization/models/commands.py:27`
(`DriveVelocityCommand` allows `±1.0 m/s` and `±1.5 rad/s`), `:34`
(`MastPositionCommand` allows yaw `±3.14`, elevation `0.0` to `1.57`, extension
`0.0` to `6.0`);
`src/robot_cleaner/runtime/features/control_loop/models/manual.py:7` has the
manual envelope (`0.20 m/s`, `0.30 rad/s`, yaw `±1.57`, elevation `0.61`,
extension `5.0`); `GenesisEnvironment.execute_drive` catches a `ValueError` from
the mechanism and returns `ACTUATOR_LIMIT`.

**What the code does.** The typed command accepts a much larger envelope than
the machine. The runtime safety gate checks mode, freshness, sequence, and
preconditions, not magnitude. The backend's mechanism check rejects the
out-of-envelope command after the runtime has already accepted it and emitted
`COMMAND_ACCEPTED`.

**Why it matters.** The authority boundary is split: the runtime says yes, the
backend says no. A policy command at `1.0 m/s` is structurally valid, passes
the gate, and is then refused by the adapter. For MuJoCo, if the mechanism
parameter set is the only authority, the command model should derive from it;
otherwise the two backends can have different envelopes. This is a software
contract issue, not a hardware one.

**Recommendation.** Derive the command bounds from the versioned parameter set
or validate the magnitude in the runtime gate before `COMMAND_ACCEPTED`. Add a
test that a command just outside the mechanism limit is refused with a stable
reason before it reaches the adapter. Keep the backend's limit check as the
last line, not the first.

## POLC-5 · The keyboard loop is a Genesis monolith with a wall-clock period

**Severity:** high.

**Where:** `scripts/robot/drive_genesis_robot.py` (686 lines), `:56`
(`CONTROL_PERIOD_S = 0.05`), `:337` and `:362` compute remaining steps, `:373`
uses `time.monotonic`, `:375` calls `time.sleep`; the file also holds the TTY
reader, the viewer-key reader, the runtime setup, the smoke sequence, and the
Genesis import.

**What the code does.** The manual drive surface is one script that mixes four
concerns: input (TTY or viewer), target mapping, runtime setup, and a wall-clock
paced control loop. It advances the adapter by command (`steps_already_advanced
= 1`) and then steps the remainder. It sleeps to hold a 50 ms wall period. The
target mappings themselves are neutral and live in
`runtime/features/control_loop/models/manual.py`.

**Why it matters.** The owner's manual acceptance is the critical path for
steps 4 and 6, and this is the only interactive surface. Porting it to MuJoCo is
not a rename: the Genesis imports, viewer callbacks, and hidden step have to be
separated. The wall-clock sleep also conflicts with "simulation time, never the
wall clock" and makes a recording depend on the machine's load. The plan's
`MJ-1a` should not copy this file.

**Recommendation.** Extract a neutral input protocol, the existing target
mapping, and a simulation-tick loop; keep TTY and viewer as thin adapters;
remove the wall-clock sleep from the acceptance path and pace by simulation
time. Port it in `MJ-1a`, before the owner is asked to accept wheel travel. Test
the loop with a fake clock and a recording adapter.

## POLC-6 · Navigation acceptance is a fake or demo path

**Severity:** high.

**Where:** `src/robot_cleaner/orchestration/scenarios/site_navigation.py:259`
(`run_site_navigation_scenario`), `:264` (`FakeEnvironment`), `:92`
(`GenesisNavigationMotionExecutor`, optional);
`docs/policy/features/navigation/verification.md` says there is "no entry point
for an autonomous route, because the route was never delivered."

**What the code does.** The default navigation scenario is a fake-environment
workflow. The Genesis executor follows authorized segments with wheel targets
and measured body pose, which is closer to the requirement, but it is a demo
path and no motion-backed acceptance has passed. The code contains both, and the
tests exercise the fake one.

**Why it matters.** `MOB-008` requires navigation inside the inferred job site
edge, and `MOB-017` explicitly says an injected free-base pose or a direct fake
localization update does not satisfy it. The fake path is useful for the gate
logic but not for the requirement. `MJ-2b` is the first motion-backed
acceptance, not a rerun.

**Recommendation.** Keep the fake workflow as a unit/integration test. Add a
MuJoCo motion executor that drives wheel targets and reads measured body pose;
record the route and the arrival errors. The owner's verdict goes in the
navigation `verification.md`. Do not count the fake path as `MOB-008`.

## RUNC-1 · The runtime has no production loop

**Severity:** high.

**Where:**
`src/robot_cleaner/runtime/features/command_authorization/controller.py:44`
(`RuntimeController` executes commands but does not step);
`src/robot_cleaner/orchestration/scenarios/single_pane.py:97` owns the
`workflow.advance()` loop and updates `safety_inputs`; `GenesisEnvironment.step`
advances the scene; `docs/simulation/simulation-loop/README.md` names one
published loop, and `docs/simulation/todo.md` still has the loop as an owner
action.

**What the code does.** The runtime is a set of authority methods. The scenario
owns the iteration, the safety refresh, and the step cadence. The Genesis
adapter also advances time inside commands. The documented simulation loop is a
contract with no implementation.

**Why it matters.** There are three candidate loop owners: the scenario, the
backend, and the documented simulation loop. The plan's `MJ-3b` needs one. If
the MuJoCo path follows the scenario's loop, the cadence and safety update are
per-scenario again; if it follows the backend, the backend owns policy-visible
time; if it follows the documented loop, that loop must be built first.

**Recommendation.** Make the simulation loop the only owner of iteration,
safety refresh, and step cadence; the scenario supplies inputs and consumes
records. This overlaps `SIMC-5`, which owns the loop's internal order. Decide it
before `MJ-3b`, not inside it.

## What this means for the plan

- `MJ-1a` is the keyboard surface and the command envelope, not only wheel
  physics. `POLC-4` and `POLC-5` belong there.
- `MJ-2a` and `MJ-2b` are first acceptance and must replace the fake paths, not
  wrap them. `POLC-1`, `POLC-2`, and `POLC-6` are their scope.
- `MJ-2a` must not inherit `POLC-3`; a cleaning result recorded from constant
  support loads and zero wind is not a safety result.
- `MJ-3b` needs `RUNC-1` and `SIMC-5` before it can record one episode.

The policy features are the healthiest part of this area. The problem is the
composition around them: the scenario layer is doing the job of the missing
runner and the missing loop.
