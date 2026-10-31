# Runtime todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| A runtime port for the policy | Publish a narrow runtime interface for the event log and the controller, so `policy/features/window_order/sequencing.py`, `policy/features/cleaning/pane_cleaning.py`, and `policy/features/navigation/authorization.py` stop importing runtime internals. | The epic import rule |
| The fault latch | A fault raised from `PAUSED`, `DISABLED`, or `BOOTING` raises `ValueError`, logs nothing, and leaves the workflow resumable, and an e-stop cycle also clears a raised fault. Make the fault a latch that always logs an event and locks out, and let only `reset_fault` clear it. (review `RT-1`) | The safety review; the runtime epic's closing rule |
| Freshness per input | One `0.5 s` bound covers the safety input produced at `100 Hz`, the support load, the wind estimate, and the actuator command the policy proposes. Give each input its own bound from its producer, and refuse the safety input on the first missed step. (review `RT-3`) | The refusal event; the safety response |
| The e-stop release event | `runtime.e_stop` carries `active` only as `true`, and the reset emits no event. Emit the release with the workflow state it returns to. (runtime review, documents and code) | The safety review |
