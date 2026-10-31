# Simulation core audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 9 mechanical findings and 6 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Audit: simulation core (epic prefix SIM)

Scope: `docs/simulation/{README,architecture,ADR,backend-mujoco,todo}.md`,
`docs/simulation/simulation-loop/`, `docs/simulation/steps/`,
`docs/simulation/experiments/`. Cross-checked against
`src/robot_cleaner/simulation/`, `src/robot_cleaner/scene/model/`,
`scripts/environment/`, `scripts/benchmarks/mujoco/`,
`tests/{general/simulation,environment_generation}/`, `config/`,
`pyproject.toml`, `uv.lock`.

Checks that pass and produced no finding: `check_docs_structure.py` and
`rumdl check docs/simulation` are clean (all relative links and anchors
resolve); every test name quoted in `steps/testing/*.md` exists except the
records marked Planned; `mujoco==3.17.0` is a real release (2026-10-22), so the
pin, the benchmark configuration, and the install command are valid; the
`tests/mujoco/` tier and the MuJoCo package are legitimately absent and are
covered by `docs/simulation/todo.md`, so their absence is not reported.

---

### SIM-1 · The ground-authority invariant names a declaration no data model has
Class: OPEN
Where: docs/simulation/steps/io-contracts.md:46-49
Claim: "The scene object declares its terrain-region membership, and the
exporter, the physics builder, the loader, and the validator read that
declaration, so no two builders can alias a different set."
Problem: There is no terrain-region field on `SceneObject` or
`ResidentialSceneSpec`, and no data model in this area document one. Membership
is expressed only by milestone-scoped hardcoded id sets in the OpenUSD exporter,
which the loader imports. So the invariant's promise — one declaration that four
readers share — has no home, and two builders already alias different sets: the
Genesis loader aliases `O6_TERRAIN_BOUND_SURFACE_IDS`, the benchmark builder
aliases nothing, which is the "lips" failure in the benchmark and the reason
`docs/simulation/todo.md:12` says "build it from the terrain-region
declaration". That todo action cannot be executed until the declaration is
coined.
Evidence: `SceneObject` fields (`src/robot_cleaner/scene/model/residential/environment.py:504-521`)
have no region field; `rg terrain_region src/` returns nothing;
`O5_TERRAIN_BOUND_SURFACE_IDS` and `O6_TERRAIN_BOUND_SURFACE_IDS` are frozensets
in `simulation/openusd/{front_garden_access,backyard_access}.py`;
`simulation/genesis/environment/loading.py:195,319,494` intersect the hardcoded
`O6_` set; `scripts/benchmarks/mujoco/residential_scene.py:72-99` maps every
object to a body.
Fix (options):
(a) coin the field — e.g. `SceneObject.terrain_region: TerrainRegionId | None`,
publish it in the scene feature's `data-models.md`, and delete the milestone
frozensets; then the todo row and the benchmark builder become implementable;
(b) restate the invariant as "the generator's terrain-region id set is published
by the specification" and name that model, if the owner does not want a
per-object field.
Recommendation: (a). The invariant is the epic's core ground claim and the
benchmark already shows two builders disagreeing, which is exactly what it says
cannot happen.
Confidence: high

---

