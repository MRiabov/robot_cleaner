# Evaluation epic audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 7 mechanical findings and 8 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Evaluation area audit (EVAL)

Scope: `docs/evaluation/` (README, ADR, architecture, experiments, both feature
sets) cross-checked against `src/robot_cleaner/evaluation/`,
`tests/{general,qualification}/`, `scripts/qualification/`, `config/`,
`docs/prd.md`, `docs/development-plan.md`, and the glossary.

Read at 2026-10-31 ~17:58. The worktree has uncommitted edits by another
session (the "evaluation harness" to "policy qualification runner" rename in
`docs/evaluation/architecture.md`, `docs/glossary.md`,
`docs/simulation/simulation-loop/README.md`, `docs/simulation/todo.md`);
all quotes and line numbers below are from the current files including those
edits.

---

### EVAL-1 · The checked-in per-scene result is gone and its test fails

Class: OPEN
Where: `docs/evaluation/features/policy-qualification/storage.md:20`
(also `file-trees.md:47`, `testing.md:47`)

Claim:

```text
| checked-in corpus result | the capability manifest and result under `config/procedural-environments/`, checked by `tests/qualification/environment/test_environment_checked_in_evidence.py` |
```

Problem: the result half of the claim is false. `config/procedural-environments/`
holds `m8-capability-manifest-v1.json` but no qualification result. The named
test reads `docs/evaluations/milestone-8/qh-1-qualification-result.json`; that
file was deleted by `d20759cc` ("delete the journals") and no copy remains.
The test fails with `FileNotFoundError`, and no CI job runs
`tests/qualification` (`ci.yml` runs only `tests/general` and
`tests/environment_generation`), so the break is invisible. `storage.md:20` and
`file-trees.md:47` put the result under `config/`; the test puts it under
`docs/evaluations/`; the file is in neither. The 734-byte result is recoverable
from `d20759cc^`.

Evidence: `uv run --locked pytest
tests/qualification/environment/test_environment_checked_in_evidence.py` → 1
failed, `FileNotFoundError`; `find . -name qh-1-qualification-result.json` →
nothing; `git show d20759cc^:docs/evaluations/milestone-8/qh-1-qualification-result.json`
→ the record; `ci.yml:87-88` matrix.

Fix options:
1. **Recommended:** restore the record at
   `config/procedural-environments/qh-1-qualification-result.json` (the path
   `storage.md` and `file-trees.md` already name), point the test at it, and
   list it under `## Generated`; run the test.
2. Delete the storage claim, mark the integration test Planned, and accept that
   `ENV-008` has no checked-in per-scene regression proof.

Confidence: high

---

### EVAL-2 · The reproducibility requirement names a rebuild CLI no code path or ledger row supports

Class: OPEN
Where: `docs/evaluation/features/policy-qualification/requirements.md:24`
(also `testing.md:51`)

Claim:

```text
A reader CLI invocation performs the rebuild; the report data model does not recompute its own arithmetic, and a stored result that no longer rebuilds fails the regression test.
```

Problem: no rebuild CLI exists. The only CLI in this area is
`robot-cleaner evaluate-procedural-environments`
(`orchestration/cli/main.py:489`), which evaluates the M8 corpus into an
`M8EvaluationReport`; it cannot rebuild a `QualificationResult`. No production
code calls `qualify_scene` — the only callers are the two tests. The test calls
the function directly, not a CLI. The second clause is also false:
`QualificationResult.validate_summary` recomputes the counts in the model
(`evidence/procedural_qualification.py:228-242`). The recomputation is tracked
as `VER-4` in the policy-qualification todo; the missing CLI is tracked in no
ledger row.

Evidence: `rg -n "qualify_scene|QualificationResult\(" src scripts tests`; CLI
`main.py:489-508`; `procedural_qualification.py:228-242`; `todo.md:10`.

Fix options:
1. **Recommended:** implement the independent invocation
   (`robot-cleaner rebuild-qualification-result` over the stored inputs), add a
   ledger row for it, and make `testing.md` name it.
2. Change the requirement and test to name `qualify_scene` as the independent
   rebuild, and add a ledger row for the CLI if it is still wanted later.

Confidence: high

---

### EVAL-3 · Development context claims the counted accounting is proven

Class: BUG
Where: `docs/development-context.md:21` and `:58-59`

Claim:

```text
| Evaluation | Built as contracts: job record, episode trace, the three readers, policy qualification and challenge sets, counted job attempts |
```

