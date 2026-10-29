# Part restructure plan

PRs 6-10. Restructures `src/` to the parts and features that
[docs-cutover.plan.md](docs-cutover.plan.md) writes down. The docs are the
authority; this plan is the code moving to them.

Status (2026-10-29): not started. Blocked on docs-cutover PRs 1-5 - the target
structure must exist as documents before any module moves, because the whole
point is that the destination is decided by a document rather than by whoever is
moving the file. The taxonomy is settled: the scene is `simulation/scene`, the
backend and renderer are `simulation/infrastructure`, and the AI/ML architecture
lives under `policy/`.

Context and decisions:
- [Docs conventions](../../docs/docs-conventions.md) - the parts, features, and
  the infrastructure-per-part rule.
- [Development plan](../../docs/development-plan.md) - the delivery order this
  serves.
- Supersedes `docs/development/tasks/python-package-hierarchy-refactor.md`:
  keep its inventory, discard its target, which predates parts, features, and
  infrastructure-per-part.

Import rules the result must satisfy, from the docs conventions:

| Surface | Cross-part? | Declaration |
| --- | --- | --- |
| `kernel/` | yes | none |
| another part's `models.py`, `api.py`, `__init__.py` | yes | listed in the importing feature's `README.md` |
| another part's `infrastructure/` | never | - |
| another feature's non-public modules | never | - |

## PR 6 - The move map

Goal: every module has exactly one destination, decided before anything moves.

Moving 266 files by hand, deciding destinations as you go, is how a restructure
turns into a rewrite. This PR produces the table and nothing else.

In scope:
- A table of every module under `src/robot_cleaner/` to its destination in the
  new tree, and its test and document paths - including `tests/conftest.py`,
  `tests/README.md`, and the per-part fixture placement, which the vertical rule
  leaves unstated.
- Every model that crosses a feature or part boundary, with its producer and its
  consumers - the input to each part's `data-models.md`.
- Every identifier the glossary's `## Don't say` table forbids, with its
  replacement, in the same table as the destination. The banned-term sweep is
  not a later archaeology pass: it is part of knowing where each module goes,
  and doing it separately is how a rename lands in the wrong part.
- A checker asserting the map is total and injective: every module appears
  exactly once, no two modules map to one destination, and no destination is
  outside a part.
- Read `docs/development/tasks/python-package-hierarchy-refactor.md` for its
  module inventory, then delete it. Its target hierarchy is discarded: it
  predates parts, features, and infrastructure-per-part. Docs cutover PR 4 holds
  the file back specifically so this PR can consume it.

Out of scope:
- Moving any code.

Acceptance:
- The checker passes and its total equals `find src/robot_cleaner -name '*.py' |
  wc -l`.
- Every destination names a part and, where applicable, a feature.

## PR 7 - Extract `kernel/` and `simulation/scene`

Goal: the shared primitives are separated, and the largest single source of
model leakage stops leaking.

In scope:
- `Vec3`, `Bounds3D`, `Transform3D`, `OrientedBox`, `Point2D`, `Polygon2D` and the
  unit conventions into `kernel/`.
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
- The full test suite passes with no test edits beyond import paths.
- `docs/simulation/scene/**` and `src/robot_cleaner/simulation/scene/**` have the
  same path suffixes.

## PR 8 - Split `runtime/` and `policy/`

Goal: the authority boundary is visible in the directory tree, and policy stops
living in orchestration.

In scope:
- `runtime/features/{control-loop,authority,stability}/` and
  `runtime/infrastructure/`.
- `policy/features/{job-sequencing,cleaning,navigation}/`, absorbing
  `orchestration/jobs/` and the policy parts of `evaluation/`. `policy/` also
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
- No feature in either part imports another feature's non-public modules.
- Test suite green with import-path edits only.

## PR 9 - Split `simulation/`

Goal: the backend machinery and the simulation's scene sub-part stop sharing one
name.

In scope:
- `simulation/infrastructure/` takes the backend adapter, bindings, assets,
  `rendering/`, `openusd/`, and the `adapters/`, `bindings/`, `assets/`,
  `robot/` packages as they stand. The USD/Blender decision keeps both:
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
  [0020](../../docs/decisions/0020-r2-development-asset-store.md). The lock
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

Goal: `contracts/` and `orchestration/` no longer exist, and every model has a
producer.

In scope:
- `evaluation/features/{qualification,evidence}/` with the denominator living
  once, in qualification.
- `orchestration/qualification/` (594 lines) goes to evaluation. `cli/` (1,064)
  and `scenarios/` (930) become the composition root at
  `src/robot_cleaner/cli/` and `src/robot_cleaner/scenarios/`: they are not a
  part, import parts only through published surfaces, and are imported by
  nothing. `orchestration/jobs/` (643) goes to `policy/features/job-sequencing/`.
  Anything else that cannot be placed is deleted rather than parked.
- `contracts/` emptied and removed, its models distributed to their producers.
- Rename the retired `environment` identifiers: `EnvironmentFactory*` and
  `EnvironmentArtifactBundle` become backend-neutral names. The glossary records
  them as `In code:` anchors until then.
- The dependency test rewritten: it stops enforcing a layer ladder and starts
  enforcing that a feature imports only `kernel/`, its own part's
  `infrastructure/`, and the features its `README.md` declares.

Out of scope:
- Deleting Genesis, which is the MuJoCo plan's final step.

Acceptance:
- `rg 'robot_cleaner.contracts' src tests` returns nothing.
- The new dependency test fails when a feature imports another part's
  `infrastructure/`, and when it imports an undeclared feature.
- The `## Don't say` checker passes over `src/` and `scripts/`, which is the
  first time it can: docs cutover PR 5 enforces it over documents, and this PR
  completes the code half.
- Test suite green.

## Order and handoff

PR 6 → PR 7 → PR 8 → PR 9 → PR 10. PR 6 moves nothing and must merge first: at
266 files, deciding destinations while moving turns a restructure into a
rewrite.

Every move PR is behaviour-preserving. The only permitted test edit is an import
path; if a test needs any other change, the move is wrong and the file stays
where it is until PR 6's map is corrected. Use `git mv` so history follows.

Run the test suite after each move PR, not at the end. A pure move that leaves
the suite green is the only evidence that the restructure is a move.

Deferred: the anchor-to-frame scene model. Trigger: a high violation rate in the
scene-integrity gate. It is a redesign, not a move, and would break this plan's
behaviour-preserving rule.
