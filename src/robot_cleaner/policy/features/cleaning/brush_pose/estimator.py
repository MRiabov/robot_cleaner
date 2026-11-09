"""Turn one calibrated exposure into a carrier position and a mast shape.

The chain is deliberately small. Every marker's ray is intersected with the
plane its station is on, which the joint feedback fixes; the difference from
where the rigid mast would stand is the lateral offset the beam carries. The
head orientation comes from the head inertial unit, so each carrier centroid is
a bearing and each marker a known offset: the head origin is a translation
least-squares solve, with no pose ambiguity to resolve
([ADR 29](../../../../../../docs/hardware/ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).
Everything is refused by name when it cannot meet the contract, and nothing is
averaged into a bound the chain did not meet
([the ideal chain](../../../../../../docs/hardware/brush-pose.md#what-the-chain-assumes)).
"""

from __future__ import annotations

from math import hypot, isfinite, radians, sin, sqrt

import numpy as np

from robot_cleaner.policy.features.cleaning.brush_pose.models import (
    BrushPoseCameraIntrinsics,
    BrushPoseContract,
    BrushPoseEstimate,
    BrushPoseFrame,
    BrushPoseRefusalReason,
    BrushPoseRig,
    BrushPoseSource,
    MarkerDetection,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)

_VECTOR_EPSILON = 1.0e-9
# The centroid is perturbed by a thousandth of a pixel to linearise the solve;
# the answer is a slope in metres per pixel, so the step is a scale, not a
# tuning option.
_CENTROID_PROBE_PX = 1.0e-3
# The bearing rows are near-collinear when the markers subtend a small angle and
# the depth along the line of sight is then set by noise rather than geometry.
# The bottom group conditions at about `30` even at full reach, so a thousand is
# a degeneration threshold rather than a tuned value.
_MAXIMUM_TRANSLATION_CONDITION = 1.0e3


def rotation_from_yaw_pitch(yaw_rad: float, pitch_rad: float) -> np.ndarray:
    """Return the robot-frame rotation of a housing aimed at a direction.

    The housing's `+X` is the lens, `+Z` is its up, and a positive pitch looks
    up, which is a rotation about `-Y`.
    """
    cy, sy = np.cos(yaw_rad), np.sin(yaw_rad)
    cp, sp = np.cos(pitch_rad), np.sin(pitch_rad)
    return np.array(
        [
            [cy * cp, -sy, -cy * sp],
            [sy * cp, cy, -sy * sp],
            [sp, 0.0, cp],
        ]
    )


def optical_rotation(robot_from_body: np.ndarray) -> np.ndarray:
    """Return the pinhole frame from a body frame: x right, y down, z forward.

    The housing's `+X` is the lens, `+Y` is its left, and `+Z` is its up, so the
    image axes are `-Y` and `-Z`.
    """
    return robot_from_body[:, [1, 2, 0]] * np.array([-1.0, -1.0, 1.0])


def rotation_to_quaternion(rotation: np.ndarray) -> tuple[float, float, float, float]:
    """Return a w-first quaternion for a proper rotation matrix."""
    trace = float(np.trace(rotation))
    if trace > 0.0:
        scale = sqrt(trace + 1.0) * 2.0
        quaternion = (
            0.25 * scale,
            (rotation[2, 1] - rotation[1, 2]) / scale,
            (rotation[0, 2] - rotation[2, 0]) / scale,
            (rotation[1, 0] - rotation[0, 1]) / scale,
        )
    else:
        index = int(np.argmax(np.diag(rotation)))
        if index == 0:
            scale = sqrt(1.0 + rotation[0, 0] - rotation[1, 1] - rotation[2, 2]) * 2.0
            quaternion = (
                (rotation[2, 1] - rotation[1, 2]) / scale,
                0.25 * scale,
                (rotation[0, 1] + rotation[1, 0]) / scale,
                (rotation[0, 2] + rotation[2, 0]) / scale,
            )
        elif index == 1:
            scale = sqrt(1.0 + rotation[1, 1] - rotation[0, 0] - rotation[2, 2]) * 2.0
            quaternion = (
                (rotation[0, 2] - rotation[2, 0]) / scale,
                (rotation[0, 1] + rotation[1, 0]) / scale,
                0.25 * scale,
                (rotation[1, 2] + rotation[2, 1]) / scale,
            )
        else:
            scale = sqrt(1.0 + rotation[2, 2] - rotation[0, 0] - rotation[1, 1]) * 2.0
            quaternion = (
                (rotation[1, 0] - rotation[0, 1]) / scale,
                (rotation[0, 2] + rotation[2, 0]) / scale,
                (rotation[1, 2] + rotation[2, 1]) / scale,
                0.25 * scale,
            )
    norm = sqrt(sum(value * value for value in quaternion))
    return (
        quaternion[0] / norm,
        quaternion[1] / norm,
        quaternion[2] / norm,
        quaternion[3] / norm,
    )