```text
- The policy qualification accounting keeps one outcome per counted job attempt,
  and a failed or missing attempt cannot be dropped.
```

Problem: no `CountedJobAttempt`, `JobConditionQuota`, or `QualificationReport`
exists in `src/` or `tests/` (`rg` returns nothing). The feature's own
`file-trees.md:19` marks them Planned, and `todo.md:7` says the counted job
attempts have no producer at all (`RT-4`). The status row and the "What is
proven" bullet therefore claim delivered and proven behavior that the same epic
says is not built. This is the bookkeeping side of the missing-result writer:
the ledger holds the gap, while development-context says it is closed.

Evidence: `rg -n "CountedJobAttempt|JobConditionQuota|QualificationReport" src
tests`; `file-trees.md:15-20`; `todo.md:7`; `tests/general/evaluation` and
`tests/qualification` contain no counted-attempt test.

Fix (two edits):
1. Old →
   new:
   ```text
   | Evaluation | Built as contracts: job record, episode trace, the three readers, and the manifest population catalog. The counted job attempt and the policy qualification report are not built |
   ```
2. Delete the proven bullet:
   ```text
   - The policy qualification accounting keeps one outcome per counted job attempt,
     and a failed or missing attempt cannot be dropped.
   ```

Confidence: high

---

### EVAL-4 · The report cannot publish the P0 partial-credit measure or ENV-007 inputs

Class: OPEN
Where: `docs/evaluation/features/policy-qualification/data-models.md:60-71`

Claim:

```text
| `observed_rate`, `interval_low`, `interval_high` | the job completion rate and its 95% interval, as ratios |
```

Problem: the P0 tier is not only a completion rate. `prd.md:313-315` accepts P0
at `30 %` of `EASY` jobs **or** at least `80 %` of required panes in `70 %` of
them, and `prd.md:310-311` says the partial-credit pane-coverage measure is
reported beside the rate. `ENV-007` (`prd.md:279`) requires unfinished panes,
protected-property contact, terrain adaptability, autonomous travel share,
water exhaustion, action latency, and simulated job time. `QualificationReport`
has no field for any of these, and `JobEvaluation` has only outcome, job id,
terminal event, and reason codes, so no stored record carries them either. A
reader cannot report the P0 alternative or verify `ENV-007` from the published
result.

Evidence: `prd.md:279`, `:310-320`; report table above; `JobEvaluation`
(`policy_evidence.py:454-462`).

Fix options:
1. **Recommended:** add measured fields to `QualificationReport` (for example
   `pane_coverage_rate`, `jobs_at_pane_coverage_target`,
   `unfinished_panes`, `water_exhausted_attempts`, `action_latency_ms`,
   `simulated_job_time_s`, `autonomous_travel_share`), add a requirement row,
   and add an integration test over stored attempts.
2. Keep the report to the completion rate and state explicitly that the P0
   alternative and the `ENV-007` inputs are rebuilt from `attempt_records` by a
   named reader; name that reader in `requirements.md` and `testing.md`.

Recommendation: option 1; the P0 alternative is part of the product measure, not
a reporting convenience.

Confidence: high

---

### EVAL-5 · Four documents name three different writers of the job record and trace

Class: OPEN
Where: `docs/evaluation/architecture.md:37-39` (also `storage.md:7-8`,
`glossary.md:656-657`, `simulation-loop/README.md:11-14`)

Claim:

```text
The job record is written by the evaluator. The simulation handoff already
writes the episode trace this way, and
job records ADR 02 (`features/job-records/ADR.md`) owns the decision.
```

Problem: the writer changes with the document. Architecture says the job record
is written by the evaluator and the trace by the simulation handoff.
`job-records/storage.md:7-8` says the job record writer is "the attempt's
evaluator" and the trace writer is "the runtime path ... through the trace
store". The glossary says the simulation loop "then writes the episode trace and
the job record" (`glossary.md:656-657`), and the loop README says the loop
"produces" both (`simulation-loop/README.md:11-14`). Architecture step 3 also
says the policy qualification runner "records the returned episode trace and job
record" (`architecture.md:91-95`). The storage pairing rule needs one named
writer per stored result, and the ownership argument (the measured side must not
write its own accounting row) depends on which actor that is.

Evidence: the four quotes; `job-records/ADR.md:28-29` (simulation handoff writes
the trace); `job-records/storage.md:7-8`.

