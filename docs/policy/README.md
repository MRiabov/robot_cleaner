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

The P2 tier of
[the acceptance ladder](../prd.md#the-software-only-policy-acceptance-ladder)
holds, with the target decision and the execution model-backed on every counted
attempt. The policy qualification result reports the P0 and P1 tiers beside it.

A supporting estimator may be a fixed rule, but it is never oracle-backed on a
counted attempt. The capability detail is in [architecture](architecture.md)
and [perception](perception.md).

## The P0 slice

P0 is measured on `EASY` jobs: three or four target windows on the front
elevation, no rear targets, no route-blocking complication, and level or gently
sloped ground.

That is a simpler problem, not a policy that is handed answers. A counted
model-backed attempt receives no declared or oracle-backed answer to a question
the policy must answer: it perceives and decides from its policy observation,
and the task-specific predictors answer whatever that smaller problem needs. The
simplification is in the problem and the scene: a P0 scene needs the front
elevation and its windows, the approach, and the front ground, while the
backyard, vehicles, loose debris, and steep terrain are not built for P0 because
no P0 job can reach them. Non-complex terrain is a P0 capability, answered from
measured support. A separate terrain predictor is an optional research lever,
not a precondition for any tier: the same predictor may answer it, and a second
one is added only if it measures better.

## What a tier costs

The tier rate is the acceptance; the composition is the cheapest hypothesis that
can reach it. Nothing below is built because it appears in the table.

| Tier | Product outcome | Model-backed predictors | Fixed-rule work | Cloud calls |
| --- | --- | --- | --- | --- |
| P0 | `30 %` of `EASY` front-only jobs | target decision, execution | safety envelope, sweep, pane coverage | one slow call per target, one fast call per `1 s` chunk |
| P1 | `60 %` of `STANDARD` jobs | the same two; a task-specific safety predictor only if a measured case fails | the same | the same |
| P2 | `90 %` of the mixed policy qualification suite | the same, plus measured additions | the same | the same |

The call counts are a planning estimate, and the probes replace them with
measured counts and latencies. The two roles are the only fixed cost in
model-backed predictors. A safety predictor, a second perception predictor, or
another task predictor is a measured addition; if the two-predictor composition
clears the tier, nothing else is built.

## Read next

- [architecture](architecture.md)
- [perception](perception.md)
- [data](data.md)
- [experiments](experiments/README.md)
- [research](research/README.md)
- [ADR](ADR.md)
- [features](features/README.md)
