"""Direct Genesis proof of the selected passive R3E elastic-mast mechanics."""
# pyright: reportMissingTypeStubs=false, reportUnknownArgumentType=false

from collections.abc import Callable
from dataclasses import dataclass
from math import hypot, isfinite, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastFault,
    ElasticMastFaultCode,
    ElasticMastLoadCase,
    ElasticMastMeasurement,
    ElasticMastParameters,
    analytical_load_case_deflection_m,
    analytical_tip_deflection_m,
)


@dataclass(frozen=True)
class ElasticMastEvaluation:
    """Measured result of one gravity, load, and release sequence."""

    parameters_revision: str
    extension_m: float
    lateral_load_n: tuple[float, float]
    load_case_name: str
    distributed_hose_load_n_m: tuple[float, float]
    analytical_lateral_deflection_m: float
    undeformed_head_position_m: tuple[float, float, float]
    gravity_deflection_m: float
    gravity: ElasticMastMeasurement
    loaded: ElasticMastMeasurement
    recovered: ElasticMastMeasurement
    faults: tuple[ElasticMastFault, ...]
    elastic_dof_count: int
    collision_geometry_count: int

    @property
    def accepted(self) -> bool:
        return not self.faults


class ElasticMastMechanicsError(RuntimeError):
    """Raised when a sequence cannot return observations, retaining its fault."""

    def __init__(self, fault: ElasticMastFault) -> None:
        self.fault = fault
        super().__init__(fault.detail)


def validate_load(
    parameters: ElasticMastParameters, lateral_load_n: tuple[float, float]
) -> ElasticMastFault | None:
    """Refuse with a reason before Genesis receives an invalid or out-of-envelope load."""
    if any(not isfinite(component) for component in lateral_load_n):
        return ElasticMastFault(
            code=ElasticMastFaultCode.INVALID_MECHANICS,
            detail="lateral load contains a non-finite component",
        )
    magnitude = hypot(*lateral_load_n)
    if magnitude > parameters.maximum_validated_load_n:
        return ElasticMastFault(
            code=ElasticMastFaultCode.EXCESSIVE_DEFLECTION,
            detail=(
                f"lateral load {magnitude:.3f} N exceeds the validated "
                f"{parameters.maximum_validated_load_n:.3f} N envelope"
            ),
        )
    return None


def _segment_mechanics(
    parameters: ElasticMastParameters, extension_m: float
) -> tuple[tuple[float, float, float], ...]:
    """Return (diameter, mass, EI) at each reduced-beam segment."""
    length = parameters.contracted_length_m + extension_m
    segment_count = _segment_count(parameters, extension_m)
    segment_length = length / segment_count
    raw: list[tuple[float, float, float]] = []
    raw_mass = 0.0
    for index in range(segment_count):
        x = (index + 0.5) * segment_length
        active = parameters.active_stages_at(x, extension_m)
        diameter = max(parameters.stages[item].outside_diameter_m for item in active)
        line_mass = sum(
            parameters.stages[item].area_m2 * parameters.stages[item].density_kg_m3
            for item in active
        )
        mass = line_mass * segment_length
        raw_mass += mass
        raw.append((diameter, mass, parameters.bending_rigidity_at(x, extension_m)))
    mass_scale = parameters.mast_assembly_mass_kg / raw_mass
    return tuple(
        (diameter, mass * mass_scale, rigidity) for diameter, mass, rigidity in raw
    )


def _segment_count(parameters: ElasticMastParameters, extension_m: float) -> int:
    """Keep reduced elements near the validated 0.25 m full-reach length."""
    length = parameters.contracted_length_m + extension_m
    return max(4, round(parameters.segment_count * length / parameters.full_length_m))


