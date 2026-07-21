# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces annotation presence and import hygiene in pre-commit and CI; tests remain responsible for executable contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat formatting, linting, annotation, and file-size gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Change-triggered CI runs affected tests and known failures from a compatible testmon cache; a cache miss runs the complete selected tier. Twice-daily `main` health runs every tier. Documentation-only changes may skip Python gates.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.
6. Numeric scene, geometry, collision, terrain, image, and batch-evaluation kernels are high-performance computing code even when their orchestration is Python. Validate and annotate their external contracts, then cross once into contiguous numeric arrays. Hot paths should use structure-of-arrays layouts, NumPy broadcasting, indexed reductions, or an existing native kernel. They must not allocate Pydantic models, repeatedly chase model attributes, rebuild immutable transforms/bounds, or execute scene-scale scalar pair loops. Scalar Python is appropriate for genuinely bounded control sets; a scene-scale exception requires profile evidence and an explicit complexity/memory justification. Engineers are expected to read and maintain vectorized code.
7. Simulator collision and intersection participation are opt-in capabilities, not defaults for scene entities. Rendering, segmentation, semantic-ID, material, normal, edge, bounds, visibility, and camera-framing evidence must use collision-disabled entities unless the test explicitly exercises physical contact, support, dynamics, navigation clearance, or the runtime collision representation itself. A `KinematicEntity` is only an entity/lifecycle choice; it is not proof that collision, SDF, inertia, convex-hull, or contact preprocessing is disabled. Every collision-enabled CI entity must name the physical assertion that requires it and should use the simplest validated primitive or conservative proxy that satisfies that assertion. Environment-rendering portfolios, including native terrain views, default to collision disabled. Dedicated collision evidence may enable only the colliders needed by its stated claim.
8. Python implementation modules must live below a named responsibility subpackage rather than directly in an architectural package root. Internal imports name leaf modules instead of relying on package re-exports, and implementation filenames describe stable responsibilities rather than delivery milestones. The static package-layout and dependency tests enforce the inward dependency graph accepted in [decision 0014](../decisions/0014-python-package-ownership-boundaries.md).

Repository CI uses standard ephemeral GitHub Actions runners hosted in separate
Salad A/B groups, each with eight vCPU and 16 GB RAM. OVH runners perform only
planning, content-addressed image resolution, lifecycle serialization, and
health reporting. Static quality and selective general are direct jobs; full
general is a four-job duration-balanced matrix. Genesis starts only after
general succeeds. Native Salad queues remain separate and serve dirty/unpushed
development state and renders through deterministic overlays. Genesis receives
one runner because its process-global tests
share a sequential group and a second process would duplicate Torch and Genesis
memory without parallelizing the gate. Workers use a read-only lockfile-pinned
environment plus disposable local caches. Caches are not shared between
workers; R2 carries overlays and evidence, not executable caches.

The general tier means simulator-neutral unit and integration tests. It must
not initialize Genesis or invoke Genesis terrain generation/meshing, scene
construction, build, stepping, rendering, or global teardown indirectly from
an unmarked test. Tests that exercise those operations belong to the Genesis
tier even when their assertion concerns a neutral output. Tests that require
independent scene construction or incompatible scene-level solver options
belong to explicit Genesis qualification. Directory placement alone does not
define the tier; markers and the static lifecycle/boundary gate do.

The ordinary Genesis atlas applies the same opt-in rule at slot registration.
A selected render/materialization slot must not contribute colliders merely
because the production asset can collide or because the simulator enables
collision by default. Its blueprint disables collision explicitly unless a
selected test performs a named physical assertion against that entity. Visual
and semantic passes may colour or label declared collision roles without
building their physical collision representation. Tests that genuinely prove
contact, support, rigid dynamics, terrain traversal, or collision-proxy parity
retain the necessary colliders and document that requirement.

