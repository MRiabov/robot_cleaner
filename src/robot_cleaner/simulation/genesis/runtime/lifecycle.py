"""Process-global Genesis initialization, scene-atlas, and build authority."""

from __future__ import annotations

import signal as signals
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from enum import StrEnum
from functools import wraps
from importlib import import_module
from os import environ
from time import perf_counter_ns
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

GENESIS_CONTROL_TIME_STEP_S = 0.01
GENESIS_SOLVER_SUBSTEPS = 2

GENESIS_BACKEND_ENVIRONMENT_NAME = "GENESIS_COMPUTE_BACKEND"

GenesisBlueprintPreparation = Callable[[], None]


@dataclass(frozen=True)
class GenesisLifecycleMetrics:
    """Observable process-local Genesis lifecycle counts and elapsed time."""

    initialization_count: int
    scene_creation_count: int
    scene_build_count: int
    scene_teardown_count: int
    initialization_ns: int
    assembly_ns: int
    scene_build_ns: int
    reset_ns: int
    render_ns: int
    total_ns: int


@dataclass(frozen=True)
class GenesisSceneBlueprint:
    """One deterministic, spatially isolated scene contribution."""

    slot_id: str
    prepare: GenesisBlueprintPreparation
    seed: int
    fixed_world_frame: bool = False
    world_origin: tuple[float, float, float] = (4096.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if not self.slot_id or any(character.isspace() for character in self.slot_id):
            raise ValueError("GENESIS_ATLAS_SLOT_ID_INVALID")
        if self.seed < 0:
            raise ValueError("GENESIS_ATLAS_SEED_INVALID")
        if self.world_origin == (0.0, 0.0, 0.0):
            raise ValueError("GENESIS_ATLAS_WORLD_ORIGIN_UNGUARDED")


@dataclass(frozen=True)
class GenesisSceneLease:
    """A selected test's deterministic view onto one or more atlas slots."""

    slot_ids: tuple[str, ...]
    seed: int


@dataclass
class _AtlasEntityRecord:
    raw: Any
    local_name: str | None
    local_position: tuple[float, float, float]


@dataclass
class _AtlasCameraRecord:
    raw: Any
    local_position: tuple[float, float, float]
    local_lookat: tuple[float, float, float]


@dataclass
class _AtlasSlot:
    slot_id: str
    origin: tuple[float, float, float]
    seed: int
    fixed_world_frame: bool
    entities: list[_AtlasEntityRecord] = field(default_factory=list)
    cameras: list[_AtlasCameraRecord] = field(default_factory=list)
    prepared: bool = False


@dataclass
class _AtlasCall:
    atlas: GenesisSceneSession
    mode: str
    slots: tuple[_AtlasSlot, ...]
    scene_index: int = 0

    def next_scene(self) -> _AtlasSceneProxy:
        if self.scene_index >= len(self.slots):
            raise RuntimeError("GENESIS_ATLAS_UNREGISTERED_SCENE")
        slot = self.slots[self.scene_index]
        self.scene_index += 1
        return _AtlasSceneProxy(self.atlas, slot, self.mode)


class _BlueprintBuildBarrier(RuntimeError):
    pass


class _TranslatedMorph:
    def __init__(self, raw: Any, local_position: tuple[float, float, float]) -> None:
        self.raw = raw
        self.local_position = local_position

    def __getattr__(self, name: str) -> Any:
        return getattr(self.raw, name)


class _TranslatedMorphs:
    _POSITIONED_MORPHS = frozenset(
        {"Box", "Mesh", "MJCF", "Plane", "Terrain", "URDF", "USD"}
    )

    def __init__(self, raw: Any, origin: tuple[float, float, float]) -> None:
        self._raw = raw
        self._origin = origin

    def __getattr__(self, name: str) -> Any:
        constructor = getattr(self._raw, name)
        if name not in self._POSITIONED_MORPHS:
            return constructor

        def translated(*args: Any, **kwargs: Any) -> _TranslatedMorph:
            if name == "Terrain":
                kwargs = _bounded_ci_terrain_kwargs(kwargs)
            local = _position(kwargs.get("pos", (0.0, 0.0, 0.0)))
            kwargs["pos"] = _add_position(local, self._origin)
            return _TranslatedMorph(constructor(*args, **kwargs), local)

        return translated


class GenesisComputeBackend(StrEnum):
    """Device that executes Genesis solver kernels."""

    CPU = "cpu"
    GPU = "gpu"


def genesis_compute_backend() -> GenesisComputeBackend:
    """Return the requested solver device, defaulting to the portable CPU one.

    The backend is explicit rather than autodetected. Solver kernels are only
    deterministic within one device, so a run that silently switched to
    whatever accelerator happened to be present would make recorded evidence
    incomparable between machines. CPU stays the default so CI and laptops keep
    the committed behaviour; a GPU host opts in and the choice is logged with
    the run.
    """
    raw_backend = environ.get(GENESIS_BACKEND_ENVIRONMENT_NAME)
    if raw_backend is None:
        return GenesisComputeBackend.CPU
    try:
        return GenesisComputeBackend(raw_backend.strip().lower())
    except ValueError as error:
        raise RuntimeError(f"GENESIS_COMPUTE_BACKEND_INVALID:{raw_backend}") from error


def genesis_performance_mode() -> bool:
    """Return whether Genesis should optimise stepping over build time.

    Off by default, and measurement says leave it off. An identical seed-701
    render took 516 s with it on against 403 s with it off. Splitting that by
    phase disposes of the obvious explanation: build plus startup was 9.9 s on
    against 8.3 s off, while the stepped render itself went 394.7 s to 506.1 s.
    The penalty is in stepping, not compilation, so this is not a build-cost
    trade that a longer run would amortise -- Genesis already caches kernels in
    a shared 127 MB store and the scene is identical every run.

    Kept as an explicit switch rather than deleted, because the flag's effect is
    evidently workload-dependent and a different solver mix may invert it.
    """
    raw_mode = environ.get("GENESIS_PERFORMANCE_MODE")
    if raw_mode is None:
        return False
    return raw_mode.strip().lower() in {"1", "true", "yes", "on"}


def genesis_ci_terrain_grid_size() -> int | None:
    """Return the explicit ordinary-CI terrain proxy size, when enabled."""
    raw_limit = environ.get("GENESIS_CI_TERRAIN_GRID_SIZE")
    if raw_limit is None:
        return None
    try:
        limit = int(raw_limit)
    except ValueError as error:
        raise RuntimeError("GENESIS_CI_TERRAIN_GRID_SIZE_INVALID") from error
    if limit < 4:
        raise RuntimeError("GENESIS_CI_TERRAIN_GRID_SIZE_TOO_SMALL")
    return limit


def _bounded_ci_terrain_kwargs(kwargs: dict[str, Any]) -> dict[str, Any]:
    """Use a small endpoint-preserving heightfield only inside the CI atlas."""
    limit = genesis_ci_terrain_grid_size()
    if limit is None or "height_field" not in kwargs:
        return kwargs

    import numpy as np

    height_field = np.asarray(kwargs["height_field"])
    if height_field.ndim != 2 or height_field.shape[0] != height_field.shape[1]:
        raise RuntimeError("GENESIS_CI_TERRAIN_GRID_NOT_SQUARE")
    if height_field.shape[0] <= limit:
        return kwargs
    indices = np.linspace(0, height_field.shape[0] - 1, limit).astype(np.intp)
    bounded = dict(kwargs)
    bounded["height_field"] = np.ascontiguousarray(
        height_field[np.ix_(indices, indices)]
    )
    bounded["horizontal_scale"] = float(kwargs["horizontal_scale"]) * (
        (height_field.shape[0] - 1) / (limit - 1)
    )
    return bounded


def _enforce_ci_atlas_deadline(
    method: Callable[..., None],
) -> Callable[..., None]:
    """Interrupt ordinary-CI atlas construction independently from test bodies."""

    @wraps(method)
    def bounded(*args: Any, **kwargs: Any) -> None:
        raw_timeout = environ.get("GENESIS_CI_ATLAS_TIMEOUT_SECONDS")
        if raw_timeout is None:
            method(*args, **kwargs)
            return
        try:
            timeout_seconds = float(raw_timeout)
        except ValueError as error:
            raise RuntimeError("GENESIS_CI_ATLAS_TIMEOUT_INVALID") from error
        if timeout_seconds <= 0:
            raise RuntimeError("GENESIS_CI_ATLAS_TIMEOUT_INVALID")

        previous_handler = signals.getsignal(signals.SIGALRM)
        previous_timer = signals.getitimer(signals.ITIMER_REAL)

        def deadline_exceeded(_signum: int, _frame: object) -> None:
            raise RuntimeError(f"GENESIS_CI_ATLAS_TIMEOUT:{timeout_seconds:g}s")

        signals.signal(signals.SIGALRM, deadline_exceeded)
        signals.setitimer(signals.ITIMER_REAL, timeout_seconds)
        try:
            method(*args, **kwargs)
        finally:
            signals.setitimer(signals.ITIMER_REAL, *previous_timer)
            signals.signal(signals.SIGALRM, previous_handler)

    return bounded


class _SlotGenesisModule:
    def __init__(self, raw: Any, origin: tuple[float, float, float]) -> None:
        self._raw = raw
        self.morphs = _TranslatedMorphs(raw.morphs, origin)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._raw, name)


