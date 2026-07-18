"""O7 vegetation stage export over the complete O6 property context."""

from pathlib import Path

from robot_cleaner.domain.procedural_environment import (
    ResidentialSceneSpec,
    SceneObjectKind,
)
from robot_cleaner.simulation.openusd.backyard_access import (
    export_o6_backyard_access_stage,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    export_geometry_stage,
)

_VEGETATION_KINDS = frozenset(
    {
        SceneObjectKind.TREE_ROOT,
        SceneObjectKind.TREE_TRUNK,
        SceneObjectKind.TREE_BRANCH,
        SceneObjectKind.TREE_CANOPY,
        SceneObjectKind.HEDGE,
        SceneObjectKind.SHRUB,
        SceneObjectKind.PLANT,
        SceneObjectKind.PLANTER,
    }
)
# O7 now uses project-owned deterministic geometry. Keep the public catalog
# surface empty so stacked exporters remain compatible without reintroducing
# the retired stylized vegetation pack.
O7_ASSET_MANIFESTS: dict[str, str] = {}
_REQUIRED_IDS = frozenset(
    {
        "tree.front.root",
        "tree.front.trunk",
        "tree.front.canopy",
        "tree.rear.root",
        "tree.rear.trunk",
        "tree.rear.canopy",
        "vegetation.context.east.tree.trunk",
        "vegetation.context.east.tree.canopy",
    }
)


def export_o7_vegetation_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
) -> UsdStageSidecar:
    """Export every vegetation member as its exact shared runtime geometry."""
    del asset_root
    o6 = export_o6_backyard_access_stage(specification, output_dir / "o6-context")
    by_id = {item.semantic_id: item for item in specification.objects}
    if missing := _REQUIRED_IDS - set(by_id):
        raise ValueError(
            "O7_VEGETATION_STAGE_MISSING_GEOMETRY:" + ",".join(sorted(missing))
        )
    selected_ids = {entry.semantic_id for entry in o6.entries}
    selected_ids.update(
        item.semantic_id
        for item in specification.objects
        if item.kind in _VEGETATION_KINDS
    )
    return export_geometry_stage(
        output_dir,
        "o7-vegetation.usda",
        {
            semantic_id: by_id[semantic_id].geometry.shared_geometry
            for semantic_id in sorted(selected_ids)
        },
        {
            semantic_id: by_id[semantic_id].interaction_role
            for semantic_id in sorted(selected_ids)
        },
    )


def export_o7_tree_model_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdStageSidecar:
    """Export the exact front-tree members without site occluders for canonical review."""
    by_id = {item.semantic_id: item for item in specification.objects}
    selected_ids = tuple(
        sorted(
            semantic_id
            for semantic_id in by_id
            if semantic_id.startswith("tree.front.")
        )
    )
    if not {"tree.front.root", "tree.front.trunk", "tree.front.canopy"} <= set(
        selected_ids
    ):
        raise ValueError("O7_TREE_MODEL_STAGE_INCOMPLETE")
    return export_geometry_stage(
        output_dir,
        "o7-tree-model.usda",
        {
            semantic_id: by_id[semantic_id].geometry.shared_geometry
            for semantic_id in selected_ids
        },
        {
            semantic_id: by_id[semantic_id].interaction_role
            for semantic_id in selected_ids
        },
    )
