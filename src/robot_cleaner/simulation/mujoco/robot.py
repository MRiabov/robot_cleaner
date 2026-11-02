"""Build the canonical P0 robot as a MuJoCo mechanism from the one URDF.

No MJCF is checked in: the URDF is the single robot description and everything
MuJoCo needs beyond it (free base, actuators, passive mast stiffness, compliant
brush, cameras, collision filtering) is added here at build time.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, radians, sin
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

from robot_cleaner.simulation.hardware_definition.brush import (
    BED_HALF_LENGTH_M,
    CURVED_FACE_TUFT_COLUMNS,
    CURVED_FACE_TUFT_ROWS,
    SIDE_FACE_TUFT_COLUMNS,
    BrushParameters,
)
from robot_cleaner.simulation.hardware_definition.mass_components import (
    CHASSIS_BODY,
    TANK_WATER_BODY,
    MassComponents,
    component_inertia_kg_m2,
    load_mass_components,
)
from robot_cleaner.simulation.mujoco.models import (
    CONTROL_TICK_S,
    DRIVE_VELOCITY_GAIN,
    DRIVEN_WHEEL_JOINTS,
    MAST_EXTENSION_JOINTS,
    PHYSICS_SUBSTEP_S,
    WHEEL_ACTUATOR_FORCE_N,
    WHEEL_JOINTS,
    BrushRepresentation,
    MastRepresentation,
    RobotBuildOptions,
)
from robot_cleaner.simulation.mujoco.native import native_mujoco

ROBOT_URDF_PATH = (
    Path(__file__).resolve().parents[1] / "hardware_definition" / "p0_robot.urdf"
)

# Outer-tube bending stiffness of the 50 mm by 48 mm pultruded tube.
_BEAM_EI_NM2 = 125.0e9 * np.pi / 64.0 * (0.050**4 - 0.048**4)
# The elevation joint's `0.18` and `1.047 rad` stops are the linear actuator's
# stroke ends. MuJoCo joint limits are soft by default, so a faulted or unpowered
# axis could follow gravity past them. A 2-substep reference and a near-rigid
# impedance keep each stop within a few hundredths of a radian under the
# preload's overturning moment without making the limit active in the working elevation band.
ELEVATION_STOP_SOLREF = [2.0 * PHYSICS_SUBSTEP_S, 1.0]
ELEVATION_STOP_SOLIMP = [0.999, 0.9999, 1.0e-6, 0.5, 2.0]
# A mechanical stop pair makes each end of the working elevation band a real
# support. The block rides the trunnion and the spheres the boom; only these
# pairs collide.
ELEVATION_STOP_CONTYPE = 4
ELEVATION_STOP_CONTACT_SOLREF = [2.0 * PHYSICS_SUBSTEP_S, 1.0]
ELEVATION_STOP_CONTACT_SOLIMP = [0.95, 0.99, 1.0e-3, 0.5, 2.0]
ELEVATION_STOP_BLOCK_POS = (0.228, 0.0, 0.237)
ELEVATION_STOP_BLOCK_SIZE = (0.010, 0.060, 0.020)
ELEVATION_STOP_SPHERE_POS = (0.050, 0.0, 0.200)
# The lower sphere meets the same block at the `0.18 rad` end of the
# working elevation band.
ELEVATION_LOWER_STOP_SPHERE_POS = (0.221, 0.0, 0.058)
ELEVATION_STOP_SPHERE_RADIUS = 0.020
# The tuft pair is the one contact the mechanism declares. The tip is hard
# against a pane and the tuft's slide is the compliance the acceptance bounds,
# so the contact needs a one-substep reference time to act as rigid at the 2 ms
# substep. The slide stop uses the same pair, or a loaded servo would push the
# tuft past its travel and the tip through the glass.
TUFT_CONTACT_SOLREF = [PHYSICS_SUBSTEP_S, 1.0]
TUFT_CONTACT_SOLIMP = [0.99, 0.999, 1.0e-4, 0.5, 2.0]
# The tuft spheres are the collision shapes; the visible brush is their envelope.
HIDDEN_GEOM_GROUP = 3
BRUSH_BED_RGBA = [0.10, 0.53, 0.49, 1.0]
BRUSH_CARRIER_RGBA = [0.06, 0.07, 0.09, 1.0]
# One URDF elastic station spans the 1.5 m boom in five steps.
_STATION_LENGTH_M = 1.25
_DAMPING_RATIO = 0.70

ROBOT_CONTYPE = 1
ROBOT_CONAFFINITY = 0
CHASSIS_IMU_FRAME = "chassis_imu"
CAMERA_BODIES = (
    ("front_chassis_camera", "front_camera"),
    ("rear_chassis_camera", "rear_camera"),
    ("elevated_camera", "elevated_camera"),
    ("cleaning_head_camera", "cleaning_head_camera"),
)


@dataclass(frozen=True)
class RobotBuild:
    """The built spec and the names a later binding resolves."""

    spec: ModuleType
    brush_tufts: int
    mast_representation: MastRepresentation


def build_robot_spec(
    options: RobotBuildOptions | None = None,
    *,
    brush: BrushParameters | None = None,
) -> RobotBuild:
    """Return a MuJoCo spec for the canonical robot."""
    mujoco = native_mujoco()
    settings = options or RobotBuildOptions()
    parameters = brush or BrushParameters()
    text = _urdf_text()
    spec = mujoco.MjSpec.from_string(text)
    _add_compiler_settings(spec)
    _add_free_base(spec)
    _apply_passive_mast(spec)
    _harden_elevation_stop(spec)
    if settings.mast_representation is MastRepresentation.REDUCED_BEAM:
        _replace_mast_with_reduced_beam(spec, settings.reduced_beam_segments)
    _filter_robot_collisions(spec)
    _round_wheel_contacts(spec)
    brush_tufts = (
        _add_tuft_brush(spec, parameters)
        if settings.brush_representation is BrushRepresentation.TUFT_ARRAY
        else 0
    )
    # The brush is a part of the head in every mode. A run without contact
    # physics still shows the mechanism it is reviewing.
    _add_brush_visual(spec, parameters)
    mass = load_mass_components()
    _add_outrigger_pads(spec, mass)
    _add_elevation_stop(spec)
    _apply_mass_components(spec, mass, settings.tank_fill_fraction)
    _add_actuators(spec, settings)
    _add_chassis_imu(spec)
    if settings.include_cameras:
        _add_cameras(spec)
    _configure_options(spec)
    return RobotBuild(
        spec=spec,
        brush_tufts=brush_tufts,
        mast_representation=settings.mast_representation,
    )


def _urdf_text() -> str:
    text = ROBOT_URDF_PATH.read_text(encoding="utf-8")
    if "<mujoco>" in text:
        raise ValueError("MUJOCO_ROBOT_SOURCE_ALREADY_HAS_MUJOCO_SETTINGS")
    return text.replace(
        '<robot name="robot_cleaner_p0">',
        '<robot name="robot_cleaner_p0">'
        "<mujoco>"
        '<compiler fusestatic="false" discardvisual="false" '
        'balanceinertia="true" angle="radian"/>'
        "</mujoco>",
    )


def _add_compiler_settings(spec: ModuleType) -> None:
    """The URDF's fixed root becomes a free base; fixed links stay separate."""
    spec.option.timestep = PHYSICS_SUBSTEP_S
    _ = CONTROL_TICK_S


