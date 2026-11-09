# Manual top-frame drag: the telescope stalls under an overpressed brush

Status (2026-11-03): reproduced headless on seed `801`. The brush-travel
direction and the telescope command are right; the stall is an overpress. The
owner has made the guardrail system the next design item, so this page is the
first measured case for that design, not a change on its own. No bound is chosen
here.

This page keeps the measurement. It is deleted when the batch closes.

## What a person saw

Manually cleaning `house.window.front.centre-east` with WASD, along an axis
parallel to the top frame, `A` moved the brush from the first point to the
second and then stopped. The key stayed held, the readout kept taking input, and
the mast bent visibly. The mast was already slightly loaded sideways before the
move.

## Reproduction

Review scene seed `801`, profile `dublin-operable-windows`, window
`house.window.front.centre-east` at the planned working position. The support is
prepared, then the brush is driven to the east end of the top rail with `W`,
`A`, and `Space`, and `A` is held for six seconds.

Measured:

| t (s) | brush x (m) | brush y (m) | brush z (m) | extension (m) | extension effort (N) | max compression (mm) | top-rail contact (N) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 53.06 | 7.616 | 8.103 | 4.155 | 1.131 | 80.0 | 30.1 | 60.4 + 41.0 |
| 55.55 | 7.191 | 8.152 | 4.136 | 1.089 | 48.1 | 30.1 | 59.4 + 50.7 |
| 58.55 | 7.120 | 8.160 | 4.131 | 1.089 | **80.0** | 30.1 | 60.7 + 40.5 |
| 59.05 | 7.120 | 8.160 | 4.131 | 1.089 | **80.0** | 30.1 | 60.4 + 41.0 |

`A` moved the brush `0.43 m` in the first two and a half seconds and then it
stayed at `x = 7.12` m for the rest of the hold. The tip extension actuator sat
at its `80 N` ceiling, the mean compression was `10 mm`, and the deepest tuft was
at the `30 mm` slide stop. The contact patch is the top rail's front face at
`y = 8.18 m`.

The upper elastic stations were at their tube-clearance limits
(`mast_elastic_y_1/x_1` at `±0.0062 rad`, `y_2/x_2` and `y_3/x_3` at
`±0.0047 rad`), and the measured head deflection was `0.15 m`. That is the bend
the person saw.

## The direction is right; the load is the defect

The same hold in free air, at the middle of the pane `0.20 m` off the glass,
moves the brush exactly as the key names it:

| quantity | measured |
| --- | --- |
| brush speed | `0.20 m/s` along world `-x` |
| brush `y` drift | below `0.1 mm` over `0.5 s` |
| brush `z` drift | below `0.1 mm` over `0.5 s` |
| extension setpoint against measured | within `1 mm` |

The measured Jacobian of the actual tip bed and the rigid model's Jacobian agree
within `2` to `5 %` at the working pose. The brush-travel solve is therefore not
the stall: a loaded brush, not a wrong direction, is what stops the move.

## Cause, in four parts

1. `W` asks for a brush **direction** at `0.10 m/s`, not a bounded press. A
   person has no force readout in the hand, so holding `W` after the tufts touch
   bottoms the `30 mm` tuft slides. The design compression is `0.005 m` and the
   declared maximum is `0.020 m`; the measured deepest compression was
   `0.030 m`, with `16` tips engaged and about `100 N` on the top rail.
2. `A` then drags that overpressed bed along the top rail. The lateral move asks
   the telescope to retract as the turret yaws, and the drag adds a lateral load
   the mast has to carry at the same time.
3. The tip section's position actuator has an `80 N` force ceiling. Under that
   drag it sits at the ceiling and stops retracting. The turret then carries the
   drag through a mast that is already at the tube-clearance limits, so the
   deflection grows to `0.15 m` and the move stops.
4. `blocked_mast_axes` stays empty through most of the hold. The report is
   motion-based (`MAST_BLOCKED_STALL_EPS`), and an axis creeping a fraction of a
   millimetre per tick is not "stalled" by that test. The person gets no
   "the brush is jammed" signal; the only witness is the effort ceiling, which
   nothing reports.

## What this is not

- **Not the brush-travel IK.** The free-air path is straight to below a
  millimetre and the actual and model Jacobians agree within a few percent.
- **Not the key mapping.** At the chassis heading, `A` is chassis `+y`, which is
  world `-x` along this top frame. The same key moves the brush the other way
  correctly when it is unloaded.
- **Not a lost key release.** The viewer's press/release edges are clean; the
  move stops because the mechanism stops, not because the loop stops receiving
  `A`.
- **Not only the person's judgement.** The press was too deep, and the person can
  see that now. But `W` is a direction at `0.10 m/s`; once the tufts touch, the
  same held key keeps integrating toward the wall. The interface gives no force
  to stop at, and an autonomous policy sending the same key stream would make
  the same move. The machine must not let either operator turn a contact into a
  jam.

