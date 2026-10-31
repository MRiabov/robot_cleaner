# Architecture deep dive: Data and machine learning

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
6 critical, 7 high, and 1 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# Architectural gap analysis — data and ML platform

Scope: the data supply chain, dataset/split governance, training and model
lifecycle, inference, prediction-origin contracts, evaluation statistics, data
protection, data operations, and MLOps ownership.

Sources read: `docs/policy/data.md`, `docs/policy/architecture.md`,
`docs/policy/perception.md`, `docs/policy/ADR.md`, `docs/policy/experiments/`,
`docs/evaluation/architecture.md`, `docs/evaluation/features/job-records/`,
`docs/evaluation/features/policy-qualification/`,
`docs/general-architecture/record-readers.md`, `docs/infrastructure/`,
`docs/glossary.md`, `docs/prd.md`, `docs/development-plan.md`,
`docs/development-context.md`, and the corresponding code under
`src/robot_cleaner/evaluation/`.

The pattern behind most gaps: the repository specifies **what a result must
record** in great detail (digests, readers, revisions, origins) but almost
nothing about **the system that produces and operates the data and models**.
The contracts are ahead of the platform.

---

### DATA-1 · No owner or release authority for the data and ML platform

Severity: critical

What the architecture must decide: which epic owns collection, ingestion,
dataset assembly, labelling, training, model registry, inference service, and
monitoring; who may create or amend a split; who signs off a dataset as
adequate and a checkpoint as approved; and what exactly blocks a release.

What exists today: `docs/policy/data.md` owns the rules but no machinery;
`docs/evaluation/` owns the qualification instrument; `docs/simulation/` owns
scene generation; `docs/todo/README.md` indexes ledgers for general
architecture, infrastructure, hardware, simulation, scene, policy, runtime, job
records, and policy qualification, and none for data or ML. The build order has
steps for probes and the two policy roles but no step for a dataset pipeline, a
model registry, or an inference service. Policy ADR 03 says a second predictor
needs an ADR, but nothing says who approves a first one.

What is missing: a named owner per stage, a separation between the party that
produces a dataset and the party that certifies it, and a release gate that is
defined before a candidate exists. Today the epic that trains a model can also
declare its data adequate and run its own qualification suite; the "instrument
must not be owned by the thing it measures" principle is applied to evaluation
but not to data or models.

Consequence: every gap below has no home. `docs/policy/data.md` routes repairs to
"scene generation, rendering, asset preparation, policy-observation capture,
record-reader separation, episode capture, scene-set reservation, or the export
that produced the labels" — a list of producers, not a platform with a backlog,
a budget, or an approver. A checkpoint can be promoted by whoever ran the
experiment.

Where it should live: a new top-level epic (for example `docs/data/`) with
per-stage features, plus one entry in the canonical reference table in
`docs/README.md` and one ledger in `docs/todo/README.md`. Creating a top-level
epic changes the documented system structure, so it needs the owner's decision.

Recommendation: define four roles explicitly — data steward (source and dataset
quality), split custodian (reservations, the one-run rule, fresh-suite budget),
model owner (checkpoint and origin), release approver (the signature that lets a
candidate run a qualification suite). Encode the approver in the qualification
candidate freeze: a candidate whose approval record is absent is refused before
the run, not after. State in the build order that no training, registry, or
inference work is P2-hidden: it is the critical path to the P2 bar.

---

### DATA-2 · No data-protection architecture for home imagery and model egress

Severity: critical

What the architecture must decide: the lawful basis for capturing a private
property; how bystanders, faces, and licence plates are handled; what imagery
may leave the robot and to whom; provider retention and training-use terms;
cross-border transfer; retention, deletion, and subject access; and how a
deletion request interacts with evidence that "a product decision cites is read
forever".

