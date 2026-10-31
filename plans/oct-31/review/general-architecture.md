# General architecture and infrastructure audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 5 mechanical findings and 10 findings that need a
decision or the owner's attention.

Part of [the documentation audit](README.md). The mechanical fixes are listed in
[bugs](bugs.md); the decisions are listed in [open questions](open-questions.md).

# GA audit: general architecture and infrastructure

Read-only audit of `docs/general-architecture/`, `docs/infrastructure/`, and
`docs/todo/README.md`, cross-checked against `pyproject.toml`,
`.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `src/`, `tests/`,
`scripts/`, and `config/`. Fifteen findings, severity order.

### GA-1 · The `pyrefly` gate is described as running and is absent from the build, unpinned, and failing

Class: OPEN
Where: docs/general-architecture/verification.md:47
Claim:
> | `pyrefly check` | every annotated call fits its annotation, at the `strict` preset |

Problem: Four canonical documents present pyrefly as a live gate:
`verification.md:47` and `:49` ("runs last in the quality job"),
`stack.md:77` and `:83-84` ("pinned to an exact version"), `docs-conventions.md:655`,
and `ADR 03` ("as the last step of the quality check"). Nothing implements it.
`pyproject.toml` has no pyrefly in `dependencies`, `[project.optional-dependencies]`,
`[dependency-groups].checks` (ruff, rumdl), or `[dependency-groups].dev`; there is
no `[tool.pyrefly]` block; `uv.lock` has no pyrefly entry; `.pre-commit-config.yaml`
has no hook; `ci.yml` has no step. The command is therefore not reproducible and
cannot pass: `pyrefly check` at the repository root exits 1 with "Pattern ... is
matched by `project-excludes` or ignore file" (it checks zero files), and
`pyrefly check src/robot_cleaner` reports 361 errors under its default config, not
`strict`. `ci-cd.md:12-23` enumerates the `quality` job's steps and omits pyrefly,
so the docs disagree with each other as well as with the workflow.

Evidence: read `pyproject.toml` (1-109), `uv.lock` (no match), `.pre-commit-config.yaml`
(1-91), `.github/workflows/ci.yml` (1-119); ran `rg -n pyrefly` over everything
outside `docs/` and `plans/` (zero hits); ran `pyrefly --version` (0.61.0),
`pyrefly check` (exit 1), and `pyrefly check src/robot_cleaner` (361 errors).

Fix: options.
- (a) Land the decision: pin pyrefly exactly in `dev`, add `[tool.pyrefly]` with
  the `strict` preset and the two named exemptions, fix or allowlist the 361
  findings, add one `pyrefly check` step last in `quality`, and add step 8 to
  `ci-cd.md`.
- (b) Record the gap: add a row to `docs/general-architecture/todo.md` ("The
  pyrefly gate | Land the check ADR 03 decided, or amend it | the type-compatibility
  claim"), state in `development-context.md` that it is decided but not running,
  and change `stack.md:84` from "runs last" to "is the last check once landed".
- (c) Revert `ADR 03` and delete the claims.

Recommendation: (b) now, then (a) as the tracked delivery. `docs-conventions.md:569-571`
already puts delivery progress in `development-context.md` and open work in the
owning `todo.md`; keeping present-tense claims in three rule documents while the
gate is absent is the defect. Do not silently delete `ADR 03`: it is a decision,
not a status.
Confidence: high

### GA-2 · A Markdown-only pull request skips the directory fan-out check, and `ci-cd.md` says repository checks are never pytest tests

Class: OPEN
Where: docs/general-architecture/ci-cd.md:50
Claim:
> pre-commit hook and a CI step. They are not pytest tests under `tests/`.

Problem: the directory fan-out rule is enforced only by
`tests/general/tooling/test_directory_fanout.py`. `docs-conventions.md:653` lists
that test as a check, and `:582` says the grandfathered folders are recorded in
it. But `ci-cd.md:64-66` says "a check that reads the repository does not belong
there", and the test is gated behind a tier that a docs-only change skips: the
plan sets `python=false` when every changed file ends `.md` (`ci.yml:36`), and
the `tests` job is skipped when `python != 'true'` (`ci.yml:80`). The `quality`
job runs no fan-out step. So a Markdown-only PR that adds an eleventh entry to a
governed directory passes CI, and the rule the conventions call checked is not
checked for the change most likely to break it. The test also imports `pydantic`
and runs `git ls-files`, so it is a repository check, not the permitted unit
test of a tooling script (`ci-cd.md:58-60`).

Evidence: read `ci.yml:26-40`, `:77-113`, `.pre-commit-config.yaml` (no fan-out
hook), `docs-conventions.md:580-588`, `:641-674`; read
`tests/general/tooling/test_directory_fanout.py:1-130`; `rg fanout` over
`scripts/` and `.github/` returned only move-map prose.

Fix: options.
- (a) Move the check to `scripts/development/check_directory_fanout.py` (it reads
  the whole tree, so it belongs at that root), add it to the `quality` job and a
  pre-commit hook, leave a unit test under `tests/general/tooling/docs/`, and
  update `docs-conventions.md:582` and `:653`.
- (b) Keep the test and amend `ci-cd.md` to carve it out, then add a `quality`
  step that runs that one node; this needs the project dependency set in
  `quality` (pydantic), so it costs the fast job its "checks only" install.
- (c) Leave it and accept that docs-only changes skip the rule.

Recommendation: (a). It matches the stated rule, keeps `quality` standard-library
only, and closes the skipped-change hole. If the owner prefers (b), `ci-cd.md:26`
("The check scripts are standard-library only") must change in the same edit.
Confidence: high

### GA-3 · The mandated local gate runs the complete general tier, which `compute.md` forbids

Class: OPEN
Where: docs/infrastructure/compute.md:24
Claim:
> - Do not run the complete general or environment-generation tier locally. Push
>   the branch and let CI run it.

Problem: the pre-commit hook at `.pre-commit-config.yaml:86-91` runs
`uv run --locked --extra render pytest tests/general` with `always_run: true` and
`pass_filenames: false`, i.e. the whole general tier, on every commit.
`verification.md:16` and `:44` and the repository `AGENTS.md` make
`uv run --locked pre-commit run --all-files` the required local gate. The tier
holds 362 test functions (more with parametrisation), far over the stated
"at most a hundred focused node ids by hand" (`compute.md:22-23`). A developer
cannot follow both documents: passing the required gate runs the tier the same
page says not to run locally.

Evidence: read `.pre-commit-config.yaml:86-91`, `docs/general-architecture/verification.md:9-17`,
`:44`, `docs/infrastructure/compute.md:19-27`; counted `^def test_` across
`tests/general` (362).

Fix: options.
- (a) Remove the `pytest` hook from `.pre-commit-config.yaml`. CI owns the tiers,
  which is what `compute.md` and `AGENTS.md` already say; the commit gate keeps
  the static checks.
- (b) Keep the hook and rewrite `compute.md:24` and `AGENTS.md` to say the commit
  gate does run the complete general tier, accepting a multi-minute commit.
- (c) Replace the hook with a bounded smoke selection (a marker or a named
  subset) and document that selection in `testing.md`.

Recommendation: (a) if the static checks are the commit-time gate; (c) if the
owner wants a local behavioural signal before pushing. (b) contradicts the
hundred-node budget in the same documents and is the weakest option.
Confidence: high

### GA-4 · `testing.md` names a "policy qualification" tier that is neither a directory nor a CI job

Class: OPEN
Where: docs/general-architecture/testing.md:18
Claim:
> | policy qualification | evaluation runs that produce a counted result, run on demand | set by the run |

Problem: the real tiers are `general`, `environment_generation`, and
`qualification` (`check_package_layout.py:40`, `tests/README.md`). The third
directory, `tests/qualification`, holds
`environment/test_environment_checked_in_evidence.py`, which checks that
checked-in derived results still match the current generators and configuration;
it is not an evaluation run that produces a counted result. `tests/README.md`
says it is "not part of the always-on pull-request gate", and `ci.yml` has no
`qualification` matrix entry, yet `testing.md:11-12` says "A tier is a separate
CI job". The table's tier names also do not match their directory segments
(`environment-generation` vs `environment_generation`). Finally the budget is not
the one the tier runs under: `pyproject.toml:103` sets `timeout = 300`, the CI
command passes `--timeout=30`, and the pre-commit hook passes no timeout at all.

Evidence: read `testing.md:9-27`, `tests/README.md`, `ci.yml:83-88`,
`check_package_layout.py:40-44`, `pyproject.toml:100-106`; `ls tests/`.

Fix: exact edits.
- Replace lines 11-12 with:

```markdown
Every test belongs to exactly one tier. A tier is a separate test selection
with its own budget, so a change routes to the smallest tier that can fail
because of it. `general` and `environment-generation` are CI jobs;
`qualification` runs on demand and is outside the pull-request gate.
```

- Replace line 18 with:

```markdown
| qualification | checked-in derived qualification results whose input digest must match the current generators and configuration; run on demand | set by the run |
```

- Replace lines 24-26 with:

```markdown
the first segment of its path: `tests/<tier>/...`, where the directory name
uses underscores (`environment_generation` for the environment-generation
tier). Below that tier the path mirrors `src/robot_cleaner/`, which
the conventions (`../docs-conventions.md#epics-and-features`) require. A
directory move never changes a test's tier.
```

- In the definition of "phase" (lines 69-73), say which invocation supplies the
  30-second limit, or state that the local pre-commit hook runs at the
  `pyproject.toml` default of 300 seconds.

Confidence: high

### GA-5 · The infrastructure ADR still decides Salad self-hosted runners while the docs and CI run on GitHub-hosted machines

Class: OPEN
Where: docs/infrastructure/ADR.md:27
Claim:
> **Decided:** GitHub Actions is the only scheduler; persistent Salad instances
> register as repository runners in two blue-green slots of two core and two burst
> runners, at most six replicas.

Problem: `ADR 02` is only "superseded in part" by `04`, and that supersession
covers R2 transport, not the runner fleet. `ci-cd.md:3` says "GitHub Actions on
GitHub-hosted `ubuntu-latest` machines. There is no runner pool", `compute.md:3-4`
repeats "There is no runner pool, no dispatch program", and `ci.yml:18` is
`runs-on: ubuntu-latest`. No tracked file outside `docs/` mentions Salad. The
conventions require a superseded entry to gain its supersession date in place
(`docs-conventions.md:446-449`), so the ADR currently states a decision that the
rest of the documentation contradicts.

Evidence: read `docs/infrastructure/ADR.md:1-71`, `compute.md:1-17`,
`ci-cd.md:1-10`, `ci.yml:12-30`; `rg -i salad` outside `docs/` returned nothing.

Fix: options.
- (a) Add `### 05. CI runs on GitHub-hosted runners` (decided: no runner fleet,
  no OVH administration token, GitHub owns scheduling and cleanup) and append to
  `02`: `Superseded 2026-10-31 by 05 (`#05-ci-runs-on-github-hosted-runners`).`
