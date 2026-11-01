"""Repeatable offline GLB preparation and derived OpenUSD asset layers for M8."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from pathlib import Path
from typing import Literal

import fast_simplification
import numpy as np
import pymeshlab
import trimesh
from PIL import Image
from pxr import Sdf, Usd, UsdGeom, UsdShade
from pydantic import BaseModel, ConfigDict, Field
from scipy.spatial import cKDTree

from robot_cleaner.simulation.infrastructure.rendering.runtime_profile import (
    RuntimeRenderProfile,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    AssetClosure,
    AssetClosureEntry,
    write_asset_closure,
)
from robot_cleaner.simulation.scene.models import InteractionRole

ASSET_PREPARATION_REVISION = "m8-runtime-asset-preparation-v3"
ASSET_CATALOG_REVISION = "m8-runtime-asset-catalog-v1"
_ALLOWED_LICENSES = frozenset({"CC0-1.0", "PROJECT-OWNED"})


class CollisionRepresentation(StrEnum):
    RUNTIME_MESH = "runtime_mesh"
    BOUNDED_PROXY = "bounded_proxy"
    NONE = "none"


class MaterialCatalogEntry(BaseModel):
    """Low-resolution material facts; texture files remain separately hash-bound assets."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    material_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    family: str = Field(
        pattern=r"^(elevation|roof|glass|hard-ground|soft-ground|neutral)$"
    )
    base_colour: tuple[float, float, float]
    texture_max_px: int = Field(ge=1, le=1024)


class RuntimeProfileManifest(BaseModel):
    """Repeatable P4 render profile contract shared by subsequent scene batches."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    profile: RuntimeRenderProfile
    resolution: tuple[int, int]
    texture_max_px: int = Field(ge=1, le=1024)
    diagnostics: tuple[str, ...]
    materials: tuple[MaterialCatalogEntry, ...]


class RuntimeAssetRequest(BaseModel):
    """A local glTF/GLB source and its explicit runtime policy; source data stays under data/."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    source_glb: Path
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license_id: str
    source_uri: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    target_triangles: int = Field(ge=1)
    texture_max_px: int = Field(ge=1, le=1024)
    units: str = "m"
    up_axis: str = "Z"
    origin_m: tuple[float, float, float] = (0.0, 0.0, 0.0)


class PreparedTexture(BaseModel):
    """A repeatable sRGB base-colour texture used by the runtime mesh and USD."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    preparation_revision: str
    texture_path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    width_px: int = Field(ge=1, le=1024)
    height_px: int = Field(ge=1, le=1024)
    colour_space: str = "sRGB"


class PreparedRuntimeComponent(BaseModel):
    """One source mesh/material slot preserved in the prepared runtime GLB."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    component_id: str = Field(pattern=r"^component-[0-9]{3}$")
    base_colour_texture: PreparedTexture
    source_triangle_count: int = Field(ge=1)
    triangle_count: int = Field(ge=1)
    vertex_count: int = Field(ge=3)


class PreparedRuntimeAsset(BaseModel):
    """Hash-bound artifact reference locations and geometry facts consumed by generated OpenUSD stages."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset_id: str
    preparation_revision: str
    catalog_revision: str
    source_sha256: str
    source_uri: str
    source_revision: str
    license_id: str
    units: str
    up_axis: str
    origin_m: tuple[float, float, float]
    runtime_glb: Path
    runtime_glb_sha256: str
    usd_layer: Path
    usd_layer_sha256: str
    base_colour_texture: PreparedTexture
    source_triangle_count: int = Field(ge=1)
    target_triangles: int = Field(ge=1)
    triangle_count: int = Field(ge=1)
    vertex_count: int = Field(ge=3)
    material_slots: int = Field(ge=1)
    has_uv: bool
    bounds_min_m: tuple[float, float, float]
    bounds_max_m: tuple[float, float, float]
    components: tuple[PreparedRuntimeComponent, ...] = ()


class BoundedCollisionProxy(BaseModel):
    """A separately reviewable bounded proxy, allowed only with an explicit catalog choice."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    proxy_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    shape: Literal["box"]
    offset_m: tuple[float, float, float]
    size_m: tuple[float, float, float]
    geometry_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def model_post_init(self, __context: object) -> None:
        if any(dimension <= 0.0 for dimension in self.size_m):
            raise ValueError("ASSET_PROXY_NONPOSITIVE_DIMENSION")


