# Mast path planning

## What this is

Deciding how the mast travels from the pose its joints report to a pose the plan
wants, on the estimated map, without the boom, the rigid head, or the brush
entering a scene object.

The cleaning executor cannot enter the working envelope by naming one point and
letting the servos walk to it. The applied pose ramps in joint space, one axis
at a time, so the brush sweeps whatever lies between its pose and the target. On
seed `801` that arc crossed the lintel, and every stroke was refused as a
wall-return contact before it began. A path is a search on the map, not a guess
that is checked afterwards.

It is also the missing half of the retreat. Requirement `MG-018` of the mast
guardrail says a measured pose inside a clearance is an escape the executing
layer commands. An actuator command needs a path, and nothing produces one
today.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Decisions](ADR.md)
- [Testing](testing.md)
- [File trees](file-trees.md)
- [The mast guardrail](../../../runtime/features/mast-guardrail/README.md): the
  per-tick enforcement of the same clearances
- [The estimated map](../../perception.md)
- [Cleaning ADR 10](../cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side)

## Consumes

- The measured mast pose, from the adapter.
- The mast's bodies at each candidate pose — the boom, the telescopes, the rigid
  head, and the tip envelope — from `MastKinematics` in
  `simulation/hardware_definition/kinematics.py`, measured from the built
  mechanism rather than copied from the description.
- The mast guardrail keep-out volume set, from the map adapter:
  [mast guardrail](../../../runtime/features/mast-guardrail/README.md).
- The target pose, from the cleaning plan or from a retreat.
- The per-class clearances, carried by the volume set itself.

## Owns

- The search over the mast's three axes.
- The mast path, its cost, and its refusals.
- The re-plan rule when the executed path diverges from the measured machine.
