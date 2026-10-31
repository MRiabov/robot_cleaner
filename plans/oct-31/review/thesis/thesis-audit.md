# Thesis audit: what the thesis is missing

Status (2026-10-31): open. This corrects the scope of
[the architecture audit](../architecture/architecture-audit.md). That audit asked what a
window-cleaning **product** needs; the answer was 97 gaps, and most of them are
P2 by design. This audit asks what a **master's thesis** needs, and it keeps
only the gaps that change a thesis claim, an experiment, or a chapter.

The thesis is a simulation-only, ML-focused study of a composed policy for
window cleaning, evaluated by job completion on a realistic simulated
environment. That is the scope the paper states: "We intentionally omit the
intricate design of the hardware system, as well as commercial aspects such as
supporting software, instead focusing on the machine learning aspect of the
problem" (`docs/paper/window-cleaner-paper.tex`).

Assumption used for the plan: one student, simulation only, no physical build,
P0 as the target and P1 as the stretch, with roughly two semesters left. If the
deadline is shorter, [the plan](thesis-plan.md) says what to cut.

## The one-sentence finding

The repository contains an unusually complete **engineering specification** and
a **conference-paper sketch**, and almost none of the **research apparatus** a
master's thesis is examined on: no research questions, no related-work
positioning, no claim-evidence matrix, no experiment plan with baselines and
ablations, no threats-to-validity argument, no thesis chapter map, and no
fallback thesis if the model-backed policy does not reach the bar.

That is the gap to close. It is not another architecture diagram.

## What the thesis already has

This is not a weak position. The repository already contains most of the
*infrastructure* a thesis would otherwise spend a year building:

| Thesis asset | State | Where |
| --- | --- | --- |
| A real, non-toy task | strong | `docs/prd.md`, the paper |
| A procedural residential scene generator | built, content not accepted | `docs/simulation/scene/` |
| A job specification with expected outcomes and quotas | designed | `docs/simulation/scene/`, `docs/evaluation/` |
| A simulation loop and record schema | built | `docs/simulation/simulation-loop/`, `docs/evaluation/` |
| A runtime authority chain and safety envelope | built | `docs/runtime/`, `src/robot_cleaner/runtime/` |
| A fixed-rule reference policy for order, cleaning, navigation | built, no motion-backed acceptance | `docs/policy/features/` |
| A qualification protocol: frozen suite, counted attempts, one-run rule | designed | `docs/evaluation/features/policy-qualification/` |
| A prediction-origin concept for paired model comparisons | designed | `docs/policy/`, `docs/evaluation/` |
| Dated experiment records | three | `docs/policy/experiments/`, `docs/simulation/experiments/` |
| A paper draft with the framing | draft, no results | `docs/paper/` |

The thesis is therefore not "build a simulator and hope". The missing part is
the **argument and the experiments**, which is exactly what a thesis is graded
on.

## The thesis argument, as it should be stated

### Research questions

- **RQ1.** Can a composed policy — slow model-backed task decisions, fast
  model-backed execution, deterministic safety and coverage layers — complete
  window-cleaning jobs in a realistic simulated residential environment under
  deployment constraints?
- **RQ2.** Which model-backed responsibilities materially change job completion,
  compared with a fixed-rule baseline and an oracle upper bound?
- **RQ3.** Can a preregistered, frozen-suite qualification protocol produce a
  trustworthy estimate of that capability under oracle leakage and tuning
  pressure?
- **RQ4.** Where does the composed policy fail, and which layer owns each
  failure?

### Contributions

- **C1. A benchmark.** A procedurally generated residential window-cleaning
  environment with job specifications, condition quotas, and a scoring contract
  that a third party can run.
- **C2. A composed policy architecture.** Model-backed judgement separated from
  deterministic safety, motion, and coverage accounting, with a typed
  prediction-origin record that makes oracle, fixed-rule, and model-backed
  answers distinguishable in the evidence.
- **C3. A qualification methodology.** Frozen suite, counted attempts, one-run
  rule, failure attribution, and paired origin comparison, designed so a rate
  cannot be improved after the fact.
- **C4. Empirical results.** P0 (and P1 if reached) job-completion rates,
  ablations of the model-backed responsibilities, latency and cost, and a
  failure taxonomy.
- **C5. An artifact.** Code, seeds, configs, frozen manifests, prompts/weights
  references, and a one-command reproduction of the headline table.

### What is *not* a contribution

The robot hardware design, the product, the cloud, the fleet, the service
business, regulatory certification, and sim-to-real transfer. They are
motivation and future work. Saying this explicitly protects the thesis from
examiners asking why a master's project did not produce a product.

## Chapter map

