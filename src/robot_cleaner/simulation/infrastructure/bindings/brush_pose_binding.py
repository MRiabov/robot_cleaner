"""The ideal optical chain that feeds the brush-pose estimator.

The simulator knows where every marker is, so this adapter does what a real
camera would do and no more: it places the markers in the robot frame, projects
them through the calibrated home view, and hands the centroids to the estimator.
The detection chain's idealisation is deliberate - every marker is found, its
centroid is unbiased, and no reflection produces a false one - and it is the
assumption the channel's bounds are stated under
([brush pose](../../../../../docs/hardware/brush-pose.md#what-the-chain-assumes)).

Nothing here is a second copy of the estimator. A sensor that skipped the
projection would report simulator truth with extra steps; projecting first is
what keeps the pixel scale, the home view, and the station planes in the chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, hypot, radians, sin, tan
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from robot_cleaner.policy.features.cleaning.brush_pose.estimator import (
    BrushPoseEstimator,
    optical_rotation,
    rotation_from_yaw_pitch,
    rotation_to_quaternion,
)
from robot_cleaner.policy.features.cleaning.brush_pose.models import (
    BrushPoseCameraIntrinsics,
    BrushPoseContract,
    BrushPoseEstimate,
    BrushPoseFrame,
    BrushPoseRig,
    BrushPoseTiming,
    CarrierMarkerSpec,
    MarkerDetection,
    MastReference,
    SectionMarkerSpec,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    ChannelState,
)
from robot_cleaner.simulation.hardware_definition.brush import (
    BED_HALF_LENGTH_M,
    BrushParameters,
)
from robot_cleaner.simulation.models import (
    BrushCarrierPose,
    SimulationRuntimeStateSnapshot,
)

BRUSH_POSE_RIG_REVISION = "brush-pose-ideal-v2"
# A 1 MP sensor over the 60 degree lens the deflection derivation assumes. The
# derivation carries `0.1`, `0.3`, and `1.0 px`; the design case is `1.0 px`,
# because the 7 mm emitter covers one pixel at full reach
# ([the derivation](../../../../../scripts/numeric-derivation/hardware/brush_pose/derive.py)).
BRUSH_POSE_CAMERA_PIXELS = 1000
BRUSH_POSE_CAMERA_HORIZONTAL_FOV_RAD = radians(60.0)
BRUSH_POSE_CENTROID_PIXEL_FRACTION = 1.0
# The working elevation band the home view is calibrated across. The
# elevation is its middle, and the reach is the middle of the telescope's travel.
BRUSH_POSE_NOMINAL_ELEVATION_RAD = radians(55.0)
BRUSH_POSE_NOMINAL_REACH_M = 3.9
BRUSH_POSE_SECTION_FREQUENCIES_HZ = (631.0, 719.0, 827.0, 919.0)
BRUSH_POSE_CARRIER_FREQUENCIES_HZ = (233.0, 317.0, 449.0, 557.0)
# The constellation sits on the head's bottom face: four coplanar emitters
# spread across the brush, where the camera sees the plane nearly
# fronto-parallel. These are the housings' centres, which are the markers'
# datum; the lens companion is the emitting aperture.
BRUSH_POSE_CONSTELLATION_CORNERS_M = (
    (-0.12, 0.17, -0.045),
    (-0.12, -0.17, -0.045),
    (0.10, 0.17, -0.045),
    (0.10, -0.17, -0.045),
)
# The section markers sit on the section exits, offset to the side of the tube
# and just below the exit so they are not inside the overlap. The radii shrink
# with the tubes. The built robot passes the positions the URDF pins.
BRUSH_POSE_SECTION_MOUNTS_M = (
    (0.0565, 0.0, -0.020),
    (0.0465, 0.0, -0.020),
    (0.0390, 0.0, -0.020),
    (0.0315, 0.0, -0.020),
)


def ideal_brush_pose_rig(
    *,
    section_count: int,
    home_yaw_rad: float,
    home_pitch_rad: float,
    section_mount_offsets_m: tuple[
        tuple[float, float, float], ...
    ] = BRUSH_POSE_SECTION_MOUNTS_M,
    carrier_positions_m: tuple[
        tuple[float, float, float], ...
    ] = BRUSH_POSE_CONSTELLATION_CORNERS_M,
) -> BrushPoseRig:
    """Return the calibrated rig one machine carries, given its section count."""
    focal = (BRUSH_POSE_CAMERA_PIXELS / 2.0) / tan(
        BRUSH_POSE_CAMERA_HORIZONTAL_FOV_RAD / 2.0
    )
    return BrushPoseRig(
        revision=BRUSH_POSE_RIG_REVISION,
        intrinsics=BrushPoseCameraIntrinsics(
            width_px=BRUSH_POSE_CAMERA_PIXELS,
            height_px=BRUSH_POSE_CAMERA_PIXELS,
            focal_length_px=(focal, focal),
            principal_point_px=(
                BRUSH_POSE_CAMERA_PIXELS / 2.0,
                BRUSH_POSE_CAMERA_PIXELS / 2.0,
            ),
            centroid_pixel_fraction=BRUSH_POSE_CENTROID_PIXEL_FRACTION,
        ),
        section_markers=tuple(
            SectionMarkerSpec(
                marker_id=f"mast_section_{index + 1}",
                modulation_hz=BRUSH_POSE_SECTION_FREQUENCIES_HZ[index],
                station_index=index,
                mount_offset_station_m=section_mount_offsets_m[index],
            )
            for index in range(section_count)
        ),
        carrier_markers=tuple(
            CarrierMarkerSpec(
                marker_id=f"carrier_{index + 1}",
                modulation_hz=BRUSH_POSE_CARRIER_FREQUENCIES_HZ[index],
                head_position_m=position,
            )
            for index, position in enumerate(carrier_positions_m)
        ),
        home_yaw_rad=home_yaw_rad,
        home_pitch_rad=home_pitch_rad,
    )


class MechanismData(Protocol):
    """The compiled mechanism's arrays this sensor reads.

    It is a protocol rather than the simulator's own data type: the binding must
    not import the backend package, and the adapter passes the arrays it already
    exposes.
    """

    qpos: NDArray[np.float64]
    xpos: NDArray[np.float64]
    xmat: NDArray[np.float64]
    geom_xpos: NDArray[np.float64]


@dataclass(frozen=True)
class IdealBrushPoseSensor:
    """One machine's calibrated camera and markers, read from the simulator."""

    rig: BrushPoseRig
    estimator: BrushPoseEstimator
    timing: BrushPoseTiming
    section_marker_geom_ids: tuple[int, ...]
    head_marker_geom_ids: tuple[int, ...]
    slide_qpos_addresses: tuple[int, ...]
    first_station_axial_m: float
    head_body_id: int
    camera_body_id: int
    chassis_body_id: int
    pivot_body_id: int
    yaw_qpos_address: int
    elevation_qpos_address: int

    def read(
        self,
        *,
        data: MechanismData,
        chassis_rotation_scene: np.ndarray,
        now_s: float,
        captured_at_s: float,
    ) -> BrushPoseEstimate:
        """Return one estimate from the markers the simulator has at this step."""
        chassis_position = np.asarray(data.xpos[self.chassis_body_id], dtype=float)
        scene_from_robot = chassis_rotation_scene.T

        def in_robot(point: np.ndarray) -> np.ndarray:
            return scene_from_robot @ (point - chassis_position)

        pivot = in_robot(np.asarray(data.xpos[self.pivot_body_id], dtype=float))
        yaw = float(data.qpos[self.yaw_qpos_address])
        elevation = float(data.qpos[self.elevation_qpos_address])
        # The rigid reference is the commanded mast frame, so the elastic joints
        # are what the optical measurement is compared against, not part of the
        # reference itself.
        station_frame = _mast_rotation(yaw, elevation)
        # A prismatic joint at its retracted stop can read a fraction of a
        # millimetre short under solver compliance; travel is never negative.
        slides = [
            max(0.0, float(data.qpos[address])) for address in self.slide_qpos_addresses
        ]
        station_axial = [self.first_station_axial_m]
        for slide in slides[:-1]:
            station_axial.append(station_axial[-1] + slide)
        tip_axial = station_axial[-1] + slides[-1]
        reference = MastReference(
            pivot_robot_m=_tuple(pivot),
            station_frame_robot=(
                _tuple(station_frame[:, 0]),
                _tuple(station_frame[:, 1]),
                _tuple(station_frame[:, 2]),
            ),
            station_axial_m=tuple(station_axial),
            tip_axial_m=tip_axial,
        )
        camera_position = in_robot(
            np.asarray(data.xpos[self.camera_body_id], dtype=float)
        )
        # The head unit is the inertial source the channel takes as an input.
        head_rotation = scene_from_robot @ np.asarray(
            data.xmat[self.head_body_id], dtype=float
        ).reshape(3, 3)
        # The simulated housing is pinned to the calibrated home view, so its
        # measured direction is that view rather than the URDF body's unrotated
        # axis.
        camera_orientation = optical_rotation(
            rotation_from_yaw_pitch(self.rig.home_yaw_rad, self.rig.home_pitch_rad)
        )
        markers = {
            marker.marker_id: in_robot(np.asarray(data.geom_xpos[geom_id], dtype=float))
            for marker, geom_id in zip(
                self.rig.section_markers, self.section_marker_geom_ids, strict=True
            )
        }
        for marker, geom_id in zip(
            self.rig.carrier_markers, self.head_marker_geom_ids, strict=True
        ):
            markers[marker.marker_id] = in_robot(
                np.asarray(data.geom_xpos[geom_id], dtype=float)
            )
        detections: list[MarkerDetection] = []
        for marker in (*self.rig.section_markers, *self.rig.carrier_markers):
            point = markers.get(marker.marker_id)
            if point is None:
                continue
            detection = self._project(
                marker, point, camera_position, camera_orientation
            )
            if detection is not None:
                detections.append(detection)
        return self.estimator.estimate(
            BrushPoseFrame(
                reference=reference,
                camera_position_robot_m=_tuple(camera_position),
                camera_orientation_wxyz=rotation_to_quaternion(camera_orientation),
                head_orientation_wxyz=rotation_to_quaternion(head_rotation),
                detections=tuple(detections),
                captured_at_s=captured_at_s,
            ),
            now_s=now_s,
        )

    def _project(
        self,
        marker: SectionMarkerSpec | CarrierMarkerSpec,
        point: np.ndarray,
        camera_position: np.ndarray,
        camera_orientation: np.ndarray,
    ) -> MarkerDetection | None:
        """Project one marker, or drop it when it is behind the lens."""
        local = camera_orientation.T @ (point - camera_position)
        if local[2] <= 0.0:
            return None
        fx, fy = self.rig.intrinsics.focal_length_px
        cx, cy = self.rig.intrinsics.principal_point_px
        return MarkerDetection(
            marker_id=marker.marker_id,
            modulation_hz=marker.modulation_hz,
            pixel=(cx + fx * local[0] / local[2], cy + fy * local[1] / local[2]),
        )


