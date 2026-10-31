# Thesis gaps

Status (2026-10-31): open. Thirty gaps that change a thesis claim, experiment,
or chapter. This is the filtered list from [the thesis audit](thesis-audit.md);
the product gaps are in [the P2 split](thesis-p2-split.md).

Severity: **critical** means the thesis cannot be examined as planned without
it; **high** means a chapter or claim is weak; **medium** means it costs time
or credibility but has a workaround.

## A. Research framing

### T1 · There are no research questions, hypotheses, or contributions

**Severity:** critical
**Affects:** chapters 1 and 9, every experiment.
**What exists:** a product requirements document, a build order, and a
conference-paper sketch that states the problem and the design, not the
research questions.
**What is missing:** 3-4 RQs, falsifiable hypotheses, and a contribution list
with the "not a contribution" boundary. Without them, every experiment is
optional and every result is a demo.
**Fix:** adopt the RQ/contribution draft in [the audit](thesis-audit.md) or
rewrite it; make each RQ map to an experiment and a chapter.
**Lands in:** `docs/paper/` or a new `docs/thesis/` outline; chapter 1.

### T2 · There is no related-work positioning

**Severity:** critical
**Affects:** chapter 2, the novelty claim, the choice of baselines.
**What exists:** about ten citations in the paper introduction (VLA, SayCan,
RT-2, OpenVLA, NeRF/3DGS, YOLO-World, ORB-SLAM3, Behaviour-1k).
**What is missing:** a review of the four literatures the thesis sits between:
embodied/VLA policies, task-and-motion planning and composed systems,
simulation benchmarks for service robotics, and evaluation methodology for
embodied agents. No comparison table, no statement of what prior work cannot
do.
**Fix:** a 20-30 page review with one positioning table: method, task, sim/real,
composition, evaluation protocol, open gap.
**Lands in:** chapter 2; a bibliography file.

### T3 · The novelty claim is not stated

**Severity:** critical
**Affects:** the viva, the paper, the contribution list.
**What exists:** the paper claims a system design; the docs claim a
qualification protocol and a prediction-origin concept.
**What is missing:** one sentence a examiner can repeat: what is new —
the benchmark, the composition, the protocol, or the evidence? "A robot that
cleans windows" is not a contribution.
**Fix:** choose the primary novelty (recommended: the benchmark + qualification
protocol, with the composed policy as the instantiation), and defend it against
the nearest prior work.
**Lands in:** chapters 1-2 and the abstract.

### T4 · There is no thesis outline or chapter ownership

