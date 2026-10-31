"""OpenUSD presentation composition for renderer-neutral offline packages."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false

from __future__ import annotations

import os
from hashlib import sha256
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    stage_geometry_bounds,
    validate_fixture_stage,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    ArtifactIdentity,
    RenderLighting,
    RenderMaterial,
    RenderScenePackage,
    RenderTextureChannel,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
)
from robot_cleaner.simulation.scene.features.openings.models import PaneSoilingClass
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.infrastructure.artifact_contracts import (
    AssetClosure,
    UsdStageSidecar,
)
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

OPENUSD_PRESENTATION_REVISION = "openusd-offline-presentation-v1"
OPENUSD_PRESENTATION_MANIFEST_NAME = "render-scene-package.json"
OPENUSD_PRESENTATION_STAGE_NAME = "offline-presentation.usda"

_PARAMETER_COLOURS: dict[SurfaceMaterial | None, tuple[float, float, float]] = {
    None: (0.55, 0.40, 0.65),
    SurfaceMaterial.GLASS: (0.72, 0.86, 0.94),
    SurfaceMaterial.UPVC: (0.88, 0.89, 0.86),
    SurfaceMaterial.INTERIOR_PAINT: (0.72, 0.69, 0.63),
    SurfaceMaterial.TEXTILE: (0.72, 0.70, 0.65),
    SurfaceMaterial.CERAMIC: (0.75, 0.73, 0.69),
    SurfaceMaterial.WARM_LIGHT: (1.0, 0.58, 0.22),
    # Grimy brown-grey so an unclassified soiling deposit reads as dirt rather
    # than the mauve fallback. The severity-driven per-class variants below
    # override this for the film/spot proxies actually present in the scene.
    SurfaceMaterial.SOIL: (0.42, 0.36, 0.24),
}

# Presentation appearance for each pane-soiling proxy, kept in parity with the
# Genesis static review (opening_assemblies._o3_surface_colour and
# soiling_texture.FILM_OPACITY_BY_CLASS). A soiling film mesh legitimately spans
# the whole pane in the neutral scene (its removable grime lives in a texture,
# not the geometry, per decision 01 in docs/simulation/ADR.md), so the presentation layer must render it
# mostly translucent: opacity scales with severity so a light film reads as faint
# grime over visible glass instead of an opaque near-black occluder. Colour
# darkens with severity to match the review strata.
_SOIL_FILM_PRESENTATION: dict[
    PaneSoilingClass, tuple[tuple[float, float, float], float]
] = {
    PaneSoilingClass.LIGHT_FILM: ((0.55, 0.50, 0.36), 0.24),
    PaneSoilingClass.MODERATE_FILM: ((0.44, 0.36, 0.22), 0.42),
    PaneSoilingClass.HEAVY_FILM: ((0.31, 0.24, 0.13), 0.62),
    # Adhered spots are already region-sized geometry (not a whole-pane box), so
    # a dense but not fully opaque deposit is faithful without occluding glass.
    PaneSoilingClass.ADHERED_SPOT: ((0.20, 0.16, 0.09), 0.88),
}


def _soil_material_key(soiling_class: PaneSoilingClass) -> str:
    """Return the ``soil_*`` material id for one soiling class.

    All variants share the ``soil`` prefix so the material_id label pass groups
    every pane-soiling proxy under a single recognisable family while still
    distinguishing severity strata. The separator is ``_`` (not ``.``) because
    the id is authored as a USD prim-path segment, which forbids ``.``.
    """
    return f"{_material_key(SurfaceMaterial.SOIL)}_{soiling_class.value.lower()}"


def compose_offline_render_package(
    specification: ResidentialSceneSpec,
    *,
    source_stage_path: Path,
    source_sidecar_path: Path,
    texture_catalog: PreparedResidentialTextureCatalog,
    sky_environment_path: Path,
    output_dir: Path,
    asset_closure_path: Path | None = None,
    include_robot: bool = False,
) -> RenderScenePackage:
    """Reference canonical USD and add presentation-only terrain and materials."""
    source_stage_path = source_stage_path.resolve()
    source_sidecar_path = source_sidecar_path.resolve()
    sky_environment_path = sky_environment_path.resolve()
    source_sidecar = UsdStageSidecar.model_validate_json(
        source_sidecar_path.read_text(encoding="utf-8")
    )
    validate_fixture_stage(source_stage_path, source_sidecar)
    _verify_texture_catalog(texture_catalog)
    if not sky_environment_path.is_file():
        raise ValueError("RENDER_PACKAGE_SKY_ENVIRONMENT_MISSING")

    output_dir.mkdir(parents=True, exist_ok=True)
    stage_path = (output_dir / OPENUSD_PRESENTATION_STAGE_NAME).resolve()
    stage = Usd.Stage.CreateNew(str(stage_path))
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    root = UsdGeom.Xform.Define(stage, "/Render")
    stage.SetDefaultPrim(root.GetPrim())
    environment = UsdGeom.Xform.Define(stage, "/Render/Environment")
    # Reference the source stage by a path relative to this presentation stage so
    # the authored USD (and therefore the package digest) is location-independent.
    # Embedding an absolute path here made the digest vary with output_dir, which
    # defeated the content-addressed .blend prepare cache across scene runs.
    environment.GetPrim().GetReferences().AddReference(
        _relative_reference(source_stage_path, stage_path)
    )

    materials = _presentation_materials(texture_catalog)
    _author_materials(stage, materials)
    object_by_id = {item.semantic_id: item for item in specification.objects}
    soiling_class_by_visual_id = {
        visual_id: assignment.soiling_class
        for assignment in specification.pane_soiling
        for visual_id in assignment.visual_object_ids
    }
    semantic_prim_paths: dict[str, str] = {}
    semantic_materials: dict[str, str] = {}
    source_stage = Usd.Stage.Open(str(source_stage_path))
    if source_stage is None:
        raise ValueError("USD_STAGE_OPEN_FAILED")
    for entry in source_sidecar.entries:
        source_root = source_stage.GetPrimAtPath(entry.prim_path)
        target_root_path = _remap_source_path(entry.prim_path)
        target_root = stage.OverridePrim(target_root_path)
        target_root.SetCustomDataByKey("renderer:semantic_id", entry.semantic_id)
        semantic_prim_paths[entry.semantic_id] = target_root_path
        item = object_by_id.get(entry.semantic_id)
        if item is None or _retains_authored_material(source_root):
            continue
        soiling_class = soiling_class_by_visual_id.get(entry.semantic_id)
        material_key = (
            _soil_material_key(soiling_class)
            if soiling_class is not None
            else _material_key(item.material)
        )
        target_geometry = stage.OverridePrim(
            _remap_source_path(entry.geometry_prim_path)
        )
        target_geometry.SetCustomDataByKey("renderer:material_key", material_key)
        UsdShade.MaterialBindingAPI.Apply(target_geometry).Bind(
            UsdShade.Material.Get(stage, f"/Render/Materials/{material_key}")
        )
        semantic_materials[entry.semantic_id] = material_key

    terrain_bounds = _author_terrain(
        stage,
        specification.terrain,
        UsdShade.Material.Get(
            stage, f"/Render/Materials/{_material_key(SurfaceMaterial.GRASS)}"
        ),
    )
    semantic_prim_paths[specification.terrain.semantic_id] = "/Render/Terrain"
    semantic_materials[specification.terrain.semantic_id] = _material_key(
        SurfaceMaterial.GRASS
    )
    stage.GetRootLayer().Save()

    semantic_bounds = {
        **stage_geometry_bounds(source_stage_path, source_sidecar),
        specification.terrain.semantic_id: terrain_bounds,
    }
    source_artifacts = _source_artifacts(source_stage_path)
    asset_closure = _asset_closure_identity(asset_closure_path)
    lighting = RenderLighting(
        lighting_id="irish-overcast-review-v1",
        environment_map=_artifact_identity(
            "lighting.environment", sky_environment_path
        ),
        environment_strength=0.72,
        environment_rotation_deg=0.0,
        sun_rotation_deg=(28.0, -20.0, -35.0),
        sun_energy=2.2,
        sun_angle_deg=8.0,
        area_position_m=(0.0, -8.0, 18.0),
        area_energy=1250.0,
        area_size_m=12.0,
    )
    package_data = {
        "package_revision": OPENUSD_PRESENTATION_REVISION,
        "stage": _artifact_identity("presentation.stage", stage_path),
        "sidecar": _artifact_identity("source.sidecar", source_sidecar_path),
        "asset_closure": asset_closure,
        "source_artifacts": source_artifacts,
        "presentation_layers": (),
        "semantic_ids": tuple(sorted(semantic_prim_paths)),
        "semantic_prim_paths": dict(sorted(semantic_prim_paths.items())),
        "semantic_bounds_m": dict(sorted(semantic_bounds.items())),
        "materials": materials,
        "semantic_materials": dict(sorted(semantic_materials.items())),
        "render_profile": texture_catalog.renderer_profile.value,
        "lighting": lighting,
        "include_robot": include_robot,
        "claim_boundary": "OFFLINE_PRESENTATION_ONLY_NO_PHYSICS_OR_SENSOR_STATE",
    }
    draft = RenderScenePackage.model_construct(**package_data, package_digest="0" * 64)
    package = RenderScenePackage(**package_data, package_digest=draft.expected_digest)
    (output_dir / OPENUSD_PRESENTATION_MANIFEST_NAME).write_text(
        package.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return package


def _presentation_materials(
    catalog: PreparedResidentialTextureCatalog,
) -> tuple[RenderMaterial, ...]:
    prepared = {item.surface_material: item for item in catalog.textures}
    result: list[RenderMaterial] = []
    for material in SurfaceMaterial:
        texture_set = prepared.get(material)
        colour = _PARAMETER_COLOURS.get(material, _default_colour(material))
        result.append(
            RenderMaterial(
                material_id=_material_key(material),
                surface_material=material.value,
                base_colour=colour,
                opacity=1.0,
                roughness=0.08 if material is SurfaceMaterial.GLASS else 0.45,
                metallic=1.0 if material is SurfaceMaterial.METAL else 0.0,
                emission_strength=(
                    1.0 if material is SurfaceMaterial.WARM_LIGHT else 0.0
                ),
                visual_size_m=(
                    texture_set.visual_size_m if texture_set is not None else (1.0, 1.0)
                ),
                textures=(
                    {
                        RenderTextureChannel(channel.channel.value): _artifact_identity(
                            f"material.{_material_key(material)}."
                            f"{channel.channel.value}",
                            channel.path,
                        )
                        for channel in texture_set.channels
                    }
                    if texture_set is not None
                    else {}
                ),
            )
        )
    result.append(
        RenderMaterial(
            material_id=_material_key(None),
            surface_material="UNCLASSIFIED",
            base_colour=_PARAMETER_COLOURS[None],
            opacity=1.0,
            roughness=0.5,
            metallic=0.0,
            emission_strength=0.0,
            visual_size_m=(1.0, 1.0),
        )
    )
    for soiling_class, (colour, opacity) in _SOIL_FILM_PRESENTATION.items():
        result.append(
            RenderMaterial(
                material_id=_soil_material_key(soiling_class),
                surface_material=SurfaceMaterial.SOIL.value,
                base_colour=colour,
                opacity=opacity,
                roughness=0.62,
                metallic=0.0,
                emission_strength=0.0,
                visual_size_m=(1.0, 1.0),
            )
        )
    return tuple(sorted(result, key=lambda item: item.material_id))


def _author_materials(stage: Usd.Stage, materials: tuple[RenderMaterial, ...]) -> None:
    UsdGeom.Scope.Define(stage, "/Render/Materials")
    for material in materials:
        if material.textures:
            _author_pbr_material(
                stage,
                material.material_id,
                {
                    channel: artifact.path
                    for channel, artifact in material.textures.items()
                },
                material.visual_size_m,
                metallic=bool(material.metallic),
            )
            continue
        _author_parameter_material(
            stage,
            material.material_id,
            material.base_colour,
            opacity=material.opacity,
            roughness=material.roughness,
            emission=material.emission_strength > 0.0,
        )


def _author_pbr_material(
    stage: Usd.Stage,
    key: str,
    paths: dict[RenderTextureChannel, Path],
    visual_size_m: tuple[float, float],
    *,
    metallic: bool,
) -> None:
    material = UsdShade.Material.Define(stage, f"/Render/Materials/{key}")
    preview = UsdShade.Shader.Define(stage, f"/Render/Materials/{key}/preview")
    preview.CreateIdAttr("UsdPreviewSurface")
    preview.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(
        1.0 if metallic else 0.0
    )
    material.CreateSurfaceOutput().ConnectToSource(preview.ConnectableAPI(), "surface")
    reader = UsdShade.Shader.Define(stage, f"/Render/Materials/{key}/st_reader")
    reader.CreateIdAttr("UsdPrimvarReader_float2")
    reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    reader.CreateOutput("result", Sdf.ValueTypeNames.Float2)
    transform = UsdShade.Shader.Define(stage, f"/Render/Materials/{key}/st_scale")
    transform.CreateIdAttr("UsdTransform2d")
    transform.CreateInput("in", Sdf.ValueTypeNames.Float2).ConnectToSource(
        reader.ConnectableAPI(), "result"
    )
    transform.CreateInput("scale", Sdf.ValueTypeNames.Float2).Set(
        (1.0 / visual_size_m[0], 1.0 / visual_size_m[1])
    )
    transform.CreateOutput("result", Sdf.ValueTypeNames.Float2)
    for channel, input_name, output_name, colour_space in (
        (RenderTextureChannel.DIFFUSE, "diffuseColor", "rgb", "sRGB"),
        (RenderTextureChannel.ROUGHNESS, "roughness", "r", "raw"),
        (RenderTextureChannel.NORMAL, "normal", "rgb", "raw"),
    ):
        texture = UsdShade.Shader.Define(
            stage, f"/Render/Materials/{key}/{channel.value}"
        )
        texture.CreateIdAttr("UsdUVTexture")
        texture.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(str(paths[channel]))
        texture.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set(
            colour_space
        )
        texture.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(
            transform.ConnectableAPI(), "result"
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
    material = UsdShade.Material.Define(stage, f"/Render/Materials/{key}")
    shader = UsdShade.Shader.Define(stage, f"/Render/Materials/{key}/preview")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(colour)
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(roughness)
    shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
    if emission:
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(colour)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")


def _author_terrain(
    stage: Usd.Stage,
    terrain: HeightFieldTerrain,
    material: UsdShade.Material,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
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
    faces = [
        (
            x * columns + y,
            (x + 1) * columns + y,
            (x + 1) * columns + y + 1,
            x * columns + y + 1,
        )
        for x in range(rows - 1)
        for y in range(columns - 1)
    ]
    root = UsdGeom.Xform.Define(stage, "/Render/Terrain")
    root.GetPrim().SetCustomDataByKey("renderer:semantic_id", terrain.semantic_id)
    mesh = UsdGeom.Mesh.Define(stage, "/Render/Terrain/geometry")
    mesh.GetPointsAttr().Set(points)
    mesh.GetFaceVertexCountsAttr().Set([4] * len(faces))
    mesh.GetFaceVertexIndicesAttr().Set([index for face in faces for index in face])
    mesh.GetSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
    st = [(points[index][0], points[index][1]) for face in faces for index in face]
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying
    ).Set(st)
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
    minimum = tuple(min(point[index] for point in points) for index in range(3))
    maximum = tuple(max(point[index] for point in points) for index in range(3))
    mesh.GetExtentAttr().Set([Gf.Vec3f(*minimum), Gf.Vec3f(*maximum)])
    return minimum, maximum


def _source_artifacts(source_stage_path: Path) -> tuple[ArtifactIdentity, ...]:
    paths = {source_stage_path}
    layers, assets, _unresolved = UsdUtils.ComputeAllDependencies(
        str(source_stage_path)
    )
    paths.update(
        Path(layer.realPath).resolve()
        for layer in layers
        if layer.realPath and Path(layer.realPath).is_file()
    )
    paths.update(
        Path(str(asset)).resolve() for asset in assets if Path(str(asset)).is_file()
    )
    return tuple(
        _artifact_identity(f"source.{index:04d}", path)
        for index, path in enumerate(sorted(paths, key=lambda item: str(item)))
    )


def _asset_closure_identity(path: Path | None) -> ArtifactIdentity | None:
    if path is None:
        return None
    resolved = path.resolve()
    closure = AssetClosure.model_validate_json(resolved.read_text(encoding="utf-8"))
    for entry in closure.entries:
        member = Path(entry.resolved_location)
        if not member.is_file() or _sha256(member) != entry.sha256:
            raise ValueError(f"RENDER_PACKAGE_ASSET_MISMATCH:{entry.artifact_id}")
    return _artifact_identity("source.asset-closure", resolved)


def _verify_texture_catalog(catalog: PreparedResidentialTextureCatalog) -> None:
    for texture_set in catalog.textures:
        for channel in texture_set.channels:
            if not channel.path.is_file() or _sha256(channel.path) != channel.sha256:
                raise ValueError(
                    f"RENDER_PACKAGE_TEXTURE_MISMATCH:{texture_set.texture_set_id}:"
                    f"{channel.channel.value}"
                )


def _retains_authored_material(prim: Usd.Prim) -> bool:
    return any(
        prim.GetCustomDataByKey(key) is not None
        for key in ("m8:runtime_glb_sha256", "m8:usd_layer_sha256")
    )


def _artifact_identity(artifact_id: str, path: Path) -> ArtifactIdentity:
    resolved = path.resolve()
    if not resolved.is_file():
        raise ValueError(f"RENDER_PACKAGE_ARTIFACT_MISSING:{artifact_id}")
    return ArtifactIdentity(
        artifact_id=artifact_id, path=resolved, sha256=_sha256(resolved)
    )


def _relative_reference(target: Path, referrer_stage: Path) -> str:
    """Return a USD asset reference to target relative to the referrer stage."""
    relative = os.path.relpath(target.resolve(), referrer_stage.resolve().parent)
    posix = Path(relative).as_posix()
    return posix if posix.startswith((".", "/")) else f"./{posix}"


def _remap_source_path(path: str) -> str:
    if not path.startswith("/M8/"):
        raise ValueError("RENDER_PACKAGE_SOURCE_PATH_INVALID")
    return "/Render/Environment/" + path.removeprefix("/M8/")


def _material_key(material: SurfaceMaterial | None) -> str:
    return "unclassified" if material is None else material.value.lower()


def _default_colour(material: SurfaceMaterial) -> tuple[float, float, float]:
    digest = sha256(material.value.encode("utf-8")).digest()
    return tuple(0.25 + component / 510.0 for component in digest[:3])


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
