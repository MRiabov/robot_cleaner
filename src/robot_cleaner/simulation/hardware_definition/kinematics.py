"""Repeatable mast inverse kinematics for the built URDF mechanism.

The mast is yaw about the chassis vertical, elevation in the yawed vertical
plane, and a prismatic telescope. The brush face sits a fixed distance along the
boom and a fixed offset perpendicular to it. The calibration is measured from
the compiled mechanism, so it follows the URDF rather than a second hand-maintained
copy of its dimensions.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, isfinite, sin

import numpy as np

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAST_ELEVATION_MAX_RAD,
    MAST_ELEVATION_MIN_RAD,
    MAST_EXTENSION_MAX_M,
    MAST_EXTENSION_MIN_M,
    MAST_YAW_MAX_RAD,
    MAST_YAW_MIN_RAD,
    MAXIMUM_MAST_ELEVATION_RADPS,
    MAXIMUM_MAST_EXTENSION_MPS,
    MAXIMUM_MAST_YAW_RADPS,
)

# A loaded position servo holds a little short of its setpoint. The gate opens
# on the section above once it is inside this distance, so ordinary gravity load
# does not stall the sequence at a handover.
MAST_SECTION_ARRIVAL_TOLERANCE_M = 0.005

# [runtime ADR 04] The applied mast pose may run at most this far ahead of the
# measured pose, per axis: `0.2 s` of travel at each axis's maximum rate.
MAST_LEAD_YAW_RAD = 0.2 * MAXIMUM_MAST_YAW_RADPS
MAST_LEAD_ELEVATION_RAD = 0.2 * MAXIMUM_MAST_ELEVATION_RADPS
MAST_LEAD_EXTENSION_M = 0.2 * MAXIMUM_MAST_EXTENSION_MPS

# A mast pose command is reached when the measured joints are within this
# distance of its setpoint. The extension bound is the telescope's measured
# standing error. The elevation bound is wider because the elevation actuator
# holds short of its setpoint under the head's moment: measured `0.023 rad` at
# `4.5 m` and `0.8 rad` elevation, against `0.004 m` in extension.
MAST_ARRIVAL_TOLERANCE_YAW_RAD = 0.005
MAST_ARRIVAL_TOLERANCE_ELEVATION_RAD = 0.03
MAST_ARRIVAL_TOLERANCE_EXTENSION_M = 0.005


def limit_mast_lead(
    next_value: float,
    previous: float,
    measured: float,
    *,
    lead: float,
) -> float:
    """Stop a mast value at its lead over measurement, never pulling it back.

    A value that is already beyond the lead is held rather than brought back
    toward the measurement, so a held mast does not follow gravity sag. An
    actuator command that reverses is never blocked, because reversing moves the value
    toward the measurement rather than away from it.
    """
    if not all(isfinite(value) for value in (next_value, previous, measured)):
        raise ValueError("mast actuator command values must be finite")
    if not isfinite(lead) or lead <= 0.0:
        raise ValueError("invalid mast actuator command lead")
    if next_value > previous:
        return min(next_value, max(previous, measured + lead))
    if next_value < previous:
        return max(next_value, min(previous, measured - lead))
    return next_value


def mast_extension_section_targets(
    total_m: float,
    *,
    section_count: int,
    section_stroke_m: float,
) -> tuple[float, ...]:
    """Split one semantic extension into per-section travel, base section first.

    The telescope is sequential, not linear: the topmost, thinnest, lightest
    section takes the first `section_stroke_m` of extension before the section
    below it moves, and so on down
    ([hardware ADR 11](../../../../docs/hardware/ADR.md#11-the-mast-extends-sequentially)).
    The returned tuple is ordered base to tip, matching the joint order in the
    description, so its last entry is the section that moves first.
    """
    if not isfinite(total_m) or section_count < 1 or section_stroke_m <= 0.0:
        raise ValueError("invalid mast extension split")
    if total_m < 0.0 or total_m > section_count * section_stroke_m + 1.0e-9:
        raise ValueError("extension is outside the telescope travel")
    targets: list[float] = []
    for index in range(section_count):
        sections_above = section_count - 1 - index
        travel = total_m - sections_above * section_stroke_m
        targets.append(min(max(travel, 0.0), section_stroke_m))
    return tuple(targets)


def sequence_mast_extension_sections(
    commanded: tuple[float, ...],
    measured: tuple[float, ...],
    held: tuple[float, ...],
    *,
    arrival_tolerance_m: float = MAST_SECTION_ARRIVAL_TOLERANCE_M,
) -> tuple[float, ...]:
    """Hold each section until every section above it has arrived.

    All three tuples are ordered base section first, as
    `mast_extension_section_targets` returns them. A section keeps its commanded
    travel while every section above it has reached its own setpoint. Once one
    section above is short, every section below holds `held`, which is the last
    travel those joints were commanded to, so a tip stopped by a blocker cannot
    spend the lower strokes. A section whose setpoint falls below its measured
    travel counts as arrived, so a retraction is never held.
    """
    count = len(commanded)
    if count < 1 or len(measured) != count or len(held) != count:
        raise ValueError("extension sections must be three equal-length tuples")
    if any(not isfinite(value) or value < 0.0 for value in (*commanded, *held)) or any(
        not isfinite(value) for value in measured
    ):
        raise ValueError("extension section targets must be finite and non-negative")
    if not isfinite(arrival_tolerance_m) or arrival_tolerance_m <= 0.0:
        raise ValueError("invalid mast section arrival tolerance")
    targets = list(commanded)
    arrived = True
    for index in range(count - 1, -1, -1):
        if not arrived:
            targets[index] = held[index]
        elif measured[index] < commanded[index] - arrival_tolerance_m:
            arrived = False
    return tuple(targets)


@dataclass(frozen=True)
class MastKinematics:
    """A measured description of where the brush face is for one base pose."""

    pivot_world_frame: tuple[float, float, float]
    chassis_rotation: tuple[tuple[float, float, float], ...]
    along_offset_m: float
    side_offset_m: float
    reference_extension_m: float
    # The turret axis the elevation pivot turns about. The pivot stands off
    # this axis on the built machine, so a yaw carries it around a circle
    # (simulation hardware-definition ADR 11).
    yaw_axis_point_world_frame: tuple[float, float, float]
    yaw_axis_direction_world_frame: tuple[float, float, float]
    reference_yaw_rad: float

    def pivot_at(self, yaw: float) -> np.ndarray:
        """Return the elevation pivot after the turret has yawed."""
        pivot = np.asarray(self.pivot_world_frame, dtype=float)
        angle = yaw - self.reference_yaw_rad
        if abs(angle) < 1.0e-12:
            return pivot
        anchor = np.asarray(self.yaw_axis_point_world_frame, dtype=float)
        axis = np.asarray(self.yaw_axis_direction_world_frame, dtype=float)
        return anchor + _rotate_about(pivot - anchor, axis, angle)

    def brush_point(self, yaw: float, elevation: float, extension: float) -> np.ndarray:
        """Return the brush face centre in the world frame."""
        rotation = np.asarray(self.chassis_rotation, dtype=float)
        along = self.along_offset_m + extension - self.reference_extension_m
        return (
            self.pivot_at(yaw)
            + along * _boom_axis(rotation, yaw, elevation)
            + self.side_offset_m * _boom_side(rotation, yaw, elevation)
        )

    def solve(
        self,
        target_world_frame: tuple[float, float, float],
        *,
        initial: tuple[float, float, float] | None = None,
        tolerance_m: float = 1.0e-4,
        maximum_iterations: int = 40,
    ) -> tuple[float, float, float]:
        """Solve yaw, elevation, and extension for one brush target.

        A damped Newton step with a finite-difference Jacobian is repeatable
        and needs no third-party optimiser. The result is clamped to the
        mechanism envelope, so an unreachable target returns the closest pose
        rather than a value the runtime would reject.
        """
        target = np.asarray(target_world_frame, dtype=float)
        if initial is not None:
            return self._solve_from(target, initial, tolerance_m, maximum_iterations)
        candidates = [
            self._solve_from(target, seed, tolerance_m, maximum_iterations)
            for seed in self._seed_poses(target)
        ]
        return min(
            candidates,
            key=lambda pose: float(np.linalg.norm(self.brush_point(*pose) - target)),
        )

    def _solve_from(
        self,
        target: np.ndarray,
        initial: tuple[float, float, float],
        tolerance_m: float,
        maximum_iterations: int,
    ) -> tuple[float, float, float]:
        yaw, elevation, extension = initial
        for _ in range(maximum_iterations):
            residual = self.brush_point(yaw, elevation, extension) - target
            if float(np.linalg.norm(residual)) <= tolerance_m:
                break
            jacobian = np.zeros((3, 3), dtype=float)
            step = 1.0e-4
            for column, delta in enumerate((step, step, step)):
                probe = [yaw, elevation, extension]
                probe[column] += delta
                jacobian[:, column] = (
                    self.brush_point(probe[0], probe[1], probe[2])
                    - self.brush_point(yaw, elevation, extension)
                ) / delta
            try:
                update = np.linalg.solve(jacobian, -residual)
            except np.linalg.LinAlgError:
                update = np.linalg.lstsq(jacobian, -residual, rcond=None)[0]
            yaw, elevation, extension = clamp_mast_pose(
                yaw + float(update[0]),
                elevation + float(update[1]),
                extension + float(update[2]),
            )
        return (yaw, elevation, extension)

    def _seed_poses(self, target: np.ndarray) -> tuple[tuple[float, float, float], ...]:
        """Return fixed Newton seeds across the elevation range.

        Starting only at the bearing angle puts the seed on the clamped elevation
        limit for a target low in a tall window, and the clamp then keeps it
        there. Several fixed seeds remove that edge dependence.

        The first seed is the straight-line estimate: the bearing, the elevation
        that points at the target, and the extension that makes the boom reach
        it. Without it a target high on a far window seeds every extension at
        its stop and the damped step converges onto a pose hundreds of
        millimetres off the target, which the executor would otherwise drive.
        """
        pivot = np.asarray(self.pivot_world_frame, dtype=float)
        rotation = np.asarray(self.chassis_rotation, dtype=float)
        local = rotation.T @ (target - pivot)
        yaw = float(np.arctan2(local[1], local[0]))
        yaw = max(MAST_YAW_MIN_RAD, min(MAST_YAW_MAX_RAD, yaw))
        horizontal = float(np.hypot(local[0], local[1]))
        vertical = float(local[2])
        reach_m = float(np.linalg.norm(local))
        aim = (
            yaw,
            max(
                MAST_ELEVATION_MIN_RAD,
                min(MAST_ELEVATION_MAX_RAD, float(np.arctan2(horizontal, vertical))),
            ),
            max(
                MAST_EXTENSION_MIN_M,
                min(
                    MAST_EXTENSION_MAX_M,
                    reach_m - self.along_offset_m + self.reference_extension_m,
                ),
            ),
        )
        seeds: list[tuple[float, float, float]] = [aim]
        for elevation in (0.10, 0.25, 0.40, 0.55):
            extension = min(
                MAST_EXTENSION_MAX_M,
                max(MAST_EXTENSION_MIN_M, horizontal / max(np.sin(elevation), 0.2)),
            )
            seeds.append((yaw, elevation, extension))
        return tuple(seeds)


def _rotate_about(vector: np.ndarray, axis: np.ndarray, angle_rad: float) -> np.ndarray:
    """Rotate a vector about an axis through the origin (Rodrigues)."""
    unit = axis / float(np.linalg.norm(axis))
    return (
        vector * cos(angle_rad)
        + np.cross(unit, vector) * sin(angle_rad)
        + unit * float(unit @ vector) * (1.0 - cos(angle_rad))
    )


def _boom_axis(rotation: np.ndarray, yaw: float, elevation: float) -> np.ndarray:
    local = np.array(
        [
            np.sin(elevation) * np.cos(yaw),
            np.sin(elevation) * np.sin(yaw),
            np.cos(elevation),
        ]
    )
    return rotation @ local


def _boom_side(rotation: np.ndarray, yaw: float, elevation: float) -> np.ndarray:
    local = np.array(
        [
            np.cos(elevation) * np.cos(yaw),
            np.cos(elevation) * np.sin(yaw),
            -np.sin(elevation),
        ]
    )
    return rotation @ local


def clamp_mast_pose(
    yaw: float, elevation: float, extension: float
) -> tuple[float, float, float]:
    return (
        max(MAST_YAW_MIN_RAD, min(MAST_YAW_MAX_RAD, yaw)),
        max(MAST_ELEVATION_MIN_RAD, min(MAST_ELEVATION_MAX_RAD, elevation)),
        max(MAST_EXTENSION_MIN_M, min(MAST_EXTENSION_MAX_M, extension)),
    )
