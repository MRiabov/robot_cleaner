# Engineering Task: Establish A Nested Python Package Hierarchy

Status: Proposed
Owner: Maksym Riabov
Branch: `refactor/python-package-hierarchy`
Base: `origin/main`

## Outcome

The Python modular monolith has a responsibility-based package hierarchy rather
than broad collections of unrelated modules. Production code, tests, and
operational scripts use the same ownership vocabulary; import direction is
statically enforced; and end-to-end composition has an explicit
`robot_cleaner.orchestration` home.

The migration is one atomic repository cutover. Every checked-in import,
console entry point, Just recipe, CI reference, dispatcher rule, test path, and
documentation recipe resolves after the move. No compatibility modules or
temporary re-export aliases preserve old Python or script paths.

This is an architecture and maintainability change, not a runtime-behaviour
change. Persisted record schemas, semantic identifiers, safety decisions,
qualification denominators, Genesis lifecycle budgets, and executable outcomes
remain unchanged.

## Source Requirements

- Product requirement: [Product requirements](../../docs/prd.md), whose P0
  safety and autonomous-job behaviour must remain unchanged.
- Implementation milestone:
  [Software implementation plan](../../docs/development-plan.md), across
  the existing P0 modular-monolith milestones; this refactor does not claim or
  advance a milestone acceptance gate.
- Owning architecture:
  [robot runtime](../../docs/runtime/architecture.md),
  [robotic policy](../../docs/policy/architecture.md), and
  [simulation](../../docs/simulation/architecture.md).
- Quality owner:
  [Software quality standards](../../docs/general-architecture/testing.md).
