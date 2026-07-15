# Test Tiers

- `general/` contains deterministic runtime, safety, telemetry, and repository-tooling tests. This tier runs on every pull request.
- `genesis/` tests the public adapter behavior owned by `src/robot_cleaner/simulation/genesis/`. Compatible cases register `genesis_case` slots and run sequentially in one process-scoped scene atlas with exactly one initialization, scene construction, build, and teardown.
- `rendering/` owns camera and visual-regression assertions and runs in the same ordinary Genesis process and atlas. It does not own a second scene build.

Place a test in the narrowest tier that owns its expensive runtime dependencies. Shared simulator-neutral logic and static boundary enforcement belong in `general/`; importing Genesis APIs makes a test part of `genesis/`. Direct project or third-party Genesis imports, Genesis markers, and dynamic Genesis imports are forbidden under `general/`. `genesis_qualification` is limited to assertions whose purpose is independent construction or incompatible scene-level solver behavior; run those explicitly with `just test-genesis-qualification`.

Until the deferred functional folder reorganization, `general_test_paths` in the Justfile explicitly includes the neutral contract cases that still live under `tests/genesis/`. Only individually marked real-scene, adapter-materialization, and explicit qualification cases in those mixed files belong to the sequential Genesis tier.
