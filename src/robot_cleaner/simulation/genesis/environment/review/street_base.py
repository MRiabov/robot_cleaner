"""Actual Genesis-camera review artifacts for O1 terrain and street-base geometry."""

from __future__ import annotations

from functools import cache
from hashlib import sha256
from itertools import batched
from json import dumps, loads
from math import atan2, degrees
from pathlib import Path
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.scene.model.residential.environment import (
    HeightFieldTerrain,
    InteractionRole,
    ResidentialGenerationProfile,
    ResidentialSceneSpec,
    ResidentialTerrainProfile,
    SceneObject,
)
from robot_cleaner.simulation.environment.residential.generation.site.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.vegetation import (
    tree_assembly_id,
    tree_assembly_lifts,
)
from robot_cleaner.simulation.genesis.environment.review.terrain_material import (
    o1_terrain_material_texture,
)
from robot_cleaner.simulation.genesis.environment.terrain.residential import (
    O1_TERRAIN_ADAPTER_REVISION,
    materialize_o1_terrain,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.geometry.terrain_proxy import (
    CI_TERRAIN_COLLISION_REPRESENTATION,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    release_genesis_review_runtime,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    genesis_ci_terrain_grid_size,
)
from robot_cleaner.simulation.openusd.stage import UsdStageSidecar
from robot_cleaner.simulation.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
    export_o1_street_base_stage,
)
from robot_cleaner.simulation.openusd.terrain_evidence import (
    collect_o1_terrain_evidence,
)

O1_RUNTIME_REVIEW_REVISION = "m8-o1-runtime-review-v9"
O1_COLLISION_TERRAIN_SDF_RESOLUTION = 16
O1_RUNTIME_VIEW_IDS = (
    "street-overview",
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "perspective-north-east",
    "perspective-south-west",
    "road-facing-grade-elevation",
    "side-grade-elevation",
    "robot-height-drive",
    "foundation-entrance-path-join-close-up",
    "frontage-grade-join-close-up",
)
# Review scenes use KinematicEntity throughout, so they neither build SDFs nor
# retain rigid-terrain allocations. Every material pass creates and destroys
# one bounded in-process scene. The Genesis module stays initialized across the
# two passes because pinned Genesis 1.2.2 does not safely reinitialize after a
# headless renderer shutdown; it is released after the complete review.
_CAMERAS_PER_RUNTIME_SCENE = len(O1_RUNTIME_VIEW_IDS)


class _Camera(Protocol):
    def render(
        self,
        *,
        rgb: bool,
        segmentation: bool = False,
        colorize_seg: bool = False,
        normal: bool = False,
        force_render: bool,
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(Protocol):
    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
        far: float,
    ) -> _Camera: ...
    def build(self) -> None: ...
    def step(self) -> None: ...
    def destroy(self) -> None: ...


def render_o1_street_base(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    frontage_grade_deg: float | None = None,
) -> Path:
    """Write the canonical O1 in-scene Genesis render and full review portfolio."""
    render_o1_street_base_review(
        seed, profile_id, output_dir, frontage_grade_deg=frontage_grade_deg
    )
    return output_dir / "o1-street-base.png"


