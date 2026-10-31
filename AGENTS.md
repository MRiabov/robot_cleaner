# Repository Agent Instructions

## Mission

The current repository objective is the software-only robotics-policy ladder in
the [software implementation plan](docs/development-plan.md). It has three
cumulative tiers: P0, a simple model-backed baseline that completes at least
`30 %` of `EASY` jobs, or `80 %` of the required panes in `70 %` of them; P1, at
least `60 %` of `STANDARD` jobs; and P2, at least `90 %` of the whole mixed,
frozen, held-out simulated qualification suite. The P2 tier is
the product goal, and the highest tier reached is the result.

The tiers validate runtime behavior, deterministic safety and stability,
simulation integration, autonomous policy, and business-relevant job execution
under passive human supervision, without routine driving, target selection,
alignment confirmation, exception approval, or per-pane completion confirmation.
They do not claim physical readiness or real-world cleaning quality.

## Current Delivery Position

- Simulator migration:
  [simulation ADR 03](docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
  replaces Genesis with MuJoCo as the P0 simulation backend. The decision is
  based on the
  [CPU benchmark](docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md):
  4-7 ms scene compile and 4.5-15x real time with brush contact, against
  Genesis's 99-221 s build and below-real-time stepping.
  - Genesis is frozen. Do no new Genesis feature or optimisation work. It
    remains the runnable reference until the cleaning and navigation acceptance
    passes on MuJoCo.
  - Genesis-produced acceptance evidence is historical; every gate it once
    carried is re-proven on MuJoCo.
  - The migration order is the six steps in
    [the MuJoCo backend](docs/simulation/backend-mujoco.md#migration-order).
    Read "Genesis" in milestone acceptance text as "the P0 simulation backend",
    except where a mechanism-specific gate awaits re-expression.
- Milestones 1–2, M4, and M6 have deterministic runtime/policy foundations. M3
  is reopened under
  [`M3-R1`](docs/simulation/hardware-definition/requirements.md): its adapter
  and mast endpoints exist, but its robot remains a partial placeholder with
  fixed visual-only wheels, invisible support proxies, direct free-base velocity
  writes, and direct mast endpoint assignment. M3 must first model the complete
  articulated robot, then make its represented wheels and working assemblies
  move on the P0 backend, prove the low-resolution compliant brush contact, and
  only then bind those mechanisms to runtime. Genesis is never a mechanism
  acceptance backend for M3
  ([hardware ADR 09](docs/hardware/ADR.md#09-the-robots-mechanism-evidence-comes-from-the-p0-backend)).
  M5's deterministic cleaning policy and M7's boundary/navigation contracts
  remain useful references, but their final acceptance is suspended until
  `M3-R1` and their motion-backed acceptance passes. None of these is evidence
  that a model-backed policy has met the P2 autonomy gate.
- Milestone 8 is in recovery. Its
  [delivery tracker](docs/simulation/scene/README.md) is
  authoritative: no 3D object batch is accepted, and earlier schematic review
  outputs must not be reused as completed Genesis-scene evidence.
- Milestone 9's detailed delivery state belongs in the
  [M9 implementation tracker](docs/simulation/steps/00-end-to-end.md).
  Milestones 9–22 remain the dependency-ordered work from the M8/M9 data
  handoff through model-backed capabilities, integrated reliability remediation,
  and the sealed 90% qualification; the cross-milestone order and later
  execution state belong in the
  [robotic policy execution tracker](docs/policy/architecture.md).

Do not describe deterministic/oracle demos, prototype M8 artifacts, passing
unit tests, or schema-valid stubs as model-backed policy qualification. The P0
gate remains unmet until the frozen-suite result satisfies the documented
denominator and safety requirements.

## Canonical Documents

Read the documents that own the area being changed before editing:

- [Product requirements](docs/prd.md) own product behavior, priorities,
  and acceptance criteria.
- [Software implementation plan](docs/development-plan.md) owns the
  build order, milestone scope, and tactical acceptance gates.
- [Robotic policy architecture](docs/policy/architecture.md) owns
  closed-loop policy state, hierarchy, action proposals, feedback, replanning,
  and paper-capability traceability.
- [Robot runtime architecture](docs/runtime/architecture.md) owns
  runtime state, command authority, safety integration, and hardware-facing
  contracts.
- [Simulation architecture](docs/simulation/architecture.md) owns
  simulator-backend integration (MuJoCo; legacy Genesis), simulation timing,
  scenarios, dynamics, and transfer boundaries.
- [simulation ADR 03](docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
  owns the simulator selection; its
  [benchmark](docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md)
  holds the measured evidence, and [the ledger](docs/todo/README.md) holds the
  remaining migration steps.
- [AI/ML architecture](docs/policy/perception.md) owns model
  proposals, perception, reconstruction, reasoning, and evaluation.
- [Hardware architecture](docs/hardware/architecture.md) owns physical geometry,
  mass, stability inputs, and hardware constraints.
- [MVP software stack](docs/general-architecture/stack.md) owns language and
  tool choices.
- [Software quality standards](docs/general-architecture/testing.md) own
  repository-wide verification expectations.
- [M8 environment delivery tracker](docs/simulation/scene/README.md)
  owns M8's recovery state, build order, and 3D acceptance evidence.
- [M9 implementation tracker](docs/simulation/steps/00-end-to-end.md)
  owns M9's detailed delivery state, order, blockers, and acceptance evidence.
- [M3 robot model and motion remediation](docs/simulation/hardware-definition/requirements.md)
  owns the complete articulated model, wheel/mast movement and compliant-brush
  gates, and downstream M5/M7 reacceptance.
- [Robotic policy execution tracker](docs/policy/architecture.md)
  owns the M9–M22 dependency order, M10–M22 detailed execution state,
  data-adequacy gates, remediation routing, and policy-qualification state.

Put a decision in the narrowest document that owns it. Link to other documents
instead of duplicating their content.

## Before Starting Work

1. Read this file and the documents owning the requested change.
2. Inspect `git status`, the current branch, existing worktrees, and
   repository-local instructions.
3. Keep the primary checkout on `main`.
4. Fetch `origin` and create a feature worktree from the intended remote base.
   Prefer:

   ```bash
   scripts/create_worktree.sh <branch> [base]
   ```

5. Work, test, commit, push, and open the PR from the feature worktree.
6. Confirm the task has an observable outcome, explicit scope, acceptance
   scenarios, and known dependencies. Use
   [the task template](docs/development-principles.md) for substantial work.

Never implement production-bound changes directly in the primary checkout or an
integration branch.

## Required Architecture Boundaries

- Policy and runtime code must not import simulator APIs (`mujoco`, or legacy
  `genesis`). The simulator backend implements simulator-neutral environment
  contracts.
- The simulator backend owns reset, stepping, and simulation time. Policy and
  scenario behavior must not depend on wall-clock progression.
- AI/ML components produce bounded proposals. Deterministic runtime safety
  decides whether a proposal is current, authorized, stable, collision-free, and
  executable.
- Low-confidence, stale, missing, or safety-relevant uncertain inputs fail
  closed.
- Workflow state and physical motion mode are separate dimensions.
- Chassis driving and mast operation are mutually exclusive in v1.
- Semantic boundary inference and deterministic boundary enforcement are
  separate responsibilities. Model or prompt compliance alone never authorizes
  motion.
- Runtime contracts use stable semantic identifiers rather than
  simulator-specific indexes.
- Stochastic tests and scenarios use fixed seeds and record their parameters.
- Structured events, faults, and rejection reason codes are preferred over
  behavior encoded only in formatted log messages.
- The P0 autonomous-success denominator includes every completion-eligible
  frozen qualification attempt, including timeouts, model/provider failures,
  safe autonomous-incomplete outcomes, and missing results. Never rerun, drop,
  relabel, or replace a failed attempt to improve the rate.
- A result below the 90% gate routes through a named reliability-remediation
  batch to the earliest data, model, policy, integration, runtime, scenario, or
  evaluation owner. Do not tune on the sealed qualification suite; a failed
  qualification suite becomes regression data and the next attempt uses a new
  preregistered held-out suite.

## P0 And P2 Boundary

P0 may implement Python contracts, simulated state, deterministic authorization,
fakes, simulator (MuJoCo) adapters, model-worker interfaces, policy behavior,
and evaluation artifacts.

Do not pull these P2 concerns into P0 without an approved scope or architecture
change:

- Physical firmware or motor-controller implementations.
- Raspberry Pi packaging or board-specific integration.
- UART, USB serial, or CAN production transports.
- Native operator applications or production remote-supervisor applications.
- Fleet services, accounts, billing, databases, or subscription infrastructure.
- Hardware-in-the-loop, physical calibration, or formal sim-to-real validation.
- Production CAD-to-dynamics automation.
- Detailed fluid, dirt, streak, or real cleaning-quality simulation.

P0 still models the contracts and failure semantics needed to represent later
physical behavior.

## Implementation Standards

- Use Python 3.12 or later and the tools already selected in `pyproject.toml`.
- Keep production Python explicitly annotated and passing the configured Ruff
  checks.
- Use Pydantic at external, file, configuration, model, simulator, or hardware
  boundaries. Prefer lighter typed structures for trusted internal high-rate
  data.
- Keep source files under the repository size thresholds.
- Do not add a competing formatter, linter, type checker, package manager, task
  runner, validation library, or test runner without a documented stack
  decision.
- Do not pre-create speculative modules. Add a module when its owning behavior
  is implemented.
- Prefer deterministic unit tests for logic, integration tests for delivered
  behavior, and scenario evaluations for policy/model quality.
- Name tests after observable requirements or safety invariants.
- Keep changes within the task scope; do not combine opportunistic refactors
  with feature work.
- Stubs may validate serialization, process, timeout, and failure plumbing only;
  they do not satisfy model-backed perception, reconstruction, reasoning,
  action, or autonomy work.
- Every ML task must name the business hypothesis, material model
  responsibility, model/weight/license provenance, data and splits,
  training/adaptation/checkpoint method, inference compute/latency, actual
  deterministic baseline, a human-expert comparison or an oracle-truth bound
  where a capability can be isolated, ablations, and downstream policy effects.
- When model or policy work reveals inadequate scenes, labels, calibration,
  temporal alignment, trajectories, task truth, or data plumbing, stop the
  downstream work and repair the earliest owning source. Do not filter failures,
  inject oracle truth, hard-code examples, or silently narrow scope to keep the
  current milestone moving.

## CI And Genesis Performance Requirements

The hot-loop policy below applies to every simulator backend; read "the
Genesis loop" as "the simulator step/control/observation loop".

The rules about Genesis lifecycle, the atlas, robot mode, SDF budgets, the
terrain CI proxy, and the execution profile bind only the legacy Genesis tier.
Step 5 of
[the migration order](docs/simulation/backend-mujoco.md#migration-order)
replaces them with MuJoCo-tier rules. Until then, MuJoCo tests follow the
general-tier timeouts and the hot-loop policy. Do not port the atlas, SDF, or
culling machinery to MuJoCo without a measured need.

### Runtime Hot-Loop Policy

- Treat every per-physics-step, per-control-tick, per-frame, per-particle, and
  per-entity loop as high-performance computing code. The Genesis
  step/control/observation loop is the primary P0 hot loop and must remain a
  thin, bounded mechanism-state path; convenience and architectural layering
  do not justify adding complex work to it.
- A hot-loop iteration may apply changed actuator targets, advance the owning
  clock/solver, and collect the minimum coherent measurement required for
  same-tick control or deterministic safety. Batch simulator reads and writes,
  transfer each required tensor to the CPU at most once, and reuse one
  sequence-scoped sample across safety reconciliation and observation building.
  Do not resend unchanged persistent targets.
- Do not run policy/workflow planning, scene-graph traversal, geometry
  reconstruction, broad observation materialization, Pydantic model creation,
  diagnostic aggregation, formatted logging, rendering, frame encoding,
  filesystem/network I/O, or repeated device/host conversion in a hot loop.
  Move such work before or after the stepped action, cache immutable results,
  or sample it at an explicitly justified lower cadence with defined freshness
  and invalidation semantics.
- Deterministic safety remains mandatory; performance work must not delete,
  defer without a bound, or weaken a safety gate. If a required safety signal is
  expensive, define a narrow measured/estimated input and a bounded reducer for
  the hot loop, then perform richer diagnosis outside it. Exact simulator-only
  state must remain qualification/diagnostic truth unless a physically credible
  runtime observation contract exposes an estimate; do not make application
  safety depend on a Genesis oracle merely because it is available.
- Any new operation proposed for a hot loop needs profile or benchmark evidence
  for its frequency, wall time, synchronization/device-transfer count, and
  allocation behavior. Add focused regression coverage that counts expensive
  simulator reads/writes or bounds representative step time when practical.
  Measure scene build, reset/settle, stepped workflow, rendering/encoding, and
  total wall time separately so setup or I/O cannot hide a loop regression.
- Prefer a two-rate design: a minimal fixed-rate mechanism/safety loop and
  slower event-driven policy, telemetry, diagnostics, and evidence paths.
  Cross-rate data must carry simulation sequence/time, validity, freshness, and
  fail-closed semantics. Wall-clock timing must not determine simulation or
  policy behavior.
- Genesis uses the `development` execution profile by default: physics and
  controller preparation remain at 100 Hz while the exact simulator-only
  elastic-mast diagnostic is sampled at 10 Hz. Production, qualification, and
  elastic-evidence workflows must select the explicit `production` profile to
  retain every-tick diagnostic sampling. Do not infer this profile from an
  ambient environment variable.
- Development renders run locally with the existing `render-*` recipes; there is
  no remote render offload. Development render artifacts stay separate from
  focused local tests and canonical qualification evidence.
- Large imported source packages and reviewed decimated GLB/texture/USD outputs
  belong in the private R2 development asset store, not Git history and not
  ad-hoc worktree-to-worktree copies. Follow
  [the R2 asset-store guide](docs/infrastructure/assets.md): publish
  through a Git-tracked content-addressed lock manifest and fetch explicitly
  into ignored `data/`. Runtime and ordinary tests must never fetch R2
  implicitly.
- Only publish license/provenance-reviewed asset families. Poly Haven and
  individually verified CC0 BlendKit assets retain their provider ID, source
  URI/revision, license, source hash, and deterministic derivation revision.
  Never publish provider catalog mirrors, rejected review outputs, signed URLs,
  credentials, or caches. R2 credentials remain in ignored `.env.r2`, and CI
  never reads them.
- `tests/general` is simulator-neutral unit and integration coverage. It must
  not import or initialize Genesis, generate or mesh Genesis terrain, construct
  or build a scene, step simulation, render, or perform global Genesis teardown.
  Put such tests in the Genesis tier and preserve the static boundary gate.
- Ordinary Genesis and rendering tests run in one sequential pytest process and
  one process-scoped atlas. The complete compatible selection must perform
  exactly one `genesis.init()`, one `genesis.Scene(...)`, one `Scene.build()`,
  and one final teardown. Do not create another scene, split rendering into a
  second process, or move compatible coverage to qualification to evade this
  lifecycle budget.
- Every selected test contributes only the scene entities and capabilities its
  assertion requires. Collision, SDF, inertia, convex decomposition, rigid
  contact, and solver participation are opt-in costs, never incidental defaults.
  Rendering, segmentation, semantic IDs, materials, normals, edges, bounds,
  visibility, and camera framing use collision-disabled entities.
- `KinematicEntity` means visualization-only lifecycle participation; it does
  not by itself authorize collision preprocessing. Set `collision=False`
  explicitly for visual entities and verify that their morph cannot enter the
  rigid solver.
- Robot tests use the single canonical `robot` atlas slot and declare
  `genesis_robot_mode("visual")` or `genesis_robot_mode("rigid")`. A render-only
  selection builds one non-colliding kinematic URDF. Any wheel, mast, support,
  contact, or rigid-state assertion upgrades that same slot to one articulated
  rigid URDF, which rendering must reuse. Never build both representations or
  one robot per adapter/scenario.
- Rigid mode is justified only by a named physical assertion. Retain the
  minimal colliders required for that assertion and prefer primitive or
  conservative proxy collision geometry. Visual housings, panes, terrain
  decoration, and diagnostic colour overlays remain non-colliding.
- Ordinary CI uses an endpoint-preserving 16-by-16 terrain grid and a 16-cubed
  auxiliary SDF. This is a deliberate low-cost CI proxy, not authoritative
  terrain evidence. Exact accepted heightfields remain mandatory for explicit
  terrain qualification and production/evidence commands. Never let an
  ordinary test artifact claim that the CI proxy proves exact-resolution
  terrain contact or visual fidelity.
- Any non-terrain collider exceeding 50,000 SDF faces or using the Genesis
  default 128³ lattice needs an explicit build-time/memory budget and a focused
  regression test before entering ordinary CI.
- Ordinary-CI rigid robot links and collision-evidence meshes must set an
  explicit measured SDF resolution; never inherit Genesis's 128³ default by
  omission. Reusing a rigid entity does not make its first-build preprocessing
  free.
- Atlas blueprints that consume the same deterministic immutable scene
  specification must share one process-local materialization. Do not regenerate
  terrain, topology, exported stages, or prepared assets independently for
  shaded, collision, semantic, or diagnostic slots when their source digest is
  identical.
- Numeric scene-scale hot paths follow the vectorization rule in
  [software quality standards](docs/general-architecture/testing.md): cross once
  into contiguous arrays and avoid Python object-pair loops or per-entity model
  allocation.
- The shared four-vCPU/eight-GB CI host runs general before Genesis; do not
  remove that dependency or overlap their compute-heavy phases. Keep xdist
  disabled for Genesis. General pytest phases have a 30-second timeout.
  Ordinary Genesis test functions have a 30-second function-only timeout; the
  sole process-scoped atlas initialization, assembly, and build has its own
  180-second hard deadline and stable `GENESIS_CI_ATLAS_TIMEOUT` reason. Do not
  charge atlas construction to the first test or raise either budget to hide
  expensive setup. CI reports every phase above 60 seconds.
- Before pushing a Genesis/CI change, run the lifecycle AST gate and the focused
  affected tests locally; canonical GitHub CI remains the merge authority.
  Report scene setup/build time, total duration, and peak RSS when a focused
  measurement alters entity materialization or solver participation.

## Verification

Run the local gates with `just check` and at most 100 focused simulator-neutral
tests as `uv run --locked --extra render pytest -q <test-file-or-node>`. Broader
general selections, the environment-generation tier, and CPU ML work run in
GitHub Actions on the hosted `ubuntu-latest` runner; no runner pool, provider
account, or dispatch wrapper is involved.

Before committing a completed batch, run:

```bash
just check
uv run --locked --extra render pytest -q <test-file-or-node>
```

Do not run the complete `just test-general` or `just ci` suite on a developer
laptop during ordinary agent work; pushes let canonical CI execute the full
approximately 550-test validation.

Every implementation PR must include:

- Tests for successful behavior and meaningful failure paths.
- The exact validation commands run.
- Documentation updates when behavior, contracts, architecture, configuration,
  or operating assumptions change.
- Reproducible seeds and parameter or model revisions for stochastic scenario
  results.
- An executable demonstration or evaluation artifact when the milestone requires
  one.

## Documentation And Decisions

Update canonical documentation when shipped behavior changes it. Record a
numbered entry in the owning area's `ADR.md`, in
[the decision format](docs/docs-conventions.md#decisions), when a consequential
choice affects contracts, coordinate frames, formats, numerical conventions,
dependencies, or multiple later milestones.

Do not create a decision record for ordinary local implementation choices.

Stop and request direction when required work would:

- Change a product requirement or milestone acceptance criterion.
- Cross the documented P0/P2 boundary.
- Weaken a deterministic safety invariant.
- Introduce a new major framework, service, model provider, or deployment
  boundary.
- Select between consequential alternatives for which the architecture
  deliberately defines a decision gate.
- Require secrets, external authority, physical hardware, or production data not
  already supplied.

## Git And Pull Requests

- Use one feature branch and worktree per coherent changeset.
- Start from `origin/main` unless a task explicitly identifies a dependent
  feature branch.
- Keep dependent PRs visibly linked and state their merge order.
- Commit completed batches with concise messages matching repository history.
- Never commit `.env` files, credentials, virtual environments, dependency
  trees, caches, generated simulation output, model weights, or runtime state.
- Use the pull request template and identify requirements, validation,
  artifacts, deferred work, and reviewer focus.
- A task is not complete merely because code was generated; required checks and
  acceptance behavior must pass.
