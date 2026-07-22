set shell := ["bash", "-uc"]

general_test_paths := "tests/general tests/genesis/robot/test_articulation_motion_contract.py tests/genesis/robot/test_brush_contact_contract.py tests/genesis/environment/test_residential_load_fixture.py tests/genesis/environment/test_residential_load_contract.py tests/genesis/environment/test_street_base_review.py tests/genesis/geometry/test_terrain_evidence.py tests/genesis/geometry/test_imported_assets_stage.py tests/genesis/geometry/test_openusd_export.py tests/genesis/robot/test_robot_description_geometry.py tests/genesis/robot/test_robot_review_contract.py tests/genesis/runtime/test_runtime_review_contract.py tests/genesis/environment/test_scene_composition_validation.py"

default: help

# List available repository tasks.
help:
    @just --list

# Start the configured CPU Lightning Studio and install its persistent prerequisites.
lightning-studio-up:
    uv run --locked python scripts/development/lightning_studio.py up

# Stop the configured Lightning Studio explicitly.
lightning-studio-stop:
    uv run --locked python scripts/development/lightning_studio.py stop

# Re-run the idempotent Studio system/bootstrap prerequisite check.
lightning-studio-bootstrap:
    uv run --locked python scripts/development/lightning_studio.py bootstrap

# Synchronize tracked and non-ignored source without secrets, caches, or artifacts.
lightning-studio-sync:
    uv run --locked python scripts/development/lightning_studio.py sync

# Explicitly upload one ignored asset/data path needed by a remote recipe.
lightning-studio-push path:
    uv run --locked python scripts/development/lightning_studio.py push {{quote(path)}}

# Sync the current worktree and execute any existing Just recipe on the Studio.
lightning-studio-run recipe arguments="":
    uv run --locked python scripts/development/lightning_studio.py run {{quote(recipe)}} --arguments {{quote(arguments)}}

# Retrieve one repository-relative artifact tree from the Studio.
lightning-studio-pull path:
    uv run --locked python scripts/development/lightning_studio.py pull {{quote(path)}}

# Publish one prepared asset directory as immutable, content-addressed R2 objects.
asset-store-publish source_root manifest logical_prefix provider asset_id license_id source_uri source_revision derivation_revision:
    uv run --locked python scripts/assets/asset_store.py publish-tree {{quote(source_root)}} {{quote(manifest)}} --logical-prefix {{quote(logical_prefix)}} --provider {{quote(provider)}} --asset-id {{quote(asset_id)}} --license-id {{quote(license_id)}} --source-uri {{quote(source_uri)}} --source-revision {{quote(source_revision)}} --derivation-revision {{quote(derivation_revision)}}

# Publish a complete prepared O8 catalog with portable paths and per-family provenance.
asset-store-publish-o8-catalog catalog_root manifest logical_root profile="QUICK_PIPELINE_REVIEW":
    uv run --locked python scripts/assets/asset_store.py publish-o8-catalog {{quote(catalog_root)}} {{quote(manifest)}} --logical-root {{quote(logical_root)}} --profile {{quote(profile)}}

# Verify that every object in a tracked asset lock exists with matching metadata.
asset-store-verify manifest:
    uv run --locked python scripts/assets/asset_store.py verify {{quote(manifest)}}

# Explicitly fetch and hash-check one lock into the shared primary-checkout cache.
asset-store-fetch manifest:
    uv run --locked python scripts/assets/asset_store.py fetch {{quote(manifest)}}

# Fetch one lock to an explicit ignored destination instead of the shared cache.
asset-store-fetch-to manifest output_root:
    uv run --locked python scripts/assets/asset_store.py fetch {{quote(manifest)}} {{quote(output_root)}}

# Fetch and validate an O8 catalog without acquiring sources or running decimation.
asset-store-fetch-o8-catalog manifest output_root="" profile="QUICK_PIPELINE_REVIEW":
    uv run --locked python scripts/assets/asset_store.py fetch-o8-catalog {{quote(manifest)}} {{if output_root != "" { quote(output_root) } else { "" }}} --profile {{quote(profile)}}

# Route one development render through bounded local capacity or the CPU Studio.
render-dispatch recipe artifact_path arguments="" mode="auto" local_slots="1" provider="salad":
    PYTHONPATH="src:.:${PYTHONPATH:-}" UV_NO_SYNC=1 uv run --locked python -m scripts.development.render_dispatch {{quote(recipe)}} --artifact-path {{quote(artifact_path)}} --arguments {{quote(arguments)}} --mode {{quote(mode)}} --local-slots {{quote(local_slots)}} --provider {{quote(provider)}}

