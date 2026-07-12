"""Deterministic offline GLB preparation and derived OpenUSD asset layers for M8."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from enum import StrEnum

import numpy as np
import trimesh
from pydantic import BaseModel, ConfigDict, Field
from pxr import Sdf, Usd, UsdGeom, UsdShade

from robot_cleaner.domain.procedural_environment import InteractionRole


ASSET_PREPARATION_REVISION = "m8-runtime-asset-preparation-v1"
_ALLOWED_LICENSES = frozenset({"CC0-1.0", "PROJECT-OWNED"})


class RuntimeRenderProfile(StrEnum):
    """The fixed asset profiles later site compilers extend instead of replacing."""

    CI_FAST = "ci_fast"
    REVIEW = "review"
    PERCEPTION_EVAL = "perception_eval"


class CollisionRepresentation(StrEnum):
    RUNTIME_MESH = "runtime_mesh"
    BOUNDED_PROXY = "bounded_proxy"
    NONE = "none"


class MaterialCatalogEntry(BaseModel):
    """Low-resolution material facts; texture files remain separately hash-bound assets."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    material_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    family: str = Field(
        pattern=r"^(facade|roof|glass|hard-ground|soft-ground|neutral)$"
    )
    base_colour: tuple[float, float, float]
    texture_max_px: int = Field(ge=1, le=1024)


class RuntimeProfileManifest(BaseModel):
    """Deterministic P4 render profile contract shared by subsequent scene batches."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    profile: RuntimeRenderProfile
    resolution: tuple[int, int]
    texture_max_px: int = Field(ge=1, le=1024)
    diagnostics: tuple[str, ...]
    materials: tuple[MaterialCatalogEntry, ...]


class RuntimeAssetRequest(BaseModel):
    """A local source asset and its explicit runtime policy; source data stays under data/."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]*$")
    source_glb: Path
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    license_id: str
    target_triangles: int = Field(ge=1)
    units: str = "m"
    up_axis: str = "Z"


class PreparedRuntimeAsset(BaseModel):
    """Hash-bound artifact locations and geometry facts consumed by generated stages."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset_id: str
    preparation_revision: str
    source_sha256: str
    runtime_glb: Path
    runtime_glb_sha256: str
    usd_layer: Path
    usd_layer_sha256: str
    triangle_count: int = Field(ge=1)
    vertex_count: int = Field(ge=3)
    material_slots: int = Field(ge=1)
    has_uv: bool
    bounds_min_m: tuple[float, float, float]
    bounds_max_m: tuple[float, float, float]


class RuntimeAssetCatalogEntry(BaseModel):
    """One prepared mesh plus its explicit interaction/collision decision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    asset: PreparedRuntimeAsset
    material: MaterialCatalogEntry
    profile: RuntimeRenderProfile
    interaction_role: InteractionRole
    collision_representation: CollisionRepresentation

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