class _AtlasEntityProxy:
    def __init__(
        self, atlas: GenesisSceneSession, slot: _AtlasSlot, record: _AtlasEntityRecord
    ) -> None:
        self._atlas = atlas
        self._slot = slot
        self._record = record

    @property
    def name(self) -> str:
        if self._record.local_name is not None:
            return self._record.local_name
        return str(self._record.raw.name)

    def get_pos(self, *args: Any, **kwargs: Any) -> Any:
        return _translated_result(
            self._record.raw.get_pos(*args, **kwargs), self._execution_origin
        )

    def get_qpos(self, *args: Any, **kwargs: Any) -> Any:
        return _translated_result(
            self._record.raw.get_qpos(*args, **kwargs),
            self._execution_origin,
            coordinate_count=3,
        )

    def get_AABB(self, *args: Any, **kwargs: Any) -> Any:
        get_bounds = getattr(self._record.raw, "get_AABB", None)
        if get_bounds is None:
            get_bounds = self._record.raw.get_vAABB
        return _translated_result(get_bounds(*args, **kwargs), self._execution_origin)

    def get_vAABB(self, *args: Any, **kwargs: Any) -> Any:
        get_bounds = getattr(self._record.raw, "get_vAABB", None)
        if get_bounds is None:
            get_bounds = self._record.raw.get_AABB
        return _translated_result(get_bounds(*args, **kwargs), self._execution_origin)

    def set_pos(self, position: Sequence[float], *args: Any, **kwargs: Any) -> Any:
        return self._record.raw.set_pos(
            _add_position(_position(position), self._execution_origin), *args, **kwargs
        )

    @property
    def _execution_origin(self) -> tuple[float, float, float]:
        return self._slot.origin if self._slot.fixed_world_frame else (0.0, 0.0, 0.0)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._record.raw, name)


