"""Pinned Poly Haven grass-model acquisition and runtime-tile preparation."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false

from __future__ import annotations

from hashlib import md5, sha256
from json import loads
from math import pi
from pathlib import Path
from random import Random
from shutil import rmtree
from tempfile import mkdtemp
from typing import Any, Literal
from urllib.request import Request, urlopen

import trimesh
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    RuntimeAssetRequest,
    prepare_runtime_asset,
)

GRASS_MODEL_ASSET_ID = "m8.grass-medium-01"
GRASS_MODEL_TAG = "imported-grass-model"
GRASS_MODEL_CATALOG_REVISION = "m8-polyhaven-grass-model-v1"
_API_ROOT = "https://api.polyhaven.com/files"
_DOWNLOAD_ROOT = "https://dl.polyhaven.org/"
_USER_AGENT = "robot-cleaner-m8-grass-model/1"
_PREPARATION_SEED = 20260718


class GrassModelSelection(BaseModel):
    """One exact imported grass library and deterministic derived-tile policy."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    catalog_revision: str
    polyhaven_id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(min_length=1)
    source_page: str = Field(pattern=r"^https://polyhaven\.com/a/[A-Za-z0-9_]+$")
    authors: tuple[str, ...] = Field(min_length=1)
    license_id: Literal["CC0-1.0"]
    source_resolution: Literal["1k"]
    gltf_md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    include_md5: dict[str, str]
    alpha_url: str = Field(pattern=r"^https://dl\.polyhaven\.org/")
    alpha_md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    source_node_names: tuple[str, ...] = Field(min_length=1)
    tile_size_m: float = Field(gt=0.5, le=2.0)
    tile_tuft_count: int = Field(ge=25, le=1600)
    instance_scale_min: float = Field(gt=0.0, le=3.0)
    instance_scale_max: float = Field(gt=0.0, le=3.0)
    target_triangles: int = Field(ge=1000, le=100000)
    texture_max_px: int = Field(ge=256, le=1024)

    @model_validator(mode="after")
    def validate_selection(self) -> "GrassModelSelection":
        if self.catalog_revision != GRASS_MODEL_CATALOG_REVISION:
            raise ValueError("M8_GRASS_MODEL_CATALOG_REVISION_MISMATCH")
        if self.source_page != f"https://polyhaven.com/a/{self.polyhaven_id}":
            raise ValueError("M8_GRASS_MODEL_SOURCE_PAGE_MISMATCH")
        if not self.include_md5:
            raise ValueError("M8_GRASS_MODEL_INCLUDE_INVENTORY_EMPTY")
        if len(self.source_node_names) != len(set(self.source_node_names)):
            raise ValueError("M8_GRASS_MODEL_SOURCE_NODE_DUPLICATE")
        if self.instance_scale_min > self.instance_scale_max:
            raise ValueError("M8_GRASS_MODEL_INSTANCE_SCALE_INVALID")
        return self