class RuntimeAssetCatalogEntry(BaseModel):
    """One prepared mesh plus its explicit interaction/collision decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset: PreparedRuntimeAsset
    material: MaterialCatalogEntry
    profile: RuntimeRenderProfile
    asset_variant: str = Field(default="default", pattern=r"^[a-z][a-z0-9_.-]*$")
    lod_id: str = Field(default="lod0", pattern=r"^lod[0-9]+$")
    interaction_role: InteractionRole
    collision_representation: CollisionRepresentation
    collision_proxy: BoundedCollisionProxy | None = None

    def model_post_init(self, __context: object) -> None:
        if (
            self.interaction_role is InteractionRole.KINEMATIC_VISUAL
            and self.collision_representation is not CollisionRepresentation.NONE
        ):
            raise ValueError("ASSET_VISUAL_ONLY_COLLISION_FORBIDDEN")
        if (
            self.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            and self.collision_representation is CollisionRepresentation.NONE
        ):
            raise ValueError("ASSET_COLLIDABLE_REQUIRES_MESH_OR_PROXY")
        if (
            self.collision_representation is CollisionRepresentation.BOUNDED_PROXY
            and self.collision_proxy is None
        ):
            raise ValueError("ASSET_BOUNDED_PROXY_DEFINITION_MISSING")
        if (
            self.collision_representation is not CollisionRepresentation.BOUNDED_PROXY
            and self.collision_proxy is not None
        ):
            raise ValueError("ASSET_UNSELECTED_PROXY_FORBIDDEN")


def write_runtime_asset_closure(
    prepared: PreparedRuntimeAsset, output_path: Path
) -> AssetClosure:
    """Close the exact USD, runtime mesh, and texture files delivered by P4."""
    textures = tuple(
        component.base_colour_texture for component in prepared.components
    ) or (prepared.base_colour_texture,)
    members = (
        (
            f"{prepared.asset_id}.runtime-glb",
            f"runtime:{prepared.runtime_glb.name}",
            prepared.runtime_glb,
            prepared.runtime_glb_sha256,
        ),
        (
            f"{prepared.asset_id}.usd-layer",
            f"usd:{prepared.usd_layer.name}",
            prepared.usd_layer,
            prepared.usd_layer_sha256,
        ),
        *(
            (
                f"{prepared.asset_id}.texture-{index:03d}.base-colour",
                f"usd-texture:{texture.texture_path.name}",
                texture.texture_path,
                texture.sha256,
            )
            for index, texture in enumerate(textures)
        ),
    )
    entries = tuple(
        AssetClosureEntry(
            artifact_reference_id=artifact_reference_id,
            authored_reference=authored_reference,
            resolved_location=str(path),
            sha256=digest,
        )
        for artifact_reference_id, authored_reference, path, digest in members
    )
    return write_asset_closure(output_path, entries)


def runtime_profile_manifest(profile: RuntimeRenderProfile) -> RuntimeProfileManifest:
    """Return one stable low-resolution material/profile manifest without external assets."""
    texture_max_px, resolution = {
        RuntimeRenderProfile.DEVELOPMENT: (128, (640, 480)),
        RuntimeRenderProfile.CI_FAST: (512, (640, 480)),
        RuntimeRenderProfile.REVIEW: (1024, (1280, 960)),
        RuntimeRenderProfile.PERCEPTION_EVAL: (512, (1024, 768)),
    }[profile]
    materials = (
        MaterialCatalogEntry(
            material_id="elevation.render",
            family="elevation",
            base_colour=(0.68, 0.61, 0.52),
            texture_max_px=texture_max_px,
        ),
        MaterialCatalogEntry(
            material_id="roof.slate",
            family="roof",
            base_colour=(0.17, 0.20, 0.24),
            texture_max_px=texture_max_px,
        ),
        MaterialCatalogEntry(
            material_id="glass.clear",
            family="glass",
            base_colour=(0.42, 0.62, 0.72),
            texture_max_px=texture_max_px,
        ),
        MaterialCatalogEntry(
            material_id="ground.paving",
            family="hard-ground",
            base_colour=(0.40, 0.40, 0.37),
            texture_max_px=texture_max_px,
        ),
        MaterialCatalogEntry(
            material_id="ground.grass",
            family="soft-ground",
            base_colour=(0.23, 0.40, 0.18),
            texture_max_px=texture_max_px,
        ),
        MaterialCatalogEntry(
            material_id="neutral.diagnostic",
            family="neutral",
            base_colour=(0.52, 0.56, 0.62),
            texture_max_px=texture_max_px,
        ),
    )
    return RuntimeProfileManifest(
        profile=profile,
        resolution=resolution,
        texture_max_px=texture_max_px,
        diagnostics=("normal", "semantic-id", "collision", "edge"),
        materials=materials,
    )


def prepare_runtime_asset(
    request: RuntimeAssetRequest, output_dir: Path
) -> PreparedRuntimeAsset:
    """Turn a local glTF/GLB source into a prepared mesh, enforce a ceiling, and derive—not author—a USD layer."""
    if request.license_id not in _ALLOWED_LICENSES:
        raise ValueError("ASSET_UNKNOWN_LICENSE")
    if request.units != "m" or request.up_axis not in {"Y", "Z"}:
        raise ValueError("ASSET_UNSUPPORTED_UNITS_OR_ORIENTATION")
    if not request.source_glb.is_file():
        raise ValueError("ASSET_SOURCE_MISSING")
    source_hash = _file_hash(request.source_glb)
    if source_hash != request.source_sha256:
        raise ValueError("ASSET_SOURCE_HASH_MISMATCH")
    source_components = _load_source_components(request.source_glb)
    output_dir.mkdir(parents=True, exist_ok=True)
    target_counts = _allocate_component_triangle_budgets(
        source_components, request.target_triangles
    )
    runtime_scene = trimesh.Scene()
    prepared_components: list[PreparedRuntimeComponent] = []
    for component_id, mesh, source_texture, target_count in zip(
        (f"component-{index:03d}" for index in range(len(source_components))),
        source_components,
        _source_component_textures(source_components),
        target_counts,
        strict=True,
    ):
        prepared_texture = _prepare_base_colour_texture(
            source_texture,
            request.texture_max_px,
            output_dir,
            f"{request.asset_id}.{component_id}",
        )
        prepared_image = Image.open(prepared_texture.texture_path).copy()
        runtime_mesh = _decimate_component_mesh(mesh, target_count, prepared_image)
        runtime_scene.add_geometry(
            runtime_mesh, geom_name=component_id, node_name=component_id
        )
        prepared_components.append(
            PreparedRuntimeComponent(
                component_id=component_id,
                base_colour_texture=prepared_texture,
                source_triangle_count=len(mesh.faces),
                triangle_count=len(runtime_mesh.faces),
                vertex_count=len(runtime_mesh.vertices),
            )
        )
    if (
        sum(component.triangle_count for component in prepared_components)
        > request.target_triangles
    ):
        raise ValueError("ASSET_TRIANGLE_BUDGET_EXCEEDED")
    runtime_glb = output_dir / f"{request.asset_id}.runtime.glb"
    runtime_scene.export(runtime_glb, file_type="glb")
    reloaded_components = _load_source_components(runtime_glb)
    if len(reloaded_components) != len(prepared_components):
        raise ValueError("ASSET_RUNTIME_COMPONENT_COUNT_MISMATCH")
    usd_layer = output_dir / f"{request.asset_id}.runtime.usda"
    job_site_components = tuple(
        _copy_mesh_z_up_for_job_site(mesh, request.up_axis)
        for mesh in reloaded_components
    )
    _write_usd_component_layers(
        job_site_components,
        usd_layer,
        texture_file_names=tuple(
            component.base_colour_texture.texture_path.name
            for component in prepared_components
        ),
        runtime_glb_sha256=_file_hash(runtime_glb),
    )
    # The portable runtime GLB deliberately preserves its source glTF convention:
    # Genesis' mesh importer applies that convention when materializing the mesh.
    # USD geometry and all compiled-scene spatial facts are always Z-up.
    bounds = _combined_bounds(job_site_components)
    prepared = PreparedRuntimeAsset(
        asset_id=request.asset_id,
        preparation_revision=ASSET_PREPARATION_REVISION,
        catalog_revision=ASSET_CATALOG_REVISION,
        source_sha256=source_hash,
        source_uri=request.source_uri,
        source_revision=request.source_revision,
        license_id=request.license_id,
        units=request.units,
        up_axis=request.up_axis,
        origin_m=request.origin_m,
        runtime_glb=runtime_glb,
        runtime_glb_sha256=_file_hash(runtime_glb),
        usd_layer=usd_layer,
        usd_layer_sha256=_file_hash(usd_layer),
        base_colour_texture=prepared_components[0].base_colour_texture,
        source_triangle_count=sum(
            component.source_triangle_count for component in prepared_components
        ),
        target_triangles=request.target_triangles,
        triangle_count=sum(
            component.triangle_count for component in prepared_components
        ),
        vertex_count=sum(component.vertex_count for component in prepared_components),
        material_slots=len(prepared_components),
        has_uv=True,
        bounds_min_m=(float(bounds[0][0]), float(bounds[0][1]), float(bounds[0][2])),
        bounds_max_m=(float(bounds[1][0]), float(bounds[1][1]), float(bounds[1][2])),
        components=tuple(prepared_components),
    )
    (output_dir / f"{request.asset_id}.runtime.manifest.json").write_text(
        prepared.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return prepared


def compose_asset_reference(
    prepared: PreparedRuntimeAsset,
    openusd_stage_path: Path,
    semantic_id: str,
    *,
    asset_variant: str = "default",
    lod_id: str = "lod0",
) -> Path:
    """Compose a selected asset LOD by reference; never copy or remodel its mesh."""
    if not prepared.usd_layer.is_file():
        raise ValueError("ASSET_DERIVED_LAYER_MISSING")
    if not semantic_id or "/" in semantic_id:
        raise ValueError("ASSET_INVALID_SEMANTIC_ID")
    if not asset_variant or "/" in asset_variant:
        raise ValueError("ASSET_INVALID_VARIANT")
    if not lod_id.startswith("lod") or not lod_id[3:].isdigit():
        raise ValueError("ASSET_INVALID_LOD")
    openusd_stage_path.parent.mkdir(parents=True, exist_ok=True)
    openusd_stage = Usd.Stage.CreateNew(str(openusd_stage_path))
    root = UsdGeom.Xform.Define(openusd_stage, "/M8")
    openusd_stage.SetDefaultPrim(root.GetPrim())
    instance = UsdGeom.Xform.Define(openusd_stage, f"/M8/{semantic_id}")
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.GetPrim().SetCustomDataByKey(
        "m8:runtime_glb_sha256", prepared.runtime_glb_sha256
    )
    instance.GetPrim().SetCustomDataByKey(
        "m8:usd_layer_sha256", prepared.usd_layer_sha256
    )
    instance.GetPrim().SetCustomDataByKey("m8:asset_variant", asset_variant)
    instance.GetPrim().SetCustomDataByKey("m8:lod_id", lod_id)
    openusd_stage.GetRootLayer().Save()
    return openusd_stage_path


def compose_catalog_asset_reference(
    entry: RuntimeAssetCatalogEntry, openusd_stage_path: Path, semantic_id: str
) -> Path:
    """Compose one explicit catalog selection and retain its material/role facts."""
    openusd_stage_path = compose_asset_reference(
        entry.asset,
        openusd_stage_path,
        semantic_id,
        asset_variant=entry.asset_variant,
        lod_id=entry.lod_id,
    )
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise RuntimeError("ASSET_COMPOSED_OPENUSD_STAGE_OPEN_FAILED")
    instance = openusd_stage.GetPrimAtPath(f"/M8/{semantic_id}")
    instance.SetCustomDataByKey("m8:material_id", entry.material.material_id)
    instance.SetCustomDataByKey("m8:render_profile", entry.profile.value)
    instance.SetCustomDataByKey("m8:interaction_role", entry.interaction_role.value)
    instance.SetCustomDataByKey(
        "m8:collision_representation", entry.collision_representation.value
    )
    if entry.collision_proxy is not None:
        instance.SetCustomDataByKey(
            "m8:collision_proxy_sha256", entry.collision_proxy.geometry_sha256
        )
    openusd_stage.GetRootLayer().Save()
    return openusd_stage_path


def validate_composed_runtime_asset_reference(
    prepared: PreparedRuntimeAsset, openusd_stage_path: Path
) -> None:
    """Reject a composed OpenUSD stage that does not resolve to the prepared mesh facts.

    This remains on the OpenUSD side of the delivery seam. Genesis receives
    only a successful validation result and the already hash-bound runtime GLB.
    """
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_OPENUSD_STAGE_OPEN_FAILED")
    instance = openusd_stage.GetPrimAtPath("/M8/fixture")
    if not instance.IsValid():
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_INSTANCE_MISSING")
    if (
        instance.GetCustomDataByKey("m8:runtime_glb_sha256")
        != prepared.runtime_glb_sha256
    ):
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_GLB_HASH_MISMATCH")
    if instance.GetCustomDataByKey("m8:usd_layer_sha256") != prepared.usd_layer_sha256:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_USD_HASH_MISMATCH")
    references = instance.GetMetadata("references")
    if str(prepared.usd_layer) not in str(references):
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_LAYER_MISMATCH")
    meshes = tuple(
        UsdGeom.Mesh(prim) for prim in Usd.PrimRange(instance) if prim.IsA(UsdGeom.Mesh)
    )
    if not meshes:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_MESH_MISSING")
    point_count = 0
    face_count = 0
    for mesh in meshes:
        points = mesh.GetPointsAttr().Get()
        face_counts = mesh.GetFaceVertexCountsAttr().Get()
        if points is None or face_counts is None:
            raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_MESH_MISSING")
        point_count += len(points)
        face_count += len(face_counts)
    if point_count != prepared.vertex_count or face_count != prepared.triangle_count:
        raise RuntimeError("GENESIS_RUNTIME_ASSET_REFERENCE_GEOMETRY_MISMATCH")


def write_tiny_project_owned_runtime_fixture(output_path: Path) -> str:
    """Write P4's repeatable, license-safe textured source fixture under ``data/``."""
    mesh = trimesh.creation.box(extents=(1.0, 0.72, 0.56))
    mesh = mesh.subdivide().subdivide()
    # Keep the subdivided box topologically connected for quadric decimation.
    # Splitting every triangle here makes a 12-triangle LOD collapse into a
    # disconnected shard cloud, which is not an admissible runtime mesh.
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    uv = np.column_stack(
        (
            vertices[:, 0] + 0.5,
            vertices[:, 1] / 0.72 + 0.5,
        )
    )
    texture = Image.new("RGB", (4, 4))
    texture.putdata(
        tuple(
            (166, 78, 38) if (x + y) % 2 == 0 else (48, 118, 178)
            for y in range(4)
            for x in range(4)
        )
    )
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, image=texture)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(output_path, file_type="glb")
    return _file_hash(output_path)


