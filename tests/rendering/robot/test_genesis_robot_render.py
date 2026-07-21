"""Headless visual acceptance for the checked-in Genesis robot model."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.rendering,
    pytest.mark.xdist_group(name="genesis"),
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("visual"),
]


def test_robot_preview_is_valid_png_with_visible_blue_robot(
    tmp_path: Path, genesis_environment: object
) -> None:
    """The real URDF renders at the requested size with its blue surfaces visible."""
    render_rgb = getattr(genesis_environment, "render_rgb")
    output_path = tmp_path / "robot.png"
    Image.fromarray(np.asarray(render_rgb()).astype(np.uint8)).save(output_path)

    with Image.open(output_path) as image:
        assert image.format == "PNG"
        assert image.size == (360, 480)
        pixels = image.convert("RGB").tobytes()
        blue_pixel_count = sum(
            pixels[index] < 100 and pixels[index + 1] > 90 and pixels[index + 2] > 140
            for index in range(0, len(pixels), 3)
        )

    assert blue_pixel_count > 500