### SIM-2 · The headline benchmark range mixes a drive number into a brush-contact claim
Class: BUG
Where: docs/simulation/ADR.md:66 (also ADR.md:131-132, ADR.md:176-177,
docs/simulation/backend-mujoco.md:57, :94)
Claim: "MuJoCo compiled the same scenes in 4.4-7.4 ms and stepped at 4.5-15x
real time with the brush in contact"
Problem: The recorded output has no 15x brush-contact measurement. Clean (brush
on glass) runs 4.5x at 2 ms, 7.6x at 3.3 ms, 11.9x at 5 ms; 15.2x is the
*drive* rate at 5 ms, and 19.9x driving is in the synthetic sweep. ADR 09 makes
it worse by attributing the range to the five-`2 ms`-substep design, where the
measured clean rate is 4.5x. The numbers are copied into three decisions and two
sections of the backend document instead of being linked, which is the failure
the experiments README forbids.
Evidence:
`experiments/2026-10-29-mujoco-cpu-benchmark.md:166-171` (seed 801: clean 4.5 /
7.6 / 11.9, drive 6.2 / 10.5 / 15.2); `:184-190` (synthetic); `:127-130`.
`docs/development-context.md:63-65` repeats the same range (outside this area,
fix with the same edit).
Fix:
`ADR.md:66` old "stepped at 4.5-15x real time with the brush in contact, in about 129 MB"
→ "stepped at 4.5 to 11.9x real time with the brush in contact and 6.2 to 15.2x driving, in about 129 MB"
`ADR.md:131-132` old "compiles them in `7.4 ms` while stepping `4.5` to `15`\ntimes real time with the brush in contact"
→ "compiles them in `7.4 ms` while stepping `4.5` to `11.9`\ntimes real time with the brush in contact and `6.2` to `15.2` times real time\ndriving"
`ADR.md:176-177` old "and measured `4.5` to `15` times\nreal time with the brush in contact."
→ "and measured `4.5` to `11.9` times\nreal time with the brush in contact across its `2`, `3.3`, and `5 ms`\ntimesteps."
`backend-mujoco.md:57-58` old "benchmark measured 4.5 to 15 times real time with the brush in contact at 2,\n3.3, and 5 ms steps"
→ "benchmark measured 4.5 to 11.9 times real time with the brush in contact,\nand 6.2 to 15.2 driving, at 2, 3.3, and 5 ms steps"
`backend-mujoco.md:94-95` old "stepped at 4.5 to 15 times real time with the brush\nin contact, in about 129 MB"
→ "stepped at 4.5 to 11.9 times real time with the brush\nin contact and 6.2 to 15.2 driving, in about 129 MB"
Confidence: high

---

### SIM-3 · The authoritative spawn invariant forbids what the step, the code, and two tests allow
Class: BUG
Where: docs/simulation/steps/io-contracts.md:66-67
Claim: "**The spawn is read, never chosen.** Loading uses the manifest's default
spawn candidate and fails on any other id; it never searches for a workable
pose."
Problem: `io-contracts.md` is declared authoritative, and on this point it is
the outlier. The loading Step document accepts "an optional requested spawn
candidate id", the end-to-end table says the step validates "the requested
spawn", `RegisteredEnvironmentFactory.validate` resolves
`request.requested_spawn_candidate_id or registered.default_spawn_candidate_id`,
and a test asserts that an unqualified requested id is refused while a
qualified non-default id would be accepted. As written, the invariant says a
request for any non-default id must fail, which is neither the design nor the
code.
Evidence: `steps/02-loading.md:34-36,108-113`; `steps/00-end-to-end.md:42`;
`src/robot_cleaner/simulation/environment/factory.py:463-473`;
`tests/general/simulation/test_environment_factory.py:487-508`.
Fix: old →
"- **The spawn is read, never chosen.** Loading uses the requested spawn
  candidate when the request names one and the manifest's default otherwise,
  fails on any id the manifest does not list as qualified, and never searches
  for a workable pose."
Confidence: high

---

### SIM-4 · The loading stage's `## Fail` codes do not match the validator's codes
Class: BUG
Where: docs/simulation/steps/02-loading.md:149-154
Claim: "An unreadable registration, or one that does not name the requested
manifest, raises `NEUTRAL_MANIFEST_MISMATCH`. A spawn id that the manifest's
access plan does not list raises `LOAD_SPAWN_NOT_ADMITTED`"
Problem: Three defects in the failure contract. (1) A registration that does not
name the requested manifest raises `NEUTRAL_MANIFEST_NOT_REGISTERED`, not
`NEUTRAL_MANIFEST_MISMATCH` (which fires for an unreadable registration or an
invalid neutral manifest). (2) An unqualified spawn on the validation path
raises `UNKNOWN_OR_INCOMPATIBLE_SPAWN`; `LOAD_SPAWN_NOT_ADMITTED` is the loader's
second name for the same refusal, which makes one concept two codes — the
homonym the docs conventions forbid. (3) The section omits codes that fire on
this path: `SIDECAR_MISMATCH`, `SPAWN_SOURCE_MISMATCH`, `ASSET_CLOSURE_MISMATCH`
(until ADR 10 lands), and the loader's `LOAD_SENSOR_RIG_REVISION_MISMATCH` and
`LOAD_ROBOT_ENTITY_KIND_MISMATCH`.
Evidence: `factory.py:131-140,443-473`; `residential/source.py:108-118,124-133`;
`genesis/environment/loading.py:205,209,211,443-454`;
`tests/environment_generation/test_residential_environment_source.py:88-136`;
`tests/general/simulation/test_environment_factory.py:487-508` (the only spawn
test asserts `UNKNOWN_OR_INCOMPATIBLE_SPAWN`).
Fix:
`02-loading.md:149-150` old "An unreadable registration, or one that does not name the requested\n  manifest, raises `NEUTRAL_MANIFEST_MISMATCH`."
→ "An unreadable or invalid registration or neutral manifest raises
  `NEUTRAL_MANIFEST_MISMATCH`; a missing, changed, or unregistered neutral
  manifest raises `NEUTRAL_MANIFEST_NOT_REGISTERED`."