def _write_usd_component_layers(
    meshes: tuple[trimesh.Trimesh, ...],
    output_path: Path,
    *,
    texture_file_names: tuple[str, ...],
    runtime_glb_sha256: str,
) -> None:
    """Translate every authored material component into one referenced USD layer."""
    if len(meshes) != len(texture_file_names) or not meshes:
        raise ValueError("ASSET_USD_COMPONENT_MATERIAL_MISMATCH")
    openusd_stage = Usd.Stage.CreateNew(str(output_path))
    root = UsdGeom.Xform.Define(openusd_stage, "/Asset")
    openusd_stage.SetDefaultPrim(root.GetPrim())
    root.GetPrim().SetCustomDataByKey("m8:runtime_glb_sha256", runtime_glb_sha256)
    for index, (mesh, texture_file_name) in enumerate(
        zip(meshes, texture_file_names, strict=True)
    ):
        component_id = "mesh" if len(meshes) == 1 else f"mesh_{index:03d}"
        _write_usd_mesh_component(openusd_stage, component_id, mesh, texture_file_name)
    openusd_stage.GetRootLayer().Save()


def _write_usd_mesh_component(
    openusd_stage: Usd.Stage,
    component_id: str,
    mesh: trimesh.Trimesh,
    texture_file_name: str,
) -> None:
    """Write one already-decimated mesh/material component without remodelling it."""
    target = UsdGeom.Mesh.Define(openusd_stage, f"/Asset/{component_id}")
    target.GetPointsAttr().Set(
        [tuple(float(value) for value in point) for point in mesh.vertices]
    )
    target.GetFaceVertexCountsAttr().Set([3] * len(mesh.faces))
    target.GetFaceVertexIndicesAttr().Set(
        [int(index) for face in mesh.faces for index in face]
    )
    uv = getattr(mesh.visual, "uv")
    UsdGeom.PrimvarsAPI(target).CreatePrimvar(
        "st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex
    ).Set([tuple(float(value) for value in point) for point in uv])
    material_id = "default" if component_id == "mesh" else component_id
    material = UsdShade.Material.Define(
        openusd_stage, f"/Asset/Materials/{material_id}"
    )
    texture = UsdShade.Shader.Define(
        openusd_stage, f"/Asset/Materials/{material_id}/base_colour"
    )
    texture.CreateIdAttr("UsdUVTexture")
    texture.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(
        Sdf.AssetPath(texture_file_name)
    )
    texture.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
    reader = UsdShade.Shader.Define(openusd_stage, "/Asset/Materials/default/st_reader")
    reader.CreateIdAttr("UsdPrimvarReader_float2")
    reader.CreateInput("varname", Sdf.ValueTypeNames.Token).Set("st")
    texture.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(
        reader.ConnectableAPI(), "result"
    )
    texture.CreateOutput("rgb", Sdf.ValueTypeNames.Float3)
    shader = UsdShade.Shader.Define(openusd_stage, "/Asset/Materials/default/preview")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).ConnectToSource(
        texture.ConnectableAPI(), "rgb"
    )
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    UsdShade.MaterialBindingAPI(target).Bind(material)


