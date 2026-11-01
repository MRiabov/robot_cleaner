# MuJoCo implementation report

Status (2026-11-01): **MJ-0 and MJ-1a implemented, MJ-1b partial, cleaning
executor present but not accepted.** This report records what the overnight
implementation actually produced, the measurements that came with it, the
defects it exposed, and what the next agent must not mistake for accepted
behaviour. It is ephemeral with the plan; the durable decisions move into
`docs/` as each is accepted.

## What now exists

`src/robot_cleaner/simulation/mujoco/`:

| Module | Responsibility |
| --- | --- |
| `native.py` | the only lazy `mujoco` import, so a base install still imports every module |
| `models.py` | revisions, the 10 ms tick, the 2 ms substep, the build and run models |
| `robot.py` | the canonical URDF through `MjSpec`: free base, actuators, passive stations, tuft brush, outrigger pads, cameras, collision filtering |
| `scene.py` | `ResidentialSceneSpec` to one native hfield, boxes, mesh hulls, free bodies, and visual-only geoms; one entity per semantic id |
| `binding.py` | semantic ids resolved once; no index crosses the contract |
| `backend.py` | reset, step, observe, the runtime command port, the outrigger anchor, parking brake, and the measured support loads |
| `kinematics.py` | measures the brush-face pivot, boom distance, and side offset from the built model; deterministic Newton IK |
| `recording.py` | labelled multi-view MP4 over the environment's renderer |

Also new:

- `src/robot_cleaner/simulation/kinematics.py`: the neutral mast model and IK.
- `src/robot_cleaner/runtime/features/control_loop/manual_loop.py`: the neutral
  keyboard contract, the scripted tick schedule, and the one manual loop.
- `src/robot_cleaner/policy/features/cleaning/window_models.py` and
  `window_planning.py`: the July 2026 whole-window, top-first planner, ported to
  the current policy package. The order is the reference image's order:
  **a top-frame pass, then horizontal bands across the whole window, then
  repeated corner scrubs. It is not pane-first.**
- `src/robot_cleaner/orchestration/window_cleaning.py`: derives the window frame
  and panel geometry from the scene, executes a plan through `RuntimeController`,
  and measures swept coverage from observed contact.
- `scripts/manual-verification/runtime/features/command-authorization/drive_robot.py`:
  the interactive and scripted drive entry point.
- `scripts/manual-verification/policy/features/cleaning/clean_window.py` and
  `plot_window_plan.py`: the cleaning entry point and its review plot.
- `tests/mujoco/`: the physics tier. Nine tests, one worker, no rendering.
- `tests/general/policy/features/cleaning/test_top_first_window_planner.py`:
  eight tests pinning the window-wide order and coverage.

## Measurements

All on the developer laptop, MuJoCo 3.17.0, one process, `implicitfast`,
elliptic cone, 2 ms substeps.

| Run | Result |
| --- | --- |
| flat robot build, compile excluded | 0.13 s |
| flat robot | 61 bodies, 98 geoms, 53 dof, 13 actuators |
| generated scene 801 build | 0.34 s |
| scene 801 compile | 0.007 s |
| scene 801 | 66 bodies, 846 geoms, 83 dof; 612 static, 5 dynamic, 129 visual geoms; 11 terrain regions |
| 100 control ticks on scene 801 | 0.183 s, about 5.5 times real time |
| forward command 0.20 m/s for 1.0 s | 0.2015 m along +x, lateral 0.00006 m |
| left turn command +0.30 rad/s | yaw increases, as commanded |
| repeated reset and 40 ticks | identical qpos hash |
| window 801 centre-east | 1.312 m by 1.430 m, three panels, two mullions |
| whole-window plan | 38 strokes: 5 top-frame passes, 3 bands (9 strokes each), 6 corner scrubs |
| planned coverage | 1.000; measured against emitted strokes 0.864 at width fraction 0.90 and a 5 mm margin |
| single mast target on the pane | brush error about 1 mm, tuft compression 20 mm |

The physical cleaning pass over the whole plan is **not** accepted. The
`2026-11-01` cleaning artifact was withdrawn for the same reason: every stroke
was aimed at the glass plane, including the top-frame pass that stands `0.0955 m`
in front of it, and the per-waypoint correction folded a settling lag into the
target depth until the brush was `0.56 m` behind the pane. The executor now
measures each surface, settles instead of integrating a lag, and the parking
distance is chosen from the window instead of a constant. The run still cannot
be recorded: at the extension the parked pose needs, the guided head reaches the
wall faster than the joint servos settle, so the head crosses the facade during
the transfer. That is the stroke-versus-elevation rule (hardware ADR 08) and the
passive-mast case of MJ-1b, neither of which is implemented. A ten-stroke
execution moved the brush into contact (up to 14 mm compression) but measured
1.7 % swept coverage because the mast is a 1-DOF radial arm with a tilted brush
face and the free base moves under load. The outrigger anchor and parking brake
were added to make the base hold; they are P0 fixtures, and the plan's mechanism
review still owns the real outrigger model. The covered strip, the plan plot, and
the recording are evidence that the path runs, not a cleaning result.

