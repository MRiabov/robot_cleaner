"""Measure where the mast kinematics put the brush, with and without the turret.

Backs `docs/hardware/mechanism.md` and simulation hardware-definition ADR 12. The
question is how far the measured kinematics miss the measured tip across the
working elevation band, the telescope travel, and a yaw sweep, and how much of
that error is the elevation pivot being held still while the turret turns.

The held-pivot column is the kinematics with the turret axis moved onto the
pivot, so the product's own formula produces the kinematics that kept the pivot
in one place. Nothing here restates the calculation.

Run it after the URDF mast geometry, the kinematics measurement, or the head
mount changes.

    uv run --locked python scripts/numeric-derivation/hardware/mechanism/derive.py
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

NUMERIC_DERIVATION_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(NUMERIC_DERIVATION_ROOT))

from hardware.mechanism.models import (  # noqa: E402
    ELEVATIONS_RAD,
    EXTENSIONS_M,
    YAWS_RAD,
    MastKinematicsResults,
    YawError,
)
from robot_cleaner.simulation.hardware_definition.kinematics import (  # noqa: E402
    MastKinematics,
    mast_extension_section_targets,
)
from robot_cleaner.simulation.mujoco.backend import (  # noqa: E402
    MuJoCoBackend,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import (  # noqa: E402
    measure_mast_kinematics,
)
from robot_cleaner.simulation.mujoco.models import (  # noqa: E402
    MAST_EXTENSION_JOINTS,
    MAST_EXTENSION_PER_SECTION_MAX_M,
)
from robot_cleaner.simulation.mujoco.native import native_mujoco  # noqa: E402


def pose(
    backend: MuJoCoBackend, *, yaw: float, elevation: float, extension: float
) -> None:
    """Place the mast at one pose and settle the frame, without a step."""
    mechanism, data = backend.mechanism, backend.data
    data.qpos[int(mechanism.joint("mast_yaw").qposadr[0])] = yaw
    data.qpos[int(mechanism.joint("mast_elevation").qposadr[0])] = elevation
    sections = mast_extension_section_targets(
        extension,
        section_count=len(MAST_EXTENSION_JOINTS),
        section_stroke_m=MAST_EXTENSION_PER_SECTION_MAX_M,
    )
    for name, value in zip(MAST_EXTENSION_JOINTS, sections, strict=True):
        data.qpos[int(mechanism.joint(name).qposadr[0])] = value
    native_mujoco().mj_forward(mechanism, data)


def measured_tip(backend: MuJoCoBackend) -> np.ndarray:
    """Return the mean of the tuft tips for the pose the frame holds."""
    return np.asarray(backend.brush_center_world_frame(), dtype=float)


def pivot_offset_m(kinematics: MastKinematics) -> float:
    """Return how far the pivot stands from the turret axis, across it."""
    pivot = np.asarray(kinematics.pivot_world_frame, dtype=float)
    anchor = np.asarray(kinematics.yaw_axis_point_world_frame, dtype=float)
    axis = np.asarray(kinematics.yaw_axis_direction_world_frame, dtype=float)
    offset = pivot - anchor
    perpendicular = offset - float(offset @ axis) * axis
    return float(np.linalg.norm(perpendicular))


def sweep(kinematics: MastKinematics) -> tuple[YawError, ...]:
    """Return each yaw's worst miss, with the pivot held and with it turned."""
    held = replace(kinematics, yaw_axis_point_world_frame=kinematics.pivot_world_frame)
    backend = build_mujoco_backend()
    try:
        rows = []
        for yaw in YAWS_RAD:
            held_error = 0.0
            turned_error = 0.0
            for elevation in ELEVATIONS_RAD:
                for extension in EXTENSIONS_M:
                    pose(
                        backend,
                        yaw=yaw,
                        elevation=elevation,
                        extension=extension,
                    )
                    tip = measured_tip(backend)
                    held_error = max(
                        held_error,
                        float(
                            np.linalg.norm(
                                held.brush_point(yaw, elevation, extension) - tip
                            )
                        ),
                    )
                    turned_error = max(
                        turned_error,
                        float(
                            np.linalg.norm(
                                kinematics.brush_point(yaw, elevation, extension) - tip
                            )
                        ),
                    )
            rows.append(
                YawError(
                    yaw_rad=yaw,
                    fixed_pivot_error_m=held_error,
                    turned_pivot_error_m=turned_error,
                )
            )
        return tuple(rows)
    finally:
        backend.close()


def main(argv: list[str] | None = None) -> int:
    """Write the cached result; print it only when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--show",
        action="store_true",
        help="print the pivot and the per-yaw table after writing the cache",
    )
    arguments = parser.parse_args(argv)

    backend = build_mujoco_backend()
    try:
        kinematics = measure_mast_kinematics(backend)
    finally:
        backend.close()
    results = MastKinematicsResults(
        derived_at=date.today(),
        pivot_world_frame=kinematics.pivot_world_frame,
        yaw_axis_point_world_frame=kinematics.yaw_axis_point_world_frame,
        yaw_axis_direction_world_frame=kinematics.yaw_axis_direction_world_frame,
        pivot_offset_m=pivot_offset_m(kinematics),
        reference_yaw_rad=kinematics.reference_yaw_rad,
        rows=sweep(kinematics),
    )
    Path(__file__).with_name("results.json").write_text(
        results.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    if arguments.show:
        from hardware.mechanism.report import show

        show(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
