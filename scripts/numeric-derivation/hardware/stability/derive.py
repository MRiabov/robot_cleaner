"""Measure the outrigger stance and write the cached result.

Backs `docs/hardware/stability.md`. The question is what deploying the legs to
the support pose does to the machine, and how much mount height removes it.

Run it after the leg geometry, the pad spring, the mount height, or the study
mass changes.

    uv run --locked python scripts/numeric-derivation/hardware/stability/derive.py \
        --mass-results <the cached study result> \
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

from hardware.research.base_internal_mass_arrangement.models import (  # noqa: E402
    MassResults,
)
from hardware.stability.models import (  # noqa: E402
    BASE_BODY_PREFIXES,
    CHASSIS_HALF_HEIGHT_M,
    FLOATING_Z_M,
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


def set_study_base(mechanism: Any, data: Any, results: MassResults) -> None:
    """Set the base to the study's full-tank mass and centre.

    Absolute, not a delta, so a build that already carries the study mass is left
    alone. The chassis link absorbs the difference so the lumped base lands on
    the study value whatever the legs and wheels weigh.
    """
    total = results.base_mass_kg + results.tank_mass_kg
    target = (
        results.base_mass_kg * np.asarray(results.base_center_m, dtype=float)
        + results.tank_mass_kg * np.asarray(results.tank_center_m, dtype=float)
    ) / total

    base = [
        body_id
        for body_id in range(1, mechanism.nbody)
        if (mechanism.body(body_id).name or "").startswith(BASE_BODY_PREFIXES)
    ]
    chassis = int(mechanism.body("chassis").id)
    other_mass, other_centre = lump(
        mechanism, data, [body_id for body_id in base if body_id != chassis]
    )
    chassis_mass = total - other_mass
    wanted = (total * target - other_mass * other_centre) / chassis_mass
    scale = chassis_mass / float(mechanism.body_mass[chassis])
    mujoco = native_mujoco()

    mechanism.body_mass[chassis] = chassis_mass
    mechanism.body_inertia[chassis] = mechanism.body_inertia[chassis] * scale
    for _ in range(3):
        mujoco.mj_forward(mechanism, data)
        mechanism.body_ipos[chassis] += wanted - body_centre(mechanism, data, chassis)
        mujoco.mj_setConst(mechanism, data)


def free_geometry(results: MassResults, stowed_height_m: float) -> FreeGeometry:
    """Return the pad's free position by moving the legs with the machine raised.

    Heights are reported as if the chassis sat at its stowed height on the
    ground, because the wheels set that height and the legs are what must not
    change it.
    """
    backend = build(FLOATING_Z_M, 0.0)
    try:
        mechanism, data = backend.mechanism, backend.data
        mujoco = native_mujoco()
        set_study_base(mechanism, data, results)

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


def stowed_height_m(results: MassResults) -> float:
    """Return the chassis height the wheels alone hold, before any leg touches."""
    backend = build(SPAWN_Z_M, 0.0)
    try:
        set_study_base(backend.mechanism, backend.data, results)
        for _ in range(SETTLE_TICKS):
            backend.step(1)
        return float(backend.data.xpos[int(backend.mechanism.body("chassis").id)][2])
    finally:
        backend.close()


def stance_row(
    results: MassResults,
    extension_m: float,
    raise_m: float,
    stowed_z_m: float,
) -> StanceRow:
    """Settle one deployment and measure the stance it holds."""
    backend = build(SPAWN_Z_M, extension_m)
    try:
        mechanism, data = backend.mechanism, backend.data
        apply_mount_raise(mechanism, raise_m)
        set_study_base(mechanism, data, results)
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


def stance_sweep(
    results: MassResults, raise_m: float, stowed_z_m: float
) -> StanceSweep:
    """Measure every documented deployment at one mount height."""
    return StanceSweep(
        mount_raise_m=raise_m,
        rows=tuple(
            stance_row(results, extension_m, raise_m, stowed_z_m)
            for extension_m in STANCE_EXTENSIONS_M
        ),
    )


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mass-results",
        type=Path,
        required=True,
        help="the cached packaging study result",
    )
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

    results = MassResults.model_validate_json(
        arguments.mass_results.read_text(encoding="utf-8")
    )
    parameters = load_stability_parameters(arguments.stability_parameters)
    minimum_load_n = max(point.minimum_load_n for point in parameters.support_points)
    stowed_height = stowed_height_m(results)
    geometry = free_geometry(results, stowed_height)
    compression_m = minimum_load_n / pad_stiffness_n_m()
    raise_m = geometry.pad_drop_at_support_m - compression_m

    as_built = stance_sweep(results, 0.0, stowed_height)
    raised = stance_sweep(results, raise_m, stowed_height)
    stowed = as_built.rows[0]

    stance = OutriggerStanceResults(
        derived_at=date.today(),
        base_mass_kg=results.base_mass_kg + results.tank_mass_kg,
        support_pose_m=SUPPORT_POSE_M,
        contact_extension_m=geometry.contact_extension_m,
        pad_drop_at_support_m=geometry.pad_drop_at_support_m,
        preload_compression_m=compression_m,
        mount_raise_m=raise_m,
        pad_x_at_contact_m=geometry.pad_x_at_contact_m,
        pad_x_at_support_m=geometry.pad_x_at_support_m,
        front_wheel_x_m=geometry.front_wheel_x_m,
        stowed_pad_below_chassis_m=(
            stowed.chassis_z_m - CHASSIS_HALF_HEIGHT_M - stowed.pad_clearance_m
        ),
        as_built=as_built,
        raised=raised,
    )
    destination = Path(__file__).with_name("results.json")
    destination.write_text(stance.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if arguments.show:
        from hardware.stability.report import show

        show(results, minimum_load_n, stance)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
