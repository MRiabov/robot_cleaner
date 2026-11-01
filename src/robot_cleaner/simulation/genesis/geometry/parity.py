"""Measured neutral-to-OpenUSD-to-Genesis acceptance measurement for M8 P2."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from os import sysconf
from pathlib import Path
from time import perf_counter_ns
from typing import Any, Mapping, Protocol, cast

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, OrientedBox
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    export_fixture_openusd_stage,
    openusd_stage_geometry_bounds,
)
from robot_cleaner.simulation.scene.infrastructure.fixture_geometry import (
    p1_fixture_geometry,
    p1_fixture_geometry_digest,
    p1_native_terrain_spec,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    SceneGeometry,
    world_frame_bounds,
)
from robot_cleaner.simulation.scene.models import InteractionRole

P2_PARITY_REVISION = "m8-p2-parity-v1"
P2_AABB_TOLERANCE_M = 1.0e-6


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, segmentation: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(GenesisSceneProtocol, Protocol):
    def add_camera(
        self,
        *,
        res: tuple[int, int],
        pos: tuple[float, float, float],
        lookat: tuple[float, float, float],
        up: tuple[float, float, float],
        fov: float,
        GUI: bool,
        far: float,
    ) -> _Camera: ...


class _Entity(RuntimeEntityProtocol, Protocol):
    def get_contacts(self, with_entity: object | None = None) -> dict[str, Any]: ...


class P2Bounds(BaseModel):
    """A serializable AABB measured at one named delivery step."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    minimum_m: tuple[float, float, float]
    maximum_m: tuple[float, float, float]


class P2RuntimeBinding(BaseModel):
    """One reversible neutral/USD/Genesis geometry identity chain."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str
    usd_root_prim_path: str
    usd_geometry_prim_path: str
    geometry_form: str
    interaction_role: str
    entity_name: str
    entity_locator: str
    visible: bool
    collision_enabled: bool
    neutral_bounds: P2Bounds
    usd_bounds: P2Bounds
    genesis_bounds: P2Bounds
    usd_aabb_max_error_m: float = Field(ge=0.0)
    genesis_aabb_max_error_m: float = Field(ge=0.0)
    contact_count_after_step: int = Field(ge=0)


class P2PhaseMeasurement(BaseModel):
    """One cold or warm fixture execution measured at every P2 step."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    neutral_compile_ns: int = Field(ge=0)
    usd_export_ns: int = Field(ge=0)
    usd_open_ns: int = Field(ge=0)
    genesis_assembly_ns: int = Field(ge=0)
    genesis_build_ns: int = Field(ge=0)
    genesis_reset_ns: int = Field(ge=0)
    genesis_step_ns: int = Field(ge=0)
    genesis_render_ns: int = Field(ge=0)
    runtime_pass_peak_rss_growth_bytes: int = Field(ge=0)
    openusd_stage_bytes: int = Field(ge=0)
    sidecar_bytes: int = Field(ge=0)
    prim_count: int = Field(ge=0)
    entity_count: int = Field(ge=0)
    mesh_count: int = Field(ge=0)
    material_count: int = Field(ge=0)
    render_image_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rendered_entity_count: int = Field(ge=0)


