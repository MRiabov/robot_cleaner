"""Turn one calibrated exposure into a carrier pose and a mast shape.

The chain is deliberately small. Every marker's ray is intersected with the
plane its station is on, which the joint feedback fixes; the difference from
where the rigid mast would stand is the lateral offset the beam carries. The
constellation is a rigid planar arrangement, so its pose is a homography about a
known plane rather than a search. Everything is refused by name when it cannot
meet the contract, and nothing is averaged into a bound the chain did not meet
([the ideal chain](../../../../../../docs/hardware/brush-pose.md#what-the-chain-assumes)).
"""

from __future__ import annotations

from math import degrees, isfinite, sqrt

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
# Two independent physical checks on the constellation's solve. The head is
# rigid to the last segment, so its up axis lies close to the commanded boom
# axis; the constellation's own radius bounds how much one centroid can turn it.
_MAXIMUM_HEAD_TILT_ERROR_RAD = 0.5235987755982988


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


def _homogeneous(rotation: np.ndarray, translation: np.ndarray) -> np.ndarray:
    transform = np.eye(4)
    transform[:3, :3] = rotation
    transform[:3, 3] = translation
    return transform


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


def _planar_pose(
    plane_points: np.ndarray, image_points: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return the camera-from-plane rotation and translation of a planar arrangement.

    `plane_points` are the arrangement's `(u, v)` in metres and `image_points`
    the measured centroids in dimensionless camera coordinates. The homography's
    first two columns are the plane's axes scaled by the depth, so the scale is
    fixed by their mean length and the third axis is their cross product.
    """
    rows: list[list[float]] = []
    right: list[float] = []
    for (u, v), (x, y) in zip(plane_points, image_points, strict=True):
        rows.append([u, v, 1.0, 0.0, 0.0, 0.0, -x * u, -x * v])
        right.append(x)
        rows.append([0.0, 0.0, 0.0, u, v, 1.0, -y * u, -y * v])
        right.append(y)
    solution = np.linalg.solve(
        np.asarray(rows, dtype=float), np.asarray(right, dtype=float)
    )
    homography = np.append(solution, 1.0).reshape(3, 3)
    first = homography[:, 0]
    second = homography[:, 1]
    scale = 2.0 / (float(np.linalg.norm(first)) + float(np.linalg.norm(second)))
    first, second, translation = scale * first, scale * second, scale * homography[:, 2]
    if translation[2] < 0.0:
        first, second, translation = -first, -second, -translation
    third = np.cross(first, second)
    approximate = np.column_stack((first, second, third))
    u_matrix, _, v_matrix = np.linalg.svd(approximate)
    correction = np.eye(3)
    correction[2, 2] = 1.0 if np.linalg.det(u_matrix @ v_matrix) >= 0.0 else -1.0
    return u_matrix @ correction @ v_matrix, translation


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
        origin = np.asarray(frame.camera_position_robot_m, dtype=float)
        axis = np.asarray(frame.reference.axis_robot, dtype=float)
        pivot = np.asarray(frame.reference.pivot_robot_m, dtype=float)
        centroid_angle = self.rig.intrinsics.centroid_pixel_fraction / min(
            self.rig.intrinsics.focal_length_px
        )
        offsets: list[np.ndarray] = []
        shape_bounds: list[float] = []
        for spec in self.rig.section_markers:
            station_axial = frame.reference.station_axial_m[spec.station_index]
            plane_point = pivot + axis * station_axial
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
            offsets.append(hit - plane_point)
            shape_bounds.append(
                self._range(origin, plane_point)
                * centroid_angle
                / max(abs(float(ray @ axis)), 0.2)
            )
        head_origin, head_rotation, residual, head_bound = self._solve_head(
            detections, camera_rotation, origin, axis, centroid_angle
        )
        if head_origin is None or head_rotation is None:
            return self._refused(BrushPoseRefusalReason.DEGENERATE_GEOMETRY, age=age)
        if float(head_rotation[:, 2] @ axis) < np.cos(_MAXIMUM_HEAD_TILT_ERROR_RAD):
            return self._refused(BrushPoseRefusalReason.DEGENERATE_GEOMETRY, age=age)
        rigid_tip = pivot + axis * frame.reference.tip_axial_m
        deflection = head_origin - rigid_tip
        # The constellation's radius is how much one centroid's error can turn
        # the pose, so the orientation bound follows the measured radius.
        positions = np.asarray(
            [marker.head_position_m for marker in self.rig.carrier_markers],
            dtype=float,
        )
        radius = float(np.linalg.norm(positions - positions.mean(axis=0), axis=1).max())
        position_bound = max(max(shape_bounds), head_bound, residual)
        orientation_bound = degrees(
            max(centroid_angle, position_bound / max(radius, 1.0e-3))
        )
        if (
            position_bound > self.contract.position_error_bound_m
            or orientation_bound > self.contract.orientation_error_bound_deg
            or float(np.linalg.norm(deflection)) > self.contract.maximum_deflection_m
        ):
            return self._refused(BrushPoseRefusalReason.OVER_BOUND, age=age)
        return BrushPoseEstimate(
            rig_revision=self.rig.revision,
            channel_state=ChannelState.AVAILABLE,
            captured_at_s=frame.captured_at_s,
            age_s=max(0.0, age),
            head_origin_robot_m=_tuple(head_origin),
            head_orientation_wxyz=rotation_to_quaternion(head_rotation),
            face_direction_robot=_tuple(_unit(head_rotation[:, 0])),
            lateral_direction_robot=_tuple(_unit(head_rotation[:, 1])),
            station_offsets_robot_m=tuple(_tuple(offset) for offset in offsets),
            tip_deflection_robot_m=_tuple(deflection),
            position_error_bound_m=position_bound,
            orientation_error_bound_deg=orientation_bound,
            residual_m=residual,
            source_set=(
                BrushPoseSource.SECTION_MARKERS,
                BrushPoseSource.CARRIER_CONSTELLATION,
                BrushPoseSource.JOINT_FEEDBACK,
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

    def _solve_head(
        self,
        detections: dict[str, MarkerDetection],
        robot_from_optical: np.ndarray,
        origin: np.ndarray,
        axis: np.ndarray,
        centroid_angle: float,
    ) -> tuple[np.ndarray | None, np.ndarray | None, float, float]:
        fx, fy = self.rig.intrinsics.focal_length_px
        cx, cy = self.rig.intrinsics.principal_point_px
        plane_points: list[tuple[float, float]] = []
        image_points: list[tuple[float, float]] = []
        pixels: list[tuple[float, float]] = []
        for marker in self.rig.carrier_markers:
            pixel = detections[marker.marker_id].pixel
            pixels.append(pixel)
            plane_points.append((marker.head_position_m[1], marker.head_position_m[2]))
            image_points.append(((pixel[0] - cx) / fx, (pixel[1] - cy) / fy))
        try:
            camera_from_plane_rotation, camera_from_plane_translation = _planar_pose(
                np.asarray(plane_points, dtype=float),
                np.asarray(image_points, dtype=float),
            )
        except ValueError:
            return None, None, 0.0, 0.0
        plane_origin_head = np.array([self.rig.constellation_plane_offset_m, 0.0, 0.0])
        head_from_plane = _homogeneous(
            np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]),
            plane_origin_head,
        )
        camera_from_plane = _homogeneous(
            camera_from_plane_rotation, camera_from_plane_translation
        )
        robot_from_optical_transform = _homogeneous(robot_from_optical, origin)
        # `head_from_plane` maps the plane's coordinates into the head frame, so
        # its inverse is what takes the measured plane pose back to the head.
        robot_from_head = (
            robot_from_optical_transform
            @ camera_from_plane
            @ np.linalg.inv(head_from_plane)
        )
        head_origin = robot_from_head[:3, 3]
        head_rotation = robot_from_head[:3, :3]
        residual_pixels = 0.0
        for marker, pixel in zip(self.rig.carrier_markers, pixels, strict=True):
            point = robot_from_head @ np.append(
                np.asarray(marker.head_position_m, dtype=float), 1.0
            )
            direction = _unit(robot_from_optical.T @ (point[:3] - origin))
            projected = (
                cx + fx * direction[0] / direction[2],
                cy + fy * direction[1] / direction[2],
            )
            residual_pixels = max(
                residual_pixels,
                sqrt((projected[0] - pixel[0]) ** 2 + (projected[1] - pixel[1]) ** 2),
            )
        distance = self._range(origin, head_origin)
        residual = residual_pixels * distance / min(fx, fy)
        head_bound = (
            distance
            * centroid_angle
            / max(abs(float(_unit(origin - head_origin) @ axis)), 0.2)
        )
        return head_origin, head_rotation, residual, head_bound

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
