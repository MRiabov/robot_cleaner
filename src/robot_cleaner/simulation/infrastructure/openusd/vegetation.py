"""O7 vegetation OpenUSD stage export over the complete O6 property context."""

from hashlib import sha256
from json import dumps
from pathlib import Path

import numpy as np
import trimesh
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.infrastructure.openusd.backyard_access import (
    export_o6_backyard_access_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_geometry_openusd_stage,
    openusd_stage_inventory_digest,
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.vegetation_assets import (
    FoliagePlacement,
    O7VegetationAssetFamily,
    O7VegetationCatalog,
    O7VegetationCatalogAsset,
    foliage_placements,
    load_o7_vegetation_catalog,
    source_origin_position,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecarEntry,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

_VEGETATION_KINDS = frozenset(
    {
        SceneObjectType.TREE_ROOT,
        SceneObjectType.TREE_TRUNK,
        SceneObjectType.TREE_BRANCH,
        SceneObjectType.TREE_CANOPY,
        SceneObjectType.HEDGE,
        SceneObjectType.SHRUB,
        SceneObjectType.PLANT,
        SceneObjectType.PLANTER,
    }
)
# O7 now uses project-owned repeatable geometry. Keep the public catalog
# listing empty so stacked exporters remain compatible without reintroducing
# the retired stylized vegetation pack.
O7_ASSET_MANIFESTS: dict[str, str] = {}
O7_IMPORTED_VEGETATION_REVISION = "m8-o7-imported-vegetation-v1"
_REQUIRED_IDS = frozenset(
    {
        "tree.front.root",
        "tree.front.trunk",
        "tree.front.canopy",
        "tree.rear.root",
        "tree.rear.trunk",
        "tree.rear.canopy",
        "vegetation.context.east.tree.trunk",
        "vegetation.context.east.tree.canopy",
    }
)


def export_o7_vegetation_openusd_stage(
    specification: ResidentialSceneSpec,
    output_dir: Path,
    *,
    asset_root: Path | None = None,
) -> UsdSidecar:
    """Export every vegetation member as its exact shared runtime geometry."""
    o6 = export_o6_backyard_access_openusd_stage(
        specification, output_dir / "o6-context"
    )
    by_id = {item.semantic_id: item for item in specification.objects}
    if missing := _REQUIRED_IDS - set(by_id):
        raise ValueError(
            "O7_VEGETATION_OPENUSD_STAGE_MISSING_GEOMETRY:" + ",".join(sorted(missing))
        )
    selected_ids = {entry.semantic_id for entry in o6.entries}
    selected_ids.update(
        item.semantic_id
        for item in specification.objects
        if item.scene_object_type in _VEGETATION_KINDS
    )
    imported_catalog = (
        load_o7_vegetation_catalog(asset_root) if asset_root is not None else None
    )
    sidecar = export_geometry_openusd_stage(
        output_dir,
        "o7-vegetation.usda",
        {
            semantic_id: _collision_geometry(by_id[semantic_id], imported_catalog)
            for semantic_id in sorted(selected_ids)
        },
        {
            semantic_id: by_id[semantic_id].interaction_role
            for semantic_id in sorted(selected_ids)
        },
    )
    if imported_catalog is None:
        return sidecar
    return _compose_imported_foliage(
        specification,
        output_dir / "o7-vegetation.usda",
        output_dir / "o7-vegetation.sidecar.json",
        sidecar,
        imported_catalog,
    )


def load_o7_runtime_meshes(asset_root: Path) -> dict[str, Path]:
    """Return verified prepared GLBs indexed by their sidecar geometry digest."""
    catalog = load_o7_vegetation_catalog(asset_root)
    return {
        asset.prepared.runtime_glb_sha256: asset.prepared.runtime_glb
        for asset in catalog.assets
    }


def load_o7_runtime_textures(asset_root: Path) -> dict[str, Path]:
    """Return verified base-colour/alpha textures by runtime GLB digest."""
    catalog = load_o7_vegetation_catalog(asset_root)
    return {
        asset.prepared.runtime_glb_sha256: (
            asset.prepared.base_colour_texture.texture_path
        )
        for asset in catalog.assets
    }


def o7_proxy_semantic_ids(specification: ResidentialSceneSpec) -> frozenset[str]:
    """Return bush/hedge IDs whose boxes are collision-only in imported reviews."""
    return frozenset(
        item.semantic_id
        for item in specification.objects
        if item.scene_object_type in {SceneObjectType.HEDGE, SceneObjectType.SHRUB}
    )


def o7_visual_semantic_ids(sidecar: UsdSidecar) -> frozenset[str]:
    """Return derived imported visual members, including wall-attached vines."""
    return frozenset(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.semantic_id.startswith("visual.")
    )


def o7_occluded_foliage_visual_ids(sidecar: UsdSidecar) -> frozenset[str]:
    """Return imported foliage shells hidden by opaque development cores."""
    return frozenset(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
        and entry.semantic_id.startswith("visual.")
        and ".foliage." in entry.semantic_id
    )


def _collision_geometry(
    item: SceneObject, imported_catalog: O7VegetationCatalog | None
) -> object:
    if imported_catalog is None or item.scene_object_type not in {
        SceneObjectType.HEDGE,
        SceneObjectType.SHRUB,
    }:
        return item.geometry.shared_geometry
    box = item.geometry
    return BoxGeometry(
        center_x_m=box.center_x_m,
        center_y_m=box.center_y_m,
        center_z_m=box.center_z_m,
        size_x_m=box.size_x_m,
        size_y_m=box.size_y_m,
        size_z_m=box.size_z_m,
        roll_deg=box.roll_deg,
        pitch_deg=box.pitch_deg,
        yaw_deg=box.yaw_deg,
    ).shared_geometry


def _compose_imported_foliage(
    specification: ResidentialSceneSpec,
    openusd_stage_path: Path,
    sidecar_path: Path,
    base_sidecar: UsdSidecar,
    catalog: O7VegetationCatalog,
) -> UsdSidecar:
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise RuntimeError("O7_IMPORTED_VEGETATION_OPENUSD_STAGE_OPEN_FAILED")
    entries = list(base_sidecar.entries)
    variants = {asset.variant_id: asset for asset in catalog.assets}
    for item in specification.objects:
        if item.scene_object_type not in {SceneObjectType.HEDGE, SceneObjectType.SHRUB}:
            continue
        family = (
            O7VegetationAssetFamily.HEDGE
            if item.scene_object_type is SceneObjectType.HEDGE
            else O7VegetationAssetFamily.BUSH
        )
        placements = foliage_placements(
            item.geometry,
            catalog.variants(family),
            hedge=item.scene_object_type is SceneObjectType.HEDGE,
            variation_seed=item.geometry.variation_seed,
        )
        core_size = _foliage_core_size(
            item.geometry,
            placements,
            hedge=item.scene_object_type is SceneObjectType.HEDGE,
        )
        entries.append(
            _add_visual_core(
                openusd_stage,
                f"visual.{item.semantic_id}.foliage-core",
                placements,
                core_size,
                source_semantic_id=item.semantic_id,
            )
        )
        for index, placement in enumerate(placements, start=1):
            entries.append(
                _add_visual_instance(
                    openusd_stage,
                    f"visual.{item.semantic_id}.foliage.{index}",
                    variants[placement.variant_id],
                    placement,
                    source_semantic_id=item.semantic_id,
                )
            )
    east_wall = next(
        (
            item
            for item in specification.objects
            if item.semantic_id == "job_site_edge.east.wall"
        ),
        None,
    )
    vine_variants = catalog.variants(O7VegetationAssetFamily.VINE)
    if east_wall is not None:
        wall = east_wall.geometry
        for index, y_offset_m in enumerate((-2.6, 2.4), start=1):
            target = BoxGeometry(
                center_x_m=wall.world_frame_bounds.maximum.x_m + 0.08,
                center_y_m=wall.center_y_m + y_offset_m,
                center_z_m=1.15,
                size_x_m=2.2,
                size_y_m=0.12,
                size_z_m=1.6,
                yaw_deg=90.0,
            )
            placement = foliage_placements(
                target,
                vine_variants,
                hedge=False,
                variation_seed=specification.seed + index * 19,
            )[0]
            entries.append(
                _add_visual_instance(
                    openusd_stage,
                    f"visual.job_site_edge.east.wall.vine.{index}",
                    variants[placement.variant_id],
                    placement,
                    source_semantic_id=east_wall.semantic_id,
                )
            )
    openusd_stage.GetRootLayer().Save()
    entries.sort(key=lambda entry: entry.semantic_id)
    result = UsdSidecar(
        export_revision=O7_IMPORTED_VEGETATION_REVISION,
        inventory_digest=_entry_digest(entries),
        openusd_stage_inventory_digest=openusd_stage_inventory_digest(openusd_stage),
        entries=tuple(entries),
    )
    sidecar_path.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    validate_fixture_openusd_stage(openusd_stage_path, result)
    return result


def _foliage_core_size(
    geometry: BoxGeometry,
    placements: tuple[FoliagePlacement, ...],
    *,
    hedge: bool,
) -> tuple[float, float, float]:
    """Size rounded overlapping cores beneath one imported foliage shell."""
    along_x = geometry.size_x_m >= geometry.size_y_m
    along_positions = {
        round(placement.center_m[0 if along_x else 1], 6) for placement in placements
    }
    columns = max(1, len(along_positions))
    length_m = geometry.size_x_m if along_x else geometry.size_y_m
    cross_m = geometry.size_y_m if along_x else geometry.size_x_m
    core_length_m = length_m / columns * (1.34 if hedge else 1.06)
    core_cross_m = cross_m * 0.72
    core_height_m = geometry.size_z_m * 0.84
    return (
        (core_length_m, core_cross_m, core_height_m)
        if along_x
        else (core_cross_m, core_length_m, core_height_m)
    )


def _add_visual_core(
    openusd_stage: Usd.Stage,
    semantic_id: str,
    placements: tuple[FoliagePlacement, ...],
    size_m: tuple[float, float, float],
    *,
    source_semantic_id: str,
) -> UsdSidecarEntry:
    """Add one low-cost, lobed foliage mass that closes foliage gaps."""
    along_x = size_m[0] >= size_m[1]
    long_axis = 0 if along_x else 1
    cross_axis = 1 if along_x else 0
    lobe_offsets = (-0.30, -0.20, -0.10, 0.0, 0.11, 0.21, 0.30)
    clusters: list[trimesh.Trimesh] = []
    for placement in placements:
        lobes: list[trimesh.Trimesh] = []
        for index, along_offset in enumerate(lobe_offsets):
            lobe = trimesh.creation.icosphere(subdivisions=1, radius=0.5)
            lobe_scale = np.asarray(size_m, dtype=np.float64)
            lobe_scale[long_axis] *= 0.43 + 0.04 * (index % 3)
            lobe_scale[cross_axis] *= 0.76 + 0.08 * ((index + 1) % 3)
            lobe_scale[2] *= 0.58 + 0.06 * ((index + 2) % 3)
            lobe.apply_scale(lobe_scale)
            offset = np.zeros(3, dtype=np.float64)
            offset[long_axis] = along_offset * size_m[long_axis]
            offset[cross_axis] = (0.07 if index % 2 else -0.07) * size_m[cross_axis]
            offset[2] = (-0.08 + 0.04 * (index % 4)) * size_m[2]
            lobe.apply_translation(offset)
            lobes.append(lobe)
        cluster = trimesh.util.concatenate(lobes)
        transform = trimesh.transformations.rotation_matrix(
            np.deg2rad(placement.yaw_deg), (0.0, 0.0, 1.0)
        )
        transform[:3, 3] = placement.center_m
        cluster.apply_transform(transform)
        clusters.append(cluster)
    cluster = trimesh.util.concatenate(clusters)
    vertices = np.asarray(cluster.vertices, dtype=np.float64)
    faces = np.asarray(cluster.faces, dtype=np.int64)
    root_path = f"/M8/s_{semantic_id.encode().hex()}"
    root = UsdGeom.Xform.Define(openusd_stage, root_path)
    mesh = UsdGeom.Mesh.Define(openusd_stage, f"{root_path}/mesh")
    mesh.CreatePointsAttr([tuple(point) for point in vertices])
    mesh.CreateFaceVertexCountsAttr([3] * len(faces))
    mesh.CreateFaceVertexIndicesAttr(faces.reshape(-1).tolist())
    mesh.CreateSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
    prim = root.GetPrim()
    prim.SetCustomDataByKey("m8:source_semantic_id", source_semantic_id)
    prim.SetCustomDataByKey("m8:collision_representation", "none")
    digest = sha256(vertices.tobytes() + faces.tobytes()).hexdigest()
    return UsdSidecarEntry(
        semantic_id=semantic_id,
        prim_path=root_path,
        geometry_prim_path=f"{root_path}/mesh",
        geometry_digest=digest,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry_form="mesh",
        collision_enabled=False,
        entity_name=semantic_id,
        entity_locator=f"backend.entity:{semantic_id}",
    )


def _add_visual_instance(
    openusd_stage: Usd.Stage,
    semantic_id: str,
    asset: O7VegetationCatalogAsset,
    placement: FoliagePlacement,
    *,
    source_semantic_id: str,
) -> UsdSidecarEntry:
    prepared = asset.prepared
    root_path = f"/M8/s_{semantic_id.encode().hex()}"
    instance = UsdGeom.Xform.Define(openusd_stage, root_path)
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.AddTranslateOp().Set(source_origin_position(placement, prepared))
    instance.AddRotateXYZOp().Set((0.0, 0.0, placement.yaw_deg))
    instance.AddScaleOp().Set(placement.scale)
    root = instance.GetPrim()
    root.SetCustomDataByKey("m8:runtime_glb_sha256", prepared.runtime_glb_sha256)
    root.SetCustomDataByKey("m8:usd_layer_sha256", prepared.usd_layer_sha256)
    root.SetCustomDataByKey("m8:asset_id", prepared.asset_id)
    root.SetCustomDataByKey("m8:license_id", prepared.license_id)
    root.SetCustomDataByKey("m8:source_uri", prepared.source_uri)
    root.SetCustomDataByKey("m8:source_semantic_id", source_semantic_id)
    root.SetCustomDataByKey("m8:collision_representation", "none")
    geometry_name = "mesh" if len(prepared.components) == 1 else "mesh_000"
    return UsdSidecarEntry(
        semantic_id=semantic_id,
        prim_path=root_path,
        geometry_prim_path=f"{root_path}/{geometry_name}",
        geometry_digest=prepared.runtime_glb_sha256,
        interaction_role=InteractionRole.KINEMATIC_VISUAL,
        geometry_form="mesh",
        collision_enabled=False,
        entity_name=semantic_id,
        entity_locator=f"backend.entity:{semantic_id}",
    )


def _entry_digest(entries: list[UsdSidecarEntry]) -> str:
    return sha256(
        dumps(
            [entry.model_dump(mode="json") for entry in entries],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def export_o7_tree_openusd_stage(
    specification: ResidentialSceneSpec, output_dir: Path
) -> UsdSidecar:
    """Export the exact front-tree members without job site occluders for canonical review."""
    by_id = {item.semantic_id: item for item in specification.objects}
    selected_ids = tuple(
        sorted(
            semantic_id
            for semantic_id in by_id
            if semantic_id.startswith("tree.front.")
        )
    )
    if not {"tree.front.root", "tree.front.trunk", "tree.front.canopy"} <= set(
        selected_ids
    ):
        raise ValueError("O7_TREE_MESH_OPENUSD_STAGE_INCOMPLETE")
    return export_geometry_openusd_stage(
        output_dir,
        "o7-tree-mesh.usda",
        {
            semantic_id: by_id[semantic_id].geometry.shared_geometry
            for semantic_id in selected_ids
        },
        {
            semantic_id: by_id[semantic_id].interaction_role
            for semantic_id in selected_ids
        },
    )
