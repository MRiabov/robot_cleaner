"""Repeatable mast inverse kinematics for the built URDF mechanism.

The mast is yaw about the chassis vertical, elevation in the yawed vertical
plane, and a prismatic telescope. The brush face sits a fixed distance along the
boom and a fixed offset perpendicular to it. The calibration is measured from
the compiled mechanism, so it follows the URDF rather than a second hand-maintained
copy of its dimensions.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

import numpy as np
from numpy.typing import ArrayLike, NDArray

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
FloatArray = NDArray[np.float64]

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
    """A measured description of where the brush face is for one base pose.

    Every vector is a numpy array, and every pose method broadcasts: a scalar
    pose returns one `(3,)` point, `(N,)` arrays return `(N, 3)` points. The
    planner asks thousands of poses at once, so the batch is the primary form
    and a single pose is a batch of one.
    """

    pivot_world_frame: FloatArray
    chassis_rotation: FloatArray
    along_offset_m: float
    side_offset_m: float
    reference_extension_m: float
    # The turret axis the elevation pivot turns about. The pivot stands off
    # this axis on the built machine, so a yaw carries it around a circle
    # (simulation hardware-definition ADR 11).
    yaw_axis_point_world_frame: FloatArray
    yaw_axis_direction_world_frame: FloatArray
    reference_yaw_rad: float

    def pivot_at(self, yaw: ArrayLike) -> FloatArray:
        """Return the elevation pivot after the turret has yawed (Rodrigues)."""
        angle = np.asarray(yaw, dtype=float) - self.reference_yaw_rad
        unit = self.yaw_axis_direction_world_frame / float(
            np.linalg.norm(self.yaw_axis_direction_world_frame)
        )
        offset = self.pivot_world_frame - self.yaw_axis_point_world_frame
        cosine = np.cos(angle)[..., None]
        sine = np.sin(angle)[..., None]
        turned = self.yaw_axis_point_world_frame + (
            offset * cosine
            + np.cross(unit, offset) * sine
            + unit * float(unit @ offset) * (1.0 - cosine)
        )
        return np.where(
            (np.abs(angle) < 1.0e-12)[..., None], self.pivot_world_frame, turned
        )

    def brush_point(
        self, yaw: ArrayLike, elevation: ArrayLike, extension: ArrayLike
    ) -> FloatArray:
        """Return the brush face centre in the world frame."""
        along = self.along_offset_m + np.asarray(extension, dtype=float)
        along = (along - self.reference_extension_m)[..., None]
        return (
            self.pivot_at(yaw)
            + along * _boom_axis(self.chassis_rotation, yaw, elevation)
            + self.side_offset_m * _boom_side(self.chassis_rotation, yaw, elevation)
        )

    def solve(
        self,
        target_world_frame: ArrayLike,
        *,
        initial: tuple[float, float, float] | None = None,
        tolerance_m: float = 1.0e-4,
        maximum_iterations: int = 40,
    ) -> tuple[float, float, float]:
        """Solve yaw, elevation, and extension for one brush target."""
        pose = self.solve_many(
            np.asarray(target_world_frame, dtype=float).reshape(1, 3),
            initial=None if initial is None else np.asarray([initial], dtype=float),
            tolerance_m=tolerance_m,
            maximum_iterations=maximum_iterations,
        )[0]
        return (float(pose[0]), float(pose[1]), float(pose[2]))

    def solve_many(
        self,
        targets_world_frame: FloatArray,
        *,
        initial: FloatArray | None = None,
        tolerance_m: float = 1.0e-4,
        maximum_iterations: int = 40,
    ) -> FloatArray:
        """Solve `(N, 3)` brush targets into `(N, 3)` yaw, elevation, extension.

        A damped Newton step with a finite-difference Jacobian is repeatable
        and needs no third-party optimiser. The result is clamped to the
        mechanism envelope, so an unreachable target returns the closest pose
        rather than a value the runtime would reject. Without `initial` every
        target is solved from each of `_seed_poses` and keeps the pose that lands
        closest, the first seed winning a tie.
        """
        targets = np.asarray(targets_world_frame, dtype=float)
        if initial is not None:
            return self._newton(targets, initial, tolerance_m, maximum_iterations)
        seeds = self._seed_poses(targets)
        count, seed_count = seeds.shape[0], seeds.shape[1]
        poses = self._newton(
            np.repeat(targets, seed_count, axis=0),
            seeds.reshape(-1, 3),
            tolerance_m,
            maximum_iterations,
        ).reshape(count, seed_count, 3)
        misses = np.linalg.norm(
            self.brush_point(poses[..., 0], poses[..., 1], poses[..., 2])
            - targets[:, None, :],
            axis=-1,
        )
        return poses[np.arange(count), np.argmin(misses, axis=1)]

    def _newton(
        self,
        targets: FloatArray,
        initial: FloatArray,
        tolerance_m: float,
        maximum_iterations: int,
    ) -> FloatArray:
        """Run the clamped Newton iteration on every row until it settles.

        A row stops when it is inside the tolerance, or when the clamp returns
        the pose it started the step from: that pose is a fixed point, so
        further iterations would only repeat it.
        """
        poses = np.array(initial, dtype=float)
        active = np.arange(poses.shape[0])
        step = 1.0e-4
        for _ in range(maximum_iterations):
            current = poses[active]
            here = self.brush_point(current[:, 0], current[:, 1], current[:, 2])
            residual = here - targets[active]
            moving = np.linalg.norm(residual, axis=1) > tolerance_m
            active, current, here, residual = (
                active[moving],
                current[moving],
                here[moving],
                residual[moving],
            )
            if active.size == 0:
                break
            jacobian = np.empty((active.size, 3, 3), dtype=float)
            for column in range(3):
                probe = current.copy()
                probe[:, column] += step
                jacobian[:, :, column] = (
                    self.brush_point(probe[:, 0], probe[:, 1], probe[:, 2]) - here
                ) / step
            try:
                update = np.linalg.solve(jacobian, -residual[..., None])[..., 0]
            except np.linalg.LinAlgError:
                update = (np.linalg.pinv(jacobian) @ -residual[..., None])[..., 0]
            stepped = clamp_mast_poses(current + update)
            poses[active] = stepped
            active = active[np.any(stepped != current, axis=1)]
        return poses

    def _seed_poses(self, targets: FloatArray) -> FloatArray:
        """Return `(N, 5, 3)` fixed Newton seeds across the elevation range.

        Starting only at the bearing angle puts the seed on the clamped elevation
        limit for a target low in a tall window, and the clamp then keeps it
        there. Several fixed seeds remove that edge dependence.

        The first seed is the straight-line estimate: the bearing, the elevation
        that points at the target, and the extension that makes the boom reach
        it. Without it a target high on a far window seeds every extension at
        its stop and the damped step converges onto a pose hundreds of
        millimetres off the target, which the executor would otherwise drive.
        """
        local = (targets - self.pivot_world_frame) @ self.chassis_rotation
        yaw = np.clip(
            np.arctan2(local[:, 1], local[:, 0]), MAST_YAW_MIN_RAD, MAST_YAW_MAX_RAD
        )
        horizontal = np.hypot(local[:, 0], local[:, 1])
        aim = np.stack(
            [
                yaw,
                np.clip(
                    np.arctan2(horizontal, local[:, 2]),
                    MAST_ELEVATION_MIN_RAD,
                    MAST_ELEVATION_MAX_RAD,
                ),
                np.clip(
                    np.linalg.norm(local, axis=1)
                    - self.along_offset_m
                    + self.reference_extension_m,
                    MAST_EXTENSION_MIN_M,
                    MAST_EXTENSION_MAX_M,
                ),
            ],
            axis=-1,
        )
        seeds = [aim]
        for elevation in (0.10, 0.25, 0.40, 0.55):
            extension = np.clip(
                horizontal / max(np.sin(elevation), 0.2),
                MAST_EXTENSION_MIN_M,
                MAST_EXTENSION_MAX_M,
            )
            seeds.append(
                np.stack([yaw, np.full_like(yaw, elevation), extension], axis=-1)
            )
        return np.stack(seeds, axis=1)


def _boom_axis(
    rotation: FloatArray, yaw: ArrayLike, elevation: ArrayLike
) -> FloatArray:
    yaw, elevation = np.broadcast_arrays(
        np.asarray(yaw, dtype=float), np.asarray(elevation, dtype=float)
    )
    local = np.stack(
        [
            np.sin(elevation) * np.cos(yaw),
            np.sin(elevation) * np.sin(yaw),
            np.cos(elevation),
        ],
        axis=-1,
    )
    return local @ rotation.T


def _boom_side(
    rotation: FloatArray, yaw: ArrayLike, elevation: ArrayLike
) -> FloatArray:
    yaw, elevation = np.broadcast_arrays(
        np.asarray(yaw, dtype=float), np.asarray(elevation, dtype=float)
    )
    local = np.stack(
        [
            np.cos(elevation) * np.cos(yaw),
            np.cos(elevation) * np.sin(yaw),
            -np.sin(elevation),
        ],
        axis=-1,
    )
    return local @ rotation.T


_POSE_LOWER = np.array([MAST_YAW_MIN_RAD, MAST_ELEVATION_MIN_RAD, MAST_EXTENSION_MIN_M])
_POSE_UPPER = np.array([MAST_YAW_MAX_RAD, MAST_ELEVATION_MAX_RAD, MAST_EXTENSION_MAX_M])


def clamp_mast_poses(poses: FloatArray) -> FloatArray:
    """Clamp `(..., 3)` yaw, elevation, extension rows to the joint travel."""
    return np.clip(poses, _POSE_LOWER, _POSE_UPPER)
