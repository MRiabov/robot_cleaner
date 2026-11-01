"""Genesis-only build of simulator-neutral procedural scene specifications."""

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Protocol, TypeGuard, cast

import numpy as np
from PIL import Image, ImageOps

from robot_cleaner.simulation.genesis.environment.soiling_texture import (
    film_opacity_textures,
)
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.genesis.runtime.protocols import GenesisSceneProtocol
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import world_frame_vertices
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)

_SKY_DOME_TEXTURE = (
    Path(__file__).resolve().parents[5]
    / "assets"
    / "scene"
    / "irish-overcast-sky-dome-v1.png"
)

_BatchGeometry = BoxGeometry | GablePrismGeometry | PolygonPaneGeometry


class _ImageArray(Protocol):
    @property
    def __array_interface__(self) -> dict[str, object]: ...


class _Camera(Protocol):
    def render(
        self, *, rgb: bool, force_render: bool
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _RenderScene(GenesisSceneProtocol, Protocol):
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


@dataclass
class GenesisProceduralScene:
    """Own generated Genesis entities while retaining stable semantic identifiers."""

    specification: ResidentialSceneSpec
    collision_enabled: bool = False
    _scene: GenesisSceneProtocol = field(init=False)
    terrain_entity: object = field(init=False)
    semantic_entities: dict[str, object] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        report = SceneValidator().validate(self.specification)
        if not report.valid:
            raise ValueError(f"invalid procedural scene: {report.reasons}")
        gs = get_genesis_module(self.specification.seed)
        self._scene = create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            show_viewer=False,
        )
        self.terrain_entity = self._scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.asarray(
                    self.specification.terrain.height_samples, dtype=np.int16
                ),
                horizontal_scale=self.specification.terrain.horizontal_scale_m,
                vertical_scale=self.specification.terrain.vertical_scale_m,
                pos=(
                    self.specification.terrain.origin_x_m,
                    self.specification.terrain.origin_y_m,
                    0.0,
                ),
                collision=self.collision_enabled,
            ),
            material=(None if self.collision_enabled else gs.materials.Kinematic()),
            surface=gs.surfaces.Default(color=(0.20, 0.42, 0.16)),
            name=self.specification.terrain.semantic_id,
        )
        semantic_entities: dict[str, object] = {}
        batched_items = tuple(
            item
            for item in self.specification.objects
            if _is_batchable_geometry(item.geometry)
            and (
                not self.collision_enabled
                or item.interaction_role is InteractionRole.KINEMATIC_VISUAL
            )
        )
        batched_ids = {item.semantic_id for item in batched_items}
        remaining_items = tuple(
            item
            for item in self.specification.objects
            if item.semantic_id not in batched_ids
        )
        if batched_items:
            aggregate_entity = self._scene.add_entity(
                gs.morphs.Mesh(
                    file=str(
                        _geometry_batch_mesh_path(
                            tuple(item.geometry for item in batched_items)
                        )
                    ),
                    fixed=True,
                    collision=False,
                ),
                material=gs.materials.Kinematic(),
                name="residential.semantic.kinematic-aggregate",
            )
            semantic_entities.update(
                (item.semantic_id, aggregate_entity) for item in batched_items
            )
        for item in remaining_items:
            geometry = item.geometry
            morph = _morph_for_geometry(
                gs,
                geometry,
                item.interaction_role,
                collision_enabled=self.collision_enabled,
            )
            material = _material_for_role(
                gs,
                item.interaction_role,
                collision_enabled=self.collision_enabled,
            )
            semantic_entities[item.semantic_id] = self._scene.add_entity(
                morph, material=material, name=item.semantic_id
            )
        self.semantic_entities = {
            item.semantic_id: semantic_entities[item.semantic_id]
            for item in self.specification.objects
        }
        build_genesis_scene(self._scene)

    def step(self) -> None:
        """Advance one owned Genesis step for a scene-build smoke test."""
        self._scene.step()

    def close(self) -> None:
        """Release Genesis resources owned by this built scene."""
        self._scene.destroy()