`02-loading.md:151-154` old "A spawn id that the manifest's access plan does not list raises\n  `LOAD_SPAWN_NOT_ADMITTED`; a listed spawn whose recorded frame the builder\n  cannot resolve raises `LOAD_SPAWN_SOURCE_MISMATCH`. Both are refused before\n  the scene is created."
→ "A spawn id that the manifest's access plan does not list raises
  `UNKNOWN_OR_INCOMPATIBLE_SPAWN`; a serialized registration whose spawn list
  the manifest does not derive raises `SPAWN_SOURCE_MISMATCH`; a listed spawn
  whose recorded frame the builder cannot resolve raises
  `LOAD_SPAWN_SOURCE_MISMATCH`. All three are refused before the scene is
  created."
Add after the sidecar sentence: "A sidecar artifact or schema that differs from
  the registration raises `SIDECAR_MISMATCH`."
Confidence: medium (the surviving spawn code is a naming decision; ADR 08's
"one call" implies the validator's name, so `LOAD_SPAWN_NOT_ADMITTED` should be
deleted in the same change the `steps/todo.md` row already tracks)

---

### SIM-5 · The loading test mirror asserts a case and codes that its module never produces
Class: BUG
Where: docs/simulation/steps/testing/02-loading.md:69-77
Claim: "the unlisted spawn, the revision disagreement, and the changed bytes
each fail with `LOAD_SPAWN_NOT_ADMITTED`, `UNSUPPORTED_REVISIONS`, or
`NEUTRAL_MANIFEST_MISMATCH` before any loader runs."
Problem: The named module raises none of those for those cases. It has no
"request a spawn id the access plan does not list" case; what it tests is a
spawn id *added to the serialized registration*, refused with
`SPAWN_SOURCE_MISMATCH`. Changed neutral-manifest bytes are refused with
`NEUTRAL_MANIFEST_NOT_REGISTERED`. And `LOAD_SPAWN_NOT_ADMITTED` is a loader
code, so it cannot fire "before any loader runs", which is what the same
sentence claims. The doc describes the intended failure shape, not the test that
exists, so a reader cannot find the case.
Evidence:
`tests/environment_generation/test_residential_environment_source.py:53,88-101,104-122,125-136`;
`genesis/environment/loading.py:444`.
Fix:
Exercise old "Validate the exact scene artifacts, then request a spawn id the manifest's\naccess plan does not list, change the revision set, and change a file's bytes."
→ "Validate the exact scene artifacts, then add a spawn id the manifest does not
derive, change the revision set, and change a file's bytes."
Verify old block (lines 74-77) →
"`tests/environment_generation/test_residential_environment_source.py` — the
exact scene artifacts are accepted; the added spawn id fails with
`SPAWN_SOURCE_MISMATCH`; the revision disagreement fails with
`UNSUPPORTED_REVISIONS`; and changed manifest bytes fail with
`NEUTRAL_MANIFEST_NOT_REGISTERED`, each before any loader runs."
Confidence: high

---

