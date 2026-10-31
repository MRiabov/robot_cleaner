# Verification formality: checks over our own output

Scope: the verification steps the simulation, scene, and evaluation documents
require, checked against `src/robot_cleaner/simulation/`,
`src/robot_cleaner/evaluation/`, `src/robot_cleaner/orchestration/`,
`scripts/environment/`, and the qualification tests. The subject is not whether
a check exists, but whether it can fail on a defect the pipeline can actually
produce.

The pattern is the one the admission removal already named. Generation writes an
artifact, stores a digest of it, and then a second step re-opens the artifact,
re-derives the digest, and compares it to the copy it just wrote. When both
steps run in the same process against the same writable tree, the second step
catches only a partial hand edit. It does not establish an independent fact.
The same shape appears in registration loading, stage validation, corpus-report
validation, the qualification evaluator, and the data-adequacy flags.

## Status

All eight are decided as of 2026-10-31, and the documents that own each
behaviour are patched. They are not eight product questions: they are one
engineering rule applied eight times, and the rule is
[general ADR 04](../../../docs/general-architecture/ADR.md#04-a-check-has-to-be-able-to-fail).
A check has to be able to fail on a defect the pipeline can produce; a digest is
computed once at generation and checked where an artifact crosses a boundary;
reproducibility is a reader command, not a validator inside the producer.

The code-side actions stay in the ledgers, tagged `VER-1` to `VER-8`. Three
decisions touch the product claim and are listed under *Owner veto* below.

## Owner veto

These three change what the evidence means or what it costs. Say so if you
disagree; otherwise they stand as decided.

- **The accepted scene is the executed scene** (`VER-8`). Execution loads the
  accepted artifact and never regenerates it from the seed, so a change to
  materialization invalidates the acceptance and the corpus is regenerated. The
  alternative — regenerating and comparing a subset — cannot detect a geometry,
  terrain, or material change, which is the one difference that matters.
- **Reproducibility is a command and a regression test, not a per-evaluation
  gate** (`VER-5`, `VER-6`). The published number is rebuilt from the stored
  records when the evidence crosses a boundary or is challenged. The
  alternative costs a full corpus read on every evaluation and still cannot
  distinguish drift from a coordinated edit.
- **The seal is computed, not declared** (`VER-7`). The audit walks the artifact
  roots and derives view isolation and sealing, so the writer's booleans are
  deleted rather than trusted.

## Findings

- VER-1 — `simulation/steps/02-loading.md` registration read path
- VER-2 — `evaluation/architecture.md` freeze-and-revision language
- VER-3 — `simulation/steps/02-loading.md` stage and sidecar verification
- VER-4 — `evaluation/features/policy-qualification/testing.md` reproducibility
- VER-5 — `qualification/requirements.md` "A result is reproducible"
- VER-6 — `qualification/requirements.md` evidence integrity
- VER-7 — `policy/data.md` "The data-adequacy audit"
- VER-8 — `simulation/steps/00-end-to-end.md` artifact identity

---

## VER-1 · `simulation/steps/02-loading.md`: the registration is re-derived on every read and then read again by the loader

**The claim.** Loading "verifies that the artifacts are the scene that was
registered" and "reads" the spawn:
`docs/simulation/steps/02-loading.md` steps 1 and 3,
`docs/simulation/steps/io-contracts.md` "The spawn is read, never chosen", and
`docs/simulation/steps/00-end-to-end.md` "the manifest, the hash of every file
in the scene artifacts, and the resolved-stage inventory travel with the scene
instead of being recomputed from a seed".

**The objection.** `load_residential_registration_manifest`
(`src/robot_cleaner/simulation/environment/residential/source.py:99`) does not
read the spawn. It reads the registration, then calls
`build_residential_registration_manifest` again
(`source.py:119`, `source.py:62`), which:

- calls `FilesystemArtifactVerifier().verify` and re-hashes all four artifact
  files (`source.py:140`);
- re-parses the whole `ResidentialSceneSpec` (`source.py:144`);
- re-derives the qualified spawn list from `scene.access_plan`
  (`source.py:71-80`);
- compares the derived registration to the serialized one
  (`source.py:123`).

It then throws away the parsed scene and sidecar. Every consumer parses them
again. `load_registered_residential_bundle` calls the reader at
`src/robot_cleaner/simulation/genesis/environment/loading.py:162` and parses the
manifest a second time at `loading.py:428-435`. `sensor_capture.py:149-163` and
`residential_preview.py:80-90` do the same. The recipes read the registration
once to get the default spawn and the loader reads it a second time:
`scripts/environment/load_residential_source.py:29,32`,
`scripts/environment/smoke_residential_runtime.py:38-39`,
`scripts/environment/capture_controller_sensor_sequence.py:35-36`, and
`scripts/environment/ablate_residential_reset.py:60,92`.

So one script-driven load performs two registration derivations, two four-file
hash passes, three scene parses, three sidecar parses, and one full stage
readback.
The check only detects an edit to a file inside the same directory the process
just wrote, and a coordinated edit of the registration and the manifest defeats
it. It is not an independent authority over the scene.

**Alternatives.**

- A: Delete the registration manifest. Loading takes the neutral manifest and
  the non-file revision bundle directly; the spawn list is already in
  `scene.access_plan`, and the registration adds no fact the manifest does not
  carry.
- B: Keep the registration as a write-once run record. Verify its digest once
  in the caller that owns it, pass the typed record to the loader, and never
  re-derive it.
- C: Keep the file, but have the reader return the parsed scene, sidecar, and
  candidate set it already built, so at most one parse happens per process.

**Decided (2026-10-31):** it is the artifact bundle — which files, their exact
hashes, and the revision set — and it stays; it is not a second description of
the scene. The copied spawn list and its derivation are deleted, because the
spawn already lives in the manifest's access plan and the copy created the
disagreement it then checked for. The reader verifies once, parses the manifest
and the sidecar once, and returns them, so nothing parses twice. `SPAWN_SOURCE_MISMATCH`
disappears with the copy; the artifact-bundle checks and
`LOADER_REVISION_MISMATCH` stay.

---

## VER-2 · `evaluation/architecture.md`: revision strings are recorded as provenance but described as gates

**The claim.** "A revision that changes after freezing invalidates the run"
(`docs/evaluation/architecture.md` step 2), and "a change to a relevant content
or renderer revision invalidates the earlier review"
(`docs/simulation/scene/architecture.md`, "Validation and loading"). Every scene
manifest "records the seed, the profile, the generator revision, the asset
catalogue revision, the terrain, the simulator backend revision, the sensor rig,
the robot revision, and the job revision" (`docs/policy/data.md`, "Seeds and
revisions").

**The objection.** `EnvironmentRevisionBundle`
(`src/robot_cleaner/simulation/environment/factory.py:77-89`) carries eight
strings. Only four are compared with the scene:
`_revision_rejections` checks generator, asset catalogue, robot, and task
revisions (`source.py:158-182`). The renderer, terrain, backend, and sensor-rig
revisions are written by the recipe and read only where a consumer happens to
want them (`sensor_capture.py:150-153`); no loader compares the backend or
terrain revision to what it is about to execute.

`USD_NATIVE_LOADER_REVISION` is the sharper case. It is a constant in
`source.py:24`, written into every artifact bundle by the same function
(`src/robot_cleaner/simulation/openusd/residential_source.py:70`), and compared
only against another bundle's copy of the same constant
(`factory.py:553-557`). The load path constructs its
`EnvironmentFactoryRequest` from the registration it just read
(`loading.py:241-247`); it never calls `RegisteredEnvironmentFactory.validate`,
so `LOADER_REVISION_MISMATCH` still does not fire on a job.
`UNSUPPORTED_REVISIONS` compares the whole bundle to a set supplied by the
factory caller
(`factory.py:455`), and no job-path caller supplies one.

The consequence is that the revision bundle is provenance, not a gate. That is
a legitimate use, but the documents describe it as invalidation, and a reader
cannot tell which strings are checked from which are only written.

**Alternatives.**

- A: Keep revisions as provenance only. Delete the "invalidates the run" and
  "invalidates the earlier review" sentences, and let the recorded digests be
  the evidence.
- B: Bind each revision that matters to a digest of what it names — the
  backend package, the terrain adapter, the renderer package — and check it at
  the point of use.
- C: Keep the current shape but mark the unchecked fields as provenance in
  `data-models.md` and the glossary, so a reader knows which ones can fail.

**Decided (2026-10-31):** revisions are provenance; the digest is the check.
The frozen candidate is identified by the digest of everything it names, and one
environment digest over the backend, generator, assets, and job specification
travels with each attempt, so a run whose digest differs from the frozen
candidate does not count. The loader revision is the one revision that is also a
check, because the executing loader is code that has to match the artifact, and
it is wired into the load path so it can fire. The other strings are readable
provenance attached to the digest; the "invalidates the run" sentence is
replaced by the digest rule.

---

## VER-3 · `simulation/steps/02-loading.md`: the stage is fully read back after export and again at every build, and the validator repeats the sidecar model's invariants

**The claim.** Loading verifies "the OpenUSD stage, the sidecar's inventory
claim, and the declared loader revision" before the backend starts, and "proves
that every semantic id in the sidecar resolved to the entity it was supposed to
resolve to" (`docs/simulation/steps/02-loading.md`, `Purpose` and `Do`). The
step contract says "Hashes bind the scene"
(`docs/simulation/steps/io-contracts.md`).

**The objection.** `validate_fixture_stage`
(`src/robot_cleaner/simulation/openusd/stage.py:54`) runs after every export
(`stage.py:244`, `stage.py:311`) and again at every build
(`src/robot_cleaner/simulation/genesis/geometry/openusd.py:255`). At build it is
called without the `inventory` argument, so it opens the stage and recomputes
the inventory digest by traversing every prim (`stage.py:139-143`). The stage
bytes are already hash-bound and were validated when the exporter wrote them.

The validator also repeats checks that the sidecar model already enforces.
`UsdSidecarEntry.validate_runtime_delivery`
(`src/robot_cleaner/simulation/evaluation/artifact_contracts.py:48-62`)
rejects a wrong entity name, locator, visibility, or collision role at parse
time, yet
`stage.py:113-124` checks all four again. `UsdStageSidecar.validate_inventory`
(`artifact_contracts.py:79-92`) already recomputes and rejects a stale
`inventory_digest`, yet `stage.py:144-148` checks it again. Neither block can
fire for a sidecar that exists as a `UsdStageSidecar`; neither model is built
with `model_construct`.

The `_validated_bindings` and `_validate_runtime_roles` functions in the loaders
have the same shape: they compare entity names, locators, and kinds that the
builder itself set from the same sidecar
(`src/robot_cleaner/simulation/genesis/environment/loading.py:488-549`,
`src/robot_cleaner/simulation/genesis/environment/final_runtime.py:390-425`).
`SIM-1` already records that the binding check never compares a transform or a
bound; this finding adds that the duplicate model checks cannot fail.

**Alternatives.**

- A: Validate once at export, record the stage and sidecar digests, and at load
  verify the file hash and the recorded inventory digest without traversing the
  stage.
- B: Keep one full readback, but move it to a verification script that runs on
  the evidence, not on every scene build.
- C: Delete the entry-level re-checks and keep only the stage-versus-sidecar
  facts a parse cannot know: child ownership, prim type, and geometry form.

**Decided (2026-10-31):** nothing the export-time validation and the hash do not
already prove, so it is deleted. Validation happens once, at export; the bytes
are bound by digest; loading verifies the hash and does not traverse the stage.
The entry-level re-checks that repeat `UsdSidecarEntry` go too, because a parsed
sidecar cannot reach them. What load keeps is the part a parse cannot know: the
mapping set, and each built entity's transform, bounds, and interaction role
against what the sidecar declared. That turns the binding check from a
comparison of copied fields into a check that can fail.

---

## VER-4 · `evaluation/features/policy-qualification/testing.md`: report models recompute the arithmetic their producer just computed

**The claim.** "A result is reproducible: recorded revisions, fixed seeds, and
stable semantic ids let another reader rebuild the report from the per-attempt
records" (`docs/evaluation/features/policy-qualification/requirements.md`). The test
document turns that into "recompute the result ... the recomputed result digest
and outcome counts match" (`docs/evaluation/features/policy-qualification/testing.md`,
"A per-scene qualification result reproduces its exact inputs").