class _AtlasCameraProxy:
    def __init__(self, raw: Any, resolution: tuple[int, int]) -> None:
        self._raw = raw
        self._resolution = resolution

    def render(self, *args: Any, **kwargs: Any) -> Any:
        started = perf_counter_ns()
        result = self._raw.render(*args, **kwargs)
        _record_render_time(perf_counter_ns() - started)
        return tuple(_resize_camera_output(item, self._resolution) for item in result)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._raw, name)


class _AtlasSceneProxy:
    def __init__(self, atlas: GenesisSceneSession, slot: _AtlasSlot, mode: str) -> None:
        self._atlas = atlas
        self._slot = slot
        self._mode = mode
        self._entity_index = 0
        self._camera_index = 0
        self._used_entity_indices: set[int] = set()

    def add_entity(self, morph: Any, *args: Any, **kwargs: Any) -> Any:
        local_name = kwargs.get("name")
        translated = morph if isinstance(morph, _TranslatedMorph) else None
        if self._mode == "prepare":
            if translated is None:
                raise RuntimeError("GENESIS_ATLAS_UNTRANSLATED_MORPH")
            if local_name is not None:
                kwargs["name"] = f"ci.atlas.{self._slot.slot_id}.{local_name}"
            is_plane = type(translated.raw).__name__ == "Plane"
            if is_plane and self._atlas._shared_plane_entity is not None:
                raw = self._atlas._shared_plane_entity
            else:
                raw = self._atlas._master_scene.add_entity(
                    translated.raw, *args, **kwargs
                )
                if is_plane:
                    self._atlas._shared_plane_entity = raw
            record = _AtlasEntityRecord(
                raw=raw,
                local_name=local_name,
                local_position=translated.local_position,
            )
            self._slot.entities.append(record)
        else:
            self._atlas._activate(self._slot)
            matching_index = (
                next(
                    (
                        index
                        for index, candidate in enumerate(self._slot.entities)
                        if index not in self._used_entity_indices
                        and candidate.local_name == local_name
                    ),
                    len(self._slot.entities),
                )
                if local_name is not None
                else self._entity_index
            )
            if matching_index >= len(self._slot.entities):
                raise RuntimeError(f"GENESIS_ATLAS_ENTITY_REPLAY_MISMATCH:{local_name}")
            record = self._slot.entities[matching_index]
            self._used_entity_indices.add(matching_index)
        self._entity_index += 1
        return _entity_proxy(self._atlas, self._slot, record)

    def add_camera(self, **kwargs: Any) -> Any:
        local_position = _position(kwargs["pos"])
        local_lookat = _position(kwargs["lookat"])
        if self._mode == "prepare":
            translated = dict(kwargs)
            translated["pos"] = _add_position(local_position, self._slot.origin)
            translated["lookat"] = _add_position(local_lookat, self._slot.origin)
            raw = self._atlas._master_scene.add_camera(**translated)
            record = _AtlasCameraRecord(raw, local_position, local_lookat)
            self._slot.cameras.append(record)
        else:
            self._atlas._activate(self._slot)
            if self._camera_index >= len(self._slot.cameras):
                raise RuntimeError("GENESIS_ATLAS_CAMERA_REPLAY_MISMATCH")
            record = self._slot.cameras[self._camera_index]
            execution_origin = (
                self._slot.origin if self._slot.fixed_world_frame else (0.0, 0.0, 0.0)
            )
            record.raw.set_pose(
                pos=_add_position(local_position, execution_origin),
                lookat=_add_position(local_lookat, execution_origin),
            )
        self._camera_index += 1
        return _AtlasCameraProxy(record.raw, _resolution(kwargs["res"]))

    def step(self, *args: Any, **kwargs: Any) -> Any:
        self._atlas._activate(self._slot)
        return self._atlas._master_scene.step(*args, **kwargs)

    def reset(self, *args: Any, **kwargs: Any) -> Any:
        started = perf_counter_ns()
        result = self._atlas._master_scene.reset(*args, **kwargs)
        _record_reset_time(perf_counter_ns() - started)
        self._atlas._active_slot_id = None
        self._atlas._activate(self._slot)
        return result

    def destroy(self) -> None:
        """A slot never owns the process-scoped master scene."""

    def __getattr__(self, name: str) -> Any:
        return getattr(self._atlas._master_scene, name)