def _copy_mesh_z_up_for_job_site(
    mesh: trimesh.Trimesh, up_axis: str
) -> trimesh.Trimesh:
    """Return a Z-up copy for compiled OpenUSD job site geometry without changing the GLB."""
    job_site_mesh = mesh.copy()
    if up_axis == "Y":
        job_site_mesh.apply_transform(
            trimesh.transformations.rotation_matrix(np.pi / 2.0, (1.0, 0.0, 0.0))
        )
    return job_site_mesh


def _load_source_components(path: Path) -> tuple[trimesh.Trimesh, ...]:
    """Load one or more authored geometry/material components with source transforms applied."""
    loaded = trimesh.load(path, force=None, process=False)
    if isinstance(loaded, trimesh.Trimesh):
        components = (loaded,)
    elif isinstance(loaded, trimesh.Scene):
        components = tuple(
            mesh
            for mesh in loaded.dump(concatenate=False)
            if isinstance(mesh, trimesh.Trimesh)
        )
    else:
        raise ValueError("ASSET_SOURCE_NOT_MESH")
    if not components or any(
        len(mesh.faces) == 0
        or len(mesh.vertices) < 3
        or not np.isfinite(mesh.vertices).all()
        for mesh in components
    ):
        raise ValueError("ASSET_EMPTY_GEOMETRY")
    for mesh in components:
        uv = getattr(mesh.visual, "uv", None)
        if uv is None or len(uv) != len(mesh.vertices):
            raise ValueError("ASSET_MISSING_UV")
    textures = _source_component_textures(components)
    if len(textures) != len(components):
        raise ValueError("ASSET_MISSING_BASE_COLOUR_TEXTURE")
    return components