Robot tests use one canonical atlas slot and must declare either `visual` or
`rigid` capability. Visual-only selection uses one collision-disabled
kinematic robot. Selection containing a physical assertion uses one
articulated rigid robot, and visual tests reuse it; the suite must not build a
second robot for another adapter, scenario, or camera portfolio. `rigid` is
reserved for assertions over wheel-ground propulsion, articulated motion,
support/contact, or rigid simulator state. A CI-specific behavior flag is not
an acceptable substitute for this explicit test capability because local and
CI execution must exercise the same scene assembly.

Collision evidence must bound source and derived preprocessing according to
the tier's claim. Exact terrain qualification and production/evidence commands
retain the accepted heightfield. Ordinary CI instead uses an explicit
endpoint-preserving 16-by-16 terrain proxy with a 16-cubed SDF because its
terrain cases assert lifecycle, binding, and coarse collision participation,
not exact-resolution contact or visual fidelity. CI artifacts must identify
that proxy and must not be presented as authoritative terrain evidence. New
ordinary-CI non-terrain colliders above 50,000 SDF faces or using a 128-cubed
lattice require measured build-time and peak-memory evidence plus a focused
regression assertion. Increasing the per-test timeout is not an accepted
preprocessing strategy. Ordinary-CI robot links and small
collision-evidence meshes likewise set an explicit measured SDF bound rather
than inheriting the simulator default. The ordinary-CI articulated robot uses
a 16-cubed SDF lattice; its full wheel, articulation, support, and contact
acceptance still runs, while qualification and retained review commands keep
their authored collision fidelity. Deterministic immutable scene inputs are
materialized once per pytest process and reused by every selected blueprint
with the same content identity; a shared live scene does not justify repeated
Python terrain generation, stage export, or asset preparation before its sole
build.

The canonical runner image must provide Ubuntu 24.04, the complete locked
Python environment, Genesis prerequisites, `just`, and a checksum-pinned GitHub
runner with updates disabled. It runs as an unprivileged numeric user and
registers ephemerally for one job. The supervisor removes its repository-scoped
runner-management PAT before the job process exists; repository jobs receive no
durable provider credential. Native-queue workers retain their separate pinned
bridge and read-only Git source contract.

Change-triggered CI targets one to three minutes for a warm selective change,
with image rollout reported separately, and uses a per-runner affected-test
cache. `pytest-testmon` records executed-code dependencies separately for the
general and Genesis tiers and reruns recorded failures. The database lives in
the worker's disposable L1 cache and is linked into each fresh worktree. A cold
worker or missing database safely runs the complete selected tier. Immutable
cross-worker baseline promotion remains deferred and must not be claimed.

General pytest setup, call, and teardown phases have a 30-second timeout.
Ordinary Genesis uses the same 30-second limit for test functions with
`timeout_func_only=true`; its one process-scoped atlas initialization, assembly,
and build is not charged to the first collected test and instead has an
independent 180-second signal deadline with the stable
`GENESIS_CI_ATLAS_TIMEOUT` reason. Qualification and performance recipes own
separate measured limits. These are failure-containment ceilings, not accepted
runtimes: ordinary unit tests should normally finish in milliseconds,
integration tests in seconds, affected feedback targets five minutes, and a
warm complete general fan-out targets five minutes on the Salad pool. CI
reports every setup, call, or teardown phase
lasting at least sixty seconds. Increasing a timeout is not the default remedy.

Change-triggered rendering runs only for rendering-owned tests, the Genesis
rendering implementation, or the render command. Geometry, simulator assets,
robot definitions, non-rendering tests, dependencies, and CI configuration do
not trigger this specialized visual-regression gate; their rendering impact is
covered by the conditional daily full suite.

At 04:17 and 16:17 `Europe/Dublin`, authoritative main health runs every
general and Genesis test without a failure cap. A separate reporter and
one-hour-later watchdog treat missing, stuck, cancelled, timed-out, incomplete,
or unreported tiers as red. These runs are the backstop for cache misses and
dependencies that affected selection may not observe.
The five-minute target does not apply to cold allocation or authoritative full
health. Selective CI must never be presented as P0 policy qualification or used
to alter a qualification denominator.
