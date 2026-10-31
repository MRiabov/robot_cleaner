# MuJoCo CPU benchmark

One dated experiment record of what a serial CPU simulator costs on this
project's robot and on scenes from the same generated source, measured against
the recorded Genesis cost on the same laptop. The numbers belong to this machine
and these revisions; a later dependency or generator change needs a new
experiment record.

## Question

Genesis is built for large GPU-batched scene counts. P0 needs at most about four
concurrent scenes, each one large, heterogeneous residential job site with one
articulated robot. On that workload Genesis took minutes to build a scene and
stepped below real time.

What does MuJoCo, a serial CPU simulator, cost on the same robot and on scenes
from the same simulator-neutral generator, including contact resolution?

## Hypothesis

A serial CPU simulator compiles a complete generated residential scene in
milliseconds rather than minutes, steps above real time with the brush in
contact, keeps the whole process inside a few hundred megabytes, and runs four
concurrent scenes on a four-core laptop without a measurable slowdown.

## Configuration

### Machine

Dell Latitude 5410, Intel i5-10210U (4 cores, 8 threads), integrated Intel UHD
graphics, no discrete GPU, Linux. This is the same laptop that produced the
recorded Genesis figures below.

### Software

MuJoCo `3.17.0`, NumPy `2.5.4`, SciPy `1.18.0`, Python 3.12, in a scratch
virtual Python installation; MuJoCo is not a locked project dependency at the
time of the run. One thread per process, `implicitfast` integrator, elliptic
friction cones.

### Robot

The unmodified `p0_robot.urdf` is loaded through `mujoco.MjSpec`. Static links
stay separate, visual geometry is discarded, and inertia is balanced. The
following are added when the robot description is built:

- a free base on the chassis;
- velocity actuators on the four wheels, and position actuators on mast yaw,
  elevation, the four extension joints, and both outriggers;
- passive stiffness `EI/h` and damping on the ten elastic mast hinges;
- a compliant brush of 24 tufts in a 3 by 8 grid, each a 5 g sphere on a sprung,
  damped, travel-limited slide joint along the pane normal, with an explicit
  `5 kN/m` contact stiffness.

The robot collides with the scene and not with itself. The result has 53
velocity degrees of freedom. A variant replaces the mast with the 26-segment
reduced beam of
[hardware-definition ADR 03](../hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam),
which has 52 passive hinges and 91 degrees of freedom.

### Scenes

1. **Synthetic stand-in.** A 40 m by 40 m, 256 by 256 height field of hills, a
   house body, a framed glass patch, 60 primitive obstacles, and 30 convex
   meshes. The heavy variant has 300 primitives plus 300 convex meshes of 2,000
   vertices each.
2. **Real generated scenes.** `ResidentialSceneGenerator().generate(seed,
   profile)` is mapped straight into MuJoCo with no OpenUSD and no Genesis: the
   neutral height field becomes a native `hfield`, `BoxGeometry` and vegetation
   bounds become native boxes, gable prisms and hip roofs become convex meshes
   whose hull is exact, `DYNAMIC_RIGID` clutter becomes free bodies, and
   `KINEMATIC_VISUAL` scene objects become geoms with collision disabled. The
   house is almost entirely oriented boxes, so no convex decomposition was
   needed.

### Phases

Both phases run a 100 Hz control loop that does one vectorised read of the
mechanism values and one control write per tick.

- **Drive:** the mast is stowed and the wheels run at a constant `5 rad/s` from
  the scene's `spawn.front.default` pose, with no steering.
- **Clean:** the robot and window pose come from a settled probe on a flat
  plane. The robot's support height comes from downward ray casts, started 1 m
  above the terrain because collidable lawn slabs sit above it and tree canopies
  are collidable too. The outriggers are deployed, the mast extension is solved
  so the brush meets the target pane, and the brush is pressed in through the
  elevation actuator. The real-scene clean phase has no extension stroke,
  because the wristless mast leans 20 degrees.

### What each run reports

Finite values, mean and maximum contact count, brush contacts and tuft
compression, base drift or travel, and a SHA-256 hash of the final `qpos`. Two
placement defects were found and fixed before these numbers were taken: an
initial overlap between the brush and the glass, and a spawn inside the lawn
slab.

## Commands

