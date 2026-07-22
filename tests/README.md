# Test Tiers

- `general/` contains fast deterministic runtime, safety, telemetry, scene-model,
  geometry-kernel, validator, and repository-tooling tests. This tier runs for
  every code pull request.
- `environment_generation/` constructs or compiles complete simulator-neutral
  residential scenes and validates complete generated corpora. It runs as one
  four-worker job, without testmon, for environment-owned paths, explicit full
  runs, and twice-daily main health.
- `genesis/` tests the public adapter behavior owned by `src/robot_cleaner/simulation/genesis/`. Compatible cases register `genesis_case` slots and run sequentially in one process-scoped scene atlas with exactly one initialization, scene construction, build, and teardown.
- `rendering/` owns camera and visual-regression assertions and runs in the same ordinary Genesis process and atlas. It does not own a second scene build.

General is the universal fast gate: a warm affected run should normally finish
within three minutes and must target five minutes or less. After it succeeds,
selected expensive suites fan out in parallel. Their wall-clock execution may
overlap, but their test nodes and domain-only path triggers must not. Shared
foundation paths and authoritative full runs are the explicit multi-tier
exceptions. Adding a tier requires positive routing tests for its owned paths,
negative routing tests for adjacent domains, and explicit worker, timeout,
lifecycle, and artifact budgets.

The directory is the primary tier-ownership signal. Keep ordinary test files
under the folder for the one suite that executes them, and mirror production
responsibility boundaries where practical. Do not add new mixed files whose
ordinary test nodes are divided between tiers by markers or test names. Put
reusable helpers in support modules without collected test nodes, and give
genuinely shared production contracts a narrow shared path whose intentional
multi-tier routing is covered by planner tests. This layout makes CI selection
obvious during design and prevents false expensive triggers as ML, robotics,
and other suites are introduced.

Place a test in the narrowest tier that owns its expensive runtime dependencies.
Shared simulator-neutral logic and static boundary enforcement belong in
`general/`; importing or instantiating `ResidentialSceneGenerator` belongs in
`environment_generation/`; importing Genesis APIs makes a test part of
`genesis/`. Direct project or third-party Genesis imports, Genesis markers, and
dynamic Genesis imports are forbidden under both simulator-neutral directories.
`genesis_qualification` is limited to assertions whose purpose is independent
construction or incompatible scene-level solver behavior; run those explicitly
with `just test-genesis-qualification`.

Until the deferred functional folder reorganization, the Justfile explicitly
includes neutral adapter/compiler contract cases that still live under
`tests/genesis/` in either `general_test_paths` or
`environment_generation_test_paths`. Complete-scene cases join environment
generation; only individually marked real-scene, adapter-materialization, and
explicit qualification cases belong to the sequential Genesis tier.