- Related decisions: the implementation must add a decision record using the
  [decision template](../../docs/docs-conventions.md#decisions) for the package
  taxonomy, dependency direction, explicit-leaf-import policy, and atomic
  migration.

## Dependencies

- Start from a freshly fetched `origin/main` in a dedicated worktree created by
  `scripts/create_worktree.sh`.
- Before the implementation cutover begins, merge or explicitly pause active
  PRs that substantially touch `src/robot_cleaner`, `tests`, `scripts`, the
  `Justfile`, or CI path selection. This repository currently has many active
  feature worktrees; landing this change underneath them without coordination
  would create avoidable rename conflicts.
- Announce that dependent branches must rebase across the cutover. Do not use
  compatibility aliases to make unreconciled branches appear current.

## In Scope

- Reorganize all production Python beneath `src/robot_cleaner` into the target
  hierarchy in this task.
- Separate declarative neutral 3D scene models, geometry kernels, and queries
  from the simulated-environment logic that generates, compiles, and validates
  synthetic residential scenes.
- Add `robot_cleaner.orchestration` for jobs, scenarios, qualification runners,
  and CLI composition that legitimately depend on policy, runtime, and
  simulator implementations together.
- Repair current cross-layer dependency inversions while moving modules.
- Split the existing mixed-responsibility modules explicitly named below.
- Organize Python scripts by operational responsibility and replace
  milestone-coded script names with stable capability names.
- Preserve the required test-tier roots while nesting tests by subsystem.
- Update the package entry point, Just recipes, CI workflows, dispatcher path
  rules, package-data paths, checked-in documentation commands, and all Python
  imports in the same changeset.
- Add static architecture and naming gates that prevent the repository from
  returning to a flat package arrangement.
- Update canonical architecture and quality documentation to describe the
  shipped hierarchy and dependency rules.

## Out Of Scope

- Behavioural changes to policies, runtime authorization, safety, stability,
  simulation dynamics, scene generation, rendering, evaluation, or telemetry.
- Changes to P0 requirements, milestone acceptance, qualification results, or
  the counted job attempts behind autonomous success.
- Changes to serialized field names, schema revisions, stable semantic IDs,
  configuration keys, deliverable paths embedded in accepted records, or
  historical milestone terminology in requirements and qualification records.
- New frameworks, dependency-injection libraries, namespace-package tooling,
  import-linter dependencies, formatters, test runners, or build systems.
- Opportunistic decomposition of large algorithms beyond the mixed-layer
  splits required to establish correct ownership.
- Compatibility packages, deprecated import aliases, wrapper scripts at old
  locations, or dual CLI entry points.

## Target Source Hierarchy

Use the following package structure. Package `__init__.py` files contain a
short ownership docstring and, where required, `__all__ = []`; they do not
import implementations or provide convenience re-exports.

```text
src/robot_cleaner/
├── contracts/
│   ├── control/
│   └── jobs/
├── scene/
│   ├── model/
│   │   └── residential/
│   ├── geometry/
│   └── queries/
├── evaluation/
│   ├── data/
│   └── evidence/
├── policy/
│   ├── cleaning/
│   ├── navigation/
│   ├── jobs/
│   └── reference/
├── runtime/
│   ├── control/
│   ├── safety/
│   ├── ports/
│   └── telemetry/
├── simulation/
│   ├── adapters/
│   ├── assets/
│   ├── bindings/
│   ├── environment/
│   │   └── residential/
│   │       ├── generation/
│   │       ├── compilation/
│   │       └── validation/
│   ├── evaluation/
│   ├── robot/
│   ├── genesis/
│   └── openusd/
└── orchestration/
    ├── cli/
    ├── jobs/
    ├── scenarios/
    └── qualification/
```

The architectural package roots contain no implementation modules. Aside from
`__init__.py`, every module belongs to one of the named subpackages above.

### What The Current Code Shows

- The neutral scene import graph is already acyclic. Construction
  modules consume `domain.procedural_environment`, scene geometry, topology,
  access, openings, and region types; those definitions do not import the
  residential generator, OpenUSD, or Genesis.
- `ResidentialSceneGenerator` already produces a neutral `ResidentialSceneSpec`,
  `SceneValidator` validates it before construction, and the Genesis simulator
  backend consumes it downstream. The desired three-stage
  scene-model/simulation-construction/scene-assembly flow therefore exists in
  behaviour even though its files are poorly located.
- The current `domain.procedural_environment` module has 25 top-level data
  classes and approximately 80 direct imports from simulation modules. This
  makes the atomic import migration broad but does not create a dependency
  blocker.
- The only current production import strongly connected component found during
  planning is within Genesis robot adapter/actuation modules. It is unrelated
  to the neutral scene interface and is not part of this task unless a
  required file move exposes it as a direct blocker.

### Shared Contracts Allocation

- `contracts.control` owns actuator commands, actuator command results, policy
  observations, the runtime state snapshot, structured events, faults, stability
  value contracts, and robot sensor-rig value contracts. It contains shared data
  and semantics, not controller behaviour.
- `contracts.jobs` owns job, cleaning, and navigation value objects and
  read-only task contracts that are not part of the neutral 3D scene data
  model.
- Contracts may import other contracts. They may not import scene,
  evaluation, policy, runtime, simulation, the composition layer, or Genesis.

### Neutral Scene Allocation

`scene` owns the simulator-independent 3D representation that policy, runtime,
evaluation, simulation, and a future real-world perception and mapping path
can share. It does not procedurally construct a residential property, reset or
step an executor, render, or create a simulator.

- `scene.model` owns generic declarative 3D types: vectors, transforms,
  primitive and mesh references, materials, scene objects, semantic ownership,
  scene specifications, and composition/validation records.
- `scene.model.residential` owns residential topology, regions, access,
  openings, operable windows/gates, garden, vegetation, terrain, task-truth,
  and generation-profile schemas.
- `scene.geometry` owns pure geometry operations over those models,
  including transformed vertices, scene bounds, mesh compilation, and other
  reusable numeric kernels. A data model may retain local schema validation and
  small intrinsic value properties, but it must not synthesize a mesh or
  assemble other scene objects.
- `scene.queries` owns spatial and mesh-surface query engines and their query
  result types.

The neutral scene interface is one-way:

```text
contracts
    ↑
scene.model
    ↑
scene.geometry / scene.queries
```

Scene geometry and query modules may consume scene models. Scene modules may
consume shared contracts, but must never import simulation, evaluation, policy,
runtime, or the composition layer. The dependency direction permits a future
real-world deployment to construct or update the same data model through
perception and mapping without depending on procedural simulation code.

Apply these code-audited extractions rather than treating the change as only a
directory move:

- Split current `domain/procedural_environment.py` into generic geometry,
  generic scene-object/scene-evidence models, and residential scene/profile/
  task models. It currently contains 25 classes and is imported broadly, so
  preserve symbol and serialized-field names while updating all leaf-module
  imports.
- Move `sample_residential_topology` and
  `settlement_family_for_form` out of the topology data model and into
  `simulation.environment.residential.generation`.
- Move `select_garden_variants` out of the garden data model and into simulated
  residential generation.
- Move `compile_region_tree`, `compile_scene_objects`, and
  `compile_aggregate_scene` out of their data-model modules and into
  `simulation.environment.residential.compilation`.
- Move `validate_anchor_interfaces` and the `SceneValidator` implementation
  into `simulation.environment.residential.validation` while retaining their
  report and measurement schemas in scene data-model modules.
- Extract mesh synthesis from `VegetationGeometry.shared_geometry`,
  `GablePrismGeometry.shared_geometry`, and `HipRoofGeometry.shared_geometry`
  into explicit pure functions in `scene.geometry`. Preserve the existing
  discriminated geometry schemas and exact repeatable mesh output; only the
  ownership and call interface change. Remove the current local import of the
  vegetation mesh builder from the data model.
- Keep Pydantic field and data-model validators that enforce a value's local
  integrity beside the data model. Do not move cross-object or generated-scene
  validation into a data-model validator.

### Evaluation Allocation

- `evaluation.data` owns data-supply, adequacy, synthesis/render corpus, DQA
  batch, and probe-adequacy logic and records. Rename
  `m10_data_adequacy.py` to the stable responsibility `probe_adequacy.py`.
- `evaluation.evidence` owns policy records, qualification records, trace and
  truth records, visual review/rendering records, and final-environment
  qualification records. Rename `m8_final.py` to
  `environment_qualification.py`; retain M8 identifiers inside schemas where
  they are evidence-contract values.
- Evaluation may import contracts and neutral scene models. It may not
  import runtime or the composition layer; simulator-specific measurement
  execution stays under simulation or the composition layer as described
  below.

### Policy Allocation And Required Splits

- `policy.cleaning` owns repeatable pane coverage/path planning, bounded
  cleaning safety proposals, and complex-glazing planning logic.
- `policy.navigation` owns navigation authorization, frontage planning, and
  frontage-topology decisions.
- `policy.jobs` owns fixed job sequencing decisions that do not execute
  runtime commands.
- `policy.reference` owns implementations explicitly identified as repeatable
  baselines or an oracle reference policy.
- Split the current `policy/navigation.py`: keep geometry-source protocols and
  `DeterministicNavigationGate` in `policy.navigation.authorization`; move
  `SiteNavigationWorkflow`, which invokes `RuntimeController`, to
  `orchestration.jobs.site_navigation`.
- Move the current `policy/pane_cleaning.py` workflow, phases, and workflow
  result into `orchestration.jobs.pane_cleaning`. Keep its path-planning logic
  in `policy.cleaning` and consume it through explicit leaf-module imports.
- Refactor the current `policy/cleaning_safety.py` so the policy gate depends on
  shared stability contracts or a policy-owned protocol, not the concrete
  runtime stability evaluator. Runtime or the composition layer injects the
  implementation.
- Move `policy/procedural_qualification_runner.py` to
  `orchestration.qualification.procedural_environment` because it combines
  policy, simulation analysis, measurements, and filesystem output.

Policy may import contracts, neutral scene models/query interfaces,
evaluation record contracts, and policy modules. It may not import simulated
scene generation/compilation, runtime, simulation, the composition layer, or
Genesis.

### Runtime Allocation And Ports

- `runtime.control` owns the controller, manual-control behaviour, and runtime
  workflow-state machine.
- `runtime.safety` owns actuator command authorization, repeatable stability
  evaluation, and stability-review generation.
- `runtime.ports` owns protocols required by runtime, including the simulation
  clock, authorized actuator execution against a scene, and event sinks. Move
  the current protocols out of `simulation.clock` and `simulation.environment`
  so runtime no longer imports simulation.
- `runtime.telemetry` owns the concrete structured event logger currently in
  the top-level `telemetry` package. Policy receives a narrow shared or
  policy-owned event-sink protocol where it needs to emit events; it does not
  import the runtime logger.

Runtime may import contracts, required neutral scene data-model/query
interfaces, and runtime modules. It may not import simulated scene
construction, policy, simulation, the composition layer, or Genesis.

### Simulation Allocation And Required Splits

- `simulation.adapters` owns fake clock and fake simulator-backend
  implementations of runtime ports.
- `simulation.assets` owns asset storage and distributed asset catalogs.
- `simulation.bindings` owns policy observation, truth, trace, and
  sensor-sequence binding.
- `simulation.environment.residential.generation` owns fixed-seed topology
  sampling, profile selection, architecture/job site construction, openings,
  gardens, terrain, neighbourhood context, and final neutral
  `ResidentialSceneSpec` assembly. Move the current
  `simulation.environment.architecture.residential` and
  `simulation.environment.site.residential` builders beneath this package.
- `simulation.environment.residential.compilation` owns aggregate compilation,
  anchor-interface compilation, and procedural residential mesh construction.
- `simulation.environment.residential.validation` owns cross-object,
  composition, clearance, ownership, topology, access, and simulated
  business-job scene validation.
- Other `simulation.environment` modules must own genuine simulated execution,
  corpus construction, or adapter behaviour rather than neutral shared models.
- `simulation.evaluation` owns deliverable contracts, DQA execution, episode
  storage, data-model/procedural review, and corpus analysis/execution.
- `simulation.robot` owns simulator-neutral brush and elastic-mast models.
- Preserve the established nesting inside `simulation.genesis` and
  `simulation.openusd`; only move modules where required to remove loose root
  files or correct imports.
- Move `simulation.scenarios` to `orchestration.scenarios`, since those runners
  compose policy and runtime with a scene.
- Move frontage generation helpers currently imported by residential scene
  generation from `policy` into
  `simulation.environment.residential.generation`. Simulated scene
  generation must not depend on policy implementations.
- Replace Genesis imports of concrete runtime manual-control modules with
  shared value contracts or the narrow runtime port they implement.

Simulation may import contracts, the neutral scene package, evaluation records,
simulation modules, and explicitly named `runtime.ports` modules. It may not
import policy, the composition layer, concrete runtime controllers, or runtime
safety implementations. Third-party Genesis imports remain confined to
`simulation.genesis`.

### Composition Layer Allocation

`orchestration` is the composition layer, not a UI application layer. It owns
complete use cases that ask policy for a decision, pass it through runtime
authority, execute it through a simulator backend adapter, and record the
result.

- `orchestration.jobs` owns end-to-end job, navigation, and pane-cleaning
  workflows.
- `orchestration.scenarios` owns simulator-backed scenario assembly and runners.
- `orchestration.qualification` owns cross-layer qualification and evaluation
  coordination.
- `orchestration.cli` owns Typer application construction and subcommand groups.
  Split the current root `cli.py` by subcommand family and update the console
  entry point to `robot_cleaner.orchestration.cli.main:main`.

The composition layer may import contracts, scene, evaluation, policy, runtime,
simulation, and runtime telemetry. Lower layers may not import the composition
layer.

## Script And Test Hierarchy

Group scripts as follows:

```text
scripts/
├── development/     # dispatch, CI helpers, lifecycle/size/source checks, compute
├── assets/          # asset store, catalog preparation, Blender export, textures
├── environment/     # neutral generation, source preparation/loading, captures
├── robot/           # drive, render, mechanism demonstrations and evaluations
├── qualification/   # audits, final corpus execution, closure and qualification
└── hardware/        # physical-layout studies and related renders
```

Move `scripts/developer_compute` to `scripts/development/compute`. Rename Python
scripts using verb-plus-capability names with milestone prefixes removed; for
example, `generate_m8_neutral_corpus.py` becomes
`environment/generate_neutral_corpus.py` and
`prepare_m9_residential_source.py` becomes
`environment/prepare_residential_source.py`. Where removing a prefix would
create ambiguity, include the stable subject, such as `final_scene`,
`procedural_environment`, `robot_sensor`, or `controller_sensor`, rather than a
milestone code. `create_worktree.sh` may remain at the script root because it is
a shell bootstrap entry point, not a Python module.

Preserve test execution tiers and nest by owner:

```text
tests/general/{contracts,scene,evaluation,policy,runtime,simulation,orchestration,tooling}/
tests/genesis/{environment,geometry,robot,runtime}/
tests/rendering/{environment,robot}/
tests/qualification/{environment,policy}/
```

Keep `conftest.py` at the shallowest directory required for pytest discovery.
Move helper modules such as the Genesis scene catalog into a clearly named
`support` package only if doing so does not create a second lifecycle owner.
The existing tier markers, sequential Genesis atlas, general-tier Genesis
prohibition, and pytest timeout behaviour must remain identical.

## Contracts And Invariants

- Use explicit leaf-module imports. Do not import implementation symbols from a
  package `__init__.py`.
- Preserve class, function, field, enum-value, reason-code, and serialized
  data-model names unless a name exists only to encode a milestone in a Python
  path.
- Preserve public CLI behaviour unless the subcommand itself is milestone-coded.
  Update every checked-in caller when renaming a subcommand; do not retain
  aliases.
- Preserve `robot_cleaner` package data for Genesis URDF assets after moves.
- Preserve the existing Genesis interface, lifecycle owner, one-init/one-scene/
  one-build budget, collision opt-in rules, and test-tier execution rules.
- Preserve fixed seeds, simulator-time ownership, safety fail-closed
  behaviour, and stable semantic IDs.
- Use `git mv` for pure relocations so review can distinguish moves from the
  small number of required dependency repairs and module splits.
- Do not introduce import-time side effects or circular-import workarounds such
  as local imports, `TYPE_CHECKING` abuse, or package-level re-exports. If a
  cycle appears, move the shared contract inward to `contracts`, move the
  neutral scene type into `scene.model`, or define a runtime port.

The enforced dependency graph is:

```mermaid
flowchart LR
    SceneModel["Neutral scene model"] --> Contracts["Shared contracts"]
    SceneLogic["Scene geometry and queries"] --> SceneModel
    EnvironmentLogic["Simulated environment generation, compilation, validation"] --> SceneModel
    Policy["Policy"] --> Contracts
    Policy --> SceneModel
    Runtime["Runtime"] --> Contracts
    Runtime --> SceneModel
    Simulation["Simulation adapters"] --> EnvironmentLogic
    Simulation --> RuntimePorts["Runtime ports"]
    Orchestration["Orchestration"] --> Policy
    Orchestration --> Runtime
    Orchestration --> Simulation
    Evaluation["Evaluation"] --> Contracts
    Evaluation --> SceneModel
```

An arrow means "may import." It does not mean that every importer must consume
every permitted dependency.

More precisely, the composition layer may depend on every lower layer;
simulation may depend on contracts, neutral scene packages, evaluation records,
and `runtime.ports`; policy may depend on contracts and neutral scene/query
interfaces; runtime may depend on contracts and the narrow neutral interfaces
required for repeatable authority. All other cross-layer imports fail the static
gate.

## Acceptance Scenarios

### Scenario: Repository imports and commands survive the atomic cutover

- Given the feature branch contains no compatibility modules at old paths.
- When all production modules are imported, pytest collects every test tier,
  the `robot-cleaner --help` entry point starts, and every checked-in Just/CI
  recipe resolves.
- Then there are no missing-module, stale-script-path, duplicate-command, or
  package-data errors.

### Scenario: A new loose or misowned module is rejected

- Given a Python implementation file is added directly beneath `contracts`,
  `scene`, `evaluation`, `policy`, `runtime`, `simulation`, or `orchestration`,
  or policy imports a runtime implementation.
- When the general architecture tests run.
- Then the test fails with the offending relative path and violated rule.

### Scenario: A dependency inversion is rejected

- Given a scene data-model module imports simulation construction, runtime
  imports a simulation clock or simulator backend, simulated scene generation
  imports policy, or simulation imports a concrete runtime controller.
- When the dependency-boundary test runs.
- Then the test fails with the importer, imported module, and allowed
  dependency set.

### Scenario: Milestone-coded implementation naming is rejected

- Given a Python filename beneath `src`, `scripts`, or `tests` matches a
  milestone-coded pattern such as `m8_*`, `m10_*`, `o7_*`, or `p1_*`.
- When the module-naming gate runs.
- Then the test fails while milestone identifiers inside documented record
  schemas, configurations, and historical artifacts remain valid.

### Scenario: Runtime and Genesis behaviour is unchanged

- Given the same fixed seeds, scene specifications, robot configuration, and
  commands used before the reorganization.
- When the complete general and ordinary Genesis tiers run after the cutover.
- Then all existing behavioural assertions pass without changed tolerances,
  expected outcomes, lifecycle budgets, or regenerated qualification results.

### Scenario: Obsolete paths are absent

- Given the migration is complete.
- When tracked Python, Justfile, workflow, configuration, and documentation
  references are searched for old module and script paths.
- Then no obsolete path remains and no compatibility alias exists.

## Data Model And Data Work

Not applicable. This task changes code ownership and import paths only. It does
not change data-model responsibilities, datasets, splits, labels, training,
inference, evaluation thresholds, or downstream policy ownership. It must not
be presented as model-backed policy progress or qualification results.

## Required Verification

Run all commands from the feature worktree. Route complete tiers through the
development dispatcher as required by repository policy.

```bash
just development-dispatch 'just check'
just development-dispatch 'uv run --locked pytest -q tests/general/tooling/test_package_layout.py tests/general/tooling/test_dependency_boundaries.py tests/general/orchestration/test_cli.py'
just development-dispatch 'just test-general'
just development-dispatch 'just test-genesis'
just development-dispatch 'uv run --locked pytest -q tests/qualification'
```

Additional verification:

- Run the relocated Genesis lifecycle checker through its updated Just recipe.
- Run the relocated all-tracked Python file-size checker.
- Run `uv run --locked robot-cleaner --help` and tests for each CLI subcommand
  group without starting a long-running render or qualification job.
- Run pytest collection for each tier and confirm markers and sequential Genesis
  selection are unchanged.
- Build the Python package or otherwise inspect installed package data and
  confirm both Genesis URDF assets remain available.
- Search tracked files for every old import, script path, CLI entry point, and
  milestone-coded Python filename. The result must be empty except approved
  schema/configuration/record text.
- Record general duration, Genesis atlas setup/build time, total Genesis
  duration, and peak RSS if any moved fixture or import changes construction.
- Let canonical server CI remain the merge authority for the complete validation
  matrix.

## Demonstration Or Evaluation Artifacts

No new simulation or qualification deliverable is required. The review material
is the target directory tree, static dependency report, successful CLI help,
test collection, complete general tier, and ordinary Genesis tier. Existing
qualification artifacts must not be regenerated merely because code moved.

## Documentation Impact

- Add a package-layout decision record before or alongside the implementation.
- Update the software quality standards with the explicit-import rule, root
  module prohibition, milestone-filename rule, and dependency gate.
- Update runtime, policy, and simulation architecture sections whose current
  module paths or dependency descriptions become stale.
- Update developer-compute, rendering, Genesis, and qualification operational
  docs for moved script and Just recipe paths.
- Link rather than duplicate the decision record wherever multiple architecture
  documents refer to the same package rule.

## Implementation And Review Sequence

Deliver one atomic PR, but keep its commit history reviewable:

1. Add the decision record, target hierarchy, and failing architecture tests.
2. Extract shared contracts and establish runtime ports.
3. Extract the neutral scene data-model, geometry, and query packages; keep
   simulated residential generation, compilation, and validation on the
   simulation side of the one-way interface.
4. Move and split policy/runtime modules; add composition-layer jobs.
5. Move simulator-specific adapters and scenario composition while preserving
   the Genesis/OpenUSD boundaries.
6. Split CLI commands and update the package entry point.
7. Move scripts and tests; update Justfile, CI, dispatcher, package-data, and
   documentation references.
8. Remove old paths, run repository-wide stale-reference checks, and execute
   the required validation.

Each commit must be internally coherent enough for imports and focused tests to
run. Do not merge intermediate commits independently; the public cutover is the
complete PR.

## Open Decisions And Escalation Points

The hierarchy, `orchestration` name, neutral data-model/construction split,
atomic migration, explicit leaf-module imports, responsibility-based names, and
lack of aliases are decided by this task.

Stop and request direction if implementation discovers:

- a documented or external consumer that treats an old Python/script path as a
  supported compatibility contract;
- a required move that changes a serialized schema, semantic identifier,
  record digest, counted job attempts, or CLI behaviour beyond naming;
- a dependency cycle that cannot be removed by moving a pure contract to
  `contracts`, a neutral scene type to `scene.model`, or a runtime
  protocol to `runtime.ports`;
- a need for a new dependency or framework; or
- an active dependent PR that cannot be landed, paused, or rebased without
  losing work.

## Definition Of Done

- [ ] Observable nested hierarchy is implemented across source, tests, and
      scripts.
- [ ] Mixed policy/workflow modules are split at the documented ownership
      interface.
- [ ] Dependency direction and root-layout rules are statically enforced.
- [ ] No compatibility modules, package re-exports, or obsolete paths remain.
- [ ] Milestone-coded Python filenames are replaced by stable responsibility
      names.
- [ ] Console, Just, CI, dispatcher, package-data, and documentation paths
      resolve.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just development-dispatch 'just check'` passes.
- [ ] Complete general and ordinary Genesis tiers pass through the dispatcher.
- [ ] Existing qualification results and safety behaviour remain unchanged.
- [ ] Required architecture decision and canonical documentation updates are
      complete.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, coordination risk, deferred work,
      and reviewer focus.
