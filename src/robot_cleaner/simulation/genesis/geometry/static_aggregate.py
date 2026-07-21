"""Exact fixed-collider batching for Genesis OpenUSD materialization."""

from __future__ import annotations

from hashlib import sha256
from math import radians
from pathlib import Path
from tempfile import gettempdir
from typing import Mapping
from xml.etree import ElementTree

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.genesis.geometry.usd_meshes import runtime_mesh_path
from robot_cleaner.simulation.geometry.collision_meshes import (
    COLLISION_REPAIR_REVISION,
    watertight_collision_mesh_path,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    O8_ASSET_SPECS,
    O8AssetFamily,
)
from robot_cleaner.simulation.openusd.stage import UsdSidecarEntry

STATIC_COLLIDABLE_AGGREGATE_NAME = "m8.static-collidable.aggregate"
STATIC_COLLIDABLE_AGGREGATE_BASE_LINK = "m8_static_collidable_aggregate"


def static_aggregate_member_link_name(index: int) -> str:
    """Return the stable URDF link name for one ordered semantic member."""
    if index < 0:
        raise ValueError("STATIC_AGGREGATE_MEMBER_INDEX_NEGATIVE")
    return f"member_{index:06d}"


def static_aggregate_member_locator(index: int) -> str:
    """Return the stable runtime subgeometry locator for one semantic member."""
    return (
        STATIC_COLLIDABLE_AGGREGATE_NAME
        + f"::link::{static_aggregate_member_link_name(index)}::geom::000000"
    )


def write_static_collidable_aggregate_urdf(
    stage: Usd.Stage,
    entries: tuple[UsdSidecarEntry, ...],
    *,
    runtime_meshes: Mapping[str, Path] | None,
    include_visuals: bool = True,
) -> tuple[Path, dict[str, str]]:
    """Compile fixed collidables into one rigid entity with named subgeometry."""
    digest = sha256(
        (
            f"m8-static-aggregate-urdf-v4:{COLLISION_REPAIR_REVISION}:"
            f"visuals={include_visuals}\n"
            + "\n".join(
                f"{entry.semantic_id}:{entry.geometry_digest}:"
                f"{_collision_triangle_ceiling(stage.GetPrimAtPath(entry.prim_path))}"
                for entry in entries
            )
        ).encode()
    ).hexdigest()
    path = Path(gettempdir()) / "robot-cleaner" / "static-aggregates" / f"{digest}.urdf"
    locators = {
        entry.semantic_id: static_aggregate_member_locator(index)
        for index, entry in enumerate(entries)
    }
    if path.is_file():
        return path, locators

    robot = ElementTree.Element("robot", name="m8_static_collidable_aggregate")
    ElementTree.SubElement(robot, "link", name=STATIC_COLLIDABLE_AGGREGATE_BASE_LINK)
    for index, entry in enumerate(entries):
        root = stage.GetPrimAtPath(entry.prim_path)
        prim = stage.GetPrimAtPath(entry.geometry_prim_path)
        values = {
            op.GetOpName().split(":")[-1]: op.Get()
            for op in UsdGeom.Xformable(root).GetOrderedXformOps()
        }
        translate = tuple(values.get("translate", (0.0, 0.0, 0.0)))
        rotate_degrees = tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0)))
        rpy = tuple(radians(float(value)) for value in rotate_degrees)
        visual_geometry: tuple[str, tuple[float, float, float] | Path]
        collision_geometry: tuple[str, tuple[float, float, float] | Path]
        if prim.IsA(UsdGeom.Cube):
            scale = next(
                op.Get()
                for op in UsdGeom.Xformable(prim).GetOrderedXformOps()
                if op.GetOpName().split(":")[-1] == "scale"
            )
            visual_geometry = (
                "box",
                tuple(float(value) * 2.0 for value in scale),
            )
            collision_geometry = visual_geometry
        else:
            visual_path = runtime_mesh_path(
                root,
                entry,
                runtime_meshes,
                fallback_mesh=UsdGeom.Mesh(prim),
            )
            visual_geometry = (
                "mesh",
                visual_path,
            )
            collision_geometry = (
                "mesh",
                watertight_collision_mesh_path(
                    visual_path,
                    maximum_faces=_collision_triangle_ceiling(root),
                ),
            )
        link_name = static_aggregate_member_link_name(index)
        link = ElementTree.SubElement(robot, "link", name=link_name)
        joint = ElementTree.SubElement(
            robot,
            "joint",
            name=f"{link_name}_joint",
            type="fixed",
        )
        ElementTree.SubElement(
            joint,
            "parent",
            link=STATIC_COLLIDABLE_AGGREGATE_BASE_LINK,
        )
        ElementTree.SubElement(joint, "child", link=link_name)
        ElementTree.SubElement(
            joint,
            "origin",
            xyz=" ".join(f"{float(value):.9f}" for value in translate),
            rpy=" ".join(f"{value:.12f}" for value in rpy),
        )
        _append_collision_geometry(
            link,
            entry.semantic_id,
            visual_geometry if include_visuals else None,
            collision_geometry,
        )
    ElementTree.indent(robot, space="  ")
    path.parent.mkdir(parents=True, exist_ok=True)
    ElementTree.ElementTree(robot).write(
        path,
        encoding="utf-8",
        xml_declaration=True,
    )
    return path, locators


def _collision_triangle_ceiling(root: Usd.Prim) -> int:
    asset_id = root.GetCustomDataByKey("m8:asset_id")
    if not isinstance(asset_id, str) or not asset_id.startswith("o8."):
        return 50_000
    try:
        family = O8AssetFamily(asset_id.removeprefix("o8."))
    except ValueError as error:
        raise ValueError(f"O8_COLLISION_ASSET_FAMILY_UNKNOWN:{asset_id}") from error
    return O8_ASSET_SPECS[family].triangle_ceiling


def _append_collision_geometry(
    link: ElementTree.Element,
    semantic_id: str,
    visual_geometry: tuple[str, tuple[float, float, float] | Path] | None,
    collision_geometry: tuple[str, tuple[float, float, float] | Path],
) -> None:
    members = (
        (("visual", visual_geometry),) if visual_geometry is not None else ()
    ) + (("collision", collision_geometry),)
    for element_name, geometry in members:
        member = ElementTree.SubElement(link, element_name, name=semantic_id)
        ElementTree.SubElement(
            member,
            "origin",
            xyz="0 0 0",
            rpy="0 0 0",
        )
        geometry_element = ElementTree.SubElement(member, "geometry")
        geometry_kind, geometry_value = geometry
        if geometry_kind == "box":
            assert isinstance(geometry_value, tuple)
            ElementTree.SubElement(
                geometry_element,
                "box",
                size=" ".join(f"{value:.9f}" for value in geometry_value),
            )
        else:
            assert isinstance(geometry_value, Path)
            ElementTree.SubElement(
                geometry_element,
                "mesh",
                filename=str(geometry_value),
                scale="1 1 1",
            )