class P2NativeBoxComparison(BaseModel):
    """Parity result for a USD cube against an independently built native box."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: str
    openusd_stage_box_bounds: P2Bounds
    native_box_bounds: P2Bounds
    aabb_max_error_m: float = Field(ge=0.0)
    openusd_stage_contact_count_after_step: int = Field(ge=0)
    native_contact_count_after_step: int = Field(ge=0)
    openusd_stage_reset_aabb_max_error_m: float = Field(ge=0.0)
    native_reset_aabb_max_error_m: float = Field(ge=0.0)
    openusd_stage_build_ns: int = Field(ge=0)
    native_build_ns: int = Field(ge=0)
    openusd_stage_step_ns: int = Field(ge=0)
    native_step_ns: int = Field(ge=0)
    native_render_ns: int = Field(ge=0)
    openusd_stage_render_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    native_render_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class P2NativeJobSiteIntegration(BaseModel):
    """Proof that the USD fixture, native terrain, and URDF share one job site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    terrain_entity_name: str
    robot_entity_name: str
    terrain_bounds: P2Bounds
    robot_bounds: P2Bounds
    robot_within_terrain_xy: bool
    openusd_stage_geometry_entity_count: int = Field(ge=0)
    job_site_render_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class P2PerformanceBudget(BaseModel):
    """Checked-in upper bounds for the small fixed-seed P2 fixture."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    max_neutral_compile_ns: int = Field(gt=0)
    max_usd_export_ns: int = Field(gt=0)
    max_usd_open_ns: int = Field(gt=0)
    max_genesis_assembly_ns: int = Field(gt=0)
    max_genesis_build_ns: int = Field(gt=0)
    max_genesis_reset_ns: int = Field(gt=0)
    max_genesis_step_ns: int = Field(gt=0)
    max_genesis_render_ns: int = Field(gt=0)
    max_runtime_pass_peak_rss_growth_bytes: int = Field(gt=0)
    max_openusd_stage_bytes: int = Field(gt=0)
    max_sidecar_bytes: int = Field(gt=0)
    expected_prim_count: int = Field(gt=0)
    expected_entity_count: int = Field(gt=0)
    expected_mesh_count: int = Field(ge=0)
    expected_material_count: int = Field(ge=0)


P2_FIXTURE_BUDGET = P2PerformanceBudget(
    max_neutral_compile_ns=100_000_000,
    max_usd_export_ns=1_000_000_000,
    max_usd_open_ns=500_000_000,
    max_genesis_assembly_ns=10_000_000_000,
    max_genesis_build_ns=60_000_000_000,
    max_genesis_reset_ns=10_000_000_000,
    max_genesis_step_ns=10_000_000_000,
    max_genesis_render_ns=30_000_000_000,
    max_runtime_pass_peak_rss_growth_bytes=3 * 1024 * 1024 * 1024,
    max_openusd_stage_bytes=64 * 1024,
    max_sidecar_bytes=64 * 1024,
    expected_prim_count=5,
    expected_entity_count=6,
    expected_mesh_count=2,
    expected_material_count=0,
)


class P2ParityReport(BaseModel):
    """Machine-readable P2 measurement covering fixed-seed and runtime parity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str
    fixture_geometry_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    openusd_stage_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    sidecar_inventory_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    budget: P2PerformanceBudget
    cold: P2PhaseMeasurement
    warm: P2PhaseMeasurement
    runtime_bindings: tuple[P2RuntimeBinding, ...]
    native_box_comparison: P2NativeBoxComparison
    native_job_site_integration: P2NativeJobSiteIntegration


@dataclass(frozen=True)
class _RuntimePass:
    measurement: P2PhaseMeasurement
    bindings: tuple[P2RuntimeBinding, ...]
    sidecar: UsdSidecar
    openusd_stage_path: Path
    native_box_comparison: P2NativeBoxComparison