def _add_free_base(spec: ModuleType) -> None:
    spec.body("chassis").add_freejoint(name="base")


def _apply_passive_mast(spec: ModuleType) -> None:
    """Give every URDF elastic station its EI/h stiffness and 2*zeta damping."""
    stiffness = _BEAM_EI_NM2 / _STATION_LENGTH_M
    for joint in spec.joints:
        if not joint.name.startswith("mast_elastic"):
            continue
        downstream_inertia = 6.0
        joint.stiffness = [stiffness, 0.0, 0.0]
        joint.damping = [
            2.0 * _DAMPING_RATIO * np.sqrt(stiffness * downstream_inertia),
            0.0,
            0.0,
        ]
        joint.armature = 1.0e-3


def _harden_elevation_stop(spec: ModuleType) -> None:
    """Make each elevation stroke end a support, not a soft suggestion.

    The URDF's `0.18` and `1.047 rad` limits are the linear actuator at the ends
    of its travel. The default limit impedance lets a sustained moment push the
    axis past them; these settings hold the preload's measured load at each stop
    while staying inactive everywhere in the working elevation band.
    """
    joint = spec.joint("mast_elevation")
    if joint is None:
        return
    joint.solref_limit = ELEVATION_STOP_SOLREF
    joint.solimp_limit = ELEVATION_STOP_SOLIMP


