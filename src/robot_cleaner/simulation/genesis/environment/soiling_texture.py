"""Genesis-only loading and deterministic slicing of the window-film texture."""

from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.residential_openings import PaneSoilingClass

SOILING_OPACITY_PATH = (
    Path(__file__).resolve().parents[5]
    / "assets/environment/window-soiling/fingerprints009-opacity.png"
)
FILM_OPACITY_BY_CLASS = {
    PaneSoilingClass.LIGHT_FILM: 0.24,
    PaneSoilingClass.MODERATE_FILM: 0.42,
    PaneSoilingClass.HEAVY_FILM: 0.62,
}


def film_opacity_textures(
    specification: ResidentialSceneSpec,
) -> dict[str, tuple[np.ndarray, float]]:
    """Crop one CC0 opacity map into a continuous film across each pane."""
    source = np.asarray(Image.open(SOILING_OPACITY_PATH).convert("L"), dtype=np.uint8)
    textures: dict[str, tuple[np.ndarray, float]] = {}
    for assignment in specification.pane_soiling:
        opacity = FILM_OPACITY_BY_CLASS.get(assignment.soiling_class)
        if opacity is None:
            continue
        shift = int.from_bytes(sha256(assignment.pane_id.encode()).digest()[:2])
        shifted = np.roll(source, shift % source.shape[1], axis=1)
        strips = np.array_split(shifted, len(assignment.visual_object_ids), axis=1)
        textures.update(
            {
                visual_id: (np.ascontiguousarray(strip), opacity)
                for visual_id, strip in zip(
                    assignment.visual_object_ids, strips, strict=True
                )
            }
        )
    return textures
