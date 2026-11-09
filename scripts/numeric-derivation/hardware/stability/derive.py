"""Measure the outrigger stance and write the cached result.

Backs `docs/hardware/stability.md`. The question is what deploying the legs to
the support pose does to the machine, and how much mount height removes it.

Run it after the leg geometry, the pad spring, the mount height, or the
component masses change.

    uv run --locked python scripts/numeric-derivation/hardware/stability/derive.py \
        --stability-parameters <the gate's parameter file>
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

NUMERIC_DERIVATION_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(NUMERIC_DERIVATION_ROOT))

from hardware.stability.models import (  # noqa: E402
    BUILT_MOUNT_RAISE_M,
    CHASSIS_HALF_HEIGHT_M,
    FLOATING_Z_M,
    LEGACY_MOUNT_Z_M,
    PAD_HALF_HEIGHT_M,
    SEED,
    SETTLE_TICKS,
    SPAWN_Z_M,
    STANCE_EXTENSIONS_M,
    SUPPORT_POSE_M,
    OutriggerStanceResults,
    StanceRow,
    StanceSweep,
)
from robot_cleaner.runtime.features.stability.evaluator import (  # noqa: E402
    load_stability_parameters,
)
from robot_cleaner.simulation.hardware_definition.mass_components import (  # noqa: E402
    TANK_WATER_BODY,
    MassComponents,
    load_mass_components,
)
from robot_cleaner.simulation.models import ActuatorId  # noqa: E402
from robot_cleaner.simulation.mujoco.backend import (  # noqa: E402
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.native import native_mujoco  # noqa: E402


@dataclass(frozen=True)
class FreeGeometry:
    """Where the pad would sit with nothing under it."""

    contact_extension_m: float
    pad_drop_at_support_m: float
    pad_x_at_contact_m: float
    pad_x_at_support_m: float
    front_wheel_x_m: float


def build(z_m: float, stabilizer_m: float) -> MuJoCoBackend:
    """Build the backend on the flat scene at one spawn pose."""
    return build_mujoco_backend(
        seed=SEED,
        spawn=MuJoCoSpawn(x_m=0.0, y_m=0.0, z_m=z_m, stabilizer_m=stabilizer_m),
    )


def body_centre(mechanism: Any, data: Any, body_id: int) -> np.ndarray:
    """Return one body's centre of mass in the world frame."""
    rotation = data.xmat[body_id].reshape(3, 3)
    return data.xpos[body_id] + rotation @ mechanism.body_ipos[body_id]


def lump(mechanism: Any, data: Any, body_ids: list[int]) -> tuple[float, np.ndarray]:
    """Return the mass and centre of a set of bodies."""
    mass = 0.0
    moment = np.zeros(3)
    for body_id in body_ids:
        body_mass = float(mechanism.body_mass[body_id])
        mass += body_mass
        moment += body_mass * body_centre(mechanism, data, body_id)
    return mass, moment / mass if mass else np.zeros(3)


def apply_mount_raise(mechanism: Any, raise_m: float) -> None:
    """Move both leg mounts up the chassis frame by the raise."""
    for name in ("stabilizer_left_leg", "stabilizer_right_leg"):
        mechanism.body_pos[int(mechanism.body(name).id)][2] += raise_m


def check_built_mount_raise(mechanism: Any) -> None:
    """Fail loudly if the built legs do not carry ADR 16's mount raise."""
    expected_z_m = LEGACY_MOUNT_Z_M + BUILT_MOUNT_RAISE_M
    for name in ("stabilizer_left_leg", "stabilizer_right_leg"):
        built_z_m = float(mechanism.body_pos[int(mechanism.body(name).id)][2])
        if abs(built_z_m - expected_z_m) > 1.0e-4:
            raise ValueError(
                "BUILT_MOUNT_DOES_NOT_CARRY_ADR_16: "
                f"{name} at {built_z_m:+.4f} m, expected {expected_z_m:+.4f} m"
            )


