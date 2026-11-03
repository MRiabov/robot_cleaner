# Runtime architecture

## Context

The runtime is the decision layer between a request and the machine. Three
parties produce requests: the [human operator](../glossary.md#human-operator)
at the local control panel, the human operator in the remote session, and the
[autonomous operator](../glossary.md#autonomous-operator), which is the
software policy. None of them reaches an actuator. A request becomes a bounded
[actuator command](../glossary.md#actuator-command), and the runtime either
forwards it to one adapter port or refuses it with a `CommandRejectionReason`.
The `authority` label on the actuator command names which operator sent it
([03](ADR.md#03-human-and-autonomous-operators-drive-the-same-machine)).

Two dimensions describe the machine, and neither implies the other:

| Dimension | Values | What it answers |
| --- | --- | --- |
| [Workflow state](../glossary.md#workflow-state) | `BOOTING`, `DISABLED`, `MANUAL`, `ASSISTED`, `READY_TO_CLEAN`, `CLEANING`, `PAUSED`, `FAULT`, `E_STOP` | where the job stands |
| [Physical mode](../glossary.md#physical-mode) | `TRANSPORT`, `MOBILITY`, `STABILIZING`, `MAST_OPERATION`, `CONTROLLED_RECOVERY`, `FAULT_LOCKOUT` | which actuators may move |

`MANUAL` says a person holds the controls. It proves nothing about the
mast, the cleaning head, or the outriggers, and the runtime checks those
separately on every actuator command. `MAST_OPERATION` says the machine is
configured to raise the mast. It does not say whether the job is paused, and a
pause stops the motion without leaving the mode.

The runtime reaches the machine through one port. `RuntimeEnvironment` declares
four execution functions — drive, mast position, mast velocity, water — and one
halt. `FakeEnvironment` implements it for fast tests; the simulator backend
adapter implements it against a scene. The runtime imports no simulator API, and
the adapter owns no authority: it executes only actuator commands the runtime
already accepted. The adapter's measured check of the parked assembly
supplements that acceptance and never replaces it.

## Flow

An actuator command runs through the same steps every time.

1. **A request becomes a bounded actuator command.** `DriveVelocityCommand`,
   `MastPositionCommand`, `MastVelocityCommand`, and `WaterSetCommand` each
   carry a positive `sequence_id`, the simulation time the request was issued,
   and an `authority` label. The data model bounds every value, so an
   out-of-range request never becomes an actuator command.
2. **The active operator is fixed.** The `authority` label names which operator
   sent the request, and local, remote, and autonomy are its three values. Local
   takes precedence: a local request stops persistent actuation and takes
   control. Remote can be selected only after the local control panel enables
   it, and disabling it restores local control. A request whose label is not
   the active one is rejected with `UNAUTHORIZED_ACTOR`, so one that has lost
   control cannot move the machine with a late request.
3. **The safety check runs in one order and stops at the first failure.** The
   reason code that comes back names the single check that refused.

   | Order | Check | Reason |
   | --- | --- | --- |
   | 1 | the emergency stop is inactive | `E_STOP_ACTIVE` |
   | 2 | the label names the active operator | `UNAUTHORIZED_ACTOR` |
   | 3 | the actuator command is at most 0.5 s old and not future-dated | `STALE_COMMAND` |
   | 4 | a safety input is present | `MISSING_SAFETY_OBSERVATION` |
   | 5 | the safety input is at most 0.5 s old and not future-dated | `STALE_OBSERVATION` |
   | 6 | the sequence is above the last accepted one | `SEQUENCE_OUT_OF_ORDER` |
   | 7 | the physical mode admits this actuator | `INVALID_PHYSICAL_MODE` |
   | 8 | the workflow state admits motion | `INVALID_WORKFLOW_STATE` |
   | 9 | the precondition for this actuator holds | `DRIVE_PRECONDITION_FAILED`, `MAST_PRECONDITION_FAILED` |

   Drive requires the mast contracted in its travel pose, the cleaning head
   parked, and both outriggers retracted. Mast position, mast velocity, and
   water require a stationary chassis, engaged drive hold, both front outriggers
   deployed, and at least 50 N of measured load on each. Water may be enabled
   only while the workflow state is `CLEANING`. The two precondition sets are
   mutually exclusive in v1, which is how the chassis-drive and mast-operation
   exclusion is enforced rather than merely stated.
4. **Freshness and sequence are measured on simulation time.** A request issued
   0.6 simulated seconds ago is stale however recently it arrived in wall time.
   The accepted sequence number is remembered, so a replayed or reordered
   actuator command is refused instead of executed twice.
5. **Stability is asked as a separate question.** Whether the actuator command
   is permitted and whether the machine can physically carry the resulting pose
   are different decisions, and [stability](features/stability/README.md) owns
   the second one with its own reason codes.
6. **The mast guardrail shapes the step the mechanism makes.** Inside the
   adapter, the accepted mast step passes the
   [mast guardrail](features/mast-guardrail/README.md) before the servo targets
   are written. The mast guardrail holds an axis that would enter a non-target
   scene object or load a contact past the mast guardrail press limit. The
   runtime reads its report and maps a hard mast guardrail press limit to
   `BRUSH_CONTACT_FORCE_LIMIT`. The adapter's measured non-target contact
   records `PROPERTY_CONTACT` as a warning, not a fault. `KEEP_OUT` and
   `PRESS_SOFT` are normal clamps, reported to the executing layer so the stroke
   stops instead of settling. The report also travels in the policy observation
   and the manual readout, so every operator is told it was guardrailed; the
   notification does not authorize the step. A held axis is re-based onto the
   measured joint, so the mast guardrail never leaves a lead behind.
7. **The adapter executes and reports.** The port returns `CommandResult` or
   `ActuatorCommandResult` with `SUCCEEDED` or `REJECTED` and a
   `failure_reason`. A rejected result halts motion and pauses an active
   workflow.
8. **Every path out of motion calls one halt.** Pause, abort, the emergency
   stop, a fault, an expired keepalive, a lost safety input, and an adapter
   rejection all call `halt_motion` on the port. The adapter zeroes the wheel
   targets, holds each articulation at its measured position, and stops water.
   The runtime never writes a pose or a velocity into the scene directly.
9. **The runtime logs what it decided, at simulation time.** Acceptance,
   refusal, result, transition, fault, keepalive expiry, and field-technician or
   remote-supervisor intervention each become a `RuntimeEvent`; [safety
   review](safety-review.md) owns what a refusal logs.
10. **The loop runs at two rates, and the policy spans both.** Physics,
    controller preparation, and the policy's fast path are fixed at 100 Hz. The
    fast path is software: it turns the current policy proposal into actuator
    references every tick, interpolates and smooths between a chunk's steps,
    closes the loop on the measured mechanism, and may preempt on a safety or
    contact event. A step is a point on a reference, not a pose to arrive at and
    wait out.

    The policy's slow decision path runs on an event or a low fixed rate, and so
    do telemetry, diagnostics, and the episode trace. In the reference shape it
    answers with an action chunk covering about a second at tenth-of-a-second
    steps, so a slower call is a latency inside a chunk rather than a decision
    rate; the
    [policy architecture](../policy/architecture.md#fast-responsibility) owns
    that cadence and the measurement that confirms it. Every value that crosses
    from the slow path to the fast path carries its simulation time and
    validity. The [control loop](features/control-loop/architecture.md) owns
    what the runtime does at each rate, and
    [simulation timing](../simulation/simulation-loop/timing.md) owns the rates
    themselves.

## Failure behaviour

| Situation | What the runtime does | What it logs |
| --- | --- | --- |
| The safety check refuses an actuator command | nothing reaches the adapter, and the current motion is unchanged | `runtime.command_rejected` with the reason code |
| The keepalive expires while motion is active | halt, then `PAUSED` when the workflow state permits motion | `runtime.watchdog_timeout` |
| The safety input is missing, stale, or future-dated while motion or water is active | halt and pause | `runtime.safety_input_loss` |
| The adapter rejects an accepted actuator command | halt, then `PAUSED` when the workflow state permits motion | `runtime.command_result` with the failure reason |
| A mast step would enter a non-target scene object, or its contact reaches the hard mast guardrail press limit | the mast guardrail holds the entering or pressing axes; the soft mast guardrail press limit and the mast guardrail keep-out check are normal clamps | `runtime.fault` with `BRUSH_CONTACT_FORCE_LIMIT` for the hard mast guardrail press limit; the clamp itself is in the runtime state snapshot |
| The adapter measures a head or tip contact with a scene object outside the target pane and its frame regions | the contact already stopped the step; the mast guardrail reports its last clamp | records `runtime.property_contact` with the named scene object; the stroke is refused, no lockout; the evaluation counts it |
| A fault is raised | halt, `FAULT` workflow state, `FAULT_LOCKOUT` physical mode | `runtime.fault` with the fault code |
| The emergency stop is asserted | halt from every workflow state, then `E_STOP` | `runtime.e_stop` |
| The emergency stop is released | the workflow returns to `DISABLED`, and `FAULT_LOCKOUT` also returns the physical mode to `TRANSPORT` | `runtime.e_stop` with the workflow state it returned to |
| A pause, resume, or abort is requested | halt; resume names the workflow state to resume into and needs the active authority | `runtime.operator_action`, `runtime.abort` |
| A policy observation channel is missing, stale, or failed | the channel keeps its stated reason and no value is invented | `ChannelState` and `ObservationChannelReason` |

**The emergency stop preempts everything.** It is valid from every workflow
state and disables drive, mast, and water in the same step. Leaving `E_STOP`
needs an explicit reset that returns the workflow to `DISABLED` and, from
`FAULT_LOCKOUT`, the physical mode to `TRANSPORT`. Nothing resumes by itself.

**A fault is not a refusal.** A refusal says one actuator command did not pass a
check and the machine is where it was. A fault says a check failed while the
machine was running: it stops motion, forces `FAULT_LOCKOUT`, and needs a reset
from `FAULT` before the workflow can leave `DISABLED`. A stability refusal
raised during a cleaning pass is recorded as a cleaning fault with
`SAFETY_GATE_REJECTED` and the stability reason, because the pass stopped rather
than one actuator command being dropped.

**Pause, resume, and abort are separate acts.** Pause is valid from `MANUAL`,
`ASSISTED`, `READY_TO_CLEAN`, and `CLEANING`, and it halts before the workflow
state changes. Resume requires `PAUSED` and names where to go. A pause holds the
partial cleaning progress — the passes completed, an approximate pane coverage,
and the next pass — in memory for the run, and a resume continues from it. The
job summary and job record carry the same progress. P0 and P1 do not persist it
across a process restart, and no database is planned. Abort
pauses first when needed and returns to `MANUAL`, which is the workflow state a
field technician recovers from.

**An expired input is never stretched.** An actuator command, a safety input,
and a support-load or wind measurement each carry the simulation time they were
taken at, and each expires on the bound its producer sets. The safety input
expires on the first missed mechanism step. Expiry is a refusal with a reason
code, and the keepalive expiry names `WATCHDOG_EXPIRED`; the machine stops and
waits for an explicit resume rather than holding a stale reading.

**The adapter is the last check, not the authority.** When the measured
values disagree with an accepted actuator command — a mast that is not in its
mobility hold, an outrigger that is not loaded — the adapter refuses with a
typed result and a failure reason. The runtime treats that result as a halt and
pauses, so an adapter disagreement cannot leave motion running.
