# Mast guardrail

## What this is

The mast guardrail at the actuator update. It is one member of the
[guardrail](../../../glossary.md#guardrail) family and one level of the mast
guardrail: the mechanism-level check that every applied mast step passes
through. It keeps the boom, the rigid cleaning head, and the bristle tips out
of every [scene object](../../../glossary.md#scene-object) except the current
target pane and its frame regions, and it bounds the contact force the brush
applies. It applies to the human operator's held key and to the autonomous
operator's actuator command alike, below the policy and the cleaning executor,
because a press develops between commands and a plan cannot guard a manual hold
([runtime ADR 05](../../ADR.md#05-the-mast-guardrail-bounds-the-press-and-keep-out-below-every-operator)).

The two limits are independent. The mast guardrail keep-out check is predictive
and geometric: a step that would enter a non-target scene object is not applied.
The mast guardrail press limit is reactive and measured: at the soft mast
guardrail press limit the component of the step that would increase the load is
not applied, and at the hard mast guardrail press limit the axis holds and the
runtime raises a fault. The mast guardrail keep-out check prevents the contact;
the mast guardrail press limit bounds what the keep-out check cannot see.

## Read next

- [Requirements](requirements.md)
- [Data models](data-models.md)
- [Contract](contract.md)
- [ADR](ADR.md)
- [Testing](testing.md)
- [Architecture](architecture.md)
- [File trees](file-trees.md)
- [Todo](todo.md)
- [Runtime architecture](../../architecture.md) for the actuator-command
  lifecycle the mast guardrail sits inside

## Consumes

- `MastGuardrailParameters` from
  [the mechanism data models](../../../simulation/hardware-definition/data-models.md):
  the mast guardrail press limits, the per-class clearances, and the hysteresis.
- The measured mast pose, joint effort, tuft compression, and the head, tip, and
  boom body poses at the measured pose and after each axis alone, from the
  simulator adapter.
- `MastGuardrailKeepOutVolumeSet` from the current work area: the scene's
  collidable scene objects in the simulator, the estimated map off the
  simulator.
- The head inertial unit's first-contact transient, when the approach path is
  unobstructed and the ground profile is known; it seeds the pane-surface depth
  and is not a force channel.
- The adapter's measured contact map. The adapter compares contacts with the
  same target pane and frame regions and records `PROPERTY_CONTACT` as a
  warning; the mast guardrail does not evaluate a measured contact.
- `ActuatorId` from `simulation/models.py` at the adapter call point, mapped to
  `MastGuardrailAxis` there.
- `RuntimeFaultCode` from
  [command authorization](../command-authorization/data-models.md) for the hard
  mast guardrail press limit.
- The policy observation's measured robot sample, which carries the report to
  the autonomous operator.

## Owns

- `MastGuardrail`, `MastGuardrailObservation`, `MastGuardrailDecision`,
  `MastGuardrailReport`, `MastGuardrailState`, `MastGuardrailReason`,
  `MastGuardrailAxis`, `MastGuardrailVolumeClass`, `MastGuardrailKeepOutVolume`,
  `MastGuardrailKeepOutVolumeSet`, `MastGuardrailPressObservation`,
  `HeadBoxPose`, `TipEnvelopePose`, `MastBoomSegment`, and
  `MastGuardrailLatch`. `MastGuardrailParameters` is owned by the mechanism
  data models.
- `src/robot_cleaner/runtime/features/mast_guardrail/`.
- The mast guardrail tests at
  `tests/general/runtime/features/mast_guardrail/` and the headless cases at
  `tests/mujoco/runtime/features/mast_guardrail/`.

There is no `storage.md`: the mast guardrail writes nothing. Its report is part
of the runtime state snapshot and its faults are runtime events, owned by
[safety review](../../safety-review.md).
