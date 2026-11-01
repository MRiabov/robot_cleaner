# Tooling and test code critique

Status (2026-10-31): open. Read-only. Code at `a16402e0`; nothing under
`scripts/`, `tests/`, or `.github/` was changed.

Scope: the import-boundary check, the test tiers, the MuJoCo benchmark scripts,
and the documents that describe the backend path. The backend contract and
factory are in [simulation](code-simulation.md); the scenarios are in
[policy and runtime](code-policy-runtime.md).

The short answer: the repository's checks enforce the *third-party* simulator
boundary, not the *internal backend package* boundary. The general tier already
imports the Genesis package. The only MuJoCo code in the tree is a benchmark
builder with known scene defects. The documents describe a path the code does
not have. These are the conditions that make a migration look safer than it is.

## TOOLC-1 · The import boundary guards the API, not the package

**Severity:** high.

**Where:**
`scripts/development/checks/folder_structure/check_import_boundaries.py:27`
(`SIMULATOR_BACKENDS`), `:226` (`_simulator_boundary_problems`), `:247`
(`_simulator_laziness_problems`);
`src/robot_cleaner/orchestration/cli/main.py:54` and following imports of
`robot_cleaner.simulation.genesis.*`;
`src/robot_cleaner/orchestration/scenarios/single_pane.py:49` and
`site_navigation.py:49`.

**What the code does.** The check parses every module and fails when a module
outside `simulation/genesis/` imports `genesis` or `genesis.*` at any scope, or
when a module imports a third-party simulator API at module scope. It does not
fail when a module imports `robot_cleaner.simulation.genesis` — the internal
backend package. The CLI imports dozens of Genesis review modules, the two
scenarios import `GenesisEnvironment`, and the check passes.

**Why it matters.** The architecture rule is "policy and runtime never import a
simulator". The check proves the weaker rule "no one imports the Genesis
library". The migration's `MJ-0` says "No module outside it imports Genesis
either"; that is not enforced today, so the new MuJoCo package can be bypassed
in the same way. It also hides the real `MJ-5` work: the CLI, scenarios,
qualification scripts, and environment scripts all keep a live Genesis import.

**Recommendation.** Extend the check to the internal backend packages: a module
outside `simulation/genesis/` may not import `robot_cleaner.simulation.genesis`,
and a module outside `simulation/mujoco/` may not import
`robot_cleaner.simulation.mujoco`. Keep explicit exceptions for the demo scripts
and the CLI only if their destination is an owner decision, and make each
exception print its reason. Add a test that the rule fails on the current CLI
import.

## TOOLC-2 · The general test tier imports Genesis modules

**Severity:** high.