| Chapter | Content | Evidence it needs |
| --- | --- | --- |
| 1. Introduction | the trade, the task, why it is hard, RQs, contributions | the paper's introduction, tightened |
| 2. Related work | VLA/embodied models, TAMP, task benchmarks, sim-to-real, safety shields, evaluation methodology | a literature review that does not exist yet |
| 3. Task and system design | the machine, the water-fed task, the scene, the job specification | PRD, hardware docs, glossary |
| 4. Benchmark | scene generator, condition space, quotas, solvability, metrics | E1 |
| 5. Policy architecture | slow/fast split, deterministic layers, prediction origins, belief state | implemented system, E2 |
| 6. Qualification methodology | frozen suite, counted attempts, one-run rule, attribution | E7 |
| 7. Experiments | baselines, model-backed responsibilities, ablations, robustness | E2-E6 |
| 8. Discussion | threats to validity, simulation boundary, cost, failure analysis | E8, limitations |
| 9. Conclusion | answers to RQs, future work | all |

The current `docs/` tree maps to chapters 3-6. Chapters 1, 2, 7, 8, and 9 have
no owning document at all.

## Claim-evidence matrix

This is the single most useful artifact to create next. Every claim the thesis
makes must have a row; a claim without a row is an opinion.

| Claim | Experiment | Metric | Figure/table | Status |
| --- | --- | --- | --- | --- |
| C1: the benchmark is diverse, solvable, and hard | E1 | quota coverage, solvability, difficulty spread, expert review | corpus table, coverage figure | generator built; acceptance not passed |
| C2: the composition is implemented and runs | E2 | one recorded episode end to end | system diagram, trace | reference policy built; motion-backed acceptance not passed |
| C3: the protocol resists post-hoc tuning | E7 | preregistered vs tuned result, leakage audit | protocol table, leakage audit | designed; not run |
| C4a: fixed-rule baseline completes X% | E2 | job completion, pane coverage, failures | headline table | not run |
| C4b: a model-backed target decision changes completion | E4 | paired completion, target accuracy, latency, cost | paired table, per-scene plot | not started |
| C4c: each model-backed responsibility earns its place | E5 | ablation delta | ablation table | not started |
| C4d: the result generalises to held-out scenes | E6 | completion on unseen profiles/seeds | robustness table | not started |
| C5: an artifact reproduces the table | E9 | one command, same numbers | appendix | partial |

## What the previous audit got right for the thesis

Most of the 97 product gaps are irrelevant here. These survive, because they
change what the thesis can claim:

- **Oracle leakage (AUTO-1, AUTO-4, SIMA-6).** The policy observation carries
  `depth`, `semantic`, and `normal` channels, the job-site edge is supplied by
  the scene, and the job specification declares expected outcomes. A thesis
  claiming model-backed perception must show that no counted attempt reads
  simulator truth. This is the first experiment to design.
- **State estimation and uncertainty (AUTO-3, AUTO-9).** Without a state
  estimate with uncertainty, "the policy is uncertain" is a scalar constant and
  no failure can be attributed to estimation.
- **Planning and control (AUTO-6, AUTO-7, AUTO-8).** A "spatial goal" goes to a
  planner that does not exist. If the thesis evaluates an execution policy, the
  planner and controller are part of the system under test.
- **Statistics (DATA-12, SIMA-8).** The bar is a point estimate with 20
  attempts per quota. A thesis committee will ask for the interval method,
  power, and multiplicity control.
- **Human baseline (DATA-13, SIMA-13).** "A recorded human expert" is a claim
  with no protocol.
- **Fidelity and the simulation boundary (SIMA-1, SIMA-4, SIMA-14).** A
  sim-only thesis is legitimate if it states exactly what the simulation does
  and does not represent. Wind and hose as inputs rather than physics is a
  limitation, not a bug, once it is written down.
- **Provenance and reproducibility (PLAT-3, PLAT-14, SIMA-11).** A result that
  cannot be resolved to a build and a frozen suite is not a result.
- **Failure taxonomy (SAFE-7, SAFE-12).** RQ4 needs a taxonomy and fault
  injection; the evaluation design already hints at attribution.

The other ~70 gaps — cloud, fleet, identity, privacy, hardware structure,
manufacturing, service, regulation — are P2. [The split](thesis-p2-split.md)
lists them one by one so the decision is explicit rather than implied.

## The ten things to fix first

1. Write the RQs, contributions, and the "not a contribution" paragraph.
2. Build the claim-evidence matrix and make every row an experiment id.
3. Decide the thesis shape (A/B/C in [the plan](thesis-plan.md)) and the
   fallback.
4. Design E1, the benchmark-validity study, because every other result depends
   on the benchmark being credible.
5. Design the oracle-leakage audit, because it is the thesis's integrity
   argument.
6. Fix the statistical analysis plan before running the suite.
7. Choose the model-backed responsibility to evaluate first; do not start with
   the full composed policy.
8. Write the threats-to-validity chapter skeleton now, while the choices are
   fresh.
9. Put the thesis timeline and compute budget beside the build order.
10. Build the reproduction artifact as you go, not at the end.

## Files

- [Thesis gaps](thesis-gaps.md): 30 gaps that change a thesis claim or chapter.
- [Thesis plan](thesis-plan.md): three viable thesis shapes, the experiment
  matrix, milestones, compute, risks, and the artifact checklist.
- [P2 split](thesis-p2-split.md): the 97 architecture gaps reclassified into
  thesis-critical, thesis-supporting, and out of scope.
- [The architecture audit](../architecture/architecture-audit.md): retained as the product
  reference; read it as future work, not as the thesis backlog.