```bash
uv venv /tmp/mjbench/.venv -p 3.12
uv pip install --python /tmp/mjbench/.venv/bin/python mujoco==3.17.0 numpy \
  "pydantic>=2.13.4" "pydantic-settings>=2.14.2" scipy==1.18.0 trimesh==4.12.2 \
  structlog rich typer pillow fast-simplification==0.1.13
cd scripts/benchmarks/mujoco
/tmp/mjbench/.venv/bin/python -I synthetic_scene.py --json
/tmp/mjbench/.venv/bin/python -I synthetic_scene.py --mast-segments 26 --json
/tmp/mjbench/.venv/bin/python -I residential_scene.py --json
/tmp/mjbench/.venv/bin/python -I residential_scene.py \
  --profile dublin-street-close --seed 811 --pane auto --json
MUJOCO_GL=glfw /tmp/mjbench/.venv/bin/python -I residential_scene.py \
  --video ~/Videos/mjbench
MJBENCH_TEXTURES=/tmp/mjbench/ph \
  /tmp/mjbench/.venv/bin/python -I textured_scene.py filament 1k 4
env -u DISPLAY MJBENCH_TEXTURES=/tmp/mjbench/ph \
  /tmp/mjbench/.venv/bin/python -I filament_video.py 1k 4 640 480 5
```

Seeds: synthetic `7`; residential `801` (`dublin-operable-windows`), `811`
(`dublin-street-close`), `11` (`dublin-reference-01`), `12`
(`tralee-mature-tree-avenue`), and `13` (`rear-family-clutter`). Each phase runs
20 simulated seconds after 1 s of drive settling or 2 s of clean settling.

## Outcomes

The hypothesis held on every count: compile fell from minutes to milliseconds,
stepping went from below real time to 4.5 to 15 times real time on CPU with
contact, memory fell by about 60 times, and four concurrent processes ran
without a measurable slowdown.

### The recorded Genesis baseline

Quoted from earlier runs in this repository on the same laptop. They were not
re-run for this comparison.

| Source | Scene | Genesis measurement |
| --- | --- | --- |
| Interactive viewer profiling | seed 811, `dublin-street-close`, grade 3, full runtime scene, `0.01 s` step, 3 substeps | `Scene.build` 98.7 to 220.6 s; reset 4.0 to 53.4 s; 0.74 to 0.78 times real time with the visualizer disabled; 7.5 to 7.9 GB peak memory |
| Safety cadence profiling | the same scene | bare `Scene.step()` 0.837 times real time, 11.87 ms p50 per 10 ms step |
| Controller smoke | seed 811, 509 rigid and 1,645 visual-only semantics | dispatched run 228.03 s |
| Brush and cleaning benchmarks | brush cost benchmark; a five-pass cleaning scenario | 76-particle brush 10.5 ms per step median against 0.78 ms visual-only; the cleaning run took 264.57 s wall time |
| Scene content cull | 193 by 193 terrain | one roughly 149k-face terrain collision body adds about 10 s of compile |

### Like for like: seed 811, `dublin-street-close`

| Measure | Genesis (recorded) | MuJoCo |
| --- | ---: | ---: |
| Collidable and visual-only scene objects | 509 rigid, 1,645 visual-only | 506 static plus 5 dynamic, 1,621 visual-only |
| Scene build or compile | 98.7 to 220.6 s | **7.4 ms**, with 1.3 s of scene generation |
| Stepping, times real time | 0.837 | **7.1** driving at a finer 2 ms step |
| Peak memory | 7.5 to 7.9 GB | **129 MB** for the whole process |
| Whole diagnostic run | 228 s | **9.8 s**: generation, compile, probes, and 40 simulated seconds |

The automatic cleaning placement found no valid brush pose on this scene, so its
clean phase is not a brush-contact measurement.

### A real scene with brush contact: seed 801, `dublin-operable-windows`

The scene has 622 static colliders, 5 dynamic bodies, 128 visual-only scene
objects, and a 101 by 101 height field at 0.5 m. The brush presses on
`house.window.front.centre-east.pane.column.1`. The top tuft row stays in
contact throughout, and the cleaning head bears on both real mullions, which are
388 mm apart against a 420 mm head.

| Timestep | Compile | Drive | Clean | Clean contacts, mean and maximum |
| ---: | ---: | ---: | ---: | ---: |
| 2 ms | 5.3 ms | 6.2x | 4.5x | 42.8 and 47 |
| 3.3 ms | 5.3 ms | 10.5x | 7.6x | 42.2 and 47 |
| 5 ms | 4.4 ms | 15.2x | 11.9x | 41.2 and 47 |
| 2 ms, 4 processes in parallel | 4.4 to 4.7 ms | 6.4 to 6.6x each | 5.4 to 5.5x each | 42.8 and 47 |

