# Mast reach limits

The elevation band the mast works in, the stroke allowed at each angle, and the
glass reachable at each stand-off — and why those numbers and not others.

This is a derivation, not a measurement. Every input is a checked-in dimension,
a packaging-study result, or a stated product requirement. The values that are
still open are named at the end. The study does not select the extension
architecture, the mast mass case, or the elevation actuator; those are in
[mechanism](../../mechanism.md) and [the hardware decisions](../../ADR.md).

## What Decides The Limits

The mast is a lever of length `L` pivoting at height `h0`. With elevation `θ`
measured above the ground and the brush on the glass at horizontal distance `d`
from the pivot:

- brush height `H = h0 + L·sin θ`
- pivot stand-off `d = L·cos θ`
- stroke beyond the contracted mast `L − 1.5 m`

The product's stand-off is the **clearance from the chassis front to the wall**.
The pivot sits `0.525 m` behind that front in the stability parameter set, so
`d = clearance + 0.525 m`. (The articulated description puts the trunnion a
further `0.12 m` back; the band moves by about a degree either way.)

Two consequences carry the argument.

First, **the brush reaches an annulus, not a disc.** The mast contracts to
`1.5 m`, so the brush cannot come closer to the pivot than that. A point at
height `H` and pivot stand-off `d` is reachable only when
`1.5 m ≤ √(d² + (H − h0)²) ≤ 6.5 m`. A low pane therefore needs the base
*further* from the wall, not closer.

Second, **the band's ends are the corners of the operating domain**, not
preferences. The steepest angle comes from the closest clearance with the full
mast, and the shallowest from the lowest glass at the farthest clearance:

- `θ_max = acos((0.6 + 0.525) / 6.5) = 80.0°`
- `θ_min = atan((0.75 − 0.24) / (2.5 + 0.525)) = 9.6°`

The rest of this study supplies those four inputs and checks that the machine is
stable at both ends.

## The Glass That Has To Be Reached

The requirement is the **top of the glass** at the top and the **sill** at the
bottom, because the brush has to cover the pane, not just find its middle. The
heights below come from standard construction arithmetic — ceiling height,
floor zone, window head above the upper floor, and external ground about
`0.15 m` below finished floor. They are not a survey; the PRD's open question on
measured Irish and UK sites still owns that.

| House | Upper glass head | Ground-floor sill |
| --- | --- | --- |
| Ordinary modern two-storey | `4.6` to `5.0 m` | `0.9` to `1.0 m` |
| Above-average or period two-storey, `2.9` to `3.0 m` ceilings | `5.2` to `5.5 m` | `0.75` to `0.9 m` |
| Raised basement, Dublin Victorian and Georgian | `6.0` to `7.1 m` | `0.45` to `0.75 m` |

The scene generator matches the first column: `shell.py` stacks levels at `0.1`
and `2.9 m`, and the upper pane runs from `3.15 m` to `4.50 m`. Its ground-floor
sill is `0.75 m` where the entrance is raised and `1.0 m` otherwise, and the
garden-level window of a raised basement is already marked unreachable. A
raised-basement generated house reaches higher still: in the
`dublin-raised-basement-terrace` profile, seed `100891` produces an upper front
pane from `5.95 m` to `7.08 m`, and the generated job specification counts it
among its `18` required panes even though the scene object carries
`reachable=false`.

The design targets are therefore a **`5.5 m` head** and a **`0.75 m` sill**. The
head covers the ordinary and above-average two-storey; the sill is the lowest
counted glass in the generator. The `1 m` between the head target and the
`6.5 m` mast is the margin for a house that sits above its street and for uneven
ground.

## Which Machine This Describes

The limits are computed on the packaging study's machine, because that is the
only mass budget with a component breakdown:

| Input | Value | Source |
| --- | --- | --- |
| Chassis, empty | `21.8 kg` | [the packaging study](../base-internal-mass-layout/README.md) |
| Tank at full | `10.0 kg` | [the packaging study](../base-internal-mass-layout/README.md) |
| Mast, pessimistic case | `8.0 kg` | `PHY-010` |
| Cleaning head | `0.75 kg` | brush `0.5 kg` plus camera and compliance |
| Mast pivot height | `0.24 m` | `config/stability/p0-feasibility-v1.json` |
| Pivot behind the chassis front | `0.525 m` | `0.75 m` chassis, pivot `0.15 m` behind centre |
| Support feet | front `(0.492, ±0.322) m`, rear `(-0.30, ±0.275) m` | `p0_robot.urdf` |
| Required centre-of-mass clearance | `0.15 m` inside the front support line | proposed here |

