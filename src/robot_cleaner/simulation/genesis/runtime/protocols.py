"""Structural typing contracts for the Genesis runtime boundary."""

from collections.abc import Sequence
from typing import Protocol


class _ArrayLike(Protocol):
    def tolist(self) -> object: ...


class _TensorLike(Protocol):
    def detach(self) -> "_TensorLike": ...

    def cpu(self) -> "_TensorLike": ...

    def tolist(self) -> object: ...


class _GenesisJoint(Protocol):
    name: str
    dofs_idx_local: Sequence[int]
    dofs_limit: _ArrayLike


class _GenesisLink(Protocol):
    name: str
    idx: int
    idx_local: int

    def get_pos(self) -> _TensorLike: ...

    def get_quat(self) -> _TensorLike: ...

    def get_vel(self) -> _TensorLike: ...

    def get_ang(self) -> _TensorLike: ...


class GenesisEntityProtocol(Protocol):
    n_dofs: int
    joints: Sequence[_GenesisJoint]
    links: Sequence[_GenesisLink]

    def get_qpos(self) -> _TensorLike: ...

    def get_dofs_position(self) -> _TensorLike: ...

    def get_dofs_velocity(self) -> _TensorLike: ...

    def get_links_net_contact_force(self) -> _TensorLike: ...

    def set_dofs_velocity(
        self, velocity: Sequence[float], dofs_idx_local: Sequence[int]
    ) -> None: ...


class GenesisCameraProtocol(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...

    def set_dofs_position(
        self,
        position: Sequence[float],
        dofs_idx_local: Sequence[int],
        *,
        zero_velocity: bool = False,
    ) -> None: ...


class GenesisViewerProtocol(Protocol):
    def register_keybinds(self, *keybinds: object, overwrite: bool) -> None: ...

    def add_plugin(self, plugin: object) -> object: ...


class GenesisSceneProtocol(Protocol):
    viewer: GenesisViewerProtocol

    def add_entity(
        self,
        morph: object,
        material: object | None = None,
        surface: object | None = None,
        name: str | None = None,
    ) -> GenesisEntityProtocol: ...

    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
    ) -> GenesisCameraProtocol: ...

    def build(self) -> None: ...

    def step(
        self,
        *,
        update_visualizer: bool = True,
        refresh_visualizer: bool = True,
    ) -> None: ...

    def reset(self) -> None: ...

    def destroy(self) -> None: ...


class _CameraProtocol(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _OptionsNamespace(Protocol):
    def ViewerOptions(
        self, *, enable_help_text: bool, enable_default_keybinds: bool
    ) -> object: ...

    def SimOptions(
        self,
        *,
        dt: float,
        substeps: int = 1,
        gravity: tuple[float, float, float],
    ) -> object: ...

    def VisOptions(
        self,
        *,
        background_color: tuple[float, float, float],
        ambient_light: tuple[float, float, float],
        shadow: bool,
        plane_reflection: bool,
        show_cameras: bool = False,
        segmentation_level: str = "entity",
    ) -> object: ...

    def PBDOptions(
        self,
        *,
        dt: float,
        gravity: tuple[float, float, float],
        particle_size: float,
        max_stretch_solver_iterations: int,
        max_bending_solver_iterations: int,
        max_volume_solver_iterations: int,
        lower_bound: tuple[float, float, float],
        upper_bound: tuple[float, float, float],
    ) -> object: ...

    def RigidOptions(
        self,
        *,
        enable_collision: bool,
        enable_self_collision: bool,
        integrator: object | None = None,
    ) -> object: ...


class _MorphsNamespace(Protocol):
    def Plane(self) -> object: ...

    def Box(
        self,
        *,
        pos: tuple[float, float, float],
        size: tuple[float, float, float],
        euler: tuple[float, float, float] | None = None,
        fixed: bool = False,
        collision: bool = True,
    ) -> object: ...

    def Terrain(
        self,
        *,
        height_field: object,
        horizontal_scale: float,
        vertical_scale: float,
        pos: tuple[float, float, float],
    ) -> object: ...

    def Mesh(
        self,
        *,
        file: str,
        fixed: bool,
        collision: bool,
        visualization: bool = True,
        pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
        euler: tuple[float, float, float] | None = None,
    ) -> object: ...

    def USD(
        self, *, file: str, fixed: bool, collision: bool, prim_path: str | None = None
    ) -> object: ...

    def URDF(
        self,
        *,
        file: str,
        pos: tuple[float, float, float],
        fixed: bool,
        merge_fixed_links: bool,
        collision: bool = True,
    ) -> object: ...


class _PBDMaterialsNamespace(Protocol):
    def Elastic(self, **kwargs: float) -> object: ...


class _MaterialsNamespace(Protocol):
    PBD: _PBDMaterialsNamespace

    def Kinematic(self) -> object: ...

    def Rigid(
        self,
        *,
        sdf_min_res: int = 32,
        sdf_max_res: int = 128,
    ) -> object: ...


class _SurfacesNamespace(Protocol):
    def Default(
        self,
        *,
        color: tuple[float, float, float],
        opacity: float | None = None,
        double_sided: bool | None = None,
    ) -> object: ...

    def Rough(
        self,
        *,
        color: tuple[float, float, float],
        vis_mode: str | None = None,
    ) -> object: ...


class _IntegratorNamespace(Protocol):
    implicitfast: object


class _GenesisModule(Protocol):
    cpu: object
    integrator: _IntegratorNamespace
    options: _OptionsNamespace
    morphs: _MorphsNamespace
    materials: _MaterialsNamespace
    surfaces: _SurfacesNamespace

    def init(
        self,
        *,
        backend: object,
        seed: int,
        logging_level: str,
        performance_mode: bool,
    ) -> None: ...

    def set_random_seed(self, seed: int) -> None: ...

    def destroy(self) -> None: ...

    def Scene(
        self,
        *,
        sim_options: object,
        pbd_options: object | None = None,
        vis_options: object | None = None,
        viewer_options: object | None = None,
        show_viewer: bool,
    ) -> GenesisSceneProtocol: ...