def render_procedural_scene(
    specification: ResidentialSceneSpec, output_path: Path
) -> Path:
    """Render a real Genesis perspective view of one generated job site specification."""
    report = SceneValidator().validate(specification)
    if not report.valid:
        raise ValueError(f"invalid procedural scene: {report.reasons}")
    gs = get_genesis_module(specification.seed)
    scene = cast(
        _RenderScene,
        create_genesis_scene(
            gs,
            sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
            vis_options=gs.options.VisOptions(
                background_color=(0.72, 0.82, 0.92),
                ambient_light=(0.6, 0.6, 0.6),
                shadow=True,
                plane_reflection=False,
            ),
            show_viewer=False,
        ),
    )
    o9_context = any(
        decision.startswith("street_context:")
        and decision != "street_context:legacy-lightweight"
        for decision in specification.generation_decisions
    )
    topology = specification.topology
    lot_center_x_m = (
        topology.lot_origin.x_m + topology.lot_width_m / 2.0
        if topology is not None
        else 6.0
    )
    camera = scene.add_camera(
        res=(1280, 720) if o9_context else (960, 720),
        pos=(lot_center_x_m, -80.0, 45.0) if o9_context else (19.0, -17.0, 16.0),
        lookat=(lot_center_x_m, 5.0, 2.5) if o9_context else (6.0, 8.0, 2.0),
        up=(0.0, 0.0, 1.0),
        fov=72.0 if o9_context else 45.0,
        GUI=False,
        far=220.0 if o9_context else 100.0,
    )
    street_camera = None
    if o9_context and topology is not None:
        road_center_y_m = topology.lot_origin.y_m - (
            topology.kerb_width_m
            + topology.verge_width_m
            + topology.footpath_width_m
            + topology.road_width_m / 2.0
        )
        street_camera = scene.add_camera(
            res=(1280, 720),
            pos=(lot_center_x_m, road_center_y_m - 1.5, 9.0),
            lookat=(
                lot_center_x_m,
                topology.lot_origin.y_m + topology.front_setback_m + 2.0,
                3.0,
            ),
            up=(0.0, 0.0, 1.0),
            fov=74.0,
            GUI=False,
            far=120.0,
        )
    try:
        scene.add_entity(
            gs.morphs.Terrain(
                height_field=np.asarray(
                    specification.terrain.height_samples, dtype=np.int16
                ),
                horizontal_scale=specification.terrain.horizontal_scale_m,
                vertical_scale=specification.terrain.vertical_scale_m,
                pos=(
                    specification.terrain.origin_x_m,
                    specification.terrain.origin_y_m,
                    0.0,
                ),
                collision=False,
            ),
            material=gs.materials.Kinematic(),
            surface=gs.surfaces.Default(color=(0.20, 0.42, 0.16)),
            name=specification.terrain.semantic_id,
        )
        opacity_textures = film_opacity_textures(specification)
        geometry_batches, remaining_items = _render_geometry_batches(specification)
        for index, (mesh_path, colour, opacity) in enumerate(geometry_batches):
            scene.add_entity(
                gs.morphs.Mesh(file=str(mesh_path), fixed=True, collision=False),
                material=gs.materials.Kinematic(),
                surface=gs.surfaces.Default(color=colour, opacity=opacity),
                name=f"residential.render.geometry-batch.{index}",
            )
        for item in remaining_items:
            geometry = item.geometry
            colour, opacity = _render_appearance(item)
            opacity_texture = opacity_textures.get(item.semantic_id)
            scene.add_entity(
                _morph_for_geometry(
                    gs,
                    geometry,
                    item.interaction_role,
                    collision_enabled=False,
                ),
                material=gs.materials.Kinematic(),
                surface=gs.surfaces.Default(
                    color=colour,
                    opacity=(opacity if opacity_texture is None else None),
                    opacity_texture=(
                        gs.textures.ImageTexture(
                            image_array=opacity_texture[0],
                            image_color=opacity_texture[1],
                            encoding="linear",
                        )
                        if opacity_texture is not None
                        else None
                    ),
                    double_sided=True,
                ),
                name=item.semantic_id,
            )
        build_genesis_scene(scene)
        scene.step()
        rgb, _, _, _ = camera.render(rgb=True, force_render=True)
        if rgb is None:
            raise RuntimeError("Genesis camera did not return an RGB image")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(composite_review_panorama(cast(_ImageArray, rgb))).save(
            output_path
        )
        if street_camera is not None:
            street_rgb, _, _, _ = street_camera.render(rgb=True, force_render=True)
            if street_rgb is None:
                raise RuntimeError("Genesis street camera did not return an RGB image")
            Image.fromarray(
                composite_review_panorama(cast(_ImageArray, street_rgb))
            ).save(output_path.with_name("residential-scene-street-closeup.png"))
    finally:
        scene.destroy()
    return output_path


