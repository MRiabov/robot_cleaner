# Mast guardrail contract

## Published data models

| Data model | Module | Consumer |
| --- | --- | --- |
| `MastGuard`, `MastGuardObservation`, `MastGuardDecision`, `MastGuardReport`, `MastGuardLatch` | `runtime/features/mast_guardrail/` | the simulator adapter and the real motion controller |
| `MastGuardAxis`, `MastGuardState`, `MastGuardReason`, `MastGuardSurface` | `runtime/features/mast_guardrail/models.py` | the adapter, the manual readout, and the safety review |
| `MastKeepOutSet`, `MastKeepOutVolume`, `MastPressObservation`, `HeadBoxPose`, `TipEnvelopePose`, `MastBoomSegment` | `runtime/features/mast_guardrail/models.py` | the adapter and the work-area installer |

## Published functions

| Function | Module | Consumer |
| --- | --- | --- |
| `MastGuard.evaluate(observation)` | `runtime/features/mast_guardrail/guard.py` | the simulator adapter and the real motion controller |
| `MastGuard.reset()` | `runtime/features/mast_guardrail/guard.py` | the work-area install and the fault reset |

`evaluate` returns the same decision for the same guard input and the guard's
own latch. It writes no scene, reads no simulator API, and keeps no lead. It is
not a pure function: the latch is the release threshold on the soft press, and
it is the only memory. The keep-out has no latch.

## Do not publish

- The latch internals. A consumer that could set them could make the bound
  chatter; `reset()` is the only way to clear them.
- The keep-out build and the broad-phase index. They belong to the work-area
  installer, and a consumer that rebuilt them per tick would break the hot-loop
  rule.
- The no-pressure effort estimator. It is the guard's measurement, not a value
  a caller may substitute.
- The measured-contact comparison. It belongs to the adapter, which owns the
  geom-to-scene-object map and records `PROPERTY_CONTACT` as a warning
  ([ADR 09](ADR.md#09-a-measured-non-target-contact-is-the-adapters-witness)).