# Route bounded validation locally or through the shared developer-compute queue.
development-dispatch arguments mode="auto" local_slots="1" provider="salad" artifact_path="":
    PYTHONPATH="src:.:${PYTHONPATH:-}" UV_NO_SYNC=1 uv run --locked python -m scripts.development.development_dispatch --arguments {{if arguments == "--provider" { quote(local_slots) } else { quote(arguments) }}} {{if arguments == "--provider" { "--remote" } else if mode == "--local-only" { "--local-only" } else if mode == "--remote" { "--remote" } else { "--mode " + quote(mode) }}} --local-slots {{if arguments == "--provider" { "1" } else { quote(local_slots) }}} --provider {{if arguments == "--provider" { quote(mode) } else { quote(provider) }}} {{if artifact_path == "" { "" } else { "--artifact-path " + quote(artifact_path) }}}

# Explicitly start, inspect, or stop the shared Salad worker session.
salad-session-start:
    PYTHONPATH="src:.:${PYTHONPATH:-}" UV_NO_SYNC=1 uv run --locked python -m scripts.development.compute.salad_session start

salad-session-status:
    PYTHONPATH="src:.:${PYTHONPATH:-}" UV_NO_SYNC=1 uv run --locked python -m scripts.development.compute.salad_session status

salad-session-stop force="":
    PYTHONPATH="src:.:${PYTHONPATH:-}" UV_NO_SYNC=1 uv run --locked python -m scripts.development.compute.salad_session stop {{if force == "--force" { "--force" } else { "" }}}

# Synchronize all locked dependency groups.
setup:
    uv sync --locked --all-groups

# Control chassis, stabilizers, and mast from a focused terminal.
control-genesis:
    uv run --locked python scripts/robot/drive_genesis_robot.py

# Backward-compatible alias for the original chassis-only command name.
drive-genesis: control-genesis

# Control the articulated robot in the integrated O1--O9 residential scene.
control-m8-final-scene seed="811" profile="dublin-street-close" grade="3" runtime_dir="artifacts/milestone-8/final-runtime-control":
    PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-glx}" uv run --locked python -m scripts.robot.control_final_scene --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --runtime-dir {{quote(runtime_dir)}}

# Measure one fresh-process full-scene visualizer mode on the local viewer host.
benchmark-m8-final-scene mode seed="811" profile="dublin-street-close" grade="3" warmup_steps="30" steps="100" output_dir="artifacts/performance/m9-integrated-viewer" context="tiered" render_mode="viewer":
    PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-glx}" uv run --locked python -m scripts.robot.benchmark_final_scene --visualizer-updates {{quote(mode)}} --context-materialization {{quote(context)}} --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --warmup-steps {{quote(warmup_steps)}} --steps {{quote(steps)}} --output-dir {{quote(output_dir)}} {{if render_mode == "headless" { "--headless-render" } else { "" }}}

# Compare equivalent fresh-process O9 tiered and all-rigid benchmark records.
compare-m8-o9-context-tiers tiered all_rigid output="artifacts/performance/m8-o9-context-tiers/comparison.json":
    uv run --locked python -m scripts.qualification.compare_o9_context_tiers --tiered {{quote(tiered)}} --all-rigid {{quote(all_rigid)}} --output {{quote(output)}}

# Run one fresh-process mode of the bounded M8 soft-ground decision experiment.
benchmark-m8-soft-ground mode output seed="812" repetitions="3" settle_steps="200":
    uv run --locked python -m scripts.qualification.benchmark_soft_ground --mode {{quote(mode)}} --seed {{quote(seed)}} --repetitions {{quote(repetitions)}} --settle-steps {{quote(settle_steps)}} --output {{quote(output)}}

# Execute each fresh-process soft-ground mode in a separately accounted job.
benchmark-m8-soft-ground-rigid-evidence:
    just benchmark-m8-soft-ground rigid-terrain artifacts/performance/m8-soft-ground/rigid-terrain.json

benchmark-m8-soft-ground-localized-pbd-evidence:
    just benchmark-m8-soft-ground localized-pbd artifacts/performance/m8-soft-ground/localized-pbd.json