### SIM-6 · The loading stage states the Genesis substep count as the P0 step
Class: BUG
Where: docs/simulation/steps/02-loading.md:176-179
Claim: "In the residential scene the step is `0.01 s` with three solver substeps
and the reset settles for `1.5 s`."
Problem: Three solver substeps is the frozen Genesis scene
(`RESIDENTIAL_SOLVER_SUBSTEPS = 3`). The P0 backend this step hands over to takes
five `2 ms` substeps under the same tick, per ADR 09 and `timing.md`. As written,
the loading stage tells a MuJoCo reader that its scene steps three times, and it
is the only place in the area that contradicts the ADR.
Evidence: `genesis/environment/residential_physics.py:4-6`;
`ADR.md:168-172`; `simulation-loop/timing.md:16-20`;
`genesis/environment/loading.py:178,285,292`.
Fix: old →
"Binding a load result to the runtime gives an `EnvironmentSession`, which
resets, observes, steps, and executes actuator commands. Every backend runs the
`0.01 s` control tick of timing (`../simulation-loop/timing.md`): the P0 backend
takes five `2 ms` substeps inside it, and the frozen Genesis scene takes three
`3.33 ms` substeps and settles for `1.5 s` after reset."
Confidence: high

---

### SIM-7 · Assembly says it writes five files and its table lists four
Class: BUG
Where: docs/simulation/steps/01-assembly.md:10 (also :116)
Claim: "writes the five files that every later step reads" / "The five stored
scene artifacts above"
Problem: The `## Persist` table has four rows (manifest, stage, sidecar,
registration) and the `01c`/`01d` sub-step rows agree with four. The count came
from the era when `asset-closure.json` was written, which ADR 10 has decided
away. A reader counting the table, or counting the decided scene (three files
plus a registration), gets four either way; "five" is a leftover that hides
whether the closure file is expected.
Evidence: `01-assembly.md:77-82` (four rows);
`steps/io-contracts.md:27-30`; `ADR.md:190-211`;
`simulation/openusd/residential_source.py:29-33,56` (the writer still emits
`asset-closure.json`, tracked for deletion by
`docs/simulation/scene/features/imported-assets/todo.md:8`).
Fix:
line 10 old "ground, and writes the five files that every later step reads."
→ "ground, and writes the scene artifacts and the registration that every later
step reads."
line 116 old "The five stored scene artifacts above, the `EnvironmentArtifactBundle`, the"
→ "The stored scene artifacts and registration above, the `EnvironmentArtifactBundle`, the"
Confidence: high

---

### SIM-8 · The authoritative sub-step table omits the step output and misassigns stored data
Class: BUG
Where: docs/simulation/steps/io-contracts.md:27-37
Claim: "| 01a generate | seed, ... | `ResidentialSceneSpec` | `residential-scene.json` |"
and the table ends at "| 02g bind and report | the whole assembly |
`ResidentialLoadResult` | `load-report.json` |"
Problem: Three defects in the file that is declared authoritative.
(1) The step contract says step 02 outputs `EnvironmentSession`, but no sub-step
produces it; `bind_loaded_residential_runtime` does, and it is named in
`02-loading.md` `## Do` step 4.
(2) `01a generate` cannot persist `residential-scene.json`:
`ResidentialSceneGenerator.generate` writes nothing and returns a model;
`write_development_residential_source` writes the manifest and the registration
in the 01d sub-step, which lists only `environment-registration.json`.
(3) 02a and 02b list `EnvironmentFactoryRejection` in the `Output` column, but a
rejection is an outcome that ends the step, not a data model crossing an edge,
and the table's own preamble says it holds the models that cross the edges.
Evidence: `02-loading.md:126-128`;
`genesis/environment/loading.py:276-299`;
`generation/site/generation.py:138-175` (no write);
`openusd/residential_source.py:34-85`;
`factory.py:152-159,477-485`.
Fix: replace the three affected rows and append the missing one —
"| 01a generate | seed, `ResidentialGenerationProfile`, frontage grade |
`ResidentialSceneSpec` | none; the specification is returned in memory |
| 01d write the scene artifacts | `ResidentialSceneSpec`, scene artifacts, and
revisions | `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` |
`residential-scene.json`, `environment-registration.json` |
| 02a hash the files | `EnvironmentArtifactBundle` | none; a rejection ends the
step | none |
| 02b check the sidecar | resolved-stage inventory, sidecar | none; a rejection
ends the step | none |
| 02g load and report | the whole assembly | `ResidentialLoadResult` |
`load-report.json` from the load invocation |
| 02h bind the session | `ResidentialLoadResult` | `EnvironmentSession` | none |"
Confidence: high

