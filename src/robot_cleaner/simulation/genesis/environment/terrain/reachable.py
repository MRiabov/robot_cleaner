"""Spec-derived robot-reachable XY envelope for bounding terrain collision.

The authoritative :class:`HeightFieldTerrain` covers a full ~48 m x 48 m lot,
but the robot only ever spawns on, drives through, or cleans a small central
band.  Compiling the whole field into a watertight collidable SDF is the
dominant Genesis build cost, yet the robot can only contact terrain inside the
envelope described here.  This module derives that envelope from data the scene
specification already carries -- spawn poses, driven access routes, and the
structural/hardscape footprints that own their terrain samples -- so the
collidable terrain can be cropped to it without inventing a new contract.

The cropped terrain is collision truth only; the full-resolution height samples
remain the source for ``height_at_m``, cameras, and spawn admission.
"""

from __future__ import annotations

from dataclasses import dataclass

from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

# Objects whose footprints anchor terrain samples the robot works against.  This
# mirrors the level-support set bound in
# ``terrain.residential._compile_level_support_height_map`` and adds the graded
# frontage components so the reachable envelope never trails the compiled
# support field.
_REACHABLE_FOOTPRINT_IDS = frozenset(
    {
        "house.foundation.plinth",
        "house.main",
        "terrain.driveway",
        "terrain.entrance-path",
        "job_site.driveway.crossing",
        "job_site.road",
        "job_site.footpath",
    }
)
# Padding beyond the tightest spawn/route/footprint envelope.  It absorbs the
# robot footprint plus a working margin so a wheel or brush never reaches the
# cropped collision edge.  A generous default keeps this a safe optimization
# rather than a behaviour change.
_DEFAULT_MARGIN_M = 3.0


@dataclass(frozen=True)
class ReachableTerrainBounds:
    """Axis-aligned XY rectangle the robot can reach, in the job site frame."""

    min_x_m: float
    min_y_m: float
    max_x_m: float
    max_y_m: float

    def __post_init__(self) -> None:
        if self.max_x_m <= self.min_x_m or self.max_y_m <= self.min_y_m:
            raise ValueError("REACHABLE_TERRAIN_BOUNDS_DEGENERATE")

    def contains_xy(self, x_m: float, y_m: float) -> bool:
        """Return whether one job-site-frame point lies inside the rectangle."""
        return (
            self.min_x_m <= x_m <= self.max_x_m and self.min_y_m <= y_m <= self.max_y_m
        )


def reachable_terrain_bounds(
    specification: ResidentialSceneSpec,
    *,
    margin_m: float = _DEFAULT_MARGIN_M,
) -> ReachableTerrainBounds:
    """Derive the padded robot-reachable XY envelope, clamped to the terrain.

    The envelope is the union of every qualified spawn position, every access
    route waypoint, and the structural/hardscape footprints that own reachable
    terrain, expanded by ``margin_m`` and clamped to the compiled terrain
    extent.  A crop to this rectangle keeps every point the robot can spawn on
    or drive across collidable.
    """
    if margin_m < 0.0:
        raise ValueError("REACHABLE_TERRAIN_MARGIN_NEGATIVE")
    xs: list[float] = []
    ys: list[float] = []

    for candidate in specification.access_plan.spawn_candidates:
        position = candidate.initial_pose.position_job_site_m
        xs.append(position.x_m)
        ys.append(position.y_m)
    for route in specification.access_plan.routes:
        for point in route.points:
            xs.append(point.x_m)
            ys.append(point.y_m)
    for item in specification.objects:
        if item.semantic_id not in _REACHABLE_FOOTPRINT_IDS:
            continue
        bounds = item.geometry.world_frame_bounds
        xs.extend((bounds.minimum.x_m, bounds.maximum.x_m))
        ys.extend((bounds.minimum.y_m, bounds.maximum.y_m))

    if not xs or not ys:
        raise ValueError("REACHABLE_TERRAIN_BOUNDS_NO_SOURCE_GEOMETRY")

    terrain = specification.terrain
    terrain_max_x_m = (
        terrain.origin_x_m
        + (len(terrain.height_samples) - 1) * terrain.horizontal_scale_m
    )
    terrain_max_y_m = (
        terrain.origin_y_m
        + (len(terrain.height_samples[0]) - 1) * terrain.horizontal_scale_m
    )

    return ReachableTerrainBounds(
        min_x_m=max(terrain.origin_x_m, min(xs) - margin_m),
        min_y_m=max(terrain.origin_y_m, min(ys) - margin_m),
        max_x_m=min(terrain_max_x_m, max(xs) + margin_m),
        max_y_m=min(terrain_max_y_m, max(ys) + margin_m),
    )
