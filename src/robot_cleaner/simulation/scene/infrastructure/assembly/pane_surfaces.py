"""One pane surface per window, in window order.

A window carries several pane surfaces (inner and outer faces). The scene
records the first one per window so a job names one pane surface per window rather
than every face, and the sort keeps the result independent of build order.
"""

from __future__ import annotations

from robot_cleaner.simulation.scene.features.openings.models import (
    ResidentialPaneSurface,
)


def first_pane_surface_per_window(
    pane_surfaces: tuple[ResidentialPaneSurface, ...],
) -> tuple[ResidentialPaneSurface, ...]:
    """Return the first pane surface of every window, sorted by window id."""
    first_by_window: dict[str, ResidentialPaneSurface] = {}
    for pane_surface in pane_surfaces:
        first_by_window.setdefault(pane_surface.window_id, pane_surface)
    return tuple(first_by_window[window_id] for window_id in sorted(first_by_window))
