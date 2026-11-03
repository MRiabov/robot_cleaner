# Mast command lead: bug report

Status (2026-11-03): the section-split defect is fixed (`dd92338c`); the
wound-up mast velocity command is specified in
[runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine)
and not implemented.

The measurements behind two defects of one shape: the adapter acted on the pose
it expected instead of the pose it measured, and nothing reported the
difference. The durable rule is in
[runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine).
This page keeps the measurements and the anti-patterns, and it is deleted when
the batch closes.

## What a person saw

In mast operation the brush was driven up and into the window head. The machine
then ignored the controls: `Ctrl` was held for about five seconds before the
mast moved at all. Nothing was reported — no fault, no refusal, no readout line.
The yellow sphere drawn to show "where I commanded versus where it is" tracked
the red one and showed nothing.

## Defect 1: the mast velocity command wound up under contact

Reproduced headless at the reported pose: seed `801`, profile
`dublin-operable-windows`, approach spawn, chassis `x = 7.62`, `y = 7.02`,
yaw `29.8°`. Held `A` + `Space` for `10 s`, then `Ctrl` for `8 s`.

| t | commanded extension | measured extension | lead | brush (y, z) |
| --- | --- | --- | --- | --- |
| 5.0 s | 1.137 | 1.111 | +0.03 m | (7.89, 4.46), moving |
| 5.5 s | — | — | — | hits the front elevation at y ≈ 8.08 |
| 10.0 s (Ctrl) | 2.452 | 1.260 | **+1.19 m** | (8.06, 4.52), stuck |
| 16.5 s | 1.295 | 1.275 | +0.02 m | still stuck |
| 17.0 s | — | — | — | first movement |

The brush took `6.95 s` after `Ctrl` to drop `5 mm`. In free space the actuator
command leads the joint by about `2 cm` and the brush reverses `0.08 s` after
`Ctrl`, so contact is the trigger, not the speed.

Cause, in three parts:

1. `_apply_mast_velocity` added `rate × tick` to the commanded pose every tick
   and clamped only to the joint travel (`0` to `5 m`), never to the measured
   joint. The reason the clamp was absent is sound — a held mast must not follow
   gravity sag — but it also let the actuator command climb while the joint
   stayed put.
2. The direction was solved from the **measured** pose and the result was added
   to the **commanded** pose, already `1.2 m` away. While `Ctrl` was held, the
   commanded elevation kept rising, `0.53` to `0.80 rad`, so the machine was
   told to tilt further into the wall while the person asked for "down".
3. Every one of those actuator commands returned `SUCCEEDED`. The runtime saw a
   healthy machine, and the only diagnostic in the window answered a different
   question: it compared the rigid kinematics at the measured pose with the tuft
   tips, so it could show mast bending but never the lead.

## Defect 2: the section split ran open-loop

Reproduced at the same seed and spawn with elevation `0.26 rad` and a mast pose command
asking for `5.0 m` of extension. The tip stalled at `1.08 m` against the gutter, and
the two lower sections still extended to `1.25 m` each:

| | base | section 2 | section 3 | tip |
| --- | --- | --- | --- | --- |
| before | 1.245 | 1.245 | 1.246 | 0.073 |
| after | 0.191 | 1.245 | 1.246 | 1.128 |

The split was sequential on paper only. The four per-section targets were
written from the commanded extension, so a tip that could not move did not stop
the sections under it. The `0.191 m` left after the fix is the base travel that
carried the tip to the soffit before contact; once the tip was measurably short,
further extension changed nothing.

Fixed in `dd92338c`: the gate is measured travel, walking from tip to base, and
retraction is never held. On open ground all four sections still reach
`1.25 m`, total `4.997 m`.

## What not to do

- Do not add a rate to a pose the machine is not in. If a direction is solved at
  the measured pose, integrate it there.
- Do not let an actuator command lead the measurement without a bound. A bound
  that is never pulled back keeps the anti-sag reason and still caps a reversal
  at the bound.
- Do not decide that a mechanism part has arrived from its setpoint. Measured
  travel decides, or a blocked tip spends the strokes below it.
- Do not compare an expectation with an expectation. The marker that was meant
  to show commanded versus measured drew two measured quantities, so the one
  number that mattered was not drawn anywhere.
- Do not let a blocked mast axis be silent. `SUCCEEDED` on an actuator command that
  produced no motion is the report that hid the defect.
- Do not use the deflection fault as the pressing-force limit. It is confirmed
  over `0.25 s`, which is a bend the person has already seen; a stalled axis
  needs its own effort bound (`ARM-014`).

## What the fix has to show

1. After contact, a reversal starts within the lead bound: `0.2 s` of travel at
   each axis's maximum rate, `0.12 m` extension, `0.04 rad` elevation, and
   `0.06 rad` yaw.
2. A blocked mast axis is reported, in the readout and in the session log, and it
   keeps the active operator in control rather than dropping the machine to
   `STABILIZING`.
3. The yellow sphere sits at the applied brush point, the one the servos chase.
   In this reproduction
   that is `1.2 m` above the red one before the reversal and within the bound
   after it.
4. A waypoint whose measured joint is short of the setpoint is not counted as
   reached, so a blocked cleaning move is a refused waypoint rather than a
   stroke the run never made.
5. Pressing force stays inside its bound (`ARM-014`): a held key against a
   window side stops the mast at the declared effort instead of the actuator's
   own limit, so the mast does not bend while the person keeps pressing.
