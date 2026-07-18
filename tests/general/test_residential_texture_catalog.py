from copy import deepcopy
from hashlib import sha256
from json import dumps
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.simulation.environment.residential_texture_catalog import (
    PolyHavenTextureSelection,
    TextureChannel,
    _prepare_channel,
    _validated_channel_descriptors,
    load_texture_manifest,
)
from robot_cleaner.simulation.environment.residential_visuals import (
    POLYHAVEN_TEXTURE_SET_IDS,
    TEXTURE_CATALOG_REVISION,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)

_MANIFEST = (
    Path(__file__).parents[2]
    / "config"
    / "procedural-environments"
    / "m8-polyhaven-residential-textures-v1.json"
)


def test_checked_in_texture_catalog_covers_sixteen_professional_surfaces() -> None:
    manifest = load_texture_manifest(_MANIFEST)

    assert manifest.catalog_revision == TEXTURE_CATALOG_REVISION
    assert len(manifest.textures) == 16
    assert {item.surface_material for item in manifest.textures} == set(
        POLYHAVEN_TEXTURE_SET_IDS
    )
    assert all(item.license_id == "CC0-1.0" for item in manifest.textures)
    assert all(set(item.channels) == set(TextureChannel) for item in manifest.textures)
    assert SurfaceMaterial.GLASS not in POLYHAVEN_TEXTURE_SET_IDS
    assert SurfaceMaterial.UPVC not in POLYHAVEN_TEXTURE_SET_IDS


def test_generated_scene_records_complete_deterministic_visual_bindings() -> None:
    first = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    repeated = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    changed = ResidentialSceneGenerator().generate(203, "rear-family-clutter")
    expected_ids = {
        first.terrain.semantic_id,
        *(item.semantic_id for item in first.objects),
    }

    assert first.visual == repeated.visual
    assert {binding.semantic_id for binding in first.visual.bindings} == expected_ids
    assert first.visual.texture_catalog_revision == TEXTURE_CATALOG_REVISION
    assert any(
        binding.uv_transform != changed_binding.uv_transform
        for binding, changed_binding in zip(
            first.visual.bindings, changed.visual.bindings, strict=True
        )
    )
    assert (
        next(
            binding
            for binding in first.visual.bindings
            if binding.semantic_id == "house.window.front.left.pane"
        ).surface_profile_id
        == "residential.glass-clear"
    )


def test_scene_rejects_missing_visual_binding() -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    payload = scene.model_dump(mode="json")
    payload["visual"]["bindings"] = payload["visual"]["bindings"][1:]

    with pytest.raises(ValueError, match="M8_TEXTURE_BINDING_COVERAGE_MISMATCH"):
        type(scene).model_validate_json(dumps(payload))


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


def _descriptor_for(
    selection: PolyHavenTextureSelection,
) -> dict[str, object]:
    descriptor: dict[str, object] = {}
    api_keys = {
        TextureChannel.DIFFUSE: "Diffuse",
        TextureChannel.ROUGHNESS: "Rough",
        TextureChannel.NORMAL: "nor_gl",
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
