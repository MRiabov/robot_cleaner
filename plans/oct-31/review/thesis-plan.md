# Thesis plan: three shapes, one experiment matrix

Status (2026-10-31): open. A deadline-driven plan for a simulation-only master's
thesis at commit `b3bb8d85`. It assumes one student, no physical build, P0 as
the target and P1 as the stretch. Change the week numbers to your real
deadline; the order and the cut rules matter more than the dates.

The plan exists because the current build order is a **product** order: it
assumes a working articulated robot, a MuJoCo backend, accepted scene content,
and a model-backed policy. A thesis cannot bet on all four.

## Choose the shape now

| Shape | Contribution | Needs | Risk | When to choose |
| --- | --- | --- | --- | --- |
| **A. Benchmark and protocol** | C1 benchmark + C3 qualification methodology + reference baseline + failure analysis | scene generator, job spec, reference policy, no model | low | robot motion or model access is not ready by the decision date |
| **B. Benchmark, protocol, one model-backed responsibility** | A + C2 composition (target selection) + C4 paired result | A + one VLM/embodied model for target selection, oracle executor | medium | **recommended default** |
| **C. Full composed policy** | B + model-backed execution, P0/P1 rate | B + MuJoCo robot, execution predictor, training/fine-tune, compute | high | robot and model are both proven by the decision date |

**Recommendation: commit to B, with C as a stretch and A as the fallback.**
B is a defensible master's thesis: a benchmark, a methodology, a composition
claim tested with one model-backed responsibility, and a paired result against
a fixed-rule and an oracle baseline. It does not require the full VLA.

**Decision date:** set a hard date (suggested: week 10) at which C is dropped
unless the robot moves through contact on the chosen backend and one model
answers the target-selection capability with a measured latency. Dropping to A
is not a failure; it is the plan.

## Experiment matrix

Every experiment has an id, a preregistered metric, and a figure. The matrix is
the thesis's spine.

| Id | Question | Conditions | Independent variable | Metric | Baselines | Figure | Shape |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | Is the benchmark diverse, solvable, and hard? | 1,000 scenes, 21 quotas, held-out profiles | none (measurement) | quota coverage, solvability by oracle, completion spread, expert rating | — | coverage and difficulty plots | A |
| E2 | What does a fixed-rule policy achieve? | frozen dev + validation suites | policy = reference | job completion, pane coverage, failures, water/time | random target, greedy nearest | headline baseline table | A |
| E3 | What is the oracle upper bound? | same suites | target/pose = scene truth | completion | reference | headroom table | A |
| E4 | Does a model-backed target decision change completion? | paired scenes | rule vs model vs oracle target selection | paired completion delta, target accuracy, latency, cost | reference, oracle | paired table + per-scene plot | B |
| E5 | Which part of the composition earns its place? | paired scenes | remove one responsibility at a time | completion delta | full composition | ablation table | B/C |
| E6 | Does it generalise? | unseen profiles/seeds, perturbations | shift type | completion delta | in-distribution | robustness table | B/C |
| E7 | Does the protocol resist tuning? | development vs frozen suite | preregistered vs tuned | difference, suite-use log | naive repeated tuning | protocol table | A/B |
| E8 | Is there oracle leakage? | counted attempt | remove/perturb privileged channels | completion delta, channel audit | full channels | leakage audit table | A/B |
| E9 | Can the result be reproduced? | clean checkout | none | identical table, runtime | — | artifact appendix | A/B/C |

### Primary and secondary endpoints

- **Primary (preregistered):** job completion on the frozen suite, with the
  interval method stated before the run. One primary endpoint, one suite
  revision.
- **Secondary:** pane coverage, interventions, critical safety/property events,
  latency p50/p95, cost per job, failure category, water/time budget use.
- **Exploratory:** per-quota rates, per-scene deltas, qualitative traces.

### Analysis plan (write before E2)

- Interval: Wilson or exact, stated with the confidence level.
- Paired comparison: McNemar for completion on the same scenes; bootstrap for
  the delta; report effect size.
- Multiplicity: a family-wise or false-discovery rule across quotas; the
  primary endpoint is exempt and named.
- Power: compute the detectable difference at the planned n; if 100 jobs cannot
  detect the effect you care about, say so and treat the result as descriptive.
- Quota rule: a quota with fewer than the minimum eligible attempts is reported
  as underpowered, not as a pass or a failure.
- Clustering: scenes are the unit; do not treat panes within a job as
  independent.

## Milestones

Relative weeks; compress by cutting Shape C and E6 first.

