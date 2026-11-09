# Passive-caster yaw transients under the manual drive

Date: 2026-11-03. MuJoCo `3.17.0`, CPU, one thread, `implicitfast`, elliptic
cone, `2 ms` physics substep under a `10 ms` control tick. The numbers belong to
this backend revision and the canonical `p0_robot.urdf`; a later solver,
wheel, or caster change needs a new experiment record.

## Question

The simulated drive is a rear-wheel differential with a passive front caster and
no yaw-rate loop. Does a request that reverses both the linear and the angular
target immediately reverse the chassis yaw, or does the wheel-target ramp and
the unobserved caster leave the old yaw in place long enough to see?

## Hypothesis

The per-wheel ramp delays the differential reversal, and the passive caster adds
a transient the runtime cannot observe. A short reverse-turn therefore turns the
old way before it turns the new way, and a held reverse-turn overshoots.

## Configuration

- `build_mujoco_backend(seed=41)`, the flat plane, the standard mechanism, no
  added mass.
- `DriveVelocityActuatorCommand` sent through `execute_drive` and stepped one
  control tick at a time. The manual map's maxima: `0.20 m/s` and
  `0.30 rad/s`.
- Yaw is read from `chassis_quaternion_wxyz`; the forward and lateral
  displacement are in the frame at the start of the measured phase.
- The driven rear-wheel target is read from the backend after each step, so the
  yaw the wheels ask for can be separated from the yaw the chassis delivers.

## Commands

| Run | Target sequence |
| --- | --- |
| Turn onset | `0.20 m/s, 0.00 rad/s` for `2.0 s`, then `0.20 m/s, +0.30 rad/s` |
| Yaw reversal | `0.20 m/s, +0.30 rad/s` for `0.3 s`, then `0.20 m/s, -0.30 rad/s` |
| Reverse-turn | `0.20 m/s, -0.30 rad/s` (`W`+`D`) for `2.0 s`, then `-0.20 m/s, +0.30 rad/s` (`S`+`A`) for `0.2`, `0.4`, `0.6`, `1.0`, and `2.0 s` |
| Reverse-turn control | the same `W`+`D` prelude, then `-0.20 m/s, -0.30 rad/s` (`S`+`D`) for the same durations |
| Tap | a straight `0.20 m/s` run, then `0.20 m/s, +0.30 rad/s` for `0.1`, `0.2`, `0.3`, and `0.5 s`, with `0.5 s` straight between taps |

The probe loops over the sequences above; the only backend calls are
`execute_drive` once per phase and `step(1)` per tick. No scene is generated.

## Outcomes

### A held curve reaches the target; the onset does not

`0.20 m/s` with `+0.30 rad/s` turns `0.611 rad` in `2.0 s`, `0.306 rad/s`.
During the first `0.3 s` the measured yaw rate peaks at `+0.655 rad/s` before it
settles near `0.30 rad/s`; the two swivel angles swing through `0.4` to
`0.7 rad` while it does. A reversal of the yaw target at speed peaks at `+0.71`
and `-0.73 rad/s` against the `0.30 rad/s` target.

### A short reverse-turn turns the old way

After `2.0 s` of `W`+`D`, an `S`+`A` phase measures:

| `S`+`A` duration | Heading change | Forward | Lateral | Yaw rate |
| --- | --- | --- | --- | --- |
| `0.2 s` | `-0.057 rad` | `+0.001 m` | `-0.012 m` | `-0.30` to `-0.28 rad/s` |
| `0.4 s` | `-0.070 rad` | `-0.026 m` | `-0.013 m` | `-0.30` to `+0.24 rad/s` |
| `0.6 s` | `-0.003 rad` | `-0.068 m` | `+0.003 m` | `-0.30` to `+0.43 rad/s` |
| `1.0 s` | `+0.119 rad` | `-0.149 m` | `+0.024 m` | `-0.30` to `+0.43 rad/s` |
| `2.0 s` | `+0.420 rad` | `-0.358 m` | `+0.033 m` | `-0.30` to `+0.43 rad/s` |

The `S`+`D` control at the same durations measures `-0.057`, `-0.118`, `-0.179`,
`-0.300`, and `-0.602 rad`. The first `0.2 s` of `S`+`A` and `S`+`D` are
identical, because both wheel targets move the same way; the angular key has no
effect until the first wheel reaches its own setpoint.

### The ramp and the caster cross zero at different times

In a trace of the `S`+`A` phase, the yaw the rear-wheel targets ask for crosses
zero `0.40 s` after the target changes. The measured yaw crosses zero at
`0.33 s`, then peaks at `+0.423 rad/s` at `0.60 s` against the `0.30 rad/s`
target. The caster enters the phase at `-0.400` and `-0.843 rad` from the
`W`+`D` turn and spends the phase swinging to about `-3.5` and `-3.7 rad`, so it
is still turning the chassis after the differential has reversed.

### A tap turns further than the wheel differential asks

From a straight `0.20 m/s` run, a `0.2 s` turn tap measures `0.084 rad` of
heading. The kinematic wheel differential asks for about `0.048 rad`: the
differential reaches its `0.165 m/s` setpoint after `0.0825 s` at the
`10 rad/s^2` ramp, so the yaw target integrates `0.5 × 0.30 × 0.0825 + 0.30 ×
(0.2 − 0.0825)`. The `0.1 s` tap measures `0.032 rad`, the `0.3 s` tap
`0.106 rad`, and the `0.5 s` tap `0.166 rad`.

## What it means

The yaw the machine delivers is not a function of the current velocity target
alone. Two things carry it:

- The per-wheel ramp. Each rear wheel walks toward its own setpoint at
  `10 rad/s^2`, so a request that reverses the linear and angular targets
  together keeps the old differential for about `0.4 s`. That is enough for a
  short `S`+`A` to be indistinguishable from `S`+`D`, and for a policy that
  repositions with a reverse-turn to spend its first `0.4 s` turning the wrong
  way.
- The passive caster. Its swivel angle is not in the runtime state snapshot and
  no actuator command carries it. At the start of a reverse-turn it holds the
  angle the previous turn left it at, then swings through `180°`; the chassis
  yaw overshoots while it does. A held key converges, a tap or a reversal
  inside the swing does not.

## Limits

Flat plane, seed `41`, standard mechanism, no added mass. The generated
residential scene adds terrain and obstacles and is not part of this
measurement. No tyre force and no yaw-rate loop are in the backend; the numbers
belong to the differential drive and the passive caster of this revision.
