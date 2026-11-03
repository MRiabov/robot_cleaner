# Mast guardrail file trees

## Owned

- `src/robot_cleaner/runtime/features/mast_guardrail/guard.py::MastGuardrail`:
  the per-tick mast guardrail keep-out check and press evaluation.
- `src/robot_cleaner/runtime/features/mast_guardrail/models.py`: the mast
  guardrail input, decision, report, mast guardrail keep-out check check, press
  limit, latch, head, tip, boom, status, reason, axis, and class data models.
- `src/robot_cleaner/runtime/features/mast_guardrail/__init__.py`: the published
  names.
- `tests/general/runtime/features/mast_guardrail/`: the mast guardrail unit and
  integration tests.
- `tests/mujoco/runtime/features/mast_guardrail/`: the seed `801` end-to-end
  cases and the step-cost measurement.

## Documents

| Document | Holds |
| --- | --- |
| `README.md` | what the feature is, what it consumes, and what it owns |
| `requirements.md` | the outcome, the numbered requirements, and the acceptance scenarios |
| `data-models.md` | the mast guardrail data models, the enums, and the invariants |
| `contract.md` | what the adapter may import, and what it may not |
| `ADR.md` | the mechanism, force, mast guardrail keep-out check, re-base, and hot-loop decisions |
| `testing.md` | the end-to-end and integration tests |
| `architecture.md` | the per-tick flow and the failure behaviour |
| `file-trees.md` | this file |
| `todo.md` | the open owner actions |

## Shared

- `src/robot_cleaner/simulation/mujoco/backend.py` and
  `src/robot_cleaner/simulation/mujoco/models.py` own the measurement and the
  servo write; they call the published mast guardrail and are not owned here.
- `src/robot_cleaner/simulation/hardware_definition/data-models.md` owns the
  `MastGuardrailParameters` values.
- `src/robot_cleaner/simulation/models.py` owns `ActuatorId`; the adapter maps
  it to `MastGuardrailAxis` at the call point.
- `src/robot_cleaner/runtime/features/command_authorization/models/faults.py`
  owns `RuntimeFaultCode`; this feature adds no value. `PROPERTY_CONTACT` is a
  warning event and an evaluation counter.
- `src/robot_cleaner/runtime/models.py` owns `EventName`; this feature adds
  `PROPERTY_CONTACT` as the warning event.
- `src/robot_cleaner/runtime/features/control_loop/models/policy_observation.py`
  carries the mast guardrail report in the measured robot sample the policy
  reads. The runtime state snapshot is the safety gate's minimum and is not what
  the policy sees.

## Generated

None. The manual readout and the session log are run output; the event shape is
owned by [safety review](../../safety-review.md).
