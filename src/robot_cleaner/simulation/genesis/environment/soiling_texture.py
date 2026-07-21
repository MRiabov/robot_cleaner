"""Genesis-only loading and deterministic slicing of the window-film texture."""

from hashlib import sha256
from math import ceil
from pathlib import Path

import numpy as np
from PIL import Image

from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.scene.model.residential.openings import PaneSoilingClass
from robot_cleaner.simulation.environment.residential.generation.site.soiling import (
    FILM_INSTANCE_COUNT,
)

SOILING_OPACITY_PATH = (
    Path(__file__).resolve().parents[5]
    / "assets/environment/window-soiling/fingerprints009-opacity.png"
)
FILM_OPACITY_BY_CLASS = {
    PaneSoilingClass.LIGHT_FILM: 0.24,
    PaneSoilingClass.MODERATE_FILM: 0.42,
    PaneSoilingClass.HEAVY_FILM: 0.62,
}
FILM_BOTTOM_OPACITY_FRACTION = 0.25
FILM_TOP_ACCUMULATION_POWER = 1.35
FILM_TEXTURE_SCALE = 10
FILM_UNIFORM_FLOOR = 0.18
FILM_PATTERN_CONTRAST = 0.45


def film_opacity_textures(
    specification: ResidentialSceneSpec,
) -> dict[str, tuple[np.ndarray, float]]:
    """Crop one CC0 opacity map into a continuous film across each pane."""
    source = _top_biased_opacity(
        _uniform_tiled_opacity(
            np.asarray(Image.open(SOILING_OPACITY_PATH).convert("L"), dtype=np.uint8)
        )
    )
    textures: dict[str, tuple[np.ndarray, float]] = {}
    for assignment in specification.pane_soiling:
        opacity = FILM_OPACITY_BY_CLASS.get(assignment.soiling_class)
        if opacity is None:
            continue
        shift = int.from_bytes(sha256(assignment.pane_id.encode()).digest()[:2])
        shifted = np.roll(source, shift % source.shape[1], axis=1)
        textures.update(
            {
                visual_id: (np.ascontiguousarray(shifted), opacity)
                for visual_id in assignment.visual_object_ids
            }
        )
    return textures


def _uniform_tiled_opacity(source: np.ndarray) -> np.ndarray:
    """Shrink the source tenfold and tile it over a low, uniform film floor."""
    if source.ndim != 2 or min(source.shape) < FILM_TEXTURE_SCALE:
        raise ValueError("PANE_SOILING_OPACITY_TEXTURE_INVALID")
    height, width = source.shape
    stamp = np.asarray(
        Image.fromarray(source).resize(
            (ceil(width / FILM_TEXTURE_SCALE), ceil(height / FILM_TEXTURE_SCALE)),
            Image.Resampling.LANCZOS,
        ),
        dtype=np.uint8,
    )
    tiled = np.tile(stamp, (FILM_TEXTURE_SCALE, FILM_TEXTURE_SCALE))[:height, :width]
    normalized = tiled.astype(np.float32) / 255.0
    uniform = np.clip(FILM_UNIFORM_FLOOR + FILM_PATTERN_CONTRAST * normalized, 0.0, 1.0)
    return np.rint(uniform * 255.0).astype(np.uint8)


def _top_biased_opacity(source: np.ndarray) -> np.ndarray:
    """Retain sparse lower residue while accumulating more film near the top."""
    if source.ndim != 2 or min(source.shape) < 2:
        raise ValueError("PANE_SOILING_OPACITY_TEXTURE_INVALID")
    top_to_bottom = np.linspace(1.0, 0.0, source.shape[0], dtype=np.float32)
    vertical_weight = FILM_BOTTOM_OPACITY_FRACTION + (
        1.0 - FILM_BOTTOM_OPACITY_FRACTION
    ) * np.power(top_to_bottom, FILM_TOP_ACCUMULATION_POWER)
    return np.rint(source.astype(np.float32) * vertical_weight[:, None]).astype(
        np.uint8
    )


def opacity_after_removed_instances(
    source: np.ndarray, *, completed_instances: int
) -> np.ndarray:
    """Remove equal-opacity film layers while retaining one continuous mask."""
    if source.ndim != 2 or min(source.shape) < 2:
        raise ValueError("PANE_SOILING_OPACITY_TEXTURE_INVALID")
    if not 0 <= completed_instances <= FILM_INSTANCE_COUNT:
        raise ValueError("PANE_SOILING_COMPLETED_INSTANCES_INVALID")
    remaining_fraction = (
        FILM_INSTANCE_COUNT - completed_instances
    ) / FILM_INSTANCE_COUNT
    return np.rint(source.astype(np.float32) * remaining_fraction).astype(np.uint8)
