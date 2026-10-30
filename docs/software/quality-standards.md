# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces
   annotation presence and import hygiene in pre-commit and CI, and Pyrefly
   checks that the annotated types fit; tests remain responsible for executable
   contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage;
   model quality is validated through capability-specific evals rather than line
   coverage.
3. Python files should remain under 800 lines; the required pre-commit hook
   warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for
   generated or vendored files.
4. CI must repeat formatting, linting, annotation, type-compatibility, and
   file-size gates for every change that could affect the implementation, so
   bypassed local hooks cannot merge non-compliant code. Change-triggered CI
   runs affected tests and known failures from a compatible testmon cache; a
   cache miss runs the complete selected tier. Every push to `main` runs every
   tier and refreshes the cache. Documentation-only changes may skip Python
   gates.
5. New code should not introduce competing tools for an already selected
   responsibility without an explicit stack decision.
6. Numeric scene, geometry, collision, terrain, image, and batch-evaluation
   kernels are high-performance computing code even when their orchestration is
   Python. Validate and annotate their external contracts, then cross once into
   contiguous numeric arrays. Hot paths should use structure-of-arrays layouts,
   NumPy broadcasting, indexed reductions, or an existing native kernel. They
   must not allocate Pydantic models, repeatedly chase model attributes, rebuild
   immutable transforms/bounds, or execute scene-scale scalar pair loops. Scalar
   Python is appropriate for genuinely bounded control sets; a scene-scale
   exception requires profile evidence and an explicit complexity/memory
   justification. Engineers are expected to read and maintain vectorized code.
7. Simulator collision and intersection participation are opt-in capabilities,
   not defaults for scene entities. Rendering, segmentation, semantic-ID,
   material, normal, edge, bounds, visibility, and camera-framing evidence must
   use collision-disabled entities unless the test explicitly exercises physical
   contact, support, dynamics, navigation clearance, or the runtime collision
   representation itself. A `KinematicEntity` is only an entity/lifecycle
   choice; it is not proof that collision, SDF, inertia, convex-hull, or contact
   preprocessing is disabled. Every collision-enabled CI entity must name the
   physical assertion that requires it and should use the simplest validated
   primitive or conservative proxy that satisfies that assertion.
   Environment-rendering portfolios, including native terrain views, default to
   collision disabled. Dedicated collision evidence may enable only the
   colliders needed by its stated claim.
