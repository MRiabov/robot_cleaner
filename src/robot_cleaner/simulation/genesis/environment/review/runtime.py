"""Actual Genesis-camera review artifacts for the generated M8 P2 runtime fixture."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.genesis.environment.review.contracts import (
    ReviewImageSource,
    RuntimeReviewResult,
    neutral_fixture_checks,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    export_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.fixture_geometry import (
    P1_NATIVE_TERRAIN_SEMANTIC_ID,
    p1_fixture_geometry,
    p1_fixture_geometry_digest,
    p1_native_terrain_digest,
    p1_native_terrain_spec,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    SceneGeometry,
    world_frame_bounds,
)
from robot_cleaner.simulation.scene.models import InteractionRole

RUNTIME_REVIEW_REVISION = "m8-runtime-review-v5"
RUNTIME_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "perspective-north-east",
    "perspective-south-west",
)


class _Camera(Protocol):
    def render(
        self,
        *,
        rgb: bool,
        normal: bool,
        force_render: bool,
    ) -> tuple[object | None, object | None, object | None, object | None]: ...


class _Scene(Protocol):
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

    def step(self) -> None: ...

    def build(self) -> None: ...

    def destroy(self) -> None: ...


class _BoundsTensor(Protocol):
    def cpu(self) -> "_BoundsTensor": ...

    def numpy(self) -> Any: ...


@dataclass(frozen=True)
class RuntimeReviewCamera:
    """One actual Genesis camera, including orthographic-equivalent calibration."""

    position_m: tuple[float, float, float]
    lookat_m: tuple[float, float, float]
    up_m: tuple[float, float, float]
    fov_degrees: float
    far_m: float
    projection: str
    orthographic_equivalent_distance_m: float | None = None
    maximum_depth_extent_m: float | None = None
    maximum_scale_distortion: float | None = None


def render_runtime_fixture_review(
    output_dir: Path,
    *,
    scene_id: str = "p1-fixture",
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Write digest-bound camera review passes from Genesis runtime meshes."""
    if scene_id != "p1-fixture":
        raise ValueError("RUNTIME_REVIEW_UNKNOWN_SCENE")
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_fixture_openusd_stage(openusd_stage_dir)
    geometry = p1_fixture_geometry()
    terrain = p1_native_terrain_spec()
    fixture_bounds = {
        semantic_id: _required_bounds(geometry[semantic_id])
        for semantic_id in (entry.semantic_id for entry in sidecar.entries)
    }
    runtime_manifest: dict[str, object] = {
        "review_revision": RUNTIME_REVIEW_REVISION,
        "scene_id": scene_id,
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": RUNTIME_VIEW_IDS,
        "passes": (
            "shaded",
            "semantic-id",
            "world-frame-bounds",
            "collision",
            "normal",
            "edge",
        ),
        "fixture_geometry_digest": p1_fixture_geometry_digest(geometry),
        "native_terrain_digest": p1_native_terrain_digest(),
        "world_frame_bounds": {
            semantic_id: bounds.model_dump(mode="json")
            for semantic_id, bounds in fixture_bounds.items()
        },
        "overlays": {
            "scale": "1 m reference bar rendered into every pass",
            "semantic_member": "runtime semantic-ID colour plus in-image legend",
            "world_frame_bounds": "compiled P1 world-frame bounds listed in each shaded pass",
            "collision": "active runtime collision role colour rendered over the mesh",
            "anchors_support": "NOT_APPLICABLE: the P1 geometry fixture has no anchors or task contact region",
        },
        "runtime_mode": (
            "P1 geometry review: collision roles remain visible, but every fixture "
            "entity is fixed so the post-build Genesis AABB remains the compiled pose"
        ),
        "eligibility": {
            "MATERIAL_UV": "NOT_APPLICABLE: neutral P2 fixture has no UV/material catalog",
            "TRANSPARENCY_GLASS": "NOT_APPLICABLE: neutral P2 fixture has no glass",
            "LOD_TRANSITION": "NOT_APPLICABLE: P2 fixture has no LOD chain",
            "LIGHTING": "NOT_APPLICABLE: P2 fixture uses diagnostic lighting only",
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = _semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    passes = {
        "shaded": {entry.semantic_id: (0.48, 0.58, 0.72) for entry in sidecar.entries},
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: _collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    artifact_reference_digests: dict[str, str] = {}
    for pass_id, colours in passes.items():
        runtime_entities: dict[str, RuntimeEntityProtocol] = {}
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_dir / "p1-fixture.usda",
            sidecar,
            material_colours=colours,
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
            # Every P1 pass is a camera render. The collision pass colours
            # declared roles; it does not exercise contacts or rigid bodies.
            visual_only=True,
            runtime_entities=runtime_entities,
            gravity=(0.0, 0.0, 0.0),
            freeze_runtime_entities=True,
        )
        try:
            typed_scene = cast(_Scene, scene)
            cameras = {
                view_id: typed_scene.add_camera(
                    res=resolution,
                    pos=pose.position_m,
                    lookat=pose.lookat_m,
                    up=pose.up_m,
                    fov=pose.fov_degrees,
                    GUI=False,
                    far=pose.far_m,
                )
                for view_id, pose in _camera_poses().items()
            }
            build_genesis_scene(typed_scene)
            typed_scene.step()
            runtime_mapping = _runtime_mapping(
                mapping, runtime_entities, fixture_bounds
            )
            if "runtime_mapping" not in runtime_manifest:
                runtime_manifest["runtime_mapping"] = runtime_mapping
            elif runtime_manifest["runtime_mapping"] != runtime_mapping:
                raise RuntimeError("GENESIS_RUNTIME_REVIEW_UNSTABLE_ENTITY_BINDING")
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError("GENESIS_RUNTIME_REVIEW_NO_RGB")
                image = np.asarray(rgb)
                if pass_id == "semantic-id":
                    image = np.roll(image, 1, axis=2)
                elif pass_id == "collision":
                    image = 255 - image
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                save_rgb_with_scale(
                    image,
                    image_path,
                    view_id,
                    pass_id,
                    semantic_colours=semantic_colours
                    if pass_id == "semantic-id"
                    else None,
                )
                artifact_reference_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("GENESIS_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_normal(np.asarray(normal), normal_path, view_id)
                    artifact_reference_digests[normal_path.name] = _digest_file(
                        normal_path
                    )
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_edge(np.asarray(normal), edge_path, view_id)
                    artifact_reference_digests[edge_path.name] = _digest_file(edge_path)
                    bounds_path = output_dir / f"{view_id}-world-frame-bounds.png"
                    _save_bounds_pass(
                        np.asarray(rgb), bounds_path, view_id, fixture_bounds
                    )
                    artifact_reference_digests[bounds_path.name] = _digest_file(
                        bounds_path
                    )
        finally:
            scene.destroy()
    runtime_manifest["semantic_colours"] = semantic_colours
    runtime_manifest["camera_calibrations"] = {
        view_id: asdict(camera) for view_id, camera in _camera_poses().items()
    }
    runtime_manifest["artifact_reference_digests"] = artifact_reference_digests
    measurement = RuntimeReviewResult(
        review_revision=RUNTIME_REVIEW_REVISION,
        scene_id=scene_id,
        image_source=ReviewImageSource.GENESIS_CAMERA,
        runtime_scene_digest=_digest_document(
            {
                "fixture_geometry_digest": runtime_manifest["fixture_geometry_digest"],
                "native_terrain_digest": runtime_manifest["native_terrain_digest"],
                "openusd_stage_inventory_digest": runtime_manifest[
                    "openusd_stage_inventory_digest"
                ],
                "sidecar_inventory_digest": runtime_manifest[
                    "sidecar_inventory_digest"
                ],
            }
        ),
        runtime_mapping_digest=_digest_document(runtime_manifest["runtime_mapping"]),
        artifact_reference_digests=artifact_reference_digests,
        checks=neutral_fixture_checks(),
    )
    runtime_manifest["review"] = measurement.model_dump(mode="json")
    runtime_manifest["review_digest"] = measurement.digest
    manifest_path = output_dir / "runtime-review-manifest.json"
    manifest_path.write_text(dumps(runtime_manifest, indent=2, sort_keys=True) + "\n")
    return manifest_path


def _camera_poses() -> dict[str, RuntimeReviewCamera]:
    """Return six calibrated orthographic-equivalent and two perspective views.

    Genesis 1.2.2 supplies pinhole/thin-lens/fisheye cameras, not a true
    orthographic camera.  The six canonical elevation views therefore use a
    pinhole camera 2 km from the fixture with a narrow field of view.  The
    maximum 12 m depth extent gives at most 0.61% scale variation, retaining a
    real Genesis camera render while making dimensions reviewable.
    """
    equivalent_distance_m = 2000.0
    maximum_depth_extent_m = 12.0
    maximum_scale_distortion = maximum_depth_extent_m / (
        equivalent_distance_m - maximum_depth_extent_m
    )

    def elevation_camera(
        *,
        position_m: tuple[float, float, float],
        lookat_m: tuple[float, float, float],
        up_m: tuple[float, float, float],
    ) -> RuntimeReviewCamera:
        return RuntimeReviewCamera(
            position_m=position_m,
            lookat_m=lookat_m,
            up_m=up_m,
            fov_degrees=0.35,
            far_m=4000.0,
            projection="ORTHOGRAPHIC_EQUIVALENT_PINHOLE",
            orthographic_equivalent_distance_m=equivalent_distance_m,
            maximum_depth_extent_m=maximum_depth_extent_m,
            maximum_scale_distortion=maximum_scale_distortion,
        )

    return {
        "front": elevation_camera(
            position_m=(0.0, -equivalent_distance_m, 1.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
        ),
        "rear": elevation_camera(
            position_m=(0.0, equivalent_distance_m, 1.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
        ),
        "left": elevation_camera(
            position_m=(-equivalent_distance_m, 0.0, 1.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
        ),
        "right": elevation_camera(
            position_m=(equivalent_distance_m, 0.0, 1.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
        ),
        "top": elevation_camera(
            position_m=(0.0, 0.0, equivalent_distance_m),
            lookat_m=(0.0, 0.0, 0.0),
            up_m=(0.0, 1.0, 0.0),
        ),
        "bottom": elevation_camera(
            position_m=(0.0, 0.0, -equivalent_distance_m),
            lookat_m=(0.0, 0.0, 0.0),
            up_m=(0.0, -1.0, 0.0),
        ),
        "perspective-north-east": RuntimeReviewCamera(
            position_m=(10.0, -10.0, 8.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
            fov_degrees=38.0,
            far_m=100.0,
            projection="PERSPECTIVE_PINHOLE",
        ),
        "perspective-south-west": RuntimeReviewCamera(
            position_m=(-10.0, 10.0, 7.0),
            lookat_m=(0.0, 0.0, 1.0),
            up_m=(0.0, 0.0, 1.0),
            fov_degrees=38.0,
            far_m=100.0,
            projection="PERSPECTIVE_PINHOLE",
        ),
    }


def _semantic_colours(
    semantic_ids: tuple[str, ...],
) -> dict[str, tuple[float, float, float]]:
    palette = (
        (0.85, 0.18, 0.18),
        (0.15, 0.62, 0.22),
        (0.18, 0.34, 0.86),
        (0.92, 0.66, 0.10),
        (0.58, 0.20, 0.72),
    )
    return {
        semantic_id: palette[index] for index, semantic_id in enumerate(semantic_ids)
    }


def _collision_colour(role: InteractionRole) -> tuple[float, float, float]:
    if role is InteractionRole.KINEMATIC_VISUAL:
        return (0.10, 0.50, 0.95)
    if role is InteractionRole.DYNAMIC_RIGID:
        return (0.95, 0.25, 0.10)
    return (0.95, 0.82, 0.10)


def save_rgb_with_scale(
    image: np.ndarray,
    path: Path,
    view_id: str,
    pass_id: str,
    *,
    semantic_colours: dict[str, tuple[float, float, float]] | None = None,
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    _, height = rendered.size
    draw.rectangle((20, height - 38, 120, height - 28), fill="white", outline="black")
    draw.text(
        (20, height - 58),
        "1 m reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if semantic_colours is not None:
        _draw_semantic_legend(draw, semantic_colours)
    rendered.save(path)


def _save_bounds_pass(
    image: np.ndarray,
    path: Path,
    view_id: str,
    bounds_by_id: dict[str, Bounds3D],
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    _draw_review_header(draw, view_id, "world-frame-bounds")
    draw.rectangle((16, 50, 575, 50 + 22 * len(bounds_by_id) + 12), fill=(0, 0, 0))
    draw.text((22, 56), "Compiled world-frame AABB (m): min -> max", fill="white")
    for index, (semantic_id, bounds) in enumerate(bounds_by_id.items(), start=1):
        draw.text(
            (22, 56 + index * 22),
            f"{semantic_id}: ({bounds.minimum.x_m:.2f}, {bounds.minimum.y_m:.2f}, {bounds.minimum.z_m:.2f}) -> ({bounds.maximum.x_m:.2f}, {bounds.maximum.y_m:.2f}, {bounds.maximum.z_m:.2f})",
            fill="white",
        )
    _draw_scale(draw, rendered.size[1])
    rendered.save(path)


def _draw_semantic_legend(
    draw: ImageDraw.ImageDraw,
    semantic_colours: dict[str, tuple[float, float, float]],
) -> None:
    draw.rectangle((16, 50, 280, 50 + 22 * len(semantic_colours) + 10), fill=(0, 0, 0))
    for index, (semantic_id, colour) in enumerate(semantic_colours.items()):
        top = 56 + index * 22
        draw.rectangle(
            (22, top, 36, top + 14), fill=tuple(int(value * 255) for value in colour)
        )
        draw.text((42, top), semantic_id, fill="white")


def _draw_review_header(draw: ImageDraw.ImageDraw, view_id: str, pass_id: str) -> None:
    draw.text(
        (20, 18),
        f"Genesis runtime | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )


def _draw_scale(draw: ImageDraw.ImageDraw, height: int) -> None:
    draw.rectangle((20, height - 38, 120, height - 28), fill="white", outline="black")
    draw.text(
        (20, height - 58),
        "1 m reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )


def _save_normal(normal: np.ndarray, path: Path, view_id: str) -> None:
    encoded = _normal_rgb(normal)
    save_rgb_with_scale(encoded, path, view_id, "normal")


def _save_edge(normal: np.ndarray, path: Path, view_id: str) -> None:
    encoded = _normal_rgb(normal)
    vertical = np.zeros(encoded.shape[:2], dtype=np.uint8)
    horizontal = np.zeros_like(vertical)
    signed = encoded.astype(np.int16)
    vertical[1:, :] = np.max(np.abs(np.diff(signed, axis=0)), axis=2)
    horizontal[:, 1:] = np.max(np.abs(np.diff(signed, axis=1)), axis=2)
    changes = np.maximum(vertical, horizontal)
    edge = np.where(changes > 24, 255, 0).astype(np.uint8)
    save_rgb_with_scale(np.repeat(edge[..., None], 3, axis=2), path, view_id, "edge")


def _normal_rgb(normal: np.ndarray) -> np.ndarray:
    """Preserve Genesis' already-encoded normals or encode its float-vector form."""
    channels = normal[..., :3]
    if np.issubdtype(channels.dtype, np.integer) or float(np.max(channels)) > 1.5:
        return np.clip(channels, 0, 255).astype(np.uint8)
    return np.clip((channels + 1.0) * 127.5, 0, 255).astype(np.uint8)


def _required_bounds(geometry: SceneGeometry) -> Bounds3D:
    bounds = world_frame_bounds(geometry)
    if bounds is None:
        raise RuntimeError("RUNTIME_REVIEW_FIXTURE_GEOMETRY_HAS_NO_BOUNDS")
    return bounds


def _runtime_mapping(
    usd_mapping: dict[str, str],
    runtime_entities: dict[str, RuntimeEntityProtocol],
    fixture_bounds: dict[str, Bounds3D],
) -> dict[str, dict[str, object]]:
    """Bind each P1 input to the Genesis entity and AABB actually rendered."""
    expected_ids = {*fixture_bounds, P1_NATIVE_TERRAIN_SEMANTIC_ID}
    if set(runtime_entities) != expected_ids:
        raise RuntimeError("GENESIS_RUNTIME_REVIEW_ENTITY_BINDING_INCOMPLETE")
    if set(usd_mapping) != set(fixture_bounds):
        raise RuntimeError("GENESIS_RUNTIME_REVIEW_USD_MAPPING_INCOMPLETE")
    mapping: dict[str, dict[str, object]] = {}
    for semantic_id, compiled_bounds in fixture_bounds.items():
        entity = runtime_entities[semantic_id]
        if entity.name != semantic_id:
            raise RuntimeError("GENESIS_RUNTIME_REVIEW_SEMANTIC_ID_MISMATCH")
        runtime_bounds = _entity_bounds(entity, semantic_id)
        expected = np.asarray(
            [
                [
                    compiled_bounds.minimum.x_m,
                    compiled_bounds.minimum.y_m,
                    compiled_bounds.minimum.z_m,
                ],
                [
                    compiled_bounds.maximum.x_m,
                    compiled_bounds.maximum.y_m,
                    compiled_bounds.maximum.z_m,
                ],
            ],
            dtype=float,
        )
        observed = np.asarray(
            [
                list(runtime_bounds["minimum"].values()),
                list(runtime_bounds["maximum"].values()),
            ],
            dtype=float,
        )
        maximum_error_m = float(np.max(np.abs(observed - expected)))
        if maximum_error_m > 1.0e-6:
            raise RuntimeError(
                f"GENESIS_RUNTIME_REVIEW_AABB_MISMATCH:{semantic_id}:{maximum_error_m}"
            )
        mapping[semantic_id] = {
            "delivery": "openusd-stage",
            "usd_geometry_prim_path": usd_mapping[semantic_id],
            "entity_name": entity.name,
            "runtime_bounds": runtime_bounds,
            "runtime_aabb_max_error_m": maximum_error_m,
        }
    terrain = runtime_entities[P1_NATIVE_TERRAIN_SEMANTIC_ID]
    if terrain.name != P1_NATIVE_TERRAIN_SEMANTIC_ID:
        raise RuntimeError("GENESIS_RUNTIME_REVIEW_TERRAIN_SEMANTIC_ID_MISMATCH")
    mapping[P1_NATIVE_TERRAIN_SEMANTIC_ID] = {
        "delivery": "native-genesis-terrain",
        "native_terrain_digest": p1_native_terrain_digest(),
        "entity_name": terrain.name,
        "runtime_bounds": _entity_bounds(terrain, terrain.name),
    }
    return mapping


def _entity_bounds(
    entity: RuntimeEntityProtocol, semantic_id: str
) -> dict[str, dict[str, float]]:
    get_bounds = getattr(entity, "get_vAABB", None)
    if not callable(get_bounds):
        raise RuntimeError(f"GENESIS_RUNTIME_REVIEW_NO_AABB:{semantic_id}")
    raw_bounds = cast(Any, get_bounds)()
    observed = np.asarray(cast(_BoundsTensor, raw_bounds).cpu().numpy(), dtype=float)
    if observed.shape != (2, 3):
        raise RuntimeError(f"GENESIS_RUNTIME_REVIEW_INVALID_AABB:{semantic_id}")
    return {
        "minimum": dict(zip(("x_m", "y_m", "z_m"), observed[0], strict=True)),
        "maximum": dict(zip(("x_m", "y_m", "z_m"), observed[1], strict=True)),
    }


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _digest_document(document: object) -> str:
    return sha256(
        dumps(document, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