---

### SIM-9 · ADR 06 is neither implemented nor tracked, and ADR 07 has since made its premise false
Class: OPEN
Where: docs/simulation/ADR.md:102-113
Claim: "the sidecar fields `genesis_entity_name` and `genesis_locator` become
`entity_name` and `entity_locator`, without aliases."
Problem: The decision is not implemented and no ledger row owns it. The sidecar
model still declares `genesis_entity_name` and `genesis_locator`, and still
validates that the locator equals `genesis.entity:<semantic id>`. Meanwhile
ADR 06's **Why** — "the sidecar describes the rendering scene, not the
simulator" — was overtaken by ADR 07 and by the loader, which uses
`entry.genesis_locator` as the runtime locator. So the field now *is* a
simulator locator, and the rename may be the wrong decision rather than
unfinished work. Every other unimplemented decision in this area (03, 08, 10)
has an owning todo row; 06 has none.
Evidence: `simulation/evaluation/artifact_contracts.py:32-61` (fields and
validator); `genesis/geometry/loading.py:128`;
`genesis/environment/loading.py:543`; `genesis/geometry/parity.py:95-96,400-417`;
`rg -n "entity_name" docs --glob '*todo*'` returns nothing.
Fix (options):
(a) keep the decision: rename the two fields through the sidecar model, exporter,
parity, loader, and tests, and add a row to `docs/simulation/steps/todo.md`
naming those files;
(b) supersede ADR 06 in place (date added, no deletion) on the ground that ADR 07
made the sidecar the load-time semantic mapping, so a simulator-named locator is
honest, and add no rename work.
Recommendation: (b) first, because it is free and it removes a decision that no
longer matches the design; choose (a) only if the owner still wants the sidecar
free of backend names before a second backend exists.
Confidence: high (that it is unimplemented and untracked); medium (on which
resolution the owner wants)

---

### SIM-10 · Genesis is deleted on four different conditions, and the owner's answer is missing from two of them
Class: BUG
Where: docs/simulation/ADR.md:60-62 and docs/simulation/todo.md:10
Claim: "Genesis is frozen and removed once the cleaning and navigation reruns
pass" / "once the motion-backed reruns pass"
Problem: Four statements, three different conditions. ADR 03 and the todo say
reruns only; `backend-mujoco.md` and the ADR's own resolved question say the
scene loading stage, the policy observation binding, *and* the reruns. The
resolved question records that answer as the owner's on 2026-10-31, so ADR 03
and the ledger row are the stale pair — and ADR 03 then says "the simulation
todo holds those steps", which it does not. A reader planning removal from the
ledger would delete Genesis before the loading stage runs on MuJoCo.
Evidence: `ADR.md:60-62`; `ADR.md:236-243`; `backend-mujoco.md:101-103`;
`todo.md:10`; `steps/00-end-to-end.md` gains nothing from the earlier condition.
Fix:
`ADR.md:60-62` old "Genesis is frozen and removed once\nthe cleaning and navigation reruns pass; the simulation todo (`todo.md`) holds\nthose steps."
→ "Genesis is frozen and removed once the cleaning and navigation reruns pass,\nthe scene loading stage and the policy observation binding are re-proven on\nMuJoCo, and the removal steps in the simulation todo (`todo.md`) are closed\n(amended 2026-10-31)."
`todo.md:10` old "Delete the Genesis adapter, its invocations, its dependencies, and its scripts once the motion-backed reruns pass."
→ "Delete the Genesis adapter, its invocations, its dependencies, and its scripts once the motion-backed reruns, the scene loading stage, and the policy observation binding pass on MuJoCo."
Confidence: high

---