def _render_geometry_batches(
    specification: ResidentialSceneSpec,
) -> tuple[
    tuple[tuple[Path, tuple[float, float, float], float | None], ...],
    tuple[object, ...],
]:
    """Group overview geometry by appearance into a few kinematic entities."""
    groups: dict[
        tuple[tuple[float, float, float], float | None], list[_BatchGeometry]
    ] = {}
    remaining: list[SceneObject] = []
    for item in specification.objects:
        if not _is_batchable_geometry(item.geometry) or (
            "pane-soiling-textured-film" in item.tags
        ):
            remaining.append(item)
            continue
        groups.setdefault(_render_appearance(item), []).append(item.geometry)
    batches = tuple(
        (
            _geometry_batch_mesh_path(tuple(geometries)),
            colour,
            opacity,
        )
        for (colour, opacity), geometries in groups.items()
    )
    return batches, tuple(remaining)


def _render_box_batches(
    specification: ResidentialSceneSpec,
) -> tuple[
    tuple[tuple[Path, tuple[float, float, float], float | None], ...],
    tuple[object, ...],
]:
    """Compatibility name for the generalized overview geometry batching."""
    return _render_geometry_batches(specification)


def _render_appearance(
    item: SceneObject,
) -> tuple[tuple[float, float, float], float | None]:
    """Map explicit visual-soiling classes without changing physical material truth."""
    if "non-target-glazing" in item.tags:
        return (0.22, 0.36, 0.42), None
    soiling_appearances = {
        "pane-soiling-light_film": ((0.47, 0.43, 0.32), 0.28),
        "pane-soiling-moderate_film": ((0.40, 0.34, 0.22), 0.43),
        "pane-soiling-heavy_film": ((0.31, 0.25, 0.15), 0.62),
        "pane-soiling-adhered_spot": ((0.24, 0.20, 0.12), 0.82),
    }
    for tag, appearance in soiling_appearances.items():
        if tag in item.tags:
            return appearance
    return _color(item.material), None


def _is_batchable_geometry(
    geometry: object,
) -> TypeGuard[_BatchGeometry]:
    """Select neutral geometry that can be compiled into one disconnected mesh."""
    return isinstance(geometry, (BoxGeometry, GablePrismGeometry, PolygonPaneGeometry))


