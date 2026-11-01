"""Genesis-only loading of generated OpenUSD scene stages."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Callable, Mapping, Protocol, cast

import numpy as np
from PIL import Image
from pxr import Usd, UsdGeom

from robot_cleaner.simulation.genesis.geometry.static_aggregate import (
    STATIC_COLLIDABLE_AGGREGATE_NAME,
    STATIC_COLLIDABLE_AGGREGATE_PRIM_PATH,
    write_static_collidable_aggregate_usd,
)
from robot_cleaner.simulation.genesis.geometry.terrain_proxy import (
    write_ci_heightfield_mesh,
    write_cropped_heightfield_mesh,
)
from robot_cleaner.simulation.genesis.geometry.usd_meshes import runtime_mesh_path
from robot_cleaner.simulation.genesis.geometry.visual_batch import (
    add_static_visual_batches,
)
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
    genesis_ci_terrain_grid_size,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol
from robot_cleaner.simulation.genesis.runtime.viewer_controls import (
    manual_viewer_options,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.scene.models import InteractionRole


class RuntimeEntityProtocol(Protocol):
    """Observed Genesis entity used to bind a render to the runtime snapshot."""

    name: str

    def get_AABB(self) -> Any: ...

    def get_vAABB(self) -> Any: ...

    def get_vverts(self) -> Any: ...

    def set_vverts(self, vertices: Any) -> Any: ...

    def set_pos(
        self,
        pos: Any,
        envs_idx: Any = None,
        *,
        zero_velocity: bool = False,
        relative: bool = True,
        skip_forward: bool = False,
    ) -> Any: ...


@dataclass(frozen=True)
class ReviewUvMapping:
    """Metric tiled-UV selection for one visual-only review primitive."""

    physical_size_m: tuple[float, float]
    rotation_quadrants: int
    offset_u: float
    offset_v: float


@dataclass(frozen=True)
class SceneContentToggles:
    """Granular selection of what visual dressing a build creates.

    Collision is governed separately by ``visual_only``; these toggles only add
    or remove *visual* work created inside the entity loop, so a
    physics/eval build can drop everything a camera would need without touching
    contact measurement.  Review lighting and neighbourhood (O9) dressing stay
    caller-level concerns (``review_lighting`` and ``excluded_visual_semantic_ids``
    on :func:`build_usd_fixture_scene`); the presets below set matching values
    for those where the caller wires them.  Every field defaults to ``True`` so
    an unmodified build is byte-identical to the historical behaviour.  Combine
    the named presets with :func:`dataclasses.replace` for intermediate
    combinations (e.g. textures on, neighbourhood dressing off).
    """

    # Build KINEMATIC_VISUAL entities at all.  When false they are never
    # added; they carry no collision, so omitting them cannot change contacts.
    include_kinematic_visuals: bool = True
    # Resolve material/UV/opacity/runtime textures.  When false, entities fall
    # back to flat colours only.
    include_textures: bool = True
    # Add the low-poly surrounding terrain ring outside the collidable crop.
    # Only meaningful when a terrain collision crop is supplied.
    include_surround_terrain_visual: bool = True

    @classmethod
    def physics_eval_only(cls) -> "SceneContentToggles":
        """Colours and collidables only; all KINEMATIC_VISUAL dressing gone."""
        return cls(
            include_kinematic_visuals=False,
            include_textures=False,
            include_surround_terrain_visual=False,
        )

    @classmethod
    def rendering(cls) -> "SceneContentToggles":
        """Full visual dressing (the historical default)."""
        return cls()

    @classmethod
    def fast_rendering(cls) -> "SceneContentToggles":
        """Dressed cameras with textures but without neighbourhood dressing.

        The neighbourhood (O9) drop is applied by the caller via
        ``excluded_visual_semantic_ids``; this preset keeps textures and
        KINEMATIC_VISUAL entities so the frame still reads as a real scene.
        """
        return cls()


def _terrain_material(
    gs: Any,
    *,
    terrain_colour: tuple[float, float, float] | None,
    terrain_diffuse_texture: np.ndarray | None,
) -> Any:
    """Construct one valid Genesis terrain material mode.

    Genesis deliberately rejects a colour multiplier alongside a diffuse
    texture.  Supplying either one is sufficient; textured terrain uses the
    image's unmodified RGB values.
    """
    if terrain_diffuse_texture is not None:
        return gs.surfaces.Default(
            diffuse_texture=gs.textures.ImageTexture(
                image_array=terrain_diffuse_texture
            ),
            double_sided=True,
        )
    return gs.surfaces.Default(color=terrain_colour, double_sided=True)


def _runtime_texture_material(gs: Any, texture_path: Path) -> Any:
    """Bind imported RGB and alpha explicitly for Genesis rasterization."""
    rgba = np.asarray(Image.open(texture_path).convert("RGBA"), dtype=np.uint8)
    # The catalogue resize keeps edge-bleed RGB under near-opaque resampling
    # values.  A foliage cutout is a hard mask: admitting those pixels exposes
    # the atlas padding as flat cards in Genesis.
    opacity = np.where(rgba[:, :, 3] >= 254, 255, 0).astype(np.uint8)
    return gs.surfaces.Default(
        diffuse_texture=gs.textures.ImageTexture(image_array=rgba[:, :, :3]),
        opacity_texture=gs.textures.ImageTexture(
            image_array=opacity, encoding="linear"
        ),
        double_sided=True,
    )


def _static_aggregate_morph(
    gs: Any, aggregate_path: Path, *, visualization: bool = True
) -> Any:
    """Load static collision shapes without per-semantic solver topology."""
    return gs.morphs.USD(
        file=str(aggregate_path),
        prim_path=STATIC_COLLIDABLE_AGGREGATE_PRIM_PATH,
        fixed=True,
        visualization=visualization,
        collision=True,
        # These low-resolution source meshes already carry the collision
        # representation accepted by the compiler.
        convexify=False,
        watertighten=0,
    )


def build_usd_fixture_scene(
    openusd_stage_path: Path,
    sidecar: UsdSidecar,
    *,
    seed: int = 20260712,
    solver_substeps: int = 1,
    accepted_runtime_rigid_options: bool = False,
    material_colours: dict[str, tuple[float, float, float]] | None = None,
    material_opacity_textures: Mapping[str, tuple[np.ndarray, float]] | None = None,
    material_opacity_texture_variants: Mapping[
        str, tuple[tuple[str, np.ndarray, float], ...]
    ]
    | None = None,
    material_resolver: Callable[[Any, str, bool], Any] | None = None,
    review_uv_resolver: Callable[[str], ReviewUvMapping | None] | None = None,
    build: bool = True,
    terrain_height_field: np.ndarray | None = None,
    terrain_profile: ResidentialTerrainProfile | None = None,
    terrain_horizontal_scale_m: float = 2.0,
    terrain_vertical_scale_m: float = 0.1,
    terrain_position: tuple[float, float, float] = (-3.0, -3.0, 0.0),
    terrain_colour: tuple[float, float, float] | None = None,
    terrain_diffuse_texture: np.ndarray | None = None,
    terrain_material_resolver: Callable[[Any], Any] | None = None,
    terrain_sdf_resolution: int | None = None,
    rigid_sdf_resolution: int | None = None,
    native_terrain_semantic_id: str = "m8.native.terrain",
    runtime_entities: dict[str, RuntimeEntityProtocol] | None = None,
    runtime_meshes: Mapping[str, Path] | None = None,
    runtime_textures: Mapping[str, Path] | None = None,
    gravity: tuple[float, float, float] = (0.0, 0.0, -9.81),
    freeze_runtime_entities: bool = False,
    visual_only: bool = False,
    content: SceneContentToggles = SceneContentToggles(),
    terrain_collision_bounds: tuple[float, float, float, float] | None = None,
    terrain_surround_visual_grid_size: int = 33,
    selected_semantic_ids: frozenset[str] | None = None,
    excluded_visual_semantic_ids: frozenset[str] = frozenset(),
    custom_vertex_semantic_ids: frozenset[str] = frozenset(),
    terrain_bound_semantic_ids: frozenset[str] = frozenset(),
    aggregate_static_collidables: bool = False,
    static_collidable_visuals: bool = False,
    visual_batch_key_resolver: Callable[[str], str | None] | None = None,
    static_aggregate_name: str = STATIC_COLLIDABLE_AGGREGATE_NAME,
    review_reference_position: tuple[float, float, float] | None = None,
    review_cleaning_head_position: tuple[float, float, float] | None = None,
    review_lighting: bool = False,
    review_shadows: bool = True,
    show_viewer: bool = False,
    manual_viewer_controls: bool = False,
    realtime_manual_viewer: bool = False,
    viewer_camera_position: tuple[float, float, float] | None = None,
    viewer_camera_lookat: tuple[float, float, float] | None = None,
) -> tuple[GenesisSceneProtocol, dict[str, str]]:
    """Build the P2 fixture scene for the runtime measurement; caller always destroys it."""
    # A terrain profile is descriptive metadata for the one compiled O1 field.
    # Reject an incomplete pair before loading Genesis: invalid input must not
    # initialize the simulator, compile its kernels, or construct a scene.
    if terrain_profile is not None and terrain_height_field is None:
        raise ValueError("GENESIS_TERRAIN_PROFILE_REQUIRES_COMPILED_HEIGHT_FIELD")
    if terrain_sdf_resolution is not None and terrain_sdf_resolution < 16:
        raise ValueError("GENESIS_TERRAIN_SDF_RESOLUTION_TOO_SMALL")
    if solver_substeps <= 0:
        raise ValueError("GENESIS_SOLVER_SUBSTEPS_INVALID")
    if rigid_sdf_resolution is not None and rigid_sdf_resolution < 16:
        raise ValueError("GENESIS_RIGID_SDF_RESOLUTION_TOO_SMALL")
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    if openusd_stage is None:
        raise ValueError("OPENUSD_STAGE_OPEN_FAILED")
    available_ids = {entry.semantic_id for entry in sidecar.entries}
    if selected_semantic_ids is not None:
        if unknown_ids := selected_semantic_ids.difference(available_ids):
            raise ValueError(
                "GENESIS_SELECTED_SEMANTIC_IDS_UNKNOWN:" + ",".join(sorted(unknown_ids))
            )
    if unknown_excluded_ids := excluded_visual_semantic_ids.difference(available_ids):
        raise ValueError(
            "GENESIS_EXCLUDED_VISUAL_IDS_UNKNOWN:"
            + ",".join(sorted(unknown_excluded_ids))
        )
    invalid_visual_exclusions = {
        entry.semantic_id
        for entry in sidecar.entries
        if entry.semantic_id in excluded_visual_semantic_ids
        and entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL
    }
    if invalid_visual_exclusions:
        raise ValueError(
            "GENESIS_VISUAL_EXCLUSION_ROLE_MISMATCH:"
            + ",".join(sorted(invalid_visual_exclusions))
        )
    if custom_vertex_semantic_ids and not visual_only:
        raise ValueError("GENESIS_CUSTOM_VISUAL_VERTICES_REQUIRE_VISUAL_ONLY")
    if unknown_custom_ids := custom_vertex_semantic_ids.difference(available_ids):
        raise ValueError(
            "GENESIS_CUSTOM_VISUAL_VERTEX_IDS_UNKNOWN:"
            + ",".join(sorted(unknown_custom_ids))
        )
    if selected_semantic_ids is not None and (
        unselected_custom_ids := custom_vertex_semantic_ids.difference(
            selected_semantic_ids
        )
    ):
        raise ValueError(
            "GENESIS_CUSTOM_VISUAL_VERTEX_IDS_NOT_SELECTED:"
            + ",".join(sorted(unselected_custom_ids))
        )
    if unknown_terrain_ids := terrain_bound_semantic_ids.difference(available_ids):
        raise ValueError(
            "GENESIS_TERRAIN_BOUND_SEMANTIC_IDS_UNKNOWN:"
            + ",".join(sorted(unknown_terrain_ids))
        )
    if material_opacity_textures is not None and (
        unknown_texture_ids := set(material_opacity_textures).difference(available_ids)
    ):
        raise ValueError(
            "GENESIS_MATERIAL_OPACITY_TEXTURE_IDS_UNKNOWN:"
            + ",".join(sorted(unknown_texture_ids))
        )
    if material_opacity_texture_variants is not None:
        if unknown_variant_owners := set(material_opacity_texture_variants).difference(
            available_ids
        ):
            raise ValueError(
                "GENESIS_MATERIAL_OPACITY_VARIANT_IDS_UNKNOWN:"
                + ",".join(sorted(unknown_variant_owners))
            )
        variant_ids = [
            variant_id
            for variants in material_opacity_texture_variants.values()
            for variant_id, _, _ in variants
        ]
        if (
            len(variant_ids) != len(set(variant_ids))
            or set(variant_ids) & available_ids
        ):
            raise ValueError("GENESIS_MATERIAL_OPACITY_VARIANT_ID_COLLISION")
        if material_opacity_texture_variants and not visual_only:
            raise ValueError("GENESIS_MATERIAL_OPACITY_VARIANTS_REQUIRE_VISUAL_ONLY")
    if terrain_bound_semantic_ids and terrain_height_field is None:
        raise ValueError("GENESIS_TERRAIN_BOUND_SURFACES_REQUIRE_HEIGHT_FIELD")
    if terrain_collision_bounds is not None:
        if terrain_height_field is None:
            raise ValueError("GENESIS_TERRAIN_COLLISION_CROP_REQUIRES_HEIGHT_FIELD")
        crop_min_x, crop_min_y, crop_max_x, crop_max_y = terrain_collision_bounds
        if crop_max_x <= crop_min_x or crop_max_y <= crop_min_y:
            raise ValueError("GENESIS_TERRAIN_COLLISION_CROP_DEGENERATE")
    if terrain_surround_visual_grid_size < 4:
        raise ValueError("GENESIS_TERRAIN_SURROUND_GRID_TOO_SMALL")
    if static_collidable_visuals and not aggregate_static_collidables:
        raise ValueError("GENESIS_STATIC_VISUALS_REQUIRE_COLLIDER_AGGREGATE")
    if manual_viewer_controls and not show_viewer:
        raise ValueError("GENESIS_MANUAL_VIEWER_CONTROLS_REQUIRE_VIEWER")
    if realtime_manual_viewer and not manual_viewer_controls:
        raise ValueError("GENESIS_REALTIME_VIEWER_REQUIRES_MANUAL_CONTROLS")
    if (viewer_camera_position is None) != (viewer_camera_lookat is None):
        raise ValueError("GENESIS_VIEWER_CAMERA_POSE_INCOMPLETE")
    gs = get_genesis_module(seed=seed)
    viewer_options: dict[str, object] = {}
    if manual_viewer_controls:
        viewer_options.update(
            manual_viewer_options(realtime_profile=realtime_manual_viewer)
        )
    if viewer_camera_position is not None and viewer_camera_lookat is not None:
        viewer_options.update(
            camera_pos=viewer_camera_position,
            camera_lookat=viewer_camera_lookat,
        )
    scene_options: dict[str, Any] = {
        "sim_options": gs.options.SimOptions(
            dt=0.01, substeps=solver_substeps, gravity=gravity
        ),
        "show_viewer": show_viewer,
        "viewer_options": (
            gs.options.ViewerOptions(**viewer_options) if viewer_options else None
        ),
        "vis_options": (
            gs.options.VisOptions(
                background_color=(0.72, 0.82, 0.92),
                ambient_light=(0.62, 0.62, 0.62),
                shadow=review_shadows,
                plane_reflection=False,
                segmentation_level="entity",
            )
            if review_lighting
            else None
        ),
    }
    if accepted_runtime_rigid_options:
        scene_options["rigid_options"] = gs.options.RigidOptions(
            enable_collision=True,
            enable_self_collision=False,
            integrator=gs.integrator.implicitfast,
        )
    scene: GenesisSceneProtocol = create_genesis_scene(gs, **scene_options)
    try:
        # O1's ground contract is one complete compiled height field and one
        # native Genesis Terrain.  The old profile branch assembled several
        # terrain patches for graded frontage; it can make a visually plausible
        # scene while violating the ownership, collision, and review identity
        # contract.  A profile is descriptive metadata only at this step:
        # callers must provide its already compiled height field.
        ci_grid_size = genesis_ci_terrain_grid_size()
        use_ci_mesh = (
            ci_grid_size is not None
            and not visual_only
            and terrain_height_field is not None
        )
        # A collidable crop applies only to physics builds; a visual_only build
        # keeps its full kinematic field so cameras see continuous ground.  The
        # CI proxy path already bounds collision globally, so the crop composes
        # only with the ordinary (non-CI) collidable path.
        use_cropped_terrain = (
            terrain_collision_bounds is not None
            and not visual_only
            and not use_ci_mesh
            and terrain_height_field is not None
        )
        if use_ci_mesh:
            terrain_mesh_path, _ = write_ci_heightfield_mesh(
                terrain_height_field,
                horizontal_scale_m=terrain_horizontal_scale_m,
                vertical_scale_m=terrain_vertical_scale_m,
                grid_size=ci_grid_size,
            )
            terrain_morph = gs.morphs.Mesh(
                file=str(terrain_mesh_path),
                pos=terrain_position,
                fixed=True,
                collision=True,
            )
        elif use_cropped_terrain:
            assert terrain_collision_bounds is not None
            crop_mesh_path, crop_origin_xy = write_cropped_heightfield_mesh(
                terrain_height_field,
                horizontal_scale_m=terrain_horizontal_scale_m,
                vertical_scale_m=terrain_vertical_scale_m,
                origin_x_m=terrain_position[0],
                origin_y_m=terrain_position[1],
                bounds_xy_m=terrain_collision_bounds,
            )
            terrain_morph = gs.morphs.Mesh(
                file=str(crop_mesh_path),
                pos=(crop_origin_xy[0], crop_origin_xy[1], terrain_position[2]),
                fixed=True,
                collision=True,
            )
        else:
            terrain_morph = gs.morphs.Terrain(
                height_field=(
                    np.zeros((4, 4), dtype=np.int16)
                    if terrain_height_field is None
                    else terrain_height_field
                ),
                horizontal_scale=terrain_horizontal_scale_m,
                vertical_scale=terrain_vertical_scale_m,
                pos=terrain_position,
                collision=not visual_only,
            )
        terrain_entity = cast(
            RuntimeEntityProtocol,
            scene.add_entity(
                terrain_morph,
                material=(
                    gs.materials.Kinematic()
                    if visual_only
                    else (
                        gs.materials.Rigid(
                            sdf_min_res=terrain_sdf_resolution,
                            sdf_max_res=terrain_sdf_resolution,
                        )
                        if terrain_sdf_resolution is not None
                        else None
                    )
                ),
                surface=(
                    terrain_material_resolver(gs)
                    if terrain_material_resolver is not None
                    # Genesis otherwise selects its top-only visual mesh for a
                    # height field.  Double-sided terrain uses the same
                    # watertight mesh, including side faces; it does not
                    # add review-only geometry.
                    else _terrain_material(
                        gs,
                        terrain_colour=terrain_colour,
                        terrain_diffuse_texture=terrain_diffuse_texture,
                    )
                    if terrain_colour is not None or terrain_diffuse_texture is not None
                    else None
                ),
                name=native_terrain_semantic_id,
            ),
        )
        if runtime_entities is not None:
            runtime_entities[native_terrain_semantic_id] = terrain_entity
        # When the collidable terrain is cropped to the reachable rectangle, add
        # a low-poly, collision-free KinematicEntity spanning the full field so
        # cameras still see continuous surrounding ground.  It is omitted in the
        # lean physics/eval preset (nothing looks at it) and never carries
        # collision, so it cannot influence contact measurement.
        if use_cropped_terrain and content.include_surround_terrain_visual:
            surround_mesh_path, _ = write_ci_heightfield_mesh(
                terrain_height_field,
                horizontal_scale_m=terrain_horizontal_scale_m,
                vertical_scale_m=terrain_vertical_scale_m,
                grid_size=terrain_surround_visual_grid_size,
            )
            scene.add_entity(
                gs.morphs.Mesh(
                    file=str(surround_mesh_path),
                    pos=terrain_position,
                    fixed=True,
                    collision=False,
                ),
                material=gs.materials.Kinematic(),
                surface=(
                    terrain_material_resolver(gs)
                    if terrain_material_resolver is not None
                    else _terrain_material(
                        gs,
                        terrain_colour=terrain_colour,
                        terrain_diffuse_texture=terrain_diffuse_texture,
                    )
                    if terrain_colour is not None or terrain_diffuse_texture is not None
                    else None
                ),
                name=f"{native_terrain_semantic_id}.surround-visual",
            )
        if review_reference_position is not None:
            scene.add_entity(
                gs.morphs.Box(
                    pos=review_reference_position,
                    size=(1.0, 0.06, 0.06),
                    fixed=True,
                    collision=False,
                ),
                material=gs.materials.Kinematic() if visual_only else None,
                surface=gs.surfaces.Default(color=(1.0, 1.0, 1.0)),
                name="m8.review.one-metre-reference",
            )
        if review_cleaning_head_position is not None:
            # A Genesis-only diagnostic clearance volume.  It is deliberately
            # separate from the exported scene file and collision-free:
            # it visualises the cleaning head's bounded review position without
            # inventing a robot or environmental collider in the USD asset.
            scene.add_entity(
                gs.morphs.Box(
                    pos=review_cleaning_head_position,
                    size=(0.42, 0.16, 0.30),
                    fixed=True,
                    collision=False,
                ),
                material=gs.materials.Kinematic() if visual_only else None,
                surface=gs.surfaces.Default(color=(0.92, 0.16, 0.72)),
                name="m8.review.cleaning-head-clearance",
            )
        mapping: dict[str, str] = {}
        aggregate_entries = tuple(
            entry
            for entry in sidecar.entries
            if aggregate_static_collidables
            and entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
            and entry.semantic_id not in terrain_bound_semantic_ids
            and (
                selected_semantic_ids is None
                or entry.semantic_id in selected_semantic_ids
            )
        )
        if aggregate_entries:
            aggregate_path = write_static_collidable_aggregate_usd(
                openusd_stage,
                aggregate_entries,
                runtime_meshes=runtime_meshes,
            )
            aggregate_entity = cast(
                RuntimeEntityProtocol,
                scene.add_entity(
                    _static_aggregate_morph(
                        gs,
                        aggregate_path,
                        visualization=not static_collidable_visuals,
                    ),
                    material=(
                        gs.materials.Rigid(
                            sdf_min_res=rigid_sdf_resolution,
                            sdf_max_res=rigid_sdf_resolution,
                        )
                        if rigid_sdf_resolution is not None
                        else None
                    ),
                    name=static_aggregate_name,
                ),
            )
            for entry in aggregate_entries:
                if runtime_entities is not None:
                    runtime_entities[entry.semantic_id] = aggregate_entity
                mapping[entry.semantic_id] = static_aggregate_name
        visual_batches = (
            add_static_visual_batches(
                gs,
                scene,
                openusd_stage,
                sidecar.entries,
                aggregate_semantic_ids=frozenset(
                    entry.semantic_id for entry in aggregate_entries
                ),
                excluded_semantic_ids=(
                    terrain_bound_semantic_ids | excluded_visual_semantic_ids
                ),
                selected_semantic_ids=selected_semantic_ids,
                batch_key_resolver=visual_batch_key_resolver,
                material_resolver=material_resolver,
                uv_resolver=review_uv_resolver,
                runtime_meshes=runtime_meshes,
                runtime_textures=runtime_textures,
                runtime_material_resolver=_runtime_texture_material,
            )
            if visual_batch_key_resolver is not None and content.include_textures
            else None
        )
        if visual_batches is not None:
            aggregate_ids = {entry.semantic_id for entry in aggregate_entries}
            for semantic_id, entity in visual_batches.entities.items():
                if semantic_id not in aggregate_ids:
                    if runtime_entities is not None:
                        runtime_entities[semantic_id] = cast(
                            RuntimeEntityProtocol, entity
                        )
                    mapping[semantic_id] = visual_batches.locators[semantic_id]
        for entry in sidecar.entries:
            if (
                selected_semantic_ids is not None
                and entry.semantic_id not in selected_semantic_ids
            ):
                continue
            if entry.semantic_id in terrain_bound_semantic_ids:
                # This semantic scene object is a bounded material/ownership region
                # on the one native terrain entity. Alias it to that real
                # runtime entity instead of constructing a duplicate box with
                # visible sidewalls and overlapping collision.
                if runtime_entities is not None:
                    runtime_entities[entry.semantic_id] = terrain_entity
                mapping[entry.semantic_id] = native_terrain_semantic_id
                continue
            if entry.semantic_id in excluded_visual_semantic_ids:
                continue
            # A lean physics/eval build drops purely visual entities entirely.
            # KINEMATIC_VISUAL entities carry no collision, so never adding them
            # cannot change contact measurement; nothing renders them here.
            if (
                not content.include_kinematic_visuals
                and entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
            ):
                continue
            if (
                visual_batches is not None
                and entry.semantic_id in visual_batches.semantic_ids
            ):
                continue
            is_static_visual = entry in aggregate_entries and static_collidable_visuals
            if entry in aggregate_entries and not is_static_visual:
                continue
            root = openusd_stage.GetPrimAtPath(entry.prim_path)
            prim = openusd_stage.GetPrimAtPath(entry.geometry_prim_path)
            fixed = (
                is_static_visual
                or visual_only
                or freeze_runtime_entities
                or (entry.interaction_role is not InteractionRole.DYNAMIC_RIGID)
            )
            material = (
                gs.materials.Kinematic()
                if is_static_visual
                or visual_only
                or entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
                else (
                    gs.materials.Rigid(
                        sdf_min_res=rigid_sdf_resolution,
                        sdf_max_res=rigid_sdf_resolution,
                    )
                    if rigid_sdf_resolution is not None
                    else None
                )
            )
            collision = (
                not is_static_visual
                and not visual_only
                and (entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL)
            )
            colour = (
                material_colours[entry.semantic_id]
                if material_colours is not None
                and entry.semantic_id in material_colours
                else None
            )
            # A lean build keeps flat colours only: collapse every textured
            # material source so the entity renders with its debug colour.
            runtime_material = (
                _runtime_texture_material(gs, runtime_textures[entry.geometry_digest])
                if content.include_textures
                and runtime_textures is not None
                and entry.geometry_digest in runtime_textures
                else None
            )
            opacity_texture = (
                material_opacity_textures[entry.semantic_id]
                if content.include_textures
                and material_opacity_textures is not None
                and entry.semantic_id in material_opacity_textures
                else None
            )
            uv_mapping = (
                review_uv_resolver(entry.semantic_id)
                if content.include_textures and review_uv_resolver is not None
                else None
            )
            supports_uv = (
                (visual_only or is_static_visual)
                and uv_mapping is not None
                and (prim.IsA(UsdGeom.Cube) or prim.IsA(UsdGeom.Mesh))
            )
            resolved_material = (
                material_resolver(gs, entry.semantic_id, supports_uv)
                if content.include_textures and material_resolver is not None
                else None
            )
            surface = (
                gs.surfaces.Default(
                    color=colour,
                    opacity_texture=gs.textures.ImageTexture(
                        image_array=opacity_texture[0],
                        image_color=opacity_texture[1],
                        encoding="linear",
                    ),
                    double_sided=True,
                )
                if opacity_texture is not None
                else (
                    resolved_material
                    if resolved_material is not None
                    else (
                        runtime_material
                        if runtime_material is not None
                        else gs.surfaces.Default(color=colour)
                        if colour is not None
                        else None
                    )
                )
            )
            if prim.IsA(UsdGeom.Cube):
                values = {
                    op.GetOpName().split(":")[-1]: op.Get()
                    for op in UsdGeom.Xformable(root).GetOrderedXformOps()
                }
                scale = next(
                    op.Get()
                    for op in UsdGeom.Xformable(prim).GetOrderedXformOps()
                    if op.GetOpName().split(":")[-1] == "scale"
                )
                size = tuple(float(value * 2.0) for value in scale)
                morph = (
                    gs.morphs.Mesh(
                        file=str(_textured_box_quad_path(size)),
                        pos=tuple(values.get("translate", (0.0, 0.0, 0.0))),
                        euler=tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0))),
                        fixed=fixed,
                        collision=False,
                    )
                    if opacity_texture is not None
                    else (
                        gs.morphs.Mesh(
                            file=str(
                                _review_uv_box_path(
                                    size, cast(ReviewUvMapping, uv_mapping)
                                )
                            ),
                            pos=tuple(values.get("translate", (0.0, 0.0, 0.0))),
                            euler=tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0))),
                            fixed=True,
                            collision=False,
                        )
                        if supports_uv
                        else gs.morphs.Box(
                            pos=tuple(values.get("translate", (0.0, 0.0, 0.0))),
                            size=size,
                            euler=tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0))),
                            enable_custom_vverts=(
                                entry.semantic_id in custom_vertex_semantic_ids
                            ),
                            fixed=fixed,
                            collision=collision,
                        )
                    )
                )
                entity = scene.add_entity(
                    morph,
                    material=material,
                    surface=surface,
                    name=(
                        f"{entry.semantic_id}.visual"
                        if is_static_visual
                        else entry.semantic_id
                    ),
                )
                variants = (
                    material_opacity_texture_variants.get(entry.semantic_id, ())
                    if material_opacity_texture_variants is not None
                    else ()
                )
                for variant_id, variant_mask, variant_opacity in variants:
                    variant_entity = scene.add_entity(
                        gs.morphs.Mesh(
                            file=str(_textured_box_quad_path(size)),
                            pos=(1000.0, 1000.0, -50.0),
                            euler=tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0))),
                            fixed=True,
                            collision=False,
                        ),
                        material=gs.materials.Kinematic(),
                        surface=gs.surfaces.Default(
                            color=colour,
                            opacity_texture=gs.textures.ImageTexture(
                                image_array=variant_mask,
                                image_color=variant_opacity,
                                encoding="linear",
                            ),
                            double_sided=True,
                        ),
                        name=variant_id,
                    )
                    if runtime_entities is not None:
                        runtime_entities[variant_id] = cast(
                            RuntimeEntityProtocol, variant_entity
                        )
            else:
                if entry.semantic_id in custom_vertex_semantic_ids:
                    raise ValueError(
                        "GENESIS_CUSTOM_VISUAL_VERTICES_REQUIRE_BOX:"
                        f"{entry.semantic_id}"
                    )
                values = {
                    op.GetOpName().split(":")[-1]: op.Get()
                    for op in UsdGeom.Xformable(root).GetOrderedXformOps()
                }
                fallback_mesh = UsdGeom.Mesh(prim)
                mesh_path = (
                    _review_uv_mesh_path(
                        fallback_mesh, cast(ReviewUvMapping, uv_mapping)
                    )
                    if supports_uv
                    and root.GetCustomDataByKey("m8:runtime_glb_sha256") is None
                    else runtime_mesh_path(
                        root,
                        entry,
                        runtime_meshes,
                        fallback_mesh=fallback_mesh,
                    )
                )
                entity = scene.add_entity(
                    gs.morphs.Mesh(
                        file=str(mesh_path),
                        pos=tuple(values.get("translate", (0.0, 0.0, 0.0))),
                        euler=tuple(values.get("rotateXYZ", (0.0, 0.0, 0.0))),
                        scale=tuple(values.get("scale", (1.0, 1.0, 1.0))),
                        fixed=fixed,
                        collision=collision,
                    ),
                    material=material,
                    surface=surface,
                    name=(
                        f"{entry.semantic_id}.visual"
                        if is_static_visual
                        else entry.semantic_id
                    ),
                )
            if runtime_entities is not None and not is_static_visual:
                runtime_entities[entry.semantic_id] = cast(
                    RuntimeEntityProtocol, entity
                )
            if not is_static_visual:
                mapping[entry.semantic_id] = entry.geometry_prim_path
        if build:
            build_genesis_scene(scene)
        return scene, mapping
    except BaseException:
        scene.destroy()
        raise


def _textured_box_quad_path(size: tuple[float, float, float]) -> Path:
    """Cache one continuous UV-mapped visual quad across a thin box."""
    digest = sha256(repr(size).encode()).hexdigest()[:20]
    path = Path(gettempdir()) / "robot-cleaner" / "textured-quads" / f"{digest}.obj"
    if path.is_file():
        return path
    half = tuple(value / 2.0 for value in size)
    thin_axis = min(range(3), key=size.__getitem__)
    if thin_axis == 0:
        vertices = (
            (0.0, -half[1], -half[2]),
            (0.0, half[1], -half[2]),
            (0.0, half[1], half[2]),
            (0.0, -half[1], half[2]),
        )
    elif thin_axis == 1:
        vertices = (
            (-half[0], 0.0, -half[2]),
            (half[0], 0.0, -half[2]),
            (half[0], 0.0, half[2]),
            (-half[0], 0.0, half[2]),
        )
    else:
        vertices = (
            (-half[0], -half[1], 0.0),
            (half[0], -half[1], 0.0),
            (half[0], half[1], 0.0),
            (-half[0], half[1], 0.0),
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                *(f"v {x} {y} {z}" for x, y, z in vertices),
                "vt 0 0",
                "vt 1 0",
                "vt 1 1",
                "vt 0 1",
                "f 1/1 2/2 3/3",
                "f 1/1 3/3 4/4",
                "",
            )
        ),
        encoding="utf-8",
    )
    return path


def _review_uv_box_path(
    size: tuple[float, float, float], mapping: ReviewUvMapping
) -> Path:
    """Cache an exact visual-only box with independent per-face UVs."""
    digest = sha256(
        f"m8-review-metric-uv-v3:{size!r}:{mapping!r}".encode()
    ).hexdigest()[:20]
    path = Path(gettempdir()) / "robot-cleaner" / "review-uv-boxes" / f"{digest}.obj"
    if path.is_file():
        return path
    half_x, half_y, half_z = (value / 2.0 for value in size)
    corners = (
        (-half_x, -half_y, -half_z),
        (-half_x, -half_y, half_z),
        (-half_x, half_y, -half_z),
        (-half_x, half_y, half_z),
        (half_x, -half_y, -half_z),
        (half_x, -half_y, half_z),
        (half_x, half_y, -half_z),
        (half_x, half_y, half_z),
    )
    # Wind every face outwards.  Genesis shades these review meshes with PBR
    # normal maps; inward faces force the visible elevation through the
    # double-sided backface path and expose each aperture-wall block as a
    # differently lit strip.
    source_faces = (
        (0, 1, 3, 2),
        (4, 6, 7, 5),
        (0, 4, 5, 1),
        (2, 3, 7, 6),
        (0, 2, 6, 4),
        (1, 5, 7, 3),
    )
    texture_coordinates: list[tuple[float, float]] = []
    for source_face in source_faces:
        face_points = np.asarray([corners[index] for index in source_face])
        constant_axis = int(np.argmin(np.ptp(face_points, axis=0)))
        projection_axes = (
            (1, 2) if constant_axis == 0 else (0, 2) if constant_axis == 1 else (0, 1)
        )
        projected = face_points[:, projection_axes]
        projected -= projected.min(axis=0)
        face_uv = tuple(
            (
                float(point[0] / mapping.physical_size_m[0]),
                float(point[1] / mapping.physical_size_m[1]),
            )
            for point in projected
        )
        for _ in range(mapping.rotation_quadrants):
            face_uv = tuple((v, -u) for u, v in face_uv)
        texture_coordinates.extend(
            (u + mapping.offset_u, v + mapping.offset_v) for u, v in face_uv
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    vertices = [corners[index] for face in source_faces for index in face]
    faces = [
        triangle
        for offset in range(0, len(vertices), 4)
        for triangle in (
            (offset, offset + 1, offset + 2),
            (offset, offset + 2, offset + 3),
        )
    ]
    path.write_text(
        "\n".join(
            (
                *(f"v {x} {y} {z}" for x, y, z in vertices),
                *(f"vt {u} {v}" for u, v in texture_coordinates),
                *(
                    "f " + " ".join(f"{index + 1}/{index + 1}" for index in face)
                    for face in faces
                ),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _review_uv_mesh_path(mesh: UsdGeom.Mesh, mapping: ReviewUvMapping) -> Path:
    """Cache a generated mesh with face-local metric planar UV coordinates."""
    points = np.asarray(mesh.GetPointsAttr().Get(), dtype=np.float64)
    counts = tuple(int(value) for value in mesh.GetFaceVertexCountsAttr().Get())
    indices = tuple(int(value) for value in mesh.GetFaceVertexIndicesAttr().Get())
    digest = sha256(
        repr((points.tolist(), counts, indices, mapping)).encode()
    ).hexdigest()[:20]
    path = Path(gettempdir()) / "robot-cleaner" / "review-uv-meshes" / f"{digest}.obj"
    if path.is_file():
        return path
    vertices: list[tuple[float, float, float]] = []
    texture_coordinates: list[tuple[float, float]] = []
    triangles: list[tuple[int, int, int]] = []
    offset = 0
    for count in counts:
        face = points[np.asarray(indices[offset : offset + count], dtype=np.intp)]
        offset += count
        normal = np.cross(face[1] - face[0], face[2] - face[0])
        dominant_axis = int(np.argmax(np.abs(normal)))
        if dominant_axis == 2:
            projected = face[:, (0, 1)]
        elif dominant_axis == 1:
            projected = face[:, (0, 2)]
        else:
            projected = face[:, (1, 2)]
        u = projected[:, 0] / mapping.physical_size_m[0]
        v = projected[:, 1] / mapping.physical_size_m[1]
        for _ in range(mapping.rotation_quadrants):
            u, v = v, -u
        vertex_offset = len(vertices)
        vertices.extend(tuple(float(value) for value in point) for point in face)
        texture_coordinates.extend(
            (float(value_u + mapping.offset_u), float(value_v + mapping.offset_v))
            for value_u, value_v in zip(u, v, strict=True)
        )
        triangles.extend(
            (vertex_offset, vertex_offset + index, vertex_offset + index + 1)
            for index in range(1, count - 1)
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                *(f"v {x} {y} {z}" for x, y, z in vertices),
                *(f"vt {u} {v}" for u, v in texture_coordinates),
                *(
                    "f " + " ".join(f"{index + 1}/{index + 1}" for index in face)
                    for face in triangles
                ),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def create_usd_boxes(openusd_stage_path: Path, sidecar: UsdSidecar) -> dict[str, str]:
    """Build USD geometry from the OpenUSD export through shared and per-prim loaders."""
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_path,
        sidecar,
        visual_only=True,
    )
    try:
        scene.step()
        return mapping
    finally:
        scene.destroy()


def create_usd_fixture(openusd_stage_path: Path, sidecar: UsdSidecar) -> None:
    """Build and step a generated fixture scene; native terrain remains separate."""
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    if any(
        entry.interaction_role is not InteractionRole.STATIC_COLLIDABLE
        for entry in sidecar.entries
    ):
        raise ValueError("MIXED_ROLE_OPENUSD_STAGE_REQUIRES_ROLE_AWARE_LOADER")
    gs = get_genesis_module(seed=20260712)
    scene: GenesisSceneProtocol = create_genesis_scene(
        gs,
        sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
        show_viewer=False,
    )
    try:
        scene.add_entity(
            gs.morphs.USD(file=str(openusd_stage_path), fixed=True, collision=True),
            name="m8.openusd.fixture",
        )
        build_genesis_scene(scene)
        scene.step()
    finally:
        scene.destroy()
