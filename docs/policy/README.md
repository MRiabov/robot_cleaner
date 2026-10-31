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

The epic closes at the P2 tier: at least 90% of the
[counted job attempts](../glossary.md#counted-job-attempts) on the sealed mixed
[qualification suite](../glossary.md#qualification-suite), overall and in every
mandatory job condition quota, are
[successful attempts](../prd.md#the-software-only-policy-acceptance-ladder):
every required, reachable, in-scope pane completed, no false
[pane completion](../glossary.md#pane-completion), no critical safety or
property event, inside the preregistered simulation-time, water, and battery
budget, and at the required safe in-region terminal pose — with no routine
human driving, target selection, alignment confirmation, exception approval, or
a confirmation of pane completion during an attempt. P0 and P1 are the lower
tiers at `30 %` and `60 %`, and the qualification record reports every tier.

The required model-backed capabilities are the target decision — whether and
which window to clean — and the execution — driving, approach, and mast
clearance. The cleaning sweep, the safety envelope, and coverage accounting are
deterministic. Every other estimator in [perception](perception.md) is a
supporting lever; the attempt record names the origin that answered each, and a
supporting estimator may be deterministic. An oracle-backed origin is a
baseline, not a counted attempt: it cannot supply an answer to a counted
model-backed attempt. The bar counts only when both required roles are
model-backed on every counted attempt.

**The P0 slice is front-only.** P0 is measured on `EASY` jobs: three or four
target windows on the front elevation, no rear targets, no route-blocking
complication, and level or gently sloped ground.

That is a simpler problem, not a policy that is handed answers. A counted
model-backed attempt receives no declared or oracle answer to a question the
policy must answer: it perceives and decides from its observation, and the task
models answer whatever that smaller problem needs. The simplification
is in the problem and the scene: a P0 scene needs the front elevation and its
windows, the approach, and the front ground, while the backyard, vehicles, loose
debris, and steep terrain are not built for P0 because no P0 job can reach them.
Non-complex terrain is a P0 capability, answered from measured support. A
separate terrain model is an optional research lever, not a precondition for any
tier: the same model may answer it, and a second model is added only if it
measures better.

## Read next

- [architecture](architecture.md)
- [perception](perception.md)
- [data](data.md)
- [experiments](experiments/README.md)
- [ADR](ADR.md)
- [features](features/README.md)