**Where:** `tests/README.md` ("`general/` ... must not import or initialise a
simulator");
`tests/general/policy/features/cleaning/test_single_pane_scenario.py:6` imports
`orchestration.scenarios.single_pane`, which imports `simulation.genesis` at
`:49`;
`tests/general/runtime/features/control_loop/test_drive_genesis_robot.py:27`
imports `scripts.robot.drive_genesis_robot`, which imports `simulation.genesis`
at `:50`.

**What the code does.** The general tier is the always-on, simulator-neutral
gate. It runs tests that import modules with module-scope Genesis imports. The
third-party `genesis` package is imported lazily, so the tests pass without the
`sim` extra; the internal adapter package is still imported. The tier rule is
true for the library, false for the package.

**Why it matters.** The migration's `MJ-0` adds `tests/mujoco/`, and `MJ-5`
deletes Genesis. The general tier will break when the Genesis package is
removed, even though its tests are supposed to be neutral. It also means a
change to the Genesis adapter can fail the general gate, which the tier rule
says it should not. The thesis's "general tests are simulator-neutral" claim is
weaker than the document says.

**Recommendation.** Move the neutral workflow out of the Genesis-importing
module and import that in the general test. Add a check that `tests/general`
imports no module under `simulation.genesis` or `simulation.mujoco`. Port
`test_drive_genesis_robot.py` to the neutral keyboard module in `MJ-1a`, not in
`MJ-5`.

## TOOLC-3 · The MuJoCo benchmark scripts are a second builder

**Severity:** high.

**Where:** `scripts/benchmarks/mujoco/residential_scene.py:74` (`add_scene`),
`scripts/benchmarks/mujoco/synthetic_scene.py:1`, and the four other scripts in
that directory (1,509 lines total). The benchmark's own failures are recorded in
`docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md` ("Failures").

**What the code does.** The benchmark has its own `add_scene`, its own robot
assembly, its own brush, and its own control loop. It maps every scene object
to a world geom or body, hardcodes mass and friction, skips
`PolygonPaneGeometry`, ignores terrain membership, and loads no O7/O8 assets.
It compiles the URDF and steps MuJoCo; it does not use the repository runtime,
the scene loader, the safety gate, or the observation binding.

**Why it matters.** The benchmark is the closest existing MuJoCo code, and the
plan says to extract it. Extracting it as-is would make the benchmark's scene
defects the production scene. Keeping it as a parallel builder would create two
sources of truth for the same spec. The benchmark's numbers are a CPU
measurement, not a repository-runtime measurement; the plan's `MJ-4` budget must
not be set from it without the runtime loop.

**Recommendation.** In `MJ-0`, extract the builder into
`src/robot_cleaner/simulation/mujoco/` and reduce the benchmark scripts to
harnesses over the package. Delete the old `add_scene`. Add a test that the
package builder and the benchmark harness produce the same entity count and
bounds for one seed. Do not copy `mass=8.0` or the `_` geometry branch.

## TOOLC-4 · The documents describe a backend path the code does not have

**Severity:** high.

**Where:** `docs/simulation/architecture.md` Flow step 5 names
`load_registered_residential_bundle`; `docs/simulation/ADR.md` ADR 08 says one
factory entry point; `docs/simulation/backend-mujoco.md` says the cleaning and
navigation "reruns were measured on Genesis and are re-proven on MuJoCo";
`tests/README.md` says the simulator tier is "future";
`docs/simulation/hardware-definition/file-trees.md` lists the planned
backend-neutral scripts under `scripts/robot/`, while
`docs/simulation/hardware-definition/verification.md` puts them under
`scripts/verification/simulation/hardware-definition/`;
`docs/policy/features/navigation/file-trees.md` does not list `verification.md`
at all.

**What the documents say.** The architecture describes a factory that no
production job uses. The backend document describes reruns of results that were
never accepted. The testing document describes a tier that does not exist. The
file trees disagree about where the manual entry points live.

**Why it matters.** The migration plan is written from these documents. A future
agent will implement the factory path, the "re-run" path, or the script path and
find that the code disagrees. The user's manual acceptance is especially
exposed: the entry-point path is the difference between a script that runs and a
script that is never found. The existing docs audit has some of these as bugs;
this is the code-shaped subset that blocks the migration.

**Recommendation.** Land the docs slide before `MJ-0`: correct the architecture
flow to the factory, correct the "reruns" sentence to "first motion-backed
acceptance", name the MuJoCo tier, and choose one entry-point path. The plan's
"Docs consequences" table is the checklist. Add a link check or a docs test for
the entry-point path if the path is easy to get wrong.

## What this means for the plan

- `MJ-0` needs `TOOLC-1` and `TOOLC-2` first; otherwise the new package can leak
  and the general tier stays Genesis-coupled.
- `TOOLC-3` is the concrete reason to extract the benchmark in `MJ-0`, not
  after.
- `TOOLC-4` is the docs slide the plan already stages; it is not optional
  cleanup, because the entry-point path is the manual acceptance path.

The tooling is otherwise strong: one pre-commit gate, one CI workflow, a
dependency-extra check, a file-size check, and a docs gate. The gap is that the
simulator boundary is enforced at the library edge, not at the package edge.
