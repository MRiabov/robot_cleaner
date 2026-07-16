"""O8 imported vehicle meshes composed over the O7 residential stage."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    ResidentialSceneSpec,
    SceneObjectKind,
)
from robot_cleaner.simulation.openusd.assets import PreparedRuntimeAsset
from robot_cleaner.simulation.openusd.stage import (
    UsdSidecarEntry,
    UsdStageSidecar,
    stage_inventory_digest,
    validate_fixture_stage,
)
from robot_cleaner.simulation.openusd.vegetation import (
    export_o7_vegetation_stage,
    load_o7_vegetation_assets,
)

O8_ASSET_CATALOG_REVISION = "m8-o8-imported-assets-v1"
O8_ASSET_MANIFESTS = {
    "sedan": "data/m8-runtime-assets/kenney/car-sedan/kenney.car-sedan.prepared.json",
}


def export_o8_imported_assets_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
) -> UsdStageSidecar:
    """Add the exact prepared sedan mesh, not the old vehicle box, to the site."""
    root = asset_root or Path(__file__).resolve().parents[4]
    sedan = _load_asset(root, "sedan")
    o7 = export_o7_vegetation_stage(
        specification, output_dir / "o7-context", asset_root=root
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / "o8-imported-assets.usda"
    stage_path.write_bytes(
        (output_dir / "o7-context" / "o7-vegetation.usda").read_bytes()
    )
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise RuntimeError("O8_IMPORTED_ASSETS_STAGE_OPEN_FAILED")
    entries = list(o7.entries)
    vehicles = tuple(
        item for item in specification.objects if item.kind is SceneObjectKind.VEHICLE
    )
    if not vehicles:
        raise ValueError("O8_IMPORTED_ASSETS_STAGE_MISSING_VEHICLE")
    for item in vehicles:
        if not isinstance(item.geometry, BoxGeometry):
            raise ValueError(
                f"O8_IMPORTED_ASSETS_UNSUPPORTED_VEHICLE_GEOMETRY:{item.semantic_id}"
            )
        entries.append(
            _add_sedan_instance(
                stage, item.semantic_id, item.interaction_role, item.geometry, sedan
            )
        )
    stage.GetRootLayer().Save()
    sidecar = UsdStageSidecar(
        export_revision=O8_ASSET_CATALOG_REVISION,
        inventory_digest=_entry_digest(entries),
        stage_inventory_digest=stage_inventory_digest(stage),
        entries=tuple(sorted(entries, key=lambda entry: entry.semantic_id)),
    )
    (output_dir / "o8-imported-assets.sidecar.json").write_text(
        sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    validate_fixture_stage(stage_path, sidecar)
    return sidecar


def _load_asset(root: Path, name: str) -> PreparedRuntimeAsset:
    relative = O8_ASSET_MANIFESTS[name]
    manifest = root / relative
    if not manifest.is_file():
        raise ValueError(f"O8_IMPORTED_ASSET_MANIFEST_MISSING:{relative}")
    asset = PreparedRuntimeAsset.model_validate_json(
        manifest.read_text(encoding="utf-8")
    )
    if not asset.runtime_glb.is_file() or not asset.usd_layer.is_file():
        raise ValueError(f"O8_IMPORTED_ASSET_DERIVED_FILE_MISSING:{asset.asset_id}")
    return asset


def load_o8_runtime_meshes(asset_root: Path | None = None) -> dict[str, Path]:
    """Return only verified local GLBs indexed by the digest embedded in USD."""
    root = asset_root or Path(__file__).resolve().parents[4]
    assets = [*load_o7_vegetation_assets(root).values(), _load_asset(root, "sedan")]
    return {asset.runtime_glb_sha256: asset.runtime_glb for asset in assets}


def _add_sedan_instance(
    stage: Usd.Stage,
    source_id: str,
    role: InteractionRole,
    geometry: BoxGeometry,
    asset: PreparedRuntimeAsset,
) -> UsdSidecarEntry:
    box = geometry
    identifier = f"asset.vehicle.{source_id}.sedan"
    path = f"/M8/s_{identifier.encode().hex()}"
    instance = UsdGeom.Xform.Define(stage, path)
    instance.GetPrim().GetReferences().AddReference(str(asset.usd_layer), "/Asset")
    instance.AddTranslateOp().Set(
        (box.center_x_m, box.center_y_m, box.center_z_m - box.size_z_m / 2.0)
    )
    instance.AddScaleOp().Set(
        (box.size_x_m / 1.5, box.size_y_m / 2.55, box.size_z_m / 1.3)
    )
    prim = instance.GetPrim()
    prim.SetCustomDataByKey("m8:runtime_glb_sha256", asset.runtime_glb_sha256)
    prim.SetCustomDataByKey("m8:asset_id", asset.asset_id)
    prim.SetCustomDataByKey("m8:usd_layer_sha256", asset.usd_layer_sha256)
    prim.SetCustomDataByKey("m8:source_semantic_id", source_id)
    return UsdSidecarEntry(
        semantic_id=identifier,
        prim_path=path,
        geometry_prim_path=f"{path}/mesh",
        geometry_digest=asset.runtime_glb_sha256,
        interaction_role=role,
        geometry_form="mesh",
        collision_enabled=role is not InteractionRole.KINEMATIC_VISUAL,
        genesis_entity_name=identifier,
        genesis_locator=f"genesis.entity:{identifier}",
    )


def _entry_digest(entries: list[UsdSidecarEntry]) -> str:
    return sha256(
        dumps(
            [
                entry.model_dump(mode="json")
                for entry in sorted(entries, key=lambda entry: entry.semantic_id)
            ],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