def build_ideal_brush_pose_sensor(
    *,
    rig: BrushPoseRig,
    contract: BrushPoseContract,
    timing: BrushPoseTiming,
    section_marker_geom_ids: tuple[int, ...],
    head_marker_geom_ids: tuple[int, ...],
    slide_qpos_addresses: tuple[int, ...],
    first_station_axial_m: float,
    head_body_id: int,
    camera_body_id: int,
    chassis_body_id: int,
    pivot_body_id: int,
    yaw_qpos_address: int,
    elevation_qpos_address: int,
) -> IdealBrushPoseSensor:
    """Compose the sensor the backend reads once its camera and stations exist."""
    return IdealBrushPoseSensor(
        rig=rig,
        estimator=BrushPoseEstimator(rig, contract),
        timing=timing,
        section_marker_geom_ids=section_marker_geom_ids,
        head_marker_geom_ids=head_marker_geom_ids,
        slide_qpos_addresses=slide_qpos_addresses,
        first_station_axial_m=first_station_axial_m,
        head_body_id=head_body_id,
        camera_body_id=camera_body_id,
        chassis_body_id=chassis_body_id,
        pivot_body_id=pivot_body_id,
        yaw_qpos_address=yaw_qpos_address,
        elevation_qpos_address=elevation_qpos_address,
    )


