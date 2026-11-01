"""Selective Poly Haven acquisition for the M8 residential material catalog."""

from __future__ import annotations

from enum import StrEnum
from hashlib import md5, sha256
from json import dumps, loads
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
from time import sleep
from typing import Any, Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.infrastructure.rendering.runtime_profile import (
    RuntimeRenderProfile,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)

_API_ROOT = "https://api.polyhaven.com/files"
_DOWNLOAD_ROOT = "https://dl.polyhaven.org/"
_CATALOG_REQUEST_CLIENT_LABEL = "robot-cleaner-m8-selective-acquisition/1"
_DOWNLOAD_ATTEMPTS = 5
TEXTURE_CATALOG_REVISION = "m8-residential-polyhaven-textures-v2"
POLYHAVEN_TEXTURE_SET_IDS: dict[MountingSurfaceMaterial, str] = {
    MountingSurfaceMaterial.CONCRETE: "polyhaven.concrete-floor-02",
    MountingSurfaceMaterial.TARMAC: "polyhaven.asphalt-02",
    MountingSurfaceMaterial.PAVING: "polyhaven.concrete-pavers-02",
    MountingSurfaceMaterial.STONE: "polyhaven.rustic-stone-wall-02",
    MountingSurfaceMaterial.GRAVEL_COMPACT: "polyhaven.gravel-road",
    MountingSurfaceMaterial.GRAVEL_LOOSE: "polyhaven.gravel-floor-02",
    MountingSurfaceMaterial.DIRT: "polyhaven.dirt-floor",
    MountingSurfaceMaterial.MUD_RISK: "polyhaven.muddy-tracks",
    MountingSurfaceMaterial.GRASS: "polyhaven.leafy-grass",
    MountingSurfaceMaterial.SOIL: "polyhaven.brown-mud",
    MountingSurfaceMaterial.DECKING: "polyhaven.wood-planks-grey",
    MountingSurfaceMaterial.BRICK: "polyhaven.red-brick-03",
    MountingSurfaceMaterial.RENDER: "polyhaven.beige-wall-001",
    MountingSurfaceMaterial.ROUGHCAST: "polyhaven.plastered-wall",
    MountingSurfaceMaterial.PAINTED_MASONRY: "polyhaven.painted-plaster-wall",
    MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY: "polyhaven.concrete-wall-003",
    MountingSurfaceMaterial.SLATE: "polyhaven.roof-slates-02",
    MountingSurfaceMaterial.TIMBER: "polyhaven.wood-plank-wall",
    MountingSurfaceMaterial.METAL: "polyhaven.metal-plate-02",
}
_CHANNEL_API_KEYS = {
    "diffuse": "Diffuse",
    "roughness": "Rough",
    "normal": "nor_gl",
    "displacement": "Displacement",
}


class TextureChannel(StrEnum):
    """Renderer-supported channels selected from each Poly Haven texture set."""

    DIFFUSE = "diffuse"
    ROUGHNESS = "roughness"
    NORMAL = "normal"
    DISPLACEMENT = "displacement"


class TextureChannelPin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    size_bytes: int = Field(gt=0)


