# Mast reach limits

The elevation band the mast works in, the extension allowed at each angle, and
the glass height reachable at each stand-off — and why those numbers and not
others.

This is a derivation, not a measurement. Every input is a checked-in dimension,
a packaging-study result, or a stated product requirement. The input values that
are still open are named at the end. The study does not select the extension
architecture, the mast mass case, or the elevation actuator; those are in
[mechanism](../../mechanism.md) and [the hardware decisions](../../ADR.md).

## What Decides The Envelope

The mast is a lever of length `L` pivoting at height `h0`. With elevation
`θ` measured above the ground and the brush on the glass at horizontal distance
`d` from the pivot:

- brush height `H = h0 + L·sin θ`
- stand-off `d = L·cos θ`
- stroke beyond the contracted mast `L − 1.5 m`

Two consequences carry the argument.

First, **height is nearly `L` itself.** At the top of a two-storey house the
mast is close to vertical, so the stand-off costs almost nothing and the
reachable height is set by the mast length. A mast that is `0.2 m` short cannot
be rescued by standing closer.

Second, **the wall-normal effect of an extension is `cos θ` per metre.** At
`75°` a `10 mm` extension moves the brush `2.6 mm` toward the glass; at `85°` it
moves `0.9 mm`; at `90°` it moves nothing, so the machine cannot press the brush
into the glass at all.

## The Glass That Has To Be Reached

The requirement is the **top of the glass**, because the brush has to cover the
pane, not just find its sill. The heights below come from standard construction
arithmetic — ceiling height, floor zone, window head above the upper floor, and
external ground about `0.15 m` below finished floor. They are not a survey; the
PRD's open question on measured Irish and UK sites still owns that.

| House | Top of the upper glass above ground |
| --- | --- |
| Ordinary modern two-storey | `4.6` to `5.0 m` |
| Above-average or period two-storey, `2.9` to `3.0 m` ceilings | `5.2` to `5.5 m` |
| Raised basement, Dublin Victorian and Georgian | `6.0` to `7.1 m` |

The scene generator matches the first row: `shell.py` stacks levels at `0.1` and
`2.9 m`, and the upper pane runs from `3.15 m` to `4.50 m`. A raised-basement
house reaches higher still: in the `dublin-raised-basement-terrace` profile,
seed `100891` produces an upper front pane from `5.95 m` to `7.08 m`, and the
generated job specification counts it among its `18` required panes even though
the scene object carries `reachable=False`.

The design target is **`5.5 m`**: it covers the ordinary and above-average
two-storey, which is most of the target segment. The `1 m` between that and the
`6.5 m` full reach is the margin for a house that sits above its street and for
uneven ground; the sideways sweep is separate and nearly free, as shown below.
Raised-basement upper floors are the open case, and they are named in the
questions at the end.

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
| Support feet | front `(0.492, ±0.322) m`, rear `(-0.30, ±0.275) m` | `p0_robot.urdf` |
| Required centre-of-mass clearance | `0.15 m` inside the front support line | proposed here |

The shipped stability parameter set uses a `10 kg` chassis and no water, so it
reports smaller reach than this table for the same pose. Which mass the gate
describes is not settled; it is in the open questions.

## Why The Mast Cannot Stand Vertical

Three costs rise as the mast approaches vertical:

- **Contact control disappears.** The wall-normal gain is `cos θ`. At `75°` a
  `10 mm` extension moves the brush `2.6 mm`; at `85°` it moves `0.9 mm`; at
  `90°` the extension cannot change the contact force at all.
- **The tip is highest and the wind lever longest.** The mast tip sits `0.22 m`
  higher at `90°` than at `75°`, so a `10 m/s` lateral wind on the mast's
  `0.31 m²` projected area — about `21 N` — applies its largest moment to the
  base when the mast is upright. At full extension that is about `68 N·m` at
  the elevation joint, against the `100 N·m` the P0 joint allows.
- **The actuator carries everything.** A vertical mast has no gravity bias in
  either lateral direction, so every disturbance is held by the actuator rather
  than by geometry.

Against that, the last `15°` before vertical buys `0.22 m` of height and about
`2 %` of lateral wind capability, and gives up the contact gain entirely. The
band therefore stops at `75°`. A lower top is also defensible: `70°` costs
`0.17 m` of reach and returns about `32 %` more contact gain.

## Why The Mast Cannot Lie Low

At elevation `θ` the brush sits `L·cos θ` forward of the pivot, and that forward
offset is what tips the machine. The base must keep its centre of mass inside
the front support line by the required clearance; as the mast comes down, the
permitted stroke falls with it.

