# MuJoCo production-scene compile and step measurement

Date: 2026-11-01. MuJoCo 3.17.0, CPU, one thread, `implicitfast`, elliptic cone,
2 ms physics substep under a 10 ms control tick. Machine: the developer laptop,
not the CI runner; the CI budget in
[testing](../../general-architecture/testing.md) is still provisional until a
runner measurement replaces it.

## What was measured

Seed 801, profile `dublin-operable-windows`, the whole generated residential
scene and the canonical `p0_robot.urdf`.

| Quantity | Value |
| --- | --- |
| scene generation, simulator-neutral | 0.18 s |
| scene and robot build into `MjSpec` | 0.34 s |
| compile | 0.007 s |
| bodies | 66 |
| geoms | 846 (612 static, 129 visual, 5 dynamic scene objects) |
| degrees of freedom | 83 (53 robot) |
| terrain height samples | 101 by 101 |
| terrain regions declared by the scene | 11 |
| 100 control ticks | 0.183 s, about 5.5 times real time |

The flat-ground robot alone builds in 0.13 s and compiles to 61 bodies, 98
geoms, and 53 degrees of freedom.

## Motion checks

- A 0.20 m/s forward actuator command for 1.0 s moved the chassis 0.2015 m along
  +x and 0.00006 m laterally.
- A +0.30 rad/s turn produced a positive yaw.
- A repeated reset and 40 drive ticks produced an identical `qpos` hash.
- A single mast target on the window pane reached the target within about 1 mm,
  with 20 mm of measured tuft compression.

## Failures found

The outrigger legs do not reach the support plane with the URDF's 0.3 m stroke,
and a rigid position-controlled leg cannot preload the ground. The build adds
spring foot pads, a parking brake, and an outrigger anchor for the cleaning run;
the support loads are still under-modelled, so the cleaning executor records a
declared support oracle truth beside the measured loads. A full cleaning pass is
not accepted; see
[the implementation report](../../../plans/oct-31/mujoco-implementation-report.md).

## Reproduce

```bash
uv run --locked --extra mujoco pytest -q tests/mujoco
```

The scene, counts, and step time are asserted by the tier; the wall-clock
comparison is this experiment record, not a test.