class PreparedGrassModel(BaseModel):
    """Prepared real-model tile plus immutable source and scatter provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    catalog_revision: str
    polyhaven_id: str
    source_page: str
    authors: tuple[str, ...]
    license_id: Literal["CC0-1.0"]
    alpha_url: str
    alpha_md5: str
    source_node_names: tuple[str, ...]
    tile_size_m: float
    tile_tuft_count: int
    instance_scale_min: float
    instance_scale_max: float
    scatter_seed: int
    asset: PreparedRuntimeAsset


def load_grass_model_selection(path: Path) -> GrassModelSelection:
    return GrassModelSelection.model_validate_json(path.read_text(encoding="utf-8"))


def load_prepared_grass_model(path: Path) -> PreparedGrassModel:
    """Load and close every prepared file before the model reaches Genesis."""
    prepared = PreparedGrassModel.model_validate_json(path.read_text(encoding="utf-8"))
    root = path.parent
    asset = prepared.asset
    resolved_asset = asset.model_copy(
        update={
            "runtime_glb": _resolve(root, asset.runtime_glb),
            "usd_layer": _resolve(root, asset.usd_layer),
            "base_colour_texture": asset.base_colour_texture.model_copy(
                update={
                    "texture_path": _resolve(
                        root, asset.base_colour_texture.texture_path
                    )
                }
            ),
            "components": tuple(
                component.model_copy(
                    update={
                        "base_colour_texture": component.base_colour_texture.model_copy(
                            update={
                                "texture_path": _resolve(
                                    root, component.base_colour_texture.texture_path
                                )
                            }
                        )
                    }
                )
                for component in asset.components
            ),
        }
    )
    if _sha256(resolved_asset.runtime_glb) != asset.runtime_glb_sha256:
        raise ValueError("M8_GRASS_MODEL_RUNTIME_HASH_MISMATCH")
    if _sha256(resolved_asset.usd_layer) != asset.usd_layer_sha256:
        raise ValueError("M8_GRASS_MODEL_USD_HASH_MISMATCH")
    for component in resolved_asset.components:
        texture = component.base_colour_texture
        if _sha256(texture.texture_path) != texture.sha256:
            raise ValueError("M8_GRASS_MODEL_TEXTURE_HASH_MISMATCH")
    return prepared.model_copy(update={"asset": resolved_asset})


def prepare_polyhaven_grass_model(
    manifest_path: Path, output_dir: Path
) -> PreparedGrassModel:
    """Acquire verified CC0 tufts and derive one reusable, textured lawn tile."""
    selection = load_grass_model_selection(manifest_path)
    workspace = Path(mkdtemp(prefix="m8-grass-model-"))
    try:
        descriptor = _api_descriptor(selection.polyhaven_id)
        gltf = _validated_descriptor(selection, descriptor)
        source_root = workspace / selection.polyhaven_id
        gltf_path = source_root / f"{selection.polyhaven_id}.gltf"
        _download_verified(gltf["url"], selection.gltf_md5, gltf_path)
        for relative_path, expected_md5 in sorted(selection.include_md5.items()):
            _download_verified(
                gltf["include"][relative_path]["url"],
                expected_md5,
                source_root / relative_path,
            )
        alpha_path = source_root / "textures" / f"{selection.polyhaven_id}_alpha_1k.png"
        _download_verified(selection.alpha_url, selection.alpha_md5, alpha_path)
        tile_path = workspace / "derived" / "grass-tile.glb"
        _derive_imported_tile(selection, gltf_path, alpha_path, tile_path)
        asset = prepare_runtime_asset(
            RuntimeAssetRequest(
                asset_id=GRASS_MODEL_ASSET_ID,
                source_glb=tile_path,
                source_sha256=_sha256(tile_path),
                license_id=selection.license_id,
                source_uri=selection.source_page,
                source_revision=(
                    f"{selection.catalog_revision}:{selection.polyhaven_id}:"
                    f"{selection.gltf_md5}"
                ),
                target_triangles=selection.target_triangles,
                texture_max_px=selection.texture_max_px,
                units="m",
                up_axis="Y",
            ),
            output_dir / "asset",
        )
        prepared = PreparedGrassModel(
            catalog_revision=selection.catalog_revision,
            polyhaven_id=selection.polyhaven_id,
            source_page=selection.source_page,
            authors=selection.authors,
            license_id=selection.license_id,
            alpha_url=selection.alpha_url,
            alpha_md5=selection.alpha_md5,
            source_node_names=selection.source_node_names,
            tile_size_m=selection.tile_size_m,
            tile_tuft_count=selection.tile_tuft_count,
            instance_scale_min=selection.instance_scale_min,
            instance_scale_max=selection.instance_scale_max,
            scatter_seed=_PREPARATION_SEED,
            asset=asset,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        portable = prepared.model_copy(
            update={"asset": _portable_asset(asset, output_dir)}
        )
        (output_dir / "prepared-grass-model.json").write_text(
            portable.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        return prepared
    finally:
        rmtree(workspace, ignore_errors=True)


def _derive_imported_tile(
    selection: GrassModelSelection,
    gltf_path: Path,
    alpha_path: Path,
    output_path: Path,
) -> None:
    source = trimesh.load(gltf_path, force="scene", process=False)
    if not isinstance(source, trimesh.Scene) or not source.geometry:
        raise ValueError("M8_GRASS_MODEL_SOURCE_GEOMETRY_MISSING")
    missing = set(selection.source_node_names) - set(source.graph.nodes_geometry)
    if missing:
        raise ValueError(
            "M8_GRASS_MODEL_SOURCE_NODE_MISSING:" + ",".join(sorted(missing))
        )
    templates: list[trimesh.Trimesh] = []
    for node_name in selection.source_node_names:
        transform, geometry_name = source.graph[node_name]
        mesh = source.geometry[geometry_name].copy()
        mesh.apply_transform(transform)
        centre_x = float((mesh.bounds[0][0] + mesh.bounds[1][0]) / 2.0)
        centre_z = float((mesh.bounds[0][2] + mesh.bounds[1][2]) / 2.0)
        mesh.apply_translation((-centre_x, -float(mesh.bounds[0][1]), -centre_z))
        templates.append(mesh)
    random = Random(_PREPARATION_SEED)
    grid_size = round(selection.tile_tuft_count**0.5)
    if grid_size * grid_size != selection.tile_tuft_count:
        raise ValueError("M8_GRASS_MODEL_TUFT_COUNT_NOT_SQUARE")
    spacing = selection.tile_size_m / grid_size
    instances: list[trimesh.Trimesh] = []
    for row in range(grid_size):
        for column in range(grid_size):
            mesh = templates[
                (row * grid_size + column + random.randrange(len(templates)))
                % len(templates)
            ].copy()
            scale = random.uniform(
                selection.instance_scale_min, selection.instance_scale_max
            )
            mesh.apply_scale(scale)
            mesh.apply_transform(
                trimesh.transformations.rotation_matrix(
                    random.uniform(0.0, 2.0 * pi), (0.0, 1.0, 0.0)
                )
            )
            mesh.apply_translation(
                (
                    (column + 0.5) * spacing
                    - selection.tile_size_m / 2.0
                    + random.uniform(-0.28, 0.28) * spacing,
                    0.0,
                    (row + 0.5) * spacing
                    - selection.tile_size_m / 2.0
                    + random.uniform(-0.28, 0.28) * spacing,
                )
            )
            instances.append(mesh)
    tile = trimesh.util.concatenate(instances)
    horizontal_centre = (
        float((tile.bounds[0][0] + tile.bounds[1][0]) / 2.0),
        float((tile.bounds[0][2] + tile.bounds[1][2]) / 2.0),
    )
    tile.apply_translation((-horizontal_centre[0], 0.0, -horizontal_centre[1]))
    horizontal_span = max(float(tile.extents[0]), float(tile.extents[2]))
    tile.apply_scale(
        (
            selection.tile_size_m / horizontal_span,
            1.0,
            selection.tile_size_m / horizontal_span,
        )
    )
    uv = getattr(tile.visual, "uv", None)
    if uv is None:
        raise ValueError("M8_GRASS_MODEL_SOURCE_UV_MISSING")
    diffuse_path = (
        gltf_path.parent / "textures" / f"{selection.polyhaven_id}_diff_1k.jpg"
    )
    with (
        Image.open(diffuse_path) as diffuse_source,
        Image.open(alpha_path) as alpha_source,
    ):
        diffuse = diffuse_source.convert("RGBA")
        alpha = alpha_source.convert("L")
        if diffuse.size != alpha.size:
            alpha = alpha.resize(diffuse.size, Image.Resampling.LANCZOS)
        diffuse.putalpha(alpha)
    tile.visual = trimesh.visual.TextureVisuals(
        uv=uv,
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=diffuse,
            alphaMode="MASK",
            alphaCutoff=0.32,
            doubleSided=True,
            roughnessFactor=0.82,
        ),
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    trimesh.Scene(tile).export(output_path, file_type="glb")


def _api_descriptor(asset_id: str) -> dict[str, Any]:
    request = Request(f"{_API_ROOT}/{asset_id}", headers={"User-Agent": _USER_AGENT})
    with urlopen(request, timeout=60) as response:  # noqa: S310 - pinned host
        payload = loads(response.read())
    if not isinstance(payload, dict):
        raise ValueError("M8_GRASS_MODEL_API_INVALID")
    return payload


def _validated_descriptor(
    selection: GrassModelSelection, descriptor: dict[str, Any]
) -> dict[str, Any]:
    try:
        gltf = descriptor["gltf"][selection.source_resolution]["gltf"]
    except (KeyError, TypeError) as error:
        raise ValueError("M8_GRASS_MODEL_GLTF_DESCRIPTOR_MISSING") from error
    if gltf.get("md5") != selection.gltf_md5:
        raise ValueError("M8_GRASS_MODEL_GLTF_PIN_MISMATCH")
    includes = gltf.get("include")
    if not isinstance(includes, dict) or set(includes) != set(selection.include_md5):
        raise ValueError("M8_GRASS_MODEL_INCLUDE_INVENTORY_MISMATCH")
    if any(
        includes[path].get("md5") != expected
        for path, expected in selection.include_md5.items()
    ):
        raise ValueError("M8_GRASS_MODEL_INCLUDE_PIN_MISMATCH")
    return gltf


def _download_verified(url: str, expected_md5: str, target: Path) -> None:
    if not url.startswith(_DOWNLOAD_ROOT):
        raise ValueError("M8_GRASS_MODEL_DOWNLOAD_HOST_INVALID")
    request = Request(url, headers={"User-Agent": _USER_AGENT})
    with urlopen(request, timeout=120) as response:  # noqa: S310 - pinned host
        content = response.read()
    if md5(content, usedforsecurity=False).hexdigest() != expected_md5:
        raise ValueError("M8_GRASS_MODEL_DOWNLOAD_HASH_MISMATCH")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _portable_asset(asset: PreparedRuntimeAsset, root: Path) -> PreparedRuntimeAsset:
    def relative(path: Path) -> Path:
        return path.relative_to(root)

    return asset.model_copy(
        update={
            "runtime_glb": relative(asset.runtime_glb),
            "usd_layer": relative(asset.usd_layer),
            "base_colour_texture": asset.base_colour_texture.model_copy(
                update={
                    "texture_path": relative(asset.base_colour_texture.texture_path)
                }
            ),
            "components": tuple(
                component.model_copy(
                    update={
                        "base_colour_texture": component.base_colour_texture.model_copy(
                            update={
                                "texture_path": relative(
                                    component.base_colour_texture.texture_path
                                )
                            }
                        )
                    }
                )
                for component in asset.components
            ),
        }
    )


def _resolve(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else root / path


def _sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
