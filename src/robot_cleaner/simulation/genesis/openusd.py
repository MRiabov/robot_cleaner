"""Genesis-only loading of generated OpenUSD environment stages."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from pathlib import Path

import numpy as np
from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.simulation.genesis.environment import (
    GenesisSceneProtocol,
    get_genesis_module,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    validate_fixture_stage,
)


def materialize_usd_boxes(stage_path: Path, sidecar: UsdStageSidecar) -> dict[str, str]:
    """Materialize a USD stage through shared primitive and per-prim USD loaders."""
    validate_fixture_stage(stage_path, sidecar)
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    gs = get_genesis_module(seed=20260712)
    scene: GenesisSceneProtocol = gs.Scene(
        sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
        show_viewer=False,
    )
    try:
        scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.zeros((4, 4), dtype=np.int16),
                horizontal_scale=2.0,
                vertical_scale=0.1,
                pos=(-3.0, -3.0, 0.0),
            ),
            name="m8.native.terrain",
        )
        mapping: dict[str, str] = {}
        for entry in sidecar.entries:
            root = stage.GetPrimAtPath(entry.prim_path)
            prim = stage.GetPrimAtPath(entry.geometry_prim_path)
            fixed = entry.interaction_role is not InteractionRole.DYNAMIC_RIGID
            material = (
                gs.materials.Kinematic()
                if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
                else None
            )
            collision = entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            if prim.IsA(UsdGeom.Cube):
                values = {
                    op.GetOpName().split(":")[-1]: op.Get()
                    for op in UsdGeom.Xformable(root).GetOrderedXformOps()
                }
                scale = next(
                    op.Get()
                    for op in UsdGeom.Xformable(prim).GetOrderedXformOps()
                    if op.GetOpName().split(":")[-1] == "scale"
                )
                scene.add_entity(
                    gs.morphs.Box(
                        pos=tuple(values["translate"]),
                        size=tuple(value * 2.0 for value in scale),
                        euler=tuple(values["rotateXYZ"]),
                        fixed=fixed,
                        collision=collision,
                    ),
                    material=material,
                    name=entry.semantic_id,
                )
            else:
                scene.add_entity(
                    gs.morphs.USD(
                        file=str(stage_path),
                        prim_path=entry.geometry_prim_path,
                        fixed=fixed,
                        collision=collision,
                    ),
                    material=material,
                    name=entry.semantic_id,
                )
            mapping[entry.semantic_id] = entry.geometry_prim_path
        scene.build()
        scene.step()
        return mapping
    finally:
        scene.destroy()


def materialize_usd_fixture(stage_path: Path, sidecar: UsdStageSidecar) -> None:
    """Build and step a generated fixture stage; native terrain remains separate."""
    validate_fixture_stage(stage_path, sidecar)
    if any(
        entry.interaction_role is not InteractionRole.STATIC_COLLIDABLE
        for entry in sidecar.entries
    ):
        raise ValueError("USD_MIXED_ROLE_STAGE_REQUIRES_ROLE_AWARE_LOADER")
    gs = get_genesis_module(seed=20260712)
    scene: GenesisSceneProtocol = gs.Scene(
        sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
        show_viewer=False,
    )
    try:
        scene.add_entity(
            gs.morphs.USD(file=str(stage_path), fixed=True, collision=True),
            name="m8.openusd.fixture",
        )
        scene.build()
        scene.step()
    finally:
        scene.destroy()