# Execute equivalent fresh-process O9 context modes with one real EGL frame.
render-m8-o9-context-tier-evidence:
    PYOPENGL_PLATFORM=egl just benchmark-m8-final-scene disabled 811 dublin-street-close 3 30 100 artifacts/performance/m8-o9-context-tiers tiered headless
    PYOPENGL_PLATFORM=egl just benchmark-m8-final-scene disabled 811 dublin-street-close 3 30 100 artifacts/performance/m8-o9-context-tiers all-rigid headless
    just compare-m8-o9-context-tiers artifacts/performance/m8-o9-context-tiers/benchmark-tiered-visualizer-disabled.json artifacts/performance/m8-o9-context-tiers/benchmark-all-rigid-visualizer-disabled.json artifacts/performance/m8-o9-context-tiers/comparison.json

# Compare retained raw rigid-Terrain and localized-PBD experiment records.
compare-m8-soft-ground rigid localized_pbd output="artifacts/performance/m8-soft-ground/comparison.json":
    uv run --locked python -m scripts.qualification.compare_soft_ground --rigid {{quote(rigid)}} --localized-pbd {{quote(localized_pbd)}} --output {{quote(output)}}

# Build, reset, drive, and stop the integrated scene without a viewer.
render-m8-final-runtime-smoke seed="811" profile="dublin-street-close" grade="3" runtime_dir="artifacts/milestone-8/final-runtime-control":
    uv run --locked python -m scripts.robot.control_final_scene --headless-smoke --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --runtime-dir {{quote(runtime_dir)}}

# Prove the integrated scene can open a viewer and own the robot keybindings.
render-m8-final-runtime-viewer-smoke seed="811" profile="dublin-street-close" grade="3" runtime_dir="artifacts/milestone-8/final-runtime-control":
    xvfb-run -a uv run --locked python -m scripts.robot.control_final_scene --viewer-startup-smoke --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --runtime-dir {{quote(runtime_dir)}}

# Capture OS-level W hold/release evidence from the integrated Genesis viewer.
render-m8-final-runtime-keyboard-evidence seed="811" profile="dublin-street-close" grade="3" output_dir="artifacts/milestone-8/final-runtime-keyboard-evidence":
    uv run --locked python -m scripts.robot.capture_keyboard_evidence --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --runtime-dir {{quote(output_dir + "/runtime")}} --output-dir {{quote(output_dir)}}

# Apply Python formatting.
format:
    uv run --locked ruff format .

# Check formatting, lint rules, import ordering, and required annotations.
lint:
    uv run --locked ruff format --check .
    uv run --locked ruff check .

# Enforce Python source-file size limits.
file-size:
    uv run --locked python scripts/development/check_python_file_size.py --all-tracked

# Run deterministic tests that do not initialize Genesis.
test-general:
    uv run --locked pytest {{general_test_paths}} -m "not genesis" --timeout=30

# Run the sequential headless Genesis integration group.
test-genesis:
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --timeout=30 -o timeout_func_only=true

# Run explicit multi-build Genesis evidence outside ordinary PR CI.
test-genesis-qualification:
    PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m genesis_qualification

# Run the sequential headless camera/rendering group.
test-rendering:
    GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest tests/rendering --timeout=30 -o timeout_func_only=true

# Run every currently implemented test tier locally.
test: test-general test-genesis

# Run the fast local formatting and lint check.
check: lint

# Synchronize dependencies and run the complete required gate used by CI.
ci: setup lint file-size test

# Run fast, always-on repository quality checks without tests.
ci-quality: setup lint file-size

# Run quality against the dependency environment baked into a Salad worker.
salad-ci-quality: lint file-size

# Exercise main-health failure reporting without retrying a real test.
salad-ci-forced-failure:
    exit 1

# Run dependency-affected general tests and tests that failed in this cache.
ci-general-affected: setup
    uv run --locked pytest {{general_test_paths}} -m "not genesis" --testmon-forceselect --timeout=30 --durations=0 --durations-min=60.0

# Run affected general tests on Salad without mutating the baked environment.
salad-ci-general-affected:
    mkdir -p artifacts/ci
    uv run --locked pytest {{general_test_paths}} -m "not genesis" --testmon-forceselect --timeout=30 --durations=0 --durations-min=60.0 --junitxml=artifacts/ci/general-0-junit.xml

# Run every general test while refreshing testmon dependency data.
ci-general-full: setup
    uv run --locked pytest {{general_test_paths}} -m "not genesis" --testmon-noselect --timeout=30 --durations=0 --durations-min=60.0

# Run one deterministic duration-balanced shard of the complete general tier.
ci-general-shard shard count: setup
    uv run --locked python -m scripts.development.compute.ci_shard --shard-index {{quote(shard)}} --shard-count {{quote(count)}} --duration-file config/developer-compute/test-durations-v1.json {{general_test_paths}}