**The objection.** Three report models recompute their own producer's summary in
an `after` validator:

- `SynthesisCorpusReport.require_reproducible_counts`
  (`src/robot_cleaner/evaluation/data/synthesis_corpus.py:159-193`) recomputes
  every count, the stratum map, and the coverage failures that `_report` just
  computed
  (`src/robot_cleaner/simulation/environment/residential/synthesis.py:224-257`).
- `M8CorpusExecutionReport.require_exact_ordered_accounting`
  (`src/robot_cleaner/evaluation/evidence/environment_qualification.py:225-263`)
  recomputes the aggregate performance that `_aggregate_performance` just
  computed
  (`src/robot_cleaner/simulation/evaluation/corpus_execution.py:139-160`).
- `QualificationResult.validate_summary`
  (`src/robot_cleaner/evaluation/evidence/procedural_qualification.py:227-242`)
  recomputes the status counts that `qualify_scene` just computed
  (`procedural_qualification.py:345-358`).

For a report the code produced, these validators cannot fail. For a report read
from disk, they catch an inconsistent hand edit, but a consistent hand edit
passes. The reproduction property is real; putting it in the model constructor
makes it look like an independent check when it is a second copy of the same
arithmetic.

**Alternatives.**

- A: Compute the summary once in the producer and store it; keep the
  reproduction as a test over a stored fixture, which is where it can fail on a
  real code change.
