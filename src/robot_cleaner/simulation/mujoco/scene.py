"""Build the neutral residential specification as one MuJoCo scene.

One `SceneObject` becomes one entity keyed by semantic id. The terrain height
field is native; declared terrain regions are aliases of it, never slab bodies on
top of it. Physics parameters (friction, density) come from the scene's versioned
table, not from literals in this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import ModuleType

import numpy as np
from scipy.spatial.transform import Rotation

from robot_cleaner.simulation.infrastructure.rendering.appearance import (
    appearance_rgba,
)
from robot_cleaner.simulation.models import ReviewBox
from robot_cleaner.simulation.mujoco.models import MuJoCoSceneStats
from robot_cleaner.simulation.mujoco.native import native_mujoco
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    TriangleMeshGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    P0_SCENE_PHYSICS,
    MaterialPhysics,
    ScenePhysicsParameters,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)

# Bitmasks: the robot (1) collides with static (2) and dynamic (4) geometry; the
# static scene never collides with itself, and dynamic bodies collide with all.
STATIC_CONTYPE = 2
STATIC_CONAFFINITY = 1 | 4
DYNAMIC_CONTYPE = 4
DYNAMIC_CONAFFINITY = 1 | 2 | 4
VISUAL_GROUP = 2
# The visual group a review box is compiled into. The viewer's Rendering panel
# toggles this group, so a reviewer shows and hides the plan there.
REVIEW_GEOM_GROUP = 3


@dataclass(frozen=True)
class SceneBuild:
    """A built spec plus the measured shape of the scene it carries."""

    spec: ModuleType
    stats: MuJoCoSceneStats
    terrain_region_ids: frozenset[str]


def add_scene(
    spec: ModuleType,
    scene: ResidentialSceneSpec,
    *,
    physics: ScenePhysicsParameters = P0_SCENE_PHYSICS,
) -> SceneBuild:
    """Attach one scene's terrain and objects to an existing robot spec."""
    root_body = spec.worldbody
    _add_terrain(spec, root_body, scene)
    regions = terrain_region_ids(scene.objects)
    counts = {"static": 0, "dynamic": 0, "visual": 0, "mesh": 0}
    body_by_id: dict[str, ModuleType] = {}
    world_frame_position_by_id: dict[str, np.ndarray] = {}
    for index, item in enumerate(scene.objects):
        if item.terrain_region:
            continue
        geometry = _geometry_shape(item, index, spec, counts)
        if geometry is None:
            counts["visual"] += 1
            continue
        material = physics.for_material(item.material)
        rgba = list(appearance_rgba(item.material, item.scene_object_type))
        match item.interaction_role:
            case InteractionRole.STATIC_COLLIDABLE:
                _add_static_geom(root_body, item, geometry, material, rgba)
                counts["static"] += 1
            case InteractionRole.DYNAMIC_RIGID:
                body = _add_dynamic_body(
                    spec,
                    root_body,
                    item,
                    geometry,
                    material,
                    rgba,
                    body_by_id,
                    world_frame_position_by_id,
                )
                body_by_id[item.semantic_id] = body
                world_frame_position_by_id[item.semantic_id] = np.asarray(
                    geometry.position, dtype=float
                )
                counts["dynamic"] += 1
            case _:
                _add_visual_geom(root_body, item, geometry, rgba)
                counts["visual"] += 1
    return SceneBuild(
        spec=spec,
        stats=MuJoCoSceneStats(
            scene_id=scene.terrain.semantic_id,
            seed=scene.seed,
            scene_object_count=len(scene.objects),
            static_geom_count=counts["static"],
            dynamic_body_count=counts["dynamic"],
            visual_geom_count=counts["visual"],
            terrain_region_count=len(regions),
            mesh_count=counts["mesh"],
            body_count=0,
            geom_count=0,
            degree_of_freedom_count=0,
            compile_seconds=0.0,
        ),
        terrain_region_ids=regions,
    )


def measure_compiled_scene(
    build: SceneBuild, mechanism: ModuleType, compile_seconds: float
) -> MuJoCoSceneStats:
    """Fill the shape fields after compilation, when MuJoCo knows them."""
    stats = build.stats
    return stats.model_copy(
        update={
            "body_count": int(mechanism.nbody),
            "geom_count": int(mechanism.ngeom),
            "degree_of_freedom_count": int(mechanism.nv),
            "compile_seconds": compile_seconds,
        }
    )


