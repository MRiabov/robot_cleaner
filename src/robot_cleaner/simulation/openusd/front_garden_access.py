"""O5 front-garden and access geometry composed with the reviewed house scene."""

from __future__ import annotations

from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)
from robot_cleaner.simulation.artifact_contracts import (
    UsdSidecarEntry,
    canonical_json_sha256,
)
from robot_cleaner.simulation.openusd.complex_glazing import (
    export_o4_complex_glazing_stage,
)
from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_CATALOG_REVISION,
    GRASS_MODEL_TAG,
    PreparedGrassModel,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    export_geometry_stage,
    stage_inventory_digest,
    validate_fixture_stage,
)

_O5_PREFIXES = (
    "access.",
    "boundary.",
    "garden.bed",
    "garden.lawn",
    "garden.lightwell",
    "garden.planter.front",
    "garden.retaining-edge",
)
_O5_REQUIRED_IDS = frozenset(
    {
        "access.side-gate",
        "boundary.front-wall",
        "boundary.west.front-wall",
        "garden.bed",
        "garden.retaining-edge",
        "terrain.entrance-path",
    }
)


def export_o5_front_garden_access_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    grass_model: PreparedGrassModel | None = None,
) -> UsdStageSidecar:
    """Export the complete front-access assembly with its O1--O4 context.

    O5 is deliberately an integrated stage: a gate, retaining edge, boundary,
    path, and driveway are only reviewable when their owning house facade and
    the public street remain visible.  Rear structures, vegetation, vehicles,
    and clutter stay out of this selection; those are owned by O6--O8.
    """
    o4 = export_o4_complex_glazing_stage(specification, output_dir / "o4-context")
    by_id = {item.semantic_id: item for item in specification.objects}
    selected_ids = {entry.semantic_id for entry in o4.entries}
    selected_ids.update(
        identifier for identifier in by_id if identifier.startswith(_O5_PREFIXES)
    )
    if missing := _O5_REQUIRED_IDS - selected_ids:
        raise ValueError(
            "O5_FRONT_GARDEN_ACCESS_STAGE_MISSING_GEOMETRY:" + ",".join(sorted(missing))
        )
    grass_ids = {
        identifier
        for identifier in selected_ids
        if GRASS_MODEL_TAG in by_id[identifier].tags
    }
    geometry_ids = selected_ids - grass_ids
    sidecar = export_geometry_stage(
        output_dir,
        "o5-front-garden-access.usda",
        {
            identifier: by_id[identifier].geometry.shared_geometry
            for identifier in sorted(geometry_ids)
        },
        {
            identifier: by_id[identifier].interaction_role
            for identifier in sorted(geometry_ids)
        },
    )
    if grass_model is None:
        return sidecar
    return compose_grass_model_instances(
        output_dir / "o5-front-garden-access.usda",
        output_dir / "o5-front-garden-access.sidecar.json",
        sidecar,
        tuple(by_id[identifier] for identifier in sorted(grass_ids)),
        grass_model,
    )


def compose_grass_model_instances(
    stage_path: Path,
    sidecar_path: Path,
    base_sidecar: UsdStageSidecar,
    objects: tuple[SceneObject, ...],
    grass_model: PreparedGrassModel,
) -> UsdStageSidecar:
    if grass_model.catalog_revision != GRASS_MODEL_CATALOG_REVISION:
        raise ValueError("O5_GRASS_MODEL_CATALOG_REVISION_MISMATCH")
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise RuntimeError("O5_GRASS_MODEL_STAGE_OPEN_FAILED")
    replaced_ids = {item.semantic_id for item in objects}
    entries = [
        entry for entry in base_sidecar.entries if entry.semantic_id not in replaced_ids
    ]
    for item in objects:
        entries.append(_add_grass_model_reference(stage, item, grass_model))
    stage.GetRootLayer().Save()
    ordered = tuple(sorted(entries, key=lambda entry: entry.semantic_id))
    sidecar = UsdStageSidecar(
        export_revision="m8-grass-model-composition-v1",
        inventory_digest=canonical_json_sha256(
            [entry.model_dump(mode="json") for entry in ordered]
        ),
        stage_inventory_digest=stage_inventory_digest(stage),
        entries=ordered,
    )
    sidecar_path.write_text(sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_stage(stage_path, sidecar)
    return sidecar


def _add_grass_model_reference(
    stage: Usd.Stage, item: SceneObject, grass_model: PreparedGrassModel
) -> UsdSidecarEntry:
    if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL:
        raise ValueError(f"O5_GRASS_MODEL_ROLE_INVALID:{item.semantic_id}")
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O5_GRASS_MODEL_PROXY_BOX_REQUIRED:{item.semantic_id}")
    box = item.geometry
    prepared = grass_model.asset
    path = f"/M8/s_{item.semantic_id.encode().hex()}"
    if stage.GetPrimAtPath(path).IsValid():
        stage.RemovePrim(path)
    instance = UsdGeom.Xform.Define(stage, path)
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.AddTranslateOp().Set(
        (
            box.center_x_m,
            box.center_y_m,
            box.center_z_m - box.size_z_m / 2.0 - prepared.bounds_min_m[2],
        )
    )
    instance.AddRotateXYZOp().Set((0.0, 0.0, _model_yaw_deg(item)))
    prim = instance.GetPrim()
    prim.SetCustomDataByKey("m8:runtime_glb_sha256", prepared.runtime_glb_sha256)
    prim.SetCustomDataByKey("m8:asset_id", prepared.asset_id)
    prim.SetCustomDataByKey("m8:usd_layer_sha256", prepared.usd_layer_sha256)
    prim.SetCustomDataByKey("m8:source_semantic_id", item.semantic_id)
    prim.SetCustomDataByKey("m8:license_id", prepared.license_id)
    prim.SetCustomDataByKey("m8:source_uri", prepared.source_uri)
    prim.SetCustomDataByKey("m8:asset_origin", "imported-cc0-model")
    prim.SetCustomDataByKey("m8:catalog_revision", grass_model.catalog_revision)
    geometry_name = "mesh" if len(prepared.components) == 1 else "mesh_000"
    return UsdSidecarEntry(
        semantic_id=item.semantic_id,
        prim_path=path,
        geometry_prim_path=f"{path}/{geometry_name}",
        geometry_digest=prepared.runtime_glb_sha256,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry_form="mesh",
        collision_enabled=False,
        genesis_entity_name=item.semantic_id,
        genesis_locator=f"genesis.entity:{item.semantic_id}",
    )


def _model_yaw_deg(item: SceneObject) -> float:
    values = tuple(
        tag.removeprefix("model-yaw-deg:")
        for tag in item.tags
        if tag.startswith("model-yaw-deg:")
    )
    if len(values) != 1:
        raise ValueError(f"O5_GRASS_MODEL_YAW_REQUIRED:{item.semantic_id}")
    return float(values[0])
