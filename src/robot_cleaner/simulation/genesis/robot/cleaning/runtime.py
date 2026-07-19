"""R5 materialization and aggregate observation of the accepted R4 brush."""

from math import cos, degrees, sin
from statistics import fmean
from typing import Protocol, cast

from robot_cleaner.simulation.genesis.robot.cleaning.geometry import (
    brush_world_center,
    head_origin,
    pane_front_x,
)
from robot_cleaner.simulation.robot.brush import BrushParameters


class _TensorLike(Protocol):
    def detach(self) -> "_TensorLike": ...

    def cpu(self) -> "_TensorLike": ...

    def tolist(self) -> object: ...


class _ArrayLike(Protocol):
    def tolist(self) -> object: ...


class _Link(Protocol):
    name: str
    idx: int
    idx_local: int

    def get_pos(self) -> _TensorLike: ...

    def get_quat(self) -> _TensorLike: ...


class _Robot(Protocol):
    links: tuple[_Link, ...] | list[_Link]

    def get_dofs_position(self) -> _TensorLike: ...


class _BrushEntity(Protocol):
    n_particles: int

    def get_particles_pos(self) -> _TensorLike: ...

    def fix_particles_to_link(
        self, link_idx: int, particles_idx_local: list[int]
    ) -> None: ...


class _Morphs(Protocol):
    def Box(self, **kwargs: object) -> object: ...


class _PBDMaterials(Protocol):
    def Elastic(self, **kwargs: float) -> object: ...


class _Materials(Protocol):
    PBD: _PBDMaterials


class _Surfaces(Protocol):
    def Rough(self, **kwargs: object) -> object: ...

    def Default(self, **kwargs: object) -> object: ...


class _Genesis(Protocol):
    morphs: _Morphs
    materials: _Materials
    surfaces: _Surfaces