Fix options: settle one actor per record and repeat it everywhere.
**Recommended:** the simulation loop produces the trace entries and the attempt
outcome; the simulation handoff writes the trace to the trace store; the policy
qualification runner (the evaluator) writes the job record from the returned
outcome and trace reference. Then update `storage.md`, architecture step 3,
`glossary.md:656-657`, and `simulation-loop/README.md:11-14` in one change.

Confidence: high

---

### EVAL-6 · The job record's counting fields are contradictory and `attempt_id` is untracked

Class: OPEN
Where: `docs/evaluation/features/job-records/data-models.md:16` and `:20`

Claim:

```text
| `attempt_id`, `job_id` | the attempt and the job it executed; the job id is absent when no job was evaluated |
```

```text
| `counted` | whether the attempt joins the counted job attempts, fixed from the job specification before the run |
```

Problem: `JobEvaluation` (`policy_evidence.py:454-462`) has `outcome`,
`job_id`, `terminal_event`, and `reason_codes`; it has neither `attempt_id` nor
`counted`. The file-trees Planned note (`file-trees.md:20`) and the todo
(`todo.md:7`) track only `counted`; `attempt_id` is tracked nowhere. The
concurrent glossary audit (`plans/oct-31/review/glossary.md`, GLOS-4) recommends
deleting `counted` because the invariant "No stored result decides eligibility"
reserves eligibility to the counted job attempt, while this feature's
`requirements.md:15` and `todo.md:7` require the job record to carry it. The
owner has two incompatible instructions and no ledger row for the attempt key.

Evidence: `rg -n "attempt_id|counted" src tests`; `policy_evidence.py:454-462`;
`file-trees.md:20`; `todo.md:7`; `requirements.md:15`;
`plans/oct-31/review/glossary.md` GLOS-4.

Fix options:
1. **Recommended:** keep the flag on the job record as a snapshot of the pre-run
   job-specification decision, add `attempt_id` and `counted` together, add
   `test_job_record_counted.py` for both, and change the todo item to "the
   attempt id and counted flag"; state that the counted attempt remains the only
   definition of eligibility and the job record cannot relabel it.
2. Follow GLOS-4: delete `counted` and `attempt_id` from the job-record table,
   let `CountedJobAttempt` own both, and rewrite `requirements.md:15` and
   `todo.md:7`. This changes a stated job-records requirement, so it needs the
   owner's confirmation.

Recommendation: option 1, because the requirement and ledger already commit to
the flag and the row is per attempt; option 2 if the owner prefers a single home
for eligibility.

Confidence: medium

---

### EVAL-7 · The non-completed-invocation invariant contradicts the `UNSUPPORTED` path

Class: BUG
Where: `docs/evaluation/features/job-records/data-models.md:86-88`

Claim:

```text
- **An unreached question stays unevaluated.** A non-completed invocation forces
  capability, policy effect, and authorization to `NOT_EVALUATED`, and `PASS` or
  `FAIL` then requires a completed one.
```

Problem: code (`policy_evidence.py:529-544`) requires
`CapabilityOutcome.UNSUPPORTED` when the invocation is
`InvocationStatus.UNSUPPORTED`, and forces only policy effect and authorization
to `NOT_EVALUATED`. The invariant as written would reject a valid unsupported
result and hides the enum pair `CapabilityOutcome.UNSUPPORTED` /
`InvocationStatus.UNSUPPORTED`.

Evidence: `policy_evidence.py:519-544`; the enums at `:57-66`, `:88-95`.

Fix old → new:

```text
- **An unreached question stays unevaluated.** A non-completed invocation forces
  capability, policy effect, and authorization to `NOT_EVALUATED`, and `PASS` or
  `FAIL` then requires a completed one.
```

```text
- **An unreached question stays unevaluated.** A failed, timed-out, or not-run
  invocation forces capability, policy effect, and authorization to
  `NOT_EVALUATED`; an unsupported invocation forces capability to `UNSUPPORTED`
  and the other two to `NOT_EVALUATED`. `PASS` or `FAIL` requires a completed
  invocation.
```

Confidence: high

---

### EVAL-8 · `ProviderKind` is attributed to the policy epic, but evaluation owns it

Class: BUG
Where: `docs/evaluation/features/job-records/README.md:64`, `file-trees.md:40`,
`docs/general-architecture/data-models.md:75`

Claim:

```text
| `ProviderKind`, the prediction origin | policy (`../../../policy/architecture.md`) |
```

