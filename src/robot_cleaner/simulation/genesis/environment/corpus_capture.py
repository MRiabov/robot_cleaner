"""Fast kinematic Genesis capture of real residential scene geometry."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import radians, tan
from numbers import Integral
from pathlib import Path
from tempfile import gettempdir
from time import perf_counter
from typing import Any, cast

import numpy as np
from PIL import Image

from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    CaptureChannelFile,
    GenesisFrameCapture,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisSceneResult,
    scene_manifest_digest,
)
from robot_cleaner.shared.geometry.primitives.primitives import OrientedBox
from robot_cleaner.simulation.genesis.environment.procedural import _color
from robot_cleaner.simulation.genesis.runtime.adapter import get_genesis_module
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    GenesisSceneContribution,
    GenesisSceneSession,
    build_genesis_scene,
    create_genesis_scene,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    ExtrudedPolygon,
    TriangleMeshGeometry,
    world_frame_vertices,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
)

_CAMERA_POSITION_M = (19.0, -17.0, 16.0)
_CAMERA_LOOKAT_M = (6.0, 8.0, 2.0)
_CAMERA_FOV_DEG = 45.0
_CAMERA_NEAR_M = 0.05
_CAMERA_FAR_M = 100.0


@dataclass(frozen=True)
class _CaptureHandle:
    scene: Any
    camera: Any
    semantic_entities: tuple[tuple[str, Any], ...]


def capture_genesis_scene_batch(
    units: tuple[tuple[SynthesisSceneResult, ResidentialSceneSpec], ...],
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (256, 192),
) -> tuple[GenesisFrameCapture, ...]:
    """Build one atlas for an exact batch and capture all four raster channels."""
    if not units:
        raise ValueError("CAPTURE_BATCH_EMPTY")
    session = GenesisSceneSession()
    for index, (result, scene) in enumerate(units):
        _require_matching_unit(result, scene)
        session.register(
            GenesisSceneContribution(
                slot_id=_slot_id(index),
                prepare=lambda selected=scene: _assemble_capture_scene(
                    selected, resolution
                ),
                seed=scene.seed,
                world_frame_origin=(float((index + 1) * 4096), 0.0, 0.0),
            )
        )
    session.freeze_registration()
    build_started = perf_counter()
    session.build_once()
    build_elapsed_s = perf_counter() - build_started
    try:
        handles: list[_CaptureHandle] = []
        for index, (result, scene) in enumerate(units):
            with session.lease((_slot_id(index),), seed=scene.seed):
                handles.append(_assemble_capture_scene(scene, resolution))
        handles[0].scene.step()
        captures = _capture_sequentially(
            units,
            tuple(handles),
            output_dir,
            resolution,
            build_elapsed_s,
        )
    finally:
        session.close()
    return captures


def _capture_sequentially(
    units: tuple[tuple[SynthesisSceneResult, ResidentialSceneSpec], ...],
    handles: tuple[_CaptureHandle, ...],
    output_dir: Path,
    resolution: tuple[int, int],
    build_elapsed_s: float,
) -> tuple[GenesisFrameCapture, ...]:
    captures: list[GenesisFrameCapture] = []
    for (result, scene), handle in zip(units, handles, strict=True):
        render_started = perf_counter()
        channels = handle.camera.render(
            rgb=True,
            depth=True,
            segmentation=True,
            colorize_seg=False,
            normal=True,
            force_render=True,
        )
        render_elapsed_s = perf_counter() - render_started
        captures.append(
            _write_capture(
                result,
                scene,
                handle,
                output_dir / f"{result.ordinal:04d}",
                resolution,
                *channels,
                renderer_index=getattr(
                    handle.camera, "_visualizer"
                ).segmentation_idx_dict,
                build_elapsed_s=build_elapsed_s,
                render_elapsed_s=render_elapsed_s,
            )
        )
    return tuple(captures)


def _assemble_capture_scene(
    specification: ResidentialSceneSpec, resolution: tuple[int, int]
) -> _CaptureHandle:
    gs = get_genesis_module(specification.seed)
    scene = create_genesis_scene(
        gs,
        sim_options=gs.options.SimOptions(dt=0.01, gravity=(0.0, 0.0, -9.81)),
        vis_options=gs.options.VisOptions(
            background_color=(0.72, 0.82, 0.92),
            ambient_light=(0.6, 0.6, 0.6),
            shadow=False,
            plane_reflection=False,
            show_cameras=False,
            segmentation_level="entity",
        ),
        show_viewer=False,
    )
    material = gs.materials.Kinematic()
    semantic_entities: list[tuple[str, Any]] = [
        (
            "TERRAIN",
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
                material=material,
                surface=gs.surfaces.Default(color=(0.20, 0.42, 0.16)),
                name=specification.terrain.semantic_id,
            ),
        )
    ]
    grouped: dict[tuple[str, object, bool], list[SceneObject]] = {}
    for item in specification.objects:
        translucent = item.interaction_role is InteractionRole.KINEMATIC_VISUAL
        grouped.setdefault(
            (item.scene_object_type.value, item.material, translucent), []
        ).append(item)
    for group_index, ((type, material_name, translucent), items) in enumerate(
        sorted(grouped.items(), key=lambda entry: str(entry[0]))
    ):
        semantic_entities.append(
            (
                type,
                scene.add_entity(
                    gs.morphs.Mesh(
                        file=str(_combined_mesh_path(tuple(items))),
                        fixed=True,
                        collision=False,
                    ),
                    material=material,
                    surface=gs.surfaces.Default(
                        color=_color(material_name),
                        opacity=0.55 if translucent else None,
                    ),
                    name=f"capture.class.{type.lower()}.{group_index}",
                ),
            ),
        )
    camera = scene.add_camera(
        res=resolution,
        pos=_CAMERA_POSITION_M,
        lookat=_CAMERA_LOOKAT_M,
        up=(0.0, 0.0, 1.0),
        fov=_CAMERA_FOV_DEG,
        GUI=False,
        near=_CAMERA_NEAR_M,
        far=_CAMERA_FAR_M,
    )
    build_genesis_scene(scene)
    return _CaptureHandle(scene, camera, tuple(semantic_entities))


def _write_capture(
    result: SynthesisSceneResult,
    scene: ResidentialSceneSpec,
    handle: _CaptureHandle,
    output_dir: Path,
    resolution: tuple[int, int],
    rgb: object | None,
    depth: object | None,
    semantic: object | None,
    normal: object | None,
    *,
    renderer_index: dict[object, object],
    build_elapsed_s: float,
    render_elapsed_s: float,
) -> GenesisFrameCapture:
    if any(channel is None for channel in (rgb, depth, semantic, normal)):
        raise RuntimeError("CAPTURE_GENESIS_CHANNEL_MISSING")
    arrays = tuple(
        np.asarray(cast(object, channel)) for channel in (rgb, depth, semantic, normal)
    )
    rgb_array, depth_array, semantic_array, normal_array = arrays
    expected_shape = (resolution[1], resolution[0])
    if any(array.shape[:2] != expected_shape for array in arrays):
        raise RuntimeError("CAPTURE_CHANNEL_RESOLUTION_MISMATCH")
    entity_semantics = {
        int(entity.idx): semantic_label
        for semantic_label, entity in handle.semantic_entities
    }
    semantic_array, semantic_index = _compact_semantic_labels(
        semantic_array, entity_semantics, renderer_index
    )
    entity_types = tuple(
        type(entity).__name__ for _, entity in handle.semantic_entities
    )
    if set(entity_types) != {"KinematicEntity"}:
        raise RuntimeError(f"CAPTURE_NON_KINEMATIC_ENTITY:{sorted(set(entity_types))}")
    output_dir.mkdir(parents=True, exist_ok=True)
    rgb_path = output_dir / "policy-observation" / "rgb.png"
    rgb_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb_array.astype(np.uint8, copy=False)).save(rgb_path)
    depth_path = output_dir / "policy-observation" / "depth.npy"
    semantic_path = output_dir / "training-truth" / "semantic.npy"
    normal_path = output_dir / "training-truth" / "normal.npy"
    for path, array in (
        (depth_path, depth_array),
        (semantic_path, semantic_array),
        (normal_path, normal_array),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, array, allow_pickle=False)
    root = output_dir.parent
    return GenesisFrameCapture(
        unit_id=result.unit_id,
        scene_manifest_digest=scene_manifest_digest(scene),
        generator_revision=scene.generator_revision,
        resolution_px=resolution,
        camera_position_m=_CAMERA_POSITION_M,
        camera_lookat_m=_CAMERA_LOOKAT_M,
        camera_up=(0.0, 0.0, 1.0),
        vertical_fov_deg=_CAMERA_FOV_DEG,
        focal_length_px=_focal_length_px(resolution, _CAMERA_FOV_DEG),
        principal_point_px=((resolution[0] - 1) / 2.0, (resolution[1] - 1) / 2.0),
        near_plane_m=_CAMERA_NEAR_M,
        far_plane_m=_CAMERA_FAR_M,
        rgb=_capture_file_entry(rgb_path, rgb_array, "image/png", root),
        depth=_capture_file_entry(depth_path, depth_array, "application/x-npy", root),
        semantic=_capture_file_entry(
            semantic_path, semantic_array, "application/x-npy", root
        ),
        normal=_capture_file_entry(
            normal_path, normal_array, "application/x-npy", root
        ),
        semantic_index=semantic_index,
        visible_semantic_labels=tuple(
            sorted(
                semantic_index[int(index)]
                for index in np.unique(semantic_array)
                if int(index) >= 0
            )
        ),
        kinematic_entity_count=len(entity_types),
        rigid_entity_count=0,
        build_elapsed_s=build_elapsed_s,
        render_elapsed_s=render_elapsed_s,
    )


def _compact_semantic_labels(
    semantic_array: np.ndarray,
    entity_semantics: dict[int, str],
    renderer_index: dict[object, object],
) -> tuple[np.ndarray, dict[int, str]]:
    """Replace transient Genesis compact IDs with stable semantic-class IDs."""
    compact_semantics = {
        int(compact_index): entity_semantics[int(entity_index)]
        for compact_index, entity_index in renderer_index.items()
        if isinstance(entity_index, Integral) and int(entity_index) in entity_semantics
    }
    background_indices = {
        int(compact_index)
        for compact_index, entity_index in renderer_index.items()
        if entity_index == -1
    }
    unknown = (
        set(int(value) for value in np.unique(semantic_array))
        - set(compact_semantics)
        - background_indices
    )
    if unknown:
        raise RuntimeError(f"CAPTURE_SEMANTIC_INDEX_UNKNOWN:{sorted(unknown)}")
    semantic_index = {
        index: label
        for index, label in enumerate(sorted(set(compact_semantics.values())))
    }
    stable_index_by_label = {label: index for index, label in semantic_index.items()}
    remapped_semantic = np.full(semantic_array.shape, -1, dtype=np.int16)
    for compact_index, label in compact_semantics.items():
        remapped_semantic[semantic_array == compact_index] = stable_index_by_label[
            label
        ]
    return remapped_semantic, semantic_index


def _capture_file_entry(
    path: Path, array: np.ndarray, media_type: str, root: Path
) -> CaptureChannelFile:
    return CaptureChannelFile(
        relative_path=path.relative_to(root).as_posix(),
        digest=sha256(path.read_bytes()).hexdigest(),
        media_type=media_type,
        dtype=str(array.dtype),
        shape=tuple(int(dimension) for dimension in array.shape),
    )


def _combined_mesh_path(items: tuple[SceneObject, ...]) -> Path:
    digest = sha256(
        "\n".join(item.geometry.model_dump_json() for item in items).encode()
    ).hexdigest()[:24]
    path = Path(gettempdir()) / "robot-cleaner" / "capture-meshes" / f"{digest}.obj"
    if path.is_file():
        return path
    lines: list[str] = ["# Exact combined capture mesh"]
    vertex_offset = 0
    for item in items:
        shared = item.geometry.shared_geometry
        vertices = world_frame_vertices(shared)
        if vertices is None:
            raise ValueError(
                f"CAPTURE_GEOMETRY_VERTICES_UNAVAILABLE:{item.semantic_id}"
            )
        lines.extend(
            f"v {vertex.x_m:.9f} {vertex.y_m:.9f} {vertex.z_m:.9f}"
            for vertex in vertices
        )
        for face in _shared_faces(shared):
            lines.append(
                "f " + " ".join(str(vertex_offset + index + 1) for index in face)
            )
        vertex_offset += len(vertices)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _shared_faces(
    geometry: OrientedBox | ExtrudedPolygon | TriangleMeshGeometry,
) -> tuple[tuple[int, ...], ...]:
    if isinstance(geometry, OrientedBox):
        return (
            (0, 2, 3, 1),
            (4, 5, 7, 6),
            (0, 1, 5, 4),
            (2, 6, 7, 3),
            (0, 4, 6, 2),
            (1, 3, 7, 5),
        )
    if isinstance(geometry, TriangleMeshGeometry):
        return geometry.faces
    count = len(geometry.vertices_xy_m)
    lower = tuple(index * 2 for index in range(count))
    upper = tuple(index * 2 + 1 for index in range(count))
    sides = tuple(
        (
            index * 2,
            ((index + 1) % count) * 2,
            ((index + 1) % count) * 2 + 1,
            index * 2 + 1,
        )
        for index in range(count)
    )
    return (tuple(reversed(lower)), upper, *sides)


def _require_matching_unit(
    result: SynthesisSceneResult, scene: ResidentialSceneSpec
) -> None:
    if result.manifest_digest != scene_manifest_digest(scene):
        raise ValueError("CAPTURE_SCENE_MANIFEST_DIGEST_MISMATCH")
    if result.generator_revision != scene.generator_revision:
        raise ValueError("CAPTURE_SCENE_GENERATOR_REVISION_MISMATCH")


def _slot_id(index: int) -> str:
    return f"corpus-{index:04d}"


def _focal_length_px(
    resolution: tuple[int, int], vertical_fov_deg: float
) -> tuple[float, float]:
    focal = resolution[1] / (2.0 * tan(radians(vertical_fov_deg) / 2.0))
    return (focal, focal)