| Weeks | Work | Exit condition |
| --- | --- | --- |
| 1-2 | RQs, contributions, chapter map, claim-evidence matrix, related-work skeleton | supervisor signs off the framing |
| 3-4 | E1 design, oracle-leakage design, analysis plan, preregistration draft | preregistration hashed |
| 5-8 | E1 benchmark validity; E2 reference baseline; fix the scene blockers it exposes | baseline table reproduced twice |
| 9-10 | E8 leakage audit; E7 protocol dry run; model pilot and selection | **decision date for Shape C** |
| 11-16 | E4 model-backed target selection; E5 ablation; E6 robustness (if time) | paired result with intervals |
| 17-20 | E3 oracle bound; E9 reproduction; failure taxonomy; figures | headline table frozen |
| 21-24 | Write results, discussion, threats; full draft to supervisor | complete draft |
| 25-26 | Revisions, artifact, appendix, viva preparation | submitted |
| 27-28 | Buffer | — |

The writing is not left to the end: chapters 2 and 3 are written in weeks 1-8,
and each experiment writes its own results section when it closes.

## Compute and cost budget

Fill these with measured numbers; the point is to have the envelope before
committing to Shape C.

| Item | Estimate | How to bound it |
| --- | --- | --- |
| Scene generation | one 1,000-scene build took ~239 s in the prior review | measure again; generation is cheap |
| One job attempt | job length × (1 / real-time factor) | measure the reference policy on 5 jobs |
| Qualification run | 100 jobs × attempt + retries | 100 × measured attempt, in parallel by scene |
| Ablations | 4-6 × qualification run | paired subsets, not the full suite each time |
| Model inference | calls/job × 100 × price/call | log tokens and dollars from the pilot |
| Storage | traces + renders + reports | measure one job, multiply, apply retention |
| Wall-clock ceiling | chunk length / inference latency | the policy architecture's `1.4-2.5×` note |

If the product of (qualification run × ablations) exceeds the remaining compute
budget, cut ablations to the three that answer RQ2 and move the rest to future
work.

## Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| The articulated robot never moves through contact | high | kills Shape C | Shape A/B do not need it; use the oracle/fixed executor |
| MuJoCo migration slips | high | slows every run | stay on the frozen backend for the thesis; treat the migration as future work |
| Scene content is not accepted | high | benchmark credibility | E1 is the acceptance study; use the generator's structure, not the unaccepted content, for the baseline |
| Model access, cost, or latency | medium | kills E4 | pilot two providers in weeks 9-10; keep a local small model as fallback |
| 100 jobs cannot detect the effect | medium | weak result | power calculation early; add paired scenes rather than more jobs |
| Supervisor availability | medium | writing slips | schedule reviews at weeks 2, 10, 20, 24 |
| Scope creep into the product | high | thesis unfinished | the P2 split is the boundary; every new doc gets "thesis or future work?" |

## Negative-result plan

Write this paragraph now and keep it:

> If the model-backed responsibility does not improve job completion over the
> fixed-rule baseline, the thesis still contributes the benchmark, the
> qualification protocol, the leakage audit, and a measured negative result
> showing where the composition does not pay. The RQs are answered: RQ1 by the
> reference and oracle bounds, RQ2 by a null or negative delta with intervals,
> RQ3 by the protocol's behaviour, RQ4 by the failure taxonomy.

A null result with a credible protocol is a thesis. An unmeasured claim is not.

## Artifact checklist

- [ ] Repository snapshot with a tagged commit.
- [ ] Environment lock and one-command reproduction.
- [ ] Frozen suite: manifests, job specifications, seeds, digests.
- [ ] The scorer and the report schema.
- [ ] Baseline results and the headline table.
- [ ] Model and prompt revisions, provider terms, weights licence.
- [ ] Latency and cost logs.
- [ ] Failure traces for the top five clusters.
- [ ] Third-party notices for assets and models.
- [ ] A README that a stranger can follow.

## What to stop doing

- Stop expanding the product architecture; it is P2.
- Stop treating the 22-step build order as the thesis plan.
- Stop adding scene features that E1 does not measure.
- Stop writing the paper before E4/E5 exist.
- Stop claiming the 90% target as the thesis target; P0 is the target, P1 is
  the stretch.

## What to do this week

1. Write the RQs and contributions, and send them to the supervisor.
2. Create the claim-evidence matrix with E1-E9.
3. Write the analysis plan and the preregistration draft.
4. Book the decision-date review.
5. Start the related-work table with five rows.