- (b) Extend the existing `02` supersession note to cover the runner fleet as
  well as R2.

Recommendation: (a). It records the new rule and leaves `02`'s history readable,
which is what the conventions require. `02`'s "temporary regression" (the
administration token) is also gone, so the new entry should say so explicitly.
Confidence: high

### GA-6 · The data-model index omits five published control-loop models that its owner document defines

Class: BUG
Where: docs/general-architecture/data-models.md:59
Claim:
> | `PolicyObservation`, `ChannelState`, `ObservationChannelReason` | what the policy sees, including what it cannot | runtime (`../runtime/features/control-loop/data-models.md`) |

Problem: `docs/runtime/features/control-loop/contract.md` publishes
`ObservationIdentity`, `CameraCalibration`, `ObservationChannel`,
`SensorChannelCapture`, `MeasuredRobotState`, and `SensorCaptureStatus` to "the
policy epic and the evaluation epic". The owner document
`docs/runtime/features/control-loop/data-models.md` defines all six (lines 33-64,
and `SensorCaptureStatus` under `## Enums`). The index lists only
`PolicyObservation`, `ChannelState`, and `ObservationChannelReason`, so a consumer
looking up who owns the channel identity or the measured robot state finds
nothing. The conventions require the index to list every published data model
with its owner (`docs-conventions.md:161-163`).

