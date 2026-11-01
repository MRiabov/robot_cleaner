# Code restructure plan

Execution order across the plans is in [the build order](../../docs/development-plan.md#the-build-order).

PRs 6-13. Restructures `src/` to the epics and features that
[docs-cutover.plan.md](docs-cutover.plan.md) writes down, renames the code to the
[glossary](../../docs/glossary.md), then adds Pyrefly as the last check. The docs
are the authority; this plan is the code moving to them.

**Why this is worth eight PRs, and why it comes before the backend.** The payoff
is the context one change needs, not tidiness. A feature's code, tests, and
documents share one path suffix, so a change to one feature starts from one
directory and stops at its boundary; without that, every change reads across the
package and every reader — a person or an agent — re-derives the layout before
editing anything. That cost is paid on every later change, so it is paid once
here and paid before the MuJoCo backend and the policy are written, which is why
the restructure lands ahead of them rather than behind.

Status (2026-10-31): docs-cutover PRs 1-5 have landed, so the target structure
exists as documents, and PR 6 landed as #251: the map is at
`scripts/development/checks/folder_structure/move-map.json` behind `move_map.py check`
and its unit test. The owner resolved the four naming decisions in favour of the
docs, so no row is blocked; 209 rows were decided and 57 were proposed for the
owner's review, eight of them added by the demo-code review in
[the move map review](review/move-map.md). PR 7 has landed: the shared geometry
primitives and `simulation/scene` exist, its rows are applied. PR 8 has landed:
the runtime and policy epics are split into their features, `orchestration/jobs/`
is dissolved. PR 9 has landed: `simulation/` is split into `infrastructure/`,
`hardware-definition/`, and the scene nested epic, the render sidecar drops its
Genesis field names. PR 10 has landed: `evaluation/` holds its two features and
its infrastructure, `contracts/` is gone, the qualification evaluator moved out
of `orchestration/`, and the dependency check enforces the feature boundaries.
`orchestration/cli/` and `orchestration/scenarios/` remain where they are because
MM-1 and MM-2 are still open. PR 11 has landed: the 57 `symbol` rows applied
through `rope`, the four `manual` rows by hand, and the residual scan empty.
PR 12 has landed: the 30 `serialized` and 41 `manual` rows applied, the recorded
fixtures, lock manifests, and derivation revisions regenerated, the codemod and
`rope` deleted, and the code ratchet lowered to the post-rename counts. The
ratchet stays because the code scan splits identifiers into words and also reads
strings and comments, so it reports permitted compounds and prose that no map
row owns; PR 12 lowered every file and left no file above its old allowance.
PR 13 has landed: `pyrefly` 1.4.0 is pinned in the `dev` group and runs at its
`strict` preset over `src/`, `tests/`, and `scripts/` as the last step of the
quality check. The first strict run reported 566 diagnostics on the post-rename
tree, 175 of them in the two boundaries the ADR exempts; the rest are repaired,
or carry a suppression that names the rule and the reason. The check's own test
proves a mismatched argument fails it, and failing pre-commit and CI runs now
report it before any test tier starts. The owner decided the demo surface on
2026-11-01 (MM-1 and MM-2): `orchestration/` is deleted, its workflows join
their policy features, and the console script and demo commands are removed
([general architecture ADR
08](../../docs/general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)).
PR 289 applies that decision: `single_pane.py` and the whole-window path join
`policy/features/cleaning/`, `site_navigation.py` joins
`policy/features/navigation/`, the `robot-cleaner` script and the `cli/`
package are gone, and the five map rows that held them are `decided`.

The move map and its checker are retired (2026-11-01). Every row ended as a
`keep` at its current path, the checker ran only from its own unit test, and
that test made every new module and test file a map edit before CI would pass.
The naming debt the map recorded stays in [the naming
ledger](../../docs/todo/implementation-naming.md).

PR 12 is decided as a clean break, and PR 13 is added by the same owner
decision: Pyrefly checks type compatibility at its `strict` preset as the last
step of the quality check, which settles the type-checker question
[docs-cutover](docs-cutover.plan.md) left deferred. The glossary has grown into
the larger half of the work: the code carries roughly 500 identifiers the
`## Don't say` table forbids (see Measured drift), too many to rename by hand
inside the move PRs. Renames are therefore their own track, PRs 11-12, run as a
codemod after the moves. The taxonomy is settled: the scene is
`simulation/scene`, the backend and renderer are `simulation/infrastructure`,
and the AI/ML architecture lives under `policy/`.

Context and decisions:
- [Docs conventions](../../docs/docs-conventions.md) - the epics, features, and
  the infrastructure-per-epic rule.
- [Development plan](../../docs/development-plan.md) - the build order this
  serves.
- Supersedes `python-package-hierarchy-refactor.md`:
  keep its inventory, discard its target, which predates epics, features, and
  infrastructure-per-epic.

## Measured drift

Measured 2026-10-30 with a throwaway `ast` scan of `src/robot_cleaner/` (266
files): a defined name (class, function, annotated assignment) counts when one
of its snake/camel segments is a `## Don't say` word. Segment matching
over-counts against the table's whole-name rule, so these are upper bounds that
size the work; PR 6's map gives the exact list.

| | count |
| --- | --- |
| distinct defined names containing a banned word | 528 |
| of which Pydantic fields - serialized keys in recorded JSON | 117 |
| module path segments containing a banned word (`environment` 86, `site` 28, `evidence` 11, `model` 18) | ~145 |
| largest by definitions: `stage`, `artifact`, `evidence`, `environment`, `observation`, `state`, `kind`, `command`, `site`, `surface`, `boundary` | 30-55 each |

Three different costs follow, and each gets a different home:

- **Path segments** are renamed by the move itself. A `git mv` already chooses
  the destination, so choosing the glossary name costs nothing extra; PRs 7-10
  never create a path the table forbids.
- **Symbols** (classes, functions, constants, locals, non-serialized
  attributes) are renamed by a codemod in PR 11, after every move has landed.
  Mixing them into a move breaks the move PRs' "import paths only" acceptance
  and degrades git's rename detection, so a reviewer can no longer see that a
  move is a move.
- **Serialized names** (Pydantic fields, `StrEnum` values, reason codes) change
  recorded formats and content digests. They are PR 12, alone, because a format
  change is a decision, not a rename.

Import rules the result must satisfy, from the docs conventions:

| Surface | Cross-epic? | Declaration |
| --- | --- | --- |
| `shared/` | yes | none |
| another epic's `models.py`, `api.py`, `__init__.py` | yes | listed in the importing feature's `README.md` |
| another epic's `infrastructure/` | never | - |
| another feature's non-public modules | never | - |

## PR 6 - The move map

Goal: every module has exactly one destination, decided before anything moves.

Moving 266 files by hand, deciding destinations as you go, is how a restructure
turns into a rewrite. This PR produces the table and nothing else.

In scope:
- A table of every module under `src/robot_cleaner/` to its destination in the
  new tree, and its test and document paths - including `tests/conftest.py`,
  `tests/README.md`, and the per-tier fixture placement. The test path is
  `tests/<tier>/<epic>/.../features/<feature>/`, settled by owner decision on
  2026-10-31.
- Every model that crosses a feature or epic boundary, with its producer and its
  consumers - the input to each epic's `data-models.md`.
- Every identifier the glossary's `## Don't say` table forbids, with its
  replacement, in the same table as the destination. The banned-term sweep is
  not a later archaeology pass: it is part of knowing where each module goes,
  and deciding it separately is how a rename lands in the wrong epic. Deciding
  the rename here does not mean applying it here: PRs 7-10 apply only the path
  half, PR 11 applies the symbol half, PR 12 the serialized half.
- Each rename row is tagged `path`, `symbol`, or `serialized`, keyed by the
  fully qualified old name (`package.module.Class.attribute`), so the codemod in
  PR 11 reads it as data. A row is tagged `manual` when its name is also reached
  dynamically - quoted in `getattr`/`setattr`, a `model_dump` key, or a
  `model_fields` lookup - because no rename tool follows a name through a string.
- A checker asserting the map is total and injective: every module appears
  exactly once, no two modules map to one destination, and no destination is
  outside an epic.
- The map is module-granular for whole-file rows and symbol-granular for split
  rows. A split row lists each top-level symbol with its own destination, and a
  symbol's path and name are what stay unique. Every row and symbol carries a
  status: `decided` (explicit in the docs or this plan), `proposed` (evidence
  supports it; the owner reviews it), or `blocked` (an owner decision is open,
  and the row holds each candidate rather than a destination).
- Read `python-package-hierarchy-refactor.md` for its
  module inventory, then delete it. Its target hierarchy is discarded: it
  predates epics, features, and infrastructure-per-epic. Docs cutover PR 4 holds
  the file back specifically so this PR can consume it.

Out of scope:
- Moving any code.

Acceptance:
- The checker passes and its total equals `find src/robot_cleaner -name '*.py' |
  wc -l`.
- Every destination names an epic and, where applicable, a feature.
- No destination path contains a `## Don't say` word as a whole segment.
- Every name the Measured drift scan reports appears in the map, with a
  replacement or an explicit `keep` and the glossary entry that permits it.

Decided (2026-10-31, by the owner): where the docs and this plan disagree about a
name, the docs win. The shared root is `shared/`, which is
`src/robot_cleaner/shared/geometry/primitives/` in the code; the runtime feature
is `command-authorization`; the policy feature is `window-order`; and the
evaluation feature is `job-records`. The plan's `kernel/`, `authority`,
`job-sequencing`, and `evidence` names are withdrawn, and the map's blocked rows
are decided on the docs' names.

## PR 7 - Extract `shared/` and `simulation/scene`

Goal: the shared primitives are separated, and the largest single source of
model leakage stops leaking.

In scope:
- `Vec3`, `Bounds3D`, `Transform3D`, `OrientedBox`, `Point2D`, `Polygon2D` and the
  unit conventions into `shared/geometry/primitives/`.
- The geometry kernel, assembly, queries, validation, and anchors into
  `simulation/scene/infrastructure/`.
- Each content family into `simulation/scene/features/<feature>/`, with its own
  models.
- Every import rewritten mechanically; `git mv` throughout so history follows.

Out of scope:
- Any behaviour change, any redesign of the anchor/frame model, and any deletion
  of the new structure's temporary re-export shims if they are needed to keep the
  tree green within one PR.

Acceptance:
- No module outside `simulation/scene/features/` imports a scene feature's
  internals.
- Behaviour-preserving; test edits are import paths and moved-symbol imports.
  The full test suite passes.
- `docs/simulation/scene/**` and `src/robot_cleaner/simulation/scene/**` have the
  same path suffixes.

## PR 8 - Split `runtime/` and `policy/`

Goal: the authority boundary is visible in the directory tree, and policy stops
living in orchestration.

In scope:
- `runtime/features/{control-loop,authority,stability}/` and
  `runtime/infrastructure/`.
- `policy/features/{window-order,cleaning,navigation}/`, absorbing
  `orchestration/jobs/` and the policy-owned features of `evaluation/`. `policy/` also
  owns the AI/ML architecture and its model providers; perception and proposal
  features are added when their code exists, not as empty directories here.
- `CommandResult`, `ActuatorCommandResult`, the stability models, and the reason
  codes published from `runtime/`; the job and target models from `policy/`.
- `runtime/ports/environment.py` becomes runtime's published requirement on the
  backend, moved to its public surface.

Out of scope:
- Behaviour change. The sequencing move is a file move plus import rewrites.

Acceptance:
- `policy` imports nothing from `runtime/infrastructure/`.
- No feature in either epic imports another feature's non-public modules.
- Test suite green with import-path edits only.

## PR 9 - Split `simulation/`

Goal: the backend machinery and the simulation's scene nested epic stop sharing one
name.

In scope:
- `simulation/infrastructure/` takes the backend adapter, bindings, assets,
  `rendering/`, `openusd/`, and the `fakes/`, `bindings/`, `assets/`, `robot/`
  packages as they stand. The fakes folder holds `FakeSimulationClock` and
  `FakeEnvironment`, implementations of runtime's ports, not the simulator
  backend adapter the glossary names
  ([review](review/move-map.md#mm-3-simulationadapters-names-the-wrong-thing)).
  The USD/Blender decision keeps both:
  `openusd/` authors from `scene.model` and calls no Genesis API, and
  `rendering/blender.py` implements the neutral `contracts/rendering/offline.py`
  lifecycle.
- Finish making the render path backend-neutral: move `p1_fixture_geometry` and
  its digest out of `simulation/genesis/geometry/`, rename
  `genesis_entity_name` / `genesis_locator` to `entity_name` / `entity_locator`
  (and the validator in `artifact_contracts.py`), and move the review constant
  that `final_scene_offline.py` takes from
  `genesis/environment/review/street_base.py`.
- Move `scripts/rendering/blender_worker.py` under the renderer package. It is
  the renderer's subprocess entry point, invoked by library code, not a
  developer script.
- Move `simulation/assets/` to `simulation/infrastructure/assets/`, per
  [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store). The lock
  manifests stay in `config/assets/locks/`; the publish/fetch command stays a
  documented script.
- `simulation/hardware-definition/` takes `p0_robot.urdf` out of
  `simulation/genesis/assets/`, plus the mechanism models and gates.
- `simulation/scene/` takes the neutral content generation under
  `simulation/environment/` (20,276 lines, 48 files) and
  `simulation/evaluation/`, because neither imports a simulator. Verify the
  import boundary before each move; if a file does import one, it belongs in
  `simulation/infrastructure/`, not in the scene.
- Whatever remains of the current `src/robot_cleaner/scene/` package after PR 7
  moves under `simulation/scene/`.

Out of scope:
- MuJoCo work. This PR moves Genesis where it is, then the MuJoCo plan replaces
  it in place.

Acceptance:
- The canonical URDF is outside any backend package.
- `simulation/openusd` and `simulation/rendering` import nothing from
  `simulation.genesis`.
- `contracts/rendering/offline.py` has one implementation, and no caller
  references Blender directly.
- Test suite green with import-path edits only.

## PR 10 - `evaluation/`, and dissolve the leftovers

Goal: `contracts/` no longer exists, `orchestration/` holds only the demo code
the owner decisions hold, and every model has a producer.

In scope:
- `evaluation/features/{policy_qualification,job_records}/` with the denominator
  living once, in policy qualification. The docs names win over the map's
  `qualification` and `evidence` candidates.
- `orchestration/qualification/` (594 lines) goes to evaluation.
  `orchestration/jobs/` (643) goes to `policy/features/window-order/`.
  `cli/` (1,064) and `scenarios/` (930) are demo code, not a composition root:
  the root README documents the commands as demos, the documented operator
  entry point is `scripts/`, and `cli/main.py` imports both scenario modules,
  so "imported by nothing" is false. Their destination is held for the owner's
  decision
  ([review](review/move-map.md#mm-1-the-cli-is-a-demo-app-not-a-product-entry-point));
  this PR does not place them. Anything else that cannot be placed is deleted
  rather than parked.
- `contracts/` emptied and removed, its models distributed to their producers.
- The dependency test rewritten: it stops enforcing a layer ladder and starts
  enforcing that a feature imports only `shared/`, its own epic, and another
  epic's modules or features its `README.md` declares, while another epic's
  `infrastructure/` never crosses. Moving `corpus_analysis.py` into
  `evaluation/infrastructure/corpus/` is the import repair the rule forced.

Out of scope:
- Deleting Genesis, which is the MuJoCo plan's final step.

Acceptance:
- `rg 'robot_cleaner.contracts' src tests` returns nothing.
- The new dependency test fails when a feature imports another epic's
  `infrastructure/`, and when it imports an undeclared feature.
- Test suite green.

## PR 11 - Rename symbols to the glossary

Goal: no class, function, constant, or attribute outside a serialized model
carries a `## Don't say` word, and the change is reproducible from the map.

In scope:
- A one-off codemod that reads PR 6's `symbol` rows and applies each through
  `rope`'s rename refactoring, across `src/`, `tests/`, and `scripts/`. `rope`
  resolves each reference to its definition by type inference, so renaming
  `JobRecord.state` leaves `ChannelSnapshot.state` alone; a syntax-only tool
  such as `libcst` cannot tell those apart and would push every shared attribute
  name (`state`, `kind`, `surface`, `command`) into hand edits. `rope` is a
  pure-Python library, not a type checker, so it is a temporary dev dependency
  recorded in the [stack](../../docs/general-architecture/stack.md) and removed by PR 12. A
  language-server rename (pyright or basedpyright) infers better, but it means
  adding a second type checker beside the Pyrefly check PR 13 adds.
- A residual scan after the codemod: every old name from the map that still
  appears as an identifier is a reference `rope` could not infer (an `Any`, an
  untyped container) and fails the PR until it is renamed by hand. Inference
  that misses a reference is silent; the scan is what makes it loud.
- The `manual` rows, and docstring/backtick mentions, by hand, each kind in a
  commit of its own. `rope`'s rename-in-strings option is plain text matching
  and is not used.
- The glossary's `In code:` notes updated to the new names, which
  `test_in_code_references_exist` then holds.
- May be split per epic (scene, runtime/policy, simulation, evaluation), one
  PR each, in the move order; each starts once that epic's move has merged.

Out of scope:
- Pydantic field names, enum values, and reason codes (PR 12).
- Any rename the map does not contain. A missing row goes back to PR 6's map
  first; the codemod never decides a name.

Acceptance:
- Re-running the codemod on the merged tree changes nothing, and the residual
  scan reports no old name.
- The test diff is identifier renames only; any other test edit means the
  rename changed behaviour.
- The `## Don't say` checker passes over `src/` and `scripts/` for every name
  not tagged `serialized`. Docs cutover PR 5 enforces it over documents; this
  is the code half. The gate runs it with `--code` and a per-file ratchet at
  `scripts/development/checks/docs/dont_say_code_baseline.json`, because the
  token scan also sees external library names and prose that no map row owns;
  the ratchet only falls, and PR 12 lowered it.
- Test suite green.

## PR 12 - Rename serialized names

Goal: recorded formats speak the glossary too, and every format change is
deliberate.

In scope:
- The `serialized` rows: Pydantic fields, `StrEnum` values, reason and fault
  codes, through the same codemod and residual scan.
- Any fixture, golden file, or lock manifest whose keys or digests change,
  regenerated rather than hand-edited, with the derivation revision bumped.
- Delete the codemod and the `rope` dependency.

Out of scope:
- Any alias, shim, or reader for the old names.

Decided (2026-10-30, by the owner): a clean break, no backward compatibility.
Old-format records stop parsing and are re-produced, not migrated; Genesis-era
recorded results are already historical under
[simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend). The R2 lock
manifests in `config/assets/locks/` are regenerated like any other file; where a
regenerated lock needs a republish to R2, that is an owner action named in the
PR, because CI never holds R2 credentials. The decision moves to the owning
feature's `ADR.md` when this PR lands.

Acceptance:
- The `## Don't say` checker passes over all of `src/` and `scripts/` with the
  code ratchet lowered to the post-rename counts and no file above its old
  allowance. The segment scan also reports permitted compounds and prose, so a
  zero count is not reachable without renaming names the whole-name rule keeps;
  the ratchet is the enforcement, and PR 12 leaves it lower than it found it.
- Every regenerated digest is produced by a command named in the PR.
- Test suite green.

## PR 13 - Add `pyrefly` and enforce it as the last check

Goal: a call that contradicts its annotation fails the quality check, not a test
run much later.

The glossary renames are the last content changes; this PR is last, and changes
no name and no behaviour beyond what the checker forces. Renames land first
because `rope` resolves a reference by inference and the residual scan is what
proves the rename complete; a checker added mid-rename would be red for the whole
sequence, and repairing its findings inside a rename PR would break that PR's
"the test diff is renames only" acceptance.

In scope:
- `pyrefly` pinned exactly in the `dev` dependency group. Its diagnostics move
  between releases, so the pin and `uv.lock` are the check's identity, exactly as
  `rumdl` is pinned. Raising the pin is a dependency change that runs the check.
- `[tool.pyrefly]` in `pyproject.toml`:
  - `preset = "strict"`, the strictest preset a mature tree can adopt. It adds
    implicit `Any`, uninitialized attributes, unused ignores, strict callable
    subtyping, and `missing-override-decorator`. The `all` preset is measured at
    2,547 diagnostics and is not adopted as a check.
  - `project-includes = ["src", "tests", "scripts"]`, the same three trees Ruff
    reads.
  - `min-severity = "warn"`, so the warnings the first run reports (51 at
    `strict`) fail instead of accumulating.
  - `[[sub-config]]` entries exempting the two boundaries that consume libraries
    with no type information: the legacy Genesis adapter treats `genesis` as an
    untyped import, and the OpenUSD exporter does the same for `pxr`. The
    exemption is by name, carries its reason and its owner, and may only shrink:
    the Genesis entry dies with `MJ-5`.
- One `pyrefly check` step, last in the quality check: after
  `ruff format --check`, `ruff check`, and the file-size limit, before the test
  tiers. A type mismatch fails in seconds where a test run takes minutes. It is
  one command in the pre-commit configuration and in the one CI workflow, not a
  second entry point.
- The repairs the first clean run needs. Measured 2026-10-30 on the
  pre-restructure tree with `pyrefly 1.4.0` at `strict`, in about 20 seconds:

  | Target | Diagnostics |
  | --- | --- |
  | `src/robot_cleaner/` | 362 |
  | of which the legacy Genesis adapter | 156 |
  | of which the OpenUSD exporter | 134 |
  | `tests/` | 141 |
  | `scripts/` | 234 |

  These size the work, not the result: developer-loop PRs 2 and 3 delete most of
  `scripts/`, PRs 7-10 move the rest, and `MJ-5` deletes the Genesis adapter, so
  PR 13 measures again before dividing the repairs. Outside the two exempted
  directories the 72 findings in `src/` are real defects rather than noise:
  `site_navigation.py:201` reads `measured` and `distance` on a path where they
  may be unbound, `data_adequacy.py` passes `object` where a comparable is
  required, and `contracts/rendering/offline.py` builds `Literal[...]` from a
  value and returns variable-length tuples where three-element tuples are
  declared. Pyrefly is past 1.0 and catches names used before assignment that
  the faster alternative misses; the rejected alternative and its reason are
  recorded in
  [general-architecture ADR 03](../../docs/general-architecture/ADR.md#03-pyrefly-checks-type-compatibility).
- If the repairs are still large, split them by area, one PR each, and leave the
  step out of the quality check until the last of them lands. A check that is
  half enforced teaches everyone to ignore it, which is the failure mode this PR
  exists to prevent.

Out of scope:
- Any rename. A name the checker dislikes is a row PR 6's map is missing.
- Any behaviour change beyond what a type mismatch reveals. A mismatch that is a
  defect gets its own fix and its own regression test, named in the PR.

Acceptance:
- `pyrefly check` exits 0 on the merged tree, and exits 1 when an argument of the
  wrong type is passed to an annotated function, which is the check's own test.
- Removing a sub-config that still covers code turns the check red, so each
  exemption is visible in the failure it causes.
- No `pyrefly: ignore` is added without the rule it narrows and the reason beside
  it.
- `ruff check`, the file-size limit, and the test tiers still pass; the only
  changed Python is what the checker forced and its regression test.

## Order and handoff

PR 6 → PR 7 → PR 8 → PR 9 → PR 10 → PR 11 → PR 12 → PR 13. PR 6 moves nothing
and must merge first: at 266 files, deciding destinations while moving turns a
restructure into a rewrite. PR 11 may start per part as soon as that part's move
has merged, so it can overlap PRs 8-10; PR 12 waits for all of PR 11. PR 13 waits
for PR 12: the check lands on a tree that has stopped moving.

Moves and renames never share a PR. A move PR that is also a rename PR cannot
show, from its diff, that it preserved behaviour. The check neither moves nor
renames anything, and lands alone for the same reason.

Every move PR is behaviour-preserving. The only permitted test edit is an import
path; if a test needs any other change, the move is wrong and the file stays
where it is until PR 6's map is corrected. Use `git mv` so history follows.

A move that shrinks or deletes a directory recorded in
`scripts/development/checks/folder_structure/check_directory_fanout.py` updates
that record in the same PR, because the check fails once the directory is gone
or down to its limit. That record edit is the one other permitted test edit.

Run the test suite after each move or rename PR, not at the end. A pure move that leaves
the suite green is the only evidence that the restructure is a move.

Deferred: the anchor-to-frame scene model. Trigger: a high violation rate in the
scene-integrity gate. It is a redesign, not a move, and would break this plan's
behaviour-preserving rule.
