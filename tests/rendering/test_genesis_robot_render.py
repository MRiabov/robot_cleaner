"""Headless visual acceptance for the checked-in Genesis robot model."""

from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.genesis import render_robot_preview

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.rendering,
    pytest.mark.xdist_group(name="rendering"),
]


def test_robot_preview_is_valid_png_with_visible_blue_robot(tmp_path: Path) -> None:
    """The real URDF renders at the requested size with its blue surfaces visible."""
    output_path = render_robot_preview(
        tmp_path / "robot.png", seed=7, resolution=(360, 480)
    )

    with Image.open(output_path) as image:
        assert image.format == "PNG"
        assert image.size == (360, 480)
        pixels = image.convert("RGB").tobytes()
        blue_pixel_count = sum(
            pixels[index] < 100 and pixels[index + 1] > 90 and pixels[index + 2] > 140
            for index in range(0, len(pixels), 3)
        )

    assert blue_pixel_count > 500