class PolyHavenTextureSelection(BaseModel):
    """One exact CC0 source set and its true-scale tiling dimensions."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    mounting_surface_material: MountingSurfaceMaterial
    texture_set_id: str = Field(pattern=r"^polyhaven\.[a-z0-9.-]+$")
    polyhaven_id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    name: str = Field(min_length=1)
    source_page: str = Field(pattern=r"^https://polyhaven\.com/a/[A-Za-z0-9_]+$")
    authors: tuple[str, ...] = Field(min_length=1)
    license_id: Literal["CC0-1.0"]
    physical_size_m: tuple[float, float]
    visual_scale_multiplier: float = Field(default=1.0, ge=0.5, le=4.0)
    height_scale_m: float = Field(gt=0.0, le=0.1)
    channels: dict[TextureChannel, TextureChannelPin]

    @model_validator(mode="after")
    def validate_selection(self) -> "PolyHavenTextureSelection":
        if self.source_page != f"https://polyhaven.com/a/{self.polyhaven_id}":
            raise ValueError("M8_TEXTURE_SOURCE_PAGE_MISMATCH")
        if any(size <= 0.0 for size in self.physical_size_m):
            raise ValueError("M8_TEXTURE_PHYSICAL_SIZE_INVALID")
        if set(self.channels) != set(TextureChannel):
            raise ValueError("M8_TEXTURE_CHANNEL_SET_INVALID")
        if (
            POLYHAVEN_TEXTURE_SET_IDS.get(self.mounting_surface_material)
            != self.texture_set_id
        ):
            raise ValueError("M8_TEXTURE_SET_BINDING_MISMATCH")
        return self


class PolyHavenResidentialTextureManifest(BaseModel):
    """Small curated input manifest; never an upstream catalog mirror."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1]
    catalog_revision: str = Field(min_length=1)
    source_resolution: Literal["1k"]
    textures: tuple[PolyHavenTextureSelection, ...]

    @model_validator(mode="after")
    def validate_complete_catalog(self) -> "PolyHavenResidentialTextureManifest":
        if self.catalog_revision != TEXTURE_CATALOG_REVISION:
            raise ValueError("M8_TEXTURE_CATALOG_REVISION_MISMATCH")
        materials = tuple(item.mounting_surface_material for item in self.textures)
        texture_ids = tuple(item.texture_set_id for item in self.textures)
        upstream_ids = tuple(item.polyhaven_id for item in self.textures)
        if set(materials) != set(POLYHAVEN_TEXTURE_SET_IDS):
            raise ValueError("M8_TEXTURE_MATERIAL_SET_INCOMPLETE")
        if len(materials) != len(set(materials)):
            raise ValueError("M8_TEXTURE_MATERIAL_DUPLICATE")
        if len(texture_ids) != len(set(texture_ids)):
            raise ValueError("M8_TEXTURE_SET_DUPLICATE")
        if len(upstream_ids) != len(set(upstream_ids)):
            raise ValueError("M8_TEXTURE_SOURCE_DUPLICATE")
        return self


class PreparedTextureChannel(BaseModel):
    """One profile-bounded derived channel consumed by the backend."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    channel: TextureChannel
    path: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    source_url: str = Field(pattern=r"^https://dl\.polyhaven\.org/")
    width_px: int = Field(gt=0, le=1024)
    height_px: int = Field(gt=0, le=1024)
    encoding: Literal["srgb", "linear"]


class PreparedTextureSet(BaseModel):
    """One exact prepared PBR set plus where it came from and physical scale."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    mounting_surface_material: MountingSurfaceMaterial
    texture_set_id: str
    polyhaven_id: str
    source_page: str
    authors: tuple[str, ...]
    license_id: Literal["CC0-1.0"]
    physical_size_m: tuple[float, float]
    visual_scale_multiplier: float = Field(default=1.0, ge=0.5, le=4.0)
    height_scale_m: float = Field(gt=0.0, le=0.1)
    channels: tuple[PreparedTextureChannel, ...]

    @model_validator(mode="after")
    def validate_prepared_channels(self) -> "PreparedTextureSet":
        if {item.channel for item in self.channels} != set(TextureChannel):
            raise ValueError("M8_TEXTURE_PREPARED_CHANNEL_SET_INVALID")
        return self

    def channel(self, channel: TextureChannel) -> PreparedTextureChannel:
        """Resolve one required channel without a silent fallback."""
        try:
            return next(item for item in self.channels if item.channel is channel)
        except StopIteration as error:
            raise ValueError("M8_TEXTURE_PREPARED_CHANNEL_MISSING") from error

    @property
    def visual_size_m(self) -> tuple[float, float]:
        """Return calibrated tiling size without overwriting the recorded source."""
        width_m, height_m = (
            size * self.visual_scale_multiplier for size in self.physical_size_m
        )
        return (width_m, height_m)