Problem: `ProviderKind` and `ProviderFailureReason` are defined in
`src/robot_cleaner/evaluation/evidence/policy_evidence.py:24,68`. The policy
package defines neither, and `glossary.md:556` already says
``In code: `ProviderKind`, `evaluation/evidence/policy_evidence.py` ``. The
Consumes and Shared tables declare a cross-epic import that does not exist and
hide the real producer; the general index repeats the wrong owner.

Evidence: `rg -n "class ProviderKind|class ProviderFailureReason"
src/robot_cleaner`; `glossary.md:556`; `policy_evidence.py:24,68`.

Fix old → new:

1. `README.md:64` — delete the row:
   ```text
   | `ProviderKind`, the prediction origin | policy (`../../../policy/architecture.md`) |
   ```
2. `file-trees.md:40` — delete the row:
   ```text
   | `ProviderKind`, `ProviderFailureReason` | policy (`../../../policy/architecture.md`) |
   ```
3. `general-architecture/data-models.md:75` — move the row to the Evaluation
   table:
   ```text
   | `ProviderKind` | what produced one prediction | policy (`../policy/architecture.md`) |
   ```
   ```text
   | `ProviderKind` | what produced one prediction | job records (`../evaluation/features/job-records/data-models.md`) |
   ```

Confidence: high

---

### EVAL-9 · The policy qualification report link contains a space and never parses

Class: BUG
Where: `docs/evaluation/features/policy-qualification/README.md:14`

Claim:

```text
| Policy qualification report (`data-models.md#policy qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

Problem: a bare Markdown link destination cannot contain a space. `markdown-it`
parses the row as literal text, not a link (`link_open` is absent), so the
report row is the only row in the table with no target. `rumdl` passes, so the
docs gates do not catch it.

Evidence: parsed the file with `markdown_it.MarkdownIt()`; the inline token
contains the raw text and no `link_open`.

Fix old → new:

```text
| Policy qualification report (`data-models.md#policy qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

```text
| Policy qualification report (`data-models.md#policy-qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

Confidence: high

---

### EVAL-10 · "Manifest reservation" is one table for three models and omits `PopulationEntry`

Class: BUG
Where: `docs/evaluation/features/policy-qualification/data-models.md:42-51`

Claim:

```text
### Manifest reservation
```

```text
| `outcomes_sealed`, `selected_without_model_or_policy_outcomes`, `catalog_revision`, `reservations` | that selection saw no model-backed or policy result, and the catalog of split reservations that can be digested as one value |
```

Problem: the entry mixes fields of `PopulationPlan` (`plan_revision`,
`blocks`), `PopulationReservation` (`reservation_id`, `split`, `entries`,
`outcomes_sealed`, `selected_without_model_or_policy_outcomes`), and
`PopulationCatalog` (`catalog_revision`, `reservations`) — three classes in
`evaluation/data/population.py:29-146`. It omits `reservation_id` and `split`,
and it has no entry for `PopulationEntry`, the per-manifest stored identity that
`reserve_populations.py:100-116` writes and `audit_population_catalog` reads.
The data-model document is supposed to be the field-level source of truth, and
a reader cannot tell which class owns which field.

Evidence: `population.py:18-146`; `reserve_populations.py:100-116`;
`corpus_analysis.py:473-535`.

Fix old → new (replace the three body rows):

```text
| `plan_revision`, `blocks` | the reservation rule, and per split a contiguous seed range and profile schedule |
| `entries` | manifest identity, scene digest, structural signature, job specification digest, job completion eligibility, and quotas |
| `outcomes_sealed`, `selected_without_model_or_policy_outcomes`, `catalog_revision`, `reservations` | that selection saw no model-backed or policy result, and the catalog of split reservations that can be digested as one value |
```

```text
| `PopulationPlan.plan_revision`, `PopulationPlan.blocks` | the reservation rule, and per split the contiguous seed range, count, and profile schedule |
| `PopulationReservation.reservation_id`, `PopulationReservation.split` | the reservation and the split it holds |
| `PopulationReservation.entries` | one `PopulationEntry` per manifest: `entry_id`, `source_revision`, `artifact_digest`, `manifest_relative_path`, `scene_manifest_digest`, `structural_fingerprint_revision`, `structural_fingerprint`, `task_truth_digest`, `completion_eligible`, `mandatory_strata`, `abnormal_soiling_strata` |
| `PopulationReservation.outcomes_sealed`, `PopulationReservation.selected_without_model_or_policy_outcomes` | that selection saw no model-backed or policy result |
| `PopulationCatalog.catalog_revision`, `PopulationCatalog.reservations` | the catalog whose split reservations digest as one value |
```