def _add_elevation_stop(spec: ModuleType) -> None:
    """Add the mechanical stop pairs at each end of the working elevation band.

    The actuator bottoms out at `0.18` and `1.047 rad`, and the joint limit
    alone is a soft constraint. The block on the trunnion and the two spheres on
    the boom meet at those angles, so each stop is a unilateral contact rather
    than a servo target. The pairs use their own contact bits: robot
    self-collision stays disabled and the stops cannot touch the scene.
    """
    mujoco = native_mujoco()
    trunnion = spec.body("mast_trunnion")
    boom = spec.body("mast_boom")
    if trunnion is None or boom is None:
        return
    trunnion.add_geom(
        name="elevation_stop_block",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=list(ELEVATION_STOP_BLOCK_SIZE),
        pos=list(ELEVATION_STOP_BLOCK_POS),
        contype=ELEVATION_STOP_CONTYPE,
        conaffinity=ELEVATION_STOP_CONTYPE,
        solref=ELEVATION_STOP_CONTACT_SOLREF,
        solimp=ELEVATION_STOP_CONTACT_SOLIMP,
    )
    for name, position in (
        ("elevation_stop_sphere", ELEVATION_STOP_SPHERE_POS),
        ("elevation_lower_stop_sphere", ELEVATION_LOWER_STOP_SPHERE_POS),
    ):
        boom.add_geom(
            name=name,
            type=mujoco.mjtGeom.mjGEOM_SPHERE,
            size=[ELEVATION_STOP_SPHERE_RADIUS, 0.0, 0.0],
            pos=list(position),
            contype=ELEVATION_STOP_CONTYPE,
            conaffinity=ELEVATION_STOP_CONTYPE,
            solref=ELEVATION_STOP_CONTACT_SOLREF,
            solimp=ELEVATION_STOP_CONTACT_SOLIMP,
        )


def _replace_mast_with_reduced_beam(spec: ModuleType, segments: int) -> None:
    """Build the accepted fixed-length 26-segment reduced beam.

    Each 0.25 m segment carries two orthogonal passive hinges with EI/h
    stiffness and 2*zeta*sqrt(k*J) damping. This representation is the
    compliance reference; the telescoping URDF sections remain the mechanism a
    cleaning run uses, because the beam has no extension axis.
    """
    mujoco = native_mujoco()
    parent = spec.body("mast_elastic_y_0")
    spec.delete(spec.body("mast_elastic_x_0"))
    segment_length = 0.25
    stiffness = _BEAM_EI_NM2 / segment_length
    radii = np.linspace(0.025, 0.013, segments)
    for index in range(segments):
        body = parent.add_body(
            name=f"beam_{index}",
            pos=[0.0, 0.0, 0.0 if index == 0 else segment_length],
        )
        body.mass = 1.5 / segments
        body.inertia = [1.0e-3, 1.0e-3, 1.0e-4]
        body.ipos = [0.0, 0.0, segment_length / 2.0]
        for axis, axis_name in (([0, 1, 0], "y"), ([1, 0, 0], "x")):
            joint = body.add_joint(
                name=f"beam_{axis_name}_{index}",
                type=mujoco.mjtJoint.mjJNT_HINGE,
                axis=axis,
            )
            joint.range = [-0.2, 0.2]
            joint.limited = 1
            downstream = (segments - index) * segment_length
            inertia = (1.5 * (segments - index) / segments + 0.5) * downstream**2 / 3.0
            joint.stiffness = [stiffness, 0.0, 0.0]
            joint.damping = [
                2.0 * _DAMPING_RATIO * np.sqrt(stiffness * inertia),
                0.0,
                0.0,
            ]
            joint.armature = 1.0e-3
        body.add_geom(
            type=mujoco.mjtGeom.mjGEOM_CAPSULE,
            fromto=[0.0, 0.0, 0.01, 0.0, 0.0, segment_length - 0.01],
            size=[float(radii[index]), 0.0, 0.0],
            contype=ROBOT_CONTYPE,
            conaffinity=ROBOT_CONAFFINITY,
        )
        parent = body
    head = parent.add_body(name="cleaning_head", pos=[0.0, 0.0, segment_length])
    head.mass = 0.5
    head.inertia = [0.001, 0.006, 0.006]
    head.add_geom(
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=[0.055, 0.21, 0.07],
        contype=ROBOT_CONTYPE,
        conaffinity=ROBOT_CONAFFINITY,
    )


def _filter_robot_collisions(spec: ModuleType) -> None:
    """The robot collides with the scene and never with itself.

    URDF visual geoms arrive in group 1 and collision geoms in group 0. A visual
    part that is made collidable is a second, coincident contact shape, so it
    multiplies every contact and its sensor reading. Only the declared collision
    geoms join the collision pass.
    """
    for geom in spec.geoms:
        collidable = geom.group == 0
        geom.contype = ROBOT_CONTYPE if collidable else 0
        geom.conaffinity = ROBOT_CONAFFINITY
        geom.friction = [1.0, 0.01, 0.001]
    # The head's collision box is a conservative bound on the rigid carrier, not
    # the head a reviewer should see: the visible head is the brush. Keep it
    # collidable and take it out of the rendered groups.
    head = spec.body("cleaning_head")
    if head is not None:
        for geom in head.geoms:
            if geom.group == 0:
                geom.group = HIDDEN_GEOM_GROUP