# Run one full general shard against Salad's baked dependency environment.
salad-ci-general-shard shard count:
    uv run --locked python -m scripts.development.compute.ci_shard --shard-index {{quote(shard)}} --shard-count {{quote(count)}} --duration-file config/developer-compute/test-durations-v1.json --junit artifacts/ci/general-{{shard}}-junit.xml {{general_test_paths}}

# Retain the former complete general gate for local and compatibility callers.
ci-general: setup lint file-size
    uv run --locked pytest {{general_test_paths}} -m "not genesis" --timeout=30 --durations=0 --durations-min=60.0

# Run the conditionally triggered Genesis CI gate.
ci-genesis: setup
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0

# Run dependency-affected Genesis tests and prior failures in this cache.
ci-genesis-affected: setup
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --testmon-forceselect --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0

# Run affected Genesis tests sequentially on a Salad worker.
salad-ci-genesis-affected:
    mkdir -p artifacts/ci
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --testmon-forceselect --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0 --junitxml=artifacts/ci/genesis-junit.xml

# Run every Genesis test while refreshing testmon dependency data.
ci-genesis-full: setup
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --testmon-noselect --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0

# Run the complete Genesis tier sequentially on a Salad worker.
salad-ci-genesis-full:
    mkdir -p artifacts/ci
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/genesis tests/rendering -m "genesis and not genesis_qualification" --testmon-noselect --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0 --junitxml=artifacts/ci/genesis-junit.xml

# Run the conditionally triggered rendering CI gate.
ci-rendering: setup
    GENESIS_CI_INIT_BUDGET=1 GENESIS_CI_SCENE_BUDGET=1 GENESIS_CI_BUILD_BUDGET=1 GENESIS_CI_TERRAIN_GRID_SIZE=16 GENESIS_CI_ATLAS_TIMEOUT_SECONDS=180 PYOPENGL_PLATFORM=egl uv run --locked pytest -n 0 tests/rendering -m genesis --timeout=30 -o timeout_func_only=true --durations=0 --durations-min=60.0

# Enforce the single Genesis lifecycle owner and general-tier import boundary.
check-genesis-lifecycle:
    uv run --locked python scripts/development/check_genesis_lifecycle.py

# Run all M8 qualification suites and write deterministic evidence artifacts.
evaluate-procedural-environments evidence_dir="artifacts/milestone-8/final-qualification" output_dir="artifacts/milestone-8/evaluation":
    uv run --locked robot-cleaner --logs-dir {{output_dir}} evaluate-procedural-environments --evidence-dir {{quote(evidence_dir)}} --output-dir {{quote(output_dir)}}

# Generate the preregistered neutral stage of the ENV-012 synthesis corpus.
synthesize-m8-neutral-corpus count="1000" output_dir="artifacts/milestone-8/synthesis":
    uv run --locked python scripts/environment/generate_neutral_corpus.py --plan config/procedural-environments/m8-synthesis-plan-v1.json --count {{count}} --output-dir {{output_dir}}

# Route the CPU-bound neutral corpus generation through developer compute.
render-m8-neutral-corpus count="1000" output_dir="artifacts/milestone-8/synthesis":
    just synthesize-m8-neutral-corpus {{quote(count)}} {{quote(output_dir)}}

# Capture aligned actual-Genesis RGB/depth/semantic/normal frames for a neutral corpus.
capture-m8-genesis-corpus count="1000" batch_size="8" neutral_dir="artifacts/milestone-8/synthesis" output_dir="artifacts/milestone-8/genesis-capture":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/capture_genesis_corpus.py --neutral-report {{neutral_dir}}/neutral-corpus-report.json --count {{count}} --batch-size {{batch_size}} --output-dir {{output_dir}}

# Publish one O1--O6 development source through the final M9 ENVF-1 contract.
prepare-m9-residential-source seed="2" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-9/environment-source":
    uv run --locked python scripts/environment/prepare_residential_source.py --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Materialize an admitted O1--O6 source with one native terrain and M3 robot.
load-m9-residential-source registration="artifacts/milestone-9/environment-source/environment-registration.json" report="artifacts/milestone-9/environment-source/load-report.json":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/load_residential_source.py --registration {{registration}} --report {{report}}

# Exercise bounded accepted controllers in one admitted O1--O6 source.
smoke-m9-residential-runtime registration="artifacts/milestone-9/environment-source/environment-registration.json" report="artifacts/milestone-9/environment-source/controller-smoke-report.json":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/smoke_residential_runtime.py --registration {{registration}} --report {{report}}