Repeated runs and all four parallel processes produced identical final-pose
hashes.

Three further profiles were run with automatically chosen panes:
`dublin-reference-01`, `tralee-mature-tree-avenue`, and `rear-family-clutter`.
Each compiled in 4.4 to 6.9 ms and drove at 5.1 to 7.9 times real time with up
to 84 contacts. Their automatic clean poses were invalid, with no contact or a
tuft at its travel limit, so only their drive and compile numbers count.

### Synthetic sweep

| Variant | Compile | Drive | Clean, brush on glass |
| --- | ---: | ---: | ---: |
| URDF mast, 2 ms | 3.5 to 4.0 ms | 9.1x | 4.1x |
| URDF mast, 3.3 ms | 3.8 ms | 14.4x | 6.5x |
| URDF mast, 5 ms | 3.5 ms | 19.9x | 9.2x |
| 26-segment beam mast, 2 ms | 5.1 ms | 6.1x | 4.0x |
| Heavy scene, 657 geoms and 300 meshes of 2,000 vertices, 2 ms | 65 ms | 6.0x | 3.5x |

The 26-segment beam diverged at a 3.3 ms step; it needs the 2 ms step already
selected by
[hardware-definition ADR 03](../hardware-definition/ADR.md#03-the-mast-bends-as-a-passive-reduced-rigid-beam).

### What the ground costs

Re-run on 2026-10-31 to answer whether the real scene's ground was a set of
boxes rather than the terrain: it is the terrain. Seed 811 maps
`ResidentialSceneSpec.terrain` to a native `hfield`, 101 by 101 at `0.5 m`, and
`98 %` of the robot's ground contacts are on it, not on a box. Taking the scene
apart gives the per-physics-step cost:

| Variant | At rest, ms | Driving, ms |
| --- | ---: | ---: |
| the full scene | 3.59 | 3.48 |
| every ground slab removed | 3.58 | 3.92 |
| the height field and the robot only | 1.22 | 1.36 |
| a plane and the robot only | 1.23 | 1.32 |
| the full scene, height field resampled to `0.1 m` | 3.88 | 4.12 |

The at-rest column is the like-for-like comparison; the driving column is not,
because each variant stops or falls at a different distance. At rest a height
field and a plane cost the same within `0.01 ms`, the ground slabs cost nothing
measurable, and the 511 non-ground scene objects cost `2.37 ms`. A `25`-fold
finer height field adds `0.29 ms`, which is the whole resolution cost at
`0.1 m`. The terrain is not the computational load; the objects are, and the
mesh-heavy `3.5x` row above is the relevant upper bound if the objects become
meshes.

### Visual stability

Coarse two-view renders of both seed-801 phases were produced on the laptop
through MuJoCo's native OpenGL renderer with GLFW, and inspected frame by frame.

- **Drive:** the robot rolls along the footpath, climbs the raised lawn edge
  with a peak tilt of 21 degrees that settles near 11 degrees, and stops against
  the brick gate pier. The drive target is a straight line and never turns
  through the gate, so it travels only 0.94 m. Re-inspection on 2026-10-31 put
  the stop on a ground slab edge rather than the pier, and the run in
  "What the ground costs" rears and falls over at `1.35 m`; see the first
  failure below.
- **Clean:** the robot holds still, with a peak base speed of 0.06 m/s and a
  height that varies by 1 cm.

No body escapes, tunnels, or diverges.

### Camera rendering

All rows below render the seed-801 scene at 640 by 480 through the laptop's
integrated Intel UHD graphics (Mesa), on the same laptop.

Scene objects get CC0 Poly Haven materials — colour, normal, and
occlusion/roughness/metalness maps — by scene object category, using the same
texture families as the checked-in texture lock. A gradient sky and one
shadow-casting sun light are added. The detail variant adds 31 visual-only
vegetation meshes of 158,720 triangles over the vegetation collision boxes. The
renderers are MuJoCo's basic OpenGL renderer and MuJoCo 3.17's bundled Filament
renderer with shadows, reflections, and post-processing on.

| Static front-elevation view, 30 frames | Basic, median frame | Filament, median frame | Peak memory |
| --- | ---: | ---: | ---: |
| Flat colours | 6.8 ms | 11.5 ms | 0.23 to 0.28 GB |
| 1K textures | 8.6 ms | 14.4 ms | 0.48 to 0.51 GB |
| 1K textures and detail meshes | 9.8 ms | 15.5 ms | 0.56 to 0.62 GB |
| 2K textures and detail meshes | 11.6 ms | 14.6 ms | 1.24 to 1.28 GB |

A sustained run rendered a 5 simulated-second drive, with the robot reversing
1.34 m, through a chase camera at 25 frames per second: 125 frames at 640 by
480, physics at 2 ms.

| Textures | Physics | Rendering | Loop | Encode MP4 | Total including build | Median frame | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K | 1.26 s | 2.94 s | 4.2 s | 1.4 s | 6.3 s | 22.2 ms | 945 MB |
| 256 px | about 1.3 s | about 2.5 s | 3.5 s | about 1.4 s | 5.7 s | 19.5 to 20.3 ms | 719 MB |

- Rendering every frame kept pace with real time: simulation plus a 25 fps
  camera ran at about 1.2 to 1.4 times real time, and frame time did not drift,
  at 21.5 ms in the first quarter and 23.2 ms in the last.
- Texture resolution barely changed frame time. At 640 by 480 the GPU samples
  low mip levels, so larger textures cost load time and memory only: 2K used
  about 2.5 times the memory of 1K for no visible gain.
- View content drove cost, not textures: a wide garden view with shadows cost
  about 20 ms against about 13 ms for a close view of the front elevation.
- Filament needs `GRAPHICS_API_DEFAULT`; with `GRAPHICS_API_OPENGL`, as in
  MuJoCo's own samples, it silently produced black frames on this laptop.
- Without a window, Filament resolves to Vulkan and needs no display, but it
  still needs `import mujoco.experimental.studio.window` to register its
  material shaders.
- Both MuJoCo's basic renderer and Filament's windowed mode open an on-screen
  window, so batch work uses windowless Filament.
- MuJoCo loads PNG textures only.
- The robot loader's `discardvisual` option also discards materials and
  textures, so a rendered build must leave it off.

## Failures

- **The ground surfaces are not flush with the terrain.** Every ground slab sits
  above the height field instead of being a region of it:
  `terrain.front-gate-path` is a `0.10 m` box, and `site.footpath` has its
  underside `0.05 m` above the terrain with its top at `0.15 m`, so it floats
  and leaves a void beneath. `site.kerb` and `site.verge` are slabs too. A robot
  driving east from `(4.6, 4.2)` stops dead at `0.76 m` against the front-gate
  path's `0.10 m` face with all four wheels still on the ground, and the
  recorded spawn run rears and falls over at `1.35 m`. The drive travel is
  therefore a limit of scene geometry, not a driving result; the step time is
  unaffected.
- **The benchmark builder ignores terrain membership.** `add_scene` turns every
  scene object into a body, including the id sets that Genesis aliases into one
  terrain. The MuJoCo scene therefore has lips the Genesis scene flattens, and
  the two backends disagree about the ground before any physics runs.
- **The brush representation differs.** The tuft array is not the Genesis brush,
  so the brush contact checks have to be re-expressed and re-proven on the brush
  that ships.
- **Compliance is not tuned.** On the five-section URDF mast a commanded 25 mm
  press at the head produced only 0.5 to 1.0 mm of tuft compression, because the
  elastic mast absorbed the rest; the 26-segment beam produced 6.4 mm.
- **The base creeps under brush load.** It slid 25 to 50 mm in 20 s, held only
  by the wheel velocity servo; no static friction or brake was represented.
- **Camera rendering was measured separately from the contact runs.** The
  scene's real imported meshes were not mapped, only stand-in canopy meshes, and
  the physics runs include no wind and no robot self-collision.
- **The Genesis figures are not a re-run of the same harness.** They are
  recorded runs of the full runtime; the MuJoCo loop is the benchmark's minimal
  control loop, not the repository runtime.
- **Cleaning poses were automatic.** They were valid on seed 801 only, which is
  why the other profiles contribute drive and compile numbers alone.

## Records

Every invocation prints its report as JSON to standard output. The two-view
videos, the rendered frames, and the texture directory were written to local
paths (`/tmp/mjbench`, `~/Videos/mjbench`) and are not committed; the numbers in
this experiment record are the values from those reports. The scripts that
produced them are in `scripts/benchmarks/mujoco/`.