What exists today: one sentence — "Nothing comes from a physical job site; a
field capture is product work with its own privacy decision"
(`docs/policy/data.md`) — and one product requirement, `LOG-004`, which says the
robot captures before/after images "where privacy policy allows". No privacy
policy exists. No document classifies stored results by sensitivity, and
`docs/evaluation/features/job-records/storage.md` defers "production retention
periods, encryption, filesystem principals, and remote storage" to P2. The
glossary already names Bedrock, OpenRouter, OpenAI, Anthropic, Qwen, and local
weights servers as expected model providers, so camera frames are intended to
cross an organisational boundary.

What is missing: a data classification (home imagery and bystander images are
personal data even when no face is in frame); a redaction and minimisation rule
for what a prediction request may carry; provider terms that forbid training on
submitted media and cap retention; a region-pinning rule for cross-border
transfer; a retention schedule that distinguishes raw media from derived
evidence; and an answer to the conflict between "a failed qualification run is
kept forever" and "a property owner asks for deletion".

Consequence: the required fast role is budgeted around a 400–700 ms cloud call,
so the product cannot legally leave P2 without a per-request egress contract. The
first field trial is blocked, and a data-adequacy audit cannot mark a field
source as accepted. A deletion request either destroys a published result or is
refused, and both outcomes are currently undocumented.

Where it should live: a product requirement set under the data epic, a
`privacy.md` architecture document beside `docs/policy/data.md`, and an egress
section on the prediction request in `docs/policy/architecture.md`. The
retention conflict belongs in `docs/evaluation/features/job-records/storage.md`.

Recommendation: define a per-request egress contract (which input slots may
carry imagery, at what resolution, with what redaction, to which allowlisted
provider and region), and make it a field of the prediction request so it is
auditable per invocation. Separate "evidence" (derived labels, digests, job
records, non-identifying renders) from "raw media", and specify what a verified
deletion removes: raw frames and any derived artifact that can be inverted to
them, while the report keeps its digest and arithmetic. Treat provider terms as
a licence gate on the same footing as weight licensing: a provider without a
no-training, bounded-retention term cannot answer a counted attempt.

---

### DATA-3 · Field capture is an undefined producer

Severity: high

What the architecture must decide: what a field capture records, at what rate
and resolution, under what consent, how it is uploaded and stored, how
demonstration or teleoperation data is labelled, and under what admission rule
it enters development data. Also whether field data may ever enter a
qualification suite.

What exists today: `docs/policy/data.md` says all training data is generated and
that a field capture is separate product work. `docs/development-plan.md` places
a supervised mobile prototype and an autonomous field trial at steps 21–22,
after the P2 simulation bar. `LOG-004` anticipates end-of-job images.

What is missing: a capture specification and its mapping onto the
`PolicyObservation` channels; a consent handshake with the property owner and a
bystander-notice rule; an upload path and an at-rest location; teleoperation and
demonstration data as a distinct modality with its own label semantics; and an
admission criterion (what makes a field episode usable, what makes it excluded).
There is also no statement of the domain-shift risk: the PRD claims nothing
about physical operation, so field data must not silently change what a
simulated rate means.

Consequence: the first field trial produces data no pipeline can consume, or it
produces data that is quietly mixed into development and invalidates the
"simulation-only" scope of every published result. Without an admission rule,
field data is either unused (wasted trial) or admitted on the judgment of
whoever is closest to it.

Where it should live: a field-capture feature under the data epic, with its
storage in the same four-root scheme as simulation records, plus one line in the
PRD's out-of-scope statement.

Recommendation: define field capture as a producer with the same three-reader
separation, so field media lives in the policy/training/evaluator roots rather
than in an ad-hoc directory. Preregister admission: a field episode is usable
for training only if it carries calibration, the observation schema revision,
and a consent record, and it is never eligible for a qualification suite. State
explicitly that field data changes the operating-domain claim only through a
PRD and development-plan change.

---

### DATA-4 · No dataset artifact, so "dataset revision" cannot exist

Severity: critical

What the architecture must decide: what a dataset is, as a stored object — its
digest, its selection predicate, its sample and label members, its split
membership, its ordering and sharding, and its lineage to manifests and source
revisions.