At `40°` with the full `5 m` stroke the centre of mass is `3 cm` *beyond* the
front support line and the machine falls. The stroke allowed at each angle is in
the next section.

The useful low case sets the bottom of the band. A ground-floor head at `2.4 m`
seen from the maximum `2.5 m` stand-off needs about `41°` and `1.8 m` of stroke.
At `30°` the same stand-off reaches `2.2 m` only from `3.4 m` back, outside the
operating domain, so `30°` buys nothing. **`40°` is the bottom of the band**,
which leaves about one degree to spare on that case, and the stiffness of the
machine limits the stroke there rather than the angle.

## The Working Band

The band is `40°` to `75°` above the ground, with the travel pose at `75°` and
full stroke available only from about `60°`.

| Elevation | Allowed stroke | Mast length | Brush height | Horizontal reach |
| --- | --- | --- | --- | --- |
| `40°` | `2.97 m` | `4.47 m` | `3.11 m` | `3.42 m` |
| `45°` | `3.35 m` | `4.85 m` | `3.67 m` | `3.43 m` |
| `50°` | `3.83 m` | `5.33 m` | `4.32 m` | `3.43 m` |
| `55°` | `4.47 m` | `5.97 m` | `5.13 m` | `3.42 m` |
| `60°` | `5.00 m` | `6.50 m` | `5.87 m` | `3.25 m` |
| `65°` | `5.00 m` | `6.50 m` | `6.13 m` | `2.75 m` |
| `70°` | `5.00 m` | `6.50 m` | `6.35 m` | `2.22 m` |
| `75°` | `5.00 m` | `6.50 m` | `6.52 m` | `1.68 m` |

The machine is `1.5 m` contracted, so the stroke column is the `5 m` semantic
extension and the mast length is `1.5 m` plus it.

## Reach At Each Stand-off

At `75°` with `6.5 m` of mast, the highest glass a pose can touch is
`H = 0.24 + min(d·tan 75°, √(6.5² − d²))`:

| Stand-off | Highest brushable glass |
| --- | --- |
| `0.6 m` | `2.48 m` |
| `1.0 m` | `3.97 m` |
| `1.4 m` | `5.46 m` |
| `1.7 m` | `6.51 m` |
| `2.0 m` | `6.42 m` |
| `2.5 m` | `6.24 m` |

Three consequences belong in the operating domain:

- **A tall pane needs a stand-off.** The `5.5 m` target is reachable only from
  about `1.4 m` back or more, because a near-vertical mast cannot press a brush
  `0.5 m` from its own pivot.
- **The closest stand-off is the chassis, not the brush.** The pivot is
  `0.525 m` behind the front of the chassis, so `0.6 m` is the practical floor
  and `0.5 m` was never a pose.
- **Sideways motion is nearly free.** Sweeping the far edge of a `1.5 m` pane at
  `75°` needs `±28°` of yaw and about `1 %` more mast length; height does not
  change with yaw. The sideways allowance is a yaw range, not a reach margin.

## What Changes Each Number

| Change | Effect |
| --- | --- |
| Required clearance `0.10 m` | full stroke from `54°` instead of `59°` |
| Required clearance `0.15 m` | full stroke from `59°` |
| Required clearance `0.20 m` | full stroke from `63°` |
| Heavier base | more stroke at every angle, because the restoring moment grows |
| Reach `7.2 m` instead of `6.5 m` | covers a `6.5 m` head; adds mast mass, wind area, and stiffness cost |
| Head target `5.0 m` instead of `5.5 m` | needs `4.95 m` of mast at `75°`; `6.5 m` would carry `1.5 m` of unused margin |

The clearance criterion is doing real work, and the shipped parameter set's
`20 N·m` minimum is a poor substitute: at about `40 kg` it is `5 cm` of
centre-of-mass travel, which allows full stroke at `50°` where the centre of
mass is `6 cm` inside the front line.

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

- Is `5.5 m` the right head target, or does the first product have to cover
  raised-basement upper floors at `6.0` to `7.1 m`? Covering them needs about
  `7.2 m` of reach, a heavier mast, and a lower wind limit.
- Is `0.15 m` the required centre-of-mass clearance? `0.10 m` allows full stroke
  from `54°`, `0.20 m` from `63°`, and the choice moves every row of the table.
- Should the joint travel cover the band? The P0 description travels `55°` to
  `90°` above the ground, so it permits `15°` the product forbids and denies
  `15°` the band needs at the low end.
- Which mass does the stability gate use? This table uses the packaging study;
  `p0-feasibility-v1` uses a `10 kg` chassis and no water.
- What lateral wind is the band expected to work in? At full stroke the lateral
  limit is about `10 m/s`, so the top of the band is a calm-weather pose.