# Diagnose one explicit static-collider prefix at the M9 stationary-reset gate.
ablate-m9-residential-reset mode="neighborhood" prefix_count="0" registration="artifacts/milestone-9/environment-source/environment-registration.json" report="artifacts/milestone-9/environment-source/reset-ablation-report.json":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/ablate_residential_reset.py --registration {{registration}} --report {{report}} --mode {{mode}} {{ if mode == "prefix" { "--additional-prefix-count=" + prefix_count } else { "" } }}

# Render the exact admitted M9 bundle as visual-only Genesis geometry.
render-m9-residential-preview registration="artifacts/milestone-9/environment-source/environment-registration.json" output_dir="artifacts/milestone-9/residential-preview":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/render_residential_preview.py --registration {{registration}} --output-dir {{output_dir}}

# Capture synchronized visual-only channels from the versioned robot-mounted M9 rig.
render-m9-robot-sensor-rig registration="artifacts/milestone-9/environment-source/environment-registration.json" output_dir="artifacts/milestone-9/robot-sensor-capture":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/robot/capture_sensor_rig.py --registration {{registration}} --output-dir {{output_dir}}

# Capture calibrated frames aligned to bounded rigid-runtime commands and state.
render-m9-controller-sensor-sequence registration="artifacts/milestone-9/environment-source/environment-registration.json" output_dir="artifacts/milestone-9/controller-sensor-sequence":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/environment/capture_controller_sensor_sequence.py --registration {{registration}} --output-dir {{output_dir}}

# Render canonical M8 visual review views for one registered fixture unit.
render-m8-model-review model_id output_dir="artifacts/milestone-8/model-review":
    uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-model-review {{model_id}} --output-dir {{output_dir}}

# Selectively fetch and prepare the pinned CC0 O7 bush/hedge/vine catalog.
prepare-m8-o7-vegetation-catalog output_dir="artifacts/milestone-8/o7-imported-vegetation-catalog":
    uv run --locked python scripts/assets/prepare_vegetation_catalog.py --output-dir {{quote(output_dir)}}

# Render O7's exact imported foliage, proxy geometry, and diagnostic passes in Genesis.
render-m8-o7-vegetation asset_root="artifacts/milestone-8/o7-imported-vegetation-catalog" output_dir="artifacts/milestone-8/o7-vegetation" tree_model="include":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o7-vegetation --asset-root {{quote(asset_root)}} --output-dir {{quote(output_dir)}} {{if tree_model == "skip" { "--skip-tree-model" } else { "--include-tree-model" }}}

# Render one O9 seeded street row and its kinematic context aggregates.
render-m8-o9-neighbourhood-context seed="811" profile="dublin-street-close" output_dir="artifacts/milestone-8/o9-neighbourhood-context":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} residential-environment-demo --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render the integrated O1--O9 scene with non-flat terrain, PBR surfaces,
# imported vegetation/assets, and the final robot-relevant lot camera portfolio.
render-m8-final-scene seed="811" profile="dublin-street-close" grade="3" output_dir="artifacts/milestone-8/final-scene" specification="generated" asset_cache_root="":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/render_final_scene.py --seed {{quote(seed)}} --profile {{quote(profile)}} --frontage-grade-deg {{quote(grade)}} --output-dir {{quote(output_dir)}} {{if specification == "generated" { "" } else { "--specification " + quote(specification) }}} {{if asset_cache_root == "" { "" } else { "--cache-root " + quote(asset_cache_root) + " --o7-asset-root " + quote(asset_cache_root + "/m8-o7-imported-vegetation-v2") + " --offline-assets" }}}

# Render an exact neutral prefix through the same O1--O9 PBR dataset materializer.
render-m8-final-corpus neutral_report count="1" output_dir="artifacts/milestone-8/final-corpus" width="1280" height="720":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/capture_final_scene_corpus.py --neutral-report {{quote(neutral_report)}} --count {{quote(count)}} --width {{quote(width)}} --height {{quote(height)}} --output-dir {{quote(output_dir)}}