def _source_component_textures(
    components: tuple[trimesh.Trimesh, ...],
) -> tuple[Image.Image, ...]:
    """Return the base-colour image for every authored material slot."""
    textures: list[Image.Image] = []
    for mesh in components:
        material = getattr(mesh.visual, "material", None)
        if material is None:
            raise ValueError("ASSET_MISSING_MATERIAL")
        texture = getattr(material, "image", None) or getattr(
            material, "baseColorTexture", None
        )
        if not isinstance(texture, Image.Image):
            raise ValueError("ASSET_MISSING_BASE_COLOUR_TEXTURE")
        textures.append(texture)
    return tuple(textures)


def _allocate_component_triangle_budgets(
    components: tuple[trimesh.Trimesh, ...], target_triangles: int
) -> tuple[int, ...]:
    """Allocate a repeatable, non-empty aggregate triangle budget by source area."""
    if target_triangles < len(components):
        raise ValueError("ASSET_TRIANGLE_BUDGET_BELOW_COMPONENT_COUNT")
    source_counts = np.asarray([len(mesh.faces) for mesh in components], dtype=np.int64)
    minimum = np.minimum(source_counts, 8)
    minimum_total = int(minimum.sum())
    if target_triangles < minimum_total:
        raise ValueError("ASSET_TRIANGLE_BUDGET_BELOW_COMPONENT_MINIMUM")
    remaining = target_triangles - minimum_total
    reducible = source_counts - minimum
    weights = reducible / max(int(reducible.sum()), 1)
    allocated = minimum + np.floor(weights * remaining).astype(np.int64)
    remainder = target_triangles - int(allocated.sum())
    for index in np.argsort(-source_counts, kind="stable")[:remainder]:
        allocated[index] += 1
    return tuple(int(count) for count in allocated)


