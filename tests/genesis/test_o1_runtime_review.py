"""Real runtime-camera evidence for the compiled O1 base stage."""

from hashlib import sha256
from json import loads
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis.o1 import (
    O1_RUNTIME_VIEW_IDS,
    render_o1_street_base,
    render_o1_street_base_review,
)


pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


def test_o1_runtime_review_renders_compiled_street_base_with_native_terrain(
    tmp_path: Path,
) -> None:
    image_path = render_o1_street_base(202, "dublin-raised-basement-terrace", tmp_path)

    image = Image.open(image_path)
    assert image.size == (960, 720)
    assert (tmp_path / "o1-street-base-mapping.json").is_file()
    assert (tmp_path / "stage" / "o1-street-base.usda").is_file()
    manifest_path = tmp_path / "o1-runtime-review-manifest.json"
    assert manifest_path.is_file()
    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "collision",
        "normal",
        "edge",
        "world-bounds",
    }
    assert {
        "street-overview",
        "robot-height-drive",
        "foundation-entrance-path-join-close-up",
    } <= set(manifest["views"])
    assert manifest["terrain_adapter_revision"] == "m8-o1-genesis-terrain-v1"
    assert len(manifest["terrain_height_field_sha256"]) == 64
    for view_id in O1_RUNTIME_VIEW_IDS:
        for pass_id in manifest["passes"]:
            artifact = tmp_path / f"{view_id}-{pass_id}.png"
            assert artifact.is_file()
            assert (
                manifest["artifact_digests"][artifact.name]
                == sha256(artifact.read_bytes()).hexdigest()
            )
    assert '"ownership_valid": true' in (
        tmp_path / "o1-terrain-evidence.json"
    ).read_text(encoding="utf-8")


def test_o1_runtime_review_rejects_too_small_images(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="O1_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o1_street_base_review(
            202,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(63, 720),
        )
