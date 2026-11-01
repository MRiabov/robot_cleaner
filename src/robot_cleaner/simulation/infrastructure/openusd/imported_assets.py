"""O8 exact-runtime ordinary assets composed over the O7 residential OpenUSD stage."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    ResolvedPrimInventory,
    UsdSidecar,
    UsdSidecarEntry,
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    LOCAL_FIXTURE_PROFILES,
    O8AssetFamily,
    O8CatalogAsset,
    O8CatalogProfile,
    load_o8_asset_catalog,
    o8_catalog_families,
    prepare_o8_local_fixture_catalog,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation import (
    export_o7_vegetation_openusd_stage,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

O8_ASSET_CATALOG_REVISION = "m8-o8-imported-assets-v4"
O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M = 0.005
O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO = 0.01
O8_ASSET_MANIFESTS = {
    family.value: f"{family.value}.catalog.json" for family in O8AssetFamily
}

_LOOSE_DYNAMIC_FAMILIES = frozenset(
    {
        O8AssetFamily.BICYCLE,
        O8AssetFamily.WHEELIE_BIN,
        O8AssetFamily.SHOVEL,
        O8AssetFamily.TYRE,
        O8AssetFamily.PATIO_CHAIR,
        O8AssetFamily.TOY_BALL,
        O8AssetFamily.STORAGE_CRATE,
        O8AssetFamily.WATERING_CAN,
        O8AssetFamily.PLANTER_POT,
        O8AssetFamily.GARDEN_GLOVES,
    }
)
_O8_KINDS = frozenset(
    {
        SceneObjectType.VEHICLE,
        SceneObjectType.BICYCLE,
        SceneObjectType.BIN,
        SceneObjectType.CLUTTER,
    }
)


def export_o8_imported_assets_openusd_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
    vegetation_asset_root: Path | None = None,
    catalog_profile: O8CatalogProfile,
) -> UsdSidecar:
    """Compose every selected O8 scene object from one generic hash-bound catalog path."""
    catalog_root = asset_root or output_dir / "catalog"
    catalog = _catalog(catalog_root, catalog_profile)
    o7 = export_o7_vegetation_openusd_stage(
        specification,
        output_dir / "o7-context",
        asset_root=vegetation_asset_root,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_path = output_dir / "o8-imported-assets.usda"
    openusd_stage_path.write_bytes(
        (output_dir / "o7-context" / "o7-vegetation.usda").read_bytes()
    )
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise RuntimeError("O8_IMPORTED_ASSETS_OPENUSD_STAGE_OPEN_FAILED")
    entries = list(o7.entries)
    selected = tuple(
        item for item in specification.objects if item.scene_object_type in _O8_KINDS
    )
    if not selected:
        raise ValueError("O8_IMPORTED_ASSETS_OPENUSD_STAGE_MISSING_SCENE_OBJECTS")
    for item in selected:
        entries.append(
            _add_asset_instance(
                openusd_stage, item, catalog[_asset_family(item)], catalog_profile
            )
        )
    openusd_stage.GetRootLayer().Save()
    return _write_sidecar(
        openusd_stage, entries, output_dir / "o8-imported-assets.sidecar.json"
    )


def export_o8_catalog_openusd_stage(
    output_dir: Path,
    *,
    asset_root: Path | None = None,
    catalog_profile: O8CatalogProfile,
) -> UsdSidecar:
    """Place every prepared family in a spaced isolated-review grid."""
    catalog_root = asset_root or output_dir / "catalog"
    catalog = _catalog(catalog_root, catalog_profile)
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_path = output_dir / "o8-asset-catalog.usda"
    openusd_stage = Usd.Stage.CreateNew(str(openusd_stage_path))
    root = UsdGeom.Xform.Define(openusd_stage, "/M8")
    openusd_stage.SetDefaultPrim(root.GetPrim())
    entries: list[UsdSidecarEntry] = []
    for index, (family, asset) in enumerate(catalog.items()):
        column, row = index % 4, index // 4
        role = (
            InteractionRole.DYNAMIC_RIGID
            if family in _LOOSE_DYNAMIC_FAMILIES
            else InteractionRole.STATIC_COLLIDABLE
        )
        entries.append(
            _add_catalog_reference(
                openusd_stage,
                f"catalog.{family.value}",
                role,
                asset,
                catalog_profile,
                translate=(
                    -15.0 + column * 10.0,
                    -10.0 + row * 10.0,
                    -catalog[family].prepared.bounds_min_m[2],
                ),
                source_semantic_id=f"catalog.{family.value}",
            )
        )
    openusd_stage.GetRootLayer().Save()
    return _write_sidecar(
        openusd_stage, entries, output_dir / "o8-asset-catalog.sidecar.json"
    )


def load_o8_runtime_meshes(
    asset_root: Path, *, catalog_profile: O8CatalogProfile
) -> dict[str, Path]:
    """Return only verified prepared GLBs indexed by their embedded digest."""
    return {
        asset.prepared.runtime_glb_sha256: asset.prepared.runtime_glb
        for asset in load_o8_asset_catalog(asset_root, profile=catalog_profile).values()
    }


def _catalog(
    root: Path, profile: O8CatalogProfile
) -> dict[O8AssetFamily, O8CatalogAsset]:
    selected_manifests = tuple(
        O8_ASSET_MANIFESTS[family.value] for family in o8_catalog_families(profile)
    )
    if all((root / relative).is_file() for relative in selected_manifests):
        return load_o8_asset_catalog(root, profile=profile)
    if profile not in LOCAL_FIXTURE_PROFILES:
        raise ValueError(f"O8_IMPORTED_CATALOG_REQUIRED:{profile.value}")
    prepare_o8_local_fixture_catalog(root)
    return load_o8_asset_catalog(root, profile=profile)


def _asset_family(item: SceneObject) -> O8AssetFamily:
    families = tuple(
        tag.removeprefix("asset-family:")
        for tag in item.tags
        if tag.startswith("asset-family:")
    )
    if len(families) != 1:
        raise ValueError(f"O8_ASSET_FAMILY_REQUIRED:{item.semantic_id}")
    try:
        return O8AssetFamily(families[0])
    except ValueError as error:
        raise ValueError(
            f"O8_ASSET_FAMILY_UNKNOWN:{item.semantic_id}:{families[0]}"
        ) from error


def _add_asset_instance(
    openusd_stage: Usd.Stage,
    item: SceneObject,
    asset: O8CatalogAsset,
    catalog_profile: O8CatalogProfile,
) -> UsdSidecarEntry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O8_ASSET_PROXY_BOX_REQUIRED:{item.semantic_id}")
    box = item.geometry
    prepared = asset.prepared
    actual_size = tuple(
        maximum - minimum
        for minimum, maximum in zip(
            prepared.bounds_min_m, prepared.bounds_max_m, strict=True
        )
    )
    proxy_size = (box.size_x_m, box.size_y_m, box.size_z_m)
    tolerance_m = 0.16
    if any(
        abs(actual - proxy) > tolerance_m
        for actual, proxy in zip(actual_size, proxy_size, strict=True)
    ):
        raise ValueError(f"O8_ASSET_PROXY_BOUNDS_MISMATCH:{item.semantic_id}")
    return _add_catalog_reference(
        openusd_stage,
        f"asset.{item.semantic_id}",
        item.interaction_role,
        asset,
        catalog_profile,
        translate=(
            box.center_x_m,
            box.center_y_m,
            box.center_z_m - box.size_z_m / 2.0 - prepared.bounds_min_m[2],
        ),
        source_semantic_id=item.semantic_id,
    )


def _add_catalog_reference(
    openusd_stage: Usd.Stage,
    identifier: str,
    role: InteractionRole,
    asset: O8CatalogAsset,
    catalog_profile: O8CatalogProfile,
    *,
    translate: tuple[float, float, float],
    source_semantic_id: str,
) -> UsdSidecarEntry:
    prepared = asset.prepared
    asset_height_m = prepared.bounds_max_m[2] - prepared.bounds_min_m[2]
    dynamic_spawn_clearance_m = (
        max(
            O8_DYNAMIC_SPAWN_CLEARANCE_MINIMUM_M,
            asset_height_m * O8_DYNAMIC_SPAWN_CLEARANCE_HEIGHT_RATIO,
        )
        if role is InteractionRole.DYNAMIC_RIGID
        else 0.0
    )
    path = f"/M8/s_{identifier.encode().hex()}"
    instance = UsdGeom.Xform.Define(openusd_stage, path)
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.AddTranslateOp().Set(
        (translate[0], translate[1], translate[2] + dynamic_spawn_clearance_m)
    )
    prim = instance.GetPrim()
    prim.SetCustomDataByKey("m8:runtime_glb_sha256", prepared.runtime_glb_sha256)
    prim.SetCustomDataByKey("m8:asset_id", prepared.asset_id)
    prim.SetCustomDataByKey("m8:usd_layer_sha256", prepared.usd_layer_sha256)
    prim.SetCustomDataByKey("m8:source_semantic_id", source_semantic_id)
    prim.SetCustomDataByKey("m8:license_id", prepared.license_id)
    prim.SetCustomDataByKey("m8:source_uri", prepared.source_uri)
    prim.SetCustomDataByKey("m8:asset_origin", asset.origin.value)
    prim.SetCustomDataByKey("m8:catalog_profile", catalog_profile.value)
    prim.SetCustomDataByKey("m8:dynamic_spawn_clearance_m", dynamic_spawn_clearance_m)
    geometry_name = "mesh" if len(prepared.components) == 1 else "mesh_000"
    return UsdSidecarEntry(
        semantic_id=identifier,
        prim_path=path,
        geometry_prim_path=f"{path}/{geometry_name}",
        geometry_digest=prepared.runtime_glb_sha256,
        interaction_role=role,
        geometry_form="mesh",
        collision_enabled=role is not InteractionRole.KINEMATIC_VISUAL,
        entity_name=identifier,
        entity_locator=f"genesis.entity:{identifier}",
    )


def _write_sidecar(
    openusd_stage: Usd.Stage,
    entries: list[UsdSidecarEntry],
    path: Path,
    inventory: ResolvedPrimInventory | None = None,
) -> UsdSidecar:
    inventory = (inventory or ResolvedPrimInventory()).extend_from_openusd_stage(
        openusd_stage
    )
    sidecar = UsdSidecar(
        export_revision=O8_ASSET_CATALOG_REVISION,
        inventory_digest=_entry_digest(entries),
        openusd_stage_inventory_digest=inventory.digest(),
        entries=tuple(sorted(entries, key=lambda entry: entry.semantic_id)),
    )
    path.write_text(sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_openusd_stage(
        Path(openusd_stage.GetRootLayer().realPath), sidecar, inventory
    )
    return sidecar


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
