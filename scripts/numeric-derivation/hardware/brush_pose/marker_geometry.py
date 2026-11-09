"""The camera, the head, and the two candidate marker groups at one working pose.

Backs the marker-geometry section of ``docs/hardware/brush-pose.md``. The
question is which face carries the head group and what centroid noise costs the
head position once the rotation is known. The answer is arithmetic over the
URDF's camera and mast chain and the marker positions this file states; the
translation covariance is the linear least-squares solve the channel specifies
([ADR 29](../../../../docs/hardware/ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose)).

The translation covariance here is the **direct head group** term. The four
section bearings are the second measurement: `_beam_fit` fits the stepped
cantilever's two load parameters, predicts the tip gap, and fuses it with the
direct term. The fused bound is at or below the direct one; the fit's covariance
is the sensor term and excludes the mechanism description's load distribution.

    uv run --locked python scripts/numeric-derivation/hardware/brush_pose/derive.py
"""

from __future__ import annotations

from math import acos, cos, degrees, radians, sin, tan
from typing import Final

import numpy as np

from hardware.brush_pose.models import (
    CAMERA_CENTROID_PIXEL_FRACTION,
    CAMERA_HORIZONTAL_FOV_RAD,
    CAMERA_HORIZONTAL_PIXELS,
    BeamFitRow,
    BeamFitSensitivity,
    ConstellationFace,
    ConstellationGeometry,
    MarkerGeometry,
    MarkerProjection,
    SpotGeometry,
    SpotRow,
    TranslationSolveGroup,
    TranslationSolveRow,
    TranslationSolveSensitivity,
)
from robot_cleaner.policy.features.cleaning.brush_pose.estimator import (
    optical_rotation,
    rotation_from_yaw_pitch,
)
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastParameters,
)
from robot_cleaner.simulation.infrastructure.bindings.brush_pose_binding import (
    home_view_angles,
)

# The robot frame, with the chassis origin at zero. The pivot is the elevation
# joint: chassis -> mast_yaw `(-0.15, 0, 0.075)` -> trunnion `(-0.12, 0, 0.06)`
# -> elevation `(0, 0, 0.18)`. The camera is the elevated housing with its mast
# retracted: sleeve `(0.1, 0.13, 0.075)` plus housing `(0, 0, 0.325)`.
PIVOT_ROBOT_M: Final = (-0.27, 0.0, 0.315)
CAMERA_POSITION_ROBOT_M: Final = (0.1, 0.13, 0.4)
# The working pose the geometry is quoted at: the seed-801 presentation.
WORKING_REACH_M: Final = 3.0
WORKING_ELEVATION_RAD: Final = 0.8
# The emitting aperture of one pod's lens, from the URDF's `_lens` cylinder.
# The housing is `10 mm`; the lens is the part that emits.
EMITTER_DIAMETER_M: Final = 0.007

# The current head group: four pods on the rear face, `x = -0.035 m`, with one
# corner asymmetric in `y` to break the planar correspondence's symmetry.
REAR_FACE_MARKERS_M: Final = (
    ("head_1", (-0.035, 0.07, 0.06)),
    ("head_2", (-0.035, -0.07, 0.06)),
    ("head_3", (-0.035, 0.07, -0.05)),
    ("head_4", (-0.035, -0.04, -0.05)),
)
# The selected group: four pods on the bottom face, `z = -0.045 m`, spread
# across the brush's length and the head's depth.
BOTTOM_FACE_MARKERS_M: Final = (
    ("head_1", (-0.12, 0.17, -0.045)),
    ("head_2", (-0.12, -0.17, -0.045)),
    ("head_3", (0.10, 0.17, -0.045)),
    ("head_4", (0.10, -0.17, -0.045)),
)

# The mast cannot be shorter than its contracted 1.5 m, so the first row is the
# contracted pose, not a smaller reach.
SOLVE_RANGES_M: Final = (1.5, 3.0, 5.0, 6.5)
SOLVE_CENTROID_PX: Final = (0.1, 0.3, 1.0)
# The relative camera-to-head rotation the inertial units supply. A `0.5`
# degree error moves a `0.2 m` marker offset by `1.7 mm`, which is the bias the
# translation solve inherits.
ROTATION_ERROR_RAD: Final = radians(0.5)


def _focal_length_px() -> float:
    return (CAMERA_HORIZONTAL_PIXELS / 2.0) / tan(CAMERA_HORIZONTAL_FOV_RAD / 2.0)


def _head_rotation(elevation_rad: float) -> np.ndarray:
    axis = np.array([sin(elevation_rad), 0.0, cos(elevation_rad)])
    face = np.array([cos(elevation_rad), 0.0, -sin(elevation_rad)])
    lateral = np.cross(axis, face)
    return np.column_stack((face, lateral, axis))


