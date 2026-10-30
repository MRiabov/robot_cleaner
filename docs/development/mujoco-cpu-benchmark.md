# MuJoCo CPU Benchmark Against Recorded Genesis Cost

Status: Developer evidence for
[simulation ADR 03](../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
Date: 2026-10-29 Owner: Maksym Riabov

## Question

Genesis is designed for large GPU-batched environment counts. P0 needs at most
about four concurrent environments, each one large, heterogeneous residential
scene with one complex robot. On that workload Genesis has cost minutes per
scene build and stayed below real time. This experiment measures what a serial
CPU simulator, MuJoCo, costs on the same robot and on scenes from the same
simulator-neutral generator, including contact resolution.

This is developer evidence for a simulator selection. It is not M3, M5, M7, M8,
or M9 acceptance evidence, and it makes no cleaning-quality claim.

## Environment

- Laptop: Dell Latitude 5410, Intel i5-10210U (4 cores / 8 threads), no
  discrete GPU, Linux. This is the same machine as the Genesis measurements
  quoted below.
- MuJoCo `3.17.0`, NumPy `2.5.4`, SciPy `1.18.0`, Python 3.12, installed in
  a scratch environment. MuJoCo is not yet a locked project dependency.
- Single-threaded MuJoCo per process; the integrator is `implicitfast` with
  elliptic friction cones.
- Scripts: [`scripts/benchmarks/mujoco/`](../../scripts/benchmarks/mujoco/).

## Method

### Robot

The unmodified canonical `p0_robot.urdf` is loaded through `mujoco.MjSpec`.
Static links stay separate, visual geometry is discarded, and inertia is
balanced. The following are added when the model is built:

- a free base on the chassis;
- velocity actuators on the four wheels, plus position actuators on mast yaw,
  elevation, the four extension stages, and both stabilizers;
- passive stiffness `EI/h` and damping on the ten elastic mast hinges;
- a compliant brush made of 24 tufts (3 by 8). Each tuft is a 5 g sphere on a
  sprung, damped, travel-limited slide joint along the pane normal. Each tuft
  contact uses an explicit `5 kN/m` stiffness (`solref=[-5000,-5]`).

The robot collides with the world but not with itself. The resulting model has
53 velocity degrees of freedom. A variant replaces the mast with
[hardware-definition ADR 03](../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam)'s
26-segment reduced beam, which has 52 passive hinges and 91 degrees of freedom.

### Scenes

1. **Synthetic stand-in.** A 40 m by 40 m, 256-by-256 heightfield of hills, a
   house body, a framed glass patch, 60 primitive obstacles, and 30 convex
   meshes. The heavy variant has 300 primitives plus 300 convex meshes of 2,000
   vertices each.
2. **Real generated scenes.** `ResidentialSceneGenerator().generate(seed,
   profile)` is mapped directly into MuJoCo with no OpenUSD and no Genesis:
   - the neutral height field becomes a native `hfield`;
   - `BoxGeometry` and vegetation bounds become native boxes;
   - gable prisms and hip roofs become convex meshes, for which the convex hull
     is exact;
   - `DYNAMIC_RIGID` clutter becomes free bodies;
   - `KINEMATIC_VISUAL` objects become non-colliding geoms.

   The house model is almost entirely oriented boxes, so no convex
   decomposition was needed.

### Phases

Both phases use a 100 Hz control loop that does one vectorised state read and
one control write per tick.

- **Drive:** the mast is stowed and the wheels run at a constant 5 rad/s from
  the scene's `spawn.front.default` pose, with no steering.
- **Clean:**
  - The robot and window pose come from a settled probe on a flat plane.
  - The robot's support height comes from downward ray casts. Collidable lawn
    slabs sit above the terrain, and tree canopies are also collidable, so rays
    start 1 m above the terrain.
  - The stabilizers are deployed. Mast extension is solved so the brush meets
    the target pane, and the brush is pressed in through the elevation
    actuator.
  - The real-scene clean phase has no extension stroke, because the wristless
    mast leans 20 degrees.

### Validity checks

Every result reports:

- finite state;
- mean and maximum contact count;
- brush contacts and tuft compression;
- base drift or travel;
- a SHA-256 hash of the final `qpos`, used to check determinism.

Two placement bugs found during the run were fixed before the numbers below
were taken:

- an initial overlap between the brush and the glass;
- spawning inside the lawn slab.

## Recorded Genesis Baseline

These figures are quoted from earlier repository evidence on the same laptop.
They were not re-run for this comparison.

| Source | Scene | Genesis measurement |
| --- | --- | --- |
| [Interactive viewer](tasks/m9-realtime-interactive-viewer.md#measured-result) | seed 811, `dublin-street-close`, grade 3, full runtime scene, 0.01 s step, 3 substeps | `Scene.build` 98.7-220.6 s; reset 4.0-53.4 s; 0.74-0.78x real time with the visualizer disabled; 7.5-7.9 GB peak RSS |
| [Safety cadence profiling](tasks/m9-development-safety-cadence-profiling.md#local-diagnostic-result) | same scene | bare `Scene.step()` 0.837x real time, 11.87 ms p50 per 10 ms step |
| [LOAD-1B smoke](tasks/m9-load1b-controller-smoke.md) | seed 811, 509 rigid and 1,645 kinematic semantics | dispatched run 228.03 s |
| [M3-R1](tasks/p0-genesis-robot-mobility.md) | R4 brush benchmark; M5 scenario | 76-particle PBD brush 10.5 ms per step median, against 0.78 ms visual-only; M5 run 264.57 s wall time |
| [Scene content cull](genesis-scene-content-cull.md) | 193-squared terrain | one roughly 149k-face SDF terrain entity adds about 10 s of compile |

The user also reports that per-scene compilation took about one minute on a
GPU, and that stepping stayed below real time on an otherwise idle RTX 4090. No
written measurement of either exists.

## Results

### Like-for-like scene: seed 811, `dublin-street-close`

| Measure | Genesis (recorded) | MuJoCo |
| --- | ---: | ---: |
| Collidable / visual-only objects | 509 rigid / 1,645 kinematic | 506 static + 5 dynamic / 1,621 visual |
| Scene build / compile | 98.7-220.6 s | **7.4 ms** (scene generation 1.3 s) |
| Stepping, real-time factor | 0.837x (10 ms step, 3 substeps) | **7.1x** driving at a finer 2 ms step |
| Peak RSS | 7.5-7.9 GB | **129 MB** for the whole process |
| Whole diagnostic run | 228 s (LOAD-1B) | **9.8 s**: generation, compile, probes, and 40 simulated seconds |

The automatic cleaning placement found no valid brush pose on this scene, so its
clean phase is not contact evidence.

### Real scene with brush contact: seed 801, `dublin-operable-windows`

The scene has 622 static colliders, 5 dynamic bodies, 128 visual-only objects,
and a 101-by-101 heightfield at 0.5 m. The brush presses on
`house.window.front.centre-east.pane.column.1`. The top tuft row stays in
contact throughout, and the cleaning head bears on both real mullions, which
are 388 mm apart against a 420 mm head.

| Timestep | Compile | Drive | Clean | Clean contacts (mean/max) |
| ---: | ---: | ---: | ---: | ---: |
| 2 ms | 5.3 ms | 6.2x | 4.5x | 42.8 / 47 |
| 3.3 ms | 5.3 ms | 10.5x | 7.6x | 42.2 / 47 |
| 5 ms | 4.4 ms | 15.2x | 11.9x | 41.2 / 47 |
| 2 ms, 4 processes in parallel | 4.4-4.7 ms | 6.4-6.6x each | 5.4-5.5x each | 42.8 / 47 |

Repeated runs and all four parallel processes produced identical final-state
hashes.

Three further profiles were run with automatically chosen panes:
`dublin-reference-01`, `tralee-mature-tree-avenue`, and
`rear-family-clutter`. Each compiled in 4.4-6.9 ms and drove at 5.1-7.9x real
time with up to 84 contacts. Their automatic clean poses were invalid (no
contact, or tuft-limit violation), so only their drive and compile numbers are
evidence.

### Synthetic scene sweep

| Variant | Compile | Drive | Clean (brush on glass) |
| --- | ---: | ---: | ---: |
| URDF mast, 2 ms | 3.5-4.0 ms | 9.1x | 4.1x |
| URDF mast, 3.3 ms | 3.8 ms | 14.4x | 6.5x |
| URDF mast, 5 ms | 3.5 ms | 19.9x | 9.2x |
| 26-segment beam mast, 2 ms | 5.1 ms | 6.1x | 4.0x |
| Heavy scene (657 geoms, 300 meshes of 2,000 vertices), 2 ms | 65 ms | 6.0x | 3.5x |

The 26-segment beam mast diverged at a 3.3 ms step. It needs the 2 ms step
already selected by
[hardware-definition ADR 03](../simulation/hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam).

### Visual stability check

Coarse two-view renders of both seed-801 phases were produced on the laptop with
MuJoCo's native OpenGL renderer through GLFW. They were inspected frame by
frame.

- **Drive:** the robot rolls along the footpath, climbs the raised lawn edge
  (tilt peaks at 21 degrees and settles near 11 degrees), and stops against the
  brick gate pier. The straight-line command never turns through the gate, so
  it travels only 0.94 m.
- **Clean:** the robot holds still. Its peak base speed is 0.06 m/s, and its
  height varies by 1 cm.

No body escapes, tunnels, or diverges. The videos are local artifacts and are
not committed.

### Camera rendering

All runs below are on the same laptop and render the seed-801 scene at 640×480
through the laptop's integrated Intel UHD graphics (Mesa). There is no discrete
GPU.

- **Materials:** scene objects get CC0 Poly Haven PBR materials (colour, normal,
  and occlusion/roughness/metalness maps) by object kind, using the same texture
  families as the M8 texture lock.
- **Sky and sun:** a gradient sky and one shadow-casting sun light are added.
- **Detail meshes:** the "detail" variant adds 31 visual-only vegetation meshes
  (158,720 triangles) over the vegetation collision boxes.

The renderers are MuJoCo's basic OpenGL renderer and MuJoCo 3.17's bundled
Filament physically based renderer, with shadows, reflections, and
post-processing on.

| Static façade view, 30 frames | Basic, median frame | Filament, median frame | Peak RSS |
| --- | ---: | ---: | ---: |
| Flat colours | 6.8 ms | 11.5 ms | 0.23-0.28 GB |
| 1K textures | 8.6 ms | 14.4 ms | 0.48-0.51 GB |
| 1K textures + detail meshes | 9.8 ms | 15.5 ms | 0.56-0.62 GB |
| 2K textures + detail meshes | 11.6 ms | 14.6 ms | 1.24-1.28 GB |

Sustained run: Filament with textures and detail meshes renders a 5 s simulated
drive (robot reversing 1.34 m) with a chase camera at 25 fps. That is 125
frames at 640×480, with physics at 2 ms.

| Textures | Physics | Rendering | Loop (physics + render) | Encode MP4 | Total incl. build | Median frame | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K | 1.26 s | 2.94 s | 4.2 s | 1.4 s | 6.3 s | 22.2 ms | 945 MB |
| 256 px | about 1.3 s | about 2.5 s | 3.5 s | about 1.4 s | 5.7 s | 19.5-20.3 ms | 719 MB |

Findings:

- **Rendering every frame keeps pace with real time.** Simulation plus a 25 fps
  camera ran at about 1.2-1.4x real time. Frame time did not drift over the
  run: the first-quarter median was 21.5 ms and the last-quarter median
  23.2 ms. A 5 s run does not show thermal throttling.
- **Texture resolution barely changes frame time.** At 640×480 the GPU samples
  low mip levels. Larger textures cost load time and memory only: 2K used
  about 2.5x the memory of 1K for no visible gain. The 128 px development
  texture lock is adequate for in-loop cameras.
- **View content drives cost, not textures.** A wide garden view with shadows
  (about 20 ms) costs more than a close façade view (about 13 ms).
- **Gotchas:**
  - Filament needs `GRAPHICS_API_DEFAULT`. With `GRAPHICS_API_OPENGL`, as used
    in MuJoCo's samples, it silently produced all-black frames on this laptop.
  - With no window, Filament resolves to Vulkan and needs no display. It still
    needs `import mujoco.experimental.studio.window` to register its material
    shaders; without it, rendering fails with a missing `pbr.filamat` error.
  - Both MuJoCo's basic renderer (GLFW) and Filament's window mode open a real
    on-screen window, so use windowless Filament for batch work.
  - MuJoCo loads PNG textures only.
  - The robot loader's `discardvisual` option also discards materials and
    textures, so turn it off for rendered builds.

## Interpretation

Scene build cost falls by about four orders of magnitude. Stepping goes from
below real time to 4.5-15x real time on CPU with representative contact load.
Memory falls by about 60x. The required four concurrent environments fit on the
four-core laptop without a measurable slowdown.

The Genesis features this repository had to engineer around stop mattering:

- the one-init/one-scene/one-build test atlas;
- SDF resolution budgets;
- terrain and content culling;
- device/host transfer cadence;
- PBD brush cost.

## Limitations

- The brush model differs. The tuft array is not the accepted M3-R4 PBD brush,
  so the R4 acceptance gates must be re-expressed and re-proven on the new
  model.
- Compliance transfer is not tuned. On the 5-stage URDF mast, a 25 mm commanded
  press at the head produced only 0.5-1.0 mm of tuft compression, because the
  elastic mast absorbs the rest. The 26-segment beam produced 6.4 mm.
- Under brush load, the base slid 25-50 mm in 20 s. Only the wheel velocity
  servo held it, and no static-friction or brake model was present.
- Camera rendering was measured separately from the contact runs. The scene's
  real M8 asset meshes were not mapped (only stand-in canopy meshes), and the
  physics runs include no wind and no robot self-collision.
- The Genesis figures are recorded runs of the full runtime, not a re-run of an
  identical harness. The MuJoCo loop is the benchmark's minimal control loop,
  not the repository runtime.
- Placements are automatic. Cleaning poses were valid on seed 801 only.

## Reproduction

```bash
uv venv /tmp/mjbench/.venv -p 3.12
uv pip install --python /tmp/mjbench/.venv/bin/python mujoco==3.17.0 numpy \
  "pydantic>=2.13.4" "pydantic-settings>=2.14.2" scipy==1.18.0 trimesh==4.12.2 \
  structlog rich typer pillow fast-simplification==0.1.13
cd scripts/benchmarks/mujoco
/tmp/mjbench/.venv/bin/python -I synthetic_scene.py --json            # synthetic, seed 7
/tmp/mjbench/.venv/bin/python -I synthetic_scene.py --mast-segments 26 --json
/tmp/mjbench/.venv/bin/python -I residential_scene.py --json          # seed 801 brush contact
/tmp/mjbench/.venv/bin/python -I residential_scene.py --profile dublin-street-close --seed 811 --pane auto --json
MUJOCO_GL=glfw /tmp/mjbench/.venv/bin/python -I residential_scene.py --video ~/Videos/mjbench
# Camera rendering: Poly Haven <id>_{diff,nor_gl,arm}_<res>.png files in $MJBENCH_TEXTURES
MJBENCH_TEXTURES=/tmp/mjbench/ph /tmp/mjbench/.venv/bin/python -I textured_scene.py filament 1k 4
env -u DISPLAY MJBENCH_TEXTURES=/tmp/mjbench/ph /tmp/mjbench/.venv/bin/python -I filament_video.py 1k 4 640 480 5
```

Seeds: synthetic `7`; residential `801` (`dublin-operable-windows`), `811`
(`dublin-street-close`), `11` (`dublin-reference-01`), `12`
(`tralee-mature-tree-avenue`), and `13` (`rear-family-clutter`). Simulated
duration is 20 s per phase after 1 s of drive settling or 2 s of clean settling.
