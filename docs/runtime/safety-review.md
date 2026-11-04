# Safety review

A safety review is the account of why an
[actuator command](../glossary.md#actuator-command) or a policy proposal was
refused, and the measurement behind the refusal. It is structured, not a
narrative: the same refusal read twice gives the same reason code and the same
simulation time.

This document says what is written and how a person reads it. What each check
requires is owned by
[command authorization](features/command-authorization/requirements.md) and
[stability](features/stability/requirements.md).

## What one refusal logs

Every refusal is one `RuntimeEvent` in the runtime event stream. The event
carries the event name, the simulation time it happened at, and a position in
the stream, plus the fields below.

| Event | Fields | What it says |
| --- | --- | --- |
| `runtime.command_rejected` | `command_sequence_id`, `reason` | one actuator command did not pass the safety check |
| `runtime.safety_input_loss` | `outcome` | motion and water were halted because the safety input expired |
| `runtime.watchdog_timeout` | `timeout_s` | the keepalive expired while motion was active |
| `runtime.command_result` | `command_sequence_id`, `status`, `failure_reason` | the adapter's outcome, including its refusal of an actuator command the runtime had accepted |
| `runtime.fault` | `fault_code`, `occurred_at_s` | a check failed while the machine was running |
| `runtime.e_stop` | `active` | the emergency stop stopped every actuator path |
| `cleaning.fault` | `fault_code`, `detail` | a cleaning pass stopped; `SAFETY_GATE_REJECTED` carries the stability reason in `detail` |

The measurement behind a refusal has a home of its own, and the reason code
names which measurement to read:

- An **actuator command refusal** is answered by the actuator command and the
  safety input the check read. The event carries the sequence number, and the
  actuator command and the safety input are on the step it belongs to: the issue
  time, the actor, and the measured support load, drive-hold, mast-park, and
  outrigger flags.
- A **stability refusal** is answered by the `StabilityAssessment` returned at
  that step: `stability_margin_nm`, `limiting_support_edge`,
  `parameter_revision`, and the ordered `reasons`. The fault keeps the
  first reason code, and the assessment is what a reader recomputes when the
  margin matters.
- An **adapter refusal** is answered by the adapter's typed result. Its
  `failure_reason` names the measured disagreement — the parked assembly, the
  support load, the terminal position — and never a simulator exception string.

A refusal is not a fault, and the two are not interchangeable. A refusal
leaves the machine where it was. A fault stops it, forces `FAULT_LOCKOUT`, and
needs a reset from `FAULT`.

## Where the events go

Each event is written twice, from one typed event, so the two cannot disagree:

- `<logs-dir>/application.jsonl`, one JSON entry per line, through the
  structured logger the runtime configures at start-up. A manual-verification
  entry point names its own file there with `--logs-path`, defaulting to
  `robot-cleaner-logs/` in the system temporary directory, or to the directory
  `ROBOT_CLEANER_LOG_DIR` names.
- The runtime event stream, one JSON entry per line, written by
  `EventLog.write_jsonl`. The `demo` subcommand defaults to
  `logs/runtime-events.jsonl`, each other subcommand names its own file in the
  same directory, and `--events-path` names another location.

Both files are appended to, never rewritten, and `EventLog` numbers each event
with the position it holds in the stream. A write that fails raises and is
reported as `telemetry.event_log_write_failed` with the event count and the
path, so a missing event is visible rather than silent.

The [episode trace](../glossary.md#episode-trace) joins the stream to the step
it belongs to. Each episode trace entry names the policy observation, the
actuator command, its result, the faults, and the dynamic events for one step by
reference, so an evaluator can read the refusal beside the runtime state
snapshot that produced it.

## How a person reads one

1. Find the first event that stopped the machine: `runtime.command_rejected`,
   `runtime.safety_input_loss`, `runtime.watchdog_timeout`, `runtime.fault`, or
   `cleaning.fault`. Later events are consequences.
2. Read the reason code or fault code. Each code names the one check that
   refused, and the code sets are listed in the data models of
   [command authorization](features/command-authorization/data-models.md) and
   [stability](features/stability/data-models.md).
3. Read the simulation time and the stream position. The workflow state and
   physical mode at that moment are the values set by the most recent
   `runtime.state_transition` and `runtime.physical_mode_transition` before it,
   because the stream is ordered and both dimensions change only through those
   events.
4. 4. Compare the reason with the actuator command. `STALE_COMMAND` points at
   the issue time, `SEQUENCE_OUT_OF_ORDER` at the last accepted sequence, and
   `MAST_PRECONDITION_FAILED` at the support-load and drive-hold fields of the
   safety input.
4. For a stability refusal, take the first reason code in `detail` and
   recompute the assessment from the pose, the support loads, the wind profile,
   and the recorded parameter revision. A negative margin names the limiting
   edge, and the edge names which support gave way.

A refusal that a person cannot explain from the events is a defect in the safety
review, not in the reader. The fix is another field or another reason code, and
the code that emits the refusal changes first.