def render_o1_street_base_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    frontage_grade_deg: float | None = None,
) -> Path:
    """Render O1's runtime meshes in all required views and diagnostic passes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O1_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = materialize_o1_runtime_specification(
        seed, profile_id, frontage_grade_deg
    )
    return _render_o1_street_base_review_from_specification(
        specification,
        output_dir,
        resolution=resolution,
    )


def _render_o1_street_base_review_from_specification(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    resolution: tuple[int, int],
) -> Path:
    """Render one already-materialized O1 specification exactly as supplied.

    The terrain-case portfolio must derive its expected digests and render from
    the same native Genesis terrain samples.  Regenerating the terrain for each
    of those steps made the portfolio needlessly slow and risked comparing
    separately materialized results.  This helper deliberately accepts the
    immutable compiled specification rather than a neutral request.
    """
    stage_dir = output_dir / "stage"
    sidecar = export_o1_street_base_stage(specification, stage_dir)
    evidence = collect_o1_terrain_evidence(specification)
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    passes = {
        "shaded": {
            entry.semantic_id: _surface_colour(entry.semantic_id)
            for entry in sidecar.entries
        },
    }
    poses = o1_runtime_camera_poses(specification)
    reference_position = _review_reference_position(specification)
    scene_spec_digest = _scene_spec_digest(specification)
    terrain_material_texture_sha256 = _terrain_material_texture_sha256(specification)
    review_configuration_digest = o1_review_configuration_digest(
        poses=poses,
        pass_ids=tuple(passes),
        resolution=resolution,
    )
    manifest_path = output_dir / "o1-runtime-review-manifest.json"
    reuse_existing_artifacts = _manifest_matches_current_review(
        manifest_path,
        scene_spec_digest=scene_spec_digest,
        review_configuration_digest=review_configuration_digest,
        terrain_material_texture_sha256=terrain_material_texture_sha256,
    )
    artifact_digests: dict[str, str] = {}
    runtime_mapping = {
        entry.semantic_id: (
            "m8.native.terrain"
            if entry.semantic_id in O1_TERRAIN_BOUND_SURFACE_IDS
            else entry.geometry_prim_path
        )
        for entry in sidecar.entries
    }
    # Each visual pass runs in its own short-lived worker. The worker only
    # materializes KinematicEntity geometry, so it can render every review view
    # without the former rigid/SDF compile and allocation cost.
    release_genesis_review_runtime()
    try:
        for pass_id, colours in passes.items():
            for pose_batch in batched(poses.items(), _CAMERAS_PER_RUNTIME_SCENE):
                output_names = _batch_output_names(pass_id, pose_batch)
                if not reuse_existing_artifacts or not all(
                    (output_dir / output_name).is_file() for output_name in output_names
                ):
                    _render_o1_pass_batch_isolated(
                        stage_dir / "o1-street-base.usda",
                        sidecar,
                        specification,
                        output_dir,
                        pass_id,
                        colours,
                        pose_batch,
                        resolution,
                        reference_position,
                    )
                for output_name in output_names:
                    artifact_digests[output_name] = _digest_file(
                        output_dir / output_name
                    )
    finally:
        release_genesis_review_runtime()
    canonical = output_dir / "perspective-south-west-shaded.png"
    (output_dir / "o1-street-base.png").write_bytes(canonical.read_bytes())
    artifact_digests["o1-street-base.png"] = _digest_file(
        output_dir / "o1-street-base.png"
    )
    (output_dir / "o1-street-base-mapping.json").write_text(
        dumps(runtime_mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    evidence_path = output_dir / "o1-terrain-evidence.json"
    evidence_path.write_text(
        evidence.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    manifest = {
        "review_revision": O1_RUNTIME_REVIEW_REVISION,
        "seed": specification.seed,
        "profile_id": specification.profile_id,
        "scene_spec_digest": scene_spec_digest,
        "review_configuration_digest": review_configuration_digest,
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": O1_RUNTIME_VIEW_IDS,
        "passes": (
            "shaded",
            "semantic-id",
            "normal",
            "edge",
            "world-bounds",
        ),
        "runtime_mapping": runtime_mapping,
        "terrain_bound_material_region_ids": tuple(
            sorted(O1_TERRAIN_BOUND_SURFACE_IDS.intersection(runtime_mapping))
        ),
        "semantic_colours": semantic_colours,
        "artifact_digests": artifact_digests,
        "terrain_profile": specification.terrain_profile.model_dump(mode="json"),
        "terrain_adapter_revision": O1_TERRAIN_ADAPTER_REVISION,
        "terrain_height_field_sha256": evidence.terrain_height_field_sha256,
        "ci_terrain_grid_size": genesis_ci_terrain_grid_size(),
        "terrain_material_texture_sha256": terrain_material_texture_sha256,
        "render_materialization": {
            "entity_kind": "KINEMATIC_VISUAL",
            "collision_enabled": False,
            "reason": "camera review does not create physics evidence",
        },
        "terrain_evidence": evidence_path.name,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path.write_text(dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest_path


def render_o1_rigid_collision_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    frontage_grade_deg: float | None = None,
    view_ids: tuple[str, ...] = O1_RUNTIME_VIEW_IDS,
) -> Path:
    """Render and bind the actual collision-enabled O1 Genesis entities.

    This deliberately uses Genesis rigid entities exactly once per reviewed
    scene digest. It is collision evidence, not part of the fast Kinematic
    camera portfolio.
    """
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O1_RIGID_COLLISION_REVIEW_RESOLUTION_TOO_SMALL")
    specification = materialize_o1_runtime_specification(
        seed, profile_id, frontage_grade_deg
    )
    poses = o1_runtime_camera_poses(specification)
    unknown_views = set(view_ids).difference(poses)
    if not view_ids or unknown_views:
        raise ValueError("O1_RIGID_COLLISION_REVIEW_INVALID_VIEWS")
    stage_dir = output_dir / "stage"
    sidecar = export_o1_street_base_stage(specification, stage_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    collision_colours = {
        entry.semantic_id: _collision_colour(entry.interaction_role)
        for entry in sidecar.entries
    }
    release_genesis_review_runtime()
    scene, mapping = build_usd_fixture_scene(
        stage_dir / "o1-street-base.usda",
        sidecar,
        build=False,
        surface_colours=collision_colours,
        # Collision must bind the same compiled field as Kinematic review.
        # This is intentionally slower than camera review and runs only in the
        # dedicated collision-evidence tier.
        terrain_height_field=np.asarray(specification.terrain.height_samples),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_colour=(0.95, 0.82, 0.10),
        terrain_bound_semantic_ids=O1_TERRAIN_BOUND_SURFACE_IDS.intersection(
            entry.semantic_id for entry in sidecar.entries
        ),
        # Preserve the exact 193x193 collision heightfield while bounding only
        # Genesis's auxiliary signed-distance lattice. The default 128^3 SDF
        # performs over two million queries against the 148,992-face
        # watertight terrain mesh and exceeds the ordinary-CI setup budget.
        terrain_sdf_resolution=O1_COLLISION_TERRAIN_SDF_RESOLUTION,
        runtime_entities=runtime_entities,
        review_reference_position=_review_reference_position(specification),
    )
    typed = cast(_Scene, scene)
    try:
        cameras = {
            view_id: typed.add_camera(
                res=resolution,
                pos=poses[view_id][0],
                lookat=poses[view_id][1],
                up=poses[view_id][2],
                fov=80.0 if view_id == "robot-height-drive" else 45.0,
                GUI=False,
                far=120.0,
            )
            for view_id in view_ids
        }
        build_genesis_scene(typed)
        typed.step()
        expected_rigid_ids = {
            entry.semantic_id
            for entry in sidecar.entries
            if entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        }
        observed_rigid_ids = {
            semantic_id
            for semantic_id, entity in runtime_entities.items()
            if semantic_id in expected_rigid_ids
            and type(entity).__name__ == "RigidEntity"
        }
        if observed_rigid_ids != expected_rigid_ids:
            raise RuntimeError("O1_RIGID_COLLISION_ENTITY_BINDING_INCOMPLETE")
        artifact_digests: dict[str, str] = {}
        for view_id, camera in cameras.items():
            rgb, _, _, _ = camera.render(rgb=True, normal=False, force_render=True)
            if rgb is None:
                raise RuntimeError("O1_RIGID_COLLISION_REVIEW_NO_RGB")
            image_path = output_dir / f"{view_id}-rigid-collision.png"
            _save_runtime_pass(
                np.asarray(rgb),
                image_path,
                view_id,
                "rigid-collision",
                specification,
                sidecar_entries=tuple(mapping),
            )
            artifact_digests[image_path.name] = _digest_file(image_path)
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    manifest_path = output_dir / "o1-rigid-collision-review-manifest.json"
    manifest_path.write_text(
        dumps(
            {
                "scene_spec_digest": _scene_spec_digest(specification),
                "stage_inventory_digest": sidecar.stage_inventory_digest,
                "sidecar_inventory_digest": sidecar.inventory_digest,
                "views": view_ids,
                "collision_representation": "GENESIS_RIGID_ENTITY",
                "collision_enabled": True,
                "terrain_sdf_resolution": O1_COLLISION_TERRAIN_SDF_RESOLUTION,
                "ci_terrain_grid_size": genesis_ci_terrain_grid_size(),
                "runtime_entity_types": {
                    semantic_id: type(entity).__name__
                    for semantic_id, entity in sorted(runtime_entities.items())
                },
                "rigid_collision_ids": sorted(observed_rigid_ids),
                "artifact_digests": artifact_digests,
                "review_status": "PENDING_VISUAL_INSPECTION",
                **(
                    {
                        "ci_terrain_collision_proxy": (
                            CI_TERRAIN_COLLISION_REPRESENTATION
                        )
                    }
                    if genesis_ci_terrain_grid_size() is not None
                    else {}
                ),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest_path


def _render_o1_pass_batch_isolated(
    stage_path: Path,
    sidecar: UsdStageSidecar,
    specification: ResidentialSceneSpec,
    output_dir: Path,
    pass_id: str,
    colours: dict[str, tuple[float, float, float]],
    pose_batch: tuple[Any, ...],
    resolution: tuple[int, int],
    reference_position: tuple[float, float, float],
) -> None:
    """Render one bounded view batch in the review's existing Genesis module."""
    _render_o1_pass_batch_worker(
        stage_path,
        sidecar,
        specification,
        output_dir,
        pass_id,
        colours,
        pose_batch,
        resolution,
        reference_position,
    )