Confidence: high

---

### EVAL-11 · The sealed-split test proves a default flag, not a computed separator

Class: OPEN
Where: `docs/evaluation/features/policy-qualification/testing.md:23`

Claim:

```text
The separator is computed from the reservation set: no result exists for a
reservation before its run, no unit appears in two views, and no unit is counted
eligible except by the job specification. The catalog digest covers every
reservation.
```

Problem: `test_catalog_preserves_sealed_split_reservations`
(`tests/general/evaluation/test_population_catalog.py:32-45`) constructs two
reservations and asserts `all(reservation.outcomes_sealed ...)`. Both flags
default `True` (`population.py:88-89`), and `reserve_populations.py:128-135`
never sets them. `audit_population_catalog` only reads the flags
(`corpus_analysis.py:494-497`), so it cannot fail for a selection that actually
saw outcomes. The same feature's `todo.md:13` says exactly this: the writer
never sets them and the fix is to delete them and add root-walk checks. The
testing contract therefore claims a machine proof that does not exist and that
the ledger says does not exist; it is the sealed-run state gap the prior review
found.

Evidence: the test and code above; `todo.md:13`; `rg outcomes_sealed`.

Fix options:
1. **Recommended:** implement `VER-7` and replace the test with one that fails
   when a reservation is created after a result exists (the check needs a
   result store, not a default flag).
2. Until then, mark this test Planned and rewrite `#### Verify` to assert only
   what the two named tests prove (duplicates, near-duplicates, and split
   overlap).

Confidence: high

---

### EVAL-12 · The planned code and test paths contradict the move map and the tree rule

Class: BUG
Where: `docs/evaluation/features/job-records/file-trees.md:19-20`

Claim:

```text
| `src/robot_cleaner/evaluation/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/evaluation/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

Problem: the landed move map puts the modules at
`src/robot_cleaner/evaluation/features/job_records/`
(`move-map.json:2467`, `:3196`, `:3299`) and the tests at
`tests/general/evaluation/features/job_records/` (`:16764`, `:16795`). The
documented paths omit `features/`, and `tests/evaluation/...` has no tier
segment, which the conventions require (`tests/<tier>/<epic>/.../features/<feature>/`).
The existing review batch (`plans/oct-31/review/bugs.md`, BUG-5) fixes only the
test line and proposes `tests/general/evaluation/job_records/`, which still
omits `features/`; the source line is not covered there. Separately, the
top-level file-trees (`general-architecture/file-trees.md:54`) puts the job
record store in `evaluation/` infrastructure, while this feature's todo says
move it to the feature path; that destination is still undecided.

Evidence: `move-map.json` rows above; `docs-conventions.md` test-tree rule;
`general-architecture/file-trees.md:54`; `todo.md:9`.

Fix old → new:

```text
| `src/robot_cleaner/evaluation/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/evaluation/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

```text
| `src/robot_cleaner/evaluation/features/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/general/evaluation/features/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

Confidence: high

---

### EVAL-13 · The episode-trace table puts `RawTraceRecord` fields on `RawTrace`

Class: BUG
Where: `docs/evaluation/features/job-records/data-models.md:26-32`

Claim:

```text
| `identity` | scene id, sensor id, sensor frame, frame, runtime mapping revision, and the inventory digests that bind the trace to one scene |
| `sequence_id`, `simulation_time_s` | monotonic step index and simulation time, never wall-clock time |
```

Problem: `RawTrace` (`evidence/trace.py:54-85`) has only `trace_id` and
`records`. `identity`, `sequence_id`, `simulation_time_s`, and the five
reference fields belong to `RawTraceRecord` (`trace.py:24-52`). The table
therefore documents a flat model that does not exist. The identity row also
omits `environment_configuration_digest`, `stage_inventory_digest`,
`sidecar_inventory_digest`, `runtime_mapping_digest`, and `sensor_rig_revision`,
which `TraceIdentity` (`trace.py:9-21`) requires.

Evidence: `trace.py:9-85`.

Fix old → new (replace the body table):

```text
| `trace_id`, `records` | the episode, and its ordered `RawTraceRecord` entries |
| `identity` | scene id, sensor id, sensor frame, frame, runtime mapping revision, and the inventory digests that bind the trace to one scene |
| `sequence_id`, `simulation_time_s` | monotonic step index and simulation time, never wall-clock time |
| `observation_reference`, `command_reference`, `command_result_reference`, `faults_reference`, `dynamic_events_reference` | content references to what happened at that step |
```