## Defects the implementation exposed

1. **The URDF outrigger does not reach the support plane.** Its 0.3 m stroke
   leaves the foot above the wheel plane, and a rigid position-controlled leg
   cannot preload the ground. The MuJoCo build adds a spring foot pad; the
   support load is still under-modelled, and the cleaning run therefore carries
   a declared support oracle beside the measured loads.
2. **A free base creeps under the mast.** The benchmark's base-creep note is
   real. A parking brake and a world-to-chassis outrigger weld are needed before
   the mast can push against glass. The weld is released for every drive command.
3. **The brush face tilts with elevation.** The head is fixed to the boom, so at
   a 0.4 rad elevation the brush normal is about 23 degrees off horizontal. The
   planner's yaw foreshortening fraction and the executor's coverage measurement
   have to model that.
4. **The 26-segment reduced beam is not telescoping.** The benchmark's beam
   builder deletes the telescope. The URDF's five spring stations remain the
   model a cleaning run uses; the beam is the compliance reference. Bolting the
   beam onto the telescope is a mechanism decision, not a build flag.

## Audit decisions now in code

- **SCNC-1**: `SceneObject.terrain_region` is declared by the generator
  (`terrain_membership.py`); the exporter, Genesis loader, and MuJoCo builder
  read it. The `O1`/`O5`/`O6` frozensets are no longer a physics authority.
- **SCNC-2**: `SceneSurfacePhysics` is a versioned table
  (`p0-scene-physics-v1`); a MuJoCo builder reads friction, restitution, and
  density instead of `mass=8.0`.
- **SCNC-4**: the MuJoCo scene builder handles `PolygonPaneGeometry` as an
  extruded convex mesh and preserves `parent_id` for dynamic bodies.
- **SIMC-1**: `EnvironmentSession` now implements the runtime port
  (`execute_drive`, `execute_mast`, `execute_mast_velocity`, `execute_water`,
  `halt_motion`) and exposes its adapter's `clock`. `EnvironmentAdapter`
  declares `clock` and `execute_mast_velocity`.
- **POLC-4**: `RuntimeSafetyGate` refuses a structurally valid command outside
  the mechanism envelope with `COMMAND_EXCEEDS_MECHANISM` before the adapter sees
  it.
- **POLC-5**: the keyboard surface is a neutral loop with terminal, scripted, and
  command-path adapters; the MuJoCo entry point is the acceptance surface.
- **POLC-3, partial**: the cleaning run feeds a *declared support oracle* to the
  interlock and records the measured support loads and base speed beside it.
  `support_input_source` names the oracle in the record. This is not a safety
  result and the cleaning acceptance remains open.
- **TOOLC-1**: the import checker now enforces the internal backend boundary as
  well as the third-party one. The MuJoCo exemption set is empty; the three
  remaining Genesis importers are named, and the list can only shrink.
- **TOOLC-2 / TOOLC-3**: not finished. The general tier still imports the
  scenario modules that import Genesis, and the benchmark still carries its own
  scene mapping.

## Still open

- SIMC-2 (the Genesis adapter still steps inside `execute_drive` and
  `execute_mast_velocity`), SIMC-3 (validation still does not hand the parsed
  spec to the builder), SIMC-4 (the neutral load identity), SIMC-5 (the neutral
  step loop), and SIMC-6 (the artifact bundle).
- POLC-1/POLC-2/POLC-6: the scenario split, the fake cleaning path, and the fake
  navigation path.
- EVALC-1/EVALC-2: the corpus still writes `genesis-1.2.2-cpu`.
- MJ-1b: the 26-segment beam on a telescope; the passive-mast and articulation
  cases. MJ-1c: the brush decision and the geometry review. MJ-2a/MJ-2b: the
  first accepted cleaning and navigation runs. MJ-3a/MJ-3b: the loading stage
  and observation binding. MJ-4/MJ-5: the tier budget and Genesis removal.
- The owner's verdicts. None has been recorded.

## Reproduce

```bash
# physics tier
uv run --locked --extra mujoco pytest -q tests/mujoco

# scripted drive with a recording
uv run --locked --extra mujoco --extra render \
  python scripts/manual-verification/runtime/features/command-authorization/drive_robot.py \
  --scripted --max-ticks 1200 --video artifacts/verification/mujoco_drive.mp4 \
  --evidence-dir artifacts/verification/drive

# the whole-window plan plot
uv run --locked --extra mujoco --extra render \
  python scripts/manual-verification/policy/features/cleaning/plot_window_plan.py

# one physical cleaning attempt
uv run --locked --extra mujoco --extra render \
  python scripts/manual-verification/policy/features/cleaning/clean_window.py \
  --ticks-per-waypoint 12 --compression 0.006 \
  --evidence-dir artifacts/verification/clean
```

Rendering needs `MUJOCO_GL=glfw` on a machine with a display, or `osmesa` where
available; the physics tier never renders.