- B: Replace the recomputation with a digest of the input rows and the
  specification, and verify that digest.
- C: Keep the validators but document them as "serialization consistency", not
  as evidence of reproducibility.

**Decided (2026-10-31):** the producer computes the summary once and stores it
with the input digest; reproducibility is a test over a stored record, and the
reader command rebuilds one on demand. A validator that remains for a
hand-edited file is named serialization consistency and is not cited as
evidence. A constructor recomputation cannot fail for a record the code just
produced, and a consistent hand edit passes it.

---

## VER-5 · `qualification/requirements.md` "A result is reproducible": the evaluator rebuilds the coverage report and the review selection from the report's own scenes

**The claim.** The evaluator has a `coverage-reproduced` check whose detail is
"coverage counts and failures reproduce from compiled-scene facts", and a
`review-selection-reproduced` check whose detail is "fixed scenes, buckets,
extrema, outliers, and fill reproduce exactly"
(`src/robot_cleaner/orchestration/qualification/procedural_environment.py:266-282`).

**The objection.** Both checks are pure fixed-point tests:

- `_coverage_reproduces` calls `build_coverage_report(specification,
  coverage.scenes) == coverage` (`procedural_environment.py:314-323`).
  `coverage.scenes` is a field of the report being checked, so the check asks
  whether the report equals what the same function produces from its own
  contents.