class _Scene(Protocol):
    def add_entity(
        self,
        morph: object,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> object: ...


def add_runtime_brush(
    genesis: object,
    scene: object,
    parameters: BrushParameters,
    *,
    include_contact_fixture: bool,
) -> object:
    """Add the one accepted PBD entity and optional focused R4 pane before build."""
    gs = cast(_Genesis, genesis)
    target_scene = cast(_Scene, scene)
    brush = target_scene.add_entity(
        gs.morphs.Box(
            pos=brush_world_center(parameters),
            euler=(0.0, degrees(parameters.rest_elevation_rad), 0.0),
            size=parameters.brush_size_m,
        ),
        material=gs.materials.PBD.Elastic(
            rho=parameters.density_kg_m3,
            static_friction=parameters.static_friction,
            kinetic_friction=parameters.kinetic_friction,
            stretch_compliance=parameters.stretch_compliance_m_n,
            bending_compliance=parameters.bending_compliance_rad_n,
            volume_compliance=parameters.volume_compliance_m3_n,
            stretch_relaxation=parameters.stretch_relaxation,
            bending_relaxation=parameters.bending_relaxation,
            volume_relaxation=parameters.volume_relaxation,
        ),
        surface=gs.surfaces.Rough(color=(0.05, 0.82, 0.67), vis_mode="particle"),
        name="coarse_elastic_brush",
    )
    if include_contact_fixture:
        pane_y, pane_z = parameters.pane_size_yz_m
        target_scene.add_entity(
            gs.morphs.Box(
                pos=(
                    pane_front_x(parameters) + parameters.pane_thickness_m / 2.0,
                    0.0,
                    head_origin(parameters.rest_elevation_rad)[1],
                ),
                size=(parameters.pane_thickness_m, pane_y, pane_z),
                fixed=True,
                collision=True,
            ),
            surface=gs.surfaces.Default(color=(0.62, 0.78, 0.90), opacity=0.35),
            name="r4_fixed_pane",
        )
    return brush


class GenesisRuntimeBrush:
    """Attach the PBD backing and expose only aggregate capability measurements."""

    def __init__(
        self, entity: object, robot: object, parameters: BrushParameters
    ) -> None:
        self.parameters = parameters
        self._entity = cast(_BrushEntity, entity)
        self._robot = cast(_Robot, robot)
        self._head: _Link | None = None
        self._exposed_indices: tuple[int, ...] = ()
        self._rest_mean_depth_m: float | None = None
        self._attach_backing()

    @property
    def particle_count(self) -> int:
        return self._entity.n_particles

    def record_rest_depth(self) -> None:
        self._rest_mean_depth_m = self._mean_exposed_depth()

    def compression_m(self) -> float:
        if self._rest_mean_depth_m is None:
            raise RuntimeError("brush rest depth has not been recorded")
        return self._rest_mean_depth_m - self._mean_exposed_depth()

    def _attach_backing(self) -> None:
        links = {link.name: link for link in self._robot.links}
        head = links.get("cleaning_head")
        if head is None:
            raise ValueError("Genesis model contract missing cleaning_head link")
        self._head = head
        positions = _float_matrix(self._entity.get_particles_pos())
        normal = (
            cos(self.parameters.rest_elevation_rad),
            0.0,
            -sin(self.parameters.rest_elevation_rad),
        )
        projections = [_dot(position, normal) for position in positions]
        minimum = min(projections)
        maximum = max(projections)
        attached = [
            index
            for index, projection in enumerate(projections)
            if projection <= minimum + self.parameters.backing_layer_thickness_m
        ]
        exposed = tuple(
            index
            for index, projection in enumerate(projections)
            if projection >= maximum - self.parameters.particle_size_m * 0.6
        )
        if not attached or not exposed or len(attached) >= len(positions):
            raise RuntimeError("R5 brush backing layer did not resolve")
        self._exposed_indices = exposed
        self._entity.fix_particles_to_link(head.idx, attached)

    def _mean_exposed_depth(self) -> float:
        positions = _float_matrix(self._entity.get_particles_pos())
        if self._head is None:
            raise RuntimeError("brush cleaning-head link is unavailable")
        head_position = _float_vector(self._head.get_pos(), expected_length=3)
        head_quaternion = _float_vector(self._head.get_quat(), expected_length=4)
        return fmean(
            _rotate_vector_inverse(
                head_quaternion,
                tuple(
                    coordinate - origin
                    for coordinate, origin in zip(
                        positions[index], head_position, strict=True
                    )
                ),
            )[0]
            for index in self._exposed_indices
        )


def _dot(first: list[float], second: tuple[float, float, float]) -> float:
    return sum(value * axis for value, axis in zip(first, second, strict=True))


def _float_matrix(value: _TensorLike | _ArrayLike) -> list[list[float]]:
    raw = value.tolist()
    if not isinstance(raw, list):
        raise TypeError("Genesis array did not produce a matrix")
    matrix: list[list[float]] = []
    for row in cast(list[object], raw):
        if not isinstance(row, list):
            raise TypeError("Genesis array matrix contained a non-row value")
        matrix.append([float(item) for item in cast(list[float], row)])
    return matrix


def _float_vector(
    value: _TensorLike | _ArrayLike, *, expected_length: int
) -> tuple[float, ...]:
    raw = value.tolist()
    if not isinstance(raw, list) or len(raw) != expected_length:
        raise TypeError("Genesis array did not produce the expected vector")
    return tuple(float(item) for item in cast(list[float], raw))


def _rotate_vector_inverse(
    quaternion_wxyz: tuple[float, ...], vector: tuple[float, float, float]
) -> tuple[float, float, float]:
    w, x, y, z = quaternion_wxyz
    return _rotate_vector((w, -x, -y, -z), vector)


def _rotate_vector(
    quaternion_wxyz: tuple[float, float, float, float],
    vector: tuple[float, float, float],
) -> tuple[float, float, float]:
    w, x, y, z = quaternion_wxyz
    vx, vy, vz = vector
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (
        vx + w * tx + y * tz - z * ty,
        vy + w * ty + z * tx - x * tz,
        vz + w * tz + x * ty - y * tx,
    )