def home_view_angles(
    *,
    camera_position_robot_m: tuple[float, float, float],
    pivot_robot_m: tuple[float, float, float],
) -> tuple[float, float]:
    """Return the yaw and pitch from the camera to the working elevation band.

    The view is calibrated once, at the nominal elevation and reach, and then
    held: a direction that follows the mast would be a transform that changes
    with it ([hardware ADR 27](../../../../../docs/hardware/ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home)).
    """
    camera = np.asarray(camera_position_robot_m, dtype=float)
    pivot = np.asarray(pivot_robot_m, dtype=float)
    target = pivot + BRUSH_POSE_NOMINAL_REACH_M * np.array(
        [
            cos(BRUSH_POSE_NOMINAL_ELEVATION_RAD),
            0.0,
            sin(BRUSH_POSE_NOMINAL_ELEVATION_RAD),
        ]
    )
    direction = target - camera
    return (
        atan2(float(direction[1]), float(direction[0])),
        atan2(float(direction[2]), hypot(float(direction[0]), float(direction[1]))),
    )


def _tuple(vector: np.ndarray) -> tuple[float, float, float]:
    return (float(vector[0]), float(vector[1]), float(vector[2]))


def _mast_rotation(yaw_rad: float, elevation_rad: float) -> np.ndarray:
    """Return the commanded mast frame: `x` radial, `y` lateral, `z` the axis."""
    cy, sy = cos(yaw_rad), sin(yaw_rad)
    ce, se = cos(elevation_rad), sin(elevation_rad)
    return np.array(
        [
            [cy * ce, -sy, cy * se],
            [sy * ce, cy, sy * se],
            [-se, 0.0, ce],
        ]
    )