class GenesisSceneSession:
    """Register, build, lease, and tear down one process-scoped scene atlas."""

    def __init__(self) -> None:
        self._blueprints: dict[str, GenesisSceneBlueprint] = {}
        self._slots: dict[str, _AtlasSlot] = {}
        self._registration_frozen = False
        self._built = False
        self._closed = False
        self._module: Any | None = None
        self._master_scene: Any | None = None
        self._active_slot_id: str | None = None
        self._shared_plane_entity: Any | None = None

    def register(self, blueprint: GenesisSceneBlueprint) -> None:
        if self._registration_frozen:
            raise RuntimeError("GENESIS_ATLAS_REGISTRATION_FROZEN")
        existing = self._blueprints.get(blueprint.slot_id)
        if existing is not None and existing != blueprint:
            raise RuntimeError("GENESIS_ATLAS_SLOT_CONFLICT")
        self._blueprints[blueprint.slot_id] = blueprint

    def freeze_registration(self) -> None:
        self._registration_frozen = True

    @_enforce_ci_atlas_deadline
    def build_once(self) -> None:
        global _assembly_ns
        if self._built:
            raise RuntimeError("GENESIS_ATLAS_BUILD_ALREADY_COMPLETED")
        if not self._registration_frozen:
            raise RuntimeError("GENESIS_ATLAS_REGISTRATION_OPEN")
        if not self._blueprints:
            raise RuntimeError("GENESIS_ATLAS_EMPTY")
        self._module = get_genesis_module(
            min(item.seed for item in self._blueprints.values())
        )
        scene_options: dict[str, Any] = {
            "sim_options": self._module.options.SimOptions(
                dt=GENESIS_CONTROL_TIME_STEP_S,
                substeps=GENESIS_SOLVER_SUBSTEPS,
                gravity=(0.0, 0.0, -9.81),
            ),
            "vis_options": self._module.options.VisOptions(
                background_color=(0.72, 0.82, 0.92),
                ambient_light=(0.62, 0.62, 0.62),
                shadow=True,
                plane_reflection=False,
                show_cameras=False,
                segmentation_level="entity",
            ),
            "show_viewer": False,
        }
        rigid_options: dict[str, Any] = {
            "enable_collision": True,
            "enable_self_collision": False,
            "integrator": self._module.integrator.implicitfast,
        }
        if "GENESIS_CI_ATLAS_TIMEOUT_SECONDS" in environ:
            rigid_options.update(
                constraint_solver=self._module.constraint_solver.CG,
                use_gjk_collision=True,
            )
        scene_options["rigid_options"] = self._module.options.RigidOptions(
            **rigid_options
        )
        self._master_scene = create_genesis_scene(
            self._module,
            **scene_options,
        )
        assembly_started = perf_counter_ns()
        for blueprint in self._blueprints.values():
            slot_started = perf_counter_ns()
            slot = _AtlasSlot(
                slot_id=blueprint.slot_id,
                # Inactive entities stay beyond every ordinary camera far
                # plane. Most selected slots move to the precise local frame;
                # state-write-sensitive physics slots remain at this origin.
                origin=blueprint.world_origin,
                seed=blueprint.seed,
                fixed_world_frame=blueprint.fixed_world_frame,
            )
            self._slots[slot.slot_id] = slot
            call = _AtlasCall(self, "prepare", (slot,))
            token = _ACTIVE_ATLAS_CALL.set(call)
            try:
                blueprint.prepare()
            except _BlueprintBuildBarrier:
                slot.prepared = True
            finally:
                _ACTIVE_ATLAS_CALL.reset(token)
            if not slot.prepared:
                raise RuntimeError(
                    f"GENESIS_ATLAS_BLUEPRINT_DID_NOT_BUILD:{slot.slot_id}"
                )
            logger.info(
                "simulation.genesis_atlas_slot_prepared",
                slot_id=slot.slot_id,
                entity_count=len(slot.entities),
                camera_count=len(slot.cameras),
                elapsed_s=(perf_counter_ns() - slot_started) / 1_000_000_000,
            )
        robot_entity_count = sum(
            record.local_name == "p0_robot"
            for slot in self._slots.values()
            for record in slot.entities
        )
        expected_robot_count = int("robot" in self._slots)
        if robot_entity_count != expected_robot_count:
            raise RuntimeError(
                "GENESIS_ATLAS_ROBOT_ENTITY_BUDGET:"
                f"expected={expected_robot_count}:actual={robot_entity_count}"
            )
        _assembly_ns += perf_counter_ns() - assembly_started
        build_genesis_scene(self._master_scene)
        self._built = True

    @contextmanager
    def lease(
        self, slot_ids: Sequence[str], *, seed: int
    ) -> Iterator[GenesisSceneLease]:
        if not self._built:
            raise RuntimeError("GENESIS_ATLAS_NOT_BUILT")
        unknown = tuple(slot_id for slot_id in slot_ids if slot_id not in self._slots)
        if unknown:
            raise RuntimeError(f"GENESIS_ATLAS_UNKNOWN_SLOT:{','.join(unknown)}")
        if seed < 0:
            raise ValueError("GENESIS_ATLAS_SEED_INVALID")
        assert self._module is not None
        started = perf_counter_ns()
        self._module.set_random_seed(seed)
        self._master_scene.reset()
        _record_reset_time(perf_counter_ns() - started)
        self._active_slot_id = None
        slots = tuple(self._slots[slot_id] for slot_id in slot_ids)
        call = _AtlasCall(self, "execute", slots)
        token = _ACTIVE_ATLAS_CALL.set(call)
        try:
            yield GenesisSceneLease(tuple(slot_ids), seed)
        finally:
            _ACTIVE_ATLAS_CALL.reset(token)

    def close(self) -> None:
        global _scene_teardown_count
        if self._closed:
            return
        if self._master_scene is not None:
            self._master_scene.destroy()
            _scene_teardown_count += 1
        self._closed = True

    def warm_renderer(self) -> None:
        """Compile the shared rasterizer before function-only test deadlines."""
        if not self._built:
            raise RuntimeError("GENESIS_ATLAS_NOT_BUILT")
        selected = next(
            (slot for slot in self._slots.values() if slot.cameras),
            None,
        )
        if selected is None:
            return
        self._activate(selected)
        started = perf_counter_ns()
        selected.cameras[0].raw.render(
            rgb=True,
            segmentation=True,
            colorize_seg=True,
            normal=True,
            force_render=True,
        )
        _record_render_time(perf_counter_ns() - started)

    def _activate(self, selected: _AtlasSlot) -> None:
        if self._active_slot_id == selected.slot_id:
            return
        if self._active_slot_id is not None:
            previous = self._slots[self._active_slot_id]
            if not previous.fixed_world_frame:
                self._place_slot(previous, previous.origin)
        if not selected.fixed_world_frame:
            self._place_slot(selected, (0.0, 0.0, 0.0))
        self._active_slot_id = selected.slot_id

    @staticmethod
    def _place_slot(slot: _AtlasSlot, origin: tuple[float, float, float]) -> None:
        for record in slot.entities:
            setter = getattr(record.raw, "set_pos", None)
            if setter is not None:
                setter(_add_position(record.local_position, origin))
        for camera in slot.cameras:
            camera.raw.set_pose(
                pos=_add_position(camera.local_position, origin),
                lookat=_add_position(camera.local_lookat, origin),
            )