def _geometry_batch_mesh_path(
    geometries: tuple[_BatchGeometry, ...],
) -> Path:
    """Compile many neutral objects into one cached disconnected OBJ mesh."""
    digest = sha256(
        "\n".join(geometry.model_dump_json() for geometry in geometries).encode()
    ).hexdigest()[:20]
    path = Path(gettempdir()) / "robot-cleaner" / "geometry-batches" / f"{digest}.obj"
    if path.is_file():
        return path
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    for geometry in geometries:
        geometry_vertices, geometry_faces = _geometry_mesh_data(geometry)
        offset = len(vertices) + 1
        vertices.extend(geometry_vertices)
        faces.extend(
            tuple(offset + local_index for local_index in face)
            for face in geometry_faces
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                *(f"v {x} {y} {z}" for x, y, z in vertices),
                *("f " + " ".join(map(str, face)) for face in faces),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _geometry_mesh_data(
    geometry: _BatchGeometry,
) -> tuple[
    tuple[tuple[float, float, float], ...],
    tuple[tuple[int, ...], ...],
]:
    if not _is_batchable_geometry(geometry):
        raise TypeError(f"unsupported batch geometry: {type(geometry).__name__}")
    shared = geometry.shared_geometry
    shared_vertices = world_frame_vertices(shared)
    if shared_vertices is None:
        raise RuntimeError("geometry has no materializable vertices")
    if isinstance(geometry, BoxGeometry) and geometry.geometry_type == "BOX":
        geometry_faces: tuple[tuple[int, ...], ...] = (
            (0, 2, 3, 1),
            (4, 5, 7, 6),
            (0, 1, 5, 4),
            (2, 6, 7, 3),
            (0, 4, 6, 2),
            (1, 3, 7, 5),
        )
    elif isinstance(geometry, PolygonPaneGeometry):
        count = len(geometry.vertices_xz_m)
        geometry_faces = (
            tuple(range((count - 1) * 2, -1, -2)),
            tuple(range(1, count * 2, 2)),
            *(
                (
                    index * 2,
                    ((index + 1) % count) * 2,
                    ((index + 1) % count) * 2 + 1,
                    index * 2 + 1,
                )
                for index in range(count)
            ),
        )
    else:
        raw_faces = getattr(shared, "faces", None)
        if raw_faces is None:
            raise RuntimeError("geometry has no materializable faces")
        geometry_faces = tuple(
            tuple(int(index) for index in face) for face in raw_faces
        )
    return (
        tuple((vertex.x_m, vertex.y_m, vertex.z_m) for vertex in shared_vertices),
        tuple(tuple(face) for face in geometry_faces),
    )


def composite_review_panorama(rgb: _ImageArray) -> np.ndarray[Any, Any]:
    """Apply the review panorama where Rasterizer emitted its flat background.

    Genesis Rasterizer has no HDRI backdrop contract.  The panorama is
    intentionally post-composited for human visual review only: it cannot
    affect scene lighting, collision geometry, terrain, sensors, or safety.
    """
    if not _SKY_DOME_TEXTURE.is_file():
        raise FileNotFoundError(f"missing review sky texture: {_SKY_DOME_TEXTURE}")
    rendered = np.asarray(rgb).copy()
    with Image.open(_SKY_DOME_TEXTURE) as source:
        panorama = ImageOps.fit(
            source.convert("RGB"),
            (rendered.shape[1], rendered.shape[0]),
            centering=(0.5, 0.35),
        )
    backdrop = np.asarray(panorama)
    background = np.array((184, 209, 235), dtype=np.uint8)
    mask = np.max(np.abs(rendered.astype(np.int16) - background), axis=2) <= 2
    rendered[mask] = backdrop[mask]
    return rendered


def _morph_for_geometry(
    gs: Any,
    geometry: BoxGeometry | GablePrismGeometry | PolygonPaneGeometry,
    interaction_role: InteractionRole,
    *,
    collision_enabled: bool,
) -> object:
    """Build a neutral box or watertight gable mesh at the Genesis edge."""
    collision = (
        collision_enabled and interaction_role is not InteractionRole.KINEMATIC_VISUAL
    )
    if isinstance(geometry, GablePrismGeometry):
        return gs.morphs.Mesh(
            file=str(_gable_mesh_path(geometry)), fixed=True, collision=collision
        )
    if isinstance(geometry, PolygonPaneGeometry):
        return gs.morphs.Mesh(
            file=str(_polygon_pane_mesh_path(geometry)), fixed=True, collision=collision
        )
    box = geometry
    return gs.morphs.Box(
        pos=(box.center_x_m, box.center_y_m, box.center_z_m),
        size=(box.size_x_m, box.size_y_m, box.size_z_m),
        euler=box.euler_deg,
        fixed=True,
        collision=collision,
    )


def _material_for_role(
    gs: Any,
    interaction_role: InteractionRole,
    *,
    collision_enabled: bool,
) -> object | None:
    """Keep collision-disabled fixed geometry out of the rigid solver."""
    if collision_enabled and interaction_role is not InteractionRole.KINEMATIC_VISUAL:
        return None
    return gs.materials.Kinematic()


def _gable_mesh_path(geometry: GablePrismGeometry) -> Path:
    """Write one repeatable low-poly watertight OBJ in the local cache."""
    digest = sha256(geometry.model_dump_json().encode()).hexdigest()[:16]
    path = Path(gettempdir()) / "robot-cleaner" / "gable-meshes" / f"{digest}.obj"
    if path.is_file():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    left = geometry.center_x_m - geometry.size_x_m / 2.0
    right = geometry.center_x_m + geometry.size_x_m / 2.0
    front = geometry.center_y_m - geometry.size_y_m / 2.0
    rear = geometry.center_y_m + geometry.size_y_m / 2.0
    eaves = geometry.center_z_m - geometry.size_z_m / 2.0
    ridge = geometry.center_z_m + geometry.size_z_m / 2.0
    vertices = (
        (left, front, eaves),
        (right, front, eaves),
        (geometry.center_x_m, front, ridge),
        (left, rear, eaves),
        (right, rear, eaves),
        (geometry.center_x_m, rear, ridge),
    )
    faces = ((1, 2, 3), (4, 6, 5), (1, 4, 5, 2), (1, 3, 6, 4), (2, 5, 6, 3))
    lines = [
        *(f"v {x} {y} {z}" for x, y, z in vertices),
        *("f " + " ".join(map(str, face)) for face in faces),
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _polygon_pane_mesh_path(geometry: PolygonPaneGeometry) -> Path:
    """Build the exact O4 outline as a cached watertight Genesis mesh."""
    digest = sha256(geometry.model_dump_json().encode()).hexdigest()[:16]
    path = (
        Path(gettempdir()) / "robot-cleaner" / "polygon-pane-meshes" / f"{digest}.obj"
    )
    if path.is_file():
        return path
    shared = geometry.shared_geometry
    vertices = world_frame_vertices(shared)
    if vertices is None:
        raise RuntimeError("polygon pane has no materializable vertices")
    count = len(shared.vertices_xy_m)
    faces = (
        tuple(range(count, 0, -1)),
        tuple(range(count + 1, count * 2 + 1)),
        *(
            (
                index + 1,
                (index + 1) % count + 1,
                (index + 1) % count + count + 1,
                index + count + 1,
            )
            for index in range(count)
        ),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            (
                *(f"v {vertex.x_m} {vertex.y_m} {vertex.z_m}" for vertex in vertices),
                *("f " + " ".join(map(str, face)) for face in faces),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _color(material: MountingSurfaceMaterial | None) -> tuple[float, float, float]:
    """Select adapter color from neutral physical material, never semantic type."""
    colors = {
        MountingSurfaceMaterial.BRICK: (0.68, 0.42, 0.24),
        MountingSurfaceMaterial.RENDER: (0.75, 0.55, 0.35),
        MountingSurfaceMaterial.SLATE: (0.15, 0.18, 0.22),
        MountingSurfaceMaterial.GLASS: (0.15, 0.65, 0.9),
        MountingSurfaceMaterial.CONCRETE: (0.38, 0.38, 0.38),
        MountingSurfaceMaterial.PAVING: (0.65, 0.62, 0.55),
        MountingSurfaceMaterial.TARMAC: (0.12, 0.14, 0.16),
        MountingSurfaceMaterial.GRASS: (0.18, 0.55, 0.2),
        MountingSurfaceMaterial.SOIL: (0.26, 0.13, 0.06),
        MountingSurfaceMaterial.TIMBER: (0.40, 0.26, 0.14),
        MountingSurfaceMaterial.METAL: (0.12, 0.14, 0.16),
        MountingSurfaceMaterial.UPVC: (0.92, 0.92, 0.88),
    }
    return (
        (0.55, 0.40, 0.65)
        if material is None
        else colors.get(material, (0.55, 0.40, 0.65))
    )
