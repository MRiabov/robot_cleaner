# Mast reach limits

The working elevation band the mast works in, the stroke allowed at each angle,
and the glass reachable at each stand-off — and why those numbers and not
others.

This is a derivation, not a measurement. Every input is a checked-in dimension,
a packaging-study result, or a stated product requirement. The values that are
still open are named at the end. The study does not select the extension
architecture, the mast mass case, or the elevation actuator; those are in
[mechanism](../../../mechanism.md) and
[the hardware decisions](../../../ADR.md).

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
further `0.12 m` back; the working elevation band moves by about a degree either
way.)

Two consequences carry the argument.

First, **the brush reaches an annulus, not a disc.** The mast contracts to
`1.5 m`, so the brush cannot come closer to the pivot than that. A point at
height `H` and pivot stand-off `d` is reachable only when
`1.5 m ≤ √(d² + (H − h0)²) ≤ 6.5 m`. A low pane therefore needs the base
*further* from the wall, not closer.

Second, **the working elevation band's ends follow from two working rules and
one cost trade.** The upper storeys are worked with the mast extended and the
ground floor with it contracted. A contracted mast reaches the sill at
`asin(0.51 / 1.5) = 20°`, but the elevation linkage stops at `30°`: the last ten
degrees need a longer elevation stroke and a stronger linkage, which is a
mechanism cost the product does not need to pay. At `30°` the brush reaches
about `1.0 m`, and the `0.25 m` strip above the sill is best-effort, so nothing
the product promises is lost. The top is the closest clearance with the full
mast.

- `θ_max = acos((0.6 + 0.525) / 6.5) = 80.0°`
- `θ_min = 30°`, the linkage floor; the sill alone would need `20°`

The rest of this study supplies those four inputs and checks that the machine is
stable at both ends.

## The Glass That Has To Be Reached

The requirement is the **top of the glass** at the top and the **sill** at the
bottom, because the brush has to cover the pane, not just find its middle. The
heights below come from standard construction arithmetic — ceiling height,
floor zone, window head above the upper floor, and external ground about
`0.15 m` below finished floor. They are not a survey; the PRD's open question on
measured Irish and UK job sites still owns that.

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
counted glass in the generator. The brush stops about `0.25 m` above the sill,
because rinse water running down the glass cleans that strip, so the lowest
glass it has to touch is about `1.0 m`. The `1 m` between the head target and
the `6.5 m` mast is the margin for a house that sits above its street and for
uneven ground.

## Which Machine This Describes

The limits are computed on the packaging study's machine, because that is the
only mass budget with a component breakdown. The machine now carries that
breakdown as one component list, and the gate reads the same list:

| Input | Value | Source |
| --- | --- | --- |
| Chassis, empty | `22.773 kg` | the machine's component list ([ADR 18](../../../ADR.md#18-one-component-list-carries-the-machines-mass)); the study is `21.813 kg` |
| Tank at full | `9.98 kg` | [the packaging study](../base-internal-mass-layout/README.md) |
| Mast, design case | `4.5 kg` | `PHY-010` |
| Cleaning head | `0.5 kg` | the gate's head mass |
| Mast pivot height | `0.23 m` above the support plane | the chassis frame's `0.075 m` plus its `0.155 m` height |
| Pivot behind the chassis front | `0.525 m` | `0.75 m` chassis, pivot `0.15 m` behind centre |
| Support feet | front `(0.492, ±0.322) m`, rear `(-0.30, ±0.275) m` | `p0_robot.urdf` |
| Required centre-of-mass clearance | `0.15 m` inside the front support line | proposed here |