class PreparedResidentialTextureCatalog(BaseModel):
    """Digest-bound local derivative manifest for one renderer profile."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1] = 1
    catalog_revision: str
    renderer_profile: RuntimeRenderProfile
    texture_max_px: int = Field(gt=0, le=1024)
    source_resolution: Literal["1k"] = "1k"
    source_bundles_retained: Literal[False] = False
    textures: tuple[PreparedTextureSet, ...]

    @model_validator(mode="after")
    def validate_prepared_catalog(self) -> "PreparedResidentialTextureCatalog":
        if self.catalog_revision != TEXTURE_CATALOG_REVISION:
            raise ValueError("M8_TEXTURE_PREPARED_REVISION_MISMATCH")
        if {item.mounting_surface_material for item in self.textures} != set(
            POLYHAVEN_TEXTURE_SET_IDS
        ):
            raise ValueError("M8_TEXTURE_PREPARED_SET_INCOMPLETE")
        return self

    def for_material(self, material: MountingSurfaceMaterial) -> PreparedTextureSet:
        """Resolve one semantic material to its exact prepared appearance."""
        try:
            return next(
                item
                for item in self.textures
                if item.mounting_surface_material is material
            )
        except StopIteration as error:
            raise ValueError(f"M8_TEXTURE_MATERIAL_UNPREPARED:{material}") from error


def load_texture_manifest(path: Path) -> PolyHavenResidentialTextureManifest:
    """Load and validate the checked-in source selection."""
    return PolyHavenResidentialTextureManifest.model_validate_json(
        path.read_text(encoding="utf-8")
    )


def load_prepared_texture_catalog(path: Path) -> PreparedResidentialTextureCatalog:
    """Load and verify every prepared channel before the backend receives it."""
    catalog = PreparedResidentialTextureCatalog.model_validate_json(
        path.read_text(encoding="utf-8")
    )
    resolved_sets: list[PreparedTextureSet] = []
    for texture_set in catalog.textures:
        resolved_channels: list[PreparedTextureChannel] = []
        for channel in texture_set.channels:
            resolved = (
                channel.path
                if channel.path.is_absolute()
                else path.parent / channel.path
            )
            if not resolved.is_file():
                raise ValueError(f"M8_TEXTURE_PREPARED_FILE_MISSING:{resolved}")
            if _sha256(resolved) != channel.sha256:
                raise ValueError(f"M8_TEXTURE_PREPARED_HASH_MISMATCH:{resolved}")
            resolved_channels.append(channel.model_copy(update={"path": resolved}))
        resolved_sets.append(
            texture_set.model_copy(update={"channels": tuple(resolved_channels)})
        )
    return catalog.model_copy(update={"textures": tuple(resolved_sets)})


def prepare_polyhaven_residential_textures(
    manifest_path: Path,
    output_dir: Path,
    profile: RuntimeRenderProfile,
) -> PreparedResidentialTextureCatalog:
    """Selectively fetch, verify and resize the manifest-named PBR channels."""
    manifest = load_texture_manifest(manifest_path)
    texture_max_px = {
        RuntimeRenderProfile.DEVELOPMENT: 128,
        RuntimeRenderProfile.CI_FAST: 512,
        RuntimeRenderProfile.REVIEW: 1024,
        RuntimeRenderProfile.PERCEPTION_EVAL: 512,
    }[profile]
    source_root = Path(mkdtemp(prefix="m8-residential-textures-"))
    try:
        prepared = tuple(
            _prepare_texture_set(
                selection,
                manifest.source_resolution,
                source_root,
                output_dir,
                texture_max_px,
            )
            for selection in manifest.textures
        )
        catalog = PreparedResidentialTextureCatalog(
            catalog_revision=manifest.catalog_revision,
            renderer_profile=profile,
            texture_max_px=texture_max_px,
            textures=prepared,
        )
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "prepared-texture-catalog.json").write_text(
            catalog.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
    except BaseException as error:
        error.add_note(f"verified texture source workspace retained at {source_root}")
        raise
    rmtree(source_root)
    return catalog


def _scaled_physical_size(
    selection: PolyHavenTextureSelection,
) -> tuple[float, float]:
    """Return the calibrated tiling size the normal-map enhancement expects."""
    width_m, height_m = (
        size * selection.visual_scale_multiplier for size in selection.physical_size_m
    )
    return (width_m, height_m)


def _prepare_texture_set(
    selection: PolyHavenTextureSelection,
    resolution: str,
    source_root: Path,
    output_dir: Path,
    texture_max_px: int,
) -> PreparedTextureSet:
    verified = _validated_channel_descriptors(
        selection, resolution, _api_descriptor(selection.polyhaven_id)
    )
    target_dir = output_dir / selection.texture_set_id
    channels: list[PreparedTextureChannel] = []
    for channel in TextureChannel:
        source = source_root / selection.polyhaven_id / f"{channel.value}.jpg"
        source_url = verified[channel]["url"]
        pin = selection.channels[channel]
        _download_verified(source_url, pin, source)
        target = target_dir / f"{channel.value}.png"
        _prepare_channel(source, target, texture_max_px)
        with Image.open(target) as image:
            width_px, height_px = image.size
        channels.append(
            PreparedTextureChannel(
                channel=channel,
                path=target.relative_to(output_dir),
                sha256=_sha256(target),
                source_md5=pin.md5,
                source_url=source_url,
                width_px=width_px,
                height_px=height_px,
                encoding="srgb" if channel is TextureChannel.DIFFUSE else "linear",
            )
        )
    normal_path = target_dir / f"{TextureChannel.NORMAL.value}.png"
    _enhance_normal_map(
        normal_path,
        target_dir / f"{TextureChannel.DISPLACEMENT.value}.png",
        _scaled_physical_size(selection),
        selection.height_scale_m,
    )
    channels = [
        channel.model_copy(update={"sha256": _sha256(normal_path)})
        if channel.channel is TextureChannel.NORMAL
        else channel
        for channel in channels
    ]
    return PreparedTextureSet(
        mounting_surface_material=selection.mounting_surface_material,
        texture_set_id=selection.texture_set_id,
        polyhaven_id=selection.polyhaven_id,
        source_page=selection.source_page,
        authors=selection.authors,
        license_id=selection.license_id,
        physical_size_m=selection.physical_size_m,
        visual_scale_multiplier=selection.visual_scale_multiplier,
        height_scale_m=selection.height_scale_m,
        channels=tuple(channels),
    )


def _api_descriptor(asset_id: str) -> dict[str, Any]:
    request = Request(
        f"{_API_ROOT}/{asset_id}", headers={"User-Agent": _CATALOG_REQUEST_CLIENT_LABEL}
    )
    document = loads(_read_url_with_retries(request, timeout=60))
    if not isinstance(document, dict):
        raise ValueError(f"M8_TEXTURE_API_INVALID:{asset_id}")
    return document


def _validated_channel_descriptors(
    selection: PolyHavenTextureSelection,
    resolution: str,
    descriptor: dict[str, Any],
) -> dict[TextureChannel, dict[str, Any]]:
    verified: dict[TextureChannel, dict[str, Any]] = {}
    for channel in TextureChannel:
        try:
            entry = descriptor[_CHANNEL_API_KEYS[channel.value]][resolution]["jpg"]
        except (KeyError, TypeError) as error:
            raise ValueError(
                f"M8_TEXTURE_CHANNEL_DESCRIPTOR_MISSING:{selection.polyhaven_id}:"
                f"{channel.value}"
            ) from error
        pin = selection.channels[channel]
        if entry.get("md5") != pin.md5 or entry.get("size") != pin.size_bytes:
            raise ValueError(
                f"M8_TEXTURE_SOURCE_PIN_MISMATCH:{selection.polyhaven_id}:"
                f"{channel.value}"
            )
        url = entry.get("url")
        if not isinstance(url, str) or not url.startswith(_DOWNLOAD_ROOT):
            raise ValueError("M8_TEXTURE_DOWNLOAD_HOST_INVALID")
        verified[channel] = entry
    return verified


def _download_verified(url: str, pin: TextureChannelPin, target: Path) -> None:
    if not url.startswith(_DOWNLOAD_ROOT):
        raise ValueError("M8_TEXTURE_DOWNLOAD_HOST_INVALID")
    request = Request(url, headers={"User-Agent": _CATALOG_REQUEST_CLIENT_LABEL})
    content = _read_url_with_retries(request, timeout=120)
    if (
        len(content) != pin.size_bytes
        or md5(content, usedforsecurity=False).hexdigest() != pin.md5
    ):
        raise ValueError(f"M8_TEXTURE_DOWNLOAD_HASH_MISMATCH:{target.name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _read_url_with_retries(request: Request, *, timeout: int) -> bytes:
    """Read one pinned Poly Haven response through bounded transient retries."""
    for attempt in range(_DOWNLOAD_ATTEMPTS):
        try:
            with urlopen(  # noqa: S310 - validated host
                request, timeout=timeout
            ) as response:
                return response.read()
        except (ConnectionError, TimeoutError, URLError):
            if attempt + 1 == _DOWNLOAD_ATTEMPTS:
                raise
            sleep(0.5 * (attempt + 1))
    raise AssertionError("unreachable Poly Haven retry status")


def _prepare_channel(source: Path, target: Path, texture_max_px: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as loaded:
        image = loaded.convert("RGB")
        image.thumbnail((texture_max_px, texture_max_px), Image.Resampling.LANCZOS)
        image.save(target, format="PNG", compress_level=9, optimize=False)


def _enhance_normal_map(
    normal_path: Path,
    displacement_path: Path,
    physical_size_m: tuple[float, float],
    height_scale_m: float,
) -> None:
    """Bake metric displacement gradients into the authored OpenGL normal."""
    with Image.open(normal_path) as image:
        authored = np.asarray(image.convert("RGB"), dtype=np.float32)
    with Image.open(displacement_path) as image:
        height = np.asarray(image.convert("L"), dtype=np.float32) / 255.0
    gradient_y, gradient_x = np.gradient(height)
    pixel_size_m = min(
        physical_size_m[0] / height.shape[1],
        physical_size_m[1] / height.shape[0],
    )
    strength = height_scale_m / max(pixel_size_m, 1e-6)
    height_normal = np.stack(
        (-gradient_x * strength, -gradient_y * strength, np.ones_like(height)), axis=2
    )
    height_normal /= np.linalg.norm(height_normal, axis=2, keepdims=True)
    authored_normal = authored / 127.5 - 1.0
    combined = np.stack(
        (
            authored_normal[..., 0] + height_normal[..., 0],
            authored_normal[..., 1] + height_normal[..., 1],
            authored_normal[..., 2] * height_normal[..., 2],
        ),
        axis=2,
    )
    combined /= np.linalg.norm(combined, axis=2, keepdims=True).clip(min=1e-6)
    enhanced = np.clip((combined + 1.0) * 127.5, 0, 255).astype(np.uint8)
    Image.fromarray(enhanced).save(
        normal_path, format="PNG", compress_level=9, optimize=False
    )


def prepared_catalog_digest(catalog: PreparedResidentialTextureCatalog) -> str:
    """Hash the portable catalog entry without incidental JSON whitespace."""
    document = catalog.model_dump(mode="json")
    for texture_set in document["textures"]:
        for channel in texture_set["channels"]:
            channel["path"] = (
                f"{texture_set['texture_set_id']}/{channel['channel']}.png"
            )
    return sha256(
        dumps(
            document,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def _sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
