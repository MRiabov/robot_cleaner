"""Seeded exterior-property LODs for O9 neighbourhood rows."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from random import Random
from typing import Protocol

from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.shell import (
    build_house_shell,
)
from robot_cleaner.simulation.scene.infrastructure.construction.objects import (
    _scene_object,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import StreetContextVariant
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)


class ContextArrangement(Protocol):
    """Street-family fields required by one context property."""

    @property
    def city(self) -> str: ...

    @property
    def bungalow_houses(self) -> bool: ...

    @property
    def inner_urban(self) -> bool: ...


@dataclass(frozen=True)
class ContextPropertyResult:
    """One adapted exterior property and its retained seed decisions."""

    objects: tuple[SceneObject, ...]
    decisions: tuple[str, ...]


def build_context_property(
    semantic_id: str,
    center_x_m: float,
    center_y_m: float,
    *,
    faces_positive_y: bool,
    scene_seed: int,
    variant: StreetContextVariant,
    scene_arrangement: ContextArrangement,
    canonical_height: bool,
    outside_side: str | None = None,
    outside_edge_x_m: float | None = None,
) -> ContextPropertyResult:
    """Reuse the residential exterior grammar and compile a lightweight context LOD."""
    child_seed = _stable_seed(scene_seed, semantic_id)
    random = Random(f"m8-o9-context-property:{child_seed}")
    canonical_form, compatible_forms = _house_form_family(scene_arrangement)
    house_form = canonical_form if canonical_height else random.choice(compatible_forms)
    full_source = build_house_shell(
        f"{scene_arrangement.city}-context-property",
        child_seed,
        house_form=house_form,
    )
    primary_source = tuple(
        item for item in full_source if not _is_adjoining_house_detail(item)
    )
    source = tuple(item for item in primary_source if _retain_in_context_lod(item))
    source_root = next(item for item in source if item.semantic_id == "house.main")
    source_center_x_m = source_root.geometry.center_x_m
    source_center_y_m = source_root.geometry.center_y_m
    source_min_z_m = min(
        item.geometry.world_frame_bounds.minimum.z_m for item in primary_source
    )
    source_max_z_m = max(
        item.geometry.world_frame_bounds.maximum.z_m for item in primary_source
    )
    source_height_m = source_max_z_m - source_min_z_m
    target_height_m = (
        _canonical_height_m(scene_arrangement) if canonical_height else source_height_m
    )
    height_scale = target_height_m / source_height_m
    source_width_m = max(
        item.geometry.world_frame_bounds.maximum.x_m for item in primary_source
    ) - min(item.geometry.world_frame_bounds.minimum.x_m for item in primary_source)
    source_depth_m = max(
        item.geometry.world_frame_bounds.maximum.y_m for item in primary_source
    ) - min(item.geometry.world_frame_bounds.minimum.y_m for item in primary_source)
    lot_width_m = source_width_m + 0.6
    lot_depth_m = source_depth_m + 3.0
    if outside_side == "west" and outside_edge_x_m is not None:
        center_x_m = min(center_x_m, outside_edge_x_m - lot_width_m / 2.0)
    elif outside_side == "east" and outside_edge_x_m is not None:
        center_x_m = max(center_x_m, outside_edge_x_m + lot_width_m / 2.0)
    common_tags = _context_tags(
        variant,
        "seeded-context-property",
        f"house-form:{house_form}",
        "lane-base-z:0.000",
        "canonical-height" if canonical_height else "compatible-height-variant",
    )
    elevation_material = random.choice(
        (MountingSurfaceMaterial.BRICK, MountingSurfaceMaterial.RENDER)
        if scene_arrangement.city == "dublin"
        else (
            MountingSurfaceMaterial.RENDER,
            MountingSurfaceMaterial.STONE,
            MountingSurfaceMaterial.BRICK,
        )
    )
    id_map = {item.semantic_id: f"{semantic_id}.{item.semantic_id}" for item in source}
    adapted = _adapt_house_objects(
        source,
        id_map=id_map,
        center_x_m=center_x_m,
        center_y_m=center_y_m,
        source_center_x_m=source_center_x_m,
        source_center_y_m=source_center_y_m,
        source_min_z_m=source_min_z_m,
        height_scale=height_scale,
        faces_positive_y=faces_positive_y,
        elevation_material=elevation_material,
        common_tags=common_tags,
    )
    elevation_members = tuple(
        item
        for item in primary_source
        if item.scene_object_type is SceneObjectType.ELEVATION_WALL
    )
    elevation_min_z_m = min(
        item.geometry.world_frame_bounds.minimum.z_m for item in elevation_members
    )
    elevation_max_z_m = max(
        item.geometry.world_frame_bounds.maximum.z_m for item in elevation_members
    )
    adapted.append(
        _scene_object(
            f"{semantic_id}.exterior-wall-lod",
            SceneObjectType.NEIGHBOUR_HOUSE,
            InteractionRole.KINEMATIC_VISUAL,
            center_x_m,
            center_y_m,
            ((elevation_min_z_m + elevation_max_z_m) / 2.0 - source_min_z_m)
            * height_scale,
            source_root.geometry.size_x_m,
            source_root.geometry.size_y_m,
            (elevation_max_z_m - elevation_min_z_m) * height_scale,
            elevation_material,
            "neighbour",
            parent_id=id_map["house.main"],
            protected=True,
            tags=(*common_tags, "exterior-wall-mass-lod"),
        )
    )
    _append_lot_lod(
        adapted,
        semantic_id=semantic_id,
        center_x_m=center_x_m,
        center_y_m=center_y_m,
        lot_width_m=lot_width_m,
        lot_depth_m=lot_depth_m,
        random=random,
        common_tags=common_tags,
    )
    return ContextPropertyResult(
        objects=tuple(adapted),
        decisions=(
            f"street_context_property:{semantic_id}:seed={child_seed}",
            f"street_context_property:{semantic_id}:form={house_form}",
            f"street_context_property:{semantic_id}:canonical_height={canonical_height}",
            f"street_context_property:{semantic_id}:height_m={target_height_m:.3f}",
            f"street_context_property:{semantic_id}:elevation_material={elevation_material}",
        ),
    )


def _adapt_house_objects(
    source: tuple[SceneObject, ...],
    *,
    id_map: dict[str, str],
    center_x_m: float,
    center_y_m: float,
    source_center_x_m: float,
    source_center_y_m: float,
    source_min_z_m: float,
    height_scale: float,
    faces_positive_y: bool,
    elevation_material: MountingSurfaceMaterial,
    common_tags: tuple[str, ...],
) -> list[SceneObject]:
    adapted: list[SceneObject] = []
    for item in source:
        local_x_m = item.geometry.center_x_m - source_center_x_m
        local_y_m = item.geometry.center_y_m - source_center_y_m
        if faces_positive_y:
            local_x_m = -local_x_m
            local_y_m = -local_y_m
        geometry_updates: dict[str, object] = {
            "center_x_m": center_x_m + local_x_m,
            "center_y_m": center_y_m + local_y_m,
            "center_z_m": (item.geometry.center_z_m - source_min_z_m) * height_scale,
        }
        if isinstance(item.geometry, PolygonPaneGeometry):
            geometry_updates["vertices_xz_m"] = tuple(
                (x_m, z_m * height_scale) for x_m, z_m in item.geometry.vertices_xz_m
            )
        else:
            geometry_updates["size_z_m"] = item.geometry.size_z_m * height_scale
        if faces_positive_y and hasattr(item.geometry, "yaw_deg"):
            geometry_updates["yaw_deg"] = _wrapped_yaw(item.geometry.yaw_deg + 180.0)
        is_glazing = item.scene_object_type is SceneObjectType.PANE
        type = (
            SceneObjectType.WINDOW_FRAME
            if is_glazing
            else SceneObjectType.NEIGHBOUR_HOUSE
            if item.scene_object_type is SceneObjectType.HOUSE
            else item.scene_object_type
        )
        material = (
            elevation_material
            if item.material
            in {MountingSurfaceMaterial.BRICK, MountingSurfaceMaterial.RENDER}
            else item.material
        )
        adapted.append(
            item.model_copy(
                update={
                    "semantic_id": id_map[item.semantic_id],
                    "scene_object_type": type,
                    "interaction_role": InteractionRole.KINEMATIC_VISUAL,
                    "geometry": item.geometry.model_copy(update=geometry_updates),
                    "material": material,
                    "owner": "neighbour",
                    "parent_id": (
                        id_map.get(item.parent_id, id_map["house.main"])
                        if item.parent_id is not None
                        else None
                    ),
                    "protected": True,
                    "reachable": None,
                    "tags": (
                        *(tag for tag in item.tags if not tag.endswith("-elevation")),
                        *common_tags,
                        *(("non-target-glazing",) if is_glazing else ()),
                    ),
                }
            )
        )
    return adapted


def _append_lot_lod(
    adapted: list[SceneObject],
    *,
    semantic_id: str,
    center_x_m: float,
    center_y_m: float,
    lot_width_m: float,
    lot_depth_m: float,
    random: Random,
    common_tags: tuple[str, ...],
) -> None:
    lot_id = f"{semantic_id}.lot"
    drive_on_east = random.choice((False, True))
    drive_x_m = center_x_m + (lot_width_m * 0.28) * (1.0 if drive_on_east else -1.0)
    adapted.extend(
        (
            _scene_object(
                lot_id,
                SceneObjectType.LAWN,
                InteractionRole.KINEMATIC_VISUAL,
                center_x_m,
                center_y_m,
                0.03,
                lot_width_m,
                lot_depth_m,
                0.06,
                MountingSurfaceMaterial.GRASS,
                "neighbour",
                tags=(*common_tags, "simplified-lot-lod"),
            ),
            _scene_object(
                f"{semantic_id}.drive",
                SceneObjectType.DRIVEWAY,
                InteractionRole.KINEMATIC_VISUAL,
                drive_x_m,
                center_y_m - lot_depth_m * 0.22,
                0.07,
                min(3.0, lot_width_m * 0.28),
                lot_depth_m * 0.56,
                0.08,
                random.choice(
                    (MountingSurfaceMaterial.PAVING, MountingSurfaceMaterial.CONCRETE)
                ),
                "neighbour",
                parent_id=lot_id,
                tags=(*common_tags, "simplified-drive-lod"),
            ),
            *(
                _scene_object(
                    f"{semantic_id}.job_site_edge.{side}",
                    SceneObjectType.WALL,
                    InteractionRole.KINEMATIC_VISUAL,
                    center_x_m + direction * (lot_width_m / 2.0 - 0.10),
                    center_y_m,
                    0.35,
                    0.20,
                    lot_depth_m,
                    0.70,
                    random.choice(
                        (MountingSurfaceMaterial.RENDER, MountingSurfaceMaterial.STONE)
                    ),
                    "neighbour",
                    parent_id=lot_id,
                    tags=(*common_tags, "simplified-job_site_edge-lod", side),
                )
                for side, direction in (("west", -1.0), ("east", 1.0))
            ),
        )
    )


def _house_form_family(
    scene_arrangement: ContextArrangement,
) -> tuple[str, tuple[str, ...]]:
    if scene_arrangement.bungalow_houses:
        return "partitioned-bungalow", ("glazed-bungalow", "topiary-bungalow")
    if scene_arrangement.inner_urban:
        return "terrace", ("urban-bay-terrace", "end-terrace", "paired-terrace")
    if scene_arrangement.city == "dublin":
        return "compact-semi", ("terrace", "linked-porch", "semi-detached")
    return "detached", ("gabled-detached", "semi-detached", "compact-semi")


def _retain_in_context_lod(item: SceneObject) -> bool:
    """Drop active-property detail while retaining a recognisable exterior shell."""
    if (
        item.scene_object_type
        in {
            SceneObjectType.PANE,
            SceneObjectType.WINDOW_FRAME,
            SceneObjectType.WINDOW_SILL,
            SceneObjectType.DOOR,
        }
        and ".front" not in item.semantic_id
    ):
        return False
    if item.scene_object_type is SceneObjectType.WINDOW_FRAME:
        return "window-frame" in item.tags or "door-frame" in item.tags
    return item.scene_object_type in {
        SceneObjectType.HOUSE,
        SceneObjectType.ROOF,
        SceneObjectType.ROOF_RIDGE,
        SceneObjectType.ROOF_FASCIA,
        SceneObjectType.ROOF_SOFFIT,
        SceneObjectType.GABLE,
        SceneObjectType.PANE,
        SceneObjectType.WINDOW_FRAME,
        SceneObjectType.WINDOW_SILL,
        SceneObjectType.DOOR,
        SceneObjectType.EXTENSION,
        SceneObjectType.CHIMNEY,
        SceneObjectType.GUTTER,
        SceneObjectType.DOWNPIPE,
        SceneObjectType.PORCH,
        SceneObjectType.BAY,
        SceneObjectType.STEP,
        SceneObjectType.RAILING,
    }


def _is_adjoining_house_detail(item: SceneObject) -> bool:
    """Exclude the property owner's bounded settlement preview from one property.

    That preview is useful around the active house, but retaining only parts of it
    inside every independently seeded O9 property creates overlapping, wall-less
    roof and glazing fragments. O9 emits each neighbouring property itself.
    """
    return item.semantic_id.startswith("house.adjoining.")


def _canonical_height_m(scene_arrangement: ContextArrangement) -> float:
    if scene_arrangement.bungalow_houses:
        return 5.20
    if scene_arrangement.inner_urban:
        return 8.20
    return 7.60


def _context_tags(variant: StreetContextVariant, *tags: str) -> tuple[str, ...]:
    return (
        "neighbourhood",
        "street-context",
        "outside-task-interaction-region",
        f"street-context:{variant}",
        *tags,
    )


def _stable_seed(seed: int, semantic_id: str) -> int:
    digest = sha256(f"{seed}:{semantic_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big")


def _wrapped_yaw(yaw_deg: float) -> float:
    return ((yaw_deg + 180.0) % 360.0) - 180.0
