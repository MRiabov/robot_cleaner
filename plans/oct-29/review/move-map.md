# Move map: the demo code

Scope: the `cli/` and `scenarios/` rows and the `simulation/adapters/` rows of
`scripts/development/checks/folder_structure/move-map.json`, the plan's PR 9 and
PR 10 text, and the feature documents that claim the two scenario modules.

Checked against the root `README.md`, `docs/docs-conventions.md`,
`docs/development-principles.md`, `docs/general-architecture/verification.md`,
`docs/policy/features/cleaning/`, `docs/policy/features/navigation/`,
`plans/oct-29/developer-loop.plan.md`, and the source.

## Status

MM-1 and MM-2 are decided (owner, 2026-11-01): `orchestration/` is deleted and
its workflows join their policy features
([general architecture ADR 08](../../../docs/general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)).
The console script and the demo commands are removed, `single_pane.py` and
`window_cleaning.py` live under `policy/features/cleaning/`, and
`site_navigation.py` lives under `policy/features/navigation/`. The five `move`
rows that held MM-1 and MM-2 are `decided` and applied by the same pull request.
MM-3 is decided and applied: the fakes live at
`simulation/infrastructure/fakes/`. MM-4 is decided and applied by its stacked
pull request. Every row in the map is now `decided`.

## Findings

### MM-1 The CLI is a demo app, not a product entry point

`pyproject.toml` installs `robot-cleaner`, and the only document that presents
its subcommands as a set is the root `README.md` section `## Demos`:
"Fixed-seed demos, not acceptance for the build order." The product's measured
run, the policy qualification run, "has no entry point yet"
(`docs/evaluation/features/policy-qualification/testing.md`).

The documents name `scripts/` for operations. `docs/development-principles.md`
says every operation a person performs is a script under
`scripts/verification/<epic>/.../<feature>/` or an area, and
`plans/oct-29/developer-loop.plan.md` is explicit: "No task runner, no
dispatcher, no wrapper CLI for dev or CI verbs", and every operation is
`uv run python scripts/<area>/<name>.py`.

The plan's composition-root sentence also claims the app "imports epics only
through published surfaces". That is false while the Genesis reference lives:
`cli/main.py` imports `simulation.genesis.*` directly. The map keeps those
seventy-nine Genesis modules; PR 9 and PR 10 do not repair the import.

Decided (owner, 2026-11-01): delete the package, the console script, and the
fixed-seed demo commands; an operation a person performs is a script under
`scripts/<area>/...`, and an acceptance is the feature's manual-verification
entry point ([ADR 08](../../../docs/general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)).
Applied by PR 289.

### MM-2 `scenarios/` is not a composition root

`cli/main.py` imports both scenario modules, and
`tests/general/orchestration/test_single_pane_scenario.py` and
`test_site_navigation.py` import them too. So "imported by nothing" is false
for the folder the plan groups with the CLI. Only the CLI itself passes that
test.

Both modules are demo runners: they build a fixed job, drive the workflow
against the fake backend or the Genesis reference, collect the measurements,
and return a run record. The documents already give them owners:
`docs/policy/features/cleaning/file-trees.md` and
`docs/policy/features/navigation/file-trees.md`.

The documents also say a script is an entry point and shared behaviour lives in
`src/`, and that composition is judged on the whole job, not scripted case by
case. A demo is not a reason for a top-level package.

Decided (owner, 2026-11-01): keep the runners as published functions of the
cleaning and navigation features, delete the console script that wrapped them,
and let the entry point that runs a case supply the simulator backend and clock
([ADR 08](../../../docs/general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)).
Applied by PR 289.

### MM-3 `simulation/adapters/` names the wrong thing

The folder holds `FakeSimulationClock`, which implements the `SimulationClock`
port at `runtime/ports/clock.py`, and `FakeEnvironment`, which implements the
`RuntimeEnvironment` port at `runtime/ports/environment.py`. It does not hold
the simulator backend adapter the glossary defines
(`docs/glossary.md`), which is `simulation/genesis/runtime/adapter.py`. The
package docstring already says "fake adapter implementations", which is the
name correcting itself in a comment.

`fakes/` is the narrowest true name. The modules are `clock.py` and
`actuators.py`: a module cannot be `environment.py`, because `environment` is a
whole-name ban in the Don't say table. Applied by PR 9.

### MM-4 The two scenario manifests duplicate one documented record

`SinglePaneScenarioManifest` and `SiteNavigationScenarioManifest` are unrelated
data models for one documented idea. They share `scenario_id`, `seed`, and a
revision field, then diverge: `pane_geometry_revision` against
`geometry_revision`, and a pane payload against `NavigationPolicyConfig`.
Neither carries a schema version, a digest, or the simulator backend and code
revisions the file-trees' reproducibility claim needs. The writers in
`cli/main.py` duplicate the written-file layout as well.

Decided (owner, 2026-10-31): delete both manifests. A demo log is not a
reproducibility record; the event stream and the fixed arguments in the
invocation are enough, and the file-trees stop claiming otherwise. The stacked
pull request removes the two data models, their writers, and the assertions
that held them.

## What this review does not decide

Nothing. MM-1 and MM-2 are resolved by ADR 08: the demo commands are deleted
rather than dissolved into scripts one for one, and the two case modules join
the features whose workflows they compose.
