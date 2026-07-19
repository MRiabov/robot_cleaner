# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces annotation presence and import hygiene in pre-commit and CI; tests remain responsible for executable contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat formatting, linting, annotation, and file-size gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Change-triggered CI runs deterministic affected tests, safety canaries, and retained known failures. The twice-daily authoritative `main` workflow always executes complete tiers without a failure cap, even when the SHA has not changed. Documentation-only changes may skip ordinary Python gates.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.
6. Numeric scene, geometry, collision, terrain, image, and batch-evaluation kernels are high-performance computing code even when their orchestration is Python. Validate and annotate their external contracts, then cross once into contiguous numeric arrays. Hot paths should use structure-of-arrays layouts, NumPy broadcasting, indexed reductions, or an existing native kernel. They must not allocate Pydantic models, repeatedly chase model attributes, rebuild immutable transforms/bounds, or execute scene-scale scalar pair loops. Scalar Python is appropriate for genuinely bounded control sets; a scene-scale exception requires profile evidence and an explicit complexity/memory justification. Engineers are expected to read and maintain vectorized code.
7. Simulator collision and intersection participation are opt-in capabilities, not defaults for scene entities. Rendering, segmentation, semantic-ID, material, normal, edge, bounds, visibility, and camera-framing evidence must use collision-disabled entities unless the test explicitly exercises physical contact, support, dynamics, navigation clearance, or the runtime collision representation itself. A `KinematicEntity` is only an entity/lifecycle choice; it is not proof that collision, SDF, inertia, convex-hull, or contact preprocessing is disabled. Every collision-enabled CI entity must name the physical assertion that requires it and should use the simplest validated primitive or conservative proxy that satisfies that assertion. Environment-rendering portfolios, including native terrain views, default to collision disabled. Dedicated collision evidence may enable only the colliders needed by its stated claim.

Repository CI uses the shared Linux x86_64 pool defined by the
[developer-compute architecture](developer-compute.md): exactly one fixed
four-vCPU/eight-GB OVH slot plus at most four Hetzner burst slots. After the
reviewed `DEVELOPER_COMPUTE_ENABLED=true` cutover, every ordinary CI job carries
`robot-compute` and its execution-profile label. Before cutover it retains the
existing labels for route comparison and rollback. OVH carries
`robot-compute-fixed`; each Hetzner assignment receives a fresh repository JIT
registration. Genesis still depends on general and runs in one sequential
process because another worker would duplicate Torch/Genesis memory and violate
the process-scoped atlas contract. General selections above 100 nodes may use
at most four duration-balanced remote shards. Lightning is a manually selected
fallback, not default CI capacity.

Worker-local disks are disposable L1. Immutable R2 objects are shared L2 for
dependencies, compiled code, Genesis, Quadrants, Numba, scene materialization,
test-selection state, model/data, results, and artifacts. Native reuse requires
exact CPU-feature and toolchain identity. Pull requests and development jobs
may read promoted objects but cannot promote them. Test-selection state is
published only by a complete successful authoritative full-main run.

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

OVH is exactly one execution slot, so its four vCPUs and 8 GB are never split
between concurrent repository jobs. Each Hetzner VM is also one slot. Hosts use
Ubuntu 24.04 x86_64 with the headless EGL/GL runtime and do not grant workflow
steps passwordless `sudo`. Use `scripts/provision_github_actions_host.sh` for
the fixed slot and `scripts/provision_hetzner_worker_image.sh` for the burst
snapshot. JIT material enters workers over stdin; the persistent GitHub key is
an encrypted OVH systemd credential and never enters workers.

Lightning provisioning is retained only for the temporary manual fallback in
[the Lightning guide](../development/lightning-studio.md). Agents must not
select it implicitly or treat its persistent repository registration/cache as
part of the shared-pool acceptance evidence.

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

At 04:17 and 16:17 `Europe/Dublin`, `main-health.yml` executes every required
tier without a failure cap and without consulting a same-SHA marker. General
precedes Genesis. A GitHub-hosted final reporter includes missing, cancelled,
timed-out, worker-loss, infrastructure, and test failures in one machine result.
Independent 05:17/17:17 watchdog runs treat an absent/stuck run or missing
reporter as red. Only complete success refreshes the immutable affected-test
baseline; failures update the known-failure ledger and are not retried into
green. These runs are the authoritative backstop for dynamic imports, external
assets, and dependencies execution coverage may miss. Selective CI must never
be presented as P0 policy qualification or used to alter a qualification
denominator.
