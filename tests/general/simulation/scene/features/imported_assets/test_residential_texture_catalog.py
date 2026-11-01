from copy import deepcopy
from hashlib import md5, sha256
from pathlib import Path
from typing import Any
from urllib.error import URLError

import pytest
from PIL import Image

from robot_cleaner.simulation.infrastructure.assets.store import load_manifest
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    POLYHAVEN_TEXTURE_SET_IDS,
    TEXTURE_CATALOG_REVISION,
    PolyHavenTextureSelection,
    TextureChannel,
    TextureChannelPin,
    _download_verified,
    _prepare_channel,
    _validated_channel_descriptors,
    load_texture_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)

_MANIFEST = (
    Path(__file__).parents[6]
    / "config"
    / "procedural-environments"
    / "m8-polyhaven-residential-textures-v2.json"
)
_DEVELOPMENT_LOCK = (
    Path(__file__).parents[6]
    / "config"
    / "assets"
    / "locks"
    / "m8-residential-textures-development-v1.json"
)


def test_checked_in_texture_catalog_covers_nineteen_professional_surfaces() -> None:
    manifest = load_texture_manifest(_MANIFEST)

    assert manifest.catalog_revision == TEXTURE_CATALOG_REVISION
    assert len(manifest.textures) == 19
    assert {item.mounting_surface_material for item in manifest.textures} == set(
        POLYHAVEN_TEXTURE_SET_IDS
    )
    assert all(item.license_id == "CC0-1.0" for item in manifest.textures)
    assert all(set(item.channels) == set(TextureChannel) for item in manifest.textures)
    assert all(
        TextureChannel.DISPLACEMENT in item.channels for item in manifest.textures
    )
    assert all(0.0 < item.height_scale_m <= 0.1 for item in manifest.textures)
    assert MountingSurfaceMaterial.GLASS not in POLYHAVEN_TEXTURE_SET_IDS
    assert MountingSurfaceMaterial.UPVC not in POLYHAVEN_TEXTURE_SET_IDS
    weathered = next(
        item
        for item in manifest.textures
        if item.mounting_surface_material
        is MountingSurfaceMaterial.WEATHERED_PAINTED_MASONRY
    )
    assert weathered.physical_size_m == (3.0, 3.0)
    assert weathered.visual_scale_multiplier == 2.0


def test_polyhaven_descriptor_rejects_changed_channel_pin() -> None:
    selection = load_texture_manifest(_MANIFEST).textures[0]
    descriptor = _descriptor_for(selection)
    descriptor["Diffuse"]["1k"]["jpg"]["md5"] = "0" * 32

    with pytest.raises(ValueError, match="M8_TEXTURE_SOURCE_PIN_MISMATCH"):
        _validated_channel_descriptors(selection, "1k", descriptor)


def test_profile_preparation_is_bounded_and_deterministic(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    Image.new("RGB", (1024, 768), (118, 92, 61)).save(source, quality=91)
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"

    _prepare_channel(source, first, 512)
    _prepare_channel(source, second, 512)

    with Image.open(first) as prepared:
        assert prepared.size == (512, 384)
    assert (
        sha256(first.read_bytes()).hexdigest()
        == sha256(second.read_bytes()).hexdigest()
    )


def test_development_derivative_is_bounded_to_128_pixels(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    Image.new("RGB", (1024, 768), (118, 92, 61)).save(source, quality=91)
    target = tmp_path / "development.png"

    _prepare_channel(source, target, 128)

    with Image.open(target) as prepared:
        assert prepared.size == (128, 96)


def test_development_texture_pack_is_immutable_and_complete() -> None:
    manifest = load_manifest(_DEVELOPMENT_LOCK)

    assert manifest.logical_root == "prepared-textures/m8/residential/development-v1"
    assert len(manifest.objects) == 1 + 19 * 4
    assert sum(item.size_bytes for item in manifest.objects) < 2_000_000
    assert {item.origin.derivation_revision for item in manifest.objects} == {
        "m8-residential-texture-preparation-v3-128px"
    }


def test_verified_download_retries_transient_connection_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = b"pinned-texture-channel"
    attempts = 0

    class Response:
        def __enter__(self) -> "Response":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def read(self) -> bytes:
            return content

    def open_with_transient_failures(*_: object, **__: object) -> Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise URLError("temporary reset")
        return Response()

    monkeypatch.setattr(
        "robot_cleaner.simulation.scene.features.imported_assets.textures.urlopen",
        open_with_transient_failures,
    )

    def no_pause(_seconds: float) -> None:
        return None

    monkeypatch.setattr(
        "robot_cleaner.simulation.scene.features.imported_assets.textures.sleep",
        no_pause,
    )
    target = tmp_path / "channel.jpg"
    _download_verified(
        "https://dl.polyhaven.org/pinned-channel.jpg",
        TextureChannelPin(
            md5=md5(content, usedforsecurity=False).hexdigest(),
            size_bytes=len(content),
        ),
        target,
    )

    assert attempts == 3
    assert target.read_bytes() == content


def _descriptor_for(
    selection: PolyHavenTextureSelection,
) -> dict[str, Any]:
    descriptor: dict[str, Any] = {}
    api_keys = {
        TextureChannel.DIFFUSE: "Diffuse",
        TextureChannel.ROUGHNESS: "Rough",
        TextureChannel.NORMAL: "nor_gl",
        TextureChannel.DISPLACEMENT: "Displacement",
    }
    for channel, api_key in api_keys.items():
        pin = selection.channels[channel]
        descriptor[api_key] = {
            "1k": {
                "jpg": {
                    "md5": pin.md5,
                    "size": pin.size_bytes,
                    "url": (
                        "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/"
                        f"{selection.polyhaven_id}/{channel.value}.jpg"
                    ),
                }
            }
        }
    return deepcopy(descriptor)