_genesis_module: Any | None = None
_initialization_count = 0
_scene_creation_count = 0
_scene_build_count = 0
_scene_teardown_count = 0
_initialization_ns = 0
_assembly_ns = 0
_scene_build_ns = 0
_reset_ns = 0
_render_ns = 0
_suite_started_ns = perf_counter_ns()
_ACTIVE_ATLAS_CALL: ContextVar[_AtlasCall | None] = ContextVar(
    "genesis_active_atlas_call", default=None
)


def get_genesis_module(seed: int) -> Any:
    """Initialize Genesis once per process and deterministically reseed reuse."""
    global _genesis_module
    global _initialization_count
    global _initialization_ns

    if _genesis_module is None:
        _enforce_budget("GENESIS_CI_INIT_BUDGET", _initialization_count + 1)
        module = import_module("genesis")
        backend = genesis_compute_backend()
        started = perf_counter_ns()
        module.init(
            backend=getattr(module, backend.value),
            seed=seed,
            logging_level="warning",
            # Measured, not assumed: performance mode made an identical seed-701
            # render 28% slower, and the cost is in stepping rather than build.
            performance_mode=genesis_performance_mode(),
        )
        _initialization_ns += perf_counter_ns() - started
        _initialization_count += 1
        _genesis_module = module
        logger.info("simulation.genesis_initialized", backend=backend.value, seed=seed)
    else:
        _genesis_module.set_random_seed(seed)
    call = _ACTIVE_ATLAS_CALL.get()
    if call is None:
        return _genesis_module
    slot_index = min(call.scene_index, len(call.slots) - 1)
    return _SlotGenesisModule(_genesis_module, call.slots[slot_index].origin)


