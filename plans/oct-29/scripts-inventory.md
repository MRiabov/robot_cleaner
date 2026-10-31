# Scripts inventory (PR 2, scripts half)

Status: ephemeral plan artifact for the developer-loop PR 2 scripts workstream. Delete it with the batch; it is not a canonical document.

Status (2026-10-31): the `Justfile` is deleted. The *blocked* rows below are no
longer blocked by a recipe; they are re-judged under the rule above, and the
ones no document names are deleted in the scripts cleanup.

## Rule

A file under `scripts/` earns its place only by one of three claims: it **reproduces a named acceptance result or evidence artifact**, it **is a gate**, or it **is an operational tool that an owning document explains**. A shared helper is kept only while a kept entry point imports it. There is no line-count target.

A file is deleted only when all three claims fail **and** nothing imports or invokes it. Until the `Justfile` is deleted (PR 2's other half), a Justfile recipe is a live invocation, so those files are marked *blocked* rather than deleted: they are re-judged once the recipe is gone.

## Reference search

Each file was searched in `docs/`, `plans/`, the `Justfile`, `.github/workflows/`, `deploy/`, `config/`, `tests/`, `src/`, and `scripts/` for its exact path, its dotted module path (`scripts.<area>.<name>`), the `from scripts.<area> import <name>` form, and a bare `import <name>`. The verification after deletion repeats those searches over `src/`, `tests/`, `scripts/`, and `docs/`.

## Totals

- Before: **79** Python files, **18,107** lines (`find scripts -name '*.py' | wc -l` = 79).
- Deleted: **2** files, **383** lines.
- After: **77** files, **17,724** lines.
- Invoked by a Justfile recipe: **35** files, of which **21** are kept by nothing else.
- Kept but named by no owning document: **19** files.
- Moved to `scripts/verification/<epic>/.../<stage>/`: **0** files - see *Verification boundary* below.

## Inventory

### `assets/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/assets/asset_store.py` | 208 | Operation: publish, verify, fetch hash-locked assets from the R2 development asset store | docs/development/r2-asset-store.md; kept by [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store) | keep - protected: asset store survives (0003 in `infrastructure/ADR.md`); six `asset-store-*` Justfile recipes |
| `scripts/assets/export_blender_glb.py` | 202 | none - Blender-hosted one-off GLB exporter; nothing imports, invokes, or documents it | none | delete - dead by all three claims; named for deletion by the plan |
| `scripts/assets/prepare_imported_asset_catalog.py` | 126 | Operation: prepare the mixed-provider O8 catalog | none (Justfile recipe `prepare-m8-o8-imported-catalog`) | keep - protected: `prepare_*.py` re-judged after infrastructure/assets.md exists |
| `scripts/assets/prepare_polyhaven_catalog.py` | 32 | Operation: prepare the curated Poly Haven O8 catalog | none (Justfile recipe `prepare-m8-o8-polyhaven-catalog`) | keep - protected: `prepare_*.py` re-judged after infrastructure/assets.md exists |
| `scripts/assets/prepare_residential_textures.py` | 40 | Operation: prepare the residential PBR texture catalog | none (Justfile recipe `prepare-m8-residential-textures`) | keep - protected: `prepare_*.py` re-judged after infrastructure/assets.md exists |
| `scripts/assets/prepare_vegetation_catalog.py` | 32 | Operation: acquire and prepare the pinned CC0 O7 vegetation catalog | none (Justfile recipe `prepare-m8-o7-vegetation-catalog`) | keep - protected: `prepare_*.py` re-judged after infrastructure/assets.md exists |
| `scripts/assets/render_distributed_asset_catalog.py` | 63 | Reproduction: render one immutable O8 catalog without preparation | none | keep - blocked: Justfile recipe `render-m8-o8-imported-development`; needs an owning document |
| `scripts/assets/render_distributed_residential_textures.py` | 67 | Reproduction: render the M8 house with the locked development PBR pack | none | keep - blocked: Justfile recipe `render-m8-textured-development`; needs an owning document |

### `benchmarks/mujoco/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/benchmarks/mujoco/filament_video.py` | 168 | Reproduction: sustained Filament render cost on textured seed 801 | docs/development/mujoco-cpu-benchmark.md | keep - protected: MuJoCo benchmark evidence for [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| `scripts/benchmarks/mujoco/residential_scene.py` | 448 | Reproduction: MuJoCo CPU benchmark on a generated residential scene | docs/development/mujoco-cpu-benchmark.md | keep - protected: MuJoCo benchmark evidence for [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| `scripts/benchmarks/mujoco/synthetic_scene.py` | 520 | Reproduction: MuJoCo CPU benchmark on a synthetic residential-like scene | docs/development/mujoco-cpu-benchmark.md | keep - protected: MuJoCo benchmark evidence for [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| `scripts/benchmarks/mujoco/textured_scene.py` | 267 | Reproduction: MuJoCo classic-vs-Filament frame cost with PBR textures | docs/development/mujoco-cpu-benchmark.md | keep - protected: MuJoCo benchmark evidence for [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |
| `scripts/benchmarks/mujoco/video.py` | 104 | Helper: two-view MP4 recorder imported by `residential_scene.py` | docs/development/mujoco-cpu-benchmark.md (directory) | keep - protected: MuJoCo benchmark evidence for [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) |

### `development/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/development/benchmark_scene_content_cull.py` | 181 | none - one-off Genesis build-time measurement for the cull plan; nothing imports, invokes, or documents it | none (docs/development/genesis-scene-content-cull.md does not name it and is deleted by the docs cutover) | delete - dead by all three claims |
| `scripts/development/check_genesis_lifecycle.py` | 238 | Gate: static Genesis lifecycle and general-tier import boundary | docs/software/simulation/architecture.md | keep - blocked: Justfile recipe `check-genesis-lifecycle` and a ci.yml step; PR 1 deletes it with the Genesis tier |
| `scripts/development/check_python_file_size.py` | 79 | Gate: Python source file-size limits | docs/software/quality-standards.md | keep - gate; Justfile recipe `file-size` and the pre-commit hook move to a direct script call |
| `scripts/development/compute/ci_plan.py` | 94 | Operation: CI path routing and tier planning | none | keep - out of ownership; PR 3 deletes it with the planner |
| `scripts/development/compute/ci_shard.py` | 87 | Operation: CI tier sharding | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/command_policy.py` | 115 | Helper: worker command policy shared by the compute dispatchers | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/contracts.py` | 145 | Helper: compute-platform contract models | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/github_api.py` | 415 | Operation: GitHub runner API client for the self-hosted pool | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/github_dispatch.py` | 167 | Helper: GitHub dispatch client used by the two dispatchers | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/github_job.py` | 29 | Operation: workflow job entry point (`salad-manual.yml`) | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/main_health.py` | 407 | Operation: main-health report and watchdog job | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/object_store.py` | 132 | Operation: R2 CI source-overlay and artifact transport | docs/infrastructure/ADR.md#03 (as the transport this deletes) | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_api.py` | 467 | Operation: Salad container/queue/job API client | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_ci.py` | 150 | Operation: Salad-tier CI runner | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_contracts.py` | 151 | Helper: Salad dispatch contract models | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_dispatch.py` | 495 | Operation: dispatch one CI tier to Salad | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_pool.py` | 546 | Operation: reconcile and route the self-hosted runner pool | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_runner.py` | 152 | Operation: runner container bootstrap | none | keep - out of ownership; PR 3 deletes it (with `deploy/ci-salad-runner/`) |
| `scripts/development/compute/salad_session.py` | 765 | Operation: explicit Salad session start/status/stop with instance accounting | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_source.py` | 336 | Helper: deterministic source overlay for remote workers | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_state.py` | 79 | Helper: persisted dispatch state for the compute platform | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_worker.py` | 570 | Operation: single-slot remote worker execution | docs/development/tasks/salad-developer-compute.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/salad_worker_server.py` | 88 | Operation: worker HTTP entry point | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/test_planner.py` | 61 | Operation: test selection and duration planning | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/compute/tier_result.py` | 73 | Helper: tier result reporting for main-health | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/development_dispatch.py` | 658 | Operation: local validation dispatcher | none (AGENTS.md names the wrapper, not the script) | keep - out of ownership; PR 3 deletes it |
| `scripts/development/lightning_studio.py` | 787 | Operation: run recipes on a persistent Lightning Studio | docs/development/tasks/ci-lightning-overflow-runners.md | keep - out of ownership; PR 3 deletes it |
| `scripts/development/lightning_worktrees.py` | 582 | Helper: isolated worktrees for concurrent Studio requests | none | keep - out of ownership; PR 3 deletes it |
| `scripts/development/manage_genesis_cache.py` | 96 | Operation: bound the content-addressed Genesis CI scene cache | none (`.github/workflows/ci.yml` Genesis cache step) | keep - blocked: invoked by ci.yml and by tests/general/tooling/test_manage_genesis_cache.py, both PR 1's; PR 1 deletes it |
| `scripts/development/render_dispatch.py` | 416 | Operation: dispatch render recipes between local and remote workers | none (AGENTS.md names the wrapper, not the script) | keep - out of ownership; PR 3 deletes it |
| `scripts/development/source_safety.py` | 13 | Helper: forbidden credential-path policy for source transfer | none | keep - imported by compute/salad_source.py and lightning_studio.py and copied into the deploy image; dies with PR 3 |

### `environment/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/environment/ablate_residential_reset.py` | 229 | Reproduction: M9 stationary-reset static-collider ablation | none (Justfile recipe `ablate-m9-residential-reset`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/capture_controller_sensor_sequence.py` | 88 | Reproduction: calibrated controller-aligned sensor capture | none (Justfile recipe `render-m9-controller-sensor-sequence`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/capture_genesis_corpus.py` | 133 | Reproduction: real Genesis channels for an exact neutral corpus prefix | none (Justfile recipe `capture-m8-genesis-corpus`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/generate_neutral_corpus.py` | 64 | Reproduction: preregistered ENV-012 neutral corpus stage | none (Justfile recipe `synthesize-m8-neutral-corpus`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/load_residential_source.py` | 97 | Reproduction: materialize one admitted M9 residential source (LOAD-1) | none (Justfile recipe `load-m9-residential-source`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/prepare_residential_source.py` | 53 | Reproduction: prepare one O1-O6 bundle for M9 (ENVF-1) | none (Justfile recipe `prepare-m9-residential-source`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/render_residential_preview.py` | 30 | Reproduction: render one admitted M9 bundle for visual review | none (Justfile recipe `render-m9-residential-preview`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/environment/smoke_residential_runtime.py` | 219 | Reproduction: bounded controller smoke in an admitted M9 scene | none (Justfile recipe `smoke-m9-residential-runtime`) | keep - blocked: Justfile recipe; needs an owning document |

### `hardware/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/hardware/render_base_internal_layout.py` | 545 | Reproduction: P2 base internal packaging study figures | docs/research/hardware/base-internal-mass-layout/README.md, docs/development/tasks/p2-base-internal-mass-layout-study.md | keep - has an owning document and a focused test |

### `qualification/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/qualification/audit_downstream_data_supply.py` | 32 | Reproduction: DQA-10..DQA-22 supply audit | docs/development/tasks/m9-dqa9-consumer-source-coverage.md | keep - has an owning document and a focused test |
| `scripts/qualification/audit_probe_data.py` | 45 | Reproduction: M10 probe-input audit against accepted DQA-9 identities | docs/development/tasks/m10-dqa10-input-audit.md, docs/development/tasks/m10-implementation-tracker.md | keep - has an owning document and a focused test |
| `scripts/qualification/capture_dqa_render_batch.py` | 216 | Reproduction: deterministic shardable DQA render source batch | docs/development/tasks/blender-offline-renderer-transfer.md | keep - has an owning document; Justfile recipe `render-dqa-source-batch` |
| `scripts/qualification/capture_final_scene_corpus.py` | 157 | Reproduction: exact neutral corpus prefix through the integrated M8 path | docs/development/tasks/blender-offline-renderer-transfer.md | keep - has an owning document; Justfile recipe `render-m8-final-corpus` |
| `scripts/qualification/close_visual_review.py` | 43 | Reproduction: bind independent M8 review decisions to the selected renders | none (Justfile recipe `close-m8-visual-review`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/qualification/execute_final_scene_corpus.py` | 148 | Reproduction: execute the ENV-012 corpus through the final M8 paths | none (Justfile recipe `render-m8-final-qualification-corpus`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/qualification/final_scene_assets.py` | 129 | Helper: shared locked-asset materialization for the M8 scene commands | docs/development/tasks/blender-offline-renderer-transfer.md | keep - owning document and a focused test; imported by six scripts, so it belongs in src/ eventually |
| `scripts/qualification/generate_probe_fixture.py` | 157 | Reproduction: deterministic M10 EVID-1 example record | docs/development/tasks/m10-evid1-experiment-records.md, docs/development/tasks/m10-implementation-tracker.md | keep - has an owning document and a focused test |
| `scripts/qualification/render_final_scene.py` | 58 | Reproduction: render one integrated non-flat M8 scene | docs/development/tasks/blender-offline-renderer-transfer.md | keep - has an owning document; Justfile recipe `render-m8-final-scene` |
| `scripts/qualification/reserve_populations.py` | 158 | Reproduction: outcome-independent ENV-011 population reservation | none (Justfile recipe `reserve-m8-populations`) | keep - blocked: Justfile recipe and imported by `run_final_scene_qualification.py`; needs an owning document |
| `scripts/qualification/run_final_scene_qualification.py` | 121 | Reproduction: run every machine-owned M8-FINAL stage, then evaluate evidence | none (Justfile recipe `render-m8-final-qualification`) | keep - blocked: Justfile recipe; re-judge after PR 2 deletes the Justfile |
| `scripts/qualification/validate_dqa_render_acceptance.py` | 174 | Reproduction: validate a restored multi-shard DQA render acceptance batch | none | keep - blocked: imported by tests/general/simulation/test_validate_dqa_render_acceptance.py, which is outside this workstream's ownership |

### `rendering/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/rendering/benchmark_offline_renderer.py` | 628 | Reproduction: fixed M8 workload through the shared offline renderer boundary | none (Justfile recipe `render-benchmark-offline-renderer`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/rendering/blender_worker.py` | 1,229 | Operation: isolated Blender subprocess entry point for the offline renderer | docs/development/tasks/blender-offline-renderer-transfer.md | keep - protected: renderer subprocess entry point |

### `robot/`

| File | Lines | Claim | Named by | Fate |
| --- | ---: | --- | --- | --- |
| `scripts/robot/benchmark_final_scene.py` | 495 | Reproduction: integrated manual-control and render hot-path benchmark | none (Justfile recipe `benchmark-m8-final-scene`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/robot/capture_keyboard_evidence.py` | 526 | Reproduction: OS-level keyboard teleoperation evidence under Xvfb | none (Justfile recipe `render-m8-final-runtime-keyboard-evidence`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/robot/capture_sensor_rig.py` | 27 | Reproduction: capture the M9 scene from the robot-mounted rig | none (Justfile recipe `render-m9-robot-sensor-rig`) | keep - blocked: Justfile recipe; needs an owning document |
| `scripts/robot/control_final_scene.py` | 288 | Operation: manual driving in the integrated runtime-faithful scene | none (Justfile recipes `control-m8-final-scene`, `render-m8-final-runtime-*`) | keep - blocked: Justfile recipes and imported by two scripts; needs an owning document |
| `scripts/robot/demonstrate_genesis_robot_brush.py` | 177 | Reproduction: M3 R4 compliant-brush contact case | docs/development/tasks/p0-genesis-robot-mobility.md (R4) | keep - has an owning document |
| `scripts/robot/demonstrate_genesis_runtime_elastic_mast.py` | 148 | Reproduction: R5E integrated articulation/load/contact review manifest | none (docs/development/tasks/p0-genesis-elastic-mast.md names `evaluate_genesis_elastic_mast.py` instead) | keep - nothing invokes it, but it reproduces a named acceptance result; needs an owning document |
| `scripts/robot/drive_genesis_robot.py` | 676 | Operation: interactive articulated-robot control through runtime safety | docs/development/tasks/p0-genesis-robot-mobility.md (`just control-genesis`) | keep - blocked: Justfile recipe `control-genesis`; has an owning document and two focused tests |
| `scripts/robot/evaluate_genesis_articulation_motion.py` | 24 | Reproduction: M3 R3 fixed-seed articulation review | docs/development/tasks/p0-genesis-robot-mobility.md (R3) | keep - has an owning document |
| `scripts/robot/evaluate_genesis_elastic_mast.py` | 24 | Reproduction: M3 R3E elastic-mast numeric and visual review | docs/development/tasks/p0-genesis-elastic-mast.md, docs/simulation/hardware-definition/ADR.md#03 | keep - has an owning document |
| `scripts/robot/evaluate_genesis_wheel_motion.py` | 24 | Reproduction: M3 R2 fixed-seed wheel-motion review | docs/development/tasks/p0-genesis-robot-mobility.md (R2) | keep - has an owning document |
| `scripts/robot/render_genesis_robot.py` | 53 | Reproduction: render the checked-in P0 robot URDF on the CPU backend | docs/development/tasks/p0-genesis-robot-mobility.md, README.md | keep - has an owning document |
| `scripts/robot/render_stability_review.py` | 41 | Reproduction: Milestone 4 fixed-seed stability review artifacts | docs/evaluations/milestone-4-stability/README.md, docs/development/milestone-4-stability-policy.md | keep - has an owning document |

## Deleted in this workstream

- `scripts/assets/export_blender_glb.py` (202 lines). Blender-hosted one-off GLB exporter; nothing imports, invokes, or documents it.
- `scripts/development/benchmark_scene_content_cull.py` (181 lines). One-off Genesis build-time measurement for the cull plan; nothing imports, invokes, or documents it.

## Blocked deletions (reported, not performed)

These survive on the current base because something outside this workstream's ownership still uses them. Deleting one without that other change leaves the tree red.

| File | What still uses it | Owner of the blocking change |
| --- | --- | --- |
| `scripts/qualification/run_final_scene_qualification.py` | Justfile recipe `render-m8-final-qualification`; `tests/general/orchestration/test_final_scene_qualification_orchestrator.py` | PR 2 Justfile half; test deletion unowned |
| `scripts/qualification/validate_dqa_render_acceptance.py` | `tests/general/simulation/test_validate_dqa_render_acceptance.py` imports `validate_acceptance` | test deletion unowned (no Justfile recipe, no document) |
| `scripts/development/manage_genesis_cache.py` | `.github/workflows/ci.yml` Genesis cache step; `tests/general/tooling/test_manage_genesis_cache.py` | PR 1 (deletes both, and the script) |

## Blocked: nothing but a Justfile recipe keeps them

These are live only through the Justfile. When PR 2's other half deletes it, each one loses its last claim and is deleted, unless an owning document is written for it first.

| File | Recipe(s) |
| --- | --- |
| `scripts/assets/render_distributed_asset_catalog.py` | `render-m8-o8-imported-development` |
| `scripts/assets/render_distributed_residential_textures.py` | `render-m8-textured-development` |
| `scripts/development/check_genesis_lifecycle.py` | `check-genesis-lifecycle` |
| `scripts/environment/ablate_residential_reset.py` | `ablate-m9-residential-reset` |
| `scripts/environment/capture_controller_sensor_sequence.py` | `render-m9-controller-sensor-sequence` |
| `scripts/environment/capture_genesis_corpus.py` | `capture-m8-genesis-corpus` |
| `scripts/environment/generate_neutral_corpus.py` | `synthesize-m8-neutral-corpus` |
| `scripts/environment/load_residential_source.py` | `load-m9-residential-source` |
| `scripts/environment/prepare_residential_source.py` | `prepare-m9-residential-source` |
| `scripts/environment/render_residential_preview.py` | `render-m9-residential-preview` |
| `scripts/environment/smoke_residential_runtime.py` | `smoke-m9-residential-runtime` |
| `scripts/qualification/close_visual_review.py` | `close-m8-visual-review` |
| `scripts/qualification/execute_final_scene_corpus.py` | `render-m8-final-qualification-corpus` |
| `scripts/qualification/reserve_populations.py` | `reserve-m8-populations` |
| `scripts/qualification/run_final_scene_qualification.py` | `render-m8-final-qualification` |
| `scripts/rendering/benchmark_offline_renderer.py` | `render-benchmark-offline-renderer` |
| `scripts/robot/benchmark_final_scene.py` | `benchmark-m8-final-scene` |
| `scripts/robot/capture_keyboard_evidence.py` | `render-m8-final-runtime-keyboard-evidence` |
| `scripts/robot/capture_sensor_rig.py` | `render-m9-robot-sensor-rig` |
| `scripts/robot/control_final_scene.py` | `control-m8-final-scene`, `render-m8-final-runtime-smoke`, `render-m8-final-runtime-viewer-smoke` |
| `scripts/robot/drive_genesis_robot.py` | `control-genesis` |

## Kept without an owning document

PR 2's acceptance requires `docs-check` to fail a script that no owning document names. These files are kept on a live invocation or a reproduction claim, but no document names them, so the docs workstream must name them or delete them.

- `scripts/assets/render_distributed_asset_catalog.py`
- `scripts/assets/render_distributed_residential_textures.py`
- `scripts/environment/ablate_residential_reset.py`
- `scripts/environment/capture_controller_sensor_sequence.py`
- `scripts/environment/capture_genesis_corpus.py`
- `scripts/environment/generate_neutral_corpus.py`
- `scripts/environment/load_residential_source.py`
- `scripts/environment/prepare_residential_source.py`
- `scripts/environment/render_residential_preview.py`
- `scripts/environment/smoke_residential_runtime.py`
- `scripts/qualification/close_visual_review.py`
- `scripts/qualification/execute_final_scene_corpus.py`
- `scripts/qualification/reserve_populations.py`
- `scripts/rendering/benchmark_offline_renderer.py`
- `scripts/robot/benchmark_final_scene.py`
- `scripts/robot/capture_keyboard_evidence.py`
- `scripts/robot/capture_sensor_rig.py`
- `scripts/robot/control_final_scene.py`
- `scripts/robot/demonstrate_genesis_runtime_elastic_mast.py`

## Verification boundary

No file moves to `scripts/verification/<epic>/.../<stage>/` in this workstream, for two reasons. The plan's first population (`render-m8-o2-*`, `index-m8-o2-*`, `render-m8-o1-*`) lives in the `robot-cleaner` Typer app, which PR 2 explicitly leaves alone, and none of it is a file under `scripts/`. The M8/M9 stage entry points that do live here (`scripts/qualification/*`, `scripts/environment/*`) can only move once the stage's `testing/<stage>.md` mirror exists, because the both-directions `docs-check` rule would otherwise fail either the script or the document. Those mirrors are created by the code restructure and docs-cutover plans. Until then they stay in their area directories.

Candidates for `scripts/verification/simulation/steps/01-assembly/` once that
mirror exists:

- `scripts/qualification/render_final_scene.py`
- `scripts/qualification/capture_final_scene_corpus.py`
- `scripts/qualification/capture_dqa_render_batch.py`
- `scripts/qualification/execute_final_scene_corpus.py`
- `scripts/qualification/close_visual_review.py`
- `scripts/qualification/reserve_populations.py`
- `scripts/environment/capture_genesis_corpus.py`
- `scripts/environment/render_residential_preview.py`

## Appendix: every script a Justfile recipe invokes

Complete list, including the ones kept for another reason. Hand this to the Justfile half of PR 2: delete the recipe, then re-judge the script.

| File | Recipe(s) | Kept independently by |
| --- | --- | --- |
| `scripts/assets/asset_store.py` | `asset-store-fetch`, `asset-store-fetch-o8-catalog`, `asset-store-fetch-to`, `asset-store-publish`, `asset-store-publish-o8-catalog`, `asset-store-verify` | protected by this workstream |
| `scripts/assets/prepare_imported_asset_catalog.py` | `prepare-m8-o8-imported-catalog` | protected by this workstream |
| `scripts/assets/prepare_polyhaven_catalog.py` | `prepare-m8-o8-polyhaven-catalog` | protected by this workstream |
| `scripts/assets/prepare_residential_textures.py` | `prepare-m8-residential-textures` | protected by this workstream |
| `scripts/assets/prepare_vegetation_catalog.py` | `prepare-m8-o7-vegetation-catalog` | protected by this workstream |
| `scripts/assets/render_distributed_asset_catalog.py` | `render-m8-o8-imported-development` | - |
| `scripts/assets/render_distributed_residential_textures.py` | `render-m8-textured-development` | - |
| `scripts/development/check_genesis_lifecycle.py` | `check-genesis-lifecycle` | - |
| `scripts/development/check_python_file_size.py` | `file-size` | docs/software/quality-standards.md |
| `scripts/development/compute/ci_shard.py` | `ci-general-shard`, `salad-ci-general-shard` | out of ownership (PR 3) |
| `scripts/development/compute/salad_session.py` | `salad-session-start`, `salad-session-status`, `salad-session-stop` | out of ownership (PR 3) |
| `scripts/development/development_dispatch.py` | `development-dispatch` | out of ownership (PR 3) |
| `scripts/development/lightning_studio.py` | `lightning-studio-bootstrap`, `lightning-studio-pull`, `lightning-studio-push`, `lightning-studio-run`, `lightning-studio-stop`, `lightning-studio-sync`, `lightning-studio-up` | out of ownership (PR 3) |
| `scripts/development/render_dispatch.py` | `render-dispatch` | out of ownership (PR 3) |
| `scripts/environment/ablate_residential_reset.py` | `ablate-m9-residential-reset` | - |
| `scripts/environment/capture_controller_sensor_sequence.py` | `render-m9-controller-sensor-sequence` | - |
| `scripts/environment/capture_genesis_corpus.py` | `capture-m8-genesis-corpus` | - |
| `scripts/environment/generate_neutral_corpus.py` | `synthesize-m8-neutral-corpus` | - |
| `scripts/environment/load_residential_source.py` | `load-m9-residential-source` | - |
| `scripts/environment/prepare_residential_source.py` | `prepare-m9-residential-source` | - |
| `scripts/environment/render_residential_preview.py` | `render-m9-residential-preview` | - |
| `scripts/environment/smoke_residential_runtime.py` | `smoke-m9-residential-runtime` | - |
| `scripts/qualification/capture_dqa_render_batch.py` | `render-dqa-source-batch` | docs/development/tasks/blender-offline-renderer-transfer.md |
| `scripts/qualification/capture_final_scene_corpus.py` | `render-m8-final-corpus` | docs/development/tasks/blender-offline-renderer-transfer.md |
| `scripts/qualification/close_visual_review.py` | `close-m8-visual-review` | - |
| `scripts/qualification/execute_final_scene_corpus.py` | `render-m8-final-qualification-corpus` | - |
| `scripts/qualification/render_final_scene.py` | `render-m8-final-scene` | docs/development/tasks/blender-offline-renderer-transfer.md |
| `scripts/qualification/reserve_populations.py` | `reserve-m8-populations` | - |
| `scripts/qualification/run_final_scene_qualification.py` | `render-m8-final-qualification` | - |
| `scripts/rendering/benchmark_offline_renderer.py` | `render-benchmark-offline-renderer` | - |
| `scripts/robot/benchmark_final_scene.py` | `benchmark-m8-final-scene` | - |
| `scripts/robot/capture_keyboard_evidence.py` | `render-m8-final-runtime-keyboard-evidence` | - |
| `scripts/robot/capture_sensor_rig.py` | `render-m9-robot-sensor-rig` | - |
| `scripts/robot/control_final_scene.py` | `control-m8-final-scene`, `render-m8-final-runtime-smoke`, `render-m8-final-runtime-viewer-smoke` | - |
| `scripts/robot/drive_genesis_robot.py` | `control-genesis` | - |

## What the plan got wrong

1. *"1,389 lines invoked by nothing and documented nowhere"* is neither the count nor the description. The ten files the plan names total **1,310** lines (202 + 126 + 32 + 40 + 32 + 121 + 174 + 416 + 79 + 88); 1,389 is not reproducible from the tree. Five of them are invoked: `run_final_scene_qualification.py` by the `render-m8-final-qualification` recipe, the four `scripts/assets/prepare_*.py` by four `prepare-m8-*` recipes, and `render_dispatch.py` by recipes and tests. `validate_dqa_render_acceptance.py` is imported by a live general-tier test.
2. *"`validate_dqa_render_acceptance.py` is safe to delete: no Justfile recipe invokes it"* is true about the Justfile and wrong about the tree: `tests/general/simulation/test_validate_dqa_render_acceptance.py` imports `validate_acceptance` from it. The deletion needs a test change outside this workstream's ownership.
3. `scripts/benchmarks/mujoco/` is documented through the directory, not per file: `docs/development/mujoco-cpu-benchmark.md` names the directory and then runs sibling modules by bare filename from inside it. A per-path reference search reports those five files as unreferenced.
4. `docs/development/tasks/p0-genesis-robot-mobility.md` names a script that does not exist, `scripts/demonstrate_genesis_robot_drive.py`; the review sequence it describes is `scripts/robot/drive_genesis_robot.py` under `just control-genesis`. The owning document is stale, so the "document that names it" column is approximate for that area.
5. The plan assumes Genesis-bound scripts are gone or inert on merge. They are not: most of `scripts/robot/` and `scripts/environment/` still run against `robot_cleaner.simulation.genesis` and remain live through the Justfile. The inventory records them as keep-and-blocked rather than rewriting that fact.