def _decimate_component_mesh(
    source: trimesh.Trimesh, target_triangles: int, texture: Image.Image
) -> trimesh.Trimesh:
    """Decimate a disconnected authored component without collapsing it into another material."""
    source_uv = getattr(source.visual, "uv", None)
    if source_uv is None:
        raise ValueError("ASSET_MISSING_UV")
    source_uv_array = np.asarray(source_uv, dtype=np.float64)
    if len(source.faces) <= target_triangles:
        runtime = source.copy()
        runtime.visual = _runtime_texture_visuals(source_uv_array, texture)
        return runtime
    # Fast Quadric Mesh Simplification ships a portable prebuilt QEM binding
    # for every supported CI platform.  The prior MeshLab binding exposed
    # incompatible filter registries across local and CI wheels, so it could
    # not reliably prepare a runtime asset. UVs are transferred below from the
    # exact authored source mesh onto this decimated geometry.
    geometry_source = source.copy()
    # glTF texture and normal seams commonly duplicate vertices at identical
    # positions. Those duplicates are meaningful for shading but look like
    # open geometry to QEM, preventing a clean low-poly result. Weld only the
    # geometry copy; UVs are transferred from the untouched authored mesh.
    geometry_source.merge_vertices(merge_tex=True, merge_norm=True)
    source_vertices = np.asarray(geometry_source.vertices, dtype=np.float64)
    source_faces = np.asarray(geometry_source.faces, dtype=np.int32)
    vertices = np.empty((0, 3), dtype=np.float64)
    faces = np.empty((0, 3), dtype=np.int64)
    for aggression in (0.0, 1.0, 2.0, 3.0, 5.0, 7.0):
        simplified = fast_simplification.simplify(
            source_vertices,
            source_faces,
            target_count=target_triangles,
            agg=aggression,
        )
        candidate_vertices = np.asarray(simplified[0], dtype=np.float64)
        candidate_faces = np.asarray(simplified[1], dtype=np.int64)
        if len(candidate_faces) <= target_triangles and not (
            _decimation_distortion_exceeds_limit(
                source, candidate_vertices, candidate_faces
            )
        ):
            vertices, faces = candidate_vertices, candidate_faces
            break
    if (
        not len(faces)
        or len(faces) > target_triangles
        or _decimation_distortion_exceeds_limit(source, vertices, faces)
    ):
        # Seam-heavy or open-grid sources may stop well above small prop
        # budgets. The pinned Genesis MeshLab binding is the exact fallback.
        mesh_set = pymeshlab.MeshSet()
        mesh_set.add_mesh(
            pymeshlab.Mesh(
                vertex_matrix=source_vertices,
                face_matrix=source_faces,
            )
        )
        mesh_set.meshing_decimation_quadric_edge_collapse(
            targetfacenum=target_triangles,
            preserveboundary=False,
            preservenormal=True,
            preservetopology=False,
            optimalplacement=True,
            autoclean=True,
        )
        mesh = mesh_set.current_mesh()
        vertices = np.asarray(mesh.vertex_matrix(), dtype=np.float64)
        faces = np.asarray(mesh.face_matrix(), dtype=np.int64)
    if not len(faces) or len(faces) > target_triangles:
        raise ValueError("ASSET_TRIANGLE_BUDGET_EXCEEDED")
    if _decimation_distortion_exceeds_limit(source, vertices, faces):
        raise ValueError("ASSET_DECIMATION_FIDELITY_INVALID")
    runtime = trimesh.Trimesh(
        vertices=vertices,
        faces=faces,
        process=False,
    )
    runtime.visual = _runtime_texture_visuals(
        _project_vertex_uv(source, source_uv_array, runtime.vertices), texture
    )
    return runtime