### SIM-11 · Genesis removal deletes the canonical URDF the MuJoCo backend loads
Class: OPEN
Where: docs/simulation/backend-mujoco.md:133-134 (and docs/simulation/todo.md:10)
Claim: "**Genesis removal.** Delete the adapter, its tests, its dependency, and
the scripts that only serve it."
Problem: The canonical robot description is
`src/robot_cleaner/simulation/genesis/assets/p0_robot.urdf` — inside the package
this step deletes. The MuJoCo backend loads exactly that file (ADR 03), the
benchmark hardcodes that path, and `hardware-definition/file-trees.md` owns the
file at that path. Nothing in the migration order or the ledger says the asset
directory is preserved or moved before step 6, so the removal step, taken
literally, leaves the P0 backend with no robot. The only row that mentions the
path is a naming rename blocked on the (unfinished) rename map, not a removal
precondition.
Evidence: `find` shows the single `p0_robot.urdf` there;
`backend-mujoco.md:16-24`; `ADR.md:49-53`;
`scripts/benchmarks/mujoco/synthetic_scene.py:20`;
`docs/simulation/hardware-definition/file-trees.md:7`;
`docs/todo/implementation-naming.md:18`.
Fix (options):
(a) add a row "The robot description" to `docs/simulation/todo.md` that moves
`p0_robot.urdf` (and any shared assets) to a backend-neutral path such as
`src/robot_cleaner/simulation/robot/description/` and updates the backend,
benchmark, hardware `file-trees.md`, and the rename map — with `Blocks: Genesis
removal`;
(b) delete only `simulation/genesis/{environment,runtime,geometry}` and keep
`genesis/assets/` — cheapest, but leaves a Genesis-named package in the tree
after Genesis is gone.
Recommendation: (a), and make it a `Blocks` cell on the Genesis-removal row so
the order cannot be run in the wrong sequence.
Confidence: high

---

