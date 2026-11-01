"""Central support and elevation queries with repeatable results."""

from __future__ import annotations

from enum import StrEnum
from math import atan, sqrt
from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import OrientedBox, Vec3
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.infrastructure.geometry import SceneGeometry


class SupportReason(StrEnum):
    """Stable outcomes for central support and clearance queries."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    FLOATING = "FLOATING"
    EMBEDDED = "EMBEDDED"
    OUTSIDE_TERRAIN = "OUTSIDE_TERRAIN"


class SupportCandidate(BaseModel):
    """A geometry-only support candidate; semantic types are absent by design."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str
    geometry: SceneGeometry


class SupportQueryResult(BaseModel):
    """One queried supporting geometry and every numeric measurement used to select it."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_id: str | None = None
    coordinate: Vec3
    height_m: float | None = None
    normal: Vec3 | None = None
    grade_rad: float | None = None
    clearance_m: float | None = None
    tolerance_m: float = Field(gt=0.0)
    reason: SupportReason


class SupportQuery:
    """Choose the highest supporting geometry or terrain below a job site frame point."""

    def __init__(
        self,
        entries: Iterable[SupportCandidate],
        terrain: HeightFieldTerrain | None = None,
    ) -> None:
        self._entries = tuple(entries)
        self._terrain = terrain

    def query(self, coordinate: Vec3, tolerance_m: float = 0.02) -> SupportQueryResult:
        """Return the owning geometry, height/normal/grade, and clearance measurement."""
        candidates = [
            self._box_support_candidate(entry, coordinate) for entry in self._entries
        ]
        usable = [candidate for candidate in candidates if candidate is not None]
        if self._terrain is not None and self._inside_terrain(coordinate):
            usable.append(
                (
                    self._terrain.semantic_id,
                    self._terrain.height_at_m(coordinate.x_m, coordinate.y_m),
                    self._terrain_normal(coordinate),
                )
            )
        if not usable:
            return SupportQueryResult(
                coordinate=coordinate,
                tolerance_m=tolerance_m,
                reason=SupportReason.UNSUPPORTED,
            )
        below = [
            candidate
            for candidate in usable
            if candidate[1] <= coordinate.z_m + tolerance_m
        ]
        geometry_id, height_m, normal = (
            max(below, key=lambda item: item[1])
            if below
            else min(usable, key=lambda item: item[1])
        )
        clearance = coordinate.z_m - height_m
        reason = SupportReason.SUPPORTED
        if clearance > tolerance_m:
            reason = SupportReason.FLOATING
        elif clearance < -tolerance_m:
            reason = SupportReason.EMBEDDED
        return SupportQueryResult(
            geometry_id=geometry_id,
            coordinate=coordinate,
            height_m=height_m,
            normal=normal,
            grade_rad=atan(
                sqrt(normal.x_m**2 + normal.y_m**2) / max(normal.z_m, 1.0e-12)
            ),
            clearance_m=clearance,
            tolerance_m=tolerance_m,
            reason=reason,
        )

    def support_footprint(
        self, center: Vec3, radius_m: float, tolerance_m: float = 0.02
    ) -> tuple[SupportQueryResult, ...]:
        """Return conservative center/cardinal support results for a circular footprint."""
        return tuple(
            self.query(point, tolerance_m)
            for point in (
                center,
                Vec3(x_m=center.x_m + radius_m, y_m=center.y_m, z_m=center.z_m),
                Vec3(x_m=center.x_m - radius_m, y_m=center.y_m, z_m=center.z_m),
                Vec3(x_m=center.x_m, y_m=center.y_m + radius_m, z_m=center.z_m),
                Vec3(x_m=center.x_m, y_m=center.y_m - radius_m, z_m=center.z_m),
            )
        )

    def _box_support_candidate(
        self, entry: SupportCandidate, coordinate: Vec3
    ) -> tuple[str, float, Vec3] | None:
        if not isinstance(entry.geometry, OrientedBox):
            return None
        box = entry.geometry
        origin = box.transform.translation
        axes = tuple(
            _subtract(box.transform.apply(vector), origin)
            for vector in (
                Vec3(x_m=1.0, y_m=0.0, z_m=0.0),
                Vec3(x_m=0.0, y_m=1.0, z_m=0.0),
                Vec3(x_m=0.0, y_m=0.0, z_m=1.0),
            )
        )
        delta = _subtract(coordinate, origin)
        if (
            abs(_dot(delta, axes[0])) > box.size_x_m / 2.0
            or abs(_dot(delta, axes[1])) > box.size_y_m / 2.0
        ):
            return None
        normal = axes[2]
        if normal.z_m <= 1.0e-9:
            return None
        top = box.transform.apply(Vec3(x_m=0.0, y_m=0.0, z_m=box.size_z_m / 2.0))
        height = (
            top.z_m
            - (
                normal.x_m * (coordinate.x_m - top.x_m)
                + normal.y_m * (coordinate.y_m - top.y_m)
            )
            / normal.z_m
        )
        return (entry.geometry_id, height, normal)

    def _terrain_normal(self, coordinate: Vec3) -> Vec3:
        if self._terrain is None:
            raise RuntimeError("terrain normal requested without terrain")
        step = self._terrain.horizontal_scale_m
        left = self._terrain.height_at_m(coordinate.x_m - step, coordinate.y_m)
        right = self._terrain.height_at_m(coordinate.x_m + step, coordinate.y_m)
        down = self._terrain.height_at_m(coordinate.x_m, coordinate.y_m - step)
        up = self._terrain.height_at_m(coordinate.x_m, coordinate.y_m + step)
        vector = Vec3(
            x_m=-(right - left) / (2.0 * step), y_m=-(up - down) / (2.0 * step), z_m=1.0
        )
        length = sqrt(vector.x_m**2 + vector.y_m**2 + vector.z_m**2)
        return Vec3(
            x_m=vector.x_m / length, y_m=vector.y_m / length, z_m=vector.z_m / length
        )

    def _inside_terrain(self, coordinate: Vec3) -> bool:
        if self._terrain is None:
            return False
        width = len(self._terrain.height_samples) - 1
        depth = len(self._terrain.height_samples[0]) - 1
        return (
            self._terrain.origin_x_m
            <= coordinate.x_m
            <= self._terrain.origin_x_m + width * self._terrain.horizontal_scale_m
            and self._terrain.origin_y_m
            <= coordinate.y_m
            <= self._terrain.origin_y_m + depth * self._terrain.horizontal_scale_m
        )


def _subtract(first: Vec3, second: Vec3) -> Vec3:
    return Vec3(
        x_m=first.x_m - second.x_m,
        y_m=first.y_m - second.y_m,
        z_m=first.z_m - second.z_m,
    )


def _dot(first: Vec3, second: Vec3) -> float:
    return first.x_m * second.x_m + first.y_m * second.y_m + first.z_m * second.z_m