def runtime_profile_manifest(profile: RuntimeRenderProfile) -> RuntimeProfileManifest:
    """Return one stable low-resolution material/profile manifest without external assets."""
    texture_max_px, resolution = {
        RuntimeRenderProfile.CI_FAST: (512, (640, 480)),
        RuntimeRenderProfile.REVIEW: (1024, (1280, 960)),
        RuntimeRenderProfile.PERCEPTION_EVAL: (512, (1024, 768)),
    }[profile]
    materials = (
        MaterialCatalogEntry(
            material_id="facade.render",
            family="facade",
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
    """Normalize a local GLB, enforce a triangle ceiling, and derive—not author—a USD mesh layer."""
    if request.license_id not in _ALLOWED_LICENSES:
        raise ValueError("ASSET_UNKNOWN_LICENSE")
    if request.units != "m" or request.up_axis != "Z":
        raise ValueError("ASSET_UNSUPPORTED_UNITS_OR_ORIENTATION")
    if not request.source_glb.is_file():
        raise ValueError("ASSET_SOURCE_MISSING")
    source_hash = _file_hash(request.source_glb)
    if source_hash != request.source_sha256:
        raise ValueError("ASSET_SOURCE_HASH_MISMATCH")
    mesh = trimesh.load(request.source_glb, force="mesh", process=False)
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError("ASSET_SOURCE_NOT_SINGLE_MESH")
    if len(mesh.faces) == 0 or len(mesh.vertices) < 3:
        raise ValueError("ASSET_EMPTY_GEOMETRY")
    if not np.isfinite(mesh.vertices).all():
        raise ValueError("ASSET_NONFINITE_VERTICES")
    uv = getattr(mesh.visual, "uv", None)
    if uv is None or len(uv) != len(mesh.vertices):
        raise ValueError("ASSET_MISSING_UV")
    if getattr(mesh.visual, "material", None) is None:
        raise ValueError("ASSET_MISSING_MATERIAL")
    if len(mesh.faces) > request.target_triangles:
        mesh = mesh.simplify_quadric_decimation(face_count=request.target_triangles)
    if len(mesh.faces) > request.target_triangles:
        raise ValueError("ASSET_TRIANGLE_BUDGET_EXCEEDED")
    output_dir.mkdir(parents=True, exist_ok=True)
    runtime_glb = output_dir / f"{request.asset_id}.runtime.glb"
    mesh.export(runtime_glb, file_type="glb")
    reloaded = trimesh.load(runtime_glb, force="mesh", process=False)
    if not isinstance(reloaded, trimesh.Trimesh):
        raise ValueError("ASSET_RUNTIME_NOT_SINGLE_MESH")
    runtime_uv = getattr(reloaded.visual, "uv", None)
    if runtime_uv is None or len(runtime_uv) != len(reloaded.vertices):
        raise ValueError("ASSET_RUNTIME_UV_LOST")
    usd_layer = output_dir / f"{request.asset_id}.runtime.usda"
    _write_usd_layer(reloaded, usd_layer)
    bounds = reloaded.bounds
    prepared = PreparedRuntimeAsset(
        asset_id=request.asset_id,
        preparation_revision=ASSET_PREPARATION_REVISION,
        source_sha256=source_hash,
        runtime_glb=runtime_glb,
        runtime_glb_sha256=_file_hash(runtime_glb),
        usd_layer=usd_layer,
        usd_layer_sha256=_file_hash(usd_layer),
        triangle_count=len(reloaded.faces),
        vertex_count=len(reloaded.vertices),
        material_slots=1,
        has_uv=True,
        bounds_min_m=(float(bounds[0][0]), float(bounds[0][1]), float(bounds[0][2])),
        bounds_max_m=(float(bounds[1][0]), float(bounds[1][1]), float(bounds[1][2])),
    )
    (output_dir / f"{request.asset_id}.runtime.manifest.json").write_text(
        prepared.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return prepared


def compose_asset_reference(
    prepared: PreparedRuntimeAsset, stage_path: Path, semantic_id: str
) -> Path:
    """Compose the derived layer by reference; never copy or independently model its mesh."""
    if not prepared.usd_layer.is_file():
        raise ValueError("ASSET_DERIVED_LAYER_MISSING")
    if not semantic_id or "/" in semantic_id:
        raise ValueError("ASSET_INVALID_SEMANTIC_ID")
    stage_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateNew(str(stage_path))
    root = UsdGeom.Xform.Define(stage, "/M8")
    stage.SetDefaultPrim(root.GetPrim())
    instance = UsdGeom.Xform.Define(stage, f"/M8/{semantic_id}")
    instance.GetPrim().GetReferences().AddReference(str(prepared.usd_layer), "/Asset")
    instance.GetPrim().SetCustomDataByKey(
        "m8:runtime_glb_sha256", prepared.runtime_glb_sha256
    )
    instance.GetPrim().SetCustomDataByKey(
        "m8:usd_layer_sha256", prepared.usd_layer_sha256
    )
    stage.GetRootLayer().Save()
    return stage_path


def _write_usd_layer(mesh: trimesh.Trimesh, output_path: Path) -> None:
    """Translate the normalized GLB mesh data into a reusable, referenced USD layer."""
    stage = Usd.Stage.CreateNew(str(output_path))
    root = UsdGeom.Xform.Define(stage, "/Asset")
    stage.SetDefaultPrim(root.GetPrim())
    target = UsdGeom.Mesh.Define(stage, "/Asset/mesh")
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
    material = UsdShade.Material.Define(stage, "/Asset/Materials/default")
    shader = UsdShade.Shader.Define(stage, "/Asset/Materials/default/preview")
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set((0.5, 0.5, 0.5))
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    UsdShade.MaterialBindingAPI(target).Bind(material)
    stage.GetRootLayer().Save()


def _file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
