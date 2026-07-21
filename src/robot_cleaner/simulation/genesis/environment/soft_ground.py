"""Bounded rigid-Terrain versus localized-PBD support experiment."""

from __future__ import annotations

from dataclasses import dataclass
from math import asin, atan2, ceil, isfinite
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from statistics import median
from time import perf_counter, perf_counter_ns
from typing import Any, cast

import numpy as np
from genesis import __version__ as genesis_version

from robot_cleaner.contracts.control.stability import (
    MastMassCase,
    StabilityInput,
    StabilityParameters,
    SupportLoad,
    WindProfile,
    WindProfileKind,
)
from robot_cleaner.evaluation.evidence.environment_qualification import (
    canonical_digest,
)
from robot_cleaner.evaluation.evidence.soft_ground import (
    SoftGroundMeasurement,
    SoftGroundMode,
    SoftGroundRepeat,
)
from robot_cleaner.runtime.safety.stability import (
    StabilityEvaluator,
    load_stability_parameters,
)
from robot_cleaner.simulation.genesis.robot.locomotion.motion import (
    MOBILITY_HOLD_TARGETS,
    WHEEL_JOINT_NAMES,
)
from robot_cleaner.simulation.genesis.robot.manipulation.elastic_runtime import (
    GenesisRuntimeElasticMast,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    _float_list,
    _float_matrix,
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.conversions import has_contact
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)

_MIB_IN_KIB = 1024.0
_SUPPORT_IDS_BY_WHEEL = {
    "wheel_front_left": "front_left",
    "wheel_rear_left": "rear_left",
    "wheel_front_right": "front_right",
    "wheel_rear_right": "rear_right",
}


@dataclass(frozen=True)
class SoftGroundExperimentParameters:
    """Versioned geometry, solver, and bounded-cost inputs."""

    revision: str = "m8-soft-ground-pbd-v1"
    seed: int = 812
    time_step_s: float = 0.01
    solver_substeps: int = 5
    settle_steps: int = 200
    repetitions: int = 3
    terrain_grid_size: int = 16
    terrain_horizontal_scale_m: float = 0.10
    terrain_vertical_scale_m: float = 0.01
    patch_size_m: tuple[float, float, float] = (1.4, 1.2, 0.12)
    pbd_particle_size_m: float = 0.04
    pbd_density_kg_m3: float = 900.0
    pbd_stretch_compliance_m_n: float = 2.0e-6
    pbd_bending_compliance_rad_n: float = 2.0e-6
    pbd_volume_compliance_m3_n: float = 1.0e-7
    initial_robot_height_m: float = 0.155
    hold_position_gain: float = 500.0
    hold_velocity_gain: float = 50.0

    def __post_init__(self) -> None:
        values = (
            self.time_step_s,
            self.terrain_horizontal_scale_m,
            self.terrain_vertical_scale_m,
            *self.patch_size_m,
            self.pbd_particle_size_m,
            self.pbd_density_kg_m3,
            self.initial_robot_height_m,
            self.hold_position_gain,
            self.hold_velocity_gain,
        )
        if self.seed < 0 or any(
            not isfinite(value) or value <= 0.0 for value in values
        ):
            raise ValueError("soft-ground experiment parameters must be positive")
        if self.solver_substeps < 1 or self.settle_steps < 1 or self.repetitions < 2:
            raise ValueError(
                "soft-ground experiment counts are below the evidence minimum"
            )
        if self.terrain_grid_size < 4:
            raise ValueError("soft-ground terrain grid is too small")