def _round_wheel_contacts(spec: ModuleType) -> None:
    """Replace each wheel's flat cylinder with a rounded tread ellipsoid.

    A cylinder touches the ground along a line across the tyre width. When the
    chassis yaws, that line scrubs sideways, and the scrub is a large resisting
    moment. The ellipsoid keeps the same radius and width but touches at a point,
    so the tread absorbs the yaw instead of the contact line. It is a simulation
    contact representation; the URDF keeps the cylindrical geometry the
    mechanism review describes.
    """
    mujoco = native_mujoco()
    for wheel in WHEEL_JOINTS:
        body = spec.body(wheel)
        for geom in body.geoms:
            if geom.group != 0 or geom.type != mujoco.mjtGeom.mjGEOM_CYLINDER:
                continue
            radius = float(geom.size[0])
            half_width = float(geom.size[1])
            geom.type = mujoco.mjtGeom.mjGEOM_ELLIPSOID
            geom.size = [radius, radius, half_width]


def _add_tuft_brush(spec: ModuleType, parameters: BrushParameters) -> int:
    """Add the compliant tuft array the brush requirements bound.

    The tips lie on a quarter cylinder: a `90` degree sector of radius
    `0.127 m` centred behind the head face, with the tufts standing `0.0762 m`
    radially off a `0.0508 m` carrier. Both flat sides of the sector carry tufts
    as well, so the tangent point stays on the bed as the mast pitches.
    Individual bristles are out of scope; one spring-mounted sphere stands for a
    tuft cluster, and its slide displacement is the compression
    ([hardware ADR 12](../../../../docs/hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)).
    The visible quarter cylinder is `_add_brush_visual`; this function adds only
    the collision and compliance bodies.
    """
    mujoco = native_mujoco()
    head = spec.body("cleaning_head")
    tuft_mass = 0.005
    # A tip at the head face keeps the reach the mechanism was measured with.
    tip_radius_m = parameters.tip_radius_m
    centre_x_m = parameters.brush_face_standoff_m - tip_radius_m
    half_angle_rad = radians(parameters.carrier_arc_deg) / 2.0
    tufts = 0
    for row, angle in enumerate(
        np.linspace(-half_angle_rad, half_angle_rad, CURVED_FACE_TUFT_ROWS)
    ):
        radial = (cos(float(angle)), 0.0, sin(float(angle)))
        for column, y_m in enumerate(
            np.linspace(-BED_HALF_LENGTH_M, BED_HALF_LENGTH_M, CURVED_FACE_TUFT_COLUMNS)
        ):
            tufts += _add_tuft(
                head,
                mujoco=mujoco,
                name=f"tuft_{row}_{column}",
                tip=[
                    centre_x_m + tip_radius_m * radial[0],
                    float(y_m),
                    tip_radius_m * radial[2],
                ],
                axis=list(radial),
                parameters=parameters,
                mass=tuft_mass,
            )
    # Each flat side of the sector carries a row that points along its own
    # normal, so a pane more than 45 degrees off the face still meets bristles.
    sides = (("upper", 1.0), ("lower", -1.0)) if parameters.side_face_tufts else ()
    for side, sign in sides:
        angle = sign * half_angle_rad
        radial = (cos(angle), 0.0, sin(angle))
        normal = (-sin(angle) * sign, 0.0, cos(angle) * sign)
        for column, y_m in enumerate(
            np.linspace(-BED_HALF_LENGTH_M, BED_HALF_LENGTH_M, SIDE_FACE_TUFT_COLUMNS)
        ):
            tufts += _add_tuft(
                head,
                mujoco=mujoco,
                name=f"tuft_side_{side}_{column}",
                tip=[
                    centre_x_m
                    + tip_radius_m * radial[0]
                    + parameters.bristle_length_m * normal[0],
                    float(y_m),
                    tip_radius_m * radial[2] + parameters.bristle_length_m * normal[2],
                ],
                axis=list(normal),
                parameters=parameters,
                mass=tuft_mass,
            )
    return tufts