@dataclass
class BrushPoseReader:
    """One machine's optical channel, held for the step it belongs to."""

    sensor: IdealBrushPoseSensor
    _cached_sequence_id: int | None = None
    _cached_estimate: BrushPoseEstimate | None = None
    _last_sample_at_s: float | None = None

    def read(
        self,
        *,
        data: MechanismData,
        chassis_rotation_scene: np.ndarray,
        sequence_id: int,
        now_s: float,
    ) -> BrushPoseEstimate:
        """Return the estimate for this step, at the camera's cadence.

        A new exposure is measured once per `update_period_s`; the ticks between
        two exposures read the estimate the camera actually delivered, which is
        what a 30 Hz sensor is.
        """
        if (
            self._cached_sequence_id == sequence_id
            and self._cached_estimate is not None
        ):
            return self._cached_estimate
        if (
            self._cached_estimate is not None
            and self._last_sample_at_s is not None
            and now_s - self._last_sample_at_s
            < self.sensor.timing.update_period_s - 1.0e-9
        ):
            self._cached_sequence_id = sequence_id
            return self._cached_estimate
        estimate = self.sensor.read(
            data=data,
            chassis_rotation_scene=chassis_rotation_scene,
            now_s=now_s,
            captured_at_s=max(0.0, now_s - self.sensor.timing.capture_latency_s),
        )
        self._cached_sequence_id = sequence_id
        self._cached_estimate = estimate
        self._last_sample_at_s = now_s
        return estimate

    def carrier_pose(
        self,
        *,
        estimate: BrushPoseEstimate,
        snapshot: SimulationRuntimeStateSnapshot,
        chassis_rotation_scene: np.ndarray,
        parameters: BrushParameters,
    ) -> BrushCarrierPose | None:
        """Return the carrier sector the estimate measured, in the scene frame."""
        if (
            estimate.channel_state is not ChannelState.AVAILABLE
            or estimate.head_origin_robot_m is None
            or estimate.face_direction_robot is None
            or estimate.lateral_direction_robot is None
        ):
            return None
        origin = chassis_rotation_scene @ np.asarray(
            estimate.head_origin_robot_m, dtype=float
        ) + np.asarray(snapshot.chassis_position_m, dtype=float)
        return carrier_pose_from_head(
            origin=origin,
            face=chassis_rotation_scene
            @ np.asarray(estimate.face_direction_robot, dtype=float),
            lateral=chassis_rotation_scene
            @ np.asarray(estimate.lateral_direction_robot, dtype=float),
            parameters=parameters,
        )


