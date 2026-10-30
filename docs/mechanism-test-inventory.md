# Mechanism test inventory

**Provenance.** This file records what the Genesis and rendering test tiers
asserted at commit `9ee95062` (local `main`, 2026-10-29), immediately before
`tests/genesis/` and `tests/rendering/` were deleted by developer-loop PR 1
([plan](../plans/oct-29/developer-loop.plan.md)). The rows were derived from the
test bodies, module markers, fixtures, and helper functions, not from test
names. Where a claim is simulator-neutral it is marked as such, because that
assertion can move to `tests/general` or `tests/environment_generation` and does
not need a simulator to be re-proven.

**How to use it.**
[simulation ADR 03](simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
replaces Genesis with MuJoCo, so every entry in the right-hand column is a
re-proof obligation: a MuJoCo-tier test that makes the same claim about the same
production contract. A row whose target names a pure function or an asset file
is a smaller job than one whose target names a solver behaviour. Do not treat
this file as evidence that anything is currently verified; it is a checklist of
what must be verified again, and the MuJoCo migration's own acceptance documents
own the result.

**Conventions.** `Fixture/step` states how the module reached the simulator:
`genesis_environment` (the normal adapter), a `genesis_case` atlas slot,
`genesis_qualification` (its own process/scene), or "no scene" for pure
computation. Entries marked `genesis_qualification` could not share the ordinary
process-scoped scene and their reason is given in the relevant row.

| Area | Modules | Test functions |
| --- | --- | --- |
| `tests/genesis/environment` | 22 | 107 |
| `tests/genesis/geometry` | 8 | 55 |
| `tests/genesis/robot` | 16 | 72 |
| `tests/genesis/runtime` | 8 | 30 |
| `tests/rendering` | 2 | 2 |
| **Total** | **56** | **266** |

> The test-function count counts each parametrized function once and excludes
> the deleted `tests/genesis/support/scene_catalog.py`, which is a helper module
> with no collected tests. The counts reconcile with
> `rg -c '^def test_|^    def test_' tests/genesis tests/rendering` at the
> deletion commit.

## tests/genesis/environment

### tests/genesis/environment/test_building_structure_review.py

Fixture/step: no scene for the pose assertions; `genesis_case("o2-visual")` and
`genesis_case("o2-collision")` for the two render assertions.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | O2 structural house review derives its cameras from the materialized runtime specification and renders every pass from real geometry. | `render_o2_house_structural_review`, `render_o2_rigid_collision_review`, `house_camera_poses`; the pose derivation is spec-only and portable, the renderer is not. |
| `test_o2_structural_forms_share_the_materialized_terrain_datum` | For 5 seeds/profiles every foundation-plinth corner sits within 0.01 m of `terrain.height_at_m` at that corner. | O1/O2 terrain datum: foundation and heightfield must agree at each corner in the new backend's heightfield sampling. |
| `test_o2_facade_close_up_tracks_the_materialized_aperture_height` | `facade-aperture-close-up` camera position and target z equal the midpoint of the front door/window bounds. | Camera pose derivation from aperture bounds; portable, no solver. |
| `test_o2_robot_view_stays_above_the_camera_location_terrain` | `robot-height-front` camera z equals terrain height under the camera + 1.2 m. | Camera framing against a sampled heightfield; portable. |
| `test_o2_extension_door_detail_tracks_the_complete_door_assembly` | Extension door camera targets the x/z centre of all `rear.extension.*.door.*` bounds at the garden-facing y edge, from positive x and y. | Camera pose derivation; portable. |
| `test_o2_cleaning_head_view_selects_the_least_obscured_reachable_pane` (parametrized seeds 202/205) | The chosen front pane minimises curtain obstruction rank (open < tied < partly-drawn < closed) among reachable panes and stands at least 1.5 m in front of the camera. | Pane selection rule for the cleaning-head view; portable logic, needs MuJoCo pane semantics. |
| `test_o2_cleaning_head_view_falls_back_when_no_front_pane_is_reachable` | With every front pane marked unreachable the camera falls back to a view from behind the target (`position.y < target.y`). | Fallback branch of the same pose derivation; portable. |
| `test_o2_runtime_render_contains_compiled_structural_house` | A 480×360 render of 9 views yields a pending-inspection manifest whose passes are shaded/semantic/normal/edge/world-bounds, `KINEMATIC_VISUAL` with collision disabled, one native terrain material region, 5 structural ids in compiled bounds, `len(artifact_digests) == views*5+1`, and a kinematic interior background that changes no exterior truth. | O2 review render pipeline: segmentation/normal/edge passes, semantic mapping, artifact digests, interior-background role separation. |
| `test_o2_rigid_collision_review_binds_structural_entities` | The collision review declares `GENESIS_RIGID_ENTITY`, collision enabled, `house.main` and a front pane among rigid ids, all bound ids `RigidEntity`, and under the CI proxy exactly the `O2_CI_COLLISION_SEMANTIC_IDS` subset with the CI terrain representation. | Rigid collision-review binding: semantic id → physics entity, and the CI collision subset. |

### tests/genesis/environment/test_ci_terrain_proxy.py

Fixture/step: no scene; pure mesh construction.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Ordinary-CI terrain collision proxy contracts. | MuJoCo heightfield proxy needs an equivalent watertight, extent-preserving mesh. |
| `test_ci_terrain_mesh_preserves_sampled_heights_extent_and_watertightness` | A 7×7 int16 field meshed at grid 4 is watertight, doubles `horizontal_scale` to 0.5, spans exactly 1.5 m in x/y, and its top vertices equal the sampled field values × 0.1. | `terrain_proxy.write_ci_heightfield_mesh`: MuJoCo needs the same sampled-height and extent guarantee for its hfield. |

### tests/genesis/environment/test_complex_glazing_review.py

Fixture/step: `genesis_case("o4-review")` repeated three times for one render.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | O4 complex-glazing review coverage. | `render_o4_complex_glazing_review`. |
| `test_o4_runtime_review_proves_operable_sections_and_hardware` | 160×120 render, exactly the four operable/decorative close-ups (and none of six unsupported glazing views), five passes, `views*5+1` digests, `FAST_KINEMATIC_VISUAL`, a claim boundary that says the preview does not prove joints, and side-hung/top-hung/vertical-sash states whose hardware ids all appear in the runtime mapping. | O4 review: view portfolio, hardware-id↔runtime-mapping closure, claim boundary text. |

### tests/genesis/environment/test_corpus_capture.py

Fixture/step: `genesis_qualification` (marked reason present in module).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Real Genesis RGB/depth/semantic/normal corpus capture evidence. | `capture_genesis_scene_batch` and the render-source manifest; MuJoCo capture replaces this transport. |
| `test_transient_genesis_ids_normalize_to_stable_semantic_classes` | Two images with different transient simulator ids normalise to identical stable class arrays and an identical id→label index, with -1 preserved as unlabelled. | `_normalize_semantic_ids`: semantic-id stability across backend instances; re-express on MuJoCo id layout. |
| `test_real_genesis_capture_writes_aligned_multichannel_frame` | One synthesis unit captures 120×160 rgb/depth/semantic/normal with `FAST_KINEMATIC_VISUAL`, zero rigid entities, semantic values a subset of the index, `PANE` visible, and a source manifest whose revision concatenates generator + renderer revisions. | `capture_genesis_scene_batch` + `genesis_render_source_manifest`: channel alignment, semantic index closure, revision binding. |

### tests/genesis/environment/test_final_runtime_control.py

Fixture/step: no scene (fake scene/entities and monkeypatched builder) for all
but the last four; those are pure control-loop logic.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Contracts for the runtime-faithful integrated M8 manual-control scene. | `load_m8_final_runtime_scene` and its viewer/lifecycle wiring. |
| `test_final_scene_runtime_builds_viewer_before_one_scene_build` | One scene build; deferred viewer presentation, manual controls, realtime manual viewer, review shadows off, SDF resolutions of 16; occluded foliage excluded; terrain registered once; rigid/kinematic/omitted counts 2/1/1; benchmark camera is non-GUI; environment gets `DEVELOPMENT` profile and the prebuilt assembly (scene/ground/robot, deferred presentation). | Final-runtime assembly: single build, entity-role accounting, prebuilt-assembly handoff, execution profile. |
| `test_final_scene_runtime_rejects_deferred_headless_viewer` | Deferring viewer presentation without a viewer raises `M8_FINAL_RUNTIME_DEFERRED_VIEWER_REQUIRES_VIEWER`. | Fail-closed parameter validation; portable. |
| `test_occluded_foliage_is_development_only` | Buried foliage is excluded only under `DEVELOPMENT` with no explicit selection; `PRODUCTION` or an explicit selection keeps it. | Development-only visual cull policy; backend-neutral, keep. |
| `test_offscreen_camera_schedule_is_exactly_thirty_of_one_hundred` | Exactly 30 of 100 ticks are selected for offscreen camera rendering, strictly increasing and unique. | Camera-render schedule; re-express against the new backend's render cadence. |
| `test_final_scene_runtime_destroys_role_mismatch` | A kinematic id delivered as `RigidEntity` raises `M8_FINAL_RUNTIME_ROLE_MISMATCH`, destroys the scene, and releases review runtime twice. | Role verification and teardown-on-failure; backend-neutral. |
| `test_viewer_camera_starts_behind_the_qualified_robot` | Viewer camera position and look-at both sit above the spawn candidate's site z and differ from each other. | `_viewer_pose`; portable. |
| `test_control_parses_optional_grade_and_rejects_moving_reset` | `"auto"`→None, `"3.5"`→3.5, `"steep"` raises; planar speed >0.02 and angular speed >0.05 raise `RESET_PLANAR_SPEED_EXCEEDED` / `RESET_ANGULAR_SPEED_EXCEEDED`. | Stationary-reset gate thresholds; this is the safety threshold set, must be preserved exactly. |
| `test_control_waits_bounded_simulation_time_for_stationary_reset` | Settling runs two batches of 100 steps, records speeds (0.12, 0.08, 0.04), and reports 200 additional steps. | `_settle_stationary_reset` bound: 2×100 steps of simulation time, not wall clock. |
| `test_control_fails_closed_when_reset_never_settles` | A never-settling reset raises after exactly five 100-step batches. | Bounded retry count for reset settling; must not grow silently. |

### tests/genesis/environment/test_final_scene_camera_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | M8 final-review cameras stay inside the robot-relevant lot envelope. | `m8_final_camera_poses` and `_write_dataset_frame`. |
| `test_m8_final_views_are_lot_local_and_never_aerial_surveys` | View ids equal `M8_FINAL_VIEW_IDS`; every camera below 4.0 m and inside x,y ∈ [-2, 15]/[-2, 18]; seven named lot-local views present. | Camera portfolio bounds; portable. |
| `test_final_frame_separates_policy_channels_from_training_truth` | Policy payloads (rgb, depth) are written under `dataset/<view>/policy/`, semantic/normal under `training-truth/`, with `STABLE_RUNTIME_SEMANTIC_ID` granularity and the visible label tuple. | Dataset frame layout and policy/truth separation; backend-neutral, keep as a general-tier contract. |
| `test_final_views_fall_back_when_optional_second_side_passage_is_absent` | A profile without `access.side-passage.secondary` still yields the full view id tuple and a 3-element side-access-west position. | Optional-topology fallback; portable. |
| `test_visual_batch_materialization_does_not_require_a_physics_spawn` | A visual-only specification has non-flat terrain and still produces the full camera set. | Visual-only materialisation without spawn qualification; backend-neutral intent. |
| `test_shared_terrain_entity_uses_native_runtime_semantic_name` | Two keys mapped to one entity collapse to a single `{idx: "terrain.site.heightfield"}` entry. | `_runtime_entity_semantics` deduplication; backend-neutral. |

### tests/genesis/environment/test_genesis_environment.py

Fixture/step: `genesis_environment` (the normal adapter, seed 17).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Headless CPU integration acceptance for the Genesis environment adapter. | `GenesisEnvironment` ↔ MuJoCo environment adapter parity: time, state, contacts, limits, faults. |
| `test_fixed_seed_replay_maps_time_state_contacts_and_limits` | Two seeded 8-step runs agree to 1e-7 on position/velocity/joints, time equals 8×`time_step_s`, mast extension limit is (0, 5), all seven contact sensors present, chassis and both stabilizers not in contact, no faults. | Seeded replay determinism, observation mapping, joint limits, contact sensor set, fault-free nominal run. |
| `test_runtime_kernel_executes_bounded_drive_against_genesis` | A drive command completes at exactly one timestep and advances the environment clock by `time_step_s`. | Runtime↔simulator clock contract: one command = one step, no wall-clock progression. |
| `test_aggregate_mast_extension_distributes_across_physical_stages` | A 2.0 m mast extension succeeds and the aggregate `MAST_EXTENSION` observation reads 2.0 ±0.01. | Aggregate extension coordinate across four nested stages. |
| `test_joint_limit_failure_maps_to_typed_result_and_fault` | A 6.0 m extension is `REJECTED`, reason `JOINT_LIMIT`, records a fault on `mast.extension`, and logs the exact `simulation.command_rejected` payload including `target 6.0 outside [0.0, 5.0]`. | Typed command failure instead of an untyped exception, plus the structured event contract. |
| `test_genesis_cli_writes_runtime_event_artifact` | `genesis-demo --seed 37 --steps 4` exits 0, writes 8 JSONL events, and logs `simulation.environment_ready`. | Delivered demonstration artefact; the MuJoCo equivalent must produce the same lifecycle events. |

### tests/genesis/environment/test_lifecycle.py

Fixture/step: subprocess with a fake `genesis` module, plus direct calls into
`lifecycle`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fast subprocess tests for the process-scoped Genesis lifecycle owner. | Atlas/session ownership is a Genesis-tier construct; MuJoCo needs its own single-scene lifecycle rule, not a port of this class. |
| `test_lifecycle_session_builds_and_tears_down_exactly_once_with_fakes` | Registration freezes, a second build raises `GENESIS_ATLAS_BUILD_ALREADY_COMPLETED`, unknown slots raise `GENESIS_ATLAS_UNKNOWN_SLOT:<id>`, close is idempotent, `init`/build/destroy each occur once, rigid options are CG + GJK + collision on + self-collision off, and warm renderer requests rgb/segmentation/colorized-seg/normal/force. | Lifecycle invariants (one init, one build, one teardown, frozen registration) and the rigid solver option set. |
| `test_ci_atlas_bounds_terrain_grid_without_changing_its_extent` | With `GENESIS_CI_TERRAIN_GRID_SIZE=16` a 193×193 field becomes 16×16 with `horizontal_scale` 3.2 so 15 cells still span 48.0 m. | CI terrain proxy downsampling preserves extent. |
| `test_ci_atlas_deadline_has_a_stable_failure_reason` | The atlas deadline raises `GENESIS_CI_ATLAS_TIMEOUT:0.01s`. | Stable timeout reason code rather than an opaque timeout. |

### tests/genesis/environment/test_opening_assembly_review.py

Fixture/step: `genesis_case("o3-review")`; one assertion is pure generation.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | O3 doors and base window assemblies review coverage. | `render_o3_doors_windows`. |
| `test_o3_runtime_review_has_window_and_door_closeups_with_all_passes` | 960×720 render with ten named views, five passes, Genesis colorized segmentation, `FAST_KINEMATIC_VISUAL`, an explicit `NOT_EVALUATED_O4_SIDE_HUNG_SECTIONS_REQUIRED` operability claim, camera revision `m8-o3-assembly-cameras-v3`, four soiling classes, CC0 fingerprint texture with declared accumulation/scaling, 10 texture instances per pane, five-pass removal progress, ≥4 target panes, two approach windows, `views*5+7` digests. | O3 review: soiling-texture parameters, removal granularity/order, operability claim boundary. |
| `test_film_opacity_accumulates_toward_pane_top` | A moderate film's top quarter mean exceeds the bottom quarter mean by more than 2×, no zero pixels, and removing 4 of 10 instances leaves opacity at 0.6× the complete mask (±0.5). | `film_opacity_textures` / `opacity_after_removed_instances`: soiling accumulation and partial-removal math, asset-bound but solver-free. |

### tests/genesis/environment/test_outdoor_access_review_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fail-closed contracts for O5/O6/O7 visual review entry points. | Review entry points and texture/pose preparation. |
| `test_runtime_foliage_surface_discards_resized_alpha_bleed` | A 2×2 RGBA texture with alpha (0,253,254,255) becomes opacity (0,0,255,255) after `_runtime_texture_surface`. | Alpha bleed handling in texture preparation; backend-neutral. |
| `test_o5_review_rejects_uninspectable_resolution_before_materialization` | `(63,64)` raises `O5_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL` before any materialisation. | Minimum-resolution fail-closed gate; keep. |
| `test_o6_review_rejects_uninspectable_resolution_before_materialization` | `(64,63)` raises `O6_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL`. | Same gate for O6. |
| `test_outdoor_review_portfolios_include_dedicated_access_evidence` | O5 includes five named access close-ups and excludes three named views; O6 includes seven named views; O7 includes nine named views. | View portfolio content; portable. |
| `test_access_review_poses_follow_zero_one_and_two_access_topology` | Zero/one/two side passages produce zero/one/two `-entry` O6 views, and `side-gate-closeup` / `side-gate-secondary-closeup` appear only with the matching topology in O5. | Topology-driven camera inclusion; portable. |
| `test_o7_review_rejects_uninspectable_resolution_before_materialization` | `(63,64)` raises `O7_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL`. | Same gate for O7. |
| `test_o7_materialized_tree_preserves_assembled_crown_height` | Tree root and trunk bottoms agree within 0.01 m and the canopy centre is more than 2.5 m above the trunk centre. | Tree assembly bounds; asset/spec check, solver-free. |
| `test_o7_neighbour_hedge_closeup_looks_from_the_customer_garden` | The neighbour-hedge camera x lies within 1.6 m in front of the hedge's minimum x. | Camera pose derivation; portable. |
| `test_shaded_review_preserves_imported_cutout_materials` | Imported cutout assets are dropped from flat shaded colours, foliage-core keeps `(0.12,0.31,0.08)`, brick `(0.48,0.22,0.14)`. | `_shaded_surface_colours` material policy; portable. |

### tests/genesis/environment/test_procedural_environment.py

Fixture/step: `genesis_case("procedural-scene")` and
`genesis_case("procedural-render")`; one pure compositing assertion.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Headless materialisation of M8 neutral scene specifications. | `GenesisProceduralScene` and the residential demo. |
| `test_generated_scene_materializes_with_stable_semantic_ids_and_steps` | Collision disabled, terrain present, semantic ids in object order, deduplicated entity count equals terrain + non-box/gable/pane objects, every entity uses `KinematicSolver`, street-context visuals collapse to one `KinematicEntity`, and the profile's source reference is recorded. | Semantic-id→entity mapping, deduplication policy, kinematic-only materialisation. |
| `test_cli_writes_a_real_genesis_residential_review_render` | `residential-environment-demo --seed 202 --profile rear-family-clutter` writes a manifest and an overview PNG. | Delivered environment demo artefact. |
| `test_review_panorama_replaces_only_flat_rasterizer_background` | Compositing replaces exact background pixels only and leaves non-background pixels untouched. | `composite_review_panorama`; backend-neutral. |

### tests/genesis/environment/test_residential_load_contract.py

Fixture/step: no real scene; fakes plus a fixture registration bundle.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | LOAD-1 residential assembly contracts without constructing Genesis. | `load_registered_residential_bundle` and the prebuilt-assembly path; mostly backend-neutral. |
| `test_admitted_o5_o6_bundle_assembles_one_terrain_robot_and_role_mapping` | One build; spawn pos matches the candidate; robot is `RigidEntity`; builder gets `build=False`, spec seed, 3 solver substeps, accepted rigid options, terrain SDF 16, aggregate static collidables; robot velocity zeroed across 20 dofs; role mapping is terrain/aggregate rigid + semantic-named kinematic; configuration digest length 64; stage/sidecar digests match; `scene_id` embeds the neutral manifest hash; observation context carries mapping and calibration; bound environment gets time step 0.01, 3 substeps, 1.5 s settle. | Bundle→entity binding, digest closure, and prebuilt-assembly parameters. |
| `test_reset_ablation_materializes_only_explicit_static_members` | Selected statics plus all terrain-bound ids are the only `selected_semantic_ids`; exactly one robot positioning call. | Reset-ablation selection; backend-neutral. |
| `test_reset_ablation_selection_preserves_source_order_and_prefix` | Prefix mode keeps source order, separates qualification-neighborhood, missing, and additional ids, and preserves `additional_prefix_count`. | `select_reset_ablation_members`; pure logic. |
| `test_reset_ablation_selection_rejects_invalid_prefix_contract` | Missing count raises `PREFIX_REQUIRED`; out-of-range count raises `PREFIX_OUT_OF_RANGE`. | Same function's failure paths. |
| `test_static_collidables_compile_to_one_usd_rigid_body` | The aggregate prim has `RigidBodyAPI`, one Xform child per entry, every child reference-bearing, and no joints anywhere. | `write_static_collidable_aggregate_usd`: static aggregation into one rigid body. |
| `test_static_aggregate_loads_as_one_fixed_usd_entity` | The morph uses the aggregate prim path with `fixed=True`, `collision=True`, `visualization=True`, `convexify=False`, `watertighten=0`. | `_static_aggregate_morph`; loader options are the contract. |
| `test_prebuilt_runtime_reuses_scene_without_backend_initialization` | A prebuilt assembly sets scene/ground/robot and never calls `get_genesis_module`. | Prebuilt-assembly contract: no second backend initialisation. |
| `test_prebuilt_runtime_preserves_existing_manual_viewer` | A scene that already has a viewer keeps it and skips runtime initialisation. | Viewer ownership. |
| `test_prebuilt_runtime_reveals_deferred_manual_viewer_once` | `present_manual_viewer()` sets visibility exactly once across two calls. | Deferred presentation is idempotent. |
| `test_prebuilt_runtime_rejects_viewer_ownership_mismatch` | Assembly `show_viewer=False` with `show_viewer=True` raises `GENESIS_PREBUILT_ASSEMBLY_VIEWER_MISMATCH`. | Fail-closed viewer ownership check. |
| `test_runtime_mapping_disagreement_is_destroyed_before_build` | A corrupted entity name raises `LOAD_RUNTIME_ENTITY_NAME_MISMATCH` and the scene is destroyed. | Validation ordering and teardown. |
| `test_nonterrain_visual_context_cannot_enter_the_rigid_solver` | A kinematic-visual sidecar entry delivered as `RigidEntity` raises `LOAD_RUNTIME_ENTITY_KIND_MISMATCH`. | Role/kind verification (visual cannot become physical). |
| `test_unadmitted_spawn_fails_before_genesis_materialization` | A fabricated spawn id raises `LOAD_SPAWN_NOT_ADMITTED` and the materializer is never called. | Admission before materialisation; safety-relevant ordering. |

### tests/genesis/environment/test_residential_load_fixture.py

Fixture/step: fixture export only; the last test is `genesis_qualification`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fixture-only LOAD-1 admission-to-materialisation tests. | `load_registered_fixture_bundle`. |
| `test_envf_admits_the_exact_p2_export_contract_without_pxr_parsing` | `FilesystemArtifactVerifier().verify` accepts the exported artifact set with no findings. | Artifact verification without USD parsing; backend-neutral. |
| `test_load_binds_each_accepted_sidecar_member_without_reexport` | Bindings preserve sidecar order and map semantic id → locator → entity name for both entity kinds, and the scene is not destroyed on success. | 1:1 sidecar→runtime binding; portable. |
| `test_load_destroys_scene_after_runtime_mapping_divergence` (parametrized 5 mutations) | Mapping-set/path and entity-set/name/kind mutations raise the matching `LOAD_RUNTIME_*` reason and destroy the scene. | Five distinct binding-failure reasons; keep the taxonomy. |
| `test_load_rejects_inventory_or_exporter_before_genesis` (parametrized 2) | Stale inventory or wrong exporter revision raises `LOAD_STAGE_INVENTORY_MISMATCH` / `LOAD_EXPORTER_REVISION_MISMATCH` and never calls the builder. | Pre-materialisation provenance gate. |
| `test_load_observes_actual_genesis_entity_kinds_for_every_p2_sidecar_member` | A real load produces 5 bindings with both kinds, names equal to semantic ids. (`genesis_qualification`: entity-family proof needs an independent role-aware scene.) | Real entity-kind observation; must be re-run on MuJoCo's entity model. |

### tests/genesis/environment/test_residential_preview_contract.py

Fixture/step: no real scene; fake Genesis module.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Admitted-bundle visual preview without constructing Genesis. | `render_registered_residential_preview`. |
| `test_preview_consumes_exact_stage_and_writes_labeled_visual_only_bundle` | Reads the registered stage, builds with `build=False`, `visual_only=True`, terrain scales 0.25/0.005, preview revision `m9-residential-admitted-preview-v6`, canonical camera revision, terrain-bound ids and a diffuse texture, zero rigid entities, pending inspection, one PNG per view plus a contact sheet, spawn camera looking forward, robot named `p0_robot`, scene stepped and destroyed. | Visual-only preview contract and its artifact set. |
| `test_preview_destroys_scene_when_any_source_entity_is_not_kinematic` | A `RigidEntity` source raises `NON_KINEMATIC_ENTITY`, destroys the scene, and writes no manifest. | Visual preview cannot smuggle physics entities. |

### tests/genesis/environment/test_residential_textures.py

Fixture/step: no scene for most; three tests call
`genesis_surface_for_material` with the real `genesis` module.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Professional materials on existing review geometry. | Texture/UV preparation plus the material→surface mapping. |
| `test_review_uv_box_preserves_dimensions_and_metric_face_scales` | A 2×3×4 box keeps its extents, has 24 UVs spanning u∈[0.25,3.25], v∈[0.5,4.5], one face's corners exactly metric, and all face normals point outward. | `_review_uv_box_path` metric UV authoring; meshes re-usable, mapping backend-neutral. |
| `test_narrow_front_pier_keeps_facade_world_x_texture_phase` | A pier narrower in x than y gets `offset_u = min_x/3.0 + seeded phase`. | `_joined_facade_uv_mapping` phase continuity; portable. |
| `test_displacement_strengthens_prepared_normal_without_geometry` | Normal-map enhancement keeps shape, changes pixels, and shifts the red channel by more than 1 on average. | `_enhance_normal_map`; image-only. |
| `test_directional_material_variation_never_selects_a_quarter_turn` | 64 seeded wall transforms only ever rotate by 0 or 2 quadrants. | `_seeded_uv_transform` half-turn constraint; portable. |
| `test_curtain_colourways_match_within_an_opening_and_vary_across_house` | The east/west panels of one opening share a colour and the house has at least 3 distinct curtain colours. | `_seeded_parameter_colour` consistency rule; portable. |
| `test_generated_gable_mesh_receives_vertical_planar_uvs` | A 4 m wide, 2 m tall gable mesh gets UV spans of exactly 4.0 and 2.0. | `_review_uv_mesh_path` planar projection; portable. |
| `test_review_glass_keeps_raster_transparency` | Glass maps to a smooth surface with RGBA `(0.72,0.86,0.94,0.28)`. | `genesis_surface_for_material` glass appearance; must be re-expressed as MuJoCo material/alpha. |
| `test_review_glass_respects_explicit_zero_opacity` | `opacity=0.0` yields alpha exactly 0.0. | Same mapping, explicit override. |
| `test_review_privacy_glass_is_milky_but_still_translucent` | Privacy glass is `(0.80,0.88,0.90,0.58)` with 0 < alpha < 1. | Same mapping, privacy variant. |

### tests/genesis/environment/test_rigid_spawn_qualification.py

Fixture/step: `genesis_qualification` + `genesis_case("robot")` +
`genesis_robot_mode("rigid")` + rendering.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Full-physics O5 default-spawn acceptance. | `render_o5_rigid_spawn_qualification`: the P0 spawn qualification gate itself. |
| `test_o5_default_spawn_repeats_with_rigid_support_and_no_unintended_contact` | All seven pass flags set; 3 repetitions with 3 observations each; exactly one terrain and one robot entity; physics revision `m8-o5-residential-rigid-v1`, 3 substeps, seed 0, spawn sampler `m8-o5-frontage-spawn-v1`, sampling seed 4133136969219323816; initial wheel gaps ≤0.01 m; every observation has ≥4 supported wheels and ≥3 in contact; every frame written. | Rigid spawn stability, repeatability, support contact, and unintended-contact gate. This is the single most important O5 acceptance to re-prove. |

### tests/genesis/environment/test_scene_composition_validation.py

Fixture/step: no real scene for the mutation tests; one parametrized test over
`FIXED_PROFILES`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Acceptance mutations for M8 CMP-3 full composition validation. | Composition validator and review materialisation. |
| `test_overview_geometry_batches_preserve_every_source_surface` | Render batching groups batchable objects by appearance, leaves soiling-textured objects out, and preserves exact vertex and face counts. | `_render_box_batches`: batching must not drop or duplicate geometry. |
| `test_context_glazing_uses_muted_opaque_review_appearance` | Non-target glazing stays `GLASS` with review appearance `(0.22,0.36,0.42)` and no texture. | Review appearance policy; portable. |
| `test_procedural_collision_is_explicit_and_role_bounded` | A statically collidable object is colliding only when `collision_enabled=True`; a kinematic-visual object is never colliding. | `_morph_for_geometry` collision opt-in; the core non-colliding-visual invariant. |
| `test_collision_disabled_procedural_entities_use_kinematic_solver` | Collision-disabled static and all kinematic visuals get the kinematic solver; a colliding static gets none (rigid). | `_material_for_role`: solver selection by role, not by entity class. |
| `test_every_fixed_scene_compiles_to_complete_composition_evidence` (parametrized over `FIXED_PROFILES`) | Every profile's compiled object ids equal its object ids and `SceneValidator` passes. | Composition completeness; backend-neutral. |
| `test_invalid_polygon_and_parent_cycle_have_distinct_reasons` | A self-intersecting lot gives `INVALID_POLYGON`; a parent cycle gives `COMPOSITION_CYCLE`. | Validator reason taxonomy. |
| `test_missing_anchor_and_window_reference_have_distinct_reasons` | A bad anchor gives `INCOHERENT_JOIN`; a bad window id gives `MISSING_REFERENCE`. | Same. |
| `test_context_escape_unsupported_and_floating_support_fail_closed` | Out-of-lot, unsupported, and floating mutations give `LOT_CONTEXT_ESCAPE`, `UNSUPPORTED_OBJECT`, `FLOATING_OBJECT`. | Same. |
| `test_unintended_intersection_clearance_and_partial_scene_fail_closed` | Overlap, clearance, and truncated compiled ids give `UNINTENDED_INTERSECTION`, `CLEARANCE_FAILURE`, `INVALID_PARTIAL_SCENE`, and the partial scene cannot be materialised. | Same, plus materialisation refusal. |
| `test_spatial_and_genesis_materialization_do_not_branch_on_semantic_kind` | Neither the spatial-query source nor the procedural materialiser mentions `SceneObjectKind`. | Static source gate; backend-neutral, but the path changes with MuJoCo. |

### tests/genesis/environment/test_simulation_dependencies.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Pinned CPU-only simulation dependency baseline. | Dependency pins; obsolete with Genesis, replaced by MuJoCo pins. |
| `test_pinned_torch_build_is_cpu_only` | Installed torch is 2.13.0 with `torch.version.cuda is None`. | CPU-only wheel pin for the simulator stack. |
| `test_pinned_genesis_distribution_is_installed` | `genesis-world` is 1.2.2 and `genesis` is importable. | Genesis pin; deleted with the dependency. |

### tests/genesis/environment/test_single_pane_genesis_scenario.py

Fixture/step: `genesis_qualification` (five-substep PBD scene).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | M4-gated M5 single-pane scenario. | `run_single_pane_genesis_scenario`: the M5 policy-to-motion integration gate. |
| `test_genesis_single_pane_completes_with_measured_soft_brush_contact` | Scenario `single-pane-genesis-v1` with `p0-feasibility-v1` safety parameters reaches coverage 1.0, 5 completed passes, edge/rinse complete; events start `RUN_STARTED` and end `CLEANING_RESULT`; motion evidence reports `SOFT_CONTACT`, brush revision, articulation controller `m3-r3-articulation-v1`, compression inside the brush bounds, recovery error inside bounds, final extension 0 and elevation at rest. | M5 job completion driven by measured brush contact, and the event ordering contract. |

### tests/genesis/environment/test_site_navigation_genesis_scenario.py

Fixture/step: `genesis_qualification` (multi-pose episode exceeds 30 s).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Measured wheel-driven M7 acceptance. | `run_site_navigation_genesis_scenario`: the M7 navigation gate. |
| `test_two_window_job_uses_measured_genesis_chassis_motion` | Physics seed 41; visited sequence exactly west → east → job-completion; 2 panes; final position (1.0, 1.0) ±0.08; drive controller `m3-r2-wheel-v2`; all four wheels contacted; no chassis contact; arrival error ≤0.08 m. | Navigation completion with measured chassis motion, window ordering, and arrival tolerance. |

### tests/genesis/environment/test_street_base_review.py

Fixture/step: no scene for the material/pose/digest assertions;
`genesis_case("o1-review")`, `"o1-collision"`, `"o1-profile-terrain"` for the
render and loader assertions.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Real runtime-camera evidence for the compiled O1 base stage. | `render_o1_street_base`, `render_o1_rigid_collision_review`, the O1 terrain adapter and its evidence collectors. |
| `test_corner_side_road_is_a_native_terrain_material_region` | The side road's terrain texel is exactly `(36,38,41)` and that colour never appears inside the house footprint. | `o1_terrain_material_texture`: per-region terrain colour zones and their exclusion under buildings. |
| `test_reference_ground_finishes_are_native_terrain_material_regions` (parametrized 3) | Side drive, lawn, and gravel are terrain-bound regions with exact texel colours `(121,113,99)`, `(53,106,43)`, `(112,105,90)`. | Same texture contract for reference profiles. |
| `test_o1_runtime_review_renders_compiled_street_base_with_native_terrain` | 960×720, mapping/stage/manifest written, five passes, `site.road` maps to `m8.native.terrain`, three views present, adapter revision recorded, 64-hex review and terrain digests, `KINEMATIC_VISUAL` with collision disabled, every per-view pass digest equals the file hash, and terrain evidence says `ownership_valid: true`. | O1 review artifact and digest closure. |
| `test_o1_runtime_review_rejects_too_small_images` | A 63-wide render raises `O1_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL`. | Minimum-resolution gate. |
| `test_o1_review_configuration_digest_changes_with_camera_or_resolution` | Changing resolution or a camera position changes the digest. | `o1_review_configuration_digest` must bind both. |
| `test_o1_camera_review_uses_kinematic_entities_for_actual_geometry` | All runtime entities from a visual-only build are `KinematicEntity`, every terrain-bound id maps to the single `m8.native.terrain`, and no `m8.native.terrain.patch.*` entities exist. | Kinematic-only review, single native terrain, and patch prohibition. |
| `test_o1_profile_metadata_cannot_reintroduce_terrain_patches` | Passing a terrain profile still yields one native terrain and no patch entities. | Same invariant under profile metadata. |
| `test_o1_profile_terrain_without_the_compiled_field_fails_closed` | A profile without a compiled height field raises `GENESIS_TERRAIN_PROFILE_REQUIRES_COMPILED_HEIGHT_FIELD` and never touches Genesis. | Fail-closed precondition; portable intent. |
| `test_o1_compiled_height_field_has_distinct_ground_material_regions` | The texture is uint8 RGB containing tarmac, lawn, paving/brown, and gravel/stone colours, and road/crossing/driveway centres carry their material's exact colour. | Terrain material mapping by `SurfaceMaterial`. |
| `test_o1_rigid_collision_review_binds_actual_collision_entities` | `GENESIS_RIGID_ENTITY`, collision enabled, terrain SDF 16, CI grid 16 with the CI representation, every rigid id typed `RigidEntity`, image digest matches. | Rigid review collision binding and CI collision proxy. |
| `test_o1_fixed_frontage_grades_are_measured_from_materialized_datums` | Measured grades for requested 3/12/30° are 3/7/7°; the 3° case is within 0.5°; steep cases cap elevation difference at 1.5 m and report `atan2(rise, run)` within 0.1°; 3° allows driving, 7° is grade-rejected, 7° with terraces is manual-required. | Frontage-grade measurement, the 1.5 m cap, and the drive-support decision thresholds. |
| `test_o1_terrain_portfolio_materializes_each_case_once` | The portfolio materialises each of 7 terrain cases plus 3 frontage grades exactly once with no duplicate digests. | Portfolio deduplication and call accounting. |

### tests/genesis/environment/test_terrain_collision_crop.py

Fixture/step: no scene for the bounds assertion; a real fixture stage for the
two loader assertions.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Reachable terrain crop and lean content cull. | `reachable_terrain_bounds`, physics-eval content toggles, terrain crop. |
| `test_reachable_bounds_contain_spawns_routes_and_clamp_to_terrain` | The reachable bounds clamp to the heightfield extent, contain every qualified spawn and every route point, and are strictly smaller than the full field in both axes. | Reachable-bounds computation: containment is the safety-relevant part. |
| `test_physics_eval_build_culls_visuals_and_splits_terrain` | In physics-eval mode the visual id is absent from entities and mapping, the static id is present, terrain is a `RigidEntity`, and no kinematic surround entities exist. | Content culling and terrain split for physics builds. |
| `test_rendering_build_adds_low_poly_surround_kinematic` | In rendering mode terrain stays rigid and at least one kinematic surround entity is added. | Rendering surround proxy; not a physics claim. |

## tests/genesis/geometry

### tests/genesis/geometry/test_geometry_contract_fixture.py

Fixture/step: `genesis_case("p1-fixture")`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Real simulator smoke evidence for the M8 P1 shared geometry fixture. | `render_p1_fixture`. |
| `test_p1_fixture_materializes_nested_pitched_polygon_and_imported_geometry` | 960×720 non-empty render; exactly six semantic ids; bounds for every non-terrain id; runtime bounds for all six; AABB error ≤1e-6 m; 64-hex geometry digest; collision disabled; one visible entity per semantic id; 1–8 render attempts. | Geometry fixture materialisation: nested/pitched/extruded/imported forms and AABB agreement. |

### tests/genesis/geometry/test_imported_assets_stage.py

Fixture/step: no scene for export assertions; one
`genesis_qualification` for referenced-USD materialisation.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | O8 prepared mesh assets in the integrated O7 scene. | `export_o8_imported_assets_stage`, `export_o8_catalog_stage`, `load_o8_runtime_meshes`. |
| `test_o8_stage_composes_hash_bound_ordinary_meshes_instead_of_boxes` | Seven asset ids are exported as real meshes whose prims carry `m8:runtime_glb_sha256` equal to the entry digest and an `m8:asset_id`, and each digest resolves in the runtime mesh map. | Mesh-backed asset delivery with hash binding instead of box proxies. |
| `test_o8_isolated_stage_applies_clearance_only_to_dynamic_families` | Only `DYNAMIC_RIGID` families get `max(0.03, height × ratio)` clearance; every other family sits at 0. | Spawn-clearance policy by asset family. |
| `test_o8_referenced_assets_materialize_when_root_has_no_rotation_op` | A referenced-USD scene with `visual_only=True` materialises and exposes an `asset.vehicle.*` mapping. (`genesis_qualification`: deliberately exercises raw referenced-USD construction.) | Referenced-USD loading path; MuJoCo needs its own mesh-reference loading proof. |

### tests/genesis/geometry/test_openusd_export.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | P2 deterministic generated-stage evidence. | OpenUSD export/validation pipeline. |
| `test_fixture_export_is_deterministic_and_maps_geometry_to_one_root_prim` | Two exports are byte-identical; entries are sorted, prim/geometry/locator paths unique; entity name = semantic id, locator = `genesis.entity:<id>`, visibility true, collision matches role except kinematic; all four roles appear; the nested parent is an Xform over a Cube child; every geometry prim's parent is its entry prim. | Export determinism, unique locators, role↔collision rule, prim nesting. |
| `test_pxr_import_is_confined_to_openusd_boundary` | Only the listed OpenUSD and Genesis geometry modules import `pxr`. | Static import-boundary gate. The Genesis-listed files leave with Genesis; the boundary itself must be re-declared for MuJoCo. |
| `test_sidecar_validator_rejects_stale_and_missing_prim_mappings` | A stale inventory raises `USD_SIDECAR_STALE_INVENTORY`; a missing entry raises `USD_STAGE_EXTRA_PRIM`. | Sidecar↔stage cross-validation. |
| `test_sidecar_validator_rejects_prim_path_collisions` | Duplicate prim paths raise `USD_SIDECAR_PATH_COLLISION`. | Same. |
| `test_sidecar_validator_rejects_runtime_delivery_mutations` (parametrized 5) | Wrong locator, name, visibility, collision flag, or geometry form each raise their specific `USD_SIDECAR_*` reason. | Delivery-field validation taxonomy. |
| `test_stage_world_bounds_match_neutral_geometry_within_tolerance` | Every exported prim's USD world bounds equal the neutral geometry bounds within 1e-6. | USD↔neutral geometry parity. |
| `test_stage_validator_rejects_geometry_inventory_mutation` | Translating one prim after export raises `USD_STAGE_STALE_INVENTORY`. | Digest catches geometry edits. |
| `test_stage_validator_rejects_unsupported_geometry_and_native_duplication` | A Sphere raises `USD_UNSUPPORTED_PRIM_TYPE`; a second native terrain prim raises `USD_NATIVE_CONTENT_DUPLICATION`. | Unsupported-geometry rejection and single-native-terrain rule. |
| `test_export_measurement_records_nonzero_stage_and_sidecar_costs` | Export time, stage bytes, sidecar bytes are non-zero and the prim count is 5. | Measurement plumbing. |
| `test_parity_report_records_two_deterministic_stage_exports` | Both exports have 5 prims and identical byte size; both digests are set and a parity file is written. | Parity report contract. |
| `test_incremental_inventory_digest_matches_full_readback` | Carrying an inventory across three layered exports yields the same digest as re-reading each layer. | Incremental digest correctness (an optimisation invariant). |
| `test_validate_fixture_stage_still_fails_closed_without_inventory` | A tampered `stage_inventory_digest` raises `USD_STAGE_STALE_INVENTORY` when validated from disk. | The fast path cannot bypass re-validation. |

### tests/genesis/geometry/test_openusd_stage.py

Fixture/step: `genesis_case("openusd-role-aware")` for the loader mapping test;
`genesis_qualification` for the cold/warm parity benchmark; the rest raise
before building.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Loading evidence for generated OpenUSD fixture stages. | `materialize_usd_boxes`, `build_usd_fixture_scene`, `verify_p2_fixture_parity`. |
| `test_genesis_materializes_generated_openusd_fixture` | The naive loader refuses a mixed-role stage with `USD_MIXED_ROLE_STAGE_REQUIRES_ROLE_AWARE_LOADER`. | Role-awareness is mandatory, not optional. |
| `test_role_aware_loader_rejects_unknown_selected_semantic_ids` | Unknown ids raise `GENESIS_SELECTED_SEMANTIC_IDS_UNKNOWN:fixture.unknown`. | Selection validation. |
| `test_role_aware_loader_rejects_unknown_surface_opacity_texture_ids` | Unknown opacity-texture ids raise `GENESIS_SURFACE_OPACITY_TEXTURE_IDS_UNKNOWN:fixture.unknown`. | Texture-id validation. |
| `test_role_aware_loader_materializes_usd_meshes_from_sidecar_prim_paths` | The materialised mapping equals semantic id → sidecar geometry prim path. | 1:1 loader mapping. |
| `test_p2_fixture_parity_observes_native_usd_and_genesis_contracts` | Cold and warm runs both report 5 prims, 6 entities, 2 meshes, 0 materials, ≥6 rendered entities; every binding's USD and runtime AABB error is within tolerance with matching name/locator; the kinematic visual has collision off and zero contacts after a step; a native-box comparison matches contact counts and reset bounds; RSS growth is within budget; a constrained stage-bytes budget raises `P2_FIXTURE_PERFORMANCE_BUDGET_EXCEEDED:stage_bytes`; native site integration places the robot inside terrain with 5 stage entities. (`genesis_qualification`: separate scene construction is the point.) | USD→physics parity including collision/contact equality, plus the performance budget gate. |

### tests/genesis/geometry/test_scene_content_toggles.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Scene content toggles and terrain collision cropping. | `SceneContentToggles`, `terrain_proxy` crop helpers. |
| `test_default_toggles_preserve_full_dressing` | Defaults and `rendering()` include visuals, textures, and surround terrain. | Preset definitions; portable. |
| `test_physics_eval_only_drops_every_visual_source` | `physics_eval_only()` drops all three visual sources. | Same. |
| `test_fast_rendering_keeps_textures_and_visuals` | `fast_rendering()` keeps textures and visuals. | Same. |
| `test_presets_are_field_overridable` | A single field can be overridden without changing the others. | Same. |
| `test_crop_index_window_covers_span_and_clamps` | A window covering [0,4] m at 0.25 m spacing on a field starting at -16 m is indices 64–80. | `crop_index_window` index math. |
| `test_crop_index_window_clamps_to_field_extent` | An out-of-range span clamps to 0–192. | Same, clamping. |
| `test_cropped_mesh_is_watertight_and_smaller_than_full` | A cropped 41×41 field mesh is watertight, has fewer faces than the full mesh, and its origin is at or below the requested bounds. | Cropped heightfield mesh validity; re-express for MuJoCo hfield. |

### tests/genesis/geometry/test_street_base_stage.py

Fixture/step: `genesis_case("o1-openusd")`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Materialisation proof for the O1 compiled street/base stage. | `export_o1_street_base_stage` + `materialize_usd_boxes`. |
| `test_o1_compiled_street_base_materializes_with_native_terrain` | `site.road` and `site.drain.frontage` map to their `/geometry` prims and the heightfield id is not a USD mapping. | Terrain is native, not stage geometry. |

### tests/genesis/geometry/test_terrain_evidence.py

Fixture/step: no scene for the generator/coordinate assertions; the
`@pytest.mark.genesis` cases build the runtime specification (which triggers
Genesis terrain preparation).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | O1 terrain, join, and ground-ownership acceptance evidence. | `collect_o1_terrain_evidence` and the O1 terrain generator. |
| `test_o1_seeded_frontage_grade_uses_a_zero_biased_normal_distribution` | Over 2048 seeds grades stay within ±30°, include both signs, and gentle (≤5°) sites outnumber steep (≥20°) ones 2:1; the sampler is deterministic. | Frontage-grade distribution; pure sampling, portable. |
| `test_o1_signed_grade_binds_road_and_house_pad_in_both_directions` | ±30° produce ±1.5 m target rise with a 1.5 m cap by magnitude; 12° also caps at 1.5 m; up/downhill share the transition type. | Signed grade model and the 1.5 m elevation cap. |
| `test_o1_materialized_downhill_grade_keeps_the_signed_pad_on_the_single_map` | A -12° runtime case reports -1.5 m rise, negative measured grade, and every foundation corner within 0.01 m of terrain height. | Signed downhill terrain and pad/terrain agreement. |
| `test_o1_fixed_terrain_cases_supply_height_normal_grade_roughness_and_support` | Seven seeds cover all seven terrain cases; every probe is `SUPPORTED` with upward normal; the flat case has zero height range and roughness; seven distinct field digests; all joins valid; drive sites carry four joins and `drive_support:allowed`, no-drive sites two. | Terrain case coverage, join sets, and drive-support decisions. |
| `test_o1_evidence_rejects_a_partial_driveway_assembly` | Removing `site.driveway.crossing` raises `O1_EVIDENCE_PARTIAL_DRIVEWAY_ASSEMBLY`. | Fail-closed driveway assembly. |
| `test_o1_ground_ownership_evidence_rejects_a_customer_drive_across_lot_boundary` | Shifting `terrain.driveway` 0.1 m across the boundary raises `O1_EVIDENCE_GROUND_OWNERSHIP_OR_JOIN_INVALID`. | Ground-ownership evidence. |
| `test_o1_steep_frontage_exports_steps_terraces_and_retaining_faces` | A 30° export contains stair, terrace, split retaining-wall west/east prims (never the unsplit id), and an entrance-path support. | Steep-access export contents. |
| `test_o1_grade_access_components_are_visible_or_explicitly_supported` | At 12° four step tops rise strictly from the drive to below the landing; at 30° the support spans stair bottom to path bottom, flanks abut the support and the foundation, and flank heights match. | Access assembly geometry; solver-free assertions. |
| `test_o1_moderate_hardscape_walking_planes_follow_materialized_grade` | At 12° drive/path walking planes match terrain height within 0.03 m at both interior ends, the landing is unrolled and sits on terrain, and the drive start top matches the crossing top within 0.03 m. | Sloped walking-surface agreement with the heightfield. |
| `test_o1_downhill_moderate_steps_follow_the_actual_drive_endpoint` | At -12° the drive end top exceeds descending step tops which exceed the landing; the first gap is <0.16 m; step 4 abuts the landing; each runtime step sits above terrain and every support abuts its step and the floor. | Downhill endpoint math (not the AABB high corner) and support stacking. |
| `test_o1_road_facing_grade_camera_clears_the_road_slab` | The road-facing camera is ≥4 m above the road top, >3 m above its target, and targets the house-pad datum y. | Camera pose derivation; portable. |
| `test_o1_robot_height_camera_uses_entrance_path_without_driveway` | With no driveway the robot-height camera frames the entrance path (x centre, 1.8 m before the near edge, target 0.45 m inside the far edge at path top). | No-drive framing fallback; portable. |
| `test_o1_steep_retained_fill_is_required_by_machine_readable_join_evidence` | A 30° case reports the five steep join ids and all are valid. | Retained-fill join evidence. |
| `test_o1_downhill_steep_path_uses_measured_native_terrain_support` | A -30° case reports `steep-downhill-entrance-path-to-terrain` valid and no uphill `steep-entrance-path-to-support`. | Downhill steep access must not require uphill fill. |
| `test_o1_fixed_frontage_grade_cases_measure_materialized_datums_and_access` | 3/12/30° map to continuous-slope / slope-steps-landing / terraces-retaining-stairs with allowed / grade-rejected / manual-required; rise is positive; joins valid; ten stair tops step by ≤0.16 m; stair pitch ≈31°; outcome tags include steps-required and manual-required. | Grade-to-decision mapping and stair geometry. |
| `test_o1_grade_compiler_declares_grid_adjustment_before_terrain_materialization` | 12° declares a 0.25 m grid, a -0.09 m adjustment, all four datum edges, a 12.0 m road-to-pad run, and the road centre sits at the road top within 0.005 m. | Grid-alignment declaration before materialisation. |
| `test_o1_graded_site_mounts_customer_components_on_materialized_ground` | Six customer components (garden bed/deck/rear ground, tree trunk, vehicle, boundary wall) sit no more than 0.01 m below terrain at their footprint. | Components follow the graded ground. |
| `test_o1_steep_site_varies_native_lawn_roughness_without_disturbing_support` | West lawn roughness ≥0.15 m, east roughness 0.02–0.095 m and lower than west; road centre at road top within 0.005 m; foundation corners within 0.01 m. | Roughness zones distinct while support stays exact. |
| `test_o1_random_uniform_lawn_relief_changes_with_the_profile_seed` | Two seeds at 30° produce different height samples. | Lawn relief is seeded, not fixed. |
| `test_o1_uneven_grass_is_not_flattened_across_the_active_lot` | An `uneven-grass` profile varies ≥0.05 m across the stay region and its first spawn candidate is qualified. | Non-flat terrain must reach spawn qualification. |
| `test_final_terrain_is_compiled_before_preregistered_spawn_selection` (parametrized 2 seeds) | For two known-hard seeds the candidate is qualified, uses sampler `m8-o5-frontage-spawn-v3`, wheel gaps ≤0.01 m and equal to `terrain_aligned_reset` output, with matching z and quaternion. | Terrain-first spawn selection and the reset alignment math. |
| `test_o1_continuous_grade_native_pad_supports_every_foundation_corner` | At 3° every foundation corner matches terrain height within 0.01 m. | Pad/terrain agreement on a continuous slope. |

### tests/genesis/geometry/test_visual_batch.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Immutable collision-disabled visual batching. | `add_static_visual_batches`, `VISUAL_BATCH_REVISION`. |
| `test_equal_appearance_cubes_share_one_entity_and_keep_triangle_locators` | Two equal-appearance cubes become one entity, locators are triangle ranges, the merged file starts with the batch revision, has 24 faces and two `g semantic_` groups. | Visual batching correctness: merging without losing per-object triangle addressing. |
| `test_dynamic_and_explicitly_excluded_cubes_are_not_batched` | A `DYNAMIC_RIGID` object and an explicitly excluded visual are neither batched nor materialised. | Batching eligibility rules; the dynamic exclusion is a physics-safety rule. |
| `test_authored_meshes_share_one_entity_and_keep_variable_triangle_locators` | Mixed triangle/quad meshes batch into one entity with per-object triangle ranges (0-0, 1-2) and three faces total. | Authored-mesh batching. |
| `test_repeated_imported_meshes_decode_one_template_per_file_revision` | Two objects referencing one GLB decode it exactly once per file revision. | Imported-mesh template caching; a performance invariant. |

## tests/genesis/robot

### tests/genesis/robot/test_articulation_motion_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fast deterministic checks for the R3 articulation-control contract. | `ArticulationParameters`, `move_towards`, and the public limit constants. |
| `test_manual_control_bounds_match_the_accepted_robot_contract` | Public yaw/elevation/extension limits and max velocities equal `ArticulationParameters`, mobility hold targets match the per-stage sum, and all public constants agree. | Single source of truth for M3-R1 joint limits. |
| `test_extension_coordinate_is_distributed_across_four_nested_stages` | Extension splits equally across four physical stages (2.5 → 0.625 each), aggregates back, uses 0.01–4.995 controller targets, and enforces 0–1.25 physical limits. | Aggregate↔physical extension mapping. |
| `test_stabilizer_support_target_is_bounded_and_takes_at_least_half_second` | The support target lies inside the axis limits, applies to both legs, and needs ≥0.5 s at max velocity. | Stabilizer deployment timing. |
| `test_every_axis_declares_bounded_controller_and_failure_parameters` | All four axes have lower<upper, positive gains/velocities/tolerances/residual speeds/timeouts, and one force limit per joint. | Controller parameter completeness; keep as a backend-neutral contract. |
| `test_velocity_limited_profile_progresses_without_endpoint_assignment` | `move_towards` advances by exactly the max delta, clamps at the target, and crosses zero correctly. | Velocity-limited approach replaces endpoint assignment. |
| `test_velocity_limited_profile_rejects_invalid_inputs` (parametrized 4) | NaN current/target/delta and zero delta raise `ValueError`. | Fail-closed input validation. |
| `test_invalid_axis_configuration_fails_closed` | Equal bounds, wrong force-limit count, collapsing target margins, and a joint-name count mismatch all raise. | Configuration invariants. |

### tests/genesis/robot/test_articulation_motion.py

Fixture/step: `genesis_qualification` + `genesis_case("robot")` +
`genesis_robot_mode("rigid")`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Full-physics acceptance for R3 stabilizer and mast control. | `GenesisArticulationEvaluator`: the M3-R1 articulation motion gate. |
| `test_stabilizers_deploy_progressively_into_bilateral_support` | Deployment completes in ≥0.5 s, lands within 0.005 of the target, and both feet contact at the end. | Progressive stabilizer deployment with bilateral ground contact. |
| `test_yaw_elevation_and_extension_have_sampled_controller_trajectories` | Each axis completes with ≥20 non-terminal progress samples, monotone progress, no first-sample teleport, final error ≤0.01, and final speed below the axis limit (0.02/0.02/0.03). | Measured servo trajectories per axis, not teleports. |
| `test_extension_retracts_through_the_same_controller_without_teleporting` | Retraction 5.0→0.0 completes with ≥20 samples, monotone progress, final error ≤0.01, speed ≤0.03, and ≥20 distinct commanded targets. | Retraction symmetry. |
| `test_nominal_sequence_remains_inside_limits_and_stability_envelope` | Every sample is finite, inside joint limits, roll and pitch below 0.0873 rad, drift <0.02 m, and full extension reaches (1.25,)×4. | Stability envelope during mast motion. |
| `test_stop_timeout_and_limit_rejection_leave_finite_held_state` | Stop→`STOPPED`, timeout→`TIMED_OUT`, over-limit→`REJECTED` with no commanded targets and a reason; final position stays in range; all failure states finite and at residual speed. | Failure-state semantics; must be preserved exactly. |
| `test_accepted_trajectory_uses_no_post_reset_state_setter` | The whole suite ran with `set_pos`/`set_quat`/`set_qpos`/`set_dofs_*` patched to fail. | No post-reset state writes: the anti-cheat invariant for every mechanism claim. |

### tests/genesis/robot/test_brush_contact_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fast deterministic checks for the R4 coarse-brush contract. | `BrushParameters`, `BrushBenchmarkComparison`. |
| `test_default_brush_stays_inside_the_frozen_particle_and_geometry_bounds` | Particle size 0.050 m (≥0.015), ≤500 particles, brush 0.060×0.380×0.120 m, backing thinner than brush depth, compression 0.002–0.020 m, carrier clearance ≥0.002 m, hold ≥0.5 s, recovery ≤1.0 s. | The frozen R4 brush parameter envelope. |
| `test_invalid_brush_configuration_fails_closed` (parametrized 5) | Undersized particle, over-thick backing, elevation outside 0.1–0.6, and zero particles raise. | Parameter validation. |
| `test_benchmark_requires_soft_contact_to_stay_inside_both_budgets` | Soft contact must be >40× the visual-only step time and within both the step-time and particle budgets; slow or 529-particle runs fail. | The cost gate for soft brush contact. |

### tests/genesis/robot/test_brush_contact.py

Fixture/step: `genesis_qualification` (PBD scene cannot share the rigid atlas).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Full-physics acceptance for the R4 attached PBD brush. | `GenesisBrushContactEvaluator`, `brush_contact_passes`. |
| `test_soft_contact_has_exactly_one_bounded_backing_attached_brush` | Exactly one soft entity; 0 < particles ≤ max; attached and exposed particle sets are non-empty, proper subsets, and disjoint. | Brush topology: one attached soft brush, bounded particle count. |
| `test_facade_normal_contact_compresses_without_carrier_or_particle_crossing` | Maximum compression 0.010 ±0.003 m, carrier clearance ≥0.002 m at every phase, all states finite. | Compression magnitude and non-penetration of the carrier. |
| `test_hold_and_recovery_remain_attached_and_bounded` | Hold ≥0.5 s, recovery ≤1.0 s, attachment error within the parameter bound, recovery error ≤0.002 m. | Contact hold/recovery timing and attachment integrity. |
| `test_complete_r4_numeric_acceptance_passes` | `brush_contact_passes` is true for the whole run. | The composite R4 numeric gate. |
| `test_contact_trajectory_uses_no_post_reset_state_setter` | The run executed with all post-reset state setters patched to fail. | Anti-cheat invariant for R4. |

### tests/genesis/robot/test_elastic_mast.py

Fixture/step: `genesis_qualification`, `xdist_group("genesis-r3e")` (own
reduced-beam topology).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Direct acceptance for R3E elastic-mast mechanics. | `GenesisElasticMastEvaluator`, `validate_load`. |
| `test_invalid_or_excessive_loads_fail_closed_with_structured_codes` | NaN load → `INVALID_MECHANICS`; 10.01 N → `EXCESSIVE_DEFLECTION`; 8 N passes. | Load validation and fault codes. |
| `test_evaluator_rejects_excessive_load_before_initializing_genesis` | An excessive load raises before any simulator initialisation. | Fail-fast ordering. |
| `test_full_reach_mast_bends_in_two_axes_and_recovers_passively` | At 5 m: 52 elastic dofs, 27 collision geometries, gravity deflection >0.01 m, loaded deflection >0.04 m (x) and >0.08 m (y), magnitude within 20% of the analytical value, curvature increases under load, recovery deflection <0.001 m and head speed <0.005 m/s, all with post-reset setters patched to fail. | Two-axis passive bending, analytical agreement, and passive recovery of the elastic mast. |

### tests/genesis/robot/test_robot_actuation_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Fast contracts for robot actuation diagnostics. | `MobilityHoldViolation`. |
| `test_mobility_hold_violation_preserves_measured_joint_detail` | The error carries joint name, measured 0.201, and error -0.059 in its message. | Diagnostic message content; keep as a general-tier contract. |

### tests/genesis/robot/test_robot_atlas.py

Fixture/step: fake scene and morphs.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Selection-aware robot atlas assembly. | `prepare_robot_atlas` and `GenesisRobotEntityMode`. |
| `test_visual_selection_builds_only_noncolliding_kinematic_robot` | Visual mode builds exactly ground + `p0_robot`, both non-colliding and kinematic, with three cameras. | Render-only robot: no collision participation. |
| `test_rigid_selection_builds_one_robot_and_visual_only_pane` | Rigid mode builds ground + single non-colliding kinematic pane + `p0_robot`; ground and robot collide with SDF 16; the robot merges fixed links but keeps cleaning head, three cameras, and both stabilizer feet; three cameras. | One articulated rigid robot with the minimal link set and explicit SDF resolution. |

### tests/genesis/robot/test_robot_description_geometry.py

Fixture/step: no scene; parses `ROBOT_DESCRIPTION` XML.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Structural contracts for the R1 robot assembly. | The URDF (`ROBOT_DESCRIPTION`); MuJoCo's MJCF/URDF model must satisfy the same structure. |
| `test_drive_wheels_are_collidable_inertial_continuous_joints` | Chassis is 0.75×0.4×0.15; all four wheels have inertia, a cylinder collider, a continuous y-axis joint, and sit laterally outside the shell. | Four real, collidable, inertial wheels outside the chassis. |
| `test_mast_preserves_turntable_and_attachment_contracts` | Yaw joint offset x=-0.15, yaw base radius 0.19 in visual and collision, boom parented to the trunnion, actuator body and rod present. | Reviewed turntable assembly. |
| `test_r3_controller_limits_match_each_controlled_urdf_joint` | Every `ArticulationParameters` physical limit equals the URDF joint limit. | Controller↔model limit agreement (M3-R1). |
| `test_complete_r1_inventory_has_visible_and_collision_assemblies` | 15 named links have visual + collision + inertial with origin; 7 named links are visual-only without collision. | Physical/visual role split per link. |
| `test_chassis_has_no_unapproved_visual_equipment_deck` | No chassis visual box of size `0.58 0.31 0.04`. | Removal of the unapproved deck. |
| `test_articulation_and_camera_frames_keep_stable_semantic_names` | Six named joints and four named camera links exist with the declared parents; the rear camera is rotated π; the elevated camera extends prismatically; the sleeve offset is off-axis in x and y. | Stable semantic frames for runtime contracts. |
| `test_hidden_servo_drives_the_exterior_yaw_plate` | The yaw joint is revolute, chassis→yaw base, z-axis, and no `mast_yaw_servo` link exists. | Hidden actuation, no separate servo body. |
| `test_neutral_elevation_actuator_pieces_share_one_axis` | At 0.26 rad the actuator body angle equals rod angle + 0.26 and equals the geometric endpoint angle within 5e-4; the rod is shorter than the base-to-anchor distance. | Actuator visual alignment at neutral elevation. |
| `test_brush_face_has_depth_and_coarse_tuft_rows` | Cleaning head has ≥2 visuals and the brush face ≥8, the brush has no collision, head y > x, and the head camera is offset in +x. | Brush visual depth and tuft rows without pre-empting R4. |
| `test_retracted_mast_stages_are_nested_and_retain_overlap_at_full_travel` | Boom 1.5 m; four 1.45 m stages each travel 1.25 m leaving 0.20 m overlap, chained through passive y/x joints, head at 1.45 m, contracted reach 1.5 m, maximum reach 6.5 m. | Nested-stage travel and overlap at full extension. |
| `test_r5e_passive_bending_stations_are_fixed_topology_and_two_axis` | Five `mast_elastic_y_n`/`x_n` pairs are revolute about y and x with ±0.20 rad limits, entered from the elevation joint. | Passive two-axis bending topology (R5E). |
| `test_retracted_stabilizers_are_attached_and_inside_chassis_shell` | Both legs are 0.3 m with 0.3 rad deployment, foot at the leg origin, x-axis rotation, and folded feet stay inside the chassis half-extents in x, y, z. | Folded support geometry stays inside the shell. |
| `test_elevated_camera_slider_retains_overlap_at_full_extension` | At maximum extension the camera pole bottom stays below the sleeve top. | No visual gap at full extension. |

### tests/genesis/robot/test_robot_review_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | R1 visual-review portfolio contracts. | `ROBOT_REVIEW_CAMERAS`, `ROBOT_ARTICULATION_CAMERAS`, `ROBOT_REVIEW_POSES`, `ROBOT_YAW_REVIEW_POSES`, `_write_collision_review_urdf`. |
| `test_review_portfolio_covers_required_canonical_and_detail_views` | Exactly 12 named views. | Review portfolio content; portable. |
| `test_articulation_review_uses_reach_specific_overview_cameras` | Exactly midpoint and maximum articulation cameras. | Same. |
| `test_combined_articulation_poses_remain_inside_urdf_limits` | Minimum/midpoint/maximum poses expand extension across the four joints and every target is inside the URDF limit. | Review poses cannot exceed model limits. |
| `test_yaw_review_changes_only_the_rotating_turntable_axis` | Left/centre/right differ only in `mast_yaw` (-1.0/neutral/+1.0). | Yaw review isolation. |
| `test_collision_review_is_derived_only_from_canonical_collision_geometry` | The review URDF keeps all links, has no collision elements, and every visual geometry byte-equals the source collision geometry. | Collision review cannot invent geometry. |

### tests/genesis/robot/test_robot_sensor_capture_contract.py

Fixture/step: no scene (fake entities/cameras).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | M9 robot-mounted capture contracts. | `capture_all_camera_channels`, `_attach_and_calibrate`, `_relative_sensor_pose`, `M9_ROBOT_MOUNTED_SENSOR_RIG`. |
| `test_capture_separates_policy_payloads_from_simulator_training_truth` | One capture per role with rgb+depth under `policy/`, semantic+normal under `training-truth/`, no semantic in policy, visible labels include the wall and robot, `4×roles+1` digests, contact sheet written. | Policy/training-truth channel separation; backend-neutral. |
| `test_attachment_calibration_uses_instantiated_robot_link_frames` | The front-drive camera's robot_from_sensor translation is (0.445, 0, 0.1); every camera is attached to a link and moved. | Calibration derived from actual link frames. |
| `test_relative_sensor_pose_rotates_world_delta_into_robot_frame` | A half-turned chassis produces translation (1,0,0) and quaternion (0.5,0.5,-0.5,-0.5). | Frame math; pure. |

### tests/genesis/robot/test_runtime_elastic_mast.py

Fixture/step: `genesis_qualification` (five solver substeps required).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Integrated R5E mast acceptance. | `GenesisEnvironment` elastic-mast state and faults. |
| `test_r5e_articulates_loads_recovers_and_fails_closed` | 10 elastic dofs with matching revision; for extensions 0/2.5/5.0 m the mast reaches each extension ±0.01, stays level and nearly stationary; a 5 N transverse load deflects within 20% of the analytical value; removal recovers within tolerance and residual speed; the named two-axis load moves both axes by >0.001 m and recovers; a 50 N load invalidates state, faults `ELASTIC_MAST_EXCESSIVE_DEFLECTION`, and rejects water. All with post-reset setters patched to fail. | Integrated R5E observation, load, recovery, and fault boundary in one entity. |

### tests/genesis/robot/test_runtime_mechanism_binding.py

Fixture/step: `genesis_case("robot")` + `genesis_robot_mode("rigid")`; two
tests are `genesis_qualification`; a second module-scoped environment adds the
R4 contact fixture.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | R5 runtime binding to the R2–R4 mechanisms. | The runtime↔mechanism binding for drive, mast, and brush. |
| `test_runtime_drive_persists_wheel_targets_and_physically_stops` | A 0.20 m/s drive moves 0.25–0.55 m forward with <0.05 m lateral and a physical stop leaves planar speed <0.02 m/s and all wheel targets zero. | Persistent wheel targets, measured travel, and physical stopping. |
| `test_runtime_accepts_sustained_repeated_manual_drive_commands` | 260 idle/straight/curved/stop cycles drive forward, end below 0.02 m/s, and raise no faults. | Sustained manual driving without faults. |
| `test_runtime_reproduces_reverse_and_curved_r2_cases` (parametrized 3) | Reverse, left, and right curves land in their longitudinal and yaw windows; speed settles <0.02 m/s; post-release travel <0.10 m. | Reverse/curve envelope through the runtime, not the evaluator. |
| `test_runtime_mast_uses_multistep_servos_and_deployed_stabilizers` | A full out-and-return mast move takes ≥100 observation sequences; yaw 0.60, elevation 0.30, extension 5.00, both stabilizers 0.285 ±0.005; return holds the mobility pose; pause keeps every joint; brush is `VISUAL_ONLY` with revision `m3-r4-pbd-brush-v1`; controller revisions are bound. | Multi-step servo motion plus stabilizer deployment through the runtime. |
| `test_runtime_mast_velocity_crosses_old_waypoint_without_timeout_and_holds` | 60 velocity commands at -0.3 rad/s reach yaw ≈ -0.9 ±0.03 without timeout, and a zero-velocity command ends motion with no faults. | Held manual velocity is persistent motion, not chained settles. |
| `test_runtime_drive_above_r2_actuator_limit_fails_stopped` | 0.50 m/s is `REJECTED` with `ACTUATOR_LIMIT`, motion inactive, wheel targets zero. | Actuator-limit rejection is stopped and typed. |
| `test_runtime_safe_actions_zero_wheels_and_reach_measured_stop` (parametrized pause/watchdog/fault/e_stop) | Every safe action zeroes wheel targets, settles below 0.02 m/s, travels <0.10 m, and pause/watchdog end `PAUSED`. | Four safe-stop paths reach a measured stop. |
| `test_runtime_soft_contact_reproduces_r4_compression_and_recovery` | With the contact fixture: 76 particles, zero rest compression, compressed 0.002–0.020 m, recovery within 0.002 m of zero, mast deflection changes under contact and recovers within 0.010 m, state valid, no faults. (`genesis_qualification`: PBD bounds.) | Runtime-driven soft contact: the M5 mechanism path end to end. |

### tests/genesis/robot/test_runtime_mechanism_hot_path.py

Fixture/step: fake robot/mechanisms; no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Call-boundary coverage for the mechanism step loop. | The hot-loop write/read budget. |
| `test_idle_step_does_not_rewrite_persistent_controller_targets` | Two idle preparations write no position or velocity commands. | Unchanged targets are not resent. |
| `test_changed_articulation_targets_use_one_indexed_controller_write` | A changed yaw target produces exactly one indexed position write covering all eight controlled joints and no velocity write. | One batched write per change. |
| `test_mast_axis_step_is_not_commanded_twice_before_physics` | A mast axis step issues exactly one position command. | No double command within a tick. |
| `test_mechanism_state_reads_each_dof_tensor_once` | One observation reads position and velocity tensors once each. | One device read per tensor per observation. |
| `test_unchanged_elastic_load_is_not_rewritten_each_step` | Repeated preparation with an unchanged load issues exactly one force command; a reference-load change issues one more. | Load writes are change-driven. |

### tests/genesis/robot/test_wheel_motion_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Controller and metric contracts for direct R2 wheel motion. | `GenesisWheelMotionEvaluator`, `WheelDriveParameters`, `WheelMotionResult`. |
| `test_differential_targets_follow_radius_track_calibration_and_signs` | ±0.20 m/s → ±2.0 rad/s on all wheels; 0.15 m/s + 0.30 rad/s → (0.2625, 0.2625, 2.7375, 2.7375) and the mirrored pair for negative yaw. | Differential-drive target math, signs, and per-side ordering. |
| `test_differential_targets_fail_closed_above_wheel_speed_limit` | Exceeding a 2.0 rad/s limit raises `wheel target exceeds`. | Limit rejection before actuation. |
| `test_result_metrics_are_relative_to_start_heading_and_release_pose` | Longitudinal 0.4, lateral 0, planar 0.4, yaw 0.5, post-release 0.1 for the constructed samples. | Metric definitions relative to start heading and release pose. |
| `test_quaternion_conversion_preserves_roll_pitch_yaw_signs` | Identity quaternion → zero angles; a +π/2 yaw quaternion → yaw +π/2. | Quaternion→RPY sign convention. |

### tests/genesis/robot/test_wheel_motion.py

Fixture/step: `genesis_qualification` + `genesis_case("robot")` +
`genesis_robot_mode("rigid")`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Full-physics R2 wheel-ground propulsion. | `GenesisWheelMotionEvaluator`: the M3-R1 wheel motion gate. |
| `test_wheels_physically_drive_forward_and_reverse` | Forward travel 0.25–0.55 m with <0.05 m lateral and <0.10 rad yaw; reverse is negative and within 25% of forward, with the same lateral/yaw bounds. | Wheel-driven forward/reverse symmetry. |
| `test_differential_wheels_produce_bounded_left_and_right_curves` | Left yaw 0.35–0.85 rad, right mirrored, both with ≥0.15 m planar displacement. | Bounded differential curves. |
| `test_zero_targets_stop_and_robot_remains_supported_and_stable` | Settled speed <0.02 m/s, travel <0.10 m, ≥3 wheels in contact, all wheels observed in contact, chassis never in contact, wheel bottoms ≥-0.002 m, roll and pitch <10°, height change <0.03 m. | Stopping while remaining supported and stable. |
| `test_fixed_seed_replay_reproduces_final_planar_pose` | Repeated forward case matches position within 1e-4 m and yaw within 1e-4 rad. | Seeded replay determinism. |
| `test_accepted_trajectory_uses_no_post_reset_state_setter` | The suite ran with all post-reset state setters patched to fail. | Anti-cheat invariant for R2. |

### tests/genesis/robot/test_wheel_motion_review.py

Fixture/step: `genesis_qualification` + `genesis_case("robot")` +
`genesis_robot_mode("rigid")` + rendering.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Executable rendered evidence for M3 R2. | `render_wheel_motion_review`. |
| `test_r2_review_writes_passing_metrics_and_ordered_motion_frames` | Numeric acceptance and fixed-seed replay pass, review pending; four cases each pass numerically and emit every `R2_FRAME_PHASES` frame with a non-empty file and a digest. | Motion review artefact: ordered frames plus numeric verdict. |

## tests/genesis/runtime

### tests/genesis/runtime/test_genesis_observation_reads.py

Fixture/step: fake robot/mechanisms; no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Step-coherent observation reads. | The observation/read budget of the environment step. |
| `test_full_observation_is_materialized_once_per_step` | Two observations without stepping are equal but not identical; after one step the sequence advances; the step reads qpos/contact once and position/velocity twice (safety + observation); a full observation adds one read per tensor. | One coherent sample per step with an explicit read count. |
| `test_development_step_isolates_visualizer_and_samples_safety_at_ten_hz` | Two development steps disable visualizer update/refresh, advance 0.02 s, and read position/velocity once for two ticks. | Development profile: visualizer isolation and 10 Hz safety sampling. |
| `test_production_step_retains_every_tick_safety_sampling` | Production reads position/velocity on each of two ticks. | Production profile keeps every-tick sampling. |
| `test_bare_scene_baseline_executes_no_application_loop_work` | The bare-scene benchmark steps without advancing the environment clock and performs zero application reads. | A clean baseline measurement for the hot-loop benchmark. |
| `test_development_profile_samples_ten_of_one_hundred_and_profiles_all_stages` | 100 development steps produce 10 safety samples, 0 viewer updates, 10 position/velocity reads, and per-stage samples of 100/100/10/10. | Two-rate scheduling and per-stage profiling counts. |
| `test_mast_pose_read_does_not_materialize_a_broad_observation` | `observe_mast_pose` returns yaw/elevation/extension and reads only the position tensor. | Narrow reads for mast pose. |
| `test_brush_compression_read_skips_base_velocity_and_contact_tensors` | `observe_brush_compression` returns None while reading only position. | Narrow reads for brush compression. |

### tests/genesis/runtime/test_manual_viewer_controls.py

Fixture/step: fake viewer; real `genesis` logger module.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Manual viewer key ownership. | `set_manual_viewer_visible`, `manual_viewer_options`, `register_manual_viewer_controls`, `MANUAL_VIEWER_CONTROLS`. |
| `test_manual_viewer_visibility_uses_pinned_backend_window` | Visibility toggles propagate to the pinned pyrender window in order. | Same. |
| `test_manual_viewer_visibility_fails_closed_without_backend_window` | A viewer without the window raises `GENESIS_MANUAL_VIEWER_WINDOW_UNAVAILABLE`. | Fail-closed viewer access. |
| `test_manual_viewer_keeps_native_help_without_default_shortcuts` | Options are help on, default keybinds off. | The viewer must not inherit default keybinds. |
| `test_realtime_manual_viewer_has_one_bounded_presentation_profile` | Realtime options add a fixed resolution, refresh rate, and `realtime_factor=None`. | Realtime presentation profile. |
| `test_robot_controls_register_native_genesis_press_and_release_actions` | 18 controls register 36 keybinds (press/release, no hold), each overloadable with a callback that emits the right event, and a debug log records 18 controls/36 keybinds/native_keybinds/overwrite. | The full manual control binding table and its log event. |
| `test_manual_viewer_registration_logs_failure` | A rejecting viewer re-raises and logs `simulation.manual_viewer_keybinds_registration_failed` with the error type. | Failures are logged, not swallowed. |
| `test_mast_uses_navigation_keys_in_the_visible_viewer` | Mast yaw/raise/lower/extend/retract use arrows and page up/down; J/L/I/K/U/O are unbound. | Key ownership so browser/native bindings cannot collide. |

### tests/genesis/runtime/test_runtime_assets.py

Fixture/step: `genesis_case("runtime-asset-direct", "runtime-asset-composed")`,
`"runtime-asset-review"`.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Prepared GLB runtime asset path. | `render_prepared_runtime_asset`, `render_composed_runtime_asset_reference`, `render_prepared_runtime_asset_review`. |
| `test_asset_review_cameras_frame_the_prepared_mesh_bounds` | Three named poses frame the prepared bounds: front below min y, side beyond max x, front target at the bounds centre plus 0.5 m. | Camera framing from prepared bounds; portable. |
| `test_genesis_renders_the_exact_prepared_glb_and_composed_stage_references_usd_layer` | Direct render reports the prepared GLB hash and `runtime_mesh` collision; the composed stage references the USD layer; the USD-referenced render reports the layer hash and the same binding; both images are pixel-identical. | Direct-GLB and USD-reference renders must be identical. |
| `test_genesis_rejects_tampered_or_over_budget_prepared_runtime_mesh` | An 11-triangle budget raises `ASSET_RUNTIME_TRIANGLE_BUDGET_EXCEEDED`; appended bytes raise `ASSET_RUNTIME_HASH_MISMATCH`. | Asset hash and triangle-budget gates. |
| `test_genesis_runtime_asset_review_writes_hash_bound_actual_render_passes` | Pending review with matching GLB and USD hashes, `KINEMATIC_VISUAL`/non-colliding visual-only claim, three views, six passes, 18 digest-verified artifacts, and a non-zero shaded image. | Asset review artefact and digest closure. |

### tests/genesis/runtime/test_runtime_review_contract.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | P3 provenance and verdict rules independent of rendering. | `neutral_fixture_checks`, `RuntimeReviewEvidenceKind`, evidence digesting. |
| `test_neutral_fixture_declares_inspectable_and_unavailable_criteria` | Every criterion is present with `NORMALS_TOPOLOGY` at `NOT_IMPLEMENTED` and four criteria `NOT_APPLICABLE`. | Honest verdict vocabulary; keep. |
| `test_genesis_camera_evidence_has_stable_digest` | Two identical camera evidences produce the same digest. | Evidence digest determinism. |
| `test_diagram_or_reconstructed_bounds_cannot_be_runtime_review_evidence` (parametrized 2) | Bounds diagrams and reconstructed images raise `P3_NON_RUNTIME_REVIEW_EVIDENCE:<kind>`. | Only real renders may count as evidence; this is the anti-fabrication gate. |

### tests/genesis/runtime/test_runtime_review_defects.py

Fixture/step: `genesis_case` for five defect slots.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | P3 adversarial cases must be real rasters with failed verdicts. | `render_runtime_review_defect_portfolio`. |
| `test_runtime_review_defects_render_real_genesis_failure_evidence` | All five defect ids render 320×240 Genesis-camera evidence with `FAIL` verdicts mapped to the right criterion and pass id, matching image hashes, and more than 8 unique colours. | The review pipeline can actually detect inverted normals, floating/intersecting geometry, wrong scale, and bad collision fit. |

### tests/genesis/runtime/test_runtime_review.py

Fixture/step: `genesis_case("p1-review")` repeated three times.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | P3 proof that review images are camera renders of runtime geometry. | `render_runtime_fixture_review`. |
| `test_runtime_review_writes_real_genesis_passes_and_runtime_mapping` | Scene `p1-fixture`; six mappings; six passes; fixture and native-terrain digests; `GENESIS_CAMERA` evidence with a 64-hex digest and every criterion present; terrain delivery `native-genesis-terrain` and stage delivery `openusd-stage` with AABB error ≤1e-6; orthographic-equivalent calibrations at 2000 m with ≤0.007 scale distortion and far plane beyond it; the perspective view is a pinhole; shaded/normal raster richness and pass distinctness; every view×pass file present. | Review evidence provenance, camera calibration model, and per-pass raster distinctness. |
| `test_runtime_review_rejects_unknown_scene` | An unknown scene id raises `RUNTIME_REVIEW_UNKNOWN_SCENE`. | Fail-closed scene selection. |

### tests/genesis/runtime/test_safety_schedule.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Safety sampling profiles. | `ElasticSafetySampleScheduler`, `GenesisExecutionProfile`. |
| `test_development_profile_selects_ten_of_one_hundred_physics_ticks` | Development rate is 10 Hz, selects every 10th of 100 ticks, period 0.1 s. | Two-rate safety sampling. |
| `test_production_profile_selects_every_physics_tick` | Production samples all 100 ticks at 0.01 s. | Production keeps every tick. |
| `test_safety_scheduler_rejects_nonintegral_or_excessive_rates` | 30 Hz into 100 Hz raises "must divide physics rate"; 101 Hz raises "cannot exceed physics rate". | Rate validation. |

### tests/genesis/runtime/test_viewer_schedule.py

Fixture/step: no scene.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Simulation-time viewer update selection. | `ManualViewerUpdateScheduler`. |
| `test_manual_viewer_selects_thirty_of_one_hundred_physics_ticks` | 30 Hz selects 30 of 100 ticks starting (0,4,7,10). | Viewer cadence and phase. |
| `test_noninteractive_scene_keeps_every_visualizer_update` | Disabled scheduling returns true every tick. | No dropped updates without a viewer. |
| `test_manual_viewer_schedule_resets_and_rejects_invalid_rates` | Reset reproduces the same first 8 selections; 101 Hz raises. | Reset determinism and validation. |

## tests/rendering

### tests/rendering/offline/test_blender_offline_renderer.py

Fixture/step: real Blender subprocess (skipped when `blender` is absent).

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Offline Blender renderer packaging and pass alignment. | `BlenderOfflineRenderer` and `scripts/rendering/blender_worker.py`; simulator-independent, but it consumes scene packages produced by the deleted tier. |
| `test_blender_reuses_one_textured_scene_and_emits_aligned_passes` | One scene import on prepare, a cache hit on the second prepare, identical semantic ids and bounds, ≥1 reused mesh instance and image; render imports no scene, uses one camera, one successful sample with a camera matrix matching the request within 1e-6, depth landmarks present, every `RenderPass` artifact with semantic/material indexes and pixel counts, a 96×64 non-flat RGB image, all artifacts on disk, no temp files. | Offline render passes over a prepared scene package: the renderer contract survives, the package producer must be re-pointed at the MuJoCo scene source. |

### tests/rendering/robot/test_genesis_robot_render.py

Fixture/step: `genesis_case("robot")` + `genesis_robot_mode("visual")` +
rendering.

| Test | Claim | MuJoCo re-proof target |
| --- | --- | --- |
| `(module)` | Headless visual acceptance for the checked-in robot model. | The robot URDF/MJCF render. |
| `test_robot_preview_is_valid_png_with_visible_blue_robot` | The real robot renders a 360×480 PNG with more than 500 pixels in the blue surface range. | The robot model is actually visible and correctly coloured when rendered. |

## tests/genesis/support/scene_catalog.py

Not a test module: a 267-line deterministic pre-build catalog used by
`tests/conftest.py`. It maps a `genesis_case` slot id to a
`GenesisSceneBlueprint` (prepare callback, seed, and per-slot scene content),
constructing blueprints for the environment, geometry, robot, runtime, and
visual-review slots so one process-scoped scene can serve them all. It is the
mechanism behind the "one `init`, one scene, one build" CI budget, and it is
deleted with the tier.

The MuJoCo tier does not need an equivalent unless it chooses a shared-scene
optimisation; if it does, the same rule applies: build once from an immutable
specification digest, and let each test lease only the slots it asserts on.

## What was simulator-neutral and should not be lost

These rows assert production contracts that need no simulator, and they are the
cheapest to restore. They are worth moving to `tests/general` or
`tests/environment_generation` rather than re-expressing as MuJoCo tests:

- Controller and geometry math: `move_towards`, extension distribution, wheel
  differential targets, quaternion→RPY, erode/crop index windows, UV mapping and
  seeded material transforms, soiling accumulation, alpha-bleed handling.
- Policy/truth and evidence boundaries: dataset frame layout, camera-evidence
  digests, the `P3_NON_RUNTIME_REVIEW_EVIDENCE` rejection, verdict vocabulary.
- Validators and provenance: composition-validator reason codes, sidecar and
  stage validators, export determinism, `Load` binding-reason taxonomy, spawn
  admission before materialisation, joint-limit and configuration validation.
- Hot-loop budgets: no resend of unchanged targets, one read per tensor, no
  post-reset state setters (the last one needs a real simulator to be
  meaningful, but the guard pattern is reusable).