def _add_tuft(
    head: Any,
    *,
    mujoco: ModuleType,
    name: str,
    tip: list[float],
    axis: list[float],
    parameters: BrushParameters,
    mass: float,
) -> int:
    """Add one spring-mounted tuft whose rest position is its tip."""
    body = head.add_body(name=name, pos=tip)
    body.mass = mass
    body.inertia = [1.0e-7, 1.0e-7, 1.0e-7]
    joint = body.add_joint(name=name, type=mujoco.mjtJoint.mjJNT_SLIDE, axis=axis)
    joint.range = [-parameters.tuft_slide_travel_m, 0.0]
    joint.limited = 1
    joint.solref_limit = TUFT_CONTACT_SOLREF
    joint.solimp_limit = TUFT_CONTACT_SOLIMP
    stiffness = parameters.tuft_stiffness_n_m
    joint.stiffness = [stiffness, 0.0, 0.0]
    joint.damping = [
        2.0 * parameters.tuft_damping_ratio * float(np.sqrt(stiffness * mass)),
        0.0,
        0.0,
    ]
    joint.armature = 1.0e-4
    body.add_geom(
        type=mujoco.mjtGeom.mjGEOM_SPHERE,
        size=[parameters.tuft_sphere_radius_m, 0.0, 0.0],
        # The tuft's outer face, not its centre, is the tip the bed declares.
        pos=[-parameters.tuft_sphere_radius_m * float(component) for component in axis],
        contype=ROBOT_CONTYPE,
        conaffinity=ROBOT_CONAFFINITY,
        priority=1,
        friction=[parameters.static_friction, 0.01, 0.001],
        solref=TUFT_CONTACT_SOLREF,
        solimp=TUFT_CONTACT_SOLIMP,
        group=HIDDEN_GEOM_GROUP,
    )
    return 1


def _add_brush_visual(spec: ModuleType, parameters: BrushParameters) -> None:
    """Draw the brush the head carries: a plastic quarter cylinder and its tufts.

    The carrier is the solid `90` degree sector of radius `root_radius_m`
    ([hardware ADR 12](../../../../docs/hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face));
    the tufts stand radially on its curved face and reach the `tip_radius_m`
    envelope. It is one quarter cylinder end-on, which is the shape of the real
    plastic body, not a box. The tuft spheres are the collision shapes and stay
    hidden, so the visible curved face is what the solver touches.
    """
    _add_brush_sector(
        spec,
        parameters,
        name="brush_carrier",
        inner_radius_m=0.0,
        outer_radius_m=parameters.root_radius_m,
        rgba=BRUSH_CARRIER_RGBA,
    )
    _add_brush_sector(
        spec,
        parameters,
        name="brush_bed",
        inner_radius_m=parameters.root_radius_m,
        outer_radius_m=parameters.tip_radius_m,
        rgba=BRUSH_BED_RGBA,
    )


def _add_brush_sector(
    spec: ModuleType,
    parameters: BrushParameters,
    *,
    name: str,
    inner_radius_m: float,
    outer_radius_m: float,
    rgba: list[float],
) -> None:
    """Add one extruded sector of the brush to the head as a visible mesh."""
    _add_brush_mesh(
        spec,
        name=name,
        vertices=_brush_sector_mesh(
            parameters,
            inner_radius_m=inner_radius_m,
            outer_radius_m=outer_radius_m,
        ),
        rgba=rgba,
    )


def _add_brush_mesh(
    spec: ModuleType,
    *,
    name: str,
    vertices: tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]],
    rgba: list[float],
) -> None:
    """Add one brush mesh and its visible geom to the cleaning head."""
    mujoco = native_mujoco()
    points, faces = vertices
    spec.add_mesh(
        name=name,
        uservert=[coordinate for point in points for coordinate in point],
        userface=[index for face in faces for index in face],
    )
    spec.body("cleaning_head").add_geom(
        name=name,
        type=mujoco.mjtGeom.mjGEOM_MESH,
        meshname=name,
        rgba=rgba,
        contype=0,
        conaffinity=0,
        group=1,
    )