def verify_p2_fixture_parity(output_dir: Path) -> P2ParityReport:
    """Exercise the same neutral fixture twice and reject drift between the runs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cold = _measure_runtime_pass(output_dir / "cold", "cold")
    warm = _measure_runtime_pass(output_dir / "warm", "warm")
    if cold.sidecar != warm.sidecar:
        raise RuntimeError("P2_USD_EXPORT_NONDETERMINISTIC")
    if cold.bindings != warm.bindings:
        raise RuntimeError("P2_RUNTIME_BINDING_NONDETERMINISTIC")
    validate_p2_fixture_budget(cold.measurement)
    validate_p2_fixture_budget(warm.measurement)
    _validate_native_box_budget(cold.native_box_comparison)
    _validate_native_box_budget(warm.native_box_comparison)
    native_job_site = _verify_native_job_site_integration(
        output_dir / "native-job-site", cold.openusd_stage_path, cold.sidecar
    )
    report = P2ParityReport(
        revision=P2_PARITY_REVISION,
        fixture_geometry_digest=p1_fixture_geometry_digest(),
        openusd_stage_inventory_digest=cold.sidecar.openusd_stage_inventory_digest,
        sidecar_inventory_digest=cold.sidecar.inventory_digest,
        budget=P2_FIXTURE_BUDGET,
        cold=cold.measurement,
        warm=warm.measurement,
        runtime_bindings=cold.bindings,
        native_box_comparison=cold.native_box_comparison,
        native_job_site_integration=native_job_site,
    )
    (output_dir / "p2-fixture-parity.json").write_text(
        report.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return report


def _measure_runtime_pass(output_dir: Path, label: str) -> _RuntimePass:
    output_dir.mkdir(parents=True, exist_ok=True)
    rss_samples = [_current_rss_bytes()]
    started = perf_counter_ns()
    fixture = p1_fixture_geometry()
    p1_fixture_geometry_digest(fixture)
    neutral_compile_ns = perf_counter_ns() - started
    rss_samples.append(_current_rss_bytes())

    started = perf_counter_ns()
    sidecar = export_fixture_openusd_stage(output_dir)
    usd_export_ns = perf_counter_ns() - started
    rss_samples.append(_current_rss_bytes())
    openusd_stage_path = output_dir / "p1-fixture.usda"
    sidecar_path = output_dir / "p1-fixture.sidecar.json"

    started = perf_counter_ns()
    usd_bounds_by_id = openusd_stage_geometry_bounds(openusd_stage_path, sidecar)
    usd_open_ns = perf_counter_ns() - started
    rss_samples.append(_current_rss_bytes())

    entities: dict[str, RuntimeEntityProtocol] = {}
    started = perf_counter_ns()
    scene, _ = build_usd_fixture_scene(
        openusd_stage_path,
        sidecar,
        build=False,
        runtime_entities=entities,
    )
    genesis_assembly_ns = perf_counter_ns() - started
    rss_samples.append(_current_rss_bytes())
    typed_scene = cast(_Scene, scene)
    camera = typed_scene.add_camera(
        res=(640, 480),
        pos=(10.0, -12.0, 8.0),
        lookat=(0.0, 0.0, 1.0),
        up=(0.0, 0.0, 1.0),
        fov=48.0,
        GUI=False,
        far=100.0,
    )
    try:
        started = perf_counter_ns()
        build_genesis_scene(scene)
        genesis_build_ns = perf_counter_ns() - started
        rss_samples.append(_current_rss_bytes())
        bindings = _runtime_bindings(usd_bounds_by_id, sidecar, fixture, entities)
        reference_values = _entity_aabb(entities["fixture.nested-parent"])
        reference_bounds = _serializable_bounds(reference_values)

        started = perf_counter_ns()
        scene.reset()
        genesis_reset_ns = perf_counter_ns() - started
        rss_samples.append(_current_rss_bytes())
        openusd_stage_reset_aabb_max_error_m = _bounds_error(
            reference_values, _entity_aabb(entities["fixture.nested-parent"])
        )
        started = perf_counter_ns()
        scene.step()
        genesis_step_ns = perf_counter_ns() - started
        rss_samples.append(_current_rss_bytes())
        bindings = _with_contact_counts(bindings, sidecar, entities)
        started = perf_counter_ns()
        rgb, _, segmentation, _ = camera.render(
            rgb=True, segmentation=True, force_render=True
        )
        genesis_render_ns = perf_counter_ns() - started
        rss_samples.append(_current_rss_bytes())
        if rgb is None or segmentation is None:
            raise RuntimeError("P2_GENESIS_RENDER_INCOMPLETE")
        image_path = output_dir / f"p2-{label}-stage.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(image_path)
        rendered_entity_count = max(0, len(np.unique(np.asarray(segmentation))) - 1)
        comparison = _compare_native_box(
            output_dir,
            fixture,
            reference_bounds,
            _contact_count(entities["fixture.nested-parent"]),
            openusd_stage_reset_aabb_max_error_m,
            genesis_build_ns,
            genesis_step_ns,
            image_path,
        )
        rss_samples.append(_current_rss_bytes())
        measurement = P2PhaseMeasurement(
            neutral_compile_ns=neutral_compile_ns,
            usd_export_ns=usd_export_ns,
            usd_open_ns=usd_open_ns,
            genesis_assembly_ns=genesis_assembly_ns,
            genesis_build_ns=genesis_build_ns,
            genesis_reset_ns=genesis_reset_ns,
            genesis_step_ns=genesis_step_ns,
            genesis_render_ns=genesis_render_ns,
            runtime_pass_peak_rss_growth_bytes=max(rss_samples) - rss_samples[0],
            openusd_stage_bytes=openusd_stage_path.stat().st_size,
            sidecar_bytes=sidecar_path.stat().st_size,
            prim_count=len(sidecar.entries),
            entity_count=len(entities),
            mesh_count=sum(entry.geometry_form == "mesh" for entry in sidecar.entries),
            material_count=0,
            render_image_sha256=_digest_file(image_path),
            rendered_entity_count=rendered_entity_count,
        )
        return _RuntimePass(
            measurement, bindings, sidecar, openusd_stage_path, comparison
        )
    finally:
        scene.destroy()


def _runtime_bindings(
    usd_bounds_by_id: Mapping[
        str, tuple[tuple[float, float, float], tuple[float, float, float]]
    ],
    sidecar: UsdSidecar,
    fixture: Mapping[str, SceneGeometry],
    entities: dict[str, RuntimeEntityProtocol],
) -> tuple[P2RuntimeBinding, ...]:
    bindings: list[P2RuntimeBinding] = []
    for entry in sidecar.entries:
        neutral = fixture[entry.semantic_id]
        if not hasattr(neutral, "transform"):
            raise RuntimeError("P2_NEUTRAL_GEOMETRY_WITHOUT_TRANSFORM")
        neutral_bounds = world_frame_bounds(cast(Any, neutral))
        if neutral_bounds is None:
            raise RuntimeError("P2_NEUTRAL_GEOMETRY_WITHOUT_BOUNDS")
        raw_usd_bounds = usd_bounds_by_id.get(entry.semantic_id)
        if raw_usd_bounds is None:
            raise RuntimeError("P2_USD_GEOMETRY_BOUNDS_MISSING")
        neutral_values = _bounds_values(neutral_bounds)
        usd_values = np.asarray(raw_usd_bounds, dtype=float)
        entity = entities.get(entry.semantic_id)
        if entity is None:
            raise RuntimeError("P2_GENESIS_ENTITY_MISSING")
        if entity.name != entry.entity_name:
            raise RuntimeError("P2_GENESIS_ENTITY_NAME_MISMATCH")
        genesis_values = _entity_aabb(entity)
        usd_error = _bounds_error(neutral_values, usd_values)
        genesis_error = _bounds_error(neutral_values, genesis_values)
        if usd_error > P2_AABB_TOLERANCE_M:
            raise RuntimeError("P2_NEUTRAL_USD_BOUNDS_MISMATCH")
        if genesis_error > P2_AABB_TOLERANCE_M:
            raise RuntimeError("P2_NEUTRAL_GENESIS_BOUNDS_MISMATCH")
        bindings.append(
            P2RuntimeBinding(
                semantic_id=entry.semantic_id,
                usd_root_prim_path=entry.prim_path,
                usd_geometry_prim_path=entry.geometry_prim_path,
                geometry_form=entry.geometry_form,
                interaction_role=entry.interaction_role.value,
                entity_name=entry.entity_name,
                entity_locator=entry.entity_locator,
                visible=entry.visible,
                collision_enabled=entry.collision_enabled,
                neutral_bounds=_serializable_bounds(neutral_values),
                usd_bounds=_serializable_bounds(usd_values),
                genesis_bounds=_serializable_bounds(genesis_values),
                usd_aabb_max_error_m=usd_error,
                genesis_aabb_max_error_m=genesis_error,
                contact_count_after_step=0,
            )
        )
    if len(bindings) != len(entities) - 1:
        raise RuntimeError("P2_RUNTIME_ENTITY_MAPPING_MISMATCH")
    return tuple(bindings)


def _with_contact_counts(
    bindings: tuple[P2RuntimeBinding, ...],
    sidecar: UsdSidecar,
    entities: Mapping[str, RuntimeEntityProtocol],
) -> tuple[P2RuntimeBinding, ...]:
    entries = {entry.semantic_id: entry for entry in sidecar.entries}
    observed: list[P2RuntimeBinding] = []
    for binding in bindings:
        entry = entries[binding.semantic_id]
        count = _contact_count(
            entities[binding.semantic_id],
            missing_is_zero=entry.interaction_role is InteractionRole.KINEMATIC_VISUAL,
        )
        if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL and count != 0:
            raise RuntimeError("P2_VISUAL_ONLY_CONTACT_PRESENT")
        observed.append(binding.model_copy(update={"contact_count_after_step": count}))
    return tuple(observed)


def _compare_native_box(
    output_dir: Path,
    fixture: Mapping[str, SceneGeometry],
    openusd_stage_bounds: P2Bounds,
    openusd_stage_contact_count: int,
    openusd_stage_reset_aabb_max_error_m: float,
    openusd_stage_build_ns: int,
    openusd_stage_step_ns: int,
    openusd_stage_render: Path,
) -> P2NativeBoxComparison:
    geometry = fixture["fixture.nested-parent"]
    nested_child = fixture["fixture.nested-child"]
    if not isinstance(geometry, OrientedBox):
        raise RuntimeError("P2_NATIVE_BOX_REFERENCE_NOT_ORIENTED_BOX")
    if not isinstance(nested_child, OrientedBox):
        raise RuntimeError("P2_NATIVE_BOX_CONTACT_FIXTURE_INVALID")
    terrain = p1_native_terrain_spec()
    gs = get_genesis_module(seed=20260712)
    scene = cast(
        _Scene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            show_viewer=False,
        ),
    )
    camera = scene.add_camera(
        res=(640, 480),
        pos=(10.0, -12.0, 8.0),
        lookat=(0.0, 0.0, 1.0),
        up=(0.0, 0.0, 1.0),
        fov=48.0,
        GUI=False,
        far=100.0,
    )
    try:
        scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.asarray(terrain.height_field, dtype=np.int16),
                horizontal_scale=terrain.horizontal_scale_m,
                vertical_scale=terrain.vertical_scale_m,
                pos=(
                    terrain.position_m.x_m,
                    terrain.position_m.y_m,
                    terrain.position_m.z_m,
                ),
            ),
            name=terrain.semantic_id,
        )
        entity = cast(
            _Entity,
            scene.add_entity(
                gs.morphs.Box(
                    pos=(
                        geometry.transform.translation.x_m,
                        geometry.transform.translation.y_m,
                        geometry.transform.translation.z_m,
                    ),
                    size=(geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
                    euler=(
                        geometry.transform.roll_deg,
                        geometry.transform.pitch_deg,
                        geometry.transform.yaw_deg,
                    ),
                    fixed=True,
                    collision=True,
                ),
                name="fixture.nested-parent.native-reference",
            ),
        )
        scene.add_entity(
            gs.morphs.Box(
                pos=(
                    nested_child.transform.translation.x_m,
                    nested_child.transform.translation.y_m,
                    nested_child.transform.translation.z_m,
                ),
                size=(
                    nested_child.size_x_m,
                    nested_child.size_y_m,
                    nested_child.size_z_m,
                ),
                euler=(
                    nested_child.transform.roll_deg,
                    nested_child.transform.pitch_deg,
                    nested_child.transform.yaw_deg,
                ),
                fixed=False,
                collision=True,
            ),
            name="fixture.nested-child.native-contact-reference",
        )
        started = perf_counter_ns()
        build_genesis_scene(scene)
        native_build_ns = perf_counter_ns() - started
        native_values = _entity_aabb(entity)
        aabb_error = _bounds_error(_bounds_values(openusd_stage_bounds), native_values)
        if aabb_error > P2_AABB_TOLERANCE_M:
            raise RuntimeError("P2_NATIVE_BOX_AABB_MISMATCH")
        pre_reset_values = native_values
        scene.reset()
        reset_error = _bounds_error(pre_reset_values, _entity_aabb(entity))
        started = perf_counter_ns()
        scene.step()
        native_step_ns = perf_counter_ns() - started
        native_contact_count = _contact_count(entity)
        if native_contact_count != openusd_stage_contact_count:
            raise RuntimeError("P2_NATIVE_BOX_CONTACT_MISMATCH")
        started = perf_counter_ns()
        rgb, _, _, _ = camera.render(rgb=True, segmentation=False, force_render=True)
        native_render_ns = perf_counter_ns() - started
        if rgb is None:
            raise RuntimeError("P2_NATIVE_BOX_RENDER_MISSING")
        native_render = output_dir / "p2-native-box.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(native_render)
        return P2NativeBoxComparison(
            semantic_id="fixture.nested-parent",
            openusd_stage_box_bounds=openusd_stage_bounds,
            native_box_bounds=_serializable_bounds(native_values),
            aabb_max_error_m=aabb_error,
            openusd_stage_contact_count_after_step=openusd_stage_contact_count,
            native_contact_count_after_step=native_contact_count,
            openusd_stage_reset_aabb_max_error_m=openusd_stage_reset_aabb_max_error_m,
            native_reset_aabb_max_error_m=reset_error,
            openusd_stage_build_ns=openusd_stage_build_ns,
            native_build_ns=native_build_ns,
            openusd_stage_step_ns=openusd_stage_step_ns,
            native_step_ns=native_step_ns,
            native_render_ns=native_render_ns,
            openusd_stage_render_sha256=_digest_file(openusd_stage_render),
            native_render_sha256=_digest_file(native_render),
        )
    finally:
        scene.destroy()


def _verify_native_job_site_integration(
    output_dir: Path, openusd_stage_path: Path, sidecar: UsdSidecar
) -> P2NativeJobSiteIntegration:
    """Build the mixed USD/native P2 scene with the actual robot description."""
    terrain = p1_native_terrain_spec()
    entities: dict[str, RuntimeEntityProtocol] = {}
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_path,
        sidecar,
        build=False,
        terrain_height_field=np.asarray(terrain.height_field, dtype=np.int16),
        terrain_horizontal_scale_m=terrain.horizontal_scale_m,
        terrain_vertical_scale_m=terrain.vertical_scale_m,
        terrain_position=(
            terrain.position_m.x_m,
            terrain.position_m.y_m,
            terrain.position_m.z_m,
        ),
        native_terrain_semantic_id=terrain.semantic_id,
        runtime_entities=entities,
    )
    typed_scene = cast(_Scene, scene)
    camera = typed_scene.add_camera(
        res=(640, 480),
        pos=(10.0, -12.0, 7.0),
        lookat=(0.0, 0.0, 0.8),
        up=(0.0, 0.0, 1.0),
        fov=48.0,
        GUI=False,
        far=100.0,
    )
    try:
        gs = get_genesis_module(seed=20260712)
        robot = cast(
            _Entity,
            scene.add_entity(
                gs.morphs.URDF(
                    file=str(robot_description_path()),
                    pos=(4.0, -4.0, 0.2),
                    fixed=True,
                    merge_fixed_links=False,
                ),
                name="m8.p2.robot",
            ),
        )
        build_genesis_scene(scene)
        scene.step()
        terrain_entity = entities.get(terrain.semantic_id)
        if terrain_entity is None or terrain_entity.name != terrain.semantic_id:
            raise RuntimeError("P2_NATIVE_TERRAIN_ENTITY_MISSING")
        if robot.name != "m8.p2.robot":
            raise RuntimeError("P2_NATIVE_ROBOT_ENTITY_NAME_MISMATCH")
        if len(mapping) != len(sidecar.entries):
            raise RuntimeError("P2_OPENUSD_STAGE_ENTITY_MAPPING_INCOMPLETE")
        terrain_values = _entity_aabb(terrain_entity)
        robot_values = _entity_aabb(robot)
        within = bool(
            np.all(robot_values[0, :2] >= terrain_values[0, :2])
            and np.all(robot_values[1, :2] <= terrain_values[1, :2])
        )
        if not within:
            raise RuntimeError("P2_NATIVE_ROBOT_OUTSIDE_TERRAIN_FRAME")
        rgb, _, _, _ = camera.render(rgb=True, segmentation=False, force_render=True)
        if rgb is None:
            raise RuntimeError("P2_NATIVE_JOB_SITE_RENDER_MISSING")
        output_dir.mkdir(parents=True, exist_ok=True)
        image_path = output_dir / "p2-native-terrain-robot.png"
        Image.fromarray(np.asarray(rgb).astype(np.uint8)).save(image_path)
        return P2NativeJobSiteIntegration(
            terrain_entity_name=terrain_entity.name,
            robot_entity_name=robot.name,
            terrain_bounds=_serializable_bounds(terrain_values),
            robot_bounds=_serializable_bounds(robot_values),
            robot_within_terrain_xy=within,
            openusd_stage_geometry_entity_count=len(mapping),
            job_site_render_sha256=_digest_file(image_path),
        )
    finally:
        scene.destroy()


def _entity_aabb(entity: RuntimeEntityProtocol) -> np.ndarray:
    try:
        raw = entity.get_AABB()
    except AttributeError:
        raw = entity.get_vAABB()
    values = np.asarray(raw.cpu().numpy(), dtype=float)
    if values.shape != (2, 3):
        raise RuntimeError("P2_GENESIS_AABB_SHAPE_INVALID")
    return values


def _serializable_bounds(values: np.ndarray) -> P2Bounds:
    if values.shape != (2, 3):
        raise RuntimeError("P2_AABB_SHAPE_INVALID")
    return P2Bounds(
        minimum_m=(
            float(values[0, 0]),
            float(values[0, 1]),
            float(values[0, 2]),
        ),
        maximum_m=(
            float(values[1, 0]),
            float(values[1, 1]),
            float(values[1, 2]),
        ),
    )


def _bounds_values(bounds: Bounds3D | P2Bounds) -> np.ndarray:
    if isinstance(bounds, Bounds3D):
        return np.asarray(
            (
                (bounds.minimum.x_m, bounds.minimum.y_m, bounds.minimum.z_m),
                (bounds.maximum.x_m, bounds.maximum.y_m, bounds.maximum.z_m),
            ),
            dtype=float,
        )
    return np.asarray(
        (bounds.minimum_m, bounds.maximum_m),
        dtype=float,
    )


def _bounds_error(first: np.ndarray, second: np.ndarray) -> float:
    return float(np.max(np.abs(first - second)))


def _contact_count(
    entity: RuntimeEntityProtocol, *, missing_is_zero: bool = False
) -> int:
    if not hasattr(entity, "get_contacts"):
        if missing_is_zero:
            return 0
        raise RuntimeError("P2_COLLIDABLE_ENTITY_CONTACT_API_MISSING")
    contacts = cast(_Entity, entity).get_contacts()
    return len(contacts["geom_a"])


def _current_rss_bytes() -> int:
    """Return current Linux RSS, without inheriting a test worker's high-water mark."""
    values = Path("/proc/self/statm").read_text(encoding="utf-8").split()
    if len(values) < 2:
        raise RuntimeError("P2_CURRENT_RSS_UNAVAILABLE")
    return int(values[1]) * int(sysconf("SC_PAGE_SIZE"))


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def validate_p2_fixture_budget(measurement: P2PhaseMeasurement) -> None:
    limits = (
        (
            "neutral_compile_ns",
            measurement.neutral_compile_ns,
            P2_FIXTURE_BUDGET.max_neutral_compile_ns,
        ),
        (
            "usd_export_ns",
            measurement.usd_export_ns,
            P2_FIXTURE_BUDGET.max_usd_export_ns,
        ),
        ("usd_open_ns", measurement.usd_open_ns, P2_FIXTURE_BUDGET.max_usd_open_ns),
        (
            "genesis_assembly_ns",
            measurement.genesis_assembly_ns,
            P2_FIXTURE_BUDGET.max_genesis_assembly_ns,
        ),
        (
            "genesis_build_ns",
            measurement.genesis_build_ns,
            P2_FIXTURE_BUDGET.max_genesis_build_ns,
        ),
        (
            "genesis_reset_ns",
            measurement.genesis_reset_ns,
            P2_FIXTURE_BUDGET.max_genesis_reset_ns,
        ),
        (
            "genesis_step_ns",
            measurement.genesis_step_ns,
            P2_FIXTURE_BUDGET.max_genesis_step_ns,
        ),
        (
            "genesis_render_ns",
            measurement.genesis_render_ns,
            P2_FIXTURE_BUDGET.max_genesis_render_ns,
        ),
        (
            "runtime_pass_peak_rss_growth_bytes",
            measurement.runtime_pass_peak_rss_growth_bytes,
            P2_FIXTURE_BUDGET.max_runtime_pass_peak_rss_growth_bytes,
        ),
        (
            "openusd_stage_bytes",
            measurement.openusd_stage_bytes,
            P2_FIXTURE_BUDGET.max_openusd_stage_bytes,
        ),
        (
            "sidecar_bytes",
            measurement.sidecar_bytes,
            P2_FIXTURE_BUDGET.max_sidecar_bytes,
        ),
    )
    for field, value, maximum in limits:
        if value > maximum:
            raise RuntimeError(f"P2_FIXTURE_PERFORMANCE_BUDGET_EXCEEDED:{field}")
    if (
        measurement.prim_count != P2_FIXTURE_BUDGET.expected_prim_count
        or measurement.entity_count != P2_FIXTURE_BUDGET.expected_entity_count
        or measurement.mesh_count != P2_FIXTURE_BUDGET.expected_mesh_count
        or measurement.material_count != P2_FIXTURE_BUDGET.expected_material_count
    ):
        raise RuntimeError("P2_FIXTURE_INVENTORY_BUDGET_EXCEEDED")


def _validate_native_box_budget(comparison: P2NativeBoxComparison) -> None:
    if (
        comparison.native_build_ns > P2_FIXTURE_BUDGET.max_genesis_build_ns
        or comparison.native_step_ns > P2_FIXTURE_BUDGET.max_genesis_step_ns
        or comparison.native_render_ns > P2_FIXTURE_BUDGET.max_genesis_render_ns
    ):
        raise RuntimeError("P2_NATIVE_BOX_PERFORMANCE_BUDGET_EXCEEDED")