def check_mass_components(backend: MuJoCoBackend, components: MassComponents) -> None:
    """Fail loudly if the built chassis does not carry the declared mass.

    The mechanism places one mass body per chassis-rigid component, so this
    compares what compiled against what the file declares. It replaces the
    derivation that used to overwrite the chassis to match the study: a build
    that already carries the mass is left alone, and one that drifts is a
    failure, not a silent correction.
    """
    mujoco = native_mujoco()
    mechanism, data = backend.mechanism, backend.data
    mujoco.mj_forward(mechanism, data)
    chassis = int(mechanism.body("chassis").id)
    rotation = np.asarray(data.xmat[chassis], dtype=float).reshape(3, 3)
    origin = np.asarray(data.xpos[chassis], dtype=float)
    built_mass = 0.0
    moment = np.zeros(3)
    for component in components.chassis_components:
        body_id = int(mechanism.body(component.id).id)
        body_mass = float(mechanism.body_mass[body_id])
        centre = np.asarray(data.xpos[body_id], dtype=float) + np.asarray(
            data.xmat[body_id], dtype=float
        ).reshape(3, 3) @ np.asarray(mechanism.body_ipos[body_id], dtype=float)
        built_mass += body_mass
        moment += body_mass * (rotation.T @ (centre - origin))
    expected_mass = sum(item.mass_kg for item in components.chassis_components)
    drift_kg = built_mass - expected_mass
    drift_m = float(
        np.linalg.norm(moment / built_mass - np.asarray(components.chassis_center_m))
    )
    if abs(drift_kg) > 1.0e-6 or drift_m > 1.0e-6:
        raise ValueError(
            "BUILT_CHASSIS_DOES_NOT_MATCH_MASS_COMPONENTS: "
            f"{drift_kg:+.3f} kg and {drift_m * 1000:+.1f} mm"
        )
    mast = int(mechanism.body("mast_yaw_base").id)
    base_mass = float(np.sum(mechanism.body_mass)) - float(
        mechanism.body_subtreemass[mast]
    )
    expected_base = components.base_mass_kg + float(
        mechanism.body_mass[int(mechanism.body(TANK_WATER_BODY).id)]
    )
    if abs(base_mass - expected_base) > 1.0e-6:
        raise ValueError(
            "BUILT_BASE_DOES_NOT_MATCH_MASS_COMPONENTS: "
            f"{base_mass:.3f} kg against {expected_base:.3f} kg"
        )


def built_base_mass_kg(components: MassComponents) -> float:
    """Return the built base mass after checking it against the components."""
    backend = build(SPAWN_Z_M, 0.0)
    try:
        check_mass_components(backend, components)
        mechanism = backend.mechanism
        mast = int(mechanism.body("mast_yaw_base").id)
        return float(np.sum(mechanism.body_mass)) - float(
            mechanism.body_subtreemass[mast]
        )
    finally:
        backend.close()


def free_geometry(stowed_height_m: float, raise_m: float = 0.0) -> FreeGeometry:
    """Return the pad's free position by moving the legs with the machine raised.

    Heights are reported as if the chassis sat at its stowed height on the
    ground, because the wheels set that height and the legs are what must not
    change it. A negative raise reconstructs the pre-ADR-16 mount.
    """
    backend = build(FLOATING_Z_M, 0.0)
    try:
        mechanism, data = backend.mechanism, backend.data
        mujoco = native_mujoco()
        check_built_mount_raise(mechanism)
        apply_mount_raise(mechanism, raise_m)

        pad = int(mechanism.body("stabilizer_left_foot_pad").id)
        chassis = int(mechanism.body("chassis").id)
        front = int(mechanism.body("wheel_front_left").id)
        joints = (
            int(mechanism.joint("stabilizer_left").id),
            int(mechanism.joint("stabilizer_right").id),
        )

        def pad_bottom(extension_m: float) -> tuple[float, float]:
            for joint in joints:
                data.qpos[mechanism.jnt_qposadr[joint]] = extension_m
            mujoco.mj_forward(mechanism, data)
            return (
                stowed_height_m
                + float(data.xpos[pad][2] - data.xpos[chassis][2])
                - PAD_HALF_HEIGHT_M,
                float(data.xpos[pad][0] - data.xpos[chassis][0]),
            )

        stowed_bottom, stowed_x = pad_bottom(0.0)
        support_bottom, support_x = pad_bottom(SUPPORT_POSE_M)
        wheel_x = float(data.xpos[front][0] - data.xpos[chassis][0])

        bottom_slope = (support_bottom - stowed_bottom) / SUPPORT_POSE_M
        x_slope = (support_x - stowed_x) / SUPPORT_POSE_M
        contact_m = -stowed_bottom / bottom_slope
        return FreeGeometry(
            contact_extension_m=contact_m,
            pad_drop_at_support_m=-support_bottom,
            pad_x_at_contact_m=stowed_x + x_slope * contact_m,
            pad_x_at_support_m=support_x,
            front_wheel_x_m=wheel_x,
        )
    finally:
        backend.close()


def pad_stiffness_n_m() -> float:
    """Return the pad spring rate the mechanism compiles."""
    backend = build(FLOATING_Z_M, 0.0)
    try:
        joint = int(backend.mechanism.joint("stabilizer_left_foot_pad").id)
        return float(backend.mechanism.jnt_stiffness[joint])
    finally:
        backend.close()


def ground_loads(backend: MuJoCoBackend) -> dict[str, float]:
    """Return the vertical ground reaction under each touching body."""
    mujoco = native_mujoco()
    mechanism, data = backend.mechanism, backend.data
    force = np.zeros(6, dtype=float)
    totals: dict[str, float] = {}
    for index in range(int(data.ncon)):
        contact = data.contact[index]
        body1 = int(mechanism.geom_bodyid[contact.geom1])
        body2 = int(mechanism.geom_bodyid[contact.geom2])
        if body1 != 0 and body2 != 0:
            continue
        body = body1 if body1 != 0 else body2
        mujoco.mj_contactForce(mechanism, data, index, force)
        if abs(float(force[0])) < 1.0:
            continue
        name = mechanism.body(body).name or f"body{body}"
        totals[name] = totals.get(name, 0.0) + float(force[0])
    return totals


