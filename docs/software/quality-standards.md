# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces annotation presence and import hygiene in pre-commit and CI; tests remain responsible for executable contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat formatting, linting, annotation, and file-size gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Change-triggered CI must run tests affected by the change plus failures recorded by the same affected-test cache and stop each pytest tier after its first failure; a daily run must execute every test tier without that failure cap when `main` has advanced since its last completed daily attempt. Documentation-only changes may skip Python gates.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.
6. Numeric scene, geometry, collision, terrain, image, and batch-evaluation kernels are high-performance computing code even when their orchestration is Python. Validate and annotate their external contracts, then cross once into contiguous numeric arrays. Hot paths should use structure-of-arrays layouts, NumPy broadcasting, indexed reductions, or an existing native kernel. They must not allocate Pydantic models, repeatedly chase model attributes, rebuild immutable transforms/bounds, or execute scene-scale scalar pair loops. Scalar Python is appropriate for genuinely bounded control sets; a scene-scale exception requires profile evidence and an explicit complexity/memory justification. Engineers are expected to read and maintain vectorized code.
7. Simulator collision and intersection participation are opt-in capabilities, not defaults for scene entities. Rendering, segmentation, semantic-ID, material, normal, edge, bounds, visibility, and camera-framing evidence must use collision-disabled entities unless the test explicitly exercises physical contact, support, dynamics, navigation clearance, or the runtime collision representation itself. A `KinematicEntity` is only an entity/lifecycle choice; it is not proof that collision, SDF, inertia, convex-hull, or contact preprocessing is disabled. Every collision-enabled CI entity must name the physical assertion that requires it and should use the simplest validated primitive or conservative proxy that satisfies that assertion. Environment-rendering portfolios, including native terrain views, default to collision disabled. Dedicated collision evidence may enable only the colliders needed by its stated claim.

Repository CI executes across two persistent, repository-scoped Linux x86_64
runners sharing one four-vCPU, 8 GB OVH host and up to three ordinary-only
listeners, each on an independent four-vCPU Lightning Studio. Every listener carries the
`robot-ci` label. The OVH ordinary listener and all Lightning listeners carry
`robot-ci-ordinary`; Lightning additionally carries `robot-ci-lightning`.
Exactly one OVH listener carries `robot-ci-genesis`; both Genesis integration
and rendering jobs require that label, so Lightning cannot accept them and the
repository runs at most one Genesis-initializing job at a time. When Genesis
work is selected, static quality and general tests require the ordinary label
so they cannot occupy the Genesis runner. The Genesis job also depends on
completion of its workflow's general job: the two OVH services share one host,
so those compute-heavy phases must not overlap there. OVH ordinary jobs receive
two xdist workers. Each independent Lightning ordinary machine receives four,
one for each vCPU. Genesis jobs receive one because
their process-global tests already share a sequential xdist group and another
worker would duplicate Torch and Genesis memory without parallelizing the gate.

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

The OVH services do not receive independent CPU or memory cgroup ceilings. A
lone job may use all four OVH vCPUs and the RAM not required by the operating
system; when both services are active, Linux schedules them against the shared
machine. Each Lightning listener owns its Studio machine allocation; listeners
must not be co-located to simulate independent overflow capacity. The
dedicated OVH host's 8 GB RAM and
host-level swap form one shared pool, so the serialized Genesis job may use the
memory that the concurrently running ordinary job does not need. The host must
provide Ubuntu 24.04, `git`, `curl`, `jq`, and the headless `libegl1`, `libgl1`,
and `libxrender1` runtimes before accepting jobs; workflow jobs do not have
passwordless `sudo`. Use
`scripts/provision_github_actions_host.sh` to reproduce this host contract.
Registration tokens are short-lived secrets supplied over standard input and
are never stored in repository configuration.

Lightning listeners use
`scripts/provision_lightning_github_runners.sh`, persist repository-scoped
runner credentials inside its Studio, and restart through its managed on-start
hook. Each listener has a persistent runner-local `uv` cache and project
environment beneath its Actions tool directory. Lightning dependency state
stays at the edge instead of passing through GitHub's cache service, and
concurrent package preparation cannot corrupt a shared archive. They are an
accepted execution environment only for static quality and
simulator-neutral general tests. Manual development dispatch and GitHub Actions
do not share a cross-system CPU lock; do not dispatch development work onto a
Studio whose CI listener is busy. If Lightning is offline, GitHub retains required jobs
in its queue for another matching ordinary listener.

Change-triggered CI targets five minutes with a warm affected-test cache.
`pytest-testmon` records executed-code dependencies separately for the general
and Genesis tiers and always reruns tests that failed in the restored database.
Its state is cached first by pull request or branch and then restored from the
latest default-branch baseline. A missing database runs the complete selected
tier to build one. Dependency, workflow, task-runner, and simulator-asset
changes also force the relevant complete tier because those inputs can alter
execution outside Python coverage tracking. Pull-request and push runs apply
`--maxfail=1` independently to the general and Genesis tiers, including when
one of those broad changes forces a complete tier. Local verification is not
failure-capped.

General pytest setup, call, and teardown phases have a 30-second timeout.
Ordinary Genesis uses the same 30-second limit for test functions with
`timeout_func_only=true`; its one process-scoped atlas initialization, assembly,
and build is not charged to the first collected test and instead has an
independent 180-second signal deadline with the stable
`GENESIS_CI_ATLAS_TIMEOUT` reason. Qualification and performance recipes own
separate measured limits. These are failure-containment ceilings, not accepted
runtimes: ordinary unit tests should normally finish in milliseconds,
integration tests in seconds, affected feedback targets five minutes, and a
warm complete general workflow must finish within fifteen minutes on the
four-vCPU/eight-GB runner. CI reports every setup, call, or teardown phase
lasting at least sixty seconds. Increasing a timeout is not the default remedy.

Change-triggered rendering runs only for rendering-owned tests, the Genesis
rendering implementation, or the render command. Geometry, simulator assets,
robot definitions, non-rendering tests, dependencies, and CI configuration do
not trigger this specialized visual-regression gate; their rendering impact is
covered by the conditional daily full suite.

At 14:00 `Europe/Dublin`, scheduled CI compares the current default-branch SHA
with a completion marker for the last daily attempt. An unchanged SHA consumes
only the short preflight job and skips all quality and test jobs. A changed SHA
runs every general, Genesis, and rendering test without a failure cap while
refreshing affected-test data. Ordinary test failures still mark the attempt
complete; cancellation or timeout does not, so an interrupted unchanged SHA is
retried the next day. A manually dispatched full run always executes and does
not create or consult the daily marker. These full runs are the authoritative
backstop for dynamic imports, external assets, and other dependencies that
execution coverage may not observe. The five-minute target does not apply to a
cold cache, a forced-full change, the daily run, or a large inherited failure
set. Selective CI must never be presented as P0 policy qualification or used to
alter a qualification denominator.