def quaternion_to_rotation(
    quaternion_wxyz: tuple[float, float, float, float],
) -> np.ndarray:
    """Return the rotation matrix a w-first quaternion describes."""
    w, x, y, z = quaternion_wxyz
    norm = sqrt(w * w + x * x + y * y + z * z)
    if norm <= _VECTOR_EPSILON or not isfinite(norm):
        raise ValueError("BRUSH_POSE_QUATERNION_INVALID")
    w, x, y, z = w / norm, x / norm, y / norm, z / norm
    return np.array(
        [
            [
                1.0 - 2.0 * (y * y + z * z),
                2.0 * (x * y - w * z),
                2.0 * (x * z + w * y),
            ],
            [
                2.0 * (x * y + w * z),
                1.0 - 2.0 * (x * x + z * z),
                2.0 * (y * z - w * x),
            ],
            [
                2.0 * (x * z - w * y),
                2.0 * (y * z + w * x),
                1.0 - 2.0 * (x * x + y * y),
            ],
        ]
    )


def _unit(vector: np.ndarray) -> np.ndarray:
    length = float(np.linalg.norm(vector))
    if length <= _VECTOR_EPSILON:
        raise ValueError("BRUSH_POSE_DIRECTION_DEGENERATE")
    return vector / length


def _skew(vector: np.ndarray) -> np.ndarray:
    return np.array(
        [
            [0.0, -vector[2], vector[1]],
            [vector[2], 0.0, -vector[0]],
            [-vector[1], vector[0], 0.0],
        ]
    )


def _unproject(
    pixel: tuple[float, float],
    robot_from_optical: np.ndarray,
    intrinsics: BrushPoseCameraIntrinsics,
) -> np.ndarray:
    """Return a unit ray in the robot frame from one centroid."""
    fx, fy = intrinsics.focal_length_px
    cx, cy = intrinsics.principal_point_px
    local = np.array([(pixel[0] - cx) / fx, (pixel[1] - cy) / fy, 1.0])
    return _unit(robot_from_optical @ local)


def _plane_hit(
    origin: np.ndarray,
    direction: np.ndarray,
    plane_point: np.ndarray,
    normal: np.ndarray,
) -> np.ndarray | None:
    """Return where a ray meets a plane, or `None` when it runs parallel."""
    axis_component = float(direction @ normal)
    if abs(axis_component) <= 1.0e-6:
        return None
    distance = float((plane_point - origin) @ normal) / axis_component
    if distance <= 0.0:
        return None
    return origin + distance * direction


