"""O7 vegetation composition over supported O1/O5/O6 residential regions."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from hashlib import sha256

from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    HeightFieldTerrain,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
    SurfaceMaterial,
    VegetationForm,
    VegetationGeometry,
)
from robot_cleaner.scene.model.residential.topology import ResidentialSiteTopology

_VEGETATION_FORMS = {
    SceneObjectKind.TREE_TRUNK: VegetationForm.TRUNK,
    SceneObjectKind.TREE_ROOT: VegetationForm.ROOT,
    SceneObjectKind.TREE_BRANCH: VegetationForm.BRANCH,
    SceneObjectKind.TREE_CANOPY: VegetationForm.CANOPY,
    SceneObjectKind.HEDGE: VegetationForm.HEDGE,
    SceneObjectKind.SHRUB: VegetationForm.SHRUB,
    SceneObjectKind.PLANT: VegetationForm.PLANT,
}


def build_vegetation_objects(
    objects: list[SceneObject], topology: ResidentialSiteTopology, *, seed: int
) -> tuple[SceneObject, ...]:
    """Upgrade vegetation placeholders and add task-readable tree assemblies."""
    boundary_aligned = _align_side_hedge_with_neighbour_boundary(objects)
    source = [
        *boundary_aligned,
        *_neighbour_boundary_hedges(boundary_aligned, seed),
        *_wall_cap_hedges(boundary_aligned, seed),
        *_front_tree(boundary_aligned, seed),
        *_rear_tree(topology, seed),
        _windfall_branch(topology, seed),
        *_distant_tree(topology, seed),
    ]
    result: list[SceneObject] = []
    for item in source:
        form = _form_for(item)
        if form is None:
            result.append(item)
            if item.kind is SceneObjectKind.PLANTER:
                result.append(_planter_plant(item, seed))
            continue
        result.append(_with_vegetation_geometry(item, form, seed))
        if item.kind is SceneObjectKind.TREE_TRUNK:
            result.extend(_tree_task_members(item, seed))
    return tuple(result)


def _align_side_hedge_with_neighbour_boundary(
    objects: list[SceneObject],
) -> list[SceneObject]:
    """Move the frontage side hedge onto the neighbour edge, preserving access."""
    east_wall = next(
        (item for item in objects if item.semantic_id == "boundary.east.wall"), None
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
                                "neighbour-boundary",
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
            item.kind in {SceneObjectKind.HEDGE, SceneObjectKind.SHRUB}
            and "wall-mounted" not in item.tags
        ):
            delta_z_m = (
                terrain.height_at_m(item.geometry.center_x_m, item.geometry.center_y_m)
                - item.geometry.world_bounds.minimum.z_m
            )
        elif "windfall-branch" in item.tags:
            delta_z_m = (
                terrain.height_at_m(item.geometry.center_x_m, item.geometry.center_y_m)
                - item.geometry.world_bounds.minimum.z_m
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


def _neighbour_boundary_hedges(
    objects: list[SceneObject], seed: int
) -> tuple[SceneObject, ...]:
    """Add two varied hedge-fence runs along the customer/neighbour wall."""
    east_wall = next(
        (item for item in objects if item.semantic_id == "boundary.east.wall"), None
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
        _vegetation_object(
            f"boundary.east.neighbour-hedge.{index + 1}",
            SceneObjectKind.HEDGE,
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
                "neighbour-boundary",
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
        if item.kind is SceneObjectKind.WALL
        and item.semantic_id in {"boundary.front-wall", "reference.boundary.low-wall"}
        and item.geometry.size_z_m <= 1.15
    )
    return tuple(
        _vegetation_object(
            f"{wall.semantic_id}.hedge-cap",
            SceneObjectKind.HEDGE,
            VegetationForm.HEDGE,
            wall.geometry.center_x_m,
            wall.geometry.center_y_m,
            wall.geometry.world_bounds.maximum.z_m + 0.48,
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
        - item.geometry.world_bounds.minimum.z_m
        for item in objects
        if item.kind is SceneObjectKind.TREE_TRUNK
    }


def tree_assembly_id(semantic_id: str, lifts: dict[str, float]) -> str | None:
    """Resolve a semantic member to its tree assembly support translation."""
    return next((root for root in lifts if semantic_id.startswith(f"{root}.")), None)


def _form_for(item: SceneObject) -> VegetationForm | None:
    if item.kind is SceneObjectKind.SHRUB and "topiary" in item.tags:
        return VegetationForm.TOPIARY
    return _VEGETATION_FORMS.get(item.kind)


def _with_vegetation_geometry(
    item: SceneObject, form: VegetationForm, seed: int
) -> SceneObject:
    box = item.geometry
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
    base_z_m = box.world_bounds.minimum.z_m
    root_span_m = 1.7 if seed % 4 == 3 else 1.2
    root = _vegetation_object(
        f"{trunk.semantic_id.removesuffix('.trunk')}.root",
        SceneObjectKind.TREE_ROOT,
        VegetationForm.ROOT,
        box.center_x_m,
        box.center_y_m,
        base_z_m + 0.14,
        max(root_span_m, box.size_x_m * 2.2),
        max(root_span_m, box.size_y_m * 2.2),
        0.28,
        seed,
        trunk.owner,
        parent_id=trunk.semantic_id,
        role=trunk.interaction_role,
        tags=("root-area", "support-exclusion", "route-clearance-effect"),
    )
    branch_base_z_m = box.world_bounds.maximum.z_m - box.size_z_m * 0.18
    branches = tuple(
        _vegetation_object(
            f"{trunk.semantic_id.removesuffix('.trunk')}.branch.{index + 1}",
            SceneObjectKind.TREE_BRANCH,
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


def _front_tree(objects: list[SceneObject], seed: int) -> tuple[SceneObject, ...]:
    """Place the front tree inside its authored lawn, clear of the facade.

    The former fixed Y coordinate put the crown at the rear edge of shorter
    lawns, where it crowded the house and made the tree appear detached from
    its intended garden position after frontage grading.  The lawn is the
    stable placement authority. The crown is placed at the lawn's outer edge
    so it does not overlap the entrance path or obscure the stair axis.
    """
    front_lawn = next(
        (item for item in objects if item.semantic_id == "garden.lawn.front"), None
    )
    if front_lawn is None or not isinstance(front_lawn.geometry, BoxGeometry):
        raise ValueError("O7_FRONT_TREE_REQUIRES_FRONT_LAWN")
    lawn = front_lawn.geometry
    root = "tree.front"
    canopy_size_x_m = 4.0
    canopy_size_y_m = 4.0
    minimum_x_m = lawn.world_bounds.minimum.x_m + canopy_size_x_m / 2.0
    maximum_x_m = lawn.world_bounds.maximum.x_m - canopy_size_x_m / 2.0
    if minimum_x_m > maximum_x_m:
        raise ValueError("O7_FRONT_TREE_LAWN_TOO_NARROW")
    x_m = maximum_x_m
    y_m = lawn.center_y_m
    return (
        _vegetation_object(
            f"{root}.trunk",
            SceneObjectKind.TREE_TRUNK,
            VegetationForm.TRUNK,
            x_m,
            y_m,
            2.0,
            0.5,
            0.5,
            4.0,
            seed + 1,
            "customer",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("mature-tree", "front-garden", "protected-property"),
        ),
        _vegetation_object(
            f"{root}.canopy",
            SceneObjectKind.TREE_CANOPY,
            VegetationForm.CANOPY,
            x_m,
            y_m,
            4.1,
            canopy_size_x_m,
            canopy_size_y_m,
            2.1,
            seed + 2,
            "customer",
            parent_id=f"{root}.trunk",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("canopy", "front-garden", "mast-exclusion"),
        ),
    )


def _rear_tree(topology: ResidentialSiteTopology, seed: int) -> tuple[SceneObject, ...]:
    x_m = topology.lot_origin.x_m + 8.5 - topology.house_translation.x_m
    y_m = topology.lot_origin.y_m + 18.0 - topology.house_translation.y_m
    root = "tree.rear"
    return (
        _vegetation_object(
            f"{root}.trunk",
            SceneObjectKind.TREE_TRUNK,
            VegetationForm.TRUNK,
            x_m,
            y_m,
            2.5,
            0.62,
            0.62,
            5.0,
            seed + 101,
            "customer",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("mature-tree", "rear-garden", "protected-property"),
        ),
        _vegetation_object(
            f"{root}.canopy",
            SceneObjectKind.TREE_CANOPY,
            VegetationForm.CANOPY,
            x_m,
            y_m,
            5.65,
            4.5,
            4.2,
            2.6,
            seed + 102,
            "customer",
            parent_id=f"{root}.trunk",
            role=InteractionRole.STATIC_COLLIDABLE,
            tags=("canopy", "rear-garden", "mast-exclusion"),
        ),
    )


def _distant_tree(
    topology: ResidentialSiteTopology, seed: int
) -> tuple[SceneObject, ...]:
    x_m = topology.lot_origin.x_m + topology.lot_width_m + 5.0
    y_m = topology.lot_origin.y_m + topology.lot_depth_m * 0.72
    root = "vegetation.context.east.tree"
    return (
        _vegetation_object(
            f"{root}.trunk",
            SceneObjectKind.TREE_TRUNK,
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
        _vegetation_object(
            f"{root}.canopy",
            SceneObjectKind.TREE_CANOPY,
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


def _windfall_branch(topology: ResidentialSiteTopology, seed: int) -> SceneObject:
    """Add one grounded branch that can be displaced into an occupied route."""
    return _vegetation_object(
        "vegetation.windfall-branch",
        SceneObjectKind.TREE_BRANCH,
        VegetationForm.BRANCH,
        topology.lot_origin.x_m + topology.lot_width_m - 1.4,
        topology.lot_origin.y_m + topology.lot_depth_m - 2.0,
        0.28,
        0.22,
        0.22,
        2.2,
        seed + 250,
        "customer",
        role=InteractionRole.DYNAMIC_RIGID,
        pitch_deg=82.0,
        yaw_deg=float((seed * 29) % 120 - 60),
        tags=(
            "windfall-branch",
            "movable-vegetation",
            "route-clearance-effect",
        ),
    )


def _planter_plant(planter: SceneObject, seed: int) -> SceneObject:
    box = planter.geometry
    return _vegetation_object(
        f"{planter.semantic_id}.plant",
        SceneObjectKind.PLANT,
        VegetationForm.PLANT,
        box.center_x_m,
        box.center_y_m,
        box.world_bounds.maximum.z_m + 0.28,
        box.size_x_m * 0.86,
        box.size_y_m * 0.86,
        0.56,
        seed,
        planter.owner,
        parent_id=planter.semantic_id,
        role=planter.interaction_role,
        tags=("planter-plant", "protected-property"),
    )


def _vegetation_object(
    semantic_id: str,
    kind: SceneObjectKind,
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
        kind=kind,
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
            SurfaceMaterial.TIMBER
            if kind
            in {
                SceneObjectKind.TREE_TRUNK,
                SceneObjectKind.TREE_ROOT,
                SceneObjectKind.TREE_BRANCH,
            }
            else SurfaceMaterial.GRASS
        ),
        owner=owner,
        parent_id=parent_id,
        protected=True,
        tags=tags,
    )


def _member_seed(seed: int, semantic_id: str) -> int:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big")
