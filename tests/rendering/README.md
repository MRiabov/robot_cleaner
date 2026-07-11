# Rendering Tests

This directory owns executable camera, image, and visual-regression tests. The separately cached, path-filtered rendering CI job uses headless CPU/EGL rendering and one sequential xdist group. Accelerator or photorealistic rendering requires a new measured tier rather than expansion of this smoke gate.
