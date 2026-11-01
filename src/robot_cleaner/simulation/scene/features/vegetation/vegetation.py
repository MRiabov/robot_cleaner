"""O7 vegetation composition over supported O1/O5/O6 residential regions."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from hashlib import sha256

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
)
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.features.vegetation.models import (
    VegetationForm,
    VegetationGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)

_DISTANT_TREE_ROOT = "vegetation.context.east.tree"

# The root mesh is a low flare, not a pedestal: it stays grounded like the other
# vegetation members but is a shallow plate, so the trunk meets the ground
# instead of standing on a 0.28 m box.
_TREE_ROOT_HEIGHT_M = 0.12

_VEGETATION_FORMS = {
    SceneObjectType.TREE_TRUNK: VegetationForm.TRUNK,
    SceneObjectType.TREE_ROOT: VegetationForm.ROOT,
    SceneObjectType.TREE_BRANCH: VegetationForm.BRANCH,
    SceneObjectType.TREE_CANOPY: VegetationForm.CANOPY,
    SceneObjectType.HEDGE: VegetationForm.HEDGE,
    SceneObjectType.SHRUB: VegetationForm.SHRUB,
    SceneObjectType.PLANT: VegetationForm.PLANT,
}


def build_vegetation_objects(
    objects: list[SceneObject], topology: ResidentialJobSiteTopology, *, seed: int
) -> tuple[SceneObject, ...]:
    """Upgrade vegetation placeholders and add task-readable tree assemblies."""
    aligned_hedge_objects = _align_side_hedge_with_neighbour_job_site_edge(objects)
    source = [
        *aligned_hedge_objects,
        *_neighbour_job_site_edge_hedges(aligned_hedge_objects, seed),
        *_wall_cap_hedges(aligned_hedge_objects, seed),
        *_front_tree(seed),
        *_rear_tree(topology, seed),
        *_distant_tree(topology, seed),
    ]
    result: list[SceneObject] = []
    for item in source:
        form = _form_for(item)
        if form is None:
            result.append(item)
            if item.scene_object_type is SceneObjectType.PLANTER:
                result.append(_planter_plant(item, seed))
            continue
        result.append(_with_vegetation_geometry(item, form, seed))
        if item.scene_object_type is SceneObjectType.TREE_TRUNK:
            result.extend(_tree_task_members(item, seed))
    return tuple(result)


def relocate_distant_tree(objects: list[SceneObject]) -> list[SceneObject]:
    """Move the neighbouring tree out of a neighbour house it was placed in.

    The distant tree is sampled from the lot before the neighbourhood shells
    exist, so its seed-derived position can land inside an adjacent house. Its
    whole assembly moves together, and only when the trunk actually overlaps a
    neighbour shell.
    """
    trunk = next(
        (
            item
            for item in objects
            if item.semantic_id == f"{_DISTANT_TREE_ROOT}.trunk"
            and isinstance(item.geometry, BoxGeometry)
        ),
        None,
    )
    if trunk is None:
        return objects
    trunk_bounds = trunk.geometry.world_frame_bounds
    neighbour = next(
        (
            item
            for item in objects
            if item.scene_object_type is SceneObjectType.NEIGHBOUR_HOUSE
            and isinstance(item.geometry, BoxGeometry)
            and _overlaps_xy(trunk_bounds, item.geometry.world_frame_bounds)
        ),
        None,
    )
    if neighbour is None or not isinstance(neighbour.geometry, BoxGeometry):
        return objects
    target_y_m = neighbour.geometry.world_frame_bounds.minimum.y_m - 2.5
    delta_y_m = target_y_m - trunk.geometry.center_y_m
    return [
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_y_m": item.geometry.center_y_m + delta_y_m}
                )
            }
        )
        if isinstance(item.geometry, BoxGeometry)
        and item.semantic_id.startswith(_DISTANT_TREE_ROOT)
        else item
        for item in objects
    ]


def _overlaps_xy(first: Bounds3D, second: Bounds3D) -> bool:
    return (
        min(first.maximum.x_m, second.maximum.x_m)
        - max(first.minimum.x_m, second.minimum.x_m)
        > 0.0
        and min(first.maximum.y_m, second.maximum.y_m)
        - max(first.minimum.y_m, second.minimum.y_m)
        > 0.0
    )


def _align_side_hedge_with_neighbour_job_site_edge(
    objects: list[SceneObject],
) -> list[SceneObject]:
    """Move the frontage side hedge onto the neighbour edge, preserving access."""
    east_wall = next(
        (item for item in objects if item.semantic_id == "job_site_edge.east.wall"),
        None,
    )
    if east_wall is None:
        return objects
    aligned: list[SceneObject] = []
    for item in objects:
        if item.semantic_id != "reference.vegetation.hedge.side":
            aligned.append(item)
            continue
        aligned.append(
            item.model_copy(
                update={
                    "geometry": item.geometry.model_copy(
                        update={
                            "center_x_m": east_wall.geometry.center_x_m,
                            "size_x_m": 0.60,
                        }
                    ),
                    "parent_id": east_wall.semantic_id,
                    "tags": tuple(
                        dict.fromkeys(
                            (
                                *item.tags,
                                "garden-fence",
                                "neighbour-job_site_edge",
                            )
                        )
                    ),
                }
            )
        )
    return aligned


def ground_vegetation(
    objects: tuple[SceneObject, ...], terrain: HeightFieldTerrain
) -> tuple[SceneObject, ...]:
    """Place each rooted assembly on its sampled support without shearing members."""
    shifts = tree_assembly_lifts(objects, terrain.height_at_m)
    grounded: list[SceneObject] = []
    for item in objects:
        tree_root = tree_assembly_id(item.semantic_id, shifts)
        if tree_root is not None:
            delta_z_m = shifts[tree_root]
        elif (
            item.scene_object_type in {SceneObjectType.HEDGE, SceneObjectType.SHRUB}
            and "wall-mounted" not in item.tags
        ):
            delta_z_m = (
                terrain.height_at_m(item.geometry.center_x_m, item.geometry.center_y_m)
                - item.geometry.world_frame_bounds.minimum.z_m
            )
        else:
            grounded.append(item)
            continue
        grounded.append(
            item.model_copy(
                update={
                    "geometry": item.geometry.model_copy(
                        update={"center_z_m": item.geometry.center_z_m + delta_z_m}
                    )
                }
            )
        )
    return tuple(grounded)


def _neighbour_job_site_edge_hedges(
    objects: list[SceneObject], seed: int
) -> tuple[SceneObject, ...]:
    """Add two varied hedge-fence runs along the property-owner/neighbour wall."""
    east_wall = next(
        (item for item in objects if item.semantic_id == "job_site_edge.east.wall"),
        None,
    )
    if east_wall is None:
        return ()
    box = east_wall.geometry
    segment_gap_m = 0.8
    segment_length_m = (box.size_y_m - segment_gap_m) / 2.0
    if segment_length_m <= 0.5:
        return ()
    x_m = box.center_x_m
    return tuple(
        _vegetation_scene_object(
            f"job_site_edge.east.neighbour-hedge.{index + 1}",
            SceneObjectType.HEDGE,
            VegetationForm.HEDGE,
            x_m,
            box.center_y_m
            + (-1.0 if index == 0 else 1.0) * (segment_length_m + segment_gap_m) / 2.0,
            0.9,
            0.60,
            segment_length_m,
            1.8,
            seed + 310 + index,
            east_wall.owner,
            role=InteractionRole.STATIC_COLLIDABLE,
            parent_id=east_wall.semantic_id,
            tags=(
                "hedge",
                "garden-fence",
                "neighbour-job_site_edge",
                "protected-property",
            ),
        )
        for index in range(2)
    )


def _wall_cap_hedges(objects: list[SceneObject], seed: int) -> tuple[SceneObject, ...]:
    """Turn selected low-wall sections into realistic wall-and-hedge boundaries."""
    candidates = tuple(
        item
        for item in objects
        if item.scene_object_type is SceneObjectType.WALL
        and item.semantic_id
        in {"job_site_edge.front-wall", "reference.job_site_edge.low-wall"}
        and item.geometry.size_z_m <= 1.15
    )
    return tuple(
        _vegetation_scene_object(
            f"{wall.semantic_id}.hedge-cap",
            SceneObjectType.HEDGE,
            VegetationForm.HEDGE,
            wall.geometry.center_x_m,
            wall.geometry.center_y_m,
            wall.geometry.world_frame_bounds.maximum.z_m + 0.48,
            max(0.5, wall.geometry.size_x_m * 0.96),
            max(0.46, wall.geometry.size_y_m + 0.22),
            0.96,
            seed + 330 + index,
            wall.owner,
            role=InteractionRole.STATIC_COLLIDABLE,
            parent_id=wall.semantic_id,
            tags=(
                "hedge",
                "garden-fence",
                "wall-mounted",
                "protected-property",
            ),
        )
        for index, wall in enumerate(candidates)
    )


def tree_assembly_lifts(
    objects: Iterable[SceneObject],
    support_height_at: Callable[[float, float], float],
) -> dict[str, float]:
    """Return one support translation per tree, preserving member offsets."""
    return {
        item.semantic_id.removesuffix(".trunk"): support_height_at(
            item.geometry.center_x_m, item.geometry.center_y_m
        )
        - item.geometry.world_frame_bounds.minimum.z_m
        for item in objects
        if item.scene_object_type is SceneObjectType.TREE_TRUNK
    }


def tree_assembly_id(semantic_id: str, lifts: dict[str, float]) -> str | None:
    """Resolve a semantic member to its tree assembly support translation."""
    return next((root for root in lifts if semantic_id.startswith(f"{root}.")), None)


def _form_for(item: SceneObject) -> VegetationForm | None:
    if item.scene_object_type is SceneObjectType.SHRUB and "topiary" in item.tags:
        return VegetationForm.TOPIARY
    return _VEGETATION_FORMS.get(item.scene_object_type)


def _with_vegetation_geometry(
    item: SceneObject, form: VegetationForm, seed: int
) -> SceneObject:
    box = item.geometry
    assert isinstance(box, BoxGeometry), "VEGETATION_GEOMETRY_NOT_BOX"
    return item.model_copy(
        update={
            "geometry": VegetationGeometry(
                center_x_m=box.center_x_m,
                center_y_m=box.center_y_m,
                center_z_m=box.center_z_m,
                size_x_m=box.size_x_m,
                size_y_m=box.size_y_m,
                size_z_m=box.size_z_m,
                roll_deg=box.roll_deg,
                pitch_deg=box.pitch_deg,
                yaw_deg=box.yaw_deg,
                form=form,
                variation_seed=_member_seed(seed, item.semantic_id),
            )
        }
    )


def _tree_task_members(trunk: SceneObject, seed: int) -> tuple[SceneObject, ...]:
    box = trunk.geometry
    base_z_m = box.world_frame_bounds.minimum.z_m
    root_span_m = 1.7 if seed % 4 == 3 else 1.2
    root_size_z_m = _TREE_ROOT_HEIGHT_M
    root = _vegetation_scene_object(
        f"{trunk.semantic_id.removesuffix('.trunk')}.root",
        SceneObjectType.TREE_ROOT,
        VegetationForm.ROOT,
        box.center_x_m,
        box.center_y_m,
        base_z_m + root_size_z_m / 2.0,
        max(root_span_m, box.size_x_m * 2.2),
        max(root_span_m, box.size_y_m * 2.2),
        root_size_z_m,
        seed,
        trunk.owner,
        parent_id=trunk.semantic_id,
        role=trunk.interaction_role,
        tags=("root-area", "support-exclusion", "route-clearance-effect"),
    )
    branch_base_z_m = box.world_frame_bounds.maximum.z_m - box.size_z_m * 0.18
    branches = tuple(
        _vegetation_scene_object(
            f"{trunk.semantic_id.removesuffix('.trunk')}.branch.{index + 1}",
            SceneObjectType.TREE_BRANCH,
            VegetationForm.BRANCH,
            box.center_x_m,
            box.center_y_m,
            branch_base_z_m,
            0.22,
            0.22,
            2.1 + 0.2 * index,
            seed + index,
            trunk.owner,
            parent_id=trunk.semantic_id,
            role=trunk.interaction_role,
            pitch_deg=52.0 + 4.0 * index,
            yaw_deg=(seed * 37.0 + index * 118.0) % 360.0 - 180.0,
            tags=("branch", "mast-clearance", "protected-property"),
        )
        for index in range(2)
    )
    return (root, *branches)


def _front_tree(seed: int) -> tuple[SceneObject, ...]:
    root = "tree.front"
    x_m = 8.5 if seed % 4 == 3 else 10.4
    return (
        _vegetation_scene_object(
            f"{root}.trunk",
            SceneObjectType.TREE_TRUNK,
            VegetationForm.TRUNK,
            x_m,
            5.4,
            2.0,
            0.5,
            0.5,
            4.0,
            seed + 1,
            "property_owner",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("mature-tree", "front-garden", "protected-property"),
        ),
        _vegetation_scene_object(
            f"{root}.canopy",
            SceneObjectType.TREE_CANOPY,
            VegetationForm.CANOPY,
            x_m,
            5.4,
            5.0,
            4.0,
            4.0,
            2.0,
            seed + 2,
            "property_owner",
            parent_id=f"{root}.trunk",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("canopy", "front-garden", "mast-exclusion"),
        ),
    )


def _rear_tree(
    topology: ResidentialJobSiteTopology, seed: int
) -> tuple[SceneObject, ...]:
    x_m = topology.lot_origin.x_m + 8.5 - topology.house_translation.x_m
    y_m = topology.lot_origin.y_m + 18.0 - topology.house_translation.y_m
    root = "tree.rear"
    return (
        _vegetation_scene_object(
            f"{root}.trunk",
            SceneObjectType.TREE_TRUNK,
            VegetationForm.TRUNK,
            x_m,
            y_m,
            2.5,
            0.62,
            0.62,
            5.0,
            seed + 101,
            "property_owner",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("mature-tree", "rear-garden", "protected-property"),
        ),
        _vegetation_scene_object(
            f"{root}.canopy",
            SceneObjectType.TREE_CANOPY,
            VegetationForm.CANOPY,
            x_m,
            y_m,
            5.65,
            4.5,
            4.2,
            2.6,
            seed + 102,
            "property_owner",
            parent_id=f"{root}.trunk",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("canopy", "rear-garden", "mast-exclusion"),
        ),
    )


def _distant_tree(
    topology: ResidentialJobSiteTopology, seed: int
) -> tuple[SceneObject, ...]:
    x_m = topology.lot_origin.x_m + topology.lot_width_m + 5.0
    y_m = topology.lot_origin.y_m + topology.lot_depth_m * 0.72
    root = "vegetation.context.east.tree"
    return (
        _vegetation_scene_object(
            f"{root}.trunk",
            SceneObjectType.TREE_TRUNK,
            VegetationForm.TRUNK,
            x_m,
            y_m,
            2.4,
            0.58,
            0.58,
            4.8,
            seed + 201,
            "neighbour",
            role=InteractionRole.KINEMATIC_VISUAL,
            tags=("distant-vegetation", "outside-task-interaction-region"),
        ),
        _vegetation_scene_object(
            f"{root}.canopy",
            SceneObjectType.TREE_CANOPY,
            VegetationForm.CANOPY,
            x_m,
            y_m,
            5.7,
            5.2,
            4.8,
            3.3,
            seed + 202,
            "neighbour",
            parent_id=f"{root}.trunk",
            role=InteractionRole.KINEMATIC_VISUAL,
            tags=("distant-vegetation", "outside-task-interaction-region"),
        ),
    )


def _planter_plant(planter: SceneObject, seed: int) -> SceneObject:
    box = planter.geometry
    return _vegetation_scene_object(
        f"{planter.semantic_id}.plant",
        SceneObjectType.PLANT,
        VegetationForm.PLANT,
        box.center_x_m,
        box.center_y_m,
        box.world_frame_bounds.maximum.z_m + 0.28,
        box.size_x_m * 0.86,
        box.size_y_m * 0.86,
        0.56,
        seed,
        planter.owner,
        parent_id=planter.semantic_id,
        role=planter.interaction_role,
        tags=("planter-plant", "protected-property"),
    )


def _vegetation_scene_object(
    semantic_id: str,
    type: SceneObjectType,
    form: VegetationForm,
    x_m: float,
    y_m: float,
    z_m: float,
    sx_m: float,
    sy_m: float,
    sz_m: float,
    seed: int,
    owner: str,
    *,
    role: InteractionRole,
    parent_id: str | None = None,
    pitch_deg: float = 0.0,
    yaw_deg: float = 0.0,
    tags: tuple[str, ...],
) -> SceneObject:
    return SceneObject(
        semantic_id=semantic_id,
        scene_object_type=type,
        interaction_role=role,
        geometry=VegetationGeometry(
            center_x_m=x_m,
            center_y_m=y_m,
            center_z_m=z_m,
            size_x_m=sx_m,
            size_y_m=sy_m,
            size_z_m=sz_m,
            pitch_deg=pitch_deg,
            yaw_deg=yaw_deg,
            form=form,
            variation_seed=_member_seed(seed, semantic_id),
        ),
        material=(
            MountingSurfaceMaterial.TIMBER
            if type
            in {
                SceneObjectType.TREE_TRUNK,
                SceneObjectType.TREE_ROOT,
                SceneObjectType.TREE_BRANCH,
            }
            else MountingSurfaceMaterial.GRASS
        ),
        owner=owner,
        parent_id=parent_id,
        protected=True,
        tags=tags,
    )


def _member_seed(seed: int, semantic_id: str) -> int:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big")