- `_selection_reproduces` calls `select_visual_review_sample(specification,
  coverage) == selection` (`procedural_environment.py:326-336`). The selection
  is deterministic from the coverage report, so this is the same shape.

Neither can fail because a scene is wrong; a wrong scene is already inside
`coverage.scenes`. They can fail only if the report file was edited into an
inconsistent state, or if the code changed between writing and reading. The
first is better caught by a digest; the second is a stale-report condition that
`coverage-specification-bound` and `scene-digest-parity` already describe.

**Alternatives.**

- A: Record a `coverage_input_digest` over the specification and the ordered
  scene digests when the report is produced, and check only that digest.
- B: Move the reproduction to a regression test on a stored report, so it runs
  in CI and not on every evaluation.
- C: Delete both checks and keep the digest bindings that already exist
  (`coverage-specification-bound`, `review-selection-bound`,
  `scene-digest-parity`).

**Decided (2026-10-31):** a regression property plus the digest bindings.
`coverage-specification-bound`, `review-selection-bound`, and
`scene-digest-parity` stay, and one `coverage_input_digest` over the
specification and the ordered scene digests is added. `_coverage_reproduces` and
`_selection_reproduces` are deleted from the evaluator and become a stored-report
test, because both compare a report to a function of the report's own fields.

---

## VER-6 · `qualification/requirements.md` evidence integrity: the evaluator re-hashes and re-parses every generated artifact

**The claim.** The evaluation refuses to publish when "the trace cannot be
replayed to its recorded digests, or a trace entry was modified, reordered, or
truncated" (`docs/evaluation/architecture.md`, "Failure behaviour"), and a
per-scene result is kept "with the input digest it was computed from"
(`docs/evaluation/features/policy-qualification/storage.md`).

**The objection.** The evaluator performs a second full pass over the generation
output:

- `_neutral_artifacts_valid` (`procedural_environment.py:457-474`) opens and
  parses every one of the 1,000 neutral scene manifests and recomputes
  `scene_manifest_digest`, then compares it to the report.
- `_execution_artifacts_valid` (`procedural_environment.py:477-500`) hashes the
  registration manifest, render manifest, and overview image for every executed
  unit.
- `audit_population_catalog(..., artifact_root=...)`
  (`src/robot_cleaner/simulation/evaluation/corpus_analysis.py:500-530`) does
  the same for every reserved entry: hash the file, parse the scene,
  recompute the digest.

The generation stage already wrote each digest (`synthesis.py:245`,
`qualification_corpus.py:141-143`). The evidence tree and the report are
writable by the same actor, so an edit that changes both is invisible; a
partial edit is already caught by the report's own digest. The second pass adds
a full read of the evidence at evaluation time and cannot distinguish an
accidental drift from a deliberate one.

