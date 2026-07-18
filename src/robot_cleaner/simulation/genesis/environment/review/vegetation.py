"""Actual Genesis review portfolio for O7 vegetation assemblies."""

from pathlib import Path

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.simulation.genesis.environment.review.outdoor_portfolio import (
    CameraPose,
    render_outdoor_portfolio,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.vegetation import (
    export_o7_tree_model_stage,
    export_o7_vegetation_stage,
)

O7_RUNTIME_REVIEW_REVISION = "m8-o7-runtime-review-v1"
O7_RUNTIME_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "three-quarter-west",
    "three-quarter-east",
    "site-overview",
    "rear-garden",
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
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render canonical and integrated O7 views from the exact exported meshes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O7_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = materialize_o1_runtime_specification(seed, profile_id)
    model_stage_dir = output_dir / "models" / "stage"
    model_sidecar = export_o7_tree_model_stage(specification, model_stage_dir)
    render_outdoor_portfolio(
        specification,
        model_sidecar,
        model_stage_dir / "o7-tree-model.usda",
        output_dir / "models",
        review_revision=O7_RUNTIME_REVIEW_REVISION,
        title="O7 tree model",
        manifest_name="o7-tree-model-review-manifest.json",
        overview_name="o7-tree-model.png",
        overview_view_id="three-quarter-west",
        poses=_canonical_poses(specification),
        focus_ids=tuple(
            semantic_id
            for semantic_id in O7_FOCUS_IDS
            if semantic_id.startswith("tree.front.")
        ),
        resolution=resolution,
        error_prefix="O7_TREE_MODEL_REVIEW",
    )
    stage_dir = output_dir / "stage"
    sidecar = export_o7_vegetation_stage(specification, stage_dir)
    return render_outdoor_portfolio(
        specification,
        sidecar,
        stage_dir / "o7-vegetation.usda",
        output_dir,
        review_revision=O7_RUNTIME_REVIEW_REVISION,
        title="O7 vegetation",
        manifest_name="o7-runtime-review-manifest.json",
        overview_name="o7-vegetation.png",
        overview_view_id="site-overview",
        poses=_integrated_poses(specification),
        focus_ids=O7_FOCUS_IDS,
        resolution=resolution,
        error_prefix="O7_RUNTIME_REVIEW",
    )


def _canonical_poses(specification: ResidentialSceneSpec) -> dict[str, CameraPose]:
    front_members = tuple(
        item.geometry.world_bounds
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
    ).geometry.world_bounds
    target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        rear.maximum.z_m * 0.66,
    )
    return {
        "site-overview": (
            (19.0, -17.0, 16.0),
            (6.0, 8.0, 2.4),
            (0.0, 0.0, 1.0),
        ),
        "rear-garden": (
            (target[0] + 10.0, target[1] + 9.0, target[2] + 4.0),
            target,
            (0.0, 0.0, 1.0),
        ),
    }