def create_genesis_scene(module: Any, **options: Any) -> Any:
    """Create a standalone scene or return the selected process-atlas slot."""
    global _scene_creation_count
    call = _ACTIVE_ATLAS_CALL.get()
    if call is not None:
        return call.next_scene()
    raw_module = module._raw if isinstance(module, _SlotGenesisModule) else module
    _enforce_budget("GENESIS_CI_SCENE_BUDGET", _scene_creation_count + 1)
    _scene_creation_count += 1
    return raw_module.Scene(**options)


def build_genesis_scene(scene: Any) -> None:
    """Build a standalone scene or stop one atlas blueprint at its build barrier."""
    global _scene_build_count
    global _scene_build_ns

    if isinstance(scene, _AtlasSceneProxy):
        if scene._mode == "prepare":
            raise _BlueprintBuildBarrier
        return
    _enforce_budget("GENESIS_CI_BUILD_BUDGET", _scene_build_count + 1)
    started = perf_counter_ns()
    scene.build()
    _scene_build_ns += perf_counter_ns() - started
    _scene_build_count += 1


def release_genesis_runtime() -> None:
    """Release process-global Genesis state only at an owning process boundary."""
    global _genesis_module
    if _ACTIVE_ATLAS_CALL.get() is not None:
        return
    if _genesis_module is None:
        return
    _genesis_module.destroy()
    _genesis_module = None


