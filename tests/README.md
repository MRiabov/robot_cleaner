# Test Tiers

- `general/` contains deterministic runtime, safety, telemetry, and repository-tooling tests. This tier runs on every pull request.
- `genesis/` tests the public adapter behavior owned by `src/robot_cleaner/simulation/genesis/`. That production package, this test folder, and shared dependency/CI inputs are the complete expensive-job trigger boundary; xdist keeps the tests in one sequential worker group.
- `rendering/` owns camera and visual-regression tests. Its separately cached CI job runs only when rendering code, robot visual assets, the render script, rendering tests, or shared dependency/CI inputs change.

Place a test in the narrowest tier that owns its expensive runtime dependencies. Shared simulator-neutral logic and static boundary enforcement belong in `general/`; importing Genesis APIs makes a test part of `genesis/`. Direct third-party Genesis imports are forbidden outside `src/robot_cleaner/simulation/genesis/`.