def _add_terrain(
    spec: ModuleType, root_body: ModuleType, scene: ResidentialSceneSpec
) -> None:
    mujoco = native_mujoco()
    terrain = scene.terrain
    heights = (
        np.asarray(terrain.height_samples, dtype=float).T * terrain.vertical_scale_m
    )
    low, high = float(heights.min()), float(heights.max())
    span = max(high - low, 1.0e-3)
    rows, columns = heights.shape
    half_x = (columns - 1) * terrain.horizontal_scale_m / 2.0
    half_y = (rows - 1) * terrain.horizontal_scale_m / 2.0
    spec.add_hfield(
        name="terrain",
        nrow=rows,
        ncol=columns,
        size=[half_x, half_y, span, 0.5],
        userdata=((heights - low) / span).ravel().tolist(),
    )
    root_body.add_geom(
        name="terrain",
        type=mujoco.mjtGeom.mjGEOM_HFIELD,
        hfieldname="terrain",
        rgba=[0.42, 0.38, 0.28, 1.0],
        pos=[
            terrain.origin_x_m + half_x,
            terrain.origin_y_m + half_y,
            low,
        ],
        contype=STATIC_CONTYPE,
        conaffinity=STATIC_CONAFFINITY,
        friction=list(P0_SCENE_PHYSICS.for_material(None).friction),
    )


@dataclass(frozen=True)
class _GeomShape:
    """One prepared geom: a native primitive or a mesh plus its pose."""

    primitive: str
    position: tuple[float, float, float]
    quat_wxyz: tuple[float, float, float, float]
    size: tuple[float, float, float] | None = None
    mesh_name: str | None = None
    volume_m3: float = 0.0


def _geometry_shape(
    item: SceneObject,
    index: int,
    spec: ModuleType,
    counts: dict[str, int],
) -> _GeomShape | None:
    geometry = item.geometry
    match geometry:
        case BoxGeometry():
            return _GeomShape(
                primitive="box",
                position=(
                    geometry.center_x_m,
                    geometry.center_y_m,
                    geometry.center_z_m,
                ),
                quat_wxyz=_quat(
                    geometry.roll_deg, geometry.pitch_deg, geometry.yaw_deg
                ),
                size=(
                    geometry.size_x_m / 2.0,
                    geometry.size_y_m / 2.0,
                    geometry.size_z_m / 2.0,
                ),
                volume_m3=(geometry.size_x_m * geometry.size_y_m * geometry.size_z_m),
            )
        case GablePrismGeometry() | HipRoofGeometry():
            mesh = geometry.shared_geometry
            return _mesh_shape(index, spec, mesh, counts)
        case PolygonPaneGeometry():
            mesh = geometry.shared_geometry
            return _mesh_shape(index, spec, mesh, counts)
    return None


def _mesh_shape(
    index: int,
    spec: ModuleType,
    mesh: TriangleMeshGeometry | ExtrudedPolygon,
    counts: dict[str, int],
) -> _GeomShape:
    vertices, faces = _mesh_triangles(mesh)
    name = f"scene_mesh_{index}"
    spec.add_mesh(
        name=name,
        uservert=[coordinate for vertex in vertices for coordinate in vertex],
        userface=[index for face in faces for index in face],
    )
    counts["mesh"] += 1
    transform = mesh.transform
    return _GeomShape(
        primitive="mesh",
        position=(
            transform.translation.x_m,
            transform.translation.y_m,
            transform.translation.z_m,
        ),
        quat_wxyz=_quat(transform.roll_deg, transform.pitch_deg, transform.yaw_deg),
        mesh_name=name,
    )


