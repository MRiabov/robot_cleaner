"""Actual Genesis review portfolio for O7 vegetation assemblies."""

from pathlib import Path

from robot_cleaner.simulation.genesis.environment.review.outdoor_portfolio import (
    CameraPose,
    render_outdoor_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation import (
    export_o7_tree_openusd_stage,
    export_o7_vegetation_openusd_stage,
    load_o7_runtime_meshes,
    load_o7_runtime_textures,
    o7_proxy_semantic_ids,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectType

O7_RUNTIME_REVIEW_REVISION = "m8-o7-runtime-review-v2"
O7_RUNTIME_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "three-quarter-west",
    "three-quarter-east",
    "job-site-overview",
    "rear-garden",
    "front-hedge-closeup",
    "neighbour-hedge-closeup",
    "wall-vine-closeup",
)
O7_FOCUS_IDS = (
    "tree.front.root",
    "tree.front.trunk",
    "tree.front.branch.1",
    "tree.front.branch.2",
    "tree.front.canopy",
    "tree.rear.root",
    "tree.rear.trunk",
    "tree.rear.canopy",
    "vegetation.context.east.tree.trunk",
    "vegetation.context.east.tree.canopy",
)


def render_o7_vegetation_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
    include_tree_review: bool = True,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render canonical and integrated O7 views from the exact exported meshes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O7_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = build_o1_runtime_scene_specification(seed, profile_id)
    if include_tree_review:
        tree_openusd_stage_dir = output_dir / "models" / "openusd-stage"
        tree_openusd_stage_sidecar = export_o7_tree_openusd_stage(
            specification, tree_openusd_stage_dir
        )
        render_outdoor_portfolio(
            specification,
            tree_openusd_stage_sidecar,
            tree_openusd_stage_dir / "o7-tree-mesh.usda",
            output_dir / "models",
            review_revision=O7_RUNTIME_REVIEW_REVISION,
            title="O7 tree",
            manifest_name="o7-tree-review-manifest.json",
            overview_name="o7-tree.png",
            overview_view_id="three-quarter-west",
            poses=_canonical_poses(specification),
            focus_ids=tuple(
                semantic_id
                for semantic_id in O7_FOCUS_IDS
                if semantic_id.startswith("tree.front.")
            ),
            resolution=resolution,
            error_prefix="O7_TREE_REVIEW",
        )
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o7_vegetation_openusd_stage(
        specification, openusd_stage_dir, asset_root=asset_root
    )
    proxy_ids = o7_proxy_semantic_ids(specification) if asset_root else frozenset()
    vegetation_focus_ids = tuple(
        item.semantic_id
        for item in specification.objects
        if item.scene_object_type in {SceneObjectType.HEDGE, SceneObjectType.SHRUB}
    )
    return render_outdoor_portfolio(
        specification,
        sidecar,
        openusd_stage_dir / "o7-vegetation.usda",
        output_dir,
        review_revision=O7_RUNTIME_REVIEW_REVISION,
        title="O7 vegetation",
        manifest_name="o7-runtime-review-manifest.json",
        overview_name="o7-vegetation.png",
        overview_view_id="job-site-overview",
        poses=_integrated_poses(specification),
        focus_ids=(*O7_FOCUS_IDS, *vegetation_focus_ids),
        resolution=resolution,
        error_prefix="O7_RUNTIME_REVIEW",
        runtime_meshes=(load_o7_runtime_meshes(asset_root) if asset_root else None),
        runtime_textures=(load_o7_runtime_textures(asset_root) if asset_root else None),
        pass_excluded_ids=(
            {
                "shaded": proxy_ids,
                "semantic-id": proxy_ids,
                "collision": frozenset(
                    entry.semantic_id
                    for entry in sidecar.entries
                    if entry.semantic_id not in proxy_ids
                ),
            }
            if asset_root
            else None
        ),
        claim_limits=(
            "Visual-only kinematic review of pinned imported CC0 foliage, transforms, "
            "materials, placement, semantic identity, and camera framing. Collision "
            "views show the separately exported conservative box proxies. Contact, "
            "deformation, elastic response, navigation, and policy behavior are "
            "NOT_EVALUATED."
            if asset_root
            else None
        ),
    )


def _canonical_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    front_members = tuple(
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith("tree.front.")
    )
    minimum_x_m = min(bounds.minimum.x_m for bounds in front_members)
    maximum_x_m = max(bounds.maximum.x_m for bounds in front_members)
    minimum_y_m = min(bounds.minimum.y_m for bounds in front_members)
    maximum_y_m = max(bounds.maximum.y_m for bounds in front_members)
    minimum_z_m = min(bounds.minimum.z_m for bounds in front_members)
    maximum_z_m = max(bounds.maximum.z_m for bounds in front_members)
    front_target = (
        (minimum_x_m + maximum_x_m) / 2.0,
        (minimum_y_m + maximum_y_m) / 2.0,
        (minimum_z_m + maximum_z_m) / 2.0,
    )
    x_m, y_m, z_m = front_target
    up = (0.0, 0.0, 1.0)
    return {
        "front": ((x_m, y_m - 13.0, z_m + 0.6), front_target, up),
        "rear": ((x_m, y_m + 13.0, z_m + 0.6), front_target, up),
        "left": ((x_m - 13.0, y_m, z_m + 0.6), front_target, up),
        "right": ((x_m + 13.0, y_m, z_m + 0.6), front_target, up),
        "top": ((x_m, y_m, z_m + 15.0), front_target, (0.0, 1.0, 0.0)),
        "bottom": (
            (x_m, y_m - 10.0, max(0.6, minimum_z_m + 0.35)),
            front_target,
            up,
        ),
        "three-quarter-west": (
            (x_m - 8.0, y_m - 8.0, z_m + 4.0),
            front_target,
            up,
        ),
        "three-quarter-east": (
            (x_m + 8.0, y_m + 8.0, z_m + 4.0),
            front_target,
            up,
        ),
    }


def _integrated_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    rear = next(
        item for item in specification.objects if item.semantic_id == "tree.rear.trunk"
    ).geometry.world_frame_bounds
    target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        rear.maximum.z_m * 0.66,
    )
    front_hedge = next(
        item
        for item in specification.objects
        if item.semantic_id == "reference.vegetation.hedge.front"
    )
    neighbour_hedge = next(
        item
        for item in specification.objects
        if item.semantic_id == "job_site_edge.east.neighbour-hedge.1"
    )
    east_wall = next(
        item
        for item in specification.objects
        if item.semantic_id == "job_site_edge.east.wall"
    )
    front_target = (
        front_hedge.geometry.center_x_m,
        front_hedge.geometry.center_y_m,
        front_hedge.geometry.center_z_m,
    )
    neighbour_target = (
        neighbour_hedge.geometry.center_x_m,
        neighbour_hedge.geometry.center_y_m,
        neighbour_hedge.geometry.center_z_m + 0.55,
    )
    vine_target = (
        east_wall.geometry.world_frame_bounds.maximum.x_m,
        east_wall.geometry.center_y_m - 2.6,
        1.55,
    )
    return {
        "job-site-overview": (
            (19.0, -17.0, 16.0),
            (6.0, 8.0, 2.4),
            (0.0, 0.0, 1.0),
        ),
        "rear-garden": (
            (target[0] + 10.0, target[1] + 9.0, target[2] + 4.0),
            target,
            (0.0, 0.0, 1.0),
        ),
        "front-hedge-closeup": (
            (front_target[0], front_target[1] - 6.0, front_target[2] + 2.2),
            front_target,
            (0.0, 0.0, 1.0),
        ),
        "neighbour-hedge-closeup": (
            (
                neighbour_target[0] - 0.95,
                neighbour_target[1] - 2.6,
                neighbour_target[2] + 0.8,
            ),
            neighbour_target,
            (0.0, 0.0, 1.0),
        ),
        "wall-vine-closeup": (
            (vine_target[0] + 3.0, vine_target[1] - 2.2, vine_target[2] + 2.4),
            vine_target,
            (0.0, 0.0, 1.0),
        ),
    }