## A mechanism limit, not a policy guardrail

A bound on the press is a fixed mechanism limit that sits below the operator, in
the sense of [runtime ADR 03](../../docs/runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine):
the human and the autonomous operator drive the same machine, and a mechanism
limit is not a policy that one of them may outvote. It is the same class as the
mast lead bound, not a learned policy decision.

The bound is on the **measured compression or tuft force**, not on the commanded
brush position. That distinction is what answers the "`1.5 cm` of mismeasurement
and we are screwed" worry:

- The tuft slide is measured directly at the contact. A model-vs-actual brush
  position gap of `1.5 cm` (this pose already had `5 cm`) does not move the
  measured compression, so it cannot silently spend the bound.
- A **position** bound would be dangerous: a position error would either stop
  the brush short of the glass or let it press through the bound. That is the
  version to avoid.
- The bound needs a reaction margin, because the servo cannot stop in zero
  time. The press speed is `0.10 m/s`, so one `10 ms` tick is `1 mm`; a few
  ticks of servo lag is a few millimetres. A soft bound at the design
  compression with a hard bound a few millimetres above it leaves the `30 mm`
  tuft stop as the last resort, not as the working point.

At the design stiffness (`100 N/m` per tuft, `16` tips engaged) the numbers are:

| compression | tuft force | working load |
| --- | --- | --- |
| `0.005 m` design | `0.5 N` per tuft, about `8 N` | the validated `5` to `10 N` press |
| `0.010 m` | about `16 N` | above the validated press, still well below the stop |
| `0.020 m` declared maximum | about `32 N` | three to six times the validated press |
| `0.030 m` tuft stop | the slide bottoms; the contact constraint carried `100 N` in this run | the mast-bending regime |

The declared maximum is a mechanism envelope, not the working bound. The design
compression is the only number in the tree that is already tied to the validated
`5` to `10 N` press.

## A second hazard at the same place

The top rail is at `v = 1.44 m`. The lintel stands `250 mm` in front of the
frame and its lower edge is at `v = 1.54 m`, `0.10 m` above the rail lane. Any
upward error of the bed puts the tufts on the lintel instead of the rail; the
first headless attempt did exactly that and held `95 N` on the lintel at the
same `80 N` extension ceiling. The top-frame move has less than one brush height
of upward margin.

## Options

These are the shapes the guardrail design can choose from. None is selected
here; the owner has scheduled that design as the next pass.

1. **Bound the manual press at the design compression** (`ARM-014`). While a
   brush key is held, stop the forward component once the measured compression
   reaches the soft bound; lateral and vertical keys stay available, and backing
   off is always allowed. A hard bound a few millimetres above it refuses a
   further outward press. This is the smallest change that makes `A` slide
   instead of drag, and it uses the signal the machine already measures.
2. **Back off first, then move.** The same bound with a different feel: the
   first lateral keypress commands a short `S` until the compression falls under
   the bound, then the lateral move. It keeps the person's hand out of the press
   and keeps `A` a pure direction.
3. **Raise the tip force ceiling or lower the tuft friction.** Rejected as a
   fix: it lets the mast press harder, which is the opposite of `ARM-014`, and
   it hides the overpress instead of bounding it. The `80 N` tip ceiling is
   adequate for the design press; the drag at `8 N` is about `3.6 N`, well
   inside the yaw and extension authority.
4. **Leave the manual path as it is.** The pass is not cleanable this way; the
   person either overpresses and stalls or has to learn to back off by hand
   against an invisible force.

## Candidate bounds, not a decision

These are the numbers the guardrail design can start from. They are not chosen
here; the owner has postponed the guardrail design to a separate pass.

- **Soft bound candidate:** the design compression `0.005 m` (about `8 N` over
  the engaged tips). Stop the forward component of the manual brush travel
  there; keep lateral and vertical motion, and keep reversal free.
- **Hard bound candidate:** `0.010 m` (about `16 N`). Refuse any further outward
  press. This leaves `20 mm` to the tuft stop and absorbs the loop and servo lag.
- **Report:** a mast axis at its effort ceiling is named in the readout and the
  session log even while it creeps, so a dead key has a stated reason.

The declared maximum `0.020 m` is not a working bound: at `32 N` it is already
three to six times the validated press and leaves only `10 mm` to the stop.

## Open decisions

- The two bound values above, or a different pair. The design compression is the
  natural soft bound because it is the plan's design point; the hard bound is
  the reaction margin and is the owner's safety call.
- Whether the bound is expressed as compression, tuft force, or the joint-effort
  residual. Compression is measured directly and needs no free-space baseline;
  the effort residual is the `ARM-014` witness but needs a baseline the manual
  path does not currently keep.
- Whether a force-saturated axis is reported beside a motion-stalled one, so the
  readout names the reason the key appears dead.