class GenesisSoftGroundEvaluator:
    """One fresh-process materialization and repeated reset/settle evaluation."""

    def __init__(
        self,
        mode: SoftGroundMode,
        parameters: SoftGroundExperimentParameters | None = None,
        *,
        stability_parameters: StabilityParameters | None = None,
    ) -> None:
        self.mode = mode
        self.parameters = parameters or SoftGroundExperimentParameters()
        self._stability = StabilityEvaluator(
            stability_parameters
            or load_stability_parameters(
                Path("config/stability/p0-feasibility-v1.json")
            )
        )
        gs = get_genesis_module(self.parameters.seed)
        build_started = perf_counter()
        self._scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(
                dt=self.parameters.time_step_s,
                substeps=self.parameters.solver_substeps,
                gravity=(0.0, 0.0, -9.81),
            ),
            rigid_options=gs.options.RigidOptions(
                enable_collision=True,
                enable_self_collision=False,
                **(
                    {}
                    if mode is SoftGroundMode.LOCALIZED_PBD
                    else {"integrator": gs.integrator.implicitfast}
                ),
            ),
            pbd_options=(
                gs.options.PBDOptions(
                    dt=self.parameters.time_step_s / self.parameters.solver_substeps,
                    gravity=(0.0, 0.0, -9.81),
                    particle_size=self.parameters.pbd_particle_size_m,
                    max_stretch_solver_iterations=4,
                    max_bending_solver_iterations=2,
                    max_volume_solver_iterations=2,
                    lower_bound=(-1.0, -1.0, -0.2),
                    upper_bound=(1.0, 1.0, 1.0),
                )
                if mode is SoftGroundMode.LOCALIZED_PBD
                else None
            ),
            vis_options=gs.options.VisOptions(
                background_color=(0.82, 0.88, 0.94),
                ambient_light=(0.60, 0.60, 0.60),
                shadow=False,
                plane_reflection=False,
            ),
            show_viewer=False,
        )
        terrain_z_m = (
            -self.parameters.patch_size_m[2]
            if mode is SoftGroundMode.LOCALIZED_PBD
            else 0.0
        )
        terrain_span_m = (
            self.parameters.terrain_grid_size - 1
        ) * self.parameters.terrain_horizontal_scale_m
        self._terrain = self._scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.zeros(
                    (self.parameters.terrain_grid_size,) * 2, dtype=np.int16
                ),
                horizontal_scale=self.parameters.terrain_horizontal_scale_m,
                vertical_scale=self.parameters.terrain_vertical_scale_m,
                pos=(-terrain_span_m / 2.0, -terrain_span_m / 2.0, terrain_z_m),
                collision=True,
            ),
            material=gs.materials.Rigid(needs_coup=True),
            surface=gs.surfaces.Rough(color=(0.30, 0.38, 0.24)),
            name="soft_ground_baseline_terrain",
        )
        self._patch: Any | None = None
        if mode is SoftGroundMode.LOCALIZED_PBD:
            patch_height_m = self.parameters.patch_size_m[2]
            self._patch = self._scene.add_entity(
                gs.morphs.Box(
                    pos=(0.0, 0.0, -patch_height_m / 2.0),
                    size=self.parameters.patch_size_m,
                ),
                material=gs.materials.PBD.Elastic(
                    rho=self.parameters.pbd_density_kg_m3,
                    static_friction=0.8,
                    kinetic_friction=0.6,
                    stretch_compliance=self.parameters.pbd_stretch_compliance_m_n,
                    bending_compliance=self.parameters.pbd_bending_compliance_rad_n,
                    volume_compliance=self.parameters.pbd_volume_compliance_m3_n,
                    stretch_relaxation=0.2,
                    bending_relaxation=0.2,
                    volume_relaxation=0.2,
                ),
                surface=gs.surfaces.Rough(
                    color=(0.22, 0.50, 0.18), vis_mode="particle"
                ),
                name="localized_pbd_ground_patch",
            )
        self._robot = self._scene.add_entity(
            gs.morphs.URDF(
                file=str(robot_description_path()),
                pos=(0.0, 0.0, self.parameters.initial_robot_height_m),
                fixed=False,
                merge_fixed_links=False,
            ),
            material=gs.materials.Rigid(needs_coup=True),
            name="p0_robot",
        )
        build_genesis_scene(self._scene)
        self._joints = {joint.name: joint for joint in self._robot.joints}
        self._links = {link.name: link for link in self._robot.links}
        self._hold_indices = [
            self._single_dof_index(name) for name, _ in MOBILITY_HOLD_TARGETS
        ]
        self._hold_positions = [target for _, target in MOBILITY_HOLD_TARGETS]
        self._robot.set_dofs_kp(
            [self.parameters.hold_position_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        self._robot.set_dofs_kv(
            [self.parameters.hold_velocity_gain] * len(self._hold_indices),
            dofs_idx_local=self._hold_indices,
        )
        self._elastic_mast = GenesisRuntimeElasticMast(self._robot)
        self._top_particle_indices: tuple[int, ...] = ()
        self._initial_particle_positions: tuple[tuple[float, float, float], ...] = ()
        self._anchored_particle_count = 0
        if self._patch is not None:
            self._bind_patch_bottom_to_terrain()
        self.scene_build_duration_s = perf_counter() - build_started

    def run(self, *, runner_identity: str) -> SoftGroundMeasurement:
        """Return all repeats; a failed or divergent repeat is never filtered."""
        repeats = tuple(
            self._run_repeat(index) for index in range(self.parameters.repetitions)
        )
        return SoftGroundMeasurement(
            mode=self.mode,
            genesis_version=genesis_version,
            runner_identity=runner_identity,
            seed=self.parameters.seed,
            time_step_s=self.parameters.time_step_s,
            solver_substeps=self.parameters.solver_substeps,
            settle_steps=self.parameters.settle_steps,
            repetition_count=self.parameters.repetitions,
            patch_size_m=self.parameters.patch_size_m,
            pbd_particle_size_m=self.parameters.pbd_particle_size_m,
            terrain_runtime_kind=self._terrain.__class__.__name__,
            pbd_particle_count=(
                int(self._patch.n_particles) if self._patch is not None else 0
            ),
            pbd_anchored_particle_count=self._anchored_particle_count,
            scene_build_duration_s=self.scene_build_duration_s,
            peak_rss_mib=getrusage(RUSAGE_SELF).ru_maxrss / _MIB_IN_KIB,
            repeats=repeats,
        )

    def close(self) -> None:
        self._scene.destroy()

    def _run_repeat(self, repeat_index: int) -> SoftGroundRepeat:
        reset_started = perf_counter()
        self._scene.reset()
        self._robot.control_dofs_position(
            self._hold_positions, dofs_idx_local=self._hold_indices
        )
        reset_duration_s = perf_counter() - reset_started
        step_durations_s: list[float] = []
        for _ in range(self.parameters.settle_steps):
            self._elastic_mast.prepare_step(0.0)
            started_ns = perf_counter_ns()
            self._scene.step()
            step_durations_s.append((perf_counter_ns() - started_ns) / 1.0e9)
        return self._sample(repeat_index, reset_duration_s, step_durations_s)

    def _sample(
        self,
        repeat_index: int,
        reset_duration_s: float,
        step_durations_s: list[float],
    ) -> SoftGroundRepeat:
        qpos = _float_list(self._robot.get_qpos())
        roll_rad, pitch_rad = _roll_pitch((qpos[3], qpos[4], qpos[5], qpos[6]))
        contact_forces = _float_matrix(self._robot.get_links_net_contact_force())
        support_loads = {
            _SUPPORT_IDS_BY_WHEEL[wheel_name]: max(
                0.0, contact_forces[self._links[wheel_name].idx_local][2]
            )
            for wheel_name in WHEEL_JOINT_NAMES
        }
        wheel_contacts = cast(
            tuple[bool, bool, bool, bool],
            tuple(
                has_contact(contact_forces[self._links[name].idx_local])
                for name in WHEEL_JOINT_NAMES
            ),
        )
        chassis_contact = has_contact(contact_forces[self._links["chassis"].idx_local])
        sinkage_m = self._maximum_sinkage_m()
        simulated_time_s = self.parameters.settle_steps * self.parameters.time_step_s
        assessment = self._stability.evaluate(
            StabilityInput(
                evaluated_at_s=simulated_time_s,
                mast_case=MastMassCase.NOMINAL,
                extension_m=0.0,
                yaw_rad=0.0,
                elevation_rad=0.26,
                tank_fill_fraction=0.5,
                slope_roll_rad=roll_rad,
                slope_pitch_rad=pitch_rad,
                support_observed_at_s=simulated_time_s,
                support_loads=tuple(
                    SupportLoad(support_id=support_id, load_n=load_n)
                    for support_id, load_n in sorted(support_loads.items())
                ),
                wind=WindProfile(
                    kind=WindProfileKind.MEAN,
                    observed_at_s=simulated_time_s,
                    started_at_s=0.0,
                    mean_force_n=0.0,
                ),
            )
        )
        state = {
            "chassis_position_m": tuple(round(value, 6) for value in qpos[:3]),
            "slope_roll_rad": round(roll_rad, 6),
            "slope_pitch_rad": round(pitch_rad, 6),
            "support_loads_n": {
                name: round(value, 4) for name, value in sorted(support_loads.items())
            },
            "wheel_contacts": wheel_contacts,
            "chassis_contact": chassis_contact,
            "maximum_pbd_sinkage_m": round(sinkage_m, 6),
            "safe_to_move": assessment.safe_to_move,
            "safe_to_clean": assessment.safe_to_clean,
            "stability_reasons": tuple(reason.value for reason in assessment.reasons),
        }
        return SoftGroundRepeat(
            repeat_index=repeat_index,
            reset_duration_s=reset_duration_s,
            median_step_duration_s=median(step_durations_s),
            p95_step_duration_s=_percentile(step_durations_s, 0.95),
            chassis_position_m=cast(tuple[float, float, float], tuple(qpos[:3])),
            slope_roll_rad=roll_rad,
            slope_pitch_rad=pitch_rad,
            support_loads_n=support_loads,
            wheel_contacts=wheel_contacts,
            chassis_contact=chassis_contact,
            maximum_pbd_sinkage_m=sinkage_m,
            safe_to_move=assessment.safe_to_move,
            safe_to_clean=assessment.safe_to_clean,
            stability_reasons=tuple(reason.value for reason in assessment.reasons),
            state_digest=canonical_digest(state),
        )

    def _bind_patch_bottom_to_terrain(self) -> None:
        if self._patch is None:
            raise RuntimeError("localized PBD patch is missing")
        positions = tuple(
            cast(tuple[float, float, float], tuple(row))
            for row in _float_matrix(self._patch.get_particles_pos())
        )
        minimum_z_m = min(point[2] for point in positions)
        maximum_z_m = max(point[2] for point in positions)
        layer_tolerance_m = self.parameters.pbd_particle_size_m * 0.75
        bottom = tuple(
            index
            for index, point in enumerate(positions)
            if point[2] <= minimum_z_m + layer_tolerance_m
        )
        top = tuple(
            index
            for index, point in enumerate(positions)
            if point[2] >= maximum_z_m - layer_tolerance_m
        )
        if not bottom or not top or len(bottom) + len(top) >= len(positions):
            raise RuntimeError("M8_SOFT_GROUND_PBD_LAYER_SELECTION_INVALID")
        terrain_link_index = self._terrain.links[0].idx
        self._patch.fix_particles_to_link(terrain_link_index, list(bottom))
        self._anchored_particle_count = len(bottom)
        self._top_particle_indices = top
        self._initial_particle_positions = positions

    def _maximum_sinkage_m(self) -> float:
        if self._patch is None:
            return 0.0
        current = _float_matrix(self._patch.get_particles_pos())
        return max(
            0.0,
            max(
                self._initial_particle_positions[index][2] - current[index][2]
                for index in self._top_particle_indices
            ),
        )

    def _single_dof_index(self, name: str) -> int:
        joint = self._joints.get(name)
        if joint is None or len(joint.dofs_idx_local) != 1:
            raise ValueError(f"robot is missing single-DOF joint {name}")
        return joint.dofs_idx_local[0]


def _roll_pitch(
    quaternion_wxyz: tuple[float, float, float, float],
) -> tuple[float, float]:
    w, x, y, z = quaternion_wxyz
    roll = atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch_term = max(-1.0, min(1.0, 2.0 * (w * y - z * x)))
    return roll, asin(pitch_term)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, ceil(fraction * len(ordered)) - 1)]
