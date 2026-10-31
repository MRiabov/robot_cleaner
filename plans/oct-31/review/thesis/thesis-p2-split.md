# The 97 architecture gaps, reclassified for a master's thesis

Status (2026-10-31): a scope decision, not a new audit. The
[architecture audit](../architecture/architecture-audit.md) was written against a product; the
thesis is a simulation-only, ML-focused study. This file says, gap by gap, what
matters for the thesis and what is P2.

Counts: **33 thesis-relevant, 30 thesis-supporting, 34 out of scope.** The
33 thesis-relevant gaps collapse into the 30 actionable items in
[thesis-gaps.md](thesis-gaps.md); the list here is the trace back to the
product audit so nothing is silently dropped.

Reading the columns:

- **Critical** — changes a thesis claim, experiment, or chapter. Must be
  addressed in the thesis, at least as a stated limitation.
- **Supporting** — improves the evidence or the artifact, but the thesis can
  finish without it if time runs out.
- **P2** — product, hardware, cloud, service, regulation. Future work. Not a
  thesis gap.

## Product and operating model

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | PROD-9 | only simulation time exists; latency and job time are thesis metrics and are wall clock |
| Supporting | PROD-5, PROD-6, PROD-13 | job lifecycle, unfinished-job behaviour, and the hose tether shape the simulated job and its failures |
| P2 | PROD-1, PROD-2, PROD-3, PROD-4, PROD-7, PROD-8, PROD-10, PROD-11, PROD-12, PROD-14 | actors, console, fleet, privacy, service, regulation, economics |

The thesis has no cleaning company, no supervisor console, and no billing. It
does have a simulated job and a completion definition, which is why PROD-5/6/13
are supporting rather than out.

## Autonomy

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | AUTO-1, AUTO-2, AUTO-3, AUTO-4, AUTO-5, AUTO-6, AUTO-9, AUTO-11, AUTO-12 | the policy's perception, state, map, planner, uncertainty, diagnosis, and latency are the system under test |
| Supporting | AUTO-7, AUTO-8, AUTO-10, AUTO-13 | control, alignment, supervision definition, and recovery affect completion but can be scoped as fixed rules or limitations |
| P2 | — | none; autonomy is the thesis |

If the thesis evaluates a target-selection predictor against a fixed executor
(Shape B), AUTO-6/7/8 shrink to "the executor is a fixed rule and is stated as
such". If it evaluates execution (Shape C), they become critical.

## Safety and assurance

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | SAFE-7, SAFE-12 | the thesis needs a failure taxonomy and fault injection to answer RQ4 |
| Supporting | SAFE-1, SAFE-2, SAFE-6, SAFE-13, SAFE-14 | a lightweight hazard rationale, safe states, the supervisor's role, people in the scene, and property-damage limits support the safety metric |
| P2 | SAFE-3, SAFE-4, SAFE-5, SAFE-8, SAFE-9, SAFE-10, SAFE-11 | independence, watchdog, e-stop, threat model, edge runtime, incident observability, certification |

A master's thesis does not need a certified safety case. It does need to say
what a "critical safety or property event" is, count it, and show the guardrail
is tested. That is SAFE-7/12 plus a paragraph, not SAFE-1 through 5.

## Physical machine

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | PHYS-2, PHYS-10 | mast deflection versus the brush band, and tyre friction versus the scene grades, decide whether the simulated machine is plausible |
| Supporting | PHYS-4, PHYS-5, PHYS-6, PHYS-14 | outrigger behaviour, power/water budgets, and the hardware contract bound what the simulation may claim |
| P2 | PHYS-1, PHYS-3, PHYS-7, PHYS-8, PHYS-9, PHYS-11, PHYS-12, PHYS-13 | structure, tolerances, sensors, environment, hazards, manufacturing, transport, bench identification |

The thesis does not build the machine. It must not claim more about it than the
simulation represents. PHYS-2 and PHYS-10 are the two places where an
implausible simulation would invalidate a result.

## Data and machine learning

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | DATA-4, DATA-7, DATA-9, DATA-12, DATA-13 | dataset identity, adequacy, model registry, statistics, and the human baseline are thesis evidence |
| Supporting | DATA-1, DATA-5, DATA-6, DATA-8, DATA-10, DATA-14 | ownership, labelling, splits, training runs, inference placement, retention |
| P2 | DATA-2, DATA-3, DATA-11 | privacy, field capture, production monitoring |

If the thesis does not fine-tune (prompt-only), DATA-5/8 shrink; DATA-4/9 still
matter because the thesis must name exactly which model, prompt, and weights
produced a result.

## Software platform

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | PLAT-2, PLAT-3, PLAT-6, PLAT-14 | schema evolution for frozen records, build provenance, long-run event persistence, and a CI that can run the simulator |
| Supporting | PLAT-1, PLAT-4, PLAT-10, PLAT-13 | composition root, config, extension points for models, licence gate |
| P2 | PLAT-5, PLAT-7, PLAT-8, PLAT-9, PLAT-11, PLAT-12 | cloud seam, security, real-time target, SLOs, identity, observability |

A thesis artifact must be reproducible, not production-grade. Provenance and a
runnable pipeline are the line.

## Simulation and evidence

| Class | Gaps | Why |
| --- | --- | --- |
| Critical | SIMA-1, SIMA-2, SIMA-4, SIMA-5, SIMA-6, SIMA-7, SIMA-8, SIMA-9, SIMA-11, SIMA-14 | fidelity, parameter identification, physical inputs, budgets, self-declared outcomes, coverage, statistics, determinism, custody, and the simulation boundary are the thesis's validity |
| Supporting | SIMA-3, SIMA-10, SIMA-12, SIMA-13 | domain randomisation, capacity/cost, backend qualification, human baseline |
| P2 | — | none; this is the evidence base |

## What this means for the next conversation with a supervisor

Say this, not "I have 97 gaps":

> The product architecture has 97 gaps, but 34 are P2 and 30 are supporting.
> The thesis-relevant set is 33, and they collapse into 30 actionable items:
> the research framing, benchmark validity, experiment design, statistics,
> oracle leakage, validity threats, reproducibility, and a fallback thesis
> shape. The engineering base is largely built; the missing part is the
> research apparatus, not more product architecture.

Then show [the thesis plan](thesis-plan.md) and ask for the Shape B/C decision
date.