# Execute the exact neutral corpus through both the O1--O9 renderer and rigid
# LOAD-1 reset/step path. Development prefixes remain explicitly incomplete.
render-m8-final-qualification-corpus neutral_report count="1000" output_dir="artifacts/milestone-8/final-qualification" o8_manifest="config/assets/locks/m8-o8-development-v1.json" asset_cache_root="":
    PYTHONPATH=src:. PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/execute_final_scene_corpus.py --neutral-report {{quote(neutral_report)}} --count {{quote(count)}} --output-dir {{quote(output_dir)}} --o8-manifest {{quote(o8_manifest)}} --o8-profile M8_REVIEW {{if asset_cache_root == "" { "" } else { "--cache-root " + quote(asset_cache_root) + " --o7-asset-root " + quote(asset_cache_root + "/m8-o7-imported-vegetation-v2") + " --offline-assets" }}}

# Execute one exact contiguous M8-FINAL slice. A shard passes only when every
# owned unit passes; only the merged exact denominator can satisfy acceptance.
render-m8-final-qualification-shard neutral_report start_ordinal count output_dir o8_manifest="config/assets/locks/m8-o8-development-v1.json" asset_cache_root="":
    PYTHONPATH=src:. PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/execute_final_scene_corpus.py --neutral-report {{quote(neutral_report)}} --start-ordinal {{quote(start_ordinal)}} --count {{quote(count)}} --partial-shard --output-dir {{quote(output_dir)}} --o8-manifest {{quote(o8_manifest)}} --o8-profile M8_REVIEW {{if asset_cache_root == "" { "" } else { "--cache-root " + quote(asset_cache_root) + " --o7-asset-root " + quote(asset_cache_root + "/m8-o7-imported-vegetation-v2") + " --offline-assets" }}}

# Generate and seal the preregistered ENV-011 populations without consulting
# model or policy outcomes.
reserve-m8-populations output_dir="artifacts/milestone-8/final-qualification":
    uv run --locked python scripts/qualification/reserve_populations.py --output-dir {{quote(output_dir)}}

# Bind independently authored review decisions to the exact deterministic sample.
close-m8-visual-review submission evidence_dir="artifacts/milestone-8/final-qualification":
    uv run --locked python scripts/qualification/close_visual_review.py --selection {{quote(evidence_dir + "/m8-review-selection.json")}} --execution {{quote(evidence_dir + "/m8-corpus-execution-report.json")}} --submission {{quote(submission)}} --output {{quote(evidence_dir + "/m8-visual-review-closure.json")}}

# Execute all machine-owned M8-FINAL stages and evaluate the resulting evidence.
# Invoke this render recipe only through `just render-dispatch`.
render-m8-final-qualification count="1000" evidence_dir="artifacts/milestone-8/final-qualification" evaluation_dir="artifacts/milestone-8/evaluation" o8_manifest="config/assets/locks/m8-o8-development-v1.json" asset_cache_root="" review_submission="":
    PYTHONPATH=src:. PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/run_final_scene_qualification.py --count {{quote(count)}} --evidence-dir {{quote(evidence_dir)}} --evaluation-dir {{quote(evaluation_dir)}} --o8-manifest {{quote(o8_manifest)}} {{if asset_cache_root == "" { "" } else { "--cache-root " + quote(asset_cache_root) + " --o7-asset-root " + quote(asset_cache_root + "/m8-o7-imported-vegetation-v2") + " --offline-assets" }}} {{if review_submission == "" { "" } else { "--review-submission " + quote(review_submission) }}}

# Render a shardable DQA source batch. Defaults produce ten calibrated views for
# each of ten deterministic seeds: 100 RGB images plus aligned channel sidecars.
render-dqa-source-batch seed_start="0" seed_count="10" images_per_seed="10" shard_index="0" shard_count="1" output_dir="artifacts/dqa/render-source-batch" width="1280" height="720":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/qualification/capture_dqa_render_batch.py --seed-start {{quote(seed_start)}} --seed-count {{quote(seed_count)}} --images-per-seed {{quote(images_per_seed)}} --shard-index {{quote(shard_index)}} --shard-count {{quote(shard_count)}} --width {{quote(width)}} --height {{quote(height)}} --output-dir {{quote(output_dir)}}

# Render lightweight local O8 fixtures as non-acceptance pipeline diagnostics.
render-m8-o8-local-fixtures output_dir="artifacts/milestone-8/o8-local-fixtures" seed="202" profile="rear-family-clutter":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o8-local-fixtures --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Selectively fetch, decimate and prepare the Poly Haven-first O8 development catalog.
prepare-m8-o8-polyhaven-catalog output_dir="artifacts/milestone-8/o8-polyhaven-catalog":
    uv run --locked python scripts/assets/prepare_polyhaven_catalog.py --output-dir {{output_dir}}