def _batch_output_names(pass_id: str, pose_batch: tuple[Any, ...]) -> tuple[str, ...]:
    """List every digest-bound artifact one worker must produce."""
    names: list[str] = []
    for view_id, _ in pose_batch:
        names.append(f"{view_id}-{pass_id}.png")
        if pass_id == "shaded":
            names.extend(
                (
                    f"{view_id}-normal.png",
                    f"{view_id}-semantic-id.png",
                    f"{view_id}-edge.png",
                    f"{view_id}-world-bounds.png",
                )
            )
    return tuple(names)


def _render_o1_pass_batch_worker(
    stage_path: Path,
    sidecar: UsdStageSidecar,
    specification: ResidentialSceneSpec,
    output_dir: Path,
    pass_id: str,
    colours: dict[str, tuple[float, float, float]],
    pose_batch: tuple[Any, ...],
    resolution: tuple[int, int],
    reference_position: tuple[float, float, float],
) -> None:
    """Render one pass and destroy its native scene before the next pass."""
    scene, mapping = build_usd_fixture_scene(
        stage_path,
        sidecar,
        build=False,
        surface_colours=colours,
        terrain_height_field=np.asarray(specification.terrain.height_samples),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_colour=None,
        terrain_diffuse_texture=o1_terrain_material_texture(specification),
        terrain_bound_semantic_ids=O1_TERRAIN_BOUND_SURFACE_IDS.intersection(
            entry.semantic_id for entry in sidecar.entries
        ),
        visual_only=True,
        review_reference_position=reference_position,
    )
    typed = cast(_Scene, scene)
    try:
        cameras = {
            view_id: typed.add_camera(
                res=resolution,
                pos=pose[0],
                lookat=pose[1],
                up=pose[2],
                fov=80.0 if view_id == "robot-height-drive" else 45.0,
                GUI=False,
                far=120.0,
            )
            for view_id, pose in pose_batch
        }
        build_genesis_scene(typed)
        typed.step()
        for view_id, camera in cameras.items():
            rgb, _, segmentation, normal = camera.render(
                rgb=True,
                segmentation=pass_id == "shaded",
                colorize_seg=pass_id == "shaded",
                normal=pass_id == "shaded",
                force_render=True,
            )
            if rgb is None:
                raise RuntimeError("O1_RUNTIME_REVIEW_NO_RGB")
            _save_runtime_pass(
                np.asarray(rgb),
                output_dir / f"{view_id}-{pass_id}.png",
                view_id,
                pass_id,
                specification,
                sidecar_entries=tuple(mapping),
            )
            if pass_id == "shaded":
                if normal is None:
                    raise RuntimeError("O1_RUNTIME_REVIEW_NO_NORMAL_PASS")
                if segmentation is None:
                    raise RuntimeError("O1_RUNTIME_REVIEW_NO_SEMANTIC_PASS")
                _save_runtime_pass(
                    np.asarray(segmentation),
                    output_dir / f"{view_id}-semantic-id.png",
                    view_id,
                    "semantic-id",
                    specification,
                    sidecar_entries=tuple(mapping),
                )
                _save_runtime_pass(
                    _normal_rgb(np.asarray(normal)),
                    output_dir / f"{view_id}-normal.png",
                    view_id,
                    "normal",
                    specification,
                    sidecar_entries=tuple(mapping),
                )
                _save_runtime_pass(
                    _edge_rgb(np.asarray(normal)),
                    output_dir / f"{view_id}-edge.png",
                    view_id,
                    "edge",
                    specification,
                    sidecar_entries=tuple(mapping),
                )
                _save_runtime_pass(
                    np.asarray(rgb),
                    output_dir / f"{view_id}-world-bounds.png",
                    view_id,
                    "world-bounds",
                    specification,
                    sidecar_entries=tuple(mapping),
                )
    finally:
        typed.destroy()