def _runtime_texture_visuals(
    uv: np.ndarray, texture: Image.Image
) -> trimesh.visual.TextureVisuals:
    """Preserve cutout foliage as a masked, two-sided runtime material."""
    alpha_range = (
        texture.getchannel("A").getextrema() if "A" in texture.getbands() else None
    )
    if alpha_range is not None and alpha_range[0] < 255:
        material = trimesh.visual.material.PBRMaterial(
            name="base_colour_cutout",
            baseColorTexture=texture,
            metallicFactor=0.0,
            roughnessFactor=1.0,
            alphaMode="MASK",
            alphaCutoff=0.5,
            doubleSided=True,
        )
        return trimesh.visual.TextureVisuals(uv=uv, material=material)
    return trimesh.visual.TextureVisuals(uv=uv, image=texture)


def _project_vertex_uv(
    source: trimesh.Trimesh, source_uv: np.ndarray, targets: np.ndarray
) -> np.ndarray:
    """Project runtime vertices onto authored triangles and interpolate their UVs."""
    closest, _, triangle_ids = trimesh.proximity.closest_point(source, targets)
    source_faces = np.asarray(source.faces, dtype=np.int64)
    source_triangles = np.asarray(source.triangles, dtype=np.float64)[triangle_ids]
    barycentric = trimesh.triangles.points_to_barycentric(source_triangles, closest)
    triangle_uv = source_uv[source_faces[triangle_ids]]
    projected = np.einsum("ij,ijk->ik", barycentric, triangle_uv)
    if np.isfinite(projected).all():
        return projected
    return _nearest_vertex_uv(
        np.asarray(source.vertices, dtype=np.float64), source_uv, targets
    )