def build_brush_pose_reader(
    *,
    data: MechanismData,
    chassis_rotation_scene: np.ndarray,
    timing: BrushPoseTiming,
    contract: BrushPoseContract,
    section_marker_geom_ids: tuple[int, ...],
    section_mount_offsets_m: tuple[tuple[float, float, float], ...],
    head_marker_geom_ids: tuple[int, ...],
    carrier_positions_m: tuple[tuple[float, float, float], ...],
    slide_qpos_addresses: tuple[int, ...],
    first_station_axial_m: float,
    head_body_id: int,
    camera_body_id: int,
    chassis_body_id: int,
    pivot_body_id: int,
    yaw_qpos_address: int,
    elevation_qpos_address: int,
) -> BrushPoseReader | None:
    """Compose the reader from the camera and stations the built robot has."""
    if (
        camera_body_id < 0
        or len(section_marker_geom_ids) < 3
        or any(geom_id < 0 for geom_id in section_marker_geom_ids)
        or any(geom_id < 0 for geom_id in head_marker_geom_ids)
        or yaw_qpos_address < 0
        or elevation_qpos_address < 0
    ):
        return None
    chassis_position = np.asarray(data.xpos[chassis_body_id], dtype=float)
    camera_robot = chassis_rotation_scene.T @ (
        np.asarray(data.xpos[camera_body_id], dtype=float) - chassis_position
    )
    pivot_robot = chassis_rotation_scene.T @ (
        np.asarray(data.xpos[pivot_body_id], dtype=float) - chassis_position
    )
    home_yaw, home_pitch = home_view_angles(
        camera_position_robot_m=_tuple(camera_robot),
        pivot_robot_m=_tuple(pivot_robot),
    )
    rig = ideal_brush_pose_rig(
        section_count=len(section_marker_geom_ids),
        home_yaw_rad=home_yaw,
        home_pitch_rad=home_pitch,
        section_mount_offsets_m=section_mount_offsets_m,
        carrier_positions_m=carrier_positions_m,
    )
    sensor = build_ideal_brush_pose_sensor(
        rig=rig,
        contract=contract,
        timing=timing,
        section_marker_geom_ids=section_marker_geom_ids,
        head_marker_geom_ids=head_marker_geom_ids,
        slide_qpos_addresses=slide_qpos_addresses,
        first_station_axial_m=first_station_axial_m,
        head_body_id=head_body_id,
        camera_body_id=camera_body_id,
        chassis_body_id=chassis_body_id,
        pivot_body_id=pivot_body_id,
        yaw_qpos_address=yaw_qpos_address,
        elevation_qpos_address=elevation_qpos_address,
    )
    return BrushPoseReader(sensor=sensor)


def carrier_pose_from_head(
    *,
    origin: np.ndarray,
    face: np.ndarray,
    lateral: np.ndarray,
    parameters: BrushParameters,
) -> BrushCarrierPose:
    """Build the rigid carrier sector from a head pose and the brush parameters."""
    axis_point = (
        origin + (parameters.brush_face_standoff_m - parameters.tip_radius_m) * face
    )
    return BrushCarrierPose(
        axis_point=(
            float(axis_point[0]),
            float(axis_point[1]),
            float(axis_point[2]),
        ),
        axis_direction=(float(lateral[0]), float(lateral[1]), float(lateral[2])),
        face_direction=(float(face[0]), float(face[1]), float(face[2])),
        root_radius_m=parameters.root_radius_m,
        half_arc_rad=radians(parameters.carrier_arc_deg) / 2.0,
        half_length_m=BED_HALF_LENGTH_M,
    )