def _mesh_triangles(
    mesh: TriangleMeshGeometry | ExtrudedPolygon,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    if isinstance(mesh, TriangleMeshGeometry):
        return (
            [(v.x_m, v.y_m, v.z_m) for v in mesh.vertices],
            list(mesh.faces),
        )
    half = mesh.height_m / 2.0
    outline = mesh.vertices_xy_m
    vertices = [(x, y, -half) for x, y in outline] + [(x, y, half) for x, y in outline]
    count = len(outline)
    faces: list[tuple[int, int, int]] = []
    for index in range(1, count - 1):
        faces.append((0, index + 1, index))
        faces.append((count, count + index, count + index + 1))
    for index in range(count):
        following = (index + 1) % count
        faces.append((index, following, count + following))
        faces.append((index, count + following, count + index))
    return vertices, faces


def _add_static_geom(
    root_body: ModuleType,
    item: SceneObject,
    shape: _GeomShape,
    material: MaterialPhysics,
    rgba: list[float],
) -> None:
    root_body.add_geom(
        name=item.semantic_id,
        **_geom_kwargs(shape),
        rgba=rgba,
        contype=STATIC_CONTYPE,
        conaffinity=STATIC_CONAFFINITY,
        **_contact_kwargs(material),
    )


def _add_dynamic_body(
    spec: ModuleType,
    root_body: ModuleType,
    item: SceneObject,
    shape: _GeomShape,
    material: MaterialPhysics,
    rgba: list[float],
    body_by_id: dict[str, ModuleType],
    world_frame_position_by_id: dict[str, np.ndarray],
) -> ModuleType:
    parent = body_by_id.get(item.parent_id) if item.parent_id else None
    position = np.asarray(shape.position, dtype=float)
    local_position = position
    if parent is not None and item.parent_id is not None:
        local_position = position - world_frame_position_by_id[item.parent_id]
        body = parent.add_body(
            name=item.semantic_id,
            pos=local_position.tolist(),
            quat=list(shape.quat_wxyz),
        )
    else:
        body = root_body.add_body(
            name=item.semantic_id,
            pos=position.tolist(),
            quat=list(shape.quat_wxyz),
        )
    body.add_freejoint()
    geom_kwargs = _geom_kwargs(shape)
    geom_kwargs.pop("pos", None)
    geom_kwargs.pop("quat", None)
    body.add_geom(
        mass=max(shape.volume_m3 * material.density_kg_m3, 0.05),
        rgba=rgba,
        contype=DYNAMIC_CONTYPE,
        conaffinity=DYNAMIC_CONAFFINITY,
        **_contact_kwargs(material),
        **geom_kwargs,
    )
    return body


def _add_visual_geom(
    root_body: ModuleType, item: SceneObject, shape: _GeomShape, rgba: list[float]
) -> None:
    """Draw a scene object the solver ignores at the same colour as any other.

    The interaction role says the solver has no business with this scene
    object; it is not a statement about appearance, so it never changes opacity.
    """
    root_body.add_geom(
        name=item.semantic_id,
        **_geom_kwargs(shape),
        rgba=rgba,
        contype=0,
        conaffinity=0,
        group=VISUAL_GROUP,
    )


def add_review_boxes(spec: ModuleType, boxes: tuple[ReviewBox, ...]) -> None:
    """Compile review boxes into the scene as non-colliding visual geoms."""
    if not boxes:
        return
    mujoco = native_mujoco()
    for box in boxes:
        spec.worldbody.add_geom(
            name=box.box_id,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=list(box.centre_m),
            quat=list(box.quaternion_wxyz),
            size=list(box.half_size_m),
            rgba=list(box.rgba),
            contype=0,
            conaffinity=0,
            group=REVIEW_GEOM_GROUP,
        )


def _geom_kwargs(shape: _GeomShape) -> dict[str, object]:
    mujoco = native_mujoco()
    kwargs: dict[str, object] = {
        "pos": list(shape.position),
        "quat": list(shape.quat_wxyz),
    }
    if shape.primitive == "mesh":
        kwargs["type"] = mujoco.mjtGeom.mjGEOM_MESH
        kwargs["meshname"] = shape.mesh_name
    else:
        kwargs["type"] = mujoco.mjtGeom.mjGEOM_BOX
        kwargs["size"] = list(shape.size or (0.05, 0.05, 0.05))
    return kwargs


def _contact_kwargs(material: MaterialPhysics) -> dict[str, object]:
    return {
        "friction": list(material.friction),
        "solref": list(material.contact_solref),
        "solimp": list(material.contact_solimp),
    }


def _quat(
    roll_deg: float, pitch_deg: float, yaw_deg: float
) -> tuple[float, float, float, float]:
    """Compose the scene's XYZ rotation, not scipy's intrinsic XYZ order.

    `Transform3D.rotation_matrix` and the OpenUSD `rotateXYZ` op both compose
    `Rz(yaw) * Ry(pitch) * Rx(roll)`, which is scipy's *extrinsic* `xyz` order.
    The upper-case `XYZ` used here composed `Rx * Ry * Rz`, so any box with two
    non-zero angles was mis-oriented in the simulator while the exported OpenUSD
    stage and the scene's own bounds kept the other answer; opposite-row roofs,
    which carry pitch and a 180 degree yaw, rendered inverted.
    """
    x, y, z, w = Rotation.from_euler(
        "xyz", [roll_deg, pitch_deg, yaw_deg], degrees=True
    ).as_quat()
    return (float(w), float(x), float(y), float(z))
