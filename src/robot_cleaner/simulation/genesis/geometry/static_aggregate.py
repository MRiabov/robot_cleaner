"""Single-body static collision composition for Genesis OpenUSD loading."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Mapping

from pxr import Usd, UsdGeom, UsdPhysics

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecarEntry,
)

STATIC_COLLIDABLE_AGGREGATE_NAME = "m8.static-collidable.aggregate"
STATIC_COLLIDABLE_AGGREGATE_PRIM_PATH = "/StaticAggregate"


def write_static_collidable_aggregate_usd(
    openusd_stage: Usd.Stage,
    entries: tuple[UsdSidecarEntry, ...],
    *,
    runtime_meshes: Mapping[str, Path] | None,
) -> Path:
    """Reference selected source roots beneath one fixed USD rigid body.

    Semantic identity remains in the source sidecar. The generated layer is
    deliberately only a Genesis collision import adapter, so its child prims
    carry no runtime locator contract.
    """
    del runtime_meshes  # Source USD references retain their accepted mesh assets.
    source_path = Path(openusd_stage.GetRootLayer().realPath).resolve()
    digest = sha256(
        (
            "m8-static-aggregate-usd-v1\n"
            + f"{source_path}\n"
            + "\n".join(
                f"{entry.semantic_id}:{entry.geometry_digest}" for entry in entries
            )
        ).encode()
    ).hexdigest()
    path = Path(gettempdir()) / "robot-cleaner" / "static-aggregates" / f"{digest}.usda"
    if path.is_file():
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    aggregate_openusd_stage = Usd.Stage.CreateNew(str(path))
    aggregate = UsdGeom.Xform.Define(
        aggregate_openusd_stage,
        STATIC_COLLIDABLE_AGGREGATE_PRIM_PATH,
    )
    UsdPhysics.RigidBodyAPI.Apply(aggregate.GetPrim())
    for index, entry in enumerate(entries):
        member = aggregate_openusd_stage.DefinePrim(
            f"{STATIC_COLLIDABLE_AGGREGATE_PRIM_PATH}/shape_{index:06d}",
            "Xform",
        )
        member.GetReferences().AddReference(str(source_path), entry.prim_path)
    aggregate_openusd_stage.SetDefaultPrim(aggregate.GetPrim())
    aggregate_openusd_stage.GetRootLayer().Save()
    return path