def pitch_deg(quaternion: np.ndarray) -> float:
    """Return the chassis pitch from its unit quaternion."""
    w, x, y, z = (float(value) for value in quaternion)
    return float(np.degrees(np.arcsin(np.clip(2.0 * (w * y - z * x), -1.0, 1.0))))


def stowed_height_m() -> float:
    """Return the chassis height the wheels alone hold, before any leg touches."""
    backend = build(SPAWN_Z_M, 0.0)
    try:
        for _ in range(SETTLE_TICKS):
            backend.step(1)
        return float(backend.data.xpos[int(backend.mechanism.body("chassis").id)][2])
    finally:
        backend.close()


def stance_row(extension_m: float, raise_m: float, stowed_z_m: float) -> StanceRow:
    """Settle one deployment and measure the stance it holds."""
    backend = build(SPAWN_Z_M, extension_m)
    try:
        mechanism, data = backend.mechanism, backend.data
        check_built_mount_raise(mechanism)
        apply_mount_raise(mechanism, raise_m)
        for _ in range(SETTLE_TICKS):
            backend.step(1)

        pad = int(mechanism.body("stabilizer_left_foot_pad").id)
        chassis = int(mechanism.body("chassis").id)
        loads = ground_loads(backend)
        chassis_z_m = float(data.xpos[chassis][2])
        return StanceRow(
            extension_m=extension_m,
            measured_extension_m=float(
                backend.observe().joint_positions[ActuatorId.STABILIZER_LEFT]
            ),
            pad_clearance_m=float(data.xpos[pad][2]) - PAD_HALF_HEIGHT_M,
            pad_load_n=float(backend.support_loads_n()[0]),
            chassis_z_m=chassis_z_m,
            chassis_rise_m=chassis_z_m - stowed_z_m,
            pitch_deg=pitch_deg(data.xquat[chassis]),
            front_wheel_load_n=sum(
                value for name, value in loads.items() if name.startswith("wheel_front")
            ),
            rear_wheel_load_n=sum(
                value for name, value in loads.items() if name.startswith("wheel_rear")
            ),
        )
    finally:
        backend.close()


def stance_sweep(raise_m: float, stowed_z_m: float) -> StanceSweep:
    """Measure every documented deployment at one mount height."""
    return StanceSweep(
        mount_raise_m=raise_m,
        rows=tuple(
            stance_row(extension_m, raise_m, stowed_z_m)
            for extension_m in STANCE_EXTENSIONS_M
        ),
    )


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stability-parameters",
        type=Path,
        required=True,
        help="the stability gate's parameter file",
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the inputs and tables after writing the cache",
    )
    arguments = parser.parse_args(argv)

    parameters = load_stability_parameters(arguments.stability_parameters)
    components = load_mass_components()
    minimum_load_n = max(point.minimum_load_n for point in parameters.support_points)
    base_mass_kg = built_base_mass_kg(components)
    stowed_height = stowed_height_m()
    geometry = free_geometry(stowed_height)
    before_mount_geometry = free_geometry(stowed_height, raise_m=-BUILT_MOUNT_RAISE_M)
    compression_m = minimum_load_n / pad_stiffness_n_m()
    raise_m = geometry.pad_drop_at_support_m - compression_m

    built = stance_sweep(0.0, stowed_height)
    before_mount = stance_sweep(-BUILT_MOUNT_RAISE_M, stowed_height)
    stowed = built.rows[0]

    stance = OutriggerStanceResults(
        derived_at=date.today(),
        base_mass_kg=base_mass_kg,
        support_pose_m=SUPPORT_POSE_M,
        contact_extension_m=geometry.contact_extension_m,
        pad_drop_at_support_m=geometry.pad_drop_at_support_m,
        pad_drop_before_mount_m=before_mount_geometry.pad_drop_at_support_m,
        preload_compression_m=compression_m,
        built_mount_raise_m=BUILT_MOUNT_RAISE_M,
        mount_raise_m=raise_m,
        pad_x_at_contact_m=geometry.pad_x_at_contact_m,
        pad_x_at_support_m=geometry.pad_x_at_support_m,
        front_wheel_x_m=geometry.front_wheel_x_m,
        stowed_pad_below_chassis_m=(
            stowed.chassis_z_m - CHASSIS_HALF_HEIGHT_M - stowed.pad_clearance_m
        ),
        built=built,
        before_mount=before_mount,
    )
    destination = Path(__file__).with_name("results.json")
    destination.write_text(stance.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if arguments.show:
        from hardware.stability.report import show

        show(components, minimum_load_n, stance)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
