# Test Tiers

- `general/` contains deterministic runtime, safety, telemetry, and repository-tooling tests. This tier runs on every pull request.
- `genesis/` tests the public adapter behavior owned by `src/robot_cleaner/simulation/genesis/`. That production package, this test folder, and shared dependency/CI inputs are the complete expensive-job trigger boundary; xdist keeps the tests in one sequential worker group.
- `rendering/` owns future image, camera, and visual-regression tests. Rendering requires its own conditional CI tier before executable tests are added here; it must not be folded into the always-on general gate or the dynamics-focused Genesis gate by default.

Place a test in the narrowest tier that owns its expensive runtime dependencies. Shared simulator-neutral logic and static boundary enforcement belong in `general/`; importing Genesis APIs makes a test part of `genesis/`. Direct third-party Genesis imports are forbidden outside `src/robot_cleaner/simulation/genesis/`.