# Prepare the Poly Haven catalog plus authenticated BlenderKit gap overlays.
prepare-m8-o8-imported-catalog output_dir="artifacts/milestone-8/o8-imported-catalog" env_file=".env" blender="blender" polyhaven_review_source_root="" blenderkit_review_source_root="":
    uv run --locked python scripts/assets/prepare_imported_asset_catalog.py --env-file {{quote(env_file)}} --blender {{quote(blender)}} --output-dir {{quote(output_dir)}} {{if polyhaven_review_source_root != "" { "--polyhaven-review-source-root " + quote(polyhaven_review_source_root) } else { "" }}} {{if blenderkit_review_source_root != "" { "--blenderkit-review-source-root " + quote(blenderkit_review_source_root) } else { "" }}}

# Fetch one immutable mixed-provider O8 catalog and render it in kinematic Genesis.
render-m8-o8-imported-development asset_manifest output_dir="artifacts/milestone-8/o8-imported-development" catalog_profile="QUICK_PIPELINE_REVIEW" asset_cache_root="":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/assets/render_distributed_asset_catalog.py {{quote(asset_manifest)}} --output-dir {{quote(output_dir)}} --catalog-profile {{quote(catalog_profile)}} {{if asset_cache_root == "" { "" } else { "--cache-root " + quote(asset_cache_root) + " --offline-assets" }}}

# Selectively fetch and prepare the 19-family professional residential PBR catalog.
prepare-m8-residential-textures profile="development" output_dir="data/m8-residential-textures/development":
    uv run --locked python scripts/assets/prepare_residential_textures.py --profile {{quote(profile)}} --output-dir {{quote(output_dir)}}

# Render the existing accepted O2 review scene with Poly Haven PBR materials.
render-m8-textured-environment seed="202" profile="dublin-raised-basement-terrace" texture_manifest="data/m8-residential-textures/review/prepared-texture-catalog.json" output_dir="artifacts/milestone-8/residential-textures":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{quote(output_dir)}} render-m8-o2-house-structural --seed {{quote(seed)}} --profile {{quote(profile)}} --texture-catalog {{quote(texture_manifest)}} --output-dir {{quote(output_dir)}}

# Fetch the immutable 128 px development PBR pack from R2, then render it.
render-m8-textured-development asset_manifest seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/residential-textures":
    PYOPENGL_PLATFORM=egl uv run --locked python scripts/assets/render_distributed_residential_textures.py {{quote(asset_manifest)}} --seed {{quote(seed)}} --profile {{quote(profile)}} --output-dir {{quote(output_dir)}}

# Render transparent glazing and the complete camera-visible basic rooms behind it.
render-m8-interior-background seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/interior-background":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{quote(output_dir)}} render-m8-o2-house-structural --seed {{quote(seed)}} --profile {{quote(profile)}} --output-dir {{quote(output_dir)}}

# Render the actual Genesis fixture that proves the P1 shared geometry path.
render-m8-p1-fixture output_dir="artifacts/milestone-8/p1-fixture":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-p1-fixture --output-dir {{output_dir}}

# Export and validate the generated P1 OpenUSD stage and semantic sidecar.
export-m8-p2-usd-fixture output_dir="artifacts/milestone-8/p2-usd-fixture":
    uv run --locked robot-cleaner --logs-dir {{output_dir}} export-m8-p2-usd-fixture --output-dir {{output_dir}}

# Compare two independent generated P1 stages through canonical USD inventory digests.
check-m8-p2-usd-parity output_dir="artifacts/milestone-8/p2-usd-parity":
    uv run --locked robot-cleaner --logs-dir {{output_dir}} check-m8-p2-usd-parity --output-dir {{output_dir}}

# Render actual Genesis runtime meshes plus normal, semantic, collision, and edge passes.
render-m8-runtime-review scene_id="p1-fixture" output_dir="artifacts/milestone-8/runtime-review":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-runtime-review {{scene_id}} --output-dir {{output_dir}}

# Render actual Genesis P3 defect scenes with failed criterion-specific review verdicts.
render-m8-runtime-review-defects output_dir="artifacts/milestone-8/runtime-review-defects":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-runtime-review-defects --output-dir {{output_dir}}

# Create P4's tiny project-owned source fixture in the owner-visible data directory.
create-m8-runtime-asset-fixture output_path="data/m8-runtime-assets/fixture-source.glb":
    uv run --locked robot-cleaner --logs-dir data/m8-runtime-assets create-m8-runtime-asset-fixture --output-path {{output_path}}