class BrushPoseEstimator:
    """The estimator behind the channel, separate from the camera that feeds it."""

    def __init__(self, rig: BrushPoseRig, contract: BrushPoseContract) -> None:
        self.rig = rig
        self.contract = contract

    def estimate(self, frame: BrushPoseFrame, *, now_s: float) -> BrushPoseEstimate:
        """Return one estimate, or a named refusal with no measurement."""
        age = now_s - frame.captured_at_s
        if not isfinite(age) or age < -1.0e-6:
            return self._refused(BrushPoseRefusalReason.INVALID_CAPTURE)
        if age > self.contract.measurement_age_s:
            return self._refused(BrushPoseRefusalReason.STALE_MEASUREMENT, age=age)
        detections, refusal = self._resolve_detections(frame.detections)
        if refusal is not None:
            return self._refused(refusal, age=age)
        camera_rotation = quaternion_to_rotation(frame.camera_orientation_wxyz)
        head_rotation = quaternion_to_rotation(frame.head_orientation_wxyz)
        origin = np.asarray(frame.camera_position_robot_m, dtype=float)
        axis = np.asarray(frame.reference.axis_robot, dtype=float)
        pivot = np.asarray(frame.reference.pivot_robot_m, dtype=float)
        station_frame = np.asarray(frame.reference.station_frame_robot, dtype=float).T
        offsets: list[np.ndarray] = []
        for spec in self.rig.section_markers:
            station_axial = frame.reference.station_axial_m[spec.station_index]
            mount = station_frame @ np.asarray(spec.mount_offset_station_m, dtype=float)
            axial = float(mount @ axis)
            plane_point = pivot + axis * (station_axial + axial)
            ray = _unproject(
                detections[spec.marker_id].pixel,
                camera_rotation,
                self.rig.intrinsics,
            )
            hit = _plane_hit(origin, ray, plane_point, axis)
            if hit is None:
                return self._refused(
                    BrushPoseRefusalReason.DEGENERATE_GEOMETRY, age=age
                )
            offsets.append(hit - plane_point - (mount - axial * axis))
        head_origin = self._solve_translation(
            detections, camera_rotation, head_rotation, origin
        )
        if head_origin is None:
            return self._refused(BrushPoseRefusalReason.DEGENERATE_GEOMETRY, age=age)
        gap_sigma = self._translation_sigma(
            detections, camera_rotation, head_rotation, origin
        )
        positions = np.asarray(
            [marker.head_position_m for marker in self.rig.carrier_markers],
            dtype=float,
        )
        rotation_bias = float(np.linalg.norm(positions, axis=1).max()) * sin(
            radians(self.contract.orientation_error_bound_deg)
        )
        position_bound = hypot(gap_sigma, rotation_bias)
        rigid_tip = pivot + axis * frame.reference.tip_axial_m
        deflection = head_origin - rigid_tip
        if (
            position_bound > self.contract.position_error_bound_m
            or float(np.linalg.norm(deflection)) > self.contract.maximum_deflection_m
        ):
            return self._refused(BrushPoseRefusalReason.OVER_BOUND, age=age)
        return BrushPoseEstimate(
            rig_revision=self.rig.revision,
            channel_state=ChannelState.AVAILABLE,
            captured_at_s=frame.captured_at_s,
            age_s=max(0.0, age),
            head_origin_robot_m=_tuple(head_origin),
            head_orientation_wxyz=frame.head_orientation_wxyz,
            face_direction_robot=_tuple(_unit(head_rotation[:, 0])),
            lateral_direction_robot=_tuple(_unit(head_rotation[:, 1])),
            station_offsets_robot_m=tuple(_tuple(offset) for offset in offsets),
            tip_deflection_robot_m=_tuple(deflection),
            position_error_bound_m=position_bound,
            orientation_error_bound_deg=self.contract.orientation_error_bound_deg,
            residual_m=self._reprojection_residual(
                detections, camera_rotation, head_rotation, origin, head_origin
            ),
            source_set=(
                BrushPoseSource.SECTION_MARKERS,
                BrushPoseSource.CARRIER_CONSTELLATION,
                BrushPoseSource.JOINT_FEEDBACK,
                BrushPoseSource.HEAD_INERTIAL,
            ),
        )

    def _resolve_detections(
        self, detections: tuple[MarkerDetection, ...]
    ) -> tuple[dict[str, MarkerDetection], BrushPoseRefusalReason | None]:
        expected = {
            marker.marker_id: marker.modulation_hz
            for marker in (*self.rig.section_markers, *self.rig.carrier_markers)
        }
        found: dict[str, MarkerDetection] = {}
        for detection in detections:
            frequency = expected.get(detection.marker_id)
            if frequency is None or abs(detection.modulation_hz - frequency) > (
                0.01 * frequency
            ):
                return {}, BrushPoseRefusalReason.MARKER_IDENTITY_MISMATCH
            if detection.marker_id in found:
                return {}, BrushPoseRefusalReason.MARKER_IDENTITY_MISMATCH
            found[detection.marker_id] = detection
        if any(marker_id not in found for marker_id in expected):
            return {}, BrushPoseRefusalReason.MISSING_MARKER
        return found, None

    def _carrier_pixels(
        self, detections: dict[str, MarkerDetection]
    ) -> tuple[tuple[float, float], ...]:
        return tuple(
            detections[marker.marker_id].pixel for marker in self.rig.carrier_markers
        )

    def _solve_from_pixels(
        self,
        pixels: tuple[tuple[float, float], ...],
        robot_from_optical: np.ndarray,
        robot_from_head: np.ndarray,
        origin: np.ndarray,
    ) -> np.ndarray | None:
        """Return the head origin the carrier bearings agree on, or `None`.

        Cross-multiplying `origin + R p = range * ray` by the ray removes the
        unknown range and leaves a linear system in the origin alone. Four
        markers give twelve rows for three unknowns; the solve is refused when
        those rows are near-collinear, because the depth is then noise.
        """
        rays = [
            _unproject(pixel, robot_from_optical, self.rig.intrinsics)
            for pixel in pixels
        ]
        rows = np.vstack([_skew(ray) for ray in rays])
        right = np.concatenate(
            [
                _skew(ray)
                @ (origin - robot_from_head @ np.asarray(marker.head_position_m))
                for ray, marker in zip(rays, self.rig.carrier_markers, strict=True)
            ]
        )
        if not np.isfinite(rows).all() or not np.isfinite(right).all():
            return None
        if float(np.linalg.cond(rows)) > _MAXIMUM_TRANSLATION_CONDITION:
            return None
        solution, *_ = np.linalg.lstsq(rows, right, rcond=None)
        return solution

    def _solve_translation(
        self,
        detections: dict[str, MarkerDetection],
        robot_from_optical: np.ndarray,
        robot_from_head: np.ndarray,
        origin: np.ndarray,
    ) -> np.ndarray | None:
        return self._solve_from_pixels(
            self._carrier_pixels(detections),
            robot_from_optical,
            robot_from_head,
            origin,
        )

    def _translation_sigma(
        self,
        detections: dict[str, MarkerDetection],
        robot_from_optical: np.ndarray,
        robot_from_head: np.ndarray,
        origin: np.ndarray,
    ) -> float:
        """Return the gap direction's sigma for the solve, in metres.

        The gap is the head's face axis, so the translation covariance is
        projected onto it. The Jacobian is taken against centroid position, so
        the pixel-to-metre scale is the measured geometry's rather than a range
        assumed by the contract.
        """
        pixels = list(self._carrier_pixels(detections))
        base = self._solve_from_pixels(
            tuple(pixels), robot_from_optical, robot_from_head, origin
        )
        if base is None:
            return float("inf")
        jacobian = np.zeros((3, 2 * len(pixels)))
        for index in range(len(pixels)):
            for axis in (0, 1):
                moved = [list(pixel) for pixel in pixels]
                moved[index][axis] += _CENTROID_PROBE_PX
                shifted = self._solve_from_pixels(
                    tuple((pixel[0], pixel[1]) for pixel in moved),
                    robot_from_optical,
                    robot_from_head,
                    origin,
                )
                if shifted is None:
                    return float("inf")
                jacobian[:, 2 * index + axis] = (shifted - base) / _CENTROID_PROBE_PX
        covariance = (
            jacobian @ jacobian.T * self.rig.intrinsics.centroid_pixel_fraction**2
        )
        face = robot_from_head[:, 0]
        return float(np.sqrt(max(float(face @ covariance @ face), 0.0)))

    def _reprojection_residual(
        self,
        detections: dict[str, MarkerDetection],
        robot_from_optical: np.ndarray,
        robot_from_head: np.ndarray,
        origin: np.ndarray,
        head_origin: np.ndarray,
    ) -> float:
        """Return the worst carrier reprojection error, in metres at the head."""
        fx, fy = self.rig.intrinsics.focal_length_px
        cx, cy = self.rig.intrinsics.principal_point_px
        worst_px = 0.0
        for marker in self.rig.carrier_markers:
            point = head_origin + robot_from_head @ np.asarray(marker.head_position_m)
            local = robot_from_optical.T @ (point - origin)
            if local[2] <= _VECTOR_EPSILON:
                return float("inf")
            projected = (
                cx + fx * local[0] / local[2],
                cy + fy * local[1] / local[2],
            )
            pixel = detections[marker.marker_id].pixel
            worst_px = max(
                worst_px, hypot(projected[0] - pixel[0], projected[1] - pixel[1])
            )
        return worst_px * self._range(origin, head_origin) / min(fx, fy)

    def _refused(
        self,
        reason: BrushPoseRefusalReason,
        *,
        age: float | None = None,
    ) -> BrushPoseEstimate:
        refusal_channel_state = (
            ChannelState.STALE
            if reason is BrushPoseRefusalReason.STALE_MEASUREMENT
            else ChannelState.FAILED
        )
        return BrushPoseEstimate(
            rig_revision=self.rig.revision,
            channel_state=refusal_channel_state,
            reason=reason,
            age_s=None if age is None else max(0.0, age),
        )

    @staticmethod
    def _range(origin: np.ndarray, point: np.ndarray) -> float:
        return float(np.linalg.norm(point - origin))


def _tuple(vector: np.ndarray) -> tuple[float, float, float]:
    return (float(vector[0]), float(vector[1]), float(vector[2]))