What exists today: `docs/policy/data.md` says a fine-tuning run reads policy
observations and actions "from the development reservation" and records "the
fine-tuning dataset revision". `ExperimentProvenance` in
`src/robot_cleaner/evaluation/evidence/policy_evidence.py` has `data_revision`
as an **optional** string. There is a content-addressed per-record store and a
`TrainingTruthStore`, but no materialised dataset, no dataset digest, and no
registry.

What is missing: a `DatasetRecord` type and store; a materialisation step that
turns a reservation plus a filter plus a label schema into an immutable sample
set; the rule that training may read only a materialised dataset and never the
reservation directly; and the inverse index from a repaired source to every
dataset and checkpoint it invalidates. `docs/policy/data.md` requires exactly
that invalidation ("invalidate the dependent checkpoints, results, and
measurements") but nothing records the dependency.

Consequence: "dataset revision" is a free-text string. Two runs that name the
same revision can have read different samples, and a run cannot be reproduced
from its record. Leakage and adequacy checks cannot be bound to what was
actually trained on, and a source repair cannot enumerate what it broke.

Where it should live: a dataset feature under the data epic; the type is
published in `docs/general-architecture/data-models.md`; the rule belongs in
`docs/policy/data.md`'s splits section.

Recommendation: make the dataset a first-class immutable artifact
(`dataset_id`, `revision`, `split`, `selection_predicate_digest`,
`source_revisions`, `sample_digests` in canonical order, `label_schema_revision`,
`transform_revision`, `parent_dataset`, `digest`). Require `data_revision` for
every `MODEL` result and make the evidence validator refuse a model record
without it. Build the invalidation index at materialisation time so a scene,
renderer, calibration, or label-schema repair returns the exact dataset and
checkpoint list.

---

### DATA-5 · No labelling or annotation pipeline, and no inter-rater agreement

Severity: high

What the architecture must decide: the label schema per capability, who labels,
with what tooling, how labels are quality-assured, how disagreements are
adjudicated, how agreement is measured and reported, and how a label-schema
change propagates.

What exists today: synthetic labels are derived from created geometry — the
scene writes the semantic render and the training pair. The audit checks "label
correctness, ambiguity, missingness, visibility, and negative examples", and the
`DataCapability` enum includes `SEMANTIC_LABELS` and `VISIBILITY_MISSINGNESS`.
The real-model probes record "the dataset, labels, split, and preprocessing
revisions". No annotator, tool, gold set, or agreement statistic appears
anywhere, and the human-expert recording in the build order is not treated as a
labelled dataset.

What is missing: an annotation tool contract and stored label record (annotator,
tool revision, timestamp, confidence, adjudication); a QA sampling rate and a
gold set; an agreement statistic appropriate to each label type (region IoU
agreement, kappa for classes, tolerance for continuous pose); a rule for
ambiguous labels (the audit names ambiguity as a failure, yet ambiguity is a
legitimate label state that must be representable); and a schema-revision
migration rule.

Consequence: every capability beyond synthetic truth — 2D perception on field
images, 3D placement on partial depth, terrain class, pane completion, human
baseline outcomes — has no way to obtain a defensible label. Model failures will
be attributed to the model when the label was the defect, which is exactly the
failure mode `docs/policy/data.md` says the audit must catch.

Where it should live: a labelling feature under the data epic, with the label
schema owned by the capability that consumes it; the agreement report belongs in
the experiment record.

Recommendation: keep synthetic truth as the only P0 label source and say so.
For anything else, define a `LabelRecord` with `label_schema_revision`,
`annotator_id`, `tool_revision`, `value`, `ambiguity`, and `adjudication`, plus a
preregistered agreement threshold per capability. Report agreement beside the
capability result, not in a separate appendix; a capability whose labels fall
below the threshold is not a capability result.

---

### DATA-6 · Split governance has no near-duplicate metric, no exhaustion budget, and no revision policy

Severity: high

What the architecture must decide: how near-duplicate is measured and at what
threshold; what happens when two independently reserved manifests turn out to be
near-duplicates after generation; whether a manifest may be replaced before any
result exists; how many fresh qualification suites exist; and what a seed means
when the generator revision changes.

What exists today: four disjoint reservations, exact structural-signature
equality refused, "a manifest is never moved between them after a result
exists". `ENV-012` fixes exactly 1,000 valid scenes from 1,000 seeds "without
replacement, retry, or post-result filtering". Each failed candidate consumes a
fresh 100-manifest suite, and a suite is never reused. `docs/policy/data.md`
says "one seed maps to one scene" and also that a repair regenerates what a
source produced.

What is missing: a near-duplicate distance function and threshold (the docs
declare near-duplicates to be leakage but only implement exact signature
equality); a preregistered replacement rule for a duplicate found before any
result; a reservation budget showing how many suites remain and what happens
when the seed pool is exhausted; and a policy for generator or asset revision
changes, which make one seed produce a different scene and therefore break both
"one seed maps to one scene" and the meaning of an already-frozen reservation.

Consequence: the one-run rule and the 1,000-scene cap are on a collision course —
a handful of failed candidates exhausts the supply of fresh suites, and the only
documented remedies are "repair and use a fresh suite". Conversely, a loose
near-duplicate check lets one scene carried many times inflate a rate, which is
the failure the split rule exists to prevent. A generator repair silently
re-identifies a reserved seed, so a stored result and a future run refer to
different scenes under the same key.

Where it should live: `docs/policy/data.md` (splits and revisions),
`docs/evaluation/features/policy-qualification/data-models.md` (reservation and
suite), and `docs/evaluation/features/policy-qualification/ADR.md` for the
replacement and exhaustion decisions.

Recommendation: define the structural signature as a vector and a versioned
distance predicate with an explicit threshold, and refuse a reservation whose
pairwise distance is below it. Permit a preregistered replacement of a duplicate
before any result, recorded as a new plan revision — and say so in the one-run
rule so it is not mistaken for post-result filtering. Publish a suite budget
(count of remaining fresh suites at the current generator revision) as a
first-class constraint on how many candidates the programme can afford. Key
reservations on artifact digest plus generator/asset revision, not seed alone,
and refuse cross-revision comparison of rates.

---

### DATA-7 · "Data adequacy" is a declaration check, not a measured gate

Severity: high

What the architecture must decide: the quantitative meaning of adequate — how
many samples per operating cell, what label error is tolerable, what duplicate
rate is allowed, what effect the consumer must be able to detect — and who signs
a pass for a specific dataset.

What exists today: `docs/policy/data.md` lists the checks and ten failure codes
and correctly insists that "a field a producer can set to the passing value is
not a measurement". The implementation in
`src/robot_cleaner/evaluation/data/data_adequacy.py` consumes a hand-authored
`DataSourceCatalog`: each `DataSourceManifest` carries `unit_ids`,
`stratum_unit_ids`, and the booleans `view_isolation_verified`,
`repeatable_generation`, and `outcomes_sealed`. `STATISTICAL_POWER_INADEQUATE`
is emitted only when `distinct_unit_count < minimum_distinct_units`, where the
minimum is a per-consumer constant. The current audit fails on an empty sample
set and no dataset exists to audit.

What is missing: a derivation of every minimum from the claim it supports (the
effect size, the comparison, the acceptable error); versioned per-consumer
requirement sets with their thresholds; an audit input that is the actual
`DatasetRecord` digest rather than a catalogue of declarations; a signature
authority; and a partial-adequacy rule that says which capabilities may proceed
while one cell is missing.

Consequence: adequacy is currently satisfiable by editing a catalogue — the exact
failure the policy document warns against. The P1 step "the data audit and the
rate" cannot close because no threshold tells anyone when the audit would pass.
The `STATISTICAL_POWER_INADEQUATE` code gives false assurance: no power
calculation exists anywhere in the tree.

Where it should live: `docs/policy/data.md` (the audit and its failure codes),
with the threshold registry beside the consumer that owns the claim
(`docs/policy/perception.md` rows, the probe programme, the qualification
feature).

Recommendation: make adequacy a function of the claim: required cells, minimum
N per cell derived from the effect the claim must detect, maximum label error,
maximum duplicate rate, and the required splits and views. Bind the audit to a
dataset digest and refuse an audit whose input is a catalogue of assertions.
Require two signatures (data steward for supply, model owner for use) and record
both on the audit report. Keep the structured failure codes, but make each one
name the measured quantity, the threshold, and the observed value.

---

### DATA-8 · No training infrastructure, run tracking, or spend control

Severity: high

What the architecture must decide: where training runs, on what hardware and
budget, how a run is configured and recorded, how seeds and nondeterminism are
handled, where checkpoints are written, and how much a training campaign may
cost.

What exists today: `docs/infrastructure/compute.md` says a heavy job runs on "a
machine sized for the job", chosen by a person, with "no wrapper to dispatch it
and no transport for what a run produces", writing under a Git-ignored
`artifacts/`. Experiment records require the machine, the invocation, and the
revisions. The evidence record's `ExperimentProvenance` carries software,
scenario, parameter, policy, data, and seed, but no training configuration.
`.env` holds one credential — the asset store — and the document states the
asset store "is the only thing that needs a credential", which is already
contradicted by the model-provider list in the glossary.

What is missing: a training runner and a `TrainingRun` record distinct from an
experiment record; a hyperparameter/configuration schema with a digest; a
checkpoint output store; a hardware and time budget; provider credentials, rate
limits, and spend caps in a managed place; and a determinism policy for training
seeds (the repo has one for simulation seeds only).

Consequence: the first fine-tuning run cannot be reproduced, and its result
cannot be compared with a later one. GPU spend and provider spend are invisible
until the invoice. A run that "works on the machine that happened to be free"
becomes the only run anyone can cite.

Where it should live: a training feature under the data epic; the compute
document gains a training section; the credentials section of
`docs/infrastructure/compute.md` must be corrected to cover model providers.

Recommendation: define `TrainingRun` (dataset digest, config digest, base
weights, code revision, hardware class, seed, checkpoint digest, metrics,
elapsed time, cost) and require it for any `MODEL` result. Write checkpoints to
an immutable content-addressed store, never to a run directory a person can
overwrite. Add a per-provider budget and a credential contract; a run that
cannot state its cost is not a promotable run.

---

### DATA-9 · No model registry, no hosted-model pinning, no origin retirement

Severity: critical

What the architecture must decide: the immutable identity of a model (weights
bytes, tokenizer, preprocessing, inference runtime), how a hosted model is
pinned when the provider does not expose weights, what evidence is required
before a checkpoint may run a qualification suite, how rollback works, when a
prediction origin is retired, and whether the weight licence permits the product.

What exists today: `ProviderKind` with `MODEL`, `ORACLE`, `DETERMINISTIC`,
`REPLAY`, `STUB`, `HYBRID`; `ModelProviderIdentity` requires `weights_digest`,
`license_id`, `inference_configuration_digest`, and an optional `prompt_revision`;
the glossary defines a model provider as owning "the deployed checkpoint
identifier". The qualification candidate is frozen by a checkpoint digest. The
paired comparison requires both origins to answer the same request digest.

What is missing: a registry and artifact store; a way to obtain a `weights_digest`
for a hosted API — which is impossible today, since the provider can change
weights behind a name and the client never sees them; promotion gates (capability
pass, adequacy pass, a qualification result, an approval record); rollback by
digest; a retirement rule for origins (when an `ORACLE` or `STUB` may no longer
answer a required capability, how long coexistence is allowed, how results
produced under a retired origin are read, and whether a retired checkpoint's
results stay comparable); and a licence check with teeth (non-commercial or
no-redistribution weights cannot be shipped, however good the rate).

Consequence: "frozen candidate" is a fiction when the weights live behind an
API — a re-run months later can silently measure different weights, and the
`weights_digest` field either fails validation or is filled with a hash of
nothing. A retired oracle-backed supporting row keeps a stale pipeline alive,
and a licence defect can surface after the P2 bar is met.

Where it should live: a model-registry feature under the data epic; a policy ADR
for origin lifecycle; the candidate-freeze step in
`docs/evaluation/architecture.md`; the licence rule beside the asset licence
rules in `docs/infrastructure/assets.md`.

Recommendation: define `ModelRecord` (weights digest or a provider-pinned
snapshot identifier with a verified version lock, tokenizer, runtime,
preprocessing, base model, dataset digest, training run, licence and
redistribution terms, capability evidence, approval). The runtime and the
qualification runner load only from the registry. For hosted models, require an
immutable snapshot/version, record the provider's model card revision, and run a
re-pin audit that fails when the provider's reported version changes. Promote by
evidence, roll back by digest. Add an explicit origin-retirement entry with a
date and a rule for reading legacy results; make the share of counted attempts
whose required capability was answered by a non-`MODEL` origin a published
number of zero, not an unstated assumption.

---

### DATA-10 · Inference architecture has no placement decision and no connectivity contract

Severity: critical

What the architecture must decide: which capabilities run on the robot, in the
cloud, or both; the latency and throughput budget per capability; the bandwidth
budget; what happens on connectivity loss; how the runtime and weights are
packaged, updated, and rolled back on the robot; and how a new checkpoint is
exposed without spending a qualification suite.

What exists today: the policy runs asynchronously, the fast role is described
around a 400–700 ms cloud call inside a one-second chunk, and the envelope is an
owner estimate to be replaced by measurement. `docs/hardware/architecture.md`
assumes Raspberry-Pi-class on-device compute and says "heavy inference is not
assumed on it for a first version". Failure behaviour says a provider that stops
answering leaves no motion. The qualification suite has no connectivity or
network-degradation stratum.

What is missing: a placement matrix per capability with a measured latency,
memory, power, and bandwidth figure; a stated consequence of cloud dependence
(the completion rate becomes a function of the network, so network condition
belongs in the quota set or in the operating-domain statement); a fallback
ladder below "no motion" (bounded hold, fixed-rule drive, return-to-safe-pose);
an on-robot image carrying the runtime version and checkpoint digest with an OTA
rollback; and a shadow mode that runs a candidate on recorded or live inputs
without authority, since live A/B is explicitly excluded from the comparison
design.

Consequence: the required fast role may be unshippable on the assumed hardware,
and the first real deployment discovers it after the P2 measurement. A robot in
the field can run an unpinned model with no rollback path. Because the only way
to compare checkpoints is a fresh qualification suite, the programme can afford
very few comparisons, so the promotion loop stalls.

Where it should live: an inference architecture document under
`docs/infrastructure/` with the decision recorded in `docs/policy/ADR.md` and
`docs/runtime/ADR.md`; the connectivity consequence belongs in
`docs/prd.md`'s operating-domain statement.

Recommendation: publish a placement matrix (capability → robot edge / cloud /
either, with the measured budget and the failure behaviour), and make the
placement a recorded revision on the prediction invocation. Add a connectivity
condition to the qualification suite or state that the rate is measured under an
assumed link and report the assumption beside it. Define the fallback ladder and
which rung counts as autonomy. Introduce shadow mode as the cheap comparison
instrument, with its own adequacy gate, so promotion does not depend on
exhausting fresh suites.

---

### DATA-11 · No production monitoring, drift detection, or data flywheel

Severity: high

What the architecture must decide: what is logged per deployed decision, which
drift and degeneration signals are monitored, what thresholds raise an alarm,
how a field incident becomes a labelled sample and then a dataset revision, and
how a failure cluster invalidates a result.

What exists today: simulated attempts produce job records, episode traces, and
experiment result records; the evaluation epic attributes failures to their
earliest owner and turns failed suites into regression data. Nothing describes a
deployed model: no production observation schema, no drift metric, no
degeneration alarm, no incident record, and no path from a field failure back
into a dataset.

What is missing: a production decision log (input digest, capability, origin,
output, confidence, latency, authorization result, refusal reason) that reuses
the experiment result record; input-distribution and outcome-rate monitors per
capability; alarm thresholds; an incident record that routes to a data repair;
and the rule that field incident data may enter development data only, never a
qualification suite.

Consequence: a deployed model degrades silently and the first signal is a
customer complaint. The reliability loop that exists for simulation has no
counterpart in the field, so the data flywheel the product depends on never
starts. Conversely, if incidents are fed back without a rule, they become a
quiet channel for tuning against the qualification population.

Where it should live: a monitoring feature under the data epic, consuming the
evaluation epic's record shapes; the regression rule belongs in
`docs/evaluation/architecture.md`.

Recommendation: define the production record once, as a superset of the
experiment result record with deployment identity added, so simulation and field
share one schema. Preregister drift signals (scene mix, illumination, refusal
rate, intervention rate, pane-completion rate, latency p95) with thresholds and
an owner. Define an incident-to-dataset path with the split boundary enforced:
incident data seeds a development dataset revision and a regression suite, and
the next claim is measured on a fresh qualification suite as already required.

---

### DATA-12 · The qualification design cannot support the bar it publishes

Severity: critical

What the architecture must decide: the estimator and interval method; whether the
bar is an observed rate or a lower confidence bound; the required sample size per
cell; how overlapping quotas and multiple comparisons are handled; whether a
stochastic policy is replicated; and what the sampling unit is.

What exists today: at least 100 completion-eligible manifests and at least 20
eligible attempts in each of sixteen mandatory job-condition quotas; the bar is
"at least 90% overall and in every mandatory job condition quota"; the report
publishes a 95% interval; the method for that interval is an open question in
`docs/evaluation/features/policy-qualification/ADR.md`; exactly one attempt per
manifest and candidate; no power calculation; `STATISTICAL_POWER_INADEQUATE`
exists as a code name but not as a computation.

What is missing: the interval method and the decision rule; a power calculation
that derives 100 and 20 from the bar; multiplicity control across sixteen
correlated quota tests; a variance component for the policy's own stochasticity;
and a statement of what population the rate describes.

Consequence, with the arithmetic: 18 successes in 20 attempts is an observed
90%, and a 95% Wilson interval around it is roughly 0.70–0.97 — the quota passes
the bar while the plausible true rate is 70%. At the suite level, 90/100 has an
interval of roughly 0.83–0.95, so a published "90%" is compatible with 83%.
Sixteen 95% quota checks give a family-wise error near 56% even under
independence, and the quotas are not independent: one job may satisfy several, so the
quota rates share attempts and their intervals cannot be read separately. One
attempt per manifest also confounds scene difficulty with policy variance, so no
interval can say how much of the spread is the policy.

Where it should live: a statistics document beside
`docs/evaluation/features/policy-qualification/requirements.md`, with the
decision rule in its ADR and the report fields in `data-models.md`. The sample
sizes are product requirements (`AUT-009`, `ENV-011`), so changing them needs the
owner.

Recommendation: preregister a decision rule that answers "what would refute the
claim", for example a one-sided 95% lower bound ≥ 0.90 overall and per quota,
computed with a model that accounts for correlated quotas (hierarchical or
cluster-robust over manifests) and with a stated multiplicity policy. Derive the
sample size from that rule: a 90% floor with zero failures needs roughly 30–35
attempts per cell, not 20, and a per-quota floor may dominate the suite size.
Add replication on a subset, or a policy-seed stratum, to estimate within-scene
variance without counting replicates as extra success rate — the tradeoff is
fewer distinct scenes for the same budget, which must be an explicit decision.
Define the sampling unit (manifest), the target population, and the treatment of
`UNSUPPORTED` and `DEFERRED` in the denominator.

---

### DATA-13 · The human-expert baseline has no methodology

Severity: high

What the architecture must decide: who the expert is, what protocol they follow,
how many jobs and on which manifests, whether they are blinded to the policy,
what budgets they get, how success is judged, how many raters are needed, how
agreement is measured, and where the recording is stored.

What exists today: step 11 of the build order compares "the rule-based reference
on one side, a recorded human expert on the other"; `docs/development-plan.md`
says the owner's drive sessions "are kept, because the same recording is the
human-expert baseline of step 11"; the glossary says the job-level comparison is
"a recorded human expert". No protocol, sample size, rater count, or agreement
statistic exists.

What is missing: a sampling plan and a preregistered protocol (same job
specification, same time/water budget, same success definition, teleoperation or
manual scope); a second rater on a subset with an agreement statistic; blinding
so the expert does not see the policy's result; a decision on whether the
baseline is descriptive or a gate; and the storage reader — a human
demonstration is both evaluator evidence and, potentially, training data, which
the three-reader rule forbids in one place.

Consequence: the P0 and P2 comparisons rest on one person's unrepeated sessions
on scenes chosen for acceptance rather than sampled for comparison. That is not
a baseline, and calling it one invites a claim the evidence cannot carry. If the
recordings land in the training root they also leak into training.

Where it should live: a human-baseline feature under `docs/evaluation/` with its
own reservation and storage entry; the protocol belongs in its `requirements.md`.

Recommendation: treat the human baseline as an instrument: a preregistered
subset of the EASY suite (or a parallel human-evaluated set), at least two
experts on a subset, a stated agreement statistic, an evaluator-root-only store,
and a claim written as descriptive ("a recorded expert completed N of M under
this protocol") rather than as a causal bound. If the same sessions are also
training data, the protocol must say so and the split must say which episodes
were used for which purpose.

---

### DATA-14 · No data operations: capacity, cost, backup, or archival

Severity: medium

What the architecture must decide: how much storage a suite and a training
campaign consume, what it costs, what is backed up and how it is restored, what
is archived for a cited result, how integrity is re-verified over years, and what
happens when a store that a published report cites is lost.

What exists today: four content-addressed roots with an immutability rule and a
root digest; per-run output directories; "a result that a product decision cites
is read forever"; production retention, encryption, and remote storage deferred
to P2; assets have a durability and deletion rule, but results do not.

What is missing: a capacity and cost model for multi-camera episode frames
across suites, renders, and training runs; a backup and restore procedure with a
test; off-machine replication; an archival tier with a digest manifest for cited
results; a re-verification schedule; and a deletion rule for superseded
artifacts that does not touch cited evidence.

Consequence: the reproducibility claim is only as durable as one filesystem on
one workstation. A cited report becomes unverifiable after a disk failure, and
the storage cost of the next suite is discovered rather than planned.

Where it should live: `docs/infrastructure/` (a data-operations document) with
the retention table in `docs/evaluation/features/job-records/storage.md` and
`docs/evaluation/features/policy-qualification/storage.md`.

Recommendation: define three tiers (hot working set, warm regression, cold
archival with a digest manifest), publish the measured storage cost of one
qualification suite as a planning figure, and add a restore drill to the CI or
release checklist. Write the retention table per stored result with an explicit
"cited forever" tier and an archival format; keep the deletion rule subordinate
to the citation rule.

---

## Cross-cutting observation

These gaps are not independent. DATA-1 (no owner) is why DATA-4, DATA-6, DATA-8,
and DATA-9 have no artifact to point at; DATA-4 (no dataset) is why DATA-7
(adequacy) cannot measure and DATA-11 (flywheel) cannot close; DATA-9 (no
registry) and DATA-10 (no placement) are why the model lifecycle stops at "a
checkpoint digest in a frozen candidate"; and DATA-12 is why the published
number cannot yet be read as a claim.

The cheapest sequencing is: owner and release authority first, then the dataset
artifact and the statistics decision rule — those three unblock almost
everything else, and none of them requires a GPU.