### SIM-12 · The epic's published entry point has no name
Class: OPEN
Where: docs/simulation/simulation-loop/README.md:73-78
Claim: "One entry point, published by the simulation epic and called by
[the evaluation harness] once per manifest. A demo or a verification script
calls the same entry point; it does not copy the loop."
Problem: The section names neither a function nor a module, and neither does the
ledger row that builds it. The evaluation architecture defers to the same
unnamed thing ("it calls the simulation loop once per manifest with the frozen
candidate"), so the one published function of the epic — the one another epic
imports — cannot be written against, indexed in a `contract.md`, or counted by
the import rule. The docs conventions require a feature's published functions to
be named in its own documents before the code exists.
Evidence: `simulation-loop/README.md:73-78`; `docs/simulation/todo.md:14`
(no identifier); `docs/evaluation/architecture.md:88-93`.
Fix (options):
(a) coin it now: name one function and one module, e.g.
`run_episode(request: EpisodeRequest) -> EpisodeRecord` in
`src/robot_cleaner/simulation/simulation_loop.py`, add both to the glossary's
entry-point list, and use the name in this section, the todo row, and the
evaluation architecture;
(b) leave the name to the implementation — rejected by the conventions, and it
leaves `EpisodeRequest`/`EpisodeRecord` (also unnamed) to be invented at the
same time.
Recommendation: (a); the loop is the epic's only cross-epic entry point, so its
signature is exactly the thing another epic needs first.
Confidence: high

---

### SIM-13 · The planned loading test path mirrors nothing, and the tier it names is unsettled
Class: OPEN
Where: docs/simulation/steps/testing/02-loading.md:8-11 (also :114, :139, :173)
Claim: "the test module is planned and will live at
`tests/environment_generation/test_residential_load.py`, because it builds a
real scene and therefore belongs to the environment-generation tier."
Problem: The tier is argued for; the path is not. Below the tier segment the
path must mirror `src/robot_cleaner/`, so a test of the loading stage belongs
under `.../simulation/...`, not at the tier root. The named path also predates
the decision the todo takes elsewhere — "add a `tests/mujoco/` tier" — which
would move this test again. Four Planned references use the flat path, so the
test cannot be created without first deciding where it goes.
Evidence: `docs/docs-conventions.md:79-90` ("Below it the path is the source path
with `src/robot_cleaner/` dropped"); `docs/general-architecture/testing.md:24-27`;
`docs/simulation/todo.md:7` ("a `tests/mujoco/` tier").
Fix (options):
(a) keep the environment-generation tier and enumerate the mirrored path, e.g.
`tests/environment_generation/simulation/environment/test_residential_load.py`
(the module under test is `simulation/.../environment/loading.py`);
(b) add the MuJoCo tier to `docs/general-architecture/testing.md` first, then
write the path under it, e.g. `tests/mujoco/simulation/environment/test_loading.py`.
Recommendation: (b) if the MuJoCo tier is still intended, because writing the
test at (a) and moving it one batch later is the cost the mirror rule exists to
avoid; otherwise (a) and drop `tests/mujoco/` from the todo row.
Confidence: medium

---

### SIM-14 · The benchmark record carries later measurements and cannot be rerun for three of its tables
Class: OPEN
Where: docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md:198 (also
:229-232, :99-123, :319-325)
Claim: "Re-run on 2026-10-31 to answer whether the real scene's ground was a set
of boxes rather than the terrain" / "Every invocation prints its report as JSON
to standard output."
Problem: Two problems with reproducibility, which is this record's whole job.
(1) The file is named for 2026-10-29, but it contains measurements taken on
2026-10-31 and a re-inspection that changed a conclusion. The date in the name
is what fixes the hardware and package revision, so a later measurement inside it
inherits the wrong one.
(2) Three result tables have no runnable command: the "4 processes in parallel"
row (no launcher is shown), the heavy synthetic row (the commands pass no
`--prims/--meshes/--mesh-verts`), and the whole "What the ground costs" ablation
(`residential_scene.py` has no flag to remove ground slabs, resample the height
field, or swap in a plane, so it cannot be reproduced from this record at all).
(3) The Records section says the JSON reports were not committed, so the numbers
cannot be re-derived from stored output either.
Evidence: benchmark `## Commands` (`synthetic_scene.py` flags at
`scripts/benchmarks/mujoco/synthetic_scene.py:455-473`;
`residential_scene.py:231-245` has `--profile/--seed/--pane/--elevation/--press/
--timestep/--seconds/--json/--video`, no ablation flag); `rg "slab|resample"
scripts/benchmarks/mujoco/residential_scene.py` returns nothing.
Fix (options):
(a) split the 2026-10-31 work into
`experiments/2026-10-31-mujoco-ground-cost.md` (new record, its own hardware and
revision block), leaving the 2026-10-29 record to its own run;
(b) rename this file to 2026-10-31 and re-date the Genesis baseline — rejected,
because the contact numbers were not re-run;
and in either case add the missing commands and commit the JSON reports under
`artifacts/` (or state the exact ad-hoc edits the ablations used, so the table
can be rebuilt).
Recommendation: (a) plus committed reports; a measured table with no command and
no stored output is a claim, not an experiment.
Confidence: high

---

### SIM-15 · "`mujoco` is not a locked dependency" is false as written
Class: BUG
Where: docs/simulation/backend-mujoco.md:8-10
Claim: "`src/robot_cleaner/simulation/mujoco/` is absent, `mujoco` is not a
locked dependency, and every scene still runs on the frozen Genesis adapter."
Problem: `uv.lock` locks `mujoco 3.10.0` as a transitive of `genesis-world` in
the `sim` extra, so a reader who greps the lock finds MuJoCo installed and
reasonably concludes the backend is present. The intended meaning is that no
*mujoco pin is declared by this project*; the todo adds `mujoco==3.17.0`, which
will move the locked 3.10.0 that Genesis currently resolves against. Stating
that is more useful than a claim the lock contradicts.
Evidence: `uv.lock:1307` (`name = "mujoco"`, `version = "3.10.0"`) and
`uv.lock:683` (`genesis-world` depends on `mujoco`); `pyproject.toml:31-33`
(`sim = ["genesis-world==1.2.2"]`); no `mujoco` in `[project.dependencies]`.
Fix: old "absent, `mujoco` is not a locked dependency, and every scene still runs on the"
→ "absent, `mujoco` is not a declared project dependency (the lock holds it only
as a `genesis-world` transitive, at `3.10.0`), and every scene still runs on the"
Confidence: high
