# Policy

The epic that decides what to clean and where to go next. It is handed a
[policy observation](../glossary.md#policy-observation), the
[job specification](../glossary.md#job-specification), and the runtime's own
snapshot, and it answers with a bounded
[policy proposal](../glossary.md#policy-proposal): which pane, in which window,
from which approach pose, along which route, and whether a pane is done. It does
not move anything. The [runtime](../runtime/README.md) decides whether a policy
proposal is current, authorized, stable, and collision-free before any
[actuator command](../glossary.md#actuator-command) leaves the robot agent.

This README is the entry point. [Architecture](architecture.md) owns the closed
loop and where authority sits. [Perception](perception.md) owns each estimator
and the responsibility a model-backed prediction must carry. [Data](data.md)
owns where training and evaluation data comes from and the audit that must pass
before any of it is used. Measurements live in
[experiments](experiments/README.md); decisions live in [the ADR](ADR.md).

Three features exist as code today:
[window-order](features/window-order/README.md) holds the job definition and the
order windows are cleaned in, [cleaning](features/cleaning/README.md) holds the
mounted executor that owns one pane pass, and
[navigation](features/navigation/README.md) holds motion inside the job site
edge. Perception and the prediction request have no feature directory yet; the
epic documents describe them until their code exists, and a directory is created
only when it has requirements and a named acceptance test.

## Closes when

At least 90% of the [counted job attempts](../glossary.md#counted-job-attempts)
on the sealed P0 [qualification suite](../glossary.md#qualification-suite) end
in [job completion](../glossary.md#job-completion), with no critical safety
failure executed, and with no routine human driving, target selection, alignment
confirmation, exception approval, or a confirmation of
[pane completion](../glossary.md#pane-completion) during an attempt.

## Read next

- [architecture](architecture.md)
- [perception](perception.md)
- [data](data.md)
- [experiments](experiments/README.md)
- [ADR](ADR.md)
- [features](features/README.md)
