"""Renderer-only OpenUSD package for the Blender M8 benchmark."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Any

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential.textures import (
    PreparedResidentialTextureCatalog,
    TextureChannel,
    prepared_catalog_digest,
)
from robot_cleaner.simulation.evaluation.artifact_contracts import UsdStageSidecar
from robot_cleaner.simulation.openusd.stage import (
    stage_geometry_bounds,
    validate_fixture_stage,
)

BLENDER_RENDER_PACKAGE_REVISION = "m8-blender-render-package-v1"

_PARAMETER_COLOURS: dict[SurfaceMaterial | None, tuple[float, float, float]] = {
    None: (0.55, 0.40, 0.65),
    SurfaceMaterial.GLASS: (0.72, 0.86, 0.94),
    SurfaceMaterial.UPVC: (0.88, 0.89, 0.86),
    SurfaceMaterial.INTERIOR_PAINT: (0.72, 0.69, 0.63),
    SurfaceMaterial.TEXTILE: (0.72, 0.70, 0.65),
    SurfaceMaterial.CERAMIC: (0.75, 0.73, 0.69),
    SurfaceMaterial.WARM_LIGHT: (1.0, 0.58, 0.22),
}


def build_blender_render_package(
    specification: ResidentialSceneSpec,
    source_stage_path: Path,
    source_sidecar: UsdStageSidecar,
    texture_catalog: PreparedResidentialTextureCatalog,
    output_dir: Path,
) -> Path:
    """Reference canonical O1--O9 USD and add presentation-only terrain/materials."""
    validate_fixture_stage(source_stage_path, source_sidecar)
    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = output_dir / "m8-blender-render.usda"
    stage = Usd.Stage.CreateNew(str(stage_path))
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    root = UsdGeom.Xform.Define(stage, "/M8Render")
    stage.SetDefaultPrim(root.GetPrim())
    environment = UsdGeom.Xform.Define(stage, "/M8Render/Environment")
    environment.GetPrim().GetReferences().AddReference(str(source_stage_path.resolve()))

    material_records = _author_materials(stage, texture_catalog)
    object_by_id = {item.semantic_id: item for item in specification.objects}
    semantic_bindings: dict[str, str] = {}
    for entry in source_sidecar.entries:
        item = object_by_id.get(entry.semantic_id)
        if item is None:
            continue
        material_key = _material_key(item.material)
        target_path = _remap_source_path(entry.geometry_prim_path)
        target = stage.OverridePrim(target_path)
        target.SetCustomDataByKey("m8:semantic_id", entry.semantic_id)
        UsdShade.MaterialBindingAPI.Apply(target).Bind(
            UsdShade.Material.Get(stage, f"/M8Render/Materials/{material_key}")
        )
        semantic_bindings[entry.semantic_id] = material_key

    terrain_material = UsdShade.Material.Get(
        stage, f"/M8Render/Materials/{_material_key(SurfaceMaterial.GRASS)}"
    )
    terrain_bounds = _author_terrain(stage, specification, terrain_material)
    stage.GetRootLayer().Save()

    source_bounds = stage_geometry_bounds(source_stage_path, source_sidecar)
    source_stage_digest = _digest_file(source_stage_path)
    source_sidecar_path = source_stage_path.with_name(
        f"{source_stage_path.stem}.sidecar.json"
    )
    source_sidecar_digest = (
        _digest_file(source_sidecar_path)
        if source_sidecar_path.is_file()
        else _digest(source_sidecar.model_dump(mode="json"))
    )
    terrain_digest = _digest(specification.terrain.model_dump(mode="json"))
    asset_digests = _source_asset_digests(source_stage_path)
    manifest: dict[str, Any] = {
        "schema_revision": "m8-blender-render-package-v1",
        "package_revision": BLENDER_RENDER_PACKAGE_REVISION,
        "claim_boundary": "DEVELOPMENT_RENDER_BENCHMARK_ONLY",
        "scene": {
            "seed": specification.seed,
            "profile_id": specification.profile_id,
            "frontage_grade_deg": specification.terrain_profile.frontage_grade_deg,
            "generator_revision": specification.generator_revision,
            "frame_id": specification.frame_id,
        },
        "stage_path": str(stage_path.resolve()),
        "source_stage_path": str(source_stage_path.resolve()),
        "source_stage_sha256": source_stage_digest,
        "source_sidecar_sha256": source_sidecar_digest,
        "source_inventory_digest": source_sidecar.inventory_digest,
        "source_stage_inventory_digest": source_sidecar.stage_inventory_digest,
        "terrain_sha256": terrain_digest,
        "terrain_semantic_id": specification.terrain.semantic_id,
        "terrain_bounds_m": terrain_bounds,
        "terrain_material_mode": "prepared-grass-pbr-presentation",
        "material_catalog_sha256": prepared_catalog_digest(texture_catalog),
        "asset_sha256": asset_digests,
        "semantic_ids": sorted(
            (
                *[entry.semantic_id for entry in source_sidecar.entries],
                specification.terrain.semantic_id,
            )
        ),
        "semantic_bindings": semantic_bindings,
        "source_bounds_m": source_bounds,
        "materials": material_records,
    }
    manifest["package_digest"] = _digest(manifest)
    manifest_path = output_dir / "render-package.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _author_materials(
    stage: Usd.Stage, catalog: PreparedResidentialTextureCatalog
) -> dict[str, dict[str, object]]:
    UsdGeom.Scope.Define(stage, "/M8Render/Materials")
    records: dict[str, dict[str, object]] = {}
    for texture_set in catalog.textures:
        material = texture_set.surface_material
        key = _material_key(material)
        paths = {
            channel.channel.value: str(channel.path.resolve())
            for channel in texture_set.channels
        }
        _author_pbr_material(stage, key, paths, material is SurfaceMaterial.METAL)
        records[key] = {
            "surface_material": material.value,
            "mode": "prepared-pbr",
            "texture_set_id": texture_set.texture_set_id,
            "physical_size_m": texture_set.visual_size_m,
            "textures": paths,
            "texture_sha256": {
                channel.channel.value: channel.sha256
                for channel in texture_set.channels
            },
        }
    for material, colour in _PARAMETER_COLOURS.items():
        key = _material_key(material)
        _author_parameter_material(
            stage,
            key,
            colour,
            opacity=0.28 if material is SurfaceMaterial.GLASS else 1.0,
            roughness=0.08 if material is SurfaceMaterial.GLASS else 0.45,
            emission=material is SurfaceMaterial.WARM_LIGHT,
        )
        records[key] = {
            "surface_material": material.value if material is not None else None,
            "mode": "parameter",
            "base_colour": colour,
            "opacity": 0.28 if material is SurfaceMaterial.GLASS else 1.0,
        }
    return records


def _author_pbr_material(
    stage: Usd.Stage,
    key: str,
    paths: dict[str, str],
    metallic: bool,
) -> None:
    material = UsdShade.Material.Define(stage, f"/M8Render/Materials/{key}")
    preview = UsdShade.Shader.Define(stage, f"/M8Render/Materials/{key}/preview")
    preview.CreateIdAttr("UsdPreviewSurface")
    preview.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(
        1.0 if metallic else 0.0
    )
    material.CreateSurfaceOutput().ConnectToSource(preview.ConnectableAPI(), "surface")
    reader = UsdShade.Shader.Define(stage, f"/M8Render/Materials/{key}/st_reader")
    reader.CreateIdAttr("UsdPrimvarReader_float2")
    reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    reader.CreateOutput("result", Sdf.ValueTypeNames.Float2)
    for channel, input_name, output_name, colour_space in (
        (TextureChannel.DIFFUSE.value, "diffuseColor", "rgb", "sRGB"),
        (TextureChannel.ROUGHNESS.value, "roughness", "r", "raw"),
        (TextureChannel.NORMAL.value, "normal", "rgb", "raw"),
    ):
        texture = UsdShade.Shader.Define(stage, f"/M8Render/Materials/{key}/{channel}")
        texture.CreateIdAttr("UsdUVTexture")
        texture.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(paths[channel])
        texture.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set(
            colour_space
        )
        texture.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(
            reader.ConnectableAPI(), "result"
        )
        output_type = (
            Sdf.ValueTypeNames.Float3
            if output_name == "rgb"
            else Sdf.ValueTypeNames.Float
        )
        texture.CreateOutput(output_name, output_type)
        preview.CreateInput(
            input_name,
            Sdf.ValueTypeNames.Color3f if input_name == "diffuseColor" else output_type,
        ).ConnectToSource(texture.ConnectableAPI(), output_name)


def _author_parameter_material(
    stage: Usd.Stage,
    key: str,
    colour: tuple[float, float, float],
    *,
    opacity: float,
    roughness: float,
    emission: bool,
) -> None:
    material = UsdShade.Material.Define(stage, f"/M8Render/Materials/{key}")
    shader = UsdShade.Shader.Define(stage, f"/M8Render/Materials/{key}/preview")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(colour)
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
    if emission:
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(colour)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")


def _author_terrain(
    stage: Usd.Stage,
    specification: ResidentialSceneSpec,
    material: UsdShade.Material,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    terrain = specification.terrain
    rows = len(terrain.height_samples)
    columns = len(terrain.height_samples[0])
    points = [
        (
            terrain.origin_x_m + x * terrain.horizontal_scale_m,
            terrain.origin_y_m + y * terrain.horizontal_scale_m,
            terrain.height_samples[x][y] * terrain.vertical_scale_m,
        )
        for x in range(rows)
        for y in range(columns)
    ]
    indices: list[int] = []
    st: list[tuple[float, float]] = []
    for x in range(rows - 1):
        for y in range(columns - 1):
            face = (
                x * columns + y,
                (x + 1) * columns + y,
                (x + 1) * columns + y + 1,
                x * columns + y + 1,
            )
            indices.extend(face)
            st.extend(
                (points[index][0] / 4.0, points[index][1] / 4.0) for index in face
            )
    root = UsdGeom.Xform.Define(stage, "/M8Render/Terrain")
    root.GetPrim().SetCustomDataByKey("m8:semantic_id", terrain.semantic_id)
    mesh = UsdGeom.Mesh.Define(stage, "/M8Render/Terrain/geometry")
    mesh.GetPointsAttr().Set(points)
    mesh.GetFaceVertexCountsAttr().Set([4] * ((rows - 1) * (columns - 1)))
    mesh.GetFaceVertexIndicesAttr().Set(indices)
    mesh.GetSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying
    ).Set(st)
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
    minimum = tuple(min(point[index] for point in points) for index in range(3))
    maximum = tuple(max(point[index] for point in points) for index in range(3))
    mesh.GetExtentAttr().Set([Gf.Vec3f(*minimum), Gf.Vec3f(*maximum)])
    return minimum, maximum


def _source_asset_digests(stage_path: Path) -> dict[str, str]:
    stage = Usd.Stage.Open(str(stage_path))
    if stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    result: dict[str, str] = {}
    for prim in stage.Traverse():
        for key in ("m8:runtime_glb_sha256", "m8:usd_layer_sha256"):
            value = prim.GetCustomDataByKey(key)
            if isinstance(value, str):
                result[f"{prim.GetPath()}:{key}"] = value
    return dict(sorted(result.items()))


def _remap_source_path(path: str) -> str:
    if not path.startswith("/M8/"):
        raise ValueError("BLENDER_RENDER_PACKAGE_SOURCE_PATH_INVALID")
    return "/M8Render/Environment/" + path.removeprefix("/M8/")


def _material_key(material: SurfaceMaterial | None) -> str:
    return "unclassified" if material is None else material.value.lower()


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _digest_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