def _terrain_material_texture_sha256(specification: ResidentialSceneSpec) -> str:
    """Bind review reuse to the exact diffuse map applied to native terrain."""
    return sha256(o1_terrain_material_texture(specification).tobytes()).hexdigest()


def render_o1_terrain_case_portfolio(profile_id: str, output_dir: Path) -> Path:
    """Render every fixed O1 terrain case and index their digest-bound portfolios."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cases: list[dict[str, object]] = []
    requested_cases = (
        *((f"terrain-{seed}", seed, None) for seed in range(7)),
        ("frontage-3-degree", 3003, 3.0),
        ("frontage-12-degree", 3012, 12.0),
        ("frontage-30-degree", 3030, 30.0),
    )
    for case_id, seed, frontage_grade_deg in requested_cases:
        case_dir = output_dir / case_id
        manifest_path = case_dir / "o1-runtime-review-manifest.json"
        specification = materialize_o1_runtime_specification(
            seed, profile_id, frontage_grade_deg
        )
        expected_digest = _scene_spec_digest(specification)
        expected_review_configuration_digest = o1_review_configuration_digest(
            poses=o1_runtime_camera_poses(specification),
            pass_ids=("shaded",),
            resolution=(960, 720),
        )
        if not _manifest_matches_current_review(
            manifest_path,
            scene_spec_digest=expected_digest,
            review_configuration_digest=expected_review_configuration_digest,
            terrain_material_texture_sha256=_terrain_material_texture_sha256(
                specification
            ),
        ):
            manifest_path = _render_o1_street_base_review_from_specification(
                specification,
                case_dir,
                resolution=(960, 720),
            )
        evidence_path = case_dir / "o1-terrain-evidence.json"
        evidence = loads(evidence_path.read_text(encoding="utf-8"))
        cases.append(
            {
                "seed": seed,
                "case_id": case_id,
                "terrain_case": evidence["terrain_case"],
                "frontage_grade_deg": evidence["frontage_grade"][
                    "signed_macro_grade_deg"
                ],
                "review_manifest": str(manifest_path.relative_to(output_dir)),
                "review_manifest_sha256": _digest_file(manifest_path),
                "terrain_evidence": str(evidence_path.relative_to(output_dir)),
                "terrain_evidence_sha256": _digest_file(evidence_path),
            }
        )
    if {case["terrain_case"] for case in cases} != {
        "flat",
        "longitudinal-slope",
        "cross-slope",
        "uneven-grass",
        "gravel-dirt",
        "cambered-drive",
        "mixed-edge",
    }:
        raise RuntimeError("O1_RUNTIME_REVIEW_TERRAIN_CASE_PORTFOLIO_INCOMPLETE")
    if {case["case_id"] for case in cases} < {
        "frontage-3-degree",
        "frontage-12-degree",
        "frontage-30-degree",
    }:
        raise RuntimeError("O1_RUNTIME_REVIEW_FRONTAGE_GRADE_PORTFOLIO_INCOMPLETE")
    portfolio_path = output_dir / "o1-terrain-case-portfolio.json"
    portfolio_path.write_text(
        dumps(
            {
                "review_revision": O1_RUNTIME_REVIEW_REVISION,
                "profile_id": profile_id,
                "cases": cases,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return portfolio_path


def o1_runtime_camera_poses(
    specification: ResidentialSceneSpec,
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    reviewed = [
        item.geometry.world_bounds
        for item in specification.objects
        if item.semantic_id
        in {
            "site.road",
            "site.kerb",
            "site.verge",
            "site.footpath",
            "site.driveway.crossing",
            "terrain.driveway",
            "terrain.entrance-path",
            "site.drain.frontage",
            "house.foundation.plinth",
            "house.main",
        }
        or item.semantic_id.startswith("site.grade.")
    ]
    minimum_x = min(bounds.minimum.x_m for bounds in reviewed)
    maximum_x = max(bounds.maximum.x_m for bounds in reviewed)
    minimum_y = min(bounds.minimum.y_m for bounds in reviewed)
    maximum_y = max(bounds.maximum.y_m for bounds in reviewed)
    center_x = (minimum_x + maximum_x) / 2.0
    center_y = (minimum_y + maximum_y) / 2.0
    span = max(maximum_x - minimum_x, maximum_y - minimum_y)
    distance = max(span * 0.6, 12.0)
    objects = {item.semantic_id: item for item in specification.objects}
    access_surface_item = (
        objects.get("terrain.driveway")
        or objects.get("site.driveway.crossing")
        or objects.get("terrain.entrance-path")
    )
    if access_surface_item is None:
        raise ValueError("O1_RUNTIME_CAMERA_MISSING_ACCESS_SURFACE")
    access_surface = access_surface_item.geometry.world_bounds
    foundation_item = objects.get("house.foundation.plinth") or objects.get(
        "house.main"
    )
    if foundation_item is None:
        raise ValueError("O1_RUNTIME_CAMERA_MISSING_FOUNDATION_SUPPORT")
    foundation = foundation_item.geometry.world_bounds
    access_surface_center = (
        (access_surface.minimum.x_m + access_surface.maximum.x_m) / 2.0,
        (access_surface.minimum.y_m + access_surface.maximum.y_m) / 2.0,
    )
    entrance_path = objects["terrain.entrance-path"].geometry.world_bounds
    entrance_path_center_x = (
        entrance_path.minimum.x_m + entrance_path.maximum.x_m
    ) / 2.0
    foundation_entrance_join = (
        entrance_path_center_x,
        foundation.minimum.y_m,
        foundation.minimum.z_m + 0.10,
    )
    target = (center_x, center_y, foundation.minimum.z_m * 0.45)
    grade_view_height_m = max(foundation.minimum.z_m + 4.5, 7.0)
    road_datum_y_m = specification.terrain_profile.frontage_road_datum_y_m
    house_pad_datum_y_m = specification.terrain_profile.frontage_house_pad_datum_y_m
    road_surface_z_m = specification.terrain_profile.frontage_road_surface_height_m
    if (
        road_datum_y_m is None
        or house_pad_datum_y_m is None
        or road_surface_z_m is None
    ):
        grade_target = target
    else:
        grade_target = (
            center_x,
            (road_datum_y_m + house_pad_datum_y_m) / 2.0,
            (road_surface_z_m + foundation.minimum.z_m) / 2.0,
        )
    road_facing_target = (
        (
            center_x,
            house_pad_datum_y_m,
            foundation.minimum.z_m + 0.20,
        )
        if house_pad_datum_y_m is not None
        else grade_target
    )
    return {
        "street-overview": (
            (
                center_x - distance * 0.7,
                minimum_y - distance * 0.65,
                grade_view_height_m,
            ),
            target,
            (0.0, 0.0, 1.0),
        ),
        "front": ((center_x, minimum_y - distance, 14.0), target, (0.0, 0.0, 1.0)),
        "rear": ((center_x, maximum_y + distance, 14.0), target, (0.0, 0.0, 1.0)),
        "left": ((minimum_x - distance, center_y, 14.0), target, (0.0, 0.0, 1.0)),
        "right": ((maximum_x + distance, center_y, 14.0), target, (0.0, 0.0, 1.0)),
        "top": ((center_x, center_y, distance * 1.35), target, (0.0, 1.0, 0.0)),
        "bottom": ((center_x, center_y, -distance), target, (0.0, -1.0, 0.0)),
        "perspective-north-east": (
            (maximum_x + distance * 0.65, minimum_y - distance * 0.65, distance * 0.55),
            target,
            (0.0, 0.0, 1.0),
        ),
        "perspective-south-west": (
            (minimum_x - distance * 0.65, maximum_y + distance * 0.65, distance * 0.55),
            target,
            (0.0, 0.0, 1.0),
        ),
        "road-facing-grade-elevation": (
            # Keep the road slab below the sight line. The former low camera
            # aimed through the slab at the grade target, so its nominal
            # elevation review showed only tarmac and could not inspect either
            # declared datum or the access transition.
            (
                center_x,
                minimum_y - 7.0,
                max(
                    road_surface_z_m + 4.5 if road_surface_z_m is not None else 4.5,
                    grade_target[2] + 4.5,
                ),
            ),
            # Aim through the whole road-to-pad run. A midpoint target made
            # the road occupy most of the foreground and left the downhill
            # transition insufficiently inspectable in a nominal elevation.
            road_facing_target,
            (0.0, 0.0, 1.0),
        ),
        "side-grade-elevation": (
            (
                minimum_x - 8.0,
                grade_target[1],
                grade_target[2] + 0.35,
            ),
            (grade_target[0], grade_target[1], grade_target[2] + 0.35),
            (0.0, 0.0, 1.0),
        ),
        "robot-height-drive": (
            (
                access_surface_center[0],
                access_surface.minimum.y_m - 1.8,
                max(2.2, foundation.minimum.z_m + 2.0),
            ),
            (
                access_surface_center[0],
                access_surface.maximum.y_m - 0.45,
                access_surface.maximum.z_m,
            ),
            (0.0, 0.0, 1.0),
        ),
        "foundation-entrance-path-join-close-up": (
            (
                foundation_entrance_join[0] + 2.3,
                foundation_entrance_join[1] - 2.8,
                foundation.minimum.z_m + 2.0,
            ),
            foundation_entrance_join,
            (0.0, 0.0, 1.0),
        ),
        # This low side-on camera exposes whether a graded path/landing and
        # plinth actually meet terrain or structural support. The older
        # overhead close-up hid that relationship behind the slab side face.
        "frontage-grade-join-close-up": (
            (
                foundation_entrance_join[0] + 3.4,
                foundation_entrance_join[1] - 2.1,
                foundation.minimum.z_m + 0.45,
            ),
            (
                foundation_entrance_join[0],
                foundation_entrance_join[1] - 0.32,
                foundation.minimum.z_m + 0.18,
            ),
            (0.0, 0.0, 1.0),
        ),
    }


@cache
def materialize_o1_runtime_specification(
    seed: int,
    profile_id: str | ResidentialGenerationProfile,
    frontage_grade_deg: float | None = None,
    *,
    require_executable_front_route: bool = False,
) -> ResidentialSceneSpec:
    """Generate one immutable scene whose spawn uses its final Genesis terrain."""
    return ResidentialSceneGenerator().generate(
        seed,
        profile_id,
        frontage_grade_deg=frontage_grade_deg,
        support_compiler=_materialize_o1_scene_support,
        require_executable_front_route=require_executable_front_route,
    )


def _materialize_o1_scene_support(
    profile: ResidentialTerrainProfile, objects: tuple[SceneObject, ...]
) -> tuple[HeightFieldTerrain, tuple[SceneObject, ...]]:
    """Compile final support before the generator selects or serializes a spawn."""
    terrain = materialize_o1_terrain(profile, objects)
    return terrain, _mount_o1_customer_objects_to_materialized_terrain(
        profile, objects, terrain
    )


def _mount_o1_customer_objects_to_materialized_terrain(
    profile: ResidentialTerrainProfile,
    objects: tuple[SceneObject, ...],
    terrain: HeightFieldTerrain,
) -> tuple[SceneObject, ...]:
    """Mount scene assemblies on the final terrain without rewriting its samples.

    Graded sites already carry compiler-owned structural datums. On a level
    site the complete house assembly instead moves above the highest native
    sample below its foundation, so natural relief is neither flattened nor
    allowed to bury the plinth.
    """
    support_lifts: dict[str, float] = {}
    level_support_ids: set[str] = set()
    if profile.frontage_grade_deg == 0.0:
        by_id = {item.semantic_id: item for item in objects}
        foundation = by_id.get("house.foundation.plinth") or by_id.get("house.main")
        if foundation is None:
            raise ValueError("O1_MISSING_FOUNDATION_SUPPORT_BOUNDARY")
        foundation_bounds = foundation.geometry.world_bounds
        house_lift_m = (
            _terrain_height_extrema(terrain, foundation_bounds)[1]
            - foundation_bounds.minimum.z_m
        )
        support_lifts.update(
            {
                item.semantic_id: house_lift_m
                for item in objects
                if item.semantic_id.startswith(("house.", "rear.", "access.entrance."))
            }
        )
        level_support_ids.update(
            {
                foundation.semantic_id,
                "access.entrance.landing",
                "terrain.entrance-path",
                "terrain.front-gate-path",
            }
        )
        driveway = by_id.get("terrain.driveway")
        if driveway is not None:
            driveway_bounds = driveway.geometry.world_bounds
            terrain_minimum_m, _ = _terrain_height_extrema(terrain, driveway_bounds)
            # On level sites this box is only the ownership/material footprint;
            # the textured native terrain is the physical driveway. Keep the
            # box below that field so a fallback spawn cannot be buried in it.
            support_lifts[driveway.semantic_id] = (
                terrain_minimum_m
                - terrain.vertical_scale_m
                - driveway_bounds.maximum.z_m
            )
        entrance_path = next(
            (item for item in objects if item.semantic_id == "terrain.entrance-path"),
            None,
        )
        if entrance_path is not None:
            path_bounds = entrance_path.geometry.world_bounds
            support_lifts[entrance_path.semantic_id] = (
                _terrain_height_extrema(terrain, path_bounds)[1]
                - path_bounds.minimum.z_m
            )
    tree_lifts = tree_assembly_lifts(objects, terrain.height_at_m)

    mounted: list[SceneObject] = []
    excluded_prefixes = ("house.", "rear.", "terrain.", "site.grade.")
    for item in objects:
        tree_id = tree_assembly_id(item.semantic_id, tree_lifts)
        if item.semantic_id in support_lifts:
            lift_m = support_lifts[item.semantic_id]
        elif tree_id is not None:
            # Every tree is one composed semantic assembly, including public
            # context trees. Grounding each member separately collapses
            # branches and canopy onto the support datum.
            lift_m = tree_lifts[tree_id]
        elif item.semantic_id in level_support_ids:
            lift_m = 0.0
        elif item.owner != "customer" or item.semantic_id.startswith(excluded_prefixes):
            mounted.append(item)
            continue
        else:
            bounds = item.geometry.world_bounds
            support_height_m = terrain.height_at_m(
                item.geometry.center_x_m, item.geometry.center_y_m
            )
            lift_m = support_height_m - bounds.minimum.z_m
        # A rough materialized field can be either above or below the neutral
        # planning datum.  Mounting only upward fixes embedment but leaves
        # trees, boundary pieces, and context objects visibly floating in a
        # depression.  Customer-owned context is therefore grounded in both
        # directions; structural and engineered objects remain excluded above.
        if abs(lift_m) <= 0.01 and item.semantic_id not in level_support_ids:
            mounted.append(item)
            continue
        geometry_updates = {"center_z_m": round(item.geometry.center_z_m + lift_m, 9)}
        if item.semantic_id in level_support_ids:
            bounds = item.geometry.world_bounds
            terrain_minimum_m, _ = _terrain_height_extrema(terrain, bounds)
            downward_extension_m = max(
                bounds.minimum.z_m + lift_m - terrain_minimum_m,
                0.0,
            )
            geometry_updates.update(
                {
                    "center_z_m": round(
                        item.geometry.center_z_m + lift_m - downward_extension_m / 2.0,
                        9,
                    ),
                    "size_z_m": round(
                        item.geometry.size_z_m + downward_extension_m,
                        9,
                    ),
                }
            )
        mounted.append(
            item.model_copy(
                update={"geometry": item.geometry.model_copy(update=geometry_updates)}
            )
        )
    return tuple(mounted)


def _terrain_height_extrema(
    terrain: HeightFieldTerrain, bounds: Any
) -> tuple[float, float]:
    """Return the exact lowest and highest samples inside one support footprint."""
    samples = np.asarray(terrain.height_samples)
    x_start = max(
        0,
        int(
            np.floor(
                (bounds.minimum.x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
            )
        ),
    )
    x_stop = min(
        samples.shape[0],
        int(
            np.ceil(
                (bounds.maximum.x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
            )
        )
        + 1,
    )
    y_start = max(
        0,
        int(
            np.floor(
                (bounds.minimum.y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
            )
        ),
    )
    y_stop = min(
        samples.shape[1],
        int(
            np.ceil(
                (bounds.maximum.y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
            )
        )
        + 1,
    )
    if x_start >= x_stop or y_start >= y_stop:
        raise ValueError("O1_SUPPORT_FOOTPRINT_OUTSIDE_TERRAIN")
    footprint = samples[x_start:x_stop, y_start:y_stop]
    return (
        float(footprint.min()) * terrain.vertical_scale_m,
        float(footprint.max()) * terrain.vertical_scale_m,
    )


def _review_reference_position(
    specification: ResidentialSceneSpec,
) -> tuple[float, float, float]:
    road = next(
        item for item in specification.objects if item.semantic_id == "site.road"
    )
    bounds = road.geometry.world_bounds
    return (bounds.minimum.x_m + 1.2, bounds.minimum.y_m + 0.8, 0.15)


def _save_runtime_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    pass_id: str,
    specification: ResidentialSceneSpec,
    *,
    sidecar_entries: tuple[str, ...],
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    _, height = rendered.size
    draw.text(
        (20, height - 58),
        "actual 1 m runtime reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | O1 | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    lot = specification.active_lot
    terrain_case = next(
        decision.removeprefix("terrain_case:")
        for decision in specification.generation_decisions
        if decision.startswith("terrain_case:")
    )
    draw.text(
        (20, 38),
        f"lot bounds: {lot.vertices[0].x_m:.1f},{lot.vertices[0].y_m:.1f} to "
        f"{lot.vertices[2].x_m:.1f},{lot.vertices[2].y_m:.1f} | terrain: {terrain_case}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    terrain_profile = specification.terrain_profile
    grade_caption = f"frontage grade: {terrain_profile.frontage_grade_deg:g}°"
    if (
        terrain_profile.frontage_elevation_cap_m is not None
        and terrain_profile.frontage_target_rise_m is not None
        and terrain_profile.frontage_road_datum_y_m is not None
        and terrain_profile.frontage_house_pad_datum_y_m is not None
    ):
        run_m = (
            terrain_profile.frontage_house_pad_datum_y_m
            - terrain_profile.frontage_road_datum_y_m
        )
        if run_m <= 0.0:
            raise ValueError("O1_RUNTIME_REVIEW_INVALID_FRONTAGE_GRADE_RUN")
        realized_macro_grade_deg = degrees(
            atan2(terrain_profile.frontage_target_rise_m, run_m)
        )
        grade_caption = (
            f"frontage: requested local {terrain_profile.frontage_grade_deg:g}° | "
            f"realized macro {realized_macro_grade_deg:.1f}° | "
            f"rise cap {terrain_profile.frontage_elevation_cap_m:g} m"
        )
    draw.text(
        (20, 58),
        grade_caption + f" | transition: {terrain_profile.frontage_transition}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id == "semantic-id":
        draw.text(
            (20, 78),
            "runtime IDs: " + ", ".join(sidecar_entries),
            fill="white",
            stroke_width=1,
            stroke_fill="black",
        )
    if pass_id == "world-bounds":
        draw.rectangle(
            (14, 72, 735, 72 + 18 * len(sidecar_entries) + 8), fill=(0, 0, 0)
        )
        objects = {item.semantic_id: item for item in specification.objects}
        for index, semantic_id in enumerate(sidecar_entries):
            bounds = objects[semantic_id].geometry.world_bounds
            draw.text(
                (20, 78 + 18 * index),
                f"{semantic_id}: ({bounds.minimum.x_m:.2f}, {bounds.minimum.y_m:.2f}, {bounds.minimum.z_m:.2f}) -> "
                f"({bounds.maximum.x_m:.2f}, {bounds.maximum.y_m:.2f}, {bounds.maximum.z_m:.2f}) m",
                fill="white",
            )
    rendered.save(path)


def _surface_colour(semantic_id: str) -> tuple[float, float, float]:
    if semantic_id == "site.road":
        return (0.14, 0.15, 0.16)
    if "verge" in semantic_id:
        return (0.20, 0.42, 0.16)
    if "drain" in semantic_id:
        return (0.18, 0.22, 0.25)
    if "driveway" in semantic_id:
        return (0.42, 0.40, 0.36)
    if "foundation" in semantic_id:
        return (0.42, 0.37, 0.31)
    if semantic_id.startswith("site.grade.stair."):
        return (0.72, 0.68, 0.59)
    if semantic_id.startswith("site.grade.terrace."):
        return (0.52, 0.42, 0.30)
    if semantic_id.startswith("site.grade.retaining-wall."):
        return (0.40, 0.24, 0.16)
    return (0.62, 0.60, 0.54)


def _semantic_colours(
    semantic_ids: tuple[str, ...],
) -> dict[str, tuple[float, float, float]]:
    palette = (
        (0.85, 0.18, 0.18),
        (0.15, 0.62, 0.22),
        (0.18, 0.34, 0.86),
        (0.92, 0.66, 0.10),
        (0.58, 0.20, 0.72),
    )
    return {
        semantic_id: palette[index % len(palette)]
        for index, semantic_id in enumerate(semantic_ids)
    }


def _collision_colour(role: InteractionRole) -> tuple[float, float, float]:
    """Use colours only after loading the corresponding rigid runtime entity."""
    if role is InteractionRole.KINEMATIC_VISUAL:
        return (0.10, 0.50, 0.95)
    if role is InteractionRole.DYNAMIC_RIGID:
        return (0.95, 0.25, 0.10)
    return (0.95, 0.82, 0.10)


def _normal_rgb(normal: np.ndarray) -> np.ndarray:
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)


def _edge_rgb(normal: np.ndarray) -> np.ndarray:
    encoded = _normal_rgb(normal)
    vertical = np.zeros(encoded.shape[:2], dtype=np.uint8)
    horizontal = np.zeros_like(vertical)
    signed = encoded.astype(np.int16)
    vertical[1:, :] = np.max(np.abs(np.diff(signed, axis=0)), axis=2)
    horizontal[:, 1:] = np.max(np.abs(np.diff(signed, axis=1)), axis=2)
    edge = np.where(np.maximum(vertical, horizontal) > 24, 255, 0).astype(np.uint8)
    return np.repeat(edge[..., None], 3, axis=2)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _manifest_matches_current_review(
    manifest_path: Path,
    *,
    scene_spec_digest: str,
    review_configuration_digest: str,
    terrain_material_texture_sha256: str,
) -> bool:
    """Return whether an existing artifact set is valid for this exact review."""
    if not manifest_path.is_file():
        return False
    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    return (
        manifest.get("scene_spec_digest") == scene_spec_digest
        and manifest.get("review_configuration_digest") == review_configuration_digest
        and manifest.get("terrain_material_texture_sha256")
        == terrain_material_texture_sha256
    )


def o1_review_configuration_digest(
    *,
    poses: dict[str, tuple[tuple[float, float, float], ...]],
    pass_ids: tuple[str, ...],
    resolution: tuple[int, int],
) -> str:
    """Bind visual evidence to the complete camera and pass configuration."""
    return sha256(
        dumps(
            {
                "review_revision": O1_RUNTIME_REVIEW_REVISION,
                "entity_kind": "KINEMATIC_VISUAL",
                "collision_enabled": False,
                "resolution": resolution,
                "passes": pass_ids,
                "poses": poses,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def _scene_spec_digest(specification: ResidentialSceneSpec) -> str:
    return sha256(
        dumps(
            specification.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


# Shared O1+ site-review vocabulary. Later object batches reuse the actual
# terrain-aware camera calibration and pass encodings, not a second renderer.
O1ReviewScene = _Scene
o1_camera_poses = o1_runtime_camera_poses
o1_digest_file = _digest_file
o1_edge_rgb = _edge_rgb
o1_normal_rgb = _normal_rgb
o1_review_reference_position = _review_reference_position
