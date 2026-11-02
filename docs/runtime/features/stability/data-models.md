# Stability data models

## Models

### `StabilityParameters`

The versioned feasibility assumptions. Checked in at
`config/stability/p0-feasibility-v1.json` with `revision` `p0-feasibility-v1`.
The mass rows, the chassis height, and the tank's capacity and centre are not
repeated in that file: the loader reads them from
`config/hardware/mass-components.json`, the one list the mechanism build also
reads
([ADR 18](../../../hardware/ADR.md#18-one-component-list-carries-the-machines-mass)).

| Field | Type | Unit | Value in that revision |
| --- | --- | --- | --- |
| `revision` | string | — | `p0-feasibility-v1` |
| `components` | tuple of `MassComponent`, `>= 1` | kg, m | the machine's parts, chassis frame |
| `chassis_height_m` | float, `> 0` | m | `0.155` |
| `tank_capacity_kg` | float, `>= 0` | kg | `9.98` |
| `tank_com_m` | `Point3D` | m | the tank shell's centre |
| `mast_base_m` | `Point3D` | m | where the mast is carried |
| `mast_retracted_length_m` | float, `>= 0` | m | `1.5` |
| `mast_cases` | map of `MastMassCase` to `MastMassModel` | kg | three cases |
| `cleaning_head_mass_kg` | float, `>= 0` | kg | `0.5` |
| `support_points` | tuple of `SupportPoint` | m | four points |
| `minimum_tipping_acceleration_g` | float, `>= 0` | g | `0.10` |
| `minimum_support_load_n` | float, `>= 0` | N | `10.0` |
| `maximum_extension_m`, `maximum_yaw_rad`, `maximum_elevation_rad` | float, `> 0` | m, rad | operating envelope |
| `mobility_max_extension_m` | float, `>= 0` | m | `0.05` |
| `maximum_slope_rad` | float, `> 0` | rad | `0.12` |
| `tilt_freshness_s` | float, `> 0` | s | `0.1` |
| `maximum_wind_uncertainty_n` | float, `>= 0` | N | `10.0` |
| `wind_freshness_s`, `support_freshness_s` | float, `> 0` | s | `0.5` |
| `gravity_mps2` | float, `> 0` | m/s² | `9.81` |

### `MassComponent`

One part of the machine: `id`, the mechanism `body` that carries it, `mass_kg`,
`center_m` in the chassis frame, and the `shape` and `size_m` its inertia comes
from. A component whose `body` is `chassis` becomes a mass-only body at that
centre in the mechanism; any other body carries the component and the centre
records where the gate counts it in the operating stance.

### `SupportPoint` and `SupportLoad`

A support is a named ground contact: `support_id`, `x_m`, `y_m`, and its own
`minimum_load_n`. A load is `support_id` and `load_n` in newtons, measured or
supplied by the scenario. A support with no load entry is refused, not treated
as carrying zero.

### `SupportEdgeAcceleration`

One bounding support edge and what it can take: the pair of `support_id`s that
bounds it, `available_acceleration_g`, `required_acceleration_g`, and their
signed difference `margin_g`. The available value is the restoring moment about
that edge, after the wind moment at its application height, divided by the
machine's mass and centre-of-mass height; the required value is the parameter
set's `minimum_tipping_acceleration_g`. The edges are reported in the convex
hull's counter-clockwise order.

### `MastMassModel`

`mass_kg` and the `center_fraction` of the mast length at which that mass is
carried. Every case uses the same fraction because the P0 mechanism description
does not resolve the mass at each extension step.

### `WindProfile`

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `wind_profile_kind` | `WindProfileKind` | — | mean, ramp, step, repeated, or direction reversal |
| `observed_at_s`, `started_at_s` | float, `>= 0` | s | when the profile was measured and when it started |
| `mean_force_n`, `gust_force_n` | float, `>= 0` | N | the steady and gust magnitudes |
| `direction_rad` | float | rad | the direction the force pushes toward |
| `ramp_duration_s`, `period_s` | float, `> 0` | s | the shape of the profile |
| `uncertainty_n` | float, `>= 0` | N | how uncertain the estimate is |

### `StabilityInput`

One pose and its current measurements: `evaluated_at_s`, `mast_case`,
`extension_m`, `yaw_rad`, `elevation_rad`, `tank_fill_fraction`, the measured
roll and pitch in radians with `tilt_observed_at_s`, `support_observed_at_s`,
`support_loads`, and `wind`. The terrain slope is the plan's prior for choosing
the working position; the gate reads the measurement.

### `StabilityAssessment`

The decision. Published to the policy's cleaning feature.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `parameter_revision` | string | — | which parameter set made this decision |
| `stable_now`, `safe_to_move`, `safe_to_clean` | bool | — | the three decisions |
| `maximum_extension_m`, `maximum_yaw_rad`, `maximum_elevation_rad` | float | m, rad | what may still move; zero when refused |
| `stability_margin_g` | float | g | smallest edge margin, after its required acceleration |
| `support_edge_accelerations` | tuple of `SupportEdgeAcceleration` | g | every bounding edge, its available and required acceleration, and its margin |
| `limiting_support_edge` | pair of `support_id` or absent | — | the edge that limits the pose |
| `wind_force_x_n`, `wind_force_y_n` | float | N | the sampled wind used |
| `reasons` | tuple of `StabilityReason` | — | every failed input, in the order checked |

## Enums

`MastMassCase`: `mast_1_5kg` (`LIGHT`), `mast_4_5kg` (`DESIGN`).

`WindProfileKind`: `mean`, `ramp`, `step`, `repeated`, `direction_reversal`.

`StabilityReason`: `MISSING_SUPPORT_LOAD`, `INSUFFICIENT_SUPPORT_LOAD`,
`STALE_SUPPORT_LOAD`, `STALE_WIND`, `STALE_TILT`,
`EXCESSIVE_WIND_UNCERTAINTY`, `UNSAFE_SLOPE`, `NEGATIVE_MARGIN`.

## Invariants

- Every mass is positive, every length is a metre, every angle a radian, every
  force a newton, and every acceleration a multiple of standard gravity. A
  field's name carries its unit.
- Every bounding support edge reports its available acceleration, its required
  acceleration, and its margin; the reported margin is the smallest of those
  edges, and the limiting edge is the one that carries it.
- A load below `max(support.minimum_load_n, minimum_support_load_n)` is
  insufficient; a load that is absent is missing. Both are refused.
- Reasons accumulate over the input checks, and `NEGATIVE_MARGIN` is added after
  them, so a refused assessment can name more than one cause.
- A refused assessment returns `0.0` on all three limits.
- `safe_to_clean` equals `stable_now`; `safe_to_move` adds the mobility
  extension envelope.
- The parameter revision is carried in every assessment, and a pose is never
  reported without the assumptions behind it.