**Alternatives.**

- A: Write one Merkle root over the evidence set at generation and verify that
  root once, at export or archive time.
- B: Verify only the artifacts a job actually consumes, not every scene and
  render in the corpus.
- C: Keep the checks but move them to a separate `--verify-evidence` command
  that runs when evidence is moved between machines, not on every evaluation.

**Decided (2026-10-31):** none, inside the same writable tree; it detects only a
partial edit, and a coordinated one passes it. One evidence root is written at
generation, the evaluator verifies that root, and the per-artifact re-hash moves
to a `--verify-evidence` command that runs when evidence crosses a boundary —
export, archive, or a move between machines. The 1,000-manifest re-parse leaves
the evaluation path.

---

## VER-7 · `policy/data.md` "The data-adequacy audit": the seal and view-isolation gates read flags that default to true

**The claim.** "The audit builds the set it judges; it does not read a
declaration of it" (`docs/policy/data.md`, "The data-adequacy audit"). The same
document says "Leakage is checked at the scene, seed, and view level"
("Splits and leakage").

**The objection.** Three fields that the audits treat as measured are declared
by the producer, and two of them default to the passing value:

- `PopulationReservation.outcomes_sealed` and
  `selected_without_model_or_policy_outcomes` default to `True`
  (`src/robot_cleaner/evaluation/data/population.py:88-89`). The reservation
  writer never passes either field
  (`scripts/qualification/reserve_populations.py:129-135`). The audit fails on
  `outcomes-unsealed` and `outcome-selected`
  (`corpus_analysis.py:494-497`), so neither failure can occur.
- `PopulationEntry.completion_eligible` is set to `True` for every entry by the
  writer (`reserve_populations.py:113`), so the "at least 100 eligible" test is
  the entry count, not a job-specification decision.
- `DataSourceManifest.view_isolation_verified` is hard-coded `True` by all three
  simulation source factories
  (`src/robot_cleaner/simulation/evaluation/data_supply.py:63,111,169`). The
  audit reads the flag at `data_adequacy.py:400-406` and reports
  `LABEL_OR_TRUTH_INVALID` when it is false.

This is the same shape `POL-1` found in the empty catalogue: the audit can only
fail because someone wrote a failing declaration, and it can only pass because
someone wrote a passing one. The fields are not measurements.

**Alternatives.**

- A: Derive the flags from the artifact set: walk the policy, training, and
  evaluator roots, and check that the same unit does not appear in two views;
  check that no result exists for a reservation before its run.
- B: Delete `outcomes_sealed`, `selected_without_model_or_policy_outcomes`, and
  `view_isolation_verified`; keep the computed disjointness and
  `SPLIT_LEAKAGE` checks, which do not need a declaration.
- C: Keep the fields but require them to be set by the reservation command from
  observed state, and make the default `False`.

**Decided (2026-10-31):** it verifies them, from the artifact set. The audit
walks the policy, training, and evaluator roots and fails when the same unit
appears in two views, when a reservation holds a result written before its run,
or when an entry is counted eligible without its job specification saying so.
`outcomes_sealed`, `selected_without_model_or_policy_outcomes`, and
`view_isolation_verified` are deleted, because a boolean that defaults to the
passing value makes the failure it guards unreachable.

---

## VER-8 · `simulation/steps/00-end-to-end.md`: execution regenerates the scene from the seed and compares only four fields

**The claim.** The sequence makes a scene reproducible because "the stages hand
each other files and typed records rather than live code, so a scene built last
month can be loaded today and still be the same scene: the manifest, the hash of
every file in the scene artifacts, and the resolved-stage inventory travel with
the scene instead of being recomputed from a seed"
(`docs/simulation/steps/00-end-to-end.md`). Assembly writes every record "once
and never edited afterwards" (`docs/simulation/steps/01-assembly.md`).

**The objection.** `execute_m8_genesis_scene` does not load the neutral
manifest. It regenerates the scene from the seed, profile, and frontage grade
(`src/robot_cleaner/simulation/genesis/environment/qualification_corpus.py:85-89`),
through `materialize_o1_runtime_specification`
(`src/robot_cleaner/simulation/genesis/environment/review/street_base.py:865-879`).
It then compares only the seed, the profile, the task truth, and the semantic-id
sequence (`qualification_corpus.py:90-100`). Geometry, materials, transforms,
anchors, and the terrain are not compared. The function receives
`task_oracle_digest`, discards it (`qualification_corpus.py:84`), and re-runs
`audit_task_oracle` on the regenerated scene
(`qualification_corpus.py:102-106`) even though `corpus_execution.py:78-81`
already ran it on the source.