Evidence: read `control-loop/contract.md:1-20`,
`control-loop/data-models.md:1-100`, `data-models.md:44-61`.

Fix: insert one row after line 59:

```markdown
| `PolicyObservation`, `ChannelState`, `ObservationChannelReason` | what the policy sees, including what it cannot | runtime (`../runtime/features/control-loop/data-models.md`) |
| `ObservationIdentity`, `CameraCalibration`, `ObservationChannel`, `SensorChannelCapture`, `MeasuredRobotState`, `SensorCaptureStatus` | the channel identity, calibration, measured values, and capture outcome | runtime (`../runtime/features/control-loop/data-models.md`) |
```
Confidence: high

### GA-7 · The general-architecture ledger keeps a row whose file was deleted two commits before the map landed

Class: BUG
Where: docs/general-architecture/todo.md:9
Claim:
> | The held-back refactor document | Delete `plans/oct-29/python-package-hierarchy-refactor.md` once the module inventory it carries has been used to write the move map. | The package restructure |

Problem: the file does not exist. Git shows commit `3da96871` ("plans: delete the
package-hierarchy inventory the map consumed") removed it, and the map it fed now
has 266 code rows (209 decided, 57 proposed). The condition in the row is
satisfied and the file is already gone, so the row is a completed action that the
conventions say to delete (`docs-conventions.md:633-639`).

Evidence: `ls plans/oct-29/` (no such file); `git log --all --
plans/oct-29/python-package-hierarchy-refactor.md` (deletion commit); parsed
`scripts/development/package_structure/move-map.json` (266 rows).

Fix: delete line 9.
Confidence: high

### GA-8 · `todo/README.md` points at decisions that `todo/ADR.md` does not contain

Class: OPEN
Where: docs/todo/README.md:18
Claim:
> The decisions behind this convention are in ADR.md (`ADR.md`).

Problem: `docs/todo/ADR.md` is five lines: an H1 and an intro sentence. It has no
`### NN.` entry, so it records no decision. The structure check only requires the
file to exist (`check_docs_structure.py:225-242`), so it cannot catch the empty
content. A reader following the pointer learns nothing, and the ledger rules
(one table; a done row is deleted; the narrowest owner; debt with no owner gets a
document here) live only in prose in `README.md` and `docs-conventions.md`.

Evidence: read `docs/todo/ADR.md` (5 lines, no `###`); read
`docs/todo/README.md:1-40`; read `check_docs_structure.py:225-242`.

Fix: options.
- (a) Write the ledger decisions as entries, for example: "A ledger is one table
  and a done row is deleted", "an action lives with its narrowest owner", "the
  central directory indexes and holds no actions", "debt with no owner gets its
  own document here". Each needs `**Decided:**`, `**Why:**`, `**Rejected:**`, and
  a date.
- (b) Delete `docs/todo/ADR.md` and the sentence, and remove `todo` from
  `DECIDING_AREAS` in `check_docs_structure.py:46`.

Recommendation: (a). The rules are already settled; recording them gives the
convention one home and makes the pointer true. (b) would also require changing
the area set, which is a tree decision.
Confidence: high

### GA-9 · `assets.md` claims three R2 locks; two are tracked and the vegetation prepare step writes no lock

Class: OPEN
Where: docs/infrastructure/assets.md:44
Claim:
> Three locks exist: the imported catalog, the residential texture derivatives,
> and the vegetation catalog.

Problem: `config/assets/locks/` holds two lock manifests:
`m8-o8-development-v1.json` (the imported catalog, 84 objects) and
`m8-residential-textures-development-v1.json`. There is no vegetation lock.
`scripts/assets/prepare_vegetation_catalog.py` writes a catalog JSON to
`artifacts/milestone-8/o7-imported-vegetation-catalog/`, not an R2 lock, and
`config/procedural-environments/m8-o7-imported-vegetation-v2.json` is a source
manifest (`schema_version`, `catalog_revision`, `source_resolution`, `assets`),
not a lock (no `store`, `logical_root`, or `objects`). The page says a lock is a
tracked file with bytes and SHA-256 per blob, so the vegetation family has no
lock in the sense the page defines.

Evidence: `ls config/assets/locks/`; parsed both lock files (keys
`schema_version`, `store`, `logical_root`, `objects`); parsed the vegetation
manifest (different schema); read `prepare_vegetation_catalog.py`.

Fix: options.
- (a) If the vegetation family is meant to be shared through the store, publish
  its lock (a build action) so three locks exist.
- (b) If it is fetched at prepare time from its CC0 sources, change the sentence
  to "Two locks exist: the imported catalog and the residential texture
  derivatives", and say the vegetation catalog is prepared from its source
  manifest rather than stored.

Recommendation: (b) unless the owner wants the vegetation blobs shared across
worktrees; in that case (a) and the lock is the deliverable. Either way the
inventory sentence must match what is tracked.
Confidence: high

### GA-10 · `file-trees.md` omits five existing documents and directories, including a research subtree three canonical documents link to

Class: BUG
Where: docs/general-architecture/file-trees.md:133
Claim:
> `verification.md`, and `ci-cd.md`. `infrastructure/` holds `README.md`,
> `ADR.md`, `compute.md`, `assets.md`, and `rendering.md`. `hardware/` holds
> `images/`, and `research/base-internal-mass-layout/`. `reference/` holds
> `README.md`, `ADR.md`, and `procedural-environments/`. `todo/` holds
> `README.md` and `ADR.md`; the feature actions live beside their features.

Problem: four existing files and one directory are missing from the one map the
conventions say names every directory and the documents it holds:
`docs/infrastructure/todo.md`, `docs/hardware/todo.md`,
`docs/todo/implementation-naming.md` (indexed by `todo/README.md:40`), and
`docs/hardware/research/mast-reach-limits/` (linked from `prd.md:526`,
`hardware/README.md:55`, `hardware/stability.md:256`, `hardware/mechanism.md:74`,
and `hardware/ADR.md:121`). The general-architecture list already includes
`todo.md`, so the omission is inconsistent rather than a rule. The epic document
tables (`:96-104`) also omit each epic's `todo.md`.

Evidence: `find docs -name todo.md`; `ls docs/hardware/research` (two
subtrees); `rg mast-reach-limits docs`; read `file-trees.md:131-140` and
`todo/README.md:20-40`.

Fix: exact edits.
- Replace lines 133-138 with:
  `\`verification.md\`, and \`ci-cd.md\`. \`infrastructure/\` holds \`README.md\`,`
  `\`ADR.md\`, \`compute.md\`, \`assets.md\`, \`rendering.md\`, and \`todo.md\`. \`hardware/\``
  `holds \`README.md\`, \`ADR.md\`, \`architecture.md\`, \`mechanism.md\`, \`stability.md\`,`
  `\`images/\`, \`research/base-internal-mass-layout/\`, and`
  `\`research/mast-reach-limits/\`. \`reference/\` holds \`README.md\`, \`ADR.md\`, and`
  `\`procedural-environments/\`. \`todo/\` holds \`README.md\`, \`ADR.md\`, and`
  `\`implementation-naming.md\`; the feature actions live beside their features.`
- After line 110 ("describes how they fit together and links to them."), add:
  "Each epic's open work is its `todo.md`, indexed by
  the todo index (`../todo/README.md`)."
Confidence: high

### GA-11 · `record-readers.md` says three stores and three paths; the code enforces four roots, and the "training pair" is not stored

Class: BUG
Where: docs/general-architecture/record-readers.md:20
Claim:
> **Three readers, three stores.** The separation is physical: three types, three
> paths, and three serializers.

Problem: `episode_storage.py` requires four distinct roots
(`EpisodeStorageLayout.require_distinct_roots`: `policy_root`, `training_root`,
`evaluator_root`, `trace_root`) and `SeparatedEpisodeStores` constructs four
stores: `PolicyObservationStore`, `TrainingTruthStore`, `EvaluatorTruthStore`,
and `RawTraceStore`. `tests/general/simulation/test_separated_episode_storage.py:94`
asserts that two roots that resolve to the same path are refused with
`ROOTS_NOT_PHYSICALLY_SEPARATE`. A reader implementing "three paths" would fail
that test. Separately, line 5 lists "the training pair" as a stored result, but
the pair is the authorized join (`AuthorizedTrainingPair`, constructed by
`AuthorizedTrainingReader.read`); the stored record is `TrainingTruthRecord`, and
the evaluator's is `EvaluatorTruthRecord`.

Evidence: read `src/robot_cleaner/simulation/evaluation/episode_storage.py:27-49`,
`:95-210`, `:318-326`; read `evaluation/evidence/truth.py:23-90`; read
`test_separated_episode_storage.py:80-100`.

Fix: two edits.
- Replace lines 5-6:
  old:
  `record, the policy observation record, the training pair, and the evaluator`
  `record. The reader owns the type, its storage, and its serializer, because an`
  new:
  `record, the policy observation record, the training truth record, and the`
  `evaluator truth record. The reader owns the type, its storage, and its`
  `serializer, because an`
- Replace lines 20-21:
  old:
  `**Three readers, three stores.** The separation is physical: three types, three`
  `paths, and three serializers. It is not one type with a field that`
  new:
  `**Three readers, four stores.** The separation is physical: three reader`
  `types, three reader paths, three serializers, and the append-only episode`
  `trace in its own fourth root. It is not one type with a field that`
Confidence: high

### GA-12 · Eight move-map test rows are blocked on an owner decision the map does not declare, and `development-context.md` says nothing is blocked

Class: OPEN
Where: docs/development-context.md:32
Claim:
> map landed: 209 of 266 rows are decided, 57 are proposed for the owner's review,
> none is blocked, and no move has started.

Problem: the `tests` section of
`scripts/development/package_structure/move-map.json` has 100 rows, of which 80
are proposed, 12 decided, and 8 `blocked`. Each blocked row names a
`blocked_by` (`evaluation-feature-name`, `policy-feature-name`,
`runtime-feature-name`, `shared-names-root`) that is absent from
`owner_decisions`, which is `[]`. The map's own convention says "blocked: an
owner decision below is open, and candidates hold each option"
(`move-map.json:9`), and `move_map.py:695-697` would flag an unknown decision,
but `move_map.py check` validates only `rows`, not `tests`, so it reports
"0 violations". The blockers also look stale: the candidates ask
`evaluation/features/job_records` vs `evidence`,
`runtime/features/command_authorization` vs `authority`, and
`policy/features/window_order` vs `job_sequencing`, while the canonical tree
already fixes `job-records`, `command-authorization`, and `window-order`
(`file-trees.md:52-54`). A reader of `development-context.md` is told the map has
nothing blocked and will not ask about the eight rows.

Evidence: parsed `move-map.json` (`rows`: 266, 209/57; `tests`: 100,
12/80/8; `owner_decisions`: []); read `move_map.py:690-720`; ran
`move_map.py check` ("266 rows, 266 modules, 0 violations"); read
`file-trees.md:49-55`.

Fix: options.
- (a) Resolve the eight candidates to the names the docs already fix, set the
  destinations, and change the status to decided. Then extend `move_map.py check`
  to validate the `tests` section so a dangling `blocked_by` cannot recur.
- (b) Keep them blocked, add the four decisions to `owner_decisions`, and mention
  the eight blocked test rows in `development-context.md`.

Recommendation: (a) plus the validator extension. The docs, not the map, name the
features; the map is supposed to follow the docs. If the owner has not actually
settled `shared-names-root`, (b) is the honest record for that one row.
Confidence: high

### GA-13 · Eighteen index rows link to owner documents that never name the data model

Class: OPEN
Where: docs/general-architecture/data-models.md:74
Claim:
> | `PredictionRequest` | the question the policy asks an origin | policy (`../policy/architecture.md`) |
> | `ProviderKind` | what produced one prediction | policy (`../policy/architecture.md`) |

Problem: the index's promise is "The index answers 'who owns this name'. The
owning document holds the fields", but 18 names are absent from the document the
row links to: `EventName`, `RuntimeFault`, `CleaningFault`
(`runtime/architecture.md`); `PredictionRequest`, `ProviderKind`
(`policy/architecture.md` names neither); `ArtifactReference`
(`simulation/steps/io-contracts.md`); `UsdStageSidecar`
(`simulation/architecture.md`); `InteractionRole`
(`simulation/scene/architecture.md`); `JobEvaluation`, `ExperimentResultRecord`,
`ExperimentProvenance`, `CapabilityAssessment`, `PolicyDecisionEffect`,
`AuthorizationEvaluation` (`job-records/data-models.md` uses prose headings such
as "Job record"); and `QualificationResult`, `QualificationSummary`,
`PopulationCatalog`, `PopulationReservation`
(`policy-qualification/data-models.md` defines "Policy qualification result" and
"Manifest reservation" under other names). For `PredictionRequest` the only
canonical definition is `policy/ADR.md`; for `ProviderKind` the glossary's
`In code:` points at `evaluation/evidence/policy_evidence.py`, so the index's
owner (policy) and the code's producer disagree.

Evidence: parsed every row of `data-models.md` with a script, resolved each
relative link, and grepped for the model name; read
`job-records/contract.md`, `control-loop/contract.md`, `policy/ADR.md:1-50`,
`glossary.md:550-560`, `:975-990`.

Fix: options.
- (a) Name each model in its owner document's `###` heading and field table, and
  repoint `PredictionRequest` to `policy/ADR.md` until the feature document
  exists. This follows "the narrowest owner" and the naming rule
  (`docs-conventions.md:508-545`).
- (b) Leave the owner documents as prose and change the index to link the
  section anchors (`job-records/data-models.md#job-record`, etc.). This weakens
  the "one name" rule but keeps the index navigable.
- (c) Decide `ProviderKind`'s producer first (policy or evaluation) before
  repointing its row.

Recommendation: (a), with (c) as a prerequisite for `ProviderKind`. A row that
links to a document that never says the name is not an index.
Confidence: medium

### GA-14 · `assets.md` omits the `fetch-o8-catalog` subcommand

Class: BUG
Where: docs/infrastructure/assets.md:61
Claim:
> | `fetch` | fetch and hash-check a lock into the shared ignored cache |
> | `fetch <lock> <directory>` | fetch a lock into an explicit ignored directory |

Problem: `scripts/assets/asset_store.py:107-112` defines a fifth subcommand,
`fetch-o8-catalog`, with `manifest`, optional `output_root`, and `--profile`.
The page says "Every subcommand runs as ... `asset_store.py <subcommand>`" and
then lists four, so a reader cannot discover the O8 materialization path through
this page. The `--help` output confirms the five parsers:
`publish-tree`, `publish-o8-catalog`, `verify`, `fetch`, `fetch-o8-catalog`.

Evidence: read `scripts/assets/asset_store.py:78-230`; ran
`asset_store.py --help`.

Fix: insert a row after line 64:
old:
`| \`fetch <lock> <directory>\` | fetch a lock into an explicit ignored directory |`
new:
`| \`fetch <lock> <directory>\` | fetch a lock into an explicit ignored directory |`
`| \`fetch-o8-catalog\` | materialize the imported catalog with portable paths at an explicit profile |`
Confidence: high

### GA-15 · `file-trees.md` puts `shared/` in the closed epic table and then says it is not an epic

Class: OPEN
Where: docs/general-architecture/file-trees.md:55
Claim:
> | `shared/` | geometry primitives, units, seeds, step index | none | none |

Problem: the table is headed `### Epics` and the surrounding text says "The list
of epics is closed. Adding, removing, or nesting an epic is an entry in the
general architecture decisions" (`:69-70`). Five lines later the same document
says "`shared/` is not an epic and has no `infrastructure/`" (`:67`).
`check_docs_structure.py:41` puts `shared` in `EPICS`, but `_epic_readmes`
excludes it from the `## Closes when` requirement, so the gate also treats it as
neither. A reader cannot tell whether `shared/` is subject to the epic rules,
including the ADR entry for changing the list.

Evidence: read `file-trees.md:47-70`; read
`check_docs_structure.py:27-46`, `:166-180`; read `docs/shared/README.md` ("no
exit condition") and `docs/shared/geometry/README.md` ("a directory with a
`README.md`, not a feature").

Fix: options.
- (a) Keep the rule and move `shared/` out of the Epics table, adding after the
  table: "`shared/` is the shared root, not an epic: it has no exit condition, no
  `infrastructure/`, and no `ADR.md`."
- (b) Declare `shared/` an epic in its own right and give it `## Closes when` and
  `## Read next`; this conflicts with "nothing here has an exit condition".

Recommendation: (a). It matches `shared/README.md`, the import table in
`docs-conventions.md:121-129`, and the check's exemption; the table can say
"`shared/` (the shared root, not an epic)" or drop the row and keep the
paragraph.
Confidence: medium
