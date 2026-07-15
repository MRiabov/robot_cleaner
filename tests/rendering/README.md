# Rendering Tests

This directory owns executable camera, image, and visual-regression assertions. Ordinary CI registers their `genesis_case` slots and executes them in the same sequential CPU/EGL pytest process and one-built-scene atlas as `tests/genesis/`; rendering never creates a second ordinary-CI scene. Accelerator or photorealistic rendering requires a new measured tier rather than expansion of this smoke gate.