The regenerated scene is intentionally different: it applies a different
support compiler and mounts customer geometry on the materialized terrain
(`street_base.py:882-925`). So the two digests are not expected to match, and
the report carries both: `source_scene_digest` from the neutral scene and
`materialized_scene_digest` from the regenerated one
(`qualification_corpus.py:83,101`). `M8SceneExecutionResult` checks only that
the runtime and render materialized digests agree
(`environment_qualification.py:185-192`); nothing relates the materialized scene
to the neutral manifest it claims to execute.

The consequence is a second scene generation for every one of the 1,000 units
and a comparison too weak to detect a geometry or material change between the
accepted neutral manifest and the executed scene. It is the admission pattern in
its most expensive form: a second derivation whose agreement is asserted from a
subset.

**Alternatives.**

- A: Load `residential-scene.json` and materialize its terrain, never call the
  generator in the execution path.
- B: Treat the materialized scene as its own accepted scene with its own
  manifest and digest, and make the execution record name that manifest rather
  than the neutral one.
- C: If a second derivation stays, compare the full manifests and fail on any
  difference, so the check can actually detect a generator or material change.

**Decided (2026-10-31):** it consumes the accepted manifest. The runtime scene
is an artifact of its own: materialized once from the accepted manifest by a
recorded materializer revision, written with its own manifest and digest, and
loaded from that digest. The per-execution regeneration and the four-field
comparison are deleted, and the recorded `task_oracle_digest` is used rather than
recomputed. The property that replaces the subset comparison is that
materializing the same accepted manifest twice produces the same digest, and it
is a generation-time test. A scene that shares only a seed with the accepted one
is not the accepted scene.

---

## Smaller instances

These are not separate findings, but they are the same shape and should be
deleted in the same pass:

- `EnvironmentFactoryValidation.validate_consistency`
  (`factory.py:161-176`) enforces a success/failure shape that `validate`
  constructs; `create()` then re-checks `resolved_spawn is None`
  (`factory.py:492-494`) after the validator said the validation was accepted.
- `load_registered_fixture_bundle`
  (`src/robot_cleaner/simulation/genesis/geometry/loading.py:52-75`) re-checks
  the sidecar inventory and exporter revision that
  `FilesystemArtifactVerifier` already checked, then calls
  `validate_fixture_stage`.
- `write_asset_closure` hashes every closure member
  (`src/robot_cleaner/simulation/evaluation/artifact_contracts.py:148-151`), but
  the registered source writes an empty closure
  (`residential_source.py:58`). `SIM-4` already deletes the artifact; the hash
  loop goes with it.
- The checked-in evidence test
  (`tests/qualification/environment/test_environment_checked_in_evidence.py:21-50`)
  regenerates one scene and byte-compares a checked-in result. It is a
  regression test, not the reproducibility gate the qualification testing
  document describes; it belongs in the general tier with a stored scene.
- `claim_boundary` strings (`source.py:35`, `load_residential_source.py:49`,
  `smoke_residential_runtime.py:135`) are self-descriptions that no check reads.
  They are useful prose in a report, but they do not verify a boundary.

## What survives

- **Hash-binding a generated artifact is not decoration.** When the artifact
  crosses a process, a machine, or a time boundary, the digest is the identity,
  and checking it once is the right check. The finding is about the second and
  third passes, not the first.
- **The determinism tests.** "Generate the scene twice and compare the two
  manifests byte for byte"
  (`docs/simulation/steps/testing/01-assembly.md`) proves a property of the
  generator. It is a real check, not a second verification of an artifact that
  was just written.
- **The Pydantic domain invariants.** Rejecting a non-canonical order, a
  duplicate semantic id, or a wrong interaction role at the boundary is the
  right place for that rule. The finding is that later layers re-check the same
  rule after the model has already enforced it.
- **The episode trace hash chain.** An append-only, hash-chained record that
  replays to the same digests is evidence, not decoration. It is the one place
  where re-verifying on read is the point.
- **The data-adequacy audit over real artifacts.** `POL-1` decided the audit
  should open real samples; this finding only objects to the flags that stand in
  for opening them.
- **The warm-start and hot-loop boundaries.** Hashing or parsing in a
  per-step path would be worse; the findings above are all setup, evaluation, or
  evidence paths, not the mechanism loop.
