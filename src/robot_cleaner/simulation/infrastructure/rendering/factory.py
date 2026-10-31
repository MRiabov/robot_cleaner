"""Construct the configured offline renderer without naming its backend."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from robot_cleaner.simulation.infrastructure.rendering.blender import (
    DEFAULT_RENDER_TIMEOUT_S,
    BlenderOfflineRenderer,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import OfflineRenderer


class RendererBackend(StrEnum):
    """The offline renderers a caller may ask for by capability name."""

    BLENDER = "blender"


def create_offline_renderer(
    backend: RendererBackend,
    *,
    executable: Path,
    cache_dir: Path,
    timeout_s: float = DEFAULT_RENDER_TIMEOUT_S,
) -> OfflineRenderer:
    """Return the offline renderer bound to the requested backend."""
    match backend:
        case RendererBackend.BLENDER:
            return BlenderOfflineRenderer(
                blender_executable=executable,
                cache_dir=cache_dir,
                timeout_s=timeout_s,
            )
        case _:
            raise ValueError(f"unsupported offline renderer: {backend}")