def elastic_mast_urdf(parameters: ElasticMastParameters, *, extension_m: float) -> str:
    """Generate the collision-bearing two-axis passive reduced beam."""
    parameters.validate_extension(extension_m)
    mechanics = _segment_mechanics(parameters, extension_m)
    segment_count = _segment_count(parameters, extension_m)
    segment_length = (parameters.contracted_length_m + extension_m) / segment_count
    parts = [
        "<?xml version='1.0'?>",
        "<robot name='r3e_elastic_mast'>",
        "<material name='carbon'><color rgba='0.025 0.035 0.045 1'/></material>",
        "<material name='head'><color rgba='0.08 0.52 0.88 1'/></material>",
        "<link name='elastic_root'/>",
    ]
    parent = "elastic_root"
    for index, (diameter, mass, _rigidity) in enumerate(mechanics):
        radius = diameter / 2.0
        transverse = mass * (3.0 * radius**2 + segment_length**2) / 12.0
        axial = mass * radius**2 / 2.0
        origin = "0 0 0" if index == 0 else f"0 0 {segment_length:.12g}"
        gimbal = f"elastic_gimbal_{index}"
        beam = f"elastic_beam_{index}"
        parts.extend(
            (
                f"<link name='{gimbal}'><inertial><origin xyz='0 0 0'/><mass value='0.0001'/><inertia ixx='1e-9' ixy='0' ixz='0' iyy='1e-9' iyz='0' izz='1e-9'/></inertial></link>",
                f"<joint name='elastic_bend_y_{index}' type='revolute'><parent link='{parent}'/><child link='{gimbal}'/><origin xyz='{origin}'/><axis xyz='0 1 0'/><limit lower='-0.35' upper='0.35' effort='1000' velocity='5'/></joint>",
                f"<link name='{beam}'><inertial><origin xyz='0 0 {segment_length / 2.0:.12g}'/><mass value='{mass:.12g}'/><inertia ixx='{transverse:.12g}' ixy='0' ixz='0' iyy='{transverse:.12g}' iyz='0' izz='{axial:.12g}'/></inertial><visual><origin xyz='0 0 {segment_length / 2.0:.12g}'/><geometry><cylinder radius='{radius:.12g}' length='{segment_length:.12g}'/></geometry><material name='carbon'/></visual><collision><origin xyz='0 0 {segment_length / 2.0:.12g}'/><geometry><cylinder radius='{radius:.12g}' length='{segment_length:.12g}'/></geometry></collision></link>",
                f"<joint name='elastic_bend_x_{index}' type='revolute'><parent link='{gimbal}'/><child link='{beam}'/><axis xyz='1 0 0'/><limit lower='-0.35' upper='0.35' effort='1000' velocity='5'/></joint>",
            )
        )
        parent = beam
    head_mass = parameters.cleaning_head_mass_kg
    parts.extend(
        (
            f"<link name='elastic_cleaning_head'><inertial><origin xyz='0 0 0'/><mass value='{head_mass}'/><inertia ixx='0.008' ixy='0' ixz='0' iyy='0.008' iyz='0' izz='0.008'/></inertial><visual><geometry><box size='0.12 0.42 0.14'/></geometry><material name='head'/></visual><collision><geometry><box size='0.12 0.42 0.14'/></geometry></collision></link>",
            f"<joint name='elastic_head_fixed' type='fixed'><parent link='{parent}'/><child link='elastic_cleaning_head'/><origin xyz='0 0 {segment_length:.12g}'/></joint>",
            "</robot>",
        )
    )
    return "\n".join(parts)


def _float_vector(value: Any) -> tuple[float, ...]:
    return tuple(float(item) for item in value.detach().cpu().tolist())