def _decimation_distortion_exceeds_limit(
    source: trimesh.Trimesh, vertices: np.ndarray, faces: np.ndarray
) -> bool:
    """Reject bridging or dropped regions using symmetric distance between faces."""
    candidate = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    diagonal = float(np.linalg.norm(np.ptp(source.vertices, axis=0)))
    if diagonal <= 0.0 or not len(candidate.faces):
        return True
    _, candidate_to_source, _ = trimesh.proximity.closest_point(
        source, candidate.triangles_center
    )
    _, source_to_candidate, _ = trimesh.proximity.closest_point(
        candidate, source.triangles_center
    )
    distances = np.concatenate((candidate_to_source, source_to_candidate))
    return bool(
        np.percentile(distances, 95) > diagonal * 0.025
        or np.percentile(distances, 99) > diagonal * 0.05
    )


def _combined_bounds(meshes: tuple[trimesh.Trimesh, ...]) -> np.ndarray:
    """Return the aggregate job site bounds for all authored runtime components."""
    return np.array(
        (
            np.min(np.vstack(tuple(mesh.bounds[0] for mesh in meshes)), axis=0),
            np.max(np.vstack(tuple(mesh.bounds[1] for mesh in meshes)), axis=0),
        )
    )


def _prepare_base_colour_texture(
    source_texture: Image.Image,
    maximum_size_px: int,
    output_dir: Path,
    asset_id: str,
) -> PreparedTexture:
    """Normalise a texture deterministically for both GLB and USD consumers."""
    texture = source_texture.convert("RGBA")
    width, height = texture.size
    scale = min(1.0, maximum_size_px / max(width, height))
    if scale < 1.0:
        texture = texture.resize(
            (round(width * scale), round(height * scale)), Image.Resampling.LANCZOS
        )
    texture_path = output_dir / f"{asset_id}.base-colour.png"
    texture.save(texture_path, format="PNG", optimize=False)
    prepared_width, prepared_height = texture.size
    return PreparedTexture(
        preparation_revision=ASSET_PREPARATION_REVISION,
        texture_path=texture_path,
        sha256=_file_hash(texture_path),
        width_px=prepared_width,
        height_px=prepared_height,
    )


def _nearest_vertex_uv(
    source_vertices: np.ndarray, source_uv: np.ndarray, target_vertices: np.ndarray
) -> np.ndarray:
    """Transfer UVs after decimation with a bounded-memory repeatable KD query."""
    _, nearest = cKDTree(source_vertices).query(target_vertices, workers=1)
    return source_uv[np.asarray(nearest, dtype=np.intp)]


def _file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