The shipped stability parameter set uses a `10 kg` chassis and no water, so it
reports smaller reach than this table for the same pose. Which mass the gate
describes is not settled; it is in the open questions.

## The Two Ends Of The Band

**The bottom is `10°`.** It is the lowest angle at which the brush can touch a
`0.75 m` sill from the farthest clearance:

| Sill | Clearance | Angle | Stroke needed |
| --- | --- | --- | --- |
| `0.75 m` | `2.5 m` | `9.6°` | `1.05 m` |
| `0.90 m` | `2.5 m` | `12.3°` | `1.18 m` |
| `1.00 m` | `2.5 m` | `14.1°` | `1.21 m` |

All three poses are stable with more than `0.25 m` of centre-of-mass clearance,
and the stroke each needs is below the `1.98 m` allowed at `10°`. Going below
`10°` gains nothing the domain asks for; the brush would simply be below the
lowest glass.

The same table shows why the stand-off is not free: a `0.75 m` sill is reachable
from about `0.9` to `2.4 m` of clearance and from no closer, because the mast
cannot contract below `1.5 m`. Close clearances only reach high panes.

**The top is `80°`.** It is what the closest permitted clearance requires with
the full mast: the brush has to be `1.125 m` from the pivot while `6.5 m` of
mast is extended, which is `acos(1.125 / 6.5)`. At `90°` the brush would be
directly above the pivot and could touch no wall the chassis does not touch
first.

Ten degrees short of vertical is also the right side of the contact and wind
trade:

- **Contact control.** The wall-normal effect of an extension is `cos θ`. At
  `80°` a `10 mm` extension moves the brush `1.7 mm` toward the glass; at `75°`
  it moves `2.6 mm`; at `90°` it moves nothing, so the mast cannot press the
  brush in at all.
- **Wind and the actuator.** A vertical mast has no gravity bias in either
  lateral direction and puts its tip at the highest point, so every disturbance
  is held by the actuator. At full extension a `10 m/s` lateral wind on the
  mast's `0.31 m²` projected area — about `21 N` — is roughly `68 N·m` at the
  elevation joint, against the `100 N·m` the P0 joint allows.

The travel pose is `75°`, inside the band. A contracted mast at that angle is
short enough for transport and low enough for the chassis envelope, and it is
the pose the mobility interlock validates.

## The Stroke At Each Angle

The permitted stroke falls as the mast comes down, because the forward offset of
the mast grows as `cos θ` while the support line does not. The criterion is a
required centre-of-mass clearance inside the front support line, not an absolute
moment: `20 N·m` at about `40 kg` is `5 cm` of travel, which allows full stroke
at `50°` where the centre of mass is `6 cm` inside the line.

| Elevation | Allowed stroke | Mast length | Brush height | Horizontal reach |
| --- | --- | --- | --- | --- |
| `10°` | `1.98 m` | `3.48 m` | `0.84 m` | `3.43 m` |
| `15°` | `2.05 m` | `3.55 m` | `1.16 m` | `3.43 m` |
| `20°` | `2.15 m` | `3.65 m` | `1.49 m` | `3.43 m` |
| `25°` | `2.28 m` | `3.78 m` | `1.84 m` | `3.43 m` |
| `30°` | `2.46 m` | `3.96 m` | `2.22 m` | `3.43 m` |
| `35°` | `2.68 m` | `4.18 m` | `2.64 m` | `3.42 m` |
| `40°` | `2.97 m` | `4.47 m` | `3.11 m` | `3.42 m` |
| `45°` | `3.35 m` | `4.85 m` | `3.67 m` | `3.43 m` |
| `50°` | `3.83 m` | `5.33 m` | `4.32 m` | `3.43 m` |
| `55°` | `4.47 m` | `5.97 m` | `5.13 m` | `3.42 m` |
| `60°` | `5.00 m` | `6.50 m` | `5.87 m` | `3.25 m` |
| `65°` | `5.00 m` | `6.50 m` | `6.13 m` | `2.75 m` |
| `70°` | `5.00 m` | `6.50 m` | `6.35 m` | `2.22 m` |
| `75°` | `5.00 m` | `6.50 m` | `6.52 m` | `1.68 m` |
| `80°` | `5.00 m` | `6.50 m` | `6.64 m` | `1.13 m` |

The machine is `1.5 m` contracted, so the stroke column is the `5 m` semantic
extension and the mast length is `1.5 m` plus it. Full stroke is available from
about `60°`; below that the stroke must shrink, to `2 m` at the bottom of the
band.

## Reach At Each Clearance

The reachable band at each chassis clearance, from the annulus and the two angle
limits:

| Clearance | Highest glass | Lowest glass |
| --- | --- | --- |
| `0.6 m` | `6.62 m` | `1.23 m` |
| `1.0 m` | `6.56 m` | `0.51 m` |
| `1.4 m` | `6.45 m` | `0.58 m` |
| `1.7 m` | `6.35 m` | `0.63 m` |
| `2.0 m` | `6.23 m` | `0.69 m` |
| `2.5 m` | `5.99 m` | `0.77 m` |

Three consequences belong in the operating domain:

- **Height is set by the mast, not the clearance.** Between `0.6` and `2.5 m` of
  clearance the top of the reach varies by about `0.6 m`, because the mast leans
  to keep the brush on the wall.
- **Low glass needs distance.** The brush cannot come closer than the `1.5 m`
  contracted mast, so a `0.75 m` sill needs about `0.9` to `2.4 m` of clearance.
  The closest clearances are for high panes, where the mast is nearly vertical.
- **Sideways motion is nearly free.** Sweeping the far edge of a `1.5 m` pane at
  `75°` needs `±28°` of yaw and about `1 %` more mast length; height does not
  change with yaw.

## The Head Has To Stay Flat

The brush face is perpendicular to the mast, so its angle to the glass is
`90° − θ`. Across the band that is `80°` at the bottom and `10°` at the top. A
brush `0.12 m` tall with `20 mm` of compliance stays flat only within about
`10°`, and a fixed mounting angle covers about `20°` of the band.

So the band and a rigidly mounted head cannot both hold. Either the head
articulates — a passive swivel that the contact force aligns to the glass is the
cheapest candidate — or the product serves a much narrower band. The current
description mounts the head rigidly with passive compliance, which works near
the top of the band and not at the bottom.

## What Changes Each Number

| Change | Effect |
| --- | --- |
| Lowest counted sill `0.9 m` instead of `0.75 m` | bottom of the band rises to `12°` |
| Lowest counted sill `1.0 m` | bottom rises to `14°` |
| Farthest clearance `1.8 m` instead of `2.5 m` | bottom rises to `12°` for a `0.75 m` sill |
| Closest clearance `1.0 m` instead of `0.6 m` | top of the band falls to `76°` |
| Required clearance `0.10 m` | full stroke from `54°` instead of `59°` |
| Required clearance `0.20 m` | full stroke from `63°` |
| Heavier base | more stroke at every angle, because the restoring moment grows |
| Reach `7.2 m` instead of `6.5 m` | covers a `7.1 m` raised-basement head; adds mast mass, wind area, and stiffness cost |

## Reproduce

The tables come from the shipped evaluator with the packaging study's mass and
the proposed clearance:

```python
study = load_stability_parameters(Path("config/stability/p0-feasibility-v1.json"))
study = study.model_copy(update={
    "chassis_mass_kg": 21.8,
    "chassis_com_m": Point3D(x_m=-0.051, y_m=0.0, z_m=0.089),
    "tank_capacity_kg": 10.0,
    "cleaning_head_mass_kg": 0.75,
    "mast_retracted_length_m": 1.5,
    "maximum_extension_m": 5.0,
    "support_points": (
        SupportPoint(support_id="front_left", x_m=0.492, y_m=0.322, minimum_load_n=50.0),
        SupportPoint(support_id="front_right", x_m=0.492, y_m=-0.322, minimum_load_n=50.0),
        SupportPoint(support_id="rear_left", x_m=-0.30, y_m=0.275, minimum_load_n=10.0),
        SupportPoint(support_id="rear_right", x_m=-0.30, y_m=-0.275, minimum_load_n=10.0),
    ),
})
evaluator = StabilityEvaluator(study)
```

Evaluate `MastMassCase.HEAVY` at full tank, zero wind, and zero slope; raise the
extension in `1 cm` steps and keep the largest one whose
`projected_center_of_mass(...).x_m` stays `0.15 m` inside `x = 0.492 m`.

## Open questions

- Does the head articulate? The band needs `70°` of face travel and a fixed
  mount covers about `20°`. If it does not, the low half of the band is
  unreachable and the band must be narrowed to what the head does.
- Which mass does the stability gate use? This table uses the packaging study;
  `p0-feasibility-v1` uses a `10 kg` chassis and no water.
- Is `0.15 m` the required centre-of-mass clearance? `0.10 m` allows full stroke
  from `54°`, `0.20 m` from `63°`.
- Are garden-level windows at `0.45 m` in scope? They are excluded today, and
  including them pushes the bottom of the band to about `8°`.
- What lateral wind is the band expected to work in? At full stroke the lateral
  limit is about `10 m/s`, so the top of the band is a calm-weather pose.