def _distance(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    return sqrt(sum((a - b) ** 2 for a, b in zip(left, right, strict=True)))


class GenesisElasticMastEvaluator:
    """Run a fixed-seed load/release proof without assigning elastic coordinates."""

    def __init__(
        self,
        parameters: ElasticMastParameters | None = None,
        *,
        frame_writer: Callable[[str, object], None] | None = None,
    ) -> None:
        self.parameters = parameters or ElasticMastParameters()
        self._frame_writer = frame_writer

    def evaluate(
        self,
        *,
        extension_m: float,
        lateral_load_n: tuple[float, float] | None = None,
        load_case: ElasticMastLoadCase | None = None,
    ) -> ElasticMastEvaluation:
        parameters = self.parameters
        parameters.validate_extension(extension_m)
        if load_case is not None and lateral_load_n is not None:
            raise ValueError("select either a named load case or a lateral tip load")
        load = (
            load_case.tip_force_n
            if load_case is not None
            else lateral_load_n or (0.0, parameters.reference_lateral_load_n)
        )
        distributed = (
            load_case.hose_drag_force_n_m if load_case is not None else (0.0, 0.0)
        )
        equivalent_load = tuple(
            tip + uniform * (parameters.contracted_length_m + extension_m)
            for tip, uniform in zip(load, distributed, strict=True)
        )
        load_fault = validate_load(parameters, equivalent_load)
        if load_fault is not None:
            raise ElasticMastMechanicsError(load_fault)
        gs = get_genesis_module(parameters.seed)
        scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(
                dt=parameters.timestep_s,
                substeps=1,
                gravity=(0.0, 0.0, -9.81),
            ),
            rigid_options=gs.options.RigidOptions(enable_collision=True),
            show_viewer=False,
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "elastic_mast.urdf"
            path.write_text(elastic_mast_urdf(parameters, extension_m=extension_m))
            entity = scene.add_entity(
                gs.morphs.URDF(
                    file=str(path),
                    euler=(0.0, parameters.root_elevation_deg, 0.0),
                    fixed=True,
                    merge_fixed_links=False,
                )
            )
            camera = None
            if self._frame_writer is not None:
                camera = scene.add_camera(
                    res=(960, 720),
                    pos=(9.5, -11.0, 4.5),
                    lookat=(2.0, 0.0, 3.2),
                    up=(0.0, 0.0, 1.0),
                    fov=48.0,
                    GUI=False,
                )
            build_genesis_scene(scene)
            try:
                try:
                    return self._run(
                        scene,
                        entity,
                        extension_m,
                        load,
                        distributed,
                        load_case,
                        camera,
                    )
                except ElasticMastMechanicsError:
                    raise
                except Exception as error:
                    raise ElasticMastMechanicsError(
                        ElasticMastFault(
                            code=ElasticMastFaultCode.INVALID_MECHANICS,
                            detail=(
                                "Genesis could not produce a complete finite "
                                f"elastic-mast sequence: {type(error).__name__}"
                            ),
                        )
                    ) from error
            finally:
                scene.destroy()

    def _run(
        self,
        scene: Any,
        entity: Any,
        extension_m: float,
        load: tuple[float, float],
        distributed: tuple[float, float],
        load_case: ElasticMastLoadCase | None,
        camera: Any | None,
    ) -> ElasticMastEvaluation:
        parameters = self.parameters
        count = _segment_count(parameters, extension_m)
        length = parameters.contracted_length_m + extension_m
        segment_length = length / count
        mechanics = _segment_mechanics(parameters, extension_m)
        joints = {joint.name: joint for joint in entity.joints}
        links = {link.name: link for link in entity.links}
        y_indices = [
            joints[f"elastic_bend_y_{i}"].dofs_idx_local[0] for i in range(count)
        ]
        x_indices = [
            joints[f"elastic_bend_x_{i}"].dofs_idx_local[0] for i in range(count)
        ]
        indices = [
            item for pair in zip(y_indices, x_indices, strict=True) for item in pair
        ]
        stiffness: list[float] = []
        damping: list[float] = []
        masses = [item[1] for item in mechanics]
        for index, (_diameter, _mass, rigidity) in enumerate(mechanics):
            spring = rigidity / segment_length
            downstream_inertia = (
                parameters.cleaning_head_mass_kg
                * (length - index * segment_length) ** 2
            )
            for downstream in range(index, count):
                arm = (downstream - index + 0.5) * segment_length
                downstream_inertia += masses[downstream] * arm**2
            damper = 2.0 * parameters.damping_ratio * sqrt(spring * downstream_inertia)
            stiffness.extend((spring, spring))
            damping.extend((damper, damper))
        entity.set_dofs_stiffness(stiffness, dofs_idx_local=indices)
        entity.set_dofs_damping(damping, dofs_idx_local=indices)
        entity.set_dofs_force_range(
            [-1000.0] * len(indices),
            [1000.0] * len(indices),
            dofs_idx_local=indices,
        )
        head = links["elastic_cleaning_head"]
        undeformed_position = _float_vector(head.get_pos())
        self._capture("00-undeformed", camera)
        zero_forces = [0.0] * len(indices)
        gravity_position, gravity_speed = self._advance(
            scene,
            entity,
            head,
            zero_forces,
            parameters.settle_time_s,
            indices,
        )
        gravity = self._measurement(
            "gravity",
            parameters.settle_time_s,
            extension_m,
            gravity_position,
            gravity_position,
            gravity_speed,
            entity,
            segment_length,
        )
        self._capture("01-gravity", camera)
        force_x, force_y = load
        generalized_forces: list[float] = []
        for index in range(count):
            arm = length - index * segment_length
            torque_y = force_x * arm + distributed[0] * arm**2 / 2.0
            torque_x = -(force_y * arm + distributed[1] * arm**2 / 2.0)
            generalized_forces.extend((torque_y, torque_x))
        loaded_position, loaded_speed = self._advance(
            scene,
            entity,
            head,
            generalized_forces,
            parameters.load_time_s,
            indices,
        )
        loaded = self._measurement(
            "loaded",
            parameters.settle_time_s + parameters.load_time_s,
            extension_m,
            loaded_position,
            gravity_position,
            loaded_speed,
            entity,
            segment_length,
        )
        self._capture("02-loaded", camera)
        recovered_position, recovered_speed = self._advance(
            scene,
            entity,
            head,
            zero_forces,
            parameters.recovery_time_s,
            indices,
        )
        recovered = self._measurement(
            "recovered",
            parameters.settle_time_s
            + parameters.load_time_s
            + parameters.recovery_time_s,
            extension_m,
            recovered_position,
            gravity_position,
            recovered_speed,
            entity,
            segment_length,
        )
        self._capture("03-recovered", camera)
        faults = self._faults(loaded, recovered)
        magnitude = hypot(*load)
        return ElasticMastEvaluation(
            parameters_revision=parameters.revision,
            extension_m=extension_m,
            lateral_load_n=load,
            load_case_name=load_case.name if load_case is not None else "lateral_tip",
            distributed_hose_load_n_m=distributed,
            analytical_lateral_deflection_m=(
                analytical_load_case_deflection_m(
                    parameters, extension_m=extension_m, load_case=load_case
                )
                if load_case is not None
                else analytical_tip_deflection_m(
                    parameters, extension_m=extension_m, tip_load_n=magnitude
                )
            ),
            undeformed_head_position_m=undeformed_position,
            gravity_deflection_m=_distance(gravity_position, undeformed_position),
            gravity=gravity,
            loaded=loaded,
            recovered=recovered,
            faults=faults,
            elastic_dof_count=len(indices),
            collision_geometry_count=count + 1,
        )

    def _advance(
        self,
        scene: Any,
        entity: Any,
        head: Any,
        forces: list[float],
        duration_s: float,
        indices: list[int],
    ) -> tuple[tuple[float, ...], float]:
        steps = round(duration_s / self.parameters.timestep_s)
        speed_window = max(1, round(0.1 / self.parameters.timestep_s))
        earlier: tuple[float, ...] | None = None
        for step in range(steps):
            entity.control_dofs_force(forces, dofs_idx_local=indices)
            scene.step()
            if step == steps - speed_window - 1:
                earlier = _float_vector(head.get_pos())
        final = _float_vector(head.get_pos())
        speed = (
            0.0
            if earlier is None
            else _distance(final, earlier) / (speed_window * self.parameters.timestep_s)
        )
        return final, speed

    def _measurement(
        self,
        phase: str,
        time_s: float,
        extension_m: float,
        position: tuple[float, ...],
        gravity_position: tuple[float, ...],
        speed: float,
        entity: Any,
        segment_length: float,
    ) -> ElasticMastMeasurement:
        delta = tuple(
            value - reference
            for value, reference in zip(position, gravity_position, strict=True)
        )
        q = _float_vector(entity.get_dofs_position())
        curvature = max((abs(value) / segment_length for value in q), default=0.0)
        finite = all(isfinite(value) for value in (*position, *delta, speed, curvature))
        return ElasticMastMeasurement(
            phase=phase,
            simulation_time_s=time_s,
            extension_m=extension_m,
            head_position_m=position,
            deflection_from_gravity_m=delta,
            deflection_magnitude_m=_distance(position, gravity_position),
            maximum_curvature_rad_m=curvature,
            head_speed_m_s=speed,
            finite=finite,
        )

    def _faults(
        self,
        loaded: ElasticMastMeasurement,
        recovered: ElasticMastMeasurement,
    ) -> tuple[ElasticMastFault, ...]:
        parameters = self.parameters
        faults: list[ElasticMastFault] = []
        if not loaded.finite or not recovered.finite:
            faults.append(
                ElasticMastFault(
                    code=ElasticMastFaultCode.INVALID_MECHANICS,
                    detail="Genesis produced non-finite elastic-mast values",
                )
            )
        if (
            loaded.deflection_magnitude_m > parameters.maximum_head_deflection_m
            or loaded.maximum_curvature_rad_m > parameters.maximum_curvature_rad_m
        ):
            faults.append(
                ElasticMastFault(
                    code=ElasticMastFaultCode.EXCESSIVE_DEFLECTION,
                    detail="loaded mast exceeded its P0 deflection or curvature bound",
                )
            )
        if (
            recovered.deflection_magnitude_m > parameters.recovery_tolerance_m
            or recovered.head_speed_m_s > parameters.residual_speed_m_s
        ):
            faults.append(
                ElasticMastFault(
                    code=ElasticMastFaultCode.NON_RECOVERY,
                    detail="mast did not return to its gravity equilibrium in time",
                )
            )
        return tuple(faults)

    def _capture(self, phase: str, camera: Any | None) -> None:
        if camera is None or self._frame_writer is None:
            return
        rgb, _depth, _segmentation, _normal = camera.render(rgb=True, force_render=True)
        if rgb is not None:
            self._frame_writer(phase, rgb)