def _head_origin(reach_m: float, elevation_rad: float) -> np.ndarray:
    axis = np.array([sin(elevation_rad), 0.0, cos(elevation_rad)])
    return np.asarray(PIVOT_ROBOT_M) + axis * reach_m


def _project(
    point: np.ndarray,
    camera_position: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> tuple[float, float]:
    local = robot_from_optical.T @ (point - camera_position)
    centre = CAMERA_HORIZONTAL_PIXELS / 2.0
    return (
        centre + focal_px * local[0] / local[2],
        centre + focal_px * local[1] / local[2],
    )


def _constellation(
    *,
    face: ConstellationFace,
    markers: tuple[tuple[str, tuple[float, float, float]], ...],
    normal_head: np.ndarray,
    head_origin: np.ndarray,
    head_rotation: np.ndarray,
    camera_position: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> ConstellationGeometry:
    points = [
        head_origin + head_rotation @ np.asarray(position) for _, position in markers
    ]
    pixels = [
        _project(point, camera_position, robot_from_optical, focal_px)
        for point in points
    ]
    view = head_origin - camera_position
    view = view / float(np.linalg.norm(view))
    normal_robot = head_rotation @ normal_head
    incidence = degrees(acos(min(1.0, abs(float(view @ normal_robot)))))
    spread = max(
        float(np.hypot(first[0] - second[0], first[1] - second[1]))
        for index, first in enumerate(pixels)
        for second in pixels[index + 1 :]
    )
    return ConstellationGeometry(
        face=face,
        plane_normal_head=(
            float(normal_head[0]),
            float(normal_head[1]),
            float(normal_head[2]),
        ),
        incidence_deg=incidence,
        image_spread_px=spread,
        markers=tuple(
            MarkerProjection(marker_id=marker_id, head_position_m=position, pixel=pixel)
            for (marker_id, position), pixel in zip(markers, pixels, strict=True)
        ),
    )


def _skew(vector: np.ndarray) -> np.ndarray:
    return np.array(
        [
            [0.0, -vector[2], vector[1]],
            [vector[2], 0.0, -vector[0]],
            [-vector[1], vector[0], 0.0],
        ]
    )


def _bearings(pixels: np.ndarray, focal_px: float) -> np.ndarray:
    centre = CAMERA_HORIZONTAL_PIXELS / 2.0
    rays = np.column_stack(
        (
            (pixels[:, 0] - centre) / focal_px,
            (pixels[:, 1] - centre) / focal_px,
            np.ones(len(pixels)),
        )
    )
    return rays / np.linalg.norm(rays, axis=1, keepdims=True)


def _translation_estimate(
    pixels: np.ndarray,
    offsets: np.ndarray,
    head_rotation: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> np.ndarray:
    """Return the optical-frame head origin from the marker bearings.

    Cross-multiplying `t + R p = s ray` by `ray` removes the unknown depth and
    leaves two linear equations in `t` per marker. The rotation `R` is the
    inertial units' input, so this is a translation solve and has no pose
    ambiguity.
    """
    head_from_optical = robot_from_optical.T @ head_rotation
    rows = [_skew(ray) for ray in _bearings(pixels, focal_px)]
    right = [
        -skew @ (head_from_optical @ offset)
        for skew, offset in zip(rows, offsets, strict=True)
    ]
    solution, *_ = np.linalg.lstsq(np.vstack(rows), np.concatenate(right), rcond=None)
    return solution


def _translation_jacobian(
    pixels: np.ndarray,
    offsets: np.ndarray,
    head_rotation: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> np.ndarray:
    """Return `d(t)/d(pixel)` for the linearised covariance."""
    base = _translation_estimate(
        pixels, offsets, head_rotation, robot_from_optical, focal_px
    )
    jacobian = np.zeros((3, 2 * len(offsets)))
    step_px = 1.0e-3
    for index in range(len(offsets)):
        for axis in (0, 1):
            perturbed = np.array(pixels, dtype=float, copy=True)
            perturbed[index, axis] += step_px
            moved = _translation_estimate(
                perturbed, offsets, head_rotation, robot_from_optical, focal_px
            )
            jacobian[:, 2 * index + axis] = (moved - base) / step_px
    return jacobian


def _translation_rows(
    markers: tuple[tuple[str, tuple[float, float, float]], ...],
    head_rotation: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> tuple[TranslationSolveRow, ...]:
    """Return the translation covariance for each range and centroid noise."""
    rows: list[TranslationSolveRow] = []
    offsets = np.asarray([position for _, position in markers], dtype=float)
    head_from_optical = head_rotation.T @ robot_from_optical
    for reach in SOLVE_RANGES_M:
        head_origin = _head_origin(reach, WORKING_ELEVATION_RAD)
        pixels = np.asarray(
            [
                _project(
                    head_origin + head_rotation @ offset,
                    np.asarray(CAMERA_POSITION_ROBOT_M),
                    robot_from_optical,
                    focal_px,
                )
                for offset in offsets
            ]
        )
        jacobian = _translation_jacobian(
            pixels, offsets, head_rotation, robot_from_optical, focal_px
        )
        covariance = jacobian @ jacobian.T * CAMERA_CENTROID_PIXEL_FRACTION**2
        translated = head_from_optical @ covariance @ head_from_optical.T
        sigma = np.sqrt(np.clip(np.diag(translated), 0.0, None)) * 1000.0
        condition = float(
            np.linalg.cond(
                np.vstack([_skew(ray) for ray in _bearings(pixels, focal_px)])
            )
        )
        for centroid_px in SOLVE_CENTROID_PX:
            scale = centroid_px / CAMERA_CENTROID_PIXEL_FRACTION
            rows.append(
                TranslationSolveRow(
                    range_m=reach,
                    centroid_px=centroid_px,
                    gap_sigma_mm=float(sigma[0] * scale),
                    lateral_sigma_mm=float(sigma[1] * scale),
                    along_pane_sigma_mm=float(sigma[2] * scale),
                    condition_number=condition,
                )
            )
    return tuple(rows)


def _beam_curvature(
    parameters: ElasticMastParameters, extension_m: float, slices: int = 2048
) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Return the stepped-cantilever curvature per unit tip and uniform load."""
    length = parameters.contracted_length_m + extension_m
    step = length / slices
    axial = (np.arange(slices) + 0.5) * step
    rigidity = np.asarray(
        [parameters.bending_rigidity_at(float(x), extension_m) for x in axial]
    )
    return (
        axial,
        step,
        (length - axial) / rigidity,
        0.5 * (length - axial) ** 2 / rigidity,
    )


def _beam_shape(
    axial: np.ndarray,
    step: float,
    curvature: np.ndarray,
    queries: tuple[float, ...],
) -> np.ndarray:
    """Integrate `w'' = M/EI` twice from the fixed root."""
    return np.asarray(
        [
            step * float(np.sum(np.clip(x - axial, 0.0, None) * curvature))
            for x in queries
        ]
    )


def _beam_fit(
    bottom_rows: tuple[TranslationSolveRow, ...],
    head_rotation: np.ndarray,
) -> BeamFitSensitivity:
    """Fit the two load parameters from the four section bearings.

    The section markers sample the cantilever's lateral deflection at their
    stations. A tip load and a uniform load span the static shape, so four
    stations over-determine two parameters and predict the tip. The predicted
    tip gap is fused with the head group's direct gap; both observe the same
    quantity and they are independent measurements.
    """
    parameters = ElasticMastParameters()
    axis = head_rotation[:, 2]
    camera = np.asarray(CAMERA_POSITION_ROBOT_M)
    focal = _focal_length_px()
    rows: list[BeamFitRow] = []
    for reach in SOLVE_RANGES_M:
        extension = reach - parameters.contracted_length_m
        if extension <= 0.0:
            # The contracted mast stacks the section exits, so the stations
            # coincide and the two load parameters are not separable. The head
            # group still measures the head; the shape adds nothing there.
            continue
        station_axial = tuple(
            parameters.contracted_length_m + extension * index / 4.0
            for index in range(4)
        )
        tip_axial = parameters.contracted_length_m + extension
        axial, step, tip_curvature, uniform_curvature = _beam_curvature(
            parameters, extension
        )
        queries = (*station_axial, tip_axial)
        tip_shape = _beam_shape(axial, step, tip_curvature, queries)
        uniform_shape = _beam_shape(axial, step, uniform_curvature, queries)
        leverage: list[float] = []
        for station in station_axial:
            relative = np.asarray(PIVOT_ROBOT_M) + axis * station - camera
            distance = float(np.linalg.norm(relative))
            cosine = max(abs(float(relative / distance @ axis)), 0.2)
            leverage.append(distance / cosine)
        design = np.column_stack((tip_shape[:4], uniform_shape[:4]))
        tip = np.array([tip_shape[4], uniform_shape[4]])
        for centroid_px in SOLVE_CENTROID_PX:
            sigma = np.asarray(leverage) * centroid_px / focal
            covariance = np.linalg.inv(design.T @ np.diag(1.0 / sigma**2) @ design)
            shape_sigma = float(np.sqrt(tip @ covariance @ tip))
            head_row = next(
                row
                for row in bottom_rows
                if row.range_m == reach and row.centroid_px == centroid_px
            )
            head_sigma = head_row.gap_sigma_mm / 1000.0
            fused = 1.0 / float(np.sqrt(1.0 / shape_sigma**2 + 1.0 / head_sigma**2))
            rows.append(
                BeamFitRow(
                    range_m=reach,
                    centroid_px=centroid_px,
                    shape_gap_sigma_mm=shape_sigma * 1000.0,
                    head_gap_sigma_mm=head_sigma * 1000.0,
                    fused_gap_sigma_mm=fused * 1000.0,
                )
            )
    return BeamFitSensitivity(station_count=4, parameter_count=2, rows=tuple(rows))


def _translation_group(
    face: ConstellationFace,
    markers: tuple[tuple[str, tuple[float, float, float]], ...],
    head_rotation: np.ndarray,
    robot_from_optical: np.ndarray,
    focal_px: float,
) -> TranslationSolveGroup:
    offsets = np.asarray([position for _, position in markers], dtype=float)
    span = np.ptp(offsets, axis=0)
    return TranslationSolveGroup(
        face=face,
        group_span_x_m=float(span[0]),
        group_span_y_m=float(span[1]),
        rotation_bias_mm=(
            ROTATION_ERROR_RAD * float(np.linalg.norm(offsets, axis=1).max()) * 1000.0
        ),
        rows=_translation_rows(markers, head_rotation, robot_from_optical, focal_px),
    )


def _spot_geometry() -> SpotGeometry:
    """Return the emitter's image diameter, which sets the sampling limit."""
    camera = np.asarray(CAMERA_POSITION_ROBOT_M)
    focal = _focal_length_px()
    rows = []
    for reach in SOLVE_RANGES_M:
        head = _head_origin(reach, WORKING_ELEVATION_RAD)
        distance = float(np.linalg.norm(head - camera))
        rows.append(
            SpotRow(
                reach_m=reach,
                camera_range_m=distance,
                spot_diameter_px=EMITTER_DIAMETER_M * focal / distance,
            )
        )
    return SpotGeometry(
        emitter_diameter_m=EMITTER_DIAMETER_M,
        focal_length_px=focal,
        pixel_angle_rad=CAMERA_HORIZONTAL_FOV_RAD / CAMERA_HORIZONTAL_PIXELS,
        rows=tuple(rows),
    )


def marker_geometry() -> MarkerGeometry:
    """Return the two candidate groups and the translation sensitivity."""
    focal = _focal_length_px()
    camera = np.asarray(CAMERA_POSITION_ROBOT_M)
    head_origin = _head_origin(WORKING_REACH_M, WORKING_ELEVATION_RAD)
    head_rotation = _head_rotation(WORKING_ELEVATION_RAD)
    yaw, pitch = home_view_angles(
        camera_position_robot_m=CAMERA_POSITION_ROBOT_M, pivot_robot_m=PIVOT_ROBOT_M
    )
    robot_from_optical = optical_rotation(rotation_from_yaw_pitch(yaw, pitch))

    rear = _constellation(
        face=ConstellationFace.REAR,
        markers=REAR_FACE_MARKERS_M,
        normal_head=np.array([1.0, 0.0, 0.0]),
        head_origin=head_origin,
        head_rotation=head_rotation,
        camera_position=camera,
        robot_from_optical=robot_from_optical,
        focal_px=focal,
    )
    bottom = _constellation(
        face=ConstellationFace.BOTTOM,
        markers=BOTTOM_FACE_MARKERS_M,
        normal_head=np.array([0.0, 0.0, -1.0]),
        head_origin=head_origin,
        head_rotation=head_rotation,
        camera_position=camera,
        robot_from_optical=robot_from_optical,
        focal_px=focal,
    )
    rear_group = _translation_group(
        ConstellationFace.REAR,
        REAR_FACE_MARKERS_M,
        head_rotation,
        robot_from_optical,
        focal,
    )
    bottom_group = _translation_group(
        ConstellationFace.BOTTOM,
        BOTTOM_FACE_MARKERS_M,
        head_rotation,
        robot_from_optical,
        focal,
    )
    return MarkerGeometry(
        camera_position_robot_m=CAMERA_POSITION_ROBOT_M,
        pivot_robot_m=PIVOT_ROBOT_M,
        reach_m=WORKING_REACH_M,
        elevation_rad=WORKING_ELEVATION_RAD,
        home_yaw_rad=yaw,
        home_pitch_rad=pitch,
        rear_face=rear,
        bottom_face=bottom,
        spot=_spot_geometry(),
        translation=TranslationSolveSensitivity(
            rotation_error_deg=degrees(ROTATION_ERROR_RAD),
            groups=(rear_group, bottom_group),
        ),
        beam_fit=_beam_fit(bottom_group.rows, head_rotation),
    )
