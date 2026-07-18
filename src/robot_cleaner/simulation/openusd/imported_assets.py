"""O8 exact-runtime ordinary assets composed over the O7 residential stage."""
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
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.simulation.openusd.front_garden_access import (
    compose_grass_model_instances,
)
from robot_cleaner.simulation.openusd.grass_model import (
    GRASS_MODEL_TAG,
    PreparedGrassModel,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import (
    LOCAL_FIXTURE_PROFILES,
    O8AssetFamily,
    O8CatalogAsset,
    O8CatalogProfile,
    load_o8_asset_catalog,
    prepare_o8_local_fixture_catalog,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdSidecarEntry,
    UsdStageSidecar,
    export_geometry_stage,
    stage_inventory_digest,
    validate_fixture_stage,
)
from robot_cleaner.simulation.openusd.vegetation import export_o7_vegetation_stage

O8_ASSET_CATALOG_REVISION = "m8-o8-imported-assets-v2"
O8_ASSET_MANIFESTS = {
    family.value: f"{family.value}.catalog.json" for family in O8AssetFamily
}


def without_modeled_grass(
    specification: ResidentialSceneSpec,
) -> ResidentialSceneSpec:
    """Return the same scene specification with blade-model placements omitted."""
    return specification.model_copy(
        update={
            "objects": tuple(
                item
                for item in specification.objects
                if GRASS_MODEL_TAG not in item.tags
            )
        }
    )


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
        SceneObjectKind.VEHICLE,
        SceneObjectKind.BICYCLE,
        SceneObjectKind.BIN,
        SceneObjectKind.CLUTTER,
    }
)


def export_o8_imported_assets_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
    catalog_profile: O8CatalogProfile,
    grass_model: PreparedGrassModel | None = None,
    complete_property_context: bool = False,
) -> UsdStageSidecar:
    """Compose every selected O8 object from one generic hash-bound catalog path."""
    catalog_root = asset_root or output_dir / "catalog"
    catalog = _catalog(catalog_root, catalog_profile)
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / "o8-imported-assets.usda"
    if complete_property_context:
        base_objects = tuple(
            item for item in specification.objects if item.kind not in _O8_KINDS
        )
        base = export_geometry_stage(
            output_dir,
            stage_path.name,
            {item.semantic_id: item.geometry.shared_geometry for item in base_objects},
            {item.semantic_id: item.interaction_role for item in base_objects},
        )
    else:
        base = export_o7_vegetation_stage(specification, output_dir / "o7-context")
        stage_path.write_bytes(
            (output_dir / "o7-context" / "o7-vegetation.usda").read_bytes()
        )
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise RuntimeError("O8_IMPORTED_ASSETS_STAGE_OPEN_FAILED")
    entries = list(base.entries)
    selected = tuple(item for item in specification.objects if item.kind in _O8_KINDS)
    if not selected:
        raise ValueError("O8_IMPORTED_ASSETS_STAGE_MISSING_OBJECTS")
    for item in selected:
        entries.append(
            _add_asset_instance(
                stage, item, catalog[_asset_family(item)], catalog_profile
            )
        )
    stage.GetRootLayer().Save()
    sidecar_path = output_dir / "o8-imported-assets.sidecar.json"
    sidecar = _write_sidecar(
        stage, entries, output_dir / "o8-imported-assets.sidecar.json"
    )
    if grass_model is None:
        return sidecar
    grass_objects = tuple(
        item for item in specification.objects if GRASS_MODEL_TAG in item.tags
    )
    return compose_grass_model_instances(
        stage_path,
        sidecar_path,
        sidecar,
        grass_objects,
        grass_model,
    )


def export_o8_catalog_stage(
    output_dir: Path,
    *,
    asset_root: Path | None = None,
    catalog_profile: O8CatalogProfile,
) -> UsdStageSidecar:
    """Place every prepared family in a spaced isolated-review grid."""
    catalog_root = asset_root or output_dir / "catalog"
    catalog = _catalog(catalog_root, catalog_profile)
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / "o8-asset-catalog.usda"
    stage = Usd.Stage.CreateNew(str(stage_path))
    root = UsdGeom.Xform.Define(stage, "/M8")
    stage.SetDefaultPrim(root.GetPrim())
    entries: list[UsdSidecarEntry] = []
    for index, family in enumerate(O8AssetFamily):
        column, row = index % 4, index // 4
        role = (
            InteractionRole.DYNAMIC_RIGID
            if family in _LOOSE_DYNAMIC_FAMILIES
            else InteractionRole.STATIC_COLLIDABLE
        )
        entries.append(
            _add_catalog_reference(
                stage,
                f"catalog.{family.value}",
                role,
                catalog[family],
                catalog_profile,
                translate=(
                    -15.0 + column * 10.0,
                    -10.0 + row * 10.0,
                    -catalog[family].prepared.bounds_min_m[2],
                ),
                source_semantic_id=f"catalog.{family.value}",
            )
        )
    stage.GetRootLayer().Save()
    return _write_sidecar(stage, entries, output_dir / "o8-asset-catalog.sidecar.json")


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
    if all((root / relative).is_file() for relative in O8_ASSET_MANIFESTS.values()):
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
    stage: Usd.Stage,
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
        stage,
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
    stage: Usd.Stage,
    identifier: str,
    role: InteractionRole,
    asset: O8CatalogAsset,
    catalog_profile: O8CatalogProfile,
    *,
    translate: tuple[float, float, float],
    source_semantic_id: str,
) -> UsdSidecarEntry:
    prepared = asset.prepared
    path = f"/M8/s_{identifier.encode().hex()}"
    instance = UsdGeom.Xform.Define(stage, path)
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.AddTranslateOp().Set(translate)
    prim = instance.GetPrim()
    prim.SetCustomDataByKey("m8:runtime_glb_sha256", prepared.runtime_glb_sha256)
    prim.SetCustomDataByKey("m8:asset_id", prepared.asset_id)
    prim.SetCustomDataByKey("m8:usd_layer_sha256", prepared.usd_layer_sha256)
    prim.SetCustomDataByKey("m8:source_semantic_id", source_semantic_id)
    prim.SetCustomDataByKey("m8:license_id", prepared.license_id)
    prim.SetCustomDataByKey("m8:source_uri", prepared.source_uri)
    prim.SetCustomDataByKey("m8:asset_origin", asset.origin.value)
    prim.SetCustomDataByKey("m8:catalog_profile", catalog_profile.value)
    geometry_name = "mesh" if len(prepared.components) == 1 else "mesh_000"
    return UsdSidecarEntry(
        semantic_id=identifier,
        prim_path=path,
        geometry_prim_path=f"{path}/{geometry_name}",
        geometry_digest=prepared.runtime_glb_sha256,
        interaction_role=role,
        geometry_form="mesh",
        collision_enabled=role is not InteractionRole.KINEMATIC_VISUAL,
        genesis_entity_name=identifier,
        genesis_locator=f"genesis.entity:{identifier}",
    )


def _write_sidecar(
    stage: Usd.Stage, entries: list[UsdSidecarEntry], path: Path
) -> UsdStageSidecar:
    sidecar = UsdStageSidecar(
        export_revision=O8_ASSET_CATALOG_REVISION,
        inventory_digest=_entry_digest(entries),
        stage_inventory_digest=stage_inventory_digest(stage),
        entries=tuple(sorted(entries, key=lambda entry: entry.semantic_id)),
    )
    path.write_text(sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_stage(Path(stage.GetRootLayer().realPath), sidecar)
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