def genesis_lifecycle_metrics() -> GenesisLifecycleMetrics:
    """Return the current process-local lifecycle measurements."""
    return GenesisLifecycleMetrics(
        initialization_count=_initialization_count,
        scene_creation_count=_scene_creation_count,
        scene_build_count=_scene_build_count,
        scene_teardown_count=_scene_teardown_count,
        initialization_ns=_initialization_ns,
        assembly_ns=_assembly_ns,
        scene_build_ns=_scene_build_ns,
        reset_ns=_reset_ns,
        render_ns=_render_ns,
        total_ns=perf_counter_ns() - _suite_started_ns,
    )


def _entity_proxy(
    atlas: GenesisSceneSession, slot: _AtlasSlot, record: _AtlasEntityRecord
) -> _AtlasEntityProxy:
    proxy_type = type(type(record.raw).__name__, (_AtlasEntityProxy,), {})
    return proxy_type(atlas, slot, record)


def _position(value: object) -> tuple[float, float, float]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise TypeError("GENESIS_ATLAS_POSITION_INVALID")
    components = tuple(float(component) for component in value)
    if len(components) != 3:
        raise ValueError("GENESIS_ATLAS_POSITION_INVALID")
    return components


def _resolution(value: object) -> tuple[int, int]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise TypeError("GENESIS_ATLAS_RESOLUTION_INVALID")
    components = tuple(int(component) for component in value)
    if len(components) != 2 or any(component <= 0 for component in components):
        raise ValueError("GENESIS_ATLAS_RESOLUTION_INVALID")
    return components


def _resize_camera_output(item: Any, resolution: tuple[int, int]) -> Any:
    if item is None or not hasattr(item, "shape"):
        return item
    shape = tuple(int(dimension) for dimension in item.shape)
    target_width, target_height = resolution
    if len(shape) < 2 or shape[:2] == (target_height, target_width):
        return item
    import numpy as np

    array = np.asarray(item)
    rows = np.linspace(0, array.shape[0] - 1, target_height).astype(int)
    columns = np.linspace(0, array.shape[1] - 1, target_width).astype(int)
    return array[rows][:, columns]


def _add_position(
    left: tuple[float, float, float], right: tuple[float, float, float]
) -> tuple[float, float, float]:
    return tuple(a + b for a, b in zip(left, right, strict=True))


def _translated_result(
    value: Any,
    origin: tuple[float, float, float],
    *,
    coordinate_count: int | None = None,
) -> Any:
    """Return a position-bearing tensor/array in its slot-local frame."""
    if hasattr(value, "clone"):
        translated = value.clone()
    elif hasattr(value, "copy"):
        translated = value.copy()
    else:
        translated = list(value)
    width = coordinate_count or 3
    for axis, offset in enumerate(origin[:width]):
        translated[..., axis] -= offset
    return translated


def _record_reset_time(duration_ns: int) -> None:
    global _reset_ns
    _reset_ns += duration_ns


def _record_render_time(duration_ns: int) -> None:
    global _render_ns
    _render_ns += duration_ns


def _enforce_budget(environment_name: str, attempted_count: int) -> None:
    raw_budget = environ.get(environment_name)
    if raw_budget is None:
        return
    try:
        budget = int(raw_budget)
    except ValueError as error:
        raise RuntimeError(
            f"GENESIS_LIFECYCLE_BUDGET_INVALID:{environment_name}"
        ) from error
    if budget < 0:
        raise RuntimeError(f"GENESIS_LIFECYCLE_BUDGET_INVALID:{environment_name}")
    if attempted_count > budget:
        operation = environment_name.removeprefix("GENESIS_CI_").removesuffix("_BUDGET")
        raise RuntimeError(f"GENESIS_CI_{operation}_BUDGET_EXCEEDED:{budget}")