8. Python implementation modules must live below a named responsibility
   subpackage rather than directly in an architectural package root. Internal
   imports name leaf modules instead of relying on package re-exports, and
   implementation filenames describe stable responsibilities rather than
   delivery milestones. The static package-layout and dependency tests enforce
   the inward dependency graph accepted in
   [general-architecture ADR 02](../general-architecture/ADR.md#02-python-packages-are-named-by-responsibility).
9. Source and test folders must expose bounded responsibility ownership that CI
   can route directly. A domain-owned directory should map to one downstream
   suite; narrowly named shared-contract directories may map to multiple suites
   explicitly. Do not create mixed folders or files that require broad catch-all
   triggers, historical milestone knowledge, or test-name inspection to decide
   which expensive tier owns a change. Folder-layout reviews must consider the
   resulting CI selection and feedback cost alongside dependency direction and
   runtime cohesion.
10. Markdown outside `plans/` is formatted by rumdl at 80 columns. The
    pre-commit hook fixes staged files with `uv run --locked rumdl check --fix`;
    the gate is `uv run --locked rumdl check .`, run by `just lint` and the CI
    `quality` job.

Repository CI uses a lightweight OVH planner and persistent Salad-hosted GitHub
runners, each with eight vCPU and 16 GB RAM. OVH does not execute heavy
commands. GitHub Actions is the only scheduler and terminal-result authority.
Workers use ordinary exact-revision checkout; only dirty or unpushed development
state uses a deterministic overlay. General is one responsibility-owned job
rather than arbitrary numeric shards. After general succeeds, environment
generation, non-robot Genesis, and robotics run as independently owned
responsibility lanes. Each Genesis-owning lane receives one worker because its
process-global tests share a sequential group and a second process would
duplicate Torch and Genesis memory without parallelizing the gate. Workers use a
read-only lockfile-pinned environment plus disposable local caches. Caches are
not shared between workers; R2 carries overlays and evidence, not executable
caches.

General is the first universal test gate and must remain the fast feedback path:
a warm affected run should normally complete in less than three minutes and must
target no more than five minutes. Expensive domain suites start only after
general succeeds, then fan out concurrently on separate bounded jobs.
Environment generation, non-robot Genesis, and robotics are the first such
lanes; future ML or other specialized suites follow the same shape rather than
extending general or forming one serial expensive chain. Physical robot
assertions do not share an atlas with environment and geometry cases because
solver state can couple their numeric outcomes even when every test resets its
declared slot.

Parallel execution does not permit overlapping ownership. Every ordinary test
node belongs to exactly one tier, and every downstream tier has an explicit path
manifest covering only the code, tests, configuration, and scripts it owns. A
domain-exclusive change must not trigger an unrelated suite. Shared foundations
may intentionally select multiple downstream suites, while workflow, dependency,
pytest-infrastructure, manual-full, and authoritative-health changes select all
tiers. Every new or changed route needs positive owner tests and negative tests
for each adjacent domain; catch-all routing is not acceptable because it
silently turns selective CI back into full CI. Each fan-out lane also owns a
fixed worker, timeout, memory, lifecycle, and artifact budget so concurrent jobs
cannot borrow capacity or duplicate another tier's setup to hide a regression.

Folder structure is therefore part of CI architecture, not only code style.
Production packages, tests, configuration, and scripts should use parallel
responsibility names where practical so the planner can route a changed prefix
without reconstructing dependencies from imports. New mixed-responsibility
folders must be split before adding another downstream lane; shared primitives
belong in a deliberately narrow shared folder with explicit multi-tier routing.
This is a design-time requirement because CI commonly accounts for a material
part of the development loop—often roughly half of elapsed implementation
feedback—and an ambiguous directory can impose expensive false triggers on
every later change.

The general tier means simulator-neutral unit and integration tests. It must
not initialize Genesis or invoke Genesis terrain generation/meshing, scene
construction, build, stepping, rendering, or global teardown indirectly from
an unmarked test. Tests that exercise those operations belong to the Genesis
tier even when their assertion concerns a neutral output. Tests that require
independent scene construction or incompatible scene-level solver options
belong to explicit Genesis qualification. Directory placement alone does not
define the tier; markers and the static lifecycle/boundary gate do.

The environment-generation tier is also simulator-neutral, but owns every test
that instantiates the complete residential scene generator, compiles a complete
generated scene, or validates a complete generated corpus. Pure scene models,
topology sampling, geometry kernels, validators, and safety contracts stay in
general. Environment generation runs without testmon on four workers: line
tracing nearly doubles its CPU-bound scene construction and pushes tests past
the 30-second budget. General uses testmon, which tracks only executed Python,
so a pull request that changes anything other than Python or Markdown (data,
configuration, assets, dependencies, or workflows) runs it in full.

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

The worker image must provide Ubuntu 24.04, the complete locked Python
environment, Genesis prerequisites, `just`, and the checksum-pinned native
queue bridge. It runs as an unprivileged numeric user. Workers receive no
GitHub or durable provider credential and do not expose a public listener.

Change-triggered CI targets five minutes with a warm per-worker affected-test
cache. `pytest-testmon` records executed-code dependencies separately for the
general and Genesis tiers and reruns recorded failures. Environment generation
always runs its complete selected tier. The database lives in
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
warm affected general job normally targets three minutes and must remain
below the five-minute feedback target on the Salad pool. CI
reports every setup, call, or teardown phase
lasting at least sixty seconds. Increasing a timeout is not the default remedy.

Change-triggered rendering runs only for rendering-owned tests, the Genesis
rendering implementation, or the render command. Geometry, simulator assets,
robot definitions, non-rendering tests, dependencies, and CI configuration do
not trigger this specialized visual-regression gate; their rendering impact is
covered by the conditional daily full suite.

At 04:17 and 16:17 `Europe/Dublin`, authoritative main health runs quality,
general, environment generation, and Genesis without a failure cap. A separate
reporter and one-hour-later watchdog treat missing, stuck, cancelled, timed-out,
incomplete, or unreported tiers as red. These runs are the backstop for cache
misses and dependencies that affected selection may not observe. The five-minute
target does not apply to cold allocation or authoritative full health. Selective
CI must never be presented as P0 policy qualification or used to alter a
qualification denominator.