**Severity:** high
**Affects:** writing time, supervisor reviews.
**What exists:** a 22-step product build order and a conference paper.
**What is missing:** the chapter map, the page budget, the figure list, and
which document feeds each chapter. The current `docs/` covers chapters 3-6 only.
**Fix:** adopt the chapter map in [the audit](thesis-audit.md#chapter-map) and
assign a word budget per chapter.
**Lands in:** a thesis outline document.

### T5 · There is no claim-evidence matrix

**Severity:** critical
**Affects:** every claim in the abstract, results, and conclusion.
**What exists:** requirements and acceptance tiers; a few experiment records.
**What is missing:** one table mapping claim → experiment → metric → figure →
status. Without it, claims outrun evidence and chapters are written before the
experiment exists.
**Fix:** create the matrix now (draft in [the audit](thesis-audit.md#claim-evidence-matrix));
add a row before writing any result sentence.
**Lands in:** the thesis plan and chapter 7.

### T6 · The thesis/product scope boundary is implicit

**Severity:** high
**Affects:** time, examiner expectations, what to cut.
**What exists:** a PRD with P0/P1/P2 and a 22-step build order that includes
hardware, field trials, and commercial work.
**What is missing:** an explicit statement of which steps are thesis, which are
future work, and why. Without it, the thesis looks like an unfinished product.
**Fix:** publish the boundary: thesis = simulation, P0/P1, benchmark,
composition, qualification; everything else = future work with a one-line
justification.
**Lands in:** chapter 1 and the P2 split.

## B. Benchmark validity

### T7 · The benchmark has quotas, not measured difficulty

**Severity:** critical
**Affects:** C1, E1, every completion rate.
**What exists:** 1,000 generated scenes, 21 condition quotas, a coverage report.
**What is missing:** evidence that the conditions are (a) realisable, (b)
distinct in difficulty, (c) solvable, and (d) representative. The prior review
found eight of 21 quotas are satisfied by nearly every scene, and 205 scenes in
one grade band. A benchmark whose quotas are free is not a benchmark.
**Fix:** E1: measure per-quota scene counts, solvability by an oracle policy,
completion spread by the reference policy, and an expert review of a stratified
sample.
**Lands in:** chapter 4 and `docs/simulation/scene/`.

### T8 · Oracle leakage is not audited

**Severity:** critical
**Affects:** C2, RQ1, the integrity of every model-backed result.
**What exists:** a rule that the policy never receives the exact simulated pose
or expected outcome; a policy observation with `rgb`, `depth`, `semantic`, and
`normal`; a scene-declared stay region and a job specification with expected
outcomes.
**What is missing:** a per-channel audit of what the policy can read in a
counted attempt, and an experiment that removes or perturbs the privileged
channels to show the rate changes. If `semantic`/`normal`/`depth` are
simulator-only, a perception claim is an oracle claim.
**Fix:** classify every observation channel as physical, simulator-only, or
debug; forbid the latter in a counted attempt; run E8 leakage audit.
**Lands in:** chapter 5 and the runtime observation contract.

### T9 · EASY, STANDARD, and mixed are not calibrated

**Severity:** high
**Affects:** the P0/P1/P2 ladder.
**What exists:** prose definitions (front-only, three or four target windows,
level ground, up to three complications) and a mixed suite.
**What is missing:** evidence that the tiers differ in difficulty for the
reference policy, and that a P0 result is not a P1 result on a relabelled set.
The prior review also found the plan defines EASY in panes where the tier is
defined in windows.
**Fix:** measure reference-policy completion per tier; publish the difficulty
ordering; fix the pane/window definition.
**Lands in:** chapter 4 and `docs/evaluation/`.

### T10 · The human-expert baseline has no protocol

**Severity:** high
**Affects:** C4, the comparison claim.
**What exists:** one line in the build order: "a recorded human expert".
**What is missing:** who, on what interface, with what time budget, how scored,
how many, inter-rater agreement, and whether the human works in the simulator
or on the real task. A baseline without a protocol is an anecdote.
**Fix:** define the protocol, or drop the human baseline and use the reference
policy plus an oracle upper bound.
**Lands in:** chapter 7 and `docs/evaluation/`.

### T11 · The benchmark is not packaged for reuse

**Severity:** high
**Affects:** C1 and C5.
**What exists:** a generator and checked-in plans in `config/`.
**What is missing:** a versioned release of the frozen manifests, the job
specifications, the scorer, the baseline results, a licence, and a usage
example. A benchmark contribution that cannot be run by someone else is a
dataset, not a benchmark.
**Fix:** freeze a v1 suite, publish a manifest index and a scorer CLI, and
reproduce the baseline table from a clean checkout.
**Lands in:** chapter 4 and the artifact appendix.

## C. Experiments and analysis

### T12 · There is no experiment matrix

**Severity:** critical
**Affects:** chapters 7, the timeline.
**What exists:** three dated experiment records and a build order.
**What is missing:** the matrix of experiment × research question × independent
variable × condition × metric × expected result. Which model, on which scenes,
against which baseline, at what sample size?
**Fix:** adopt the matrix in [the plan](thesis-plan.md#experiment-matrix) and
give every experiment an id, a freeze date, and an owner (you).
**Lands in:** chapter 7 and a preregistration file.

### T13 · There are no learned or classical baselines

**Severity:** critical
**Affects:** C4, RQ2.
**What exists:** a fixed-rule reference policy, an oracle-backed path, and a
planned human.
**What is missing:** at least one external baseline from the literature — a
zero-shot VLA/embodied model, an end-to-end imitation policy, or a classical
TAMP pipeline — and a trivial baseline (never clean, random target, greedy
nearest window). Without them, "our composed policy works" has no reference
class.
**Fix:** pick one learned and one classical baseline that can run on the same
observation and scenes; report the same metrics.
**Lands in:** chapter 7.

### T14 · There is no ablation plan for the composition claim

**Severity:** critical
**Affects:** C2, RQ2.
**What exists:** the architecture separates model-backed judgement, fixed-rule
safety, fixed-rule sweep, and prediction origins.
**What is missing:** the experiments that remove each part: rule-only target
selection, oracle target selection, model target selection, model execution vs
fixed execution, no replanning, no scene diversity, no safety envelope. The
composition claim is only as good as the delta each part produces.
**Fix:** a 2^k-style ablation table over the responsibilities that can be
toggled, one change at a time, paired on the same scenes.
**Lands in:** chapter 7 and `docs/policy/experiments/`.

### T15 · The statistical analysis plan is missing

**Severity:** critical
**Affects:** every rate and comparison, the viva.
**What exists:** a 95% interval mentioned as an open question; 100 jobs and 20
per quota; a one-run rule.
**What is missing:** the interval method, paired test for two policies on the
same scenes, power calculation, multiplicity control across quotas, handling of
clustered scenes, and a rule for a quota with too few attempts. At 18/20 the
Wilson interval is roughly 0.70-0.97; sixteen quota checks at 95% give a
family-wise error near 56%.
**Fix:** write the analysis plan before the run; preregister the primary
endpoint and the quota rule.
**Lands in:** chapter 6/7 and `docs/evaluation/`.

### T16 · The model choice and adaptation method are undefined

**Severity:** high
**Affects:** E4, budget, latency.
**What exists:** the paper names model families (VLM, embodied model, 2D/3D
detection) and the docs define capabilities, not models.
**What is missing:** which model, which provider, prompt vs fine-tune, input
resolution, context length, output schema, fallback, and why. A thesis must
justify the choice, not just call an API.
**Fix:** a model-selection section with 2-3 candidates, a small pilot on the
target-selection capability, and a cost/latency table.
**Lands in:** chapter 5/7.

### T17 · Latency and cost are not first-class measurements

**Severity:** high
**Affects:** RQ1 ("deployment constraints"), the paper's latency metric.
**What exists:** a `400-700 ms` cloud-call estimate and a note that wall-clock
latency is a performance figure, not simulation time.
**What is missing:** per-stage latency (capture, inference, authorization),
p50/p95, tokens and dollars per job, and the effect of latency on completion
(the chunked-execution ceiling is `1.4-2.5x` real time).
**Fix:** instrument the pipeline, report latency and cost per job beside
completion, and include a latency-degradation experiment.
**Lands in:** chapter 7.

### T18 · Failure analysis is designed but not reported

**Severity:** high
**Affects:** RQ4, chapter 8.
**What exists:** an attribution rule (scene, data, perception, map,
localization, estimator, reasoning, action, policy, runtime, safety,
evaluation).
**What is missing:** the taxonomy as a results table, counts per owner, example
traces, and the repair each failure implies.
**Fix:** classify every failed attempt in the headline run; report the top five
clusters with a trace excerpt each.
**Lands in:** chapter 8.

### T19 · There is no threats-to-validity argument

**Severity:** critical
**Affects:** chapter 8, the examiner's first question.
**What exists:** scattered disclaimers ("not a physical claim", "scene content
not accepted").
**What is missing:** construct validity (is job completion the right proxy?),
internal validity (oracle leakage, scene-policy coupling, tuning), external
validity (Irish housing, sim-to-real), and statistical conclusion validity
(power, multiplicity). Each threat needs a mitigation or an explicit
limitation.
**Fix:** write the four-part threats section now; add a mitigation experiment
for the two that can be tested (leakage, tuning).
**Lands in:** chapter 8.

### T20 · The simulation boundary is disclaimed, not owned

**Severity:** critical
**Affects:** what the thesis may claim.
**What exists:** the docs say simulation only and physical transfer is P2; the
wind, hose, water, and battery are inputs rather than physics.
**What is missing:** a positive statement of what the simulator *does*
represent and the evidence for each (kinematics, contact, terrain, sensing,
latency), plus what it explicitly does not. A sim-only thesis is fine; an
unbounded simulation claim is not.
**Fix:** a fidelity table (phenomenon × represented × evidence × limitation)
and a one-paragraph scope statement.
**Lands in:** chapter 3/8.

### T21 · Research integrity is designed but not operationalised

**Severity:** high
**Affects:** the credibility of the headline number.
**What exists:** the one-run rule, counted attempts, frozen suite, prediction
origins — a strong foundation.
**What is missing:** a preregistration artifact (primary endpoint, suite
revision, analysis plan, stopping rule), a log of every suite use, and a
statement of what was tuned on development data.
**Fix:** write and hash the preregistration before the run; publish the suite
use log.
**Lands in:** chapter 6 and the artifact.

### T22 · Generalisation and robustness are not tested

**Severity:** high
**Affects:** C1/C4, external validity.
**What exists:** held-out splits by seed and profile.
**What is missing:** experiments on unseen profiles, perturbed scenes (moved
objects, lighting, weather inputs), and a seed-sensitivity analysis. A single
held-out suite is a test, not a generalisation study.
**Fix:** add E6 with at least two shifts that were never in development.
**Lands in:** chapter 7.

## D. Delivery and artifact

### T23 · Reproducibility has no end-to-end path

**Severity:** critical
**Affects:** C5, every number.
**What exists:** fixed seeds, digests, frozen suites, a CI quality job.
**What is missing:** one command from a clean checkout to the headline table,
a pinned environment, the model/prompt revision, the suite revision, and the
artifact store access rule. The current `data_revision` is optional free text
and the CI cannot run the simulator.
**Fix:** a `make reproduce` (or `uv run …`) that regenerates the table from the
frozen artifacts, tested on a second machine.
**Lands in:** appendix and the repository.

### T24 · There is no thesis timeline or fallback shape

**Severity:** critical
**Affects:** whether the thesis finishes.
**What exists:** a product build order that assumes a working robot, MuJoCo,
and a model-backed policy.
**What is missing:** a deadline-driven plan with three viable shapes (A:
benchmark + protocol + reference; B: + one model-backed responsibility; C: full
composed policy) and a decision date for dropping to A.
**Fix:** adopt [the plan](thesis-plan.md), set the drop-dead date for Shape C,
and put the supervisor review dates in the calendar.
**Lands in:** the thesis plan.

### T25 · There is no negative-result plan

**Severity:** high
**Affects:** the conclusion if the bar is missed.
**What exists:** "a result below the bar is kept" as a product rule.
**What is missing:** the thesis narrative if the model-backed policy does not
beat the rule baseline: the benchmark and protocol are still contributions, and
the negative result is still a result. Without this, a missed bar looks like
failure.
**Fix:** write the "if we do not reach P0/P1" paragraph now; define what result
would still answer each RQ.
**Lands in:** chapter 1/9.

### T26 · The artifact and licence checklist is missing

**Severity:** high
**Affects:** C5, the examination.
**What exists:** a repository and an asset store with licences.
**What is missing:** what is released (code, manifests, prompts, weights
references, results), under what licence, with what third-party notices
(models, assets, datasets), and what cannot be released (private assets,
provider terms).
**Fix:** an artifact appendix with a file list, licences, and a data availability
statement.
**Lands in:** appendix.

### T27 · Ethics is unaddressed

**Severity:** medium
**Affects:** the ethics section and any future field work.
**What exists:** simulation only; a future field capture mentioned in
`policy/data.md`.
**What is missing:** a short statement that the thesis uses no human subjects
and no personal data; if a human baseline is used, consent and data handling;
if images of homes are ever collected, a DPIA path.
**Fix:** one page, even if the answer is "not applicable, because".
**Lands in:** chapter 3/appendix.

### T28 · There is no publication or venue plan

**Severity:** medium
**Affects:** the paper draft and the thesis timeline.
**What exists:** an IEEE conference template and a design sketch with no
results.
**What is missing:** the target venue, the paper's claim once results exist,
and how the thesis chapters become a paper. A master's thesis often needs a
paper submission, and the current draft cannot be submitted without results.
**Fix:** choose the venue and the paper's headline experiment; write the paper
after E4/E5, not before.
**Lands in:** the plan.

### T29 · Examiner-facing definitions are not owned by the thesis

**Severity:** high
**Affects:** every claim about autonomy and completion.
**What exists:** glossary definitions in `docs/glossary.md` (job completion,
intervention, counted attempt, autonomy).
**What is missing:** the thesis's own definitions, with the operational test
used in the experiments. A glossary in a repository is not a methods section.
**Fix:** a definitions table in chapter 3 with the exact measurement rule for
each.
**Lands in:** chapter 3.

### T30 · The writing and figure plan is missing

**Severity:** medium
**Affects:** the final months.
**What exists:** four concept figures in the paper.
**What is missing:** the thesis figure list (system diagram, benchmark
coverage, experiment matrix, headline results, ablations, failure taxonomy,
latency/cost), the tables, and the writing order.
**Fix:** list every figure and table now; each one maps to a claim-evidence row.
**Lands in:** the plan and chapter 7.
