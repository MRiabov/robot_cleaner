# Test Tiers

- `general/` contains deterministic runtime, safety, telemetry, and repository-tooling tests. This tier runs on every pull request.
- `genesis/` contains dependency and integration tests that import or initialize Genesis. CI runs this tier only when its documented dependency boundary changes, and xdist keeps it in one sequential worker group.
- `rendering/` owns future image, camera, and visual-regression tests. Rendering requires its own conditional CI tier before executable tests are added here; it must not be folded into the always-on general gate or the dynamics-focused Genesis gate by default.

Place a test in the narrowest tier that owns its expensive runtime dependencies. Shared simulator-neutral logic belongs in `general/`; importing Genesis APIs makes a test part of `genesis/`.