The shipped stability parameter set carries the same components and the same
tank, so it reports the same reach as the recomputed column below. The study's
own table is kept as the earlier arithmetic on `21.8 kg`; the machine is
`0.96 kg` heavier because of the parts the study does not describe
([ADR 18](../../../ADR.md#18-one-component-list-carries-the-machines-mass)).

## The Two Ends Of The Working Elevation Band

**The bottom is `30°`.** It is a mechanism choice, not a glass requirement. A
ground-floor pane is worked with the mast contracted, so the brush is `1.5 m`
from the pivot, and the floor of the working elevation band decides how far down
the brush reaches:

| Floor | Brush reaches | Glass left above the sill |
| --- | --- | --- |
| `20°` | `0.75 m` | none |
| `30°` | `0.99 m` | none, inside the `0.25 m` best-effort strip |
| `40°` | `1.20 m` | about `0.2 m` beyond the strip |

At `30°` the robot stands about `0.8 m` from the wall, and the brush reaches
`1.0 m`: the `0.25 m` below that is the strip the water running down cleans
anyway. A floor of `20°` would brush the sill, but it doubles the travel the
elevation linkage has to cover. A floor of `40°` would leave glass above the
strip unbrushed. `30°` is the point where the mechanism stays ordinary and the
product still promises the whole pane.

The strip is an allowance, not a target: the pass aims for the sill, and stops
higher only when the pose cannot go lower. Its size is an assumption, not a
measurement; it is in the open questions.

The contracted mast is what makes this tractable. Extending it to reach the same
sill from `2.5 m` back would flatten the mast to about `10°`, which is a
knee-high mast across the whole front garden and not a pose the machine should
be built for. A ground-floor pane the robot cannot reach from about one mast
length is a special case, not a design case.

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

The travel pose is `75°`, inside the working elevation band. A contracted mast
at that angle is short enough for transport and low enough for the chassis
envelope, and it is the pose the mobility interlock validates.

## The Stroke At Each Angle

The permitted stroke falls as the mast comes down, because the forward offset of
the mast grows as `cos θ` while the support line does not. The criterion is a
required centre-of-mass clearance inside the front support line, not an absolute
moment.

| Elevation | Allowed stroke | Mast length | Brush height | Horizontal reach |
| --- | --- | --- | --- | --- |
| `30°` | `4.23 m` | `5.73 m` | `3.10 m` | `4.96 m` |
| `35°` | `4.41 m` | `5.91 m` | `3.63 m` | `4.84 m` |
| `40°` | `4.65 m` | `6.15 m` | `4.19 m` | `4.71 m` |
| `45°` | `4.95 m` | `6.45 m` | `4.80 m` | `4.56 m` |
| `50°` | `5.00 m` | `6.50 m` | `5.22 m` | `4.18 m` |
| `55°` | `5.00 m` | `6.50 m` | `5.56 m` | `3.73 m` |
| `60°` | `5.00 m` | `6.50 m` | `5.87 m` | `3.25 m` |
| `65°` | `5.00 m` | `6.50 m` | `6.13 m` | `2.75 m` |
| `70°` | `5.00 m` | `6.50 m` | `6.35 m` | `2.22 m` |
| `75°` | `5.00 m` | `6.50 m` | `6.52 m` | `1.68 m` |
| `80°` | `5.00 m` | `6.50 m` | `6.64 m` | `1.13 m` |

The machine is `1.5 m` contracted, so the stroke column is the `5 m` semantic
extension and the mast length is `1.5 m` plus it. Full stroke is available from
about `46°`; below that the stroke falls slowly, to about `4.2 m` at the bottom
of the working elevation band.

The table uses the packaging study's `21.8 kg` chassis, a full tank, and the
`4.5 kg` sequential design mast
([ADR 11](../../../ADR.md#11-the-mast-extends-sequentially)) at the required
`0.15 m` clearance. Its four sections are `0.72`, `1.08`, `1.26`, and `1.44 kg`
from the top down, the URDF tube proportion scaled to `4.5 kg`.

Recomputed on the machine's component list, the same criterion allows less:
`3.92 m` at `30°`, `4.07` at `35°`, `4.28` at `40°`, `4.54` at `45°`, `4.88` at
`50°`, and the full `5 m` from `55°`. The difference is `0.31 m` at the bottom
and closes to zero by `55°`; it is the tank's centre, the trim the study draws
with the legs stowed, and the parts the study does not describe. The shipped
`p0-mast-stroke-v1` curve carries the recomputed column, because that is the
machine the gate refuses a pose on.

## Reach At Each Clearance

The reachable working elevation band at each chassis clearance, from the annulus
and the two angle limits:

| Clearance | Highest glass | Lowest glass |
| --- | --- | --- |
| `0.6 m` | `6.62 m` | `1.23 m` |
| `0.8 m` | `6.58 m` | `1.00 m` |
| `1.0 m` | `6.56 m` | `1.12 m` |
| `1.4 m` | `6.45 m` | `1.35 m` |
| `2.0 m` | `6.23 m` | `1.70 m` |
| `2.5 m` | `5.99 m` | `1.99 m` |

Three consequences belong in the operating domain:

- **Height is set by the mast, not the clearance.** Between `0.6` and `2.5 m` of
  clearance the top of the reach varies by about `0.6 m`, because the mast leans
  to keep the brush on the wall.
- **Low glass is worked from about one mast length.** The brush cannot come
  closer than the `1.5 m` contracted mast, so the lowest glass is reached at
  about `0.8 m` of clearance; further back the same glass needs a flatter mast,
  and beyond that it is a special case. High panes are the opposite: they want
  the closest clearance and a nearly vertical mast.
- **Sideways motion is nearly free.** Sweeping the far edge of a `1.5 m` pane at
  `75°` needs `±28°` of yaw and about `1 %` more mast length; height does not
  change with yaw.

## The Head Has To Stay Flat

The brush face is perpendicular to the mast, so its angle to the glass is
`90° − θ`. Across the working elevation band that is `60°` at the bottom and
`10°` at the top. A brush `0.12 m` tall with `20 mm` of compliance stays flat
only within about `10°`, and a fixed mounting angle covers about `20°` of the
working elevation band.

So the working elevation band and a rigidly mounted head cannot both hold.
Either the head articulates — a passive swivel that the contact force aligns to
the glass is the cheapest candidate — or the product serves a much narrower
working elevation band. The current description mounts the head rigidly with
passive compliance, which works near the top of the working elevation band and
not at the bottom.

## What Changes Each Number

| Change | Effect |
| --- | --- |
| Lowest counted sill `0.9 m` instead of `0.75 m` | the `30°` floor reaches `0.99 m`, so the gap shrinks to `0.09 m` |
| Best-effort strip `0.15 m` instead of `0.25 m` | `0.09 m` of glass falls outside it |
| Best-effort strip `0.30 m` | the whole gap is inside it |
| Closest clearance `1.0 m` instead of `0.6 m` | top of the working elevation band falls to `76°` |
| Required clearance `0.10 m` | full stroke from `38°` instead of `46°` |
| Required clearance `0.20 m` | full stroke from `53°` |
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

Evaluate `MastMassCase.DESIGN` at full tank, zero wind, and zero slope; raise
the extension in `1 cm` steps and keep the largest one whose
`projected_center_of_mass(...).x_m` stays `0.15 m` inside `x = 0.492 m`.

## Open questions

- Is the best-effort strip `0.25 m`? It does not move the working elevation
  band; it decides how much glass a floor of `30°` may leave and still count the
  pane complete.
- Does the head articulate? The working elevation band needs `50°` of face
  travel and a fixed mount covers about `20°`. If it does not, the low half is
  unreachable and the working elevation band must be narrowed to what the head
  does.
- Is `0.15 m` the required centre-of-mass clearance? `0.10 m` allows full stroke
  from `38°`, `0.20 m` from `53°`.
- Are garden-level windows at `0.45 m` in scope? They are excluded today, and
  including them pushes the bottom of the working elevation band to about `8°`.
- What lateral wind is the working elevation band expected to work in? At full
  stroke the lateral limit is about `10 m/s`, so the top of the working
  elevation band is a calm-weather pose.

## Resolved questions

- Which mass does the stability gate use? *Answered (owner, 2026-11-02):* the
  packaging study's `21.8 kg` chassis plus its `10 kg` tank, which is the P0 and
  P1 machine. The `10 kg` chassis is a P2/P3 target; `p0-feasibility-v1` must be
  corrected to the packaging-study mass.
