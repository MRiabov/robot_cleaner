# Stability requirements

## Outcome

A pose or a motion is refused unless every support edge can absorb the
configured tipping acceleration, with support and wind input that are current
and a mast mass case that is named.

## Requirements

| # | Requirement | Product requirement |
| --- | --- | --- |
| 1 | The support polygon is the convex hull of the configured support points, ordered counter-clockwise in the robot ground frame, where `+X` is forward, `+Y` is left, and `+Z` is up. | PHY-012 |
| 2 | The centre of mass combines the machine's component list, the tank at its measured fill fraction, the named mast mass case, and the cleaning head. Every component is a mass at a centre in the chassis frame, and the gate lifts the same list into the ground frame by the chassis height. | PHY-008 |
| 3 | Wind enters as a horizontal force at the estimated mast centre of mass, and the measured tilt rotates gravity in the same frame. The terrain slope is the plan's prior for choosing the working position, not the gate's input. | PHY-011, ROB-007 |
| 4 | Each support edge reports the horizontal acceleration it can absorb, `a = g·d/h`, where `d` is the signed distance from the centre-of-mass projection to the edge and `h` is its height. The wind moment at its application height is subtracted first. The reported margin is the smallest edge's available acceleration minus the configured requirement, in `g`. | — |
| 5 | The support loads, the wind profile, and the pose are current within 0.5 s of simulation time; a stale or future-dated one is refused. | — |
| 6 | A missing support load, a load below its minimum, wind uncertainty above 10 N, slope above 0.12 rad, or a support edge below its `0.10 g` requirement is refused with the matching `StabilityReason`. | MOB-007 |
| 7 | A refused assessment returns zero extension, yaw, and elevation limits, so no caller can read a usable number out of it. | — |
| 8 | `safe_to_move` additionally requires the extension to be at most 0.05 m, which is the mobility envelope. | MOB-009 |
| 9 | Every assessment carries the revision of the parameter set it used. | — |
| 10 | The mast mass cases are `1.5 kg` unpowered reference and `4.5 kg` design, and a caller names the one it used. The mast mass centre is the first moment of its telescopic sections, extended lightest first. | PHY-010 |
| 11 | The measured tilt is current within `0.1 s` of simulation time. A stale tilt is refused with `STALE_TILT`, and a tilt above the accepted slope is refused with `UNSAFE_SLOPE`. | ROB-007 |

The front outriggers carry a higher minimum than the wheels — `50 N` each
against `10 N` in the checked-in parameter set — because they are what the mast
leans on. A support with no measurement is refused rather than assumed to carry
its share.

## Acceptance

### Acceptable input returns usable limits

- Given every support has a measured load above its minimum, slope and wind are
  within their limits, and every edge absorbs at least `0.10 g`.
- When the evaluator runs with the versioned parameter set.
- Then it returns `stable_now` and `safe_to_clean`, a positive margin on every
  edge, bounded extension, yaw, and elevation limits, the parameter revision,
  and no reason.

### An adverse input refuses the pose and allows nothing

- Given one of: a support with no measurement, a front outrigger below `50 N`, a
  wind or support measurement older than 0.5 s, wind uncertainty above `10 N`, a
  slope above `0.12 rad`, or a support edge below its `0.10 g` requirement.
- When the evaluator runs.
- Then it returns the matching reason — `MISSING_SUPPORT_LOAD`,
  `INSUFFICIENT_SUPPORT_LOAD`, `STALE_WIND`, `STALE_SUPPORT_LOAD`,
  `EXCESSIVE_WIND_UNCERTAINTY`, `UNSAFE_SLOPE`, or `NEGATIVE_MARGIN` — and zero
  on all three limits.
- And a refusal caused by the margin names the limiting support edge.

### Given more adverse wind, when the pose is held, then the margin cannot improve

- Given a fixed pose and a widening lateral wind force in the same direction.
- When the evaluator runs for each force.
- Then the margin is non-increasing, so a stronger gust never reads as safer.

### Given a reported yaw limit, when the wind reverses, then the limit stays symmetric

- Given a lateral wind and a pose at the reported yaw limit.
- When the wind direction is reversed.
- Then the reported yaw limit is the same magnitude, because both directions are
  evaluated and the smaller of the two is returned.

## Out of scope

- Physical calibration, a CAD-derived outrigger linkage, contact and load
  sensing hardware, and any sim-to-real claim. The support points in the P0
  parameter set are scenario geometry.
- The wind, terrain, and support-load estimates themselves. Those are perception
  and simulation responsibilities; this feature decides what the estimates mean
  for stability.
- The mast's elastic deflection, which the simulator backend represents under
  its own mechanics decision.
- Stopping the motion a refusal reports. The runtime halt is the actuator
  command path's job.
