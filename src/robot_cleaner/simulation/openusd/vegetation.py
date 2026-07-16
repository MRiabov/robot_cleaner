"""O7 vegetation mesh composition over the O6 residential stage."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from pxr import Usd, UsdGeom

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
)
from robot_cleaner.simulation.openusd.assets import PreparedRuntimeAsset
from robot_cleaner.simulation.openusd.backyard_access import (
    export_o6_backyard_access_stage,
)
from robot_cleaner.simulation.openusd.stage import (
    UsdSidecarEntry,
    UsdStageSidecar,
    stage_inventory_digest,
    validate_fixture_stage,
)

O7_ASSET_CATALOG_REVISION = "m8-o7-vegetation-assets-v1"
O7_ASSET_MANIFESTS = {
    "mature-tree": "data/m8-runtime-assets/kenney/tree-oak/kenney.tree-oak.prepared.json",
    "young-tree": "data/m8-runtime-assets/kenney/tree-small/kenney.tree-small.prepared.json",
    "flower": "data/m8-runtime-assets/kenney/flower-purple-a/kenney.flower-purple-a.prepared.json",
}
_VEGETATION_KINDS = frozenset(
    {
        SceneObjectKind.TREE_TRUNK,
        SceneObjectKind.TREE_CANOPY,
        SceneObjectKind.HEDGE,
        SceneObjectKind.SHRUB,
        SceneObjectKind.PLANTER,
    }
)


def export_o7_vegetation_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
) -> UsdStageSidecar:
    """Compose hash-bound vegetation meshes instead of exporting vegetation boxes.

    Older neutral scene objects retain their task-region and protected-property
    truth, while this exporter replaces their visible box geometry with the
    catalogued mesh instances.  The imported asset is referenced, never copied
    or regenerated, and remains independently hash-bound in its prepared
    manifest.
    """
    assets = load_o7_vegetation_assets(asset_root)
    o6 = export_o6_backyard_access_stage(specification, output_dir / "o6-context")
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / "o7-vegetation.usda"
    source_stage = output_dir / "o6-context" / "o6-backyard-access.usda"
    stage_path.write_bytes(source_stage.read_bytes())
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise RuntimeError("O7_VEGETATION_STAGE_OPEN_FAILED")

    entries = list(o6.entries)
    vegetation = tuple(
        item for item in specification.objects if item.kind in _VEGETATION_KINDS
    )
    if not vegetation:
        raise ValueError("O7_VEGETATION_STAGE_MISSING_VEGETATION")
    tree_roots = _tree_roots(vegetation)
    for item in vegetation:
        if item.kind is SceneObjectKind.TREE_CANOPY:
            continue
        if item.kind is SceneObjectKind.TREE_TRUNK and item.semantic_id in tree_roots:
            entries.append(
                _add_asset_instance(
                    stage,
                    item,
                    assets["mature-tree"],
                    suffix="mature-tree",
                    scale=_tree_scale(item),
                )
            )
        elif item.kind is SceneObjectKind.HEDGE:
            entries.extend(_add_hedge_instances(stage, item, assets["young-tree"]))
        elif item.kind is SceneObjectKind.SHRUB:
            entries.append(
                _add_asset_instance(
                    stage,
                    item,
                    assets["young-tree"],
                    suffix="shrub",
                    scale=_fit_scale(item, assets["young-tree"]),
                )
            )
        elif item.kind is SceneObjectKind.PLANTER:
            entries.append(
                _add_asset_instance(
                    stage,
                    item,
                    assets["flower"],
                    suffix="flower",
                    scale=(2.0, 2.0, 2.0),
                )
            )
    stage.GetRootLayer().Save()
    sidecar = UsdStageSidecar(
        export_revision=O7_ASSET_CATALOG_REVISION,
        inventory_digest=_digest_entries(entries),
        stage_inventory_digest=stage_inventory_digest(stage),
        entries=tuple(sorted(entries, key=lambda entry: entry.semantic_id)),
    )
    (output_dir / "o7-vegetation.sidecar.json").write_text(
        sidecar.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    validate_fixture_stage(stage_path, sidecar)
    return sidecar


def load_o7_vegetation_assets(
    asset_root: Path | None,
) -> dict[str, PreparedRuntimeAsset]:
    root = asset_root or Path(__file__).resolve().parents[4]
    assets: dict[str, PreparedRuntimeAsset] = {}
    for name, relative_manifest in O7_ASSET_MANIFESTS.items():
        manifest = root / relative_manifest
        if not manifest.is_file():
            raise ValueError(
                f"O7_VEGETATION_ASSET_MANIFEST_MISSING:{relative_manifest}"
            )
        asset = PreparedRuntimeAsset.model_validate_json(
            manifest.read_text(encoding="utf-8")
        )
        if not asset.usd_layer.is_file() or not asset.runtime_glb.is_file():
            raise ValueError(
                f"O7_VEGETATION_ASSET_DERIVED_FILE_MISSING:{asset.asset_id}"
            )
        assets[name] = asset
    return assets


def _tree_roots(vegetation: tuple[SceneObject, ...]) -> frozenset[str]:
    canopy_ids = {item.semantic_id.removesuffix(".canopy") for item in vegetation}
    return frozenset(
        item.semantic_id
        for item in vegetation
        if item.kind is SceneObjectKind.TREE_TRUNK
        and item.semantic_id.removesuffix(".trunk") in canopy_ids
    )


def _add_hedge_instances(
    stage: Usd.Stage, item: SceneObject, asset: PreparedRuntimeAsset
) -> tuple[UsdSidecarEntry, ...]:
    box = item.geometry
    count = max(2, round(max(box.size_x_m, box.size_y_m) / 0.6))
    along_x = box.size_x_m >= box.size_y_m
    entries: list[UsdSidecarEntry] = []
    for index in range(count):
        fraction = (index + 0.5) / count - 0.5
        x = box.center_x_m + (fraction * box.size_x_m if along_x else 0.0)
        y = box.center_y_m + (0.0 if along_x else fraction * box.size_y_m)
        entries.append(
            _add_asset_instance(
                stage,
                item,
                asset,
                suffix=f"hedge-{index + 1}",
                scale=(1.25, 1.25, max(0.55, box.size_z_m / 1.11)),
                position=(x, y, box.center_z_m - box.size_z_m / 2.0),
            )
        )
    return tuple(entries)


def _add_asset_instance(
    stage: Usd.Stage,
    item: SceneObject,
    asset: PreparedRuntimeAsset,
    *,
    suffix: str,
    scale: tuple[float, float, float],
    position: tuple[float, float, float] | None = None,
) -> UsdSidecarEntry:
    box = item.geometry
    identifier = f"vegetation.asset.{item.semantic_id}.{suffix}"
    path = f"/M8/{_escape(identifier)}"
    instance = UsdGeom.Xform.Define(stage, path)
    instance.GetPrim().GetReferences().AddReference(str(asset.usd_layer), "/Asset")
    x, y, z = position or (
        box.center_x_m,
        box.center_y_m,
        box.center_z_m - box.size_z_m / 2.0,
    )
    instance.AddTranslateOp().Set((x, y, z))
    instance.AddScaleOp().Set(scale)
    instance.GetPrim().SetCustomDataByKey(
        "m8:runtime_glb_sha256", asset.runtime_glb_sha256
    )
    instance.GetPrim().SetCustomDataByKey("m8:asset_id", asset.asset_id)
    instance.GetPrim().SetCustomDataByKey("m8:usd_layer_sha256", asset.usd_layer_sha256)
    instance.GetPrim().SetCustomDataByKey("m8:source_semantic_id", item.semantic_id)
    instance.GetPrim().SetCustomDataByKey(
        "m8:asset_catalog_revision", O7_ASSET_CATALOG_REVISION
    )
    return UsdSidecarEntry(
        semantic_id=identifier,
        prim_path=path,
        geometry_prim_path=f"{path}/mesh",
        geometry_digest=asset.runtime_glb_sha256,
        interaction_role=item.interaction_role,
        geometry_form="mesh",
        collision_enabled=item.interaction_role is not InteractionRole.KINEMATIC_VISUAL,
        genesis_entity_name=identifier,
        genesis_locator=f"genesis.entity:{identifier}",
    )


def _tree_scale(item: SceneObject) -> tuple[float, float, float]:
    box = item.geometry
    return (6.0, 6.0, max(4.0, box.size_z_m / 1.11 * 1.4))


def _fit_scale(
    item: SceneObject, asset: PreparedRuntimeAsset
) -> tuple[float, float, float]:
    box = item.geometry
    width = asset.bounds_max_m[0] - asset.bounds_min_m[0]
    depth = asset.bounds_max_m[1] - asset.bounds_min_m[1]
    height = asset.bounds_max_m[2] - asset.bounds_min_m[2]
    return (box.size_x_m / width, box.size_y_m / depth, box.size_z_m / height)


def _escape(identifier: str) -> str:
    return "s_" + identifier.encode("utf-8").hex()


def _digest_entries(entries: list[UsdSidecarEntry]) -> str:
    from json import dumps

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