```text
| Data model | Field | Holds |
| --- | --- | --- |
| `RawTrace` | `trace_id`, `records` | the episode, and its ordered `RawTraceRecord` entries |
| `TraceIdentity` | `environment_configuration_digest`, `stage_inventory_digest`, `sidecar_inventory_digest`, `runtime_mapping_revision`, `runtime_mapping_digest`, `sensor_rig_revision`, `scene_id`, `sensor_id`, `sensor_frame_id`, `frame_id` | the scene, sensor, frame, runtime mapping, and inventory digests that bind the trace to one scene |
| `RawTraceRecord` | `identity`, `sequence_id`, `simulation_time_s` | the trace identity, the monotonic sequence, and simulation time, never wall-clock time |
| `RawTraceRecord` | `observation_reference`, `command_reference`, `command_result_reference`, `faults_reference`, `dynamic_events_reference` | content references to what happened at that step |
```

Confidence: high

---

### EVAL-14 · An ADR open question is already answered by the store separation and its tests

Class: OPEN
Where: `docs/evaluation/ADR.md:27-28`

Claim:

```text
- 01 (`#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame`) puts the
  sensor pose in the training pair. Is the separation from the policy enforced
  by the reader's type alone, or also by the store each reader may open?
```

Problem: the code answers "also by the store". `EpisodeStorageLayout`
(`simulation/evaluation/episode_storage.py:27-48`) refuses shared roots; the
three store classes are type-specific; `AuthorizedTrainingReader` joins only
identical complete keys. The tests
`test_layout_rejects_shared_physical_roots`,
`test_each_view_writes_only_to_its_own_content_addressed_root`, and
`test_authorized_readers_join_only_identical_complete_keys`
(`tests/general/simulation/test_separated_episode_storage.py:93-165`) prove it.
The question is answered by the study but remains in `## Open questions`;
`docs-conventions.md` says an answered question moves to `## Resolved questions`
with the answer and the date.

Evidence: the code and tests above; `docs-conventions.md#open-questions` and
`#resolved-questions`.

Fix options:
1. **Recommended:** move the question to `## Resolved questions` with
   `(study, 2026-10-31)`, answer "also by the store: three type-specific stores,
   four distinct roots, and an authorized join", and link
   02 (`#02-the-evaluator-owns-the-stored-result-format`) and the storage tests.
2. If the owner wants a formal rule rather than a study answer, add a numbered
   ADR entry and link it from the resolved line.

Confidence: medium

---

### EVAL-15 · The feature's "Outcome" makes the result binary at P2 and the quota rule cites the wrong requirement

Class: OPEN
Where: `docs/evaluation/features/policy-qualification/requirements.md:5-8`
(also `:20`)

Claim:

```text
One frozen mixed policy qualification suite, run once against one candidate,
produces a result that either meets the P2 bar and the safety bar or does not,
and that cannot be improved by choosing, dropping, retrying, or relabelling an
attempt. The same run reports the P0 and P1 rates on their subsets.
```

```text
| The bar is per quota | The observed rate must reach at least 90% overall and in every mandatory job condition quota; a strong overall figure does not excuse a weak quota. | `AUT-009` (`../../../prd.md#autonomy`) |
```

Problem: `prd.md:10-13` and the acceptance ladder (`prd.md:304-320`) make the
result the highest tier reached, and a run below P2 a kept PoC result reported
with its interval. The feature Outcome defines the result as binary P2 and does
not say a sub-P2 run is a result. The per-quota `90 %` rule is in the acceptance
ladder (`prd.md:317-320`), not in `AUT-009` (`prd.md:221`), which states the
overall `90 %` and the `20`-attempt quota minimum; the source cell points at the
wrong rule.

Evidence: the PRD lines above; `development-plan.md:17-27`; the requirement
table.

Fix options:
1. **Recommended:** rewrite Outcome to say the run publishes the observed rate
   at P0, P1, and P2 and the highest tier reached is the result; a failing quota
   or safety bar fails P2 but the run is still kept. Change the source cell to
   `AUT-009` (`../../../prd.md#autonomy`) plus
   the acceptance ladder (`../../../prd.md#the-software-only-policy-acceptance-ladder`).
2. Keep the epic Outcome binary and state in one sentence that the product
   result is the highest tier from the same report; then the source cell still
   needs the ladder.

Recommendation: option 1, because the feature owns the report that publishes
the ladder.

Confidence: medium