# Prepare an owner-visible local GLB and derive its runtime GLB, texture and referenced USD layer.
prepare-m8-runtime-asset source_glb asset_id="fixture.runtime-asset" target_triangles="1000" source_uri="project://m8/local-asset" source_revision="local-v1" output_dir="data/m8-runtime-assets/prepared":
    uv run --locked robot-cleaner --logs-dir {{output_dir}} prepare-m8-runtime-asset {{source_glb}} --asset-id {{asset_id}} --target-triangles {{target_triangles}} --source-uri {{source_uri}} --source-revision {{source_revision}} --output-dir {{output_dir}}

# Render the exact prepared GLB and the generated referenced USD composition through Genesis.
render-m8-runtime-asset prepared_manifest output_dir="artifacts/milestone-8/p4-runtime-asset":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-runtime-asset {{prepared_manifest}} --output-dir {{output_dir}}

# Render the native height-field plus USD-compiled O1 street/lot base.
render-m8-o1-street-base seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o1-street-base":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o1-street-base --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render every fixed O1 terrain condition through the native height-field and USD street-base path.
render-m8-o1-terrain-cases profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o1-terrain-cases":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o1-terrain-cases --profile {{profile}} --output-dir {{output_dir}}

# Render one sampled O1 case through actual collision-enabled Genesis rigid entities.
render-m8-o1-rigid-collision seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o1-rigid-collision":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o1-rigid-collision --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render one fixed-grade O1 case through actual collision-enabled Genesis rigid entities.
render-m8-o1-rigid-collision-grade seed="202" profile="dublin-raised-basement-terrace" grade="0" output_dir="artifacts/milestone-8/o1-rigid-collision":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o1-rigid-collision --seed {{seed}} --profile {{profile}} --frontage-grade-deg {{grade}} --output-dir {{output_dir}}

# Render O2's actual compiled house meshes in shaded, normal, edge, semantic and collision views.
render-m8-o2-house-structural seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o2-house-structural":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render one O2 case through deliberately rigid Genesis collision entities.
render-m8-o2-rigid-collision seed="202" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o2-rigid-collision":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-rigid-collision --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render fixed O2 settlement-form controls; each contains front, rear and oblique real-3D evidence.
render-m8-o2-structural-forms output_dir="artifacts/milestone-8/o2-structural-forms":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed 201 --profile dublin-reference-01 --output-dir {{output_dir}}/dublin-reference-01
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed 202 --profile dublin-reference-04 --output-dir {{output_dir}}/dublin-reference-04
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed 203 --profile dublin-reference-12 --output-dir {{output_dir}}/dublin-reference-12
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed 204 --profile tralee-reference-01 --output-dir {{output_dir}}/tralee-reference-01
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o2-house-structural --seed 205 --profile tralee-reference-10 --output-dir {{output_dir}}/tralee-reference-10
    uv run --locked robot-cleaner --logs-dir {{output_dir}} index-m8-o2-structural-forms --output-dir {{output_dir}}

# Render actual O3 windows and door assemblies, including close-ups and diagnostic passes.
render-m8-o3-doors-windows seed="701" profile="dublin-zero-setback-bay" output_dir="artifacts/milestone-8/o3-doors-windows":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o3-doors-windows --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render actual O4 complex glazing, including gable, bay, conservatory and cleaning views.
render-m8-o4-complex-glazing seed="101" profile="tralee-multi-glazed-bungalow" output_dir="artifacts/milestone-8/o4-complex-glazing":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o4-complex-glazing --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Record the three O4 operable mechanisms from closed to their declared open state.
render-m8-o4-operable-motion seed="801" profile="dublin-operable-windows" output_dir="artifacts/milestone-8/o4-operable-motion":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o4-operable-motion --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render actual O5 front-garden/access meshes through visual-only Genesis entities.
render-m8-o5-front-garden-access seed="0" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o5-front-garden-access":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o5-front-garden-access --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Repeated full articulated-robot resets on the exact O1 collision heightfield.
qualify-m8-o5-rigid-spawn seed="0" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o5-rigid-spawn":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} qualify-m8-o5-rigid-spawn --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}

# Render actual O6 side/rear/backyard meshes through visual-only Genesis entities.
render-m8-o6-backyard-access seed="2" profile="dublin-raised-basement-terrace" output_dir="artifacts/milestone-8/o6-backyard-access":
    PYOPENGL_PLATFORM=egl uv run --locked robot-cleaner --logs-dir {{output_dir}} render-m8-o6-backyard-access --seed {{seed}} --profile {{profile}} --output-dir {{output_dir}}