def _brush_sector_mesh(
    parameters: BrushParameters,
    *,
    inner_radius_m: float,
    outer_radius_m: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Return one sector of the brush between two radii, extruded.

    The cross-section is the `carrier_arc_deg` sector whose radial extent runs
    from `inner_radius_m` to `outer_radius_m`, swept along the head's lateral
    axis. A zero inner radius is the solid carrier: the section closes at the
    axis instead of leaving a hole. The section is built counter-clockwise in
    `x`/`z` and every face is wound outward, because MuJoCo hides a mesh wound
    the other way and the brush then reads as the head box behind it.
    """
    centre_x_m = parameters.brush_face_standoff_m - parameters.tip_radius_m
    half_angle_rad = radians(parameters.carrier_arc_deg) / 2.0
    angles = np.linspace(-half_angle_rad, half_angle_rad, 17)
    outer = [
        (
            centre_x_m + outer_radius_m * cos(float(angle)),
            outer_radius_m * sin(float(angle)),
        )
        for angle in angles
    ]
    count = len(outer)
    if inner_radius_m <= 0.0:
        outline = outer + [(centre_x_m, 0.0)]
        axis = count
        section = [(axis, index, index + 1) for index in range(count - 1)]
    else:
        inner = [
            (
                centre_x_m + inner_radius_m * cos(float(angle)),
                inner_radius_m * sin(float(angle)),
            )
            for angle in angles
        ]
        outline = outer + inner[::-1]
        section = [
            face
            for index in range(count - 1)
            for face in (
                (index, index + 1, 2 * count - 2 - index),
                (index, 2 * count - 2 - index, 2 * count - 1 - index),
            )
        ]

    half_length_m = BED_HALF_LENGTH_M
    bottom = len(outline)
    vertices = [(x, -half_length_m, z) for x, z in outline] + [
        (x, half_length_m, z) for x, z in outline
    ]
    faces: list[tuple[int, int, int]] = []
    for a, b, c in section:
        # The -y cap keeps the counter-clockwise order; the +y cap reverses it.
        faces.append((a, b, c))
        faces.append((bottom + a, bottom + c, bottom + b))
    for index in range(bottom):
        following = (index + 1) % bottom
        faces.append((index, bottom + index, bottom + following))
        faces.append((index, bottom + following, following))
    return vertices, faces


def _add_actuators(spec: ModuleType, settings: RobotBuildOptions) -> None:
    """One velocity servo per driven wheel; the front casters stay passive."""
    mujoco = native_mujoco()

    for wheel in DRIVEN_WHEEL_JOINTS:
        actuator = spec.add_actuator(
            name=wheel, target=wheel, trntype=mujoco.mjtTrn.mjTRN_JOINT
        )
        actuator.set_to_velocity(kv=DRIVE_VELOCITY_GAIN)
        actuator.forcelimited = 1
        actuator.forcerange = [-WHEEL_ACTUATOR_FORCE_N, WHEEL_ACTUATOR_FORCE_N]

    _position_actuator(spec, "mast_yaw", kp=2000.0, force=100.0)
    _position_actuator(spec, "mast_elevation", kp=4000.0, force=400.0)
    _position_actuator(spec, "stabilizer_left", kp=2000.0, force=120.0)
    _position_actuator(spec, "stabilizer_right", kp=2000.0, force=120.0)
    _position_actuator(spec, "elevated_camera_extension", kp=2000.0, force=20.0)
    if settings.mast_representation is MastRepresentation.URDF_STATIONS:
        for joint, force in zip(
            MAST_EXTENSION_JOINTS, (200.0, 160.0, 120.0, 80.0), strict=True
        ):
            _position_actuator(spec, joint, kp=20000.0, force=force)


def _position_actuator(
    spec: ModuleType, joint_name: str, *, kp: float, force: float
) -> None:
    mujoco = native_mujoco()
    actuator = spec.add_actuator(
        name=joint_name, target=joint_name, trntype=mujoco.mjtTrn.mjTRN_JOINT
    )
    actuator.set_to_position(kp=kp, kv=0.1 * kp)
    actuator.forcelimited = 1
    actuator.forcerange = [-force, force]


def _add_outrigger_pads(spec: ModuleType, mass: MassComponents) -> None:
    """Give each outrigger a rubber support pad that reaches the wheel plane.

    The URDF's outrigger leg is a 0.3 m prismatic stroke angled down and outward,
    so its zero-thickness foot ellipse stops about 15 mm above the plane the
    wheels rest on. A 30 mm pad on the foot is the physical part that closes that
    gap; without it the deployed outrigger carries no load and the extended mast
    tips the chassis. The pad's mass and inertia come from the component list like
    every other part, and its spring/damper is sized from that mass.
    """
    mujoco = native_mujoco()
    for foot_name in ("stabilizer_left_foot", "stabilizer_right_foot"):
        foot = spec.body(foot_name)
        if foot is None:
            continue
        pad_name = f"{foot_name}_pad"
        pad_component = mass.components_by_id[pad_name]
        pad = foot.add_body(name=pad_name, pos=[0.0, 0.0, -0.05])
        joint = pad.add_joint(
            name=pad_name,
            type=mujoco.mjtJoint.mjJNT_SLIDE,
            axis=[0.0, 0.0, 1.0],
        )
        # Rest travel hangs the pad 40 mm below the leg; contact compresses it
        # and the spring supplies the support preload. A rigid pad cannot: the
        # position actuator walks the chassis up until the pad just touches and
        # then reads zero load.
        joint.range = [0.0, 0.07]
        joint.limited = 1
        joint.stiffness = [5000.0, 0.0, 0.0]
        joint.damping = [
            2.0 * 0.7 * float(np.sqrt(5000.0 * pad_component.mass_kg)),
            0.0,
            0.0,
        ]
        pad.add_geom(
            name=pad_name,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=[0.040, 0.040, 0.030],
            contype=ROBOT_CONTYPE,
            conaffinity=ROBOT_CONAFFINITY,
            friction=[0.9, 0.01, 0.001],
            margin=0.01,
            solref=[-200.0, -1.0],
        )


def _apply_mass_components(
    spec: ModuleType, mass: MassComponents, tank_fill_fraction: float
) -> None:
    """Place the machine's mass where the components say it is.

    A chassis-rigid component becomes a mass-only body fixed to the chassis. A
    component that names a moving body sets that body's mass and inertia, so the
    wheels, legs, feet, pads, and camera mast stay their own bodies. The tank
    water is the one variable mass: it rides the chassis at the tank shell's
    centre and weighs what the fill fraction says.
    """
    chassis = spec.body(CHASSIS_BODY)
    if chassis is None:
        raise ValueError("MASS_COMPONENTS_NEEDS_A_CHASSIS_BODY")
    for component in mass.chassis_components:
        mass_body = chassis.add_body(name=component.id, pos=list(component.center_m))
        # A body created here would otherwise take the position as its inertial
        # offset as well, doubling the lever arm; the body frame already sits at
        # the component's centre.
        mass_body.ipos = [0.0, 0.0, 0.0]
        _set_inertial(mass_body, component.mass_kg, component.inertia_kg_m2)
    for component in mass.body_components:
        body = spec.body(component.body)
        if body is None:
            raise ValueError(f"MASS_COMPONENT_BODY_NOT_FOUND: {component.body}")
        _set_inertial(body, component.mass_kg, component.inertia_kg_m2)
    if tank_fill_fraction <= 0.0 or mass.tank_capacity_kg <= 0.0:
        return
    tank = mass.tank_component
    if tank is None:
        raise ValueError("MASS_COMPONENTS_NEEDS_A_TANK_SHELL")
    water_mass_kg = mass.tank_capacity_kg * tank_fill_fraction
    water = chassis.add_body(name=TANK_WATER_BODY, pos=list(mass.tank_center_m))
    water.ipos = [0.0, 0.0, 0.0]
    _set_inertial(
        water,
        water_mass_kg,
        component_inertia_kg_m2(water_mass_kg, tank.shape, tank.size_m),
    )


def _set_inertial(body: Any, mass_kg: float, inertia_kg_m2: tuple[float, ...]) -> None:
    """Give a body one explicit mass and diagonal inertia.

    A URDF link arrives with a full-inertia matrix and a body created here does
    not, so the two representations are cleared and refilled in the order that
    leaves exactly one of them specified.
    """
    body.mass = mass_kg
    body.inertia = [0.0, 0.0, 0.0]
    body.fullinertia = [*inertia_kg_m2, 0.0, 0.0, 0.0]
    body.explicitinertial = True


def _add_chassis_imu(spec: ModuleType) -> None:
    """Mount the six-axis sensor that measures the chassis attitude (ADR 17).

    The sensor frame is rigid to the chassis at the frame origin, so the
    accelerometer reads the gravity direction in the chassis frame whatever the
    mast is doing.
    The two sensor axes are separate so the gyroscope's transient is available
    to the fusion and the accelerometer's steady reading is not its only input.
    """
    mujoco = native_mujoco()
    chassis = spec.body(CHASSIS_BODY)
    if chassis is None:
        return
    imu_frame = chassis.add_site(name=CHASSIS_IMU_FRAME, pos=[0.0, 0.0, 0.0])
    for name, sensor_type in (
        ("chassis_imu_accelerometer", mujoco.mjtSensor.mjSENS_ACCELEROMETER),
        ("chassis_imu_gyroscope", mujoco.mjtSensor.mjSENS_GYRO),
    ):
        sensor = spec.add_sensor(
            name=name,
            type=sensor_type,
            objtype=mujoco.mjtObj.mjOBJ_SITE,
            objname=imu_frame.name,
        )
        sensor.dim = 3


def _add_cameras(spec: ModuleType) -> None:
    for body_name, camera_name in CAMERA_BODIES:
        body = spec.body(body_name)
        if body is None:
            continue
        body.add_camera(name=camera_name, pos=[0.0, 0.0, 0.0], fovy=60.0)


def _configure_options(spec: ModuleType) -> None:
    mujoco = native_mujoco()
    spec.option.timestep = PHYSICS_SUBSTEP_S
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.iterations = 100
    spec.visual.global_.offwidth = 1280
    spec.visual.global_.offheight = 720


# The chassis anchor and the deployed-leg lock of the outriggers.
#
# A deployed leg is a strut (hardware ADR 14): the mast's support load passes
# through a locked screw into the chassis, and the deployment actuator only has
# to move an unloaded leg. The lock is one joint equality per leg, held at the
# extension captured when the deployment settles and released before a
# retraction. The chassis anchor is a separate weld to the world frame, used for
# mast operation.

# Hardware ADR 09 and 14: a deployed leg locks at the 0.24 m deployment
# interlock and carries its own support load.
OUTRIGGER_LOCK_INTERLOCK_M = 0.24
# The leg has settled once it moves less than this per tick; the servo overshoots
# slightly before it holds, so velocity alone is not a sufficient gate.
OUTRIGGER_LOCK_SETTLED_STEP_M = 0.0005
OUTRIGGER_LOCK_SETTLED_TICKS = 5
_OUTRIGGER_JOINTS = ("stabilizer_left", "stabilizer_right")


def add_outrigger_anchor(spec: Any) -> None:
    """Add an inactive world-frame-to-chassis weld for deployed outriggers.

    A deployed outrigger clamps the chassis to the ground. The URDF's spring feet
    cannot carry the mast's moment on their own, and a free base slides under the
    brush reaction. The weld is released for every drive actuator command, so it
    never becomes a way to move the base.
    """
    mujoco = native_mujoco()
    equality = spec.add_equality(type=mujoco.mjtEq.mjEQ_WELD, name="outrigger_anchor")
    equality.objtype = mujoco.mjtObj.mjOBJ_BODY
    equality.name1 = "chassis"
    equality.name2 = "world"
    equality.active = 0
    equality.solref = [0.004, 1.0]
    equality.solimp = [0.9, 0.95, 0.001, 0.5, 2.0]


def add_outrigger_locks(spec: Any) -> None:
    """Add one inactive joint equality per leg, the deployed lock of ADR 14."""
    mujoco = native_mujoco()
    for name in _OUTRIGGER_JOINTS:
        equality = spec.add_equality(type=mujoco.mjtEq.mjEQ_JOINT, name=f"{name}_lock")
        equality.objtype = mujoco.mjtObj.mjOBJ_JOINT
        equality.name1 = name
        equality.active = 0
        equality.solref = [0.004, 1.0]
        equality.solimp = [0.9, 0.95, 0.001, 0.5, 2.0]


class OutriggerLock:
    """Engage and release the deployed-leg lock of one compiled mechanism."""

    def __init__(self, mechanism: Any, data: Any) -> None:
        self._mechanism = mechanism
        self._data = data
        self._equality_ids = tuple(
            int(mechanism.equality(f"{name}_lock").id) for name in _OUTRIGGER_JOINTS
        )
        self._last_positions: tuple[float, float] | None = None
        self._still_ticks = 0

    @property
    def equality_ids(self) -> tuple[int, ...]:
        """Return the equality ids the lock toggles, in left/right order."""
        return self._equality_ids

    @property
    def engaged(self) -> bool:
        """Return whether both legs are locked."""
        return all(bool(self._data.eq_active[index]) for index in self._equality_ids)

    def set(self, engaged: bool) -> None:
        """Lock or release both legs without moving the machine.

        The equality's target is captured when it engages, so locking holds the
        leg where it is deployed rather than pulling it back to its spawn pose.
        """
        if engaged:
            self._capture()
        for equality_id in self._equality_ids:
            self._data.eq_active[equality_id] = 1 if engaged else 0
        if not engaged:
            self._last_positions = None
            self._still_ticks = 0

    def update(self, target_m: float) -> None:
        """Engage the lock once a deployment actuator command has settled.

        A leg whose target is below the interlock is being retracted, so the
        lock is released first; a leg that has stopped at a deployed target is a
        strut and locks. The gate is the measured extension, not the target, so
        the lock never freezes a leg part-way through its deployment.
        """
        if target_m < OUTRIGGER_LOCK_INTERLOCK_M:
            if self.engaged:
                self.set(False)
            return
        current: tuple[float, float] = (
            float(self._data.qpos[int(self._joint("stabilizer_left").qposadr[0])]),
            float(self._data.qpos[int(self._joint("stabilizer_right").qposadr[0])]),
        )
        previous = self._last_positions
        moved_m = (
            max(abs(now - before) for now, before in zip(current, previous))
            if previous is not None
            else float("inf")
        )
        self._last_positions = current
        self._still_ticks = (
            self._still_ticks + 1 if moved_m <= OUTRIGGER_LOCK_SETTLED_STEP_M else 0
        )
        settled = (
            min(current) >= OUTRIGGER_LOCK_INTERLOCK_M
            and self._still_ticks >= OUTRIGGER_LOCK_SETTLED_TICKS
        )
        if settled and not self.engaged:
            self.set(True)

    def _joint(self, name: str) -> Any:
        return self._mechanism.joint(name)

    def _capture(self) -> None:
        for name, equality_id in zip(
            _OUTRIGGER_JOINTS, self._equality_ids, strict=True
        ):
            joint = self._joint(name)
            self._mechanism.eq_data[equality_id][0] = float(
                self._data.qpos[int(joint.qposadr[0])]
            )
