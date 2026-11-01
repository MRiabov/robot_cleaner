"""Repeatable workloads for the shared offline renderer."""

from __future__ import annotations

from enum import StrEnum
from json import loads
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    M8_FINAL_VIEW_IDS,
    CameraPose,
    m8_final_camera_fov,
    m8_final_camera_poses,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    Matrix4,
    OfflineRenderRequest,
    PreparedRenderScene,
    RenderCamera,
    RenderFrameSnapshot,
    RenderPass,
    RenderSampleRequest,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)

OFFLINE_RENDER_BENCHMARK_REVISION = "offline-render-benchmark-v1"
BENCHMARK_CAMERA_IDS = tuple(
    view_id
    for view_id in M8_FINAL_VIEW_IDS
    if view_id != "cleaning-head-front-elevation"
)


class BenchmarkPreset(StrEnum):
    """Progressive workloads; the full shape is supported but not a PR gate."""

    SMOKE = "smoke"
    REPRESENTATIVE = "representative"
    FULL = "full"


class BenchmarkScene(BaseModel):
    """One exact repeatable scene identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: int = Field(ge=0)
    profile_id: str = Field(min_length=1)
    frontage_grade_deg: float

    @property
    def scene_id(self) -> str:
        """Return the stable filesystem/report identity."""
        return f"{self.seed}-{self.profile_id}-grade-{self.frontage_grade_deg:g}"


def select_benchmark_scenes(
    preset: BenchmarkPreset,
    synthesis_plan_path: Path,
) -> tuple[BenchmarkScene, ...]:
    """Select fixed contrasting scenes without relying on a homogeneous prefix."""
    canonical = BenchmarkScene(
        seed=811,
        profile_id="dublin-street-close",
        frontage_grade_deg=3.0,
    )
    if preset is BenchmarkPreset.SMOKE:
        return (canonical,)
    plan = loads(synthesis_plan_path.read_text(encoding="utf-8"))
    entries = plan.get("entries") or plan.get("scenes")
    if not isinstance(entries, list):
        raise ValueError("RENDER_BENCHMARK_SYNTHESIS_PLAN_INVALID")
    first_by_profile: dict[str, dict[str, object]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("profile_id"), str):
            raise ValueError("RENDER_BENCHMARK_SYNTHESIS_ENTRY_INVALID")
        first_by_profile.setdefault(entry["profile_id"], entry)
    profiles = (
        "dublin-raised-basement-terrace",
        "dublin-zero-setback-bay",
        "dublin-occupied-shallow-drive",
        "dublin-high-wall-narrow-gate",
        "dublin-dense-hedge",
        "dublin-mixed-lawn-drive-row",
        "tralee-mature-tree-gravel",
        "tralee-adjacent-occupied-drives",
        "tralee-wide-gated-semi",
        "tralee-car-occluded-hardstanding",
        "tralee-multi-glazed-bungalow",
        "tralee-hedge-pedestrian-gate",
        "rear-reverse-only",
        "rear-split-level",
        "rear-conservatory",
        "rear-family-clutter",
        "rear-utility-outbuilding",
        "rear-tree-soft-ground",
        "rear-shared-lane",
    )
    selected = tuple(
        _scene_from_plan(first_by_profile, profile_id) for profile_id in profiles
    )
    if preset is BenchmarkPreset.REPRESENTATIVE:
        return (canonical, selected[0], selected[6])
    result = (canonical, *selected)
    if len(result) != 20:
        raise RuntimeError("RENDER_BENCHMARK_FULL_SCENE_COUNT_INVALID")
    return result


def build_still_request(
    prepared: PreparedRenderScene,
    specification: ResidentialSceneSpec,
    *,
    output_dir: Path,
    resolution_px: tuple[int, int],
    samples_per_pixel: int,
    variants_per_group: int,
) -> OfflineRenderRequest:
    """Build the ten-group, one-or-five-variant static workload."""
    cameras = benchmark_camera_variants(
        m8_final_camera_poses(specification),
        resolution_px=resolution_px,
        variants_per_group=variants_per_group,
    )
    frame = RenderFrameSnapshot(frame_id="static", frame_index=0, time_s=0.0)
    return OfflineRenderRequest(
        request_id=f"{specification.seed}-{specification.profile_id}-stills",
        prepared_scene_id=prepared.prepared_scene_id,
        package_digest=prepared.package_digest,
        cameras=cameras,
        frames=(frame,),
        samples=tuple(
            RenderSampleRequest(
                sample_id=camera.camera_id,
                camera_id=camera.camera_id,
                frame_id=frame.frame_id,
            )
            for camera in cameras
        ),
        passes=tuple(RenderPass),
        samples_per_pixel=samples_per_pixel,
        output_dir=output_dir,
    )


def build_video_request(
    prepared: PreparedRenderScene,
    specification: ResidentialSceneSpec,
    *,
    available_semantic_ids: tuple[str, ...],
    output_dir: Path,
    resolution_px: tuple[int, int],
    samples_per_pixel: int,
    frame_count: int,
    fps: int = 30,
) -> OfflineRenderRequest:
    """Build one camera-flythrough and transform-only scene-object-motion sequence."""
    if frame_count < 1 or fps < 1:
        raise ValueError("RENDER_BENCHMARK_VIDEO_SHAPE_INVALID")
    poses = m8_final_camera_poses(specification)
    route = tuple(poses[view_id] for view_id in BENCHMARK_CAMERA_IDS)
    cameras = tuple(
        _video_camera(
            route,
            frame_index=index,
            frame_count=frame_count,
            resolution_px=resolution_px,
        )
        for index in range(frame_count)
    )
    animated = _animated_objects(specification, set(available_semantic_ids))
    frames = tuple(
        _video_frame(
            animated,
            frame_index=index,
            frame_count=frame_count,
            fps=fps,
        )
        for index in range(frame_count)
    )
    return OfflineRenderRequest(
        request_id=f"{specification.seed}-{specification.profile_id}-video",
        prepared_scene_id=prepared.prepared_scene_id,
        package_digest=prepared.package_digest,
        cameras=cameras,
        frames=frames,
        samples=tuple(
            RenderSampleRequest(
                sample_id=f"video-{index:04d}",
                camera_id=cameras[index].camera_id,
                frame_id=frames[index].frame_id,
            )
            for index in range(frame_count)
        ),
        passes=(RenderPass.RGB,),
        samples_per_pixel=samples_per_pixel,
        output_dir=output_dir,
    )


def benchmark_camera_variants(
    poses: dict[str, CameraPose],
    *,
    resolution_px: tuple[int, int],
    variants_per_group: int,
) -> tuple[RenderCamera, ...]:
    """Expand ten canonical cameras into repeatable low-cost variants."""
    if variants_per_group not in {1, 5}:
        raise ValueError("RENDER_BENCHMARK_CAMERA_VARIANT_COUNT_UNSUPPORTED")
    missing = set(BENCHMARK_CAMERA_IDS) - set(poses)
    if missing:
        raise ValueError(
            "RENDER_BENCHMARK_CAMERA_GROUP_MISSING:" + ",".join(sorted(missing))
        )
    offsets = (
        ("canonical", 0.0, 0.0),
        ("yaw-minus-5", -5.0, 0.0),
        ("yaw-plus-5", 5.0, 0.0),
        ("lateral-minus-0.25m", 0.0, -0.25),
        ("lateral-plus-0.25m", 0.0, 0.25),
    )[:variants_per_group]
    result: list[RenderCamera] = []
    for view_id in BENCHMARK_CAMERA_IDS:
        position, look_at, up = poses[view_id]
        for variant_id, yaw_deg, lateral_m in offsets:
            varied_position, varied_look = _vary_pose(
                position,
                look_at,
                up,
                yaw_deg=yaw_deg,
                lateral_m=lateral_m,
            )
            result.append(
                RenderCamera.look_at(
                    camera_id=f"{view_id}--{variant_id}",
                    position_m=varied_position,
                    look_at_m=varied_look,
                    up=up,
                    resolution_px=resolution_px,
                    vertical_fov_deg=m8_final_camera_fov(view_id),
                )
            )
    return tuple(result)


def _scene_from_plan(
    first_by_profile: dict[str, dict[str, object]], profile_id: str
) -> BenchmarkScene:
    try:
        entry = first_by_profile[profile_id]
    except KeyError as error:
        raise ValueError(f"RENDER_BENCHMARK_PROFILE_MISSING:{profile_id}") from error
    seed = entry.get("seed")
    if not isinstance(seed, int):
        raise ValueError("RENDER_BENCHMARK_SYNTHESIS_SEED_INVALID")
    grade = entry.get("frontage_grade_deg", 3.0)
    if not isinstance(grade, int | float):
        raise ValueError("RENDER_BENCHMARK_SYNTHESIS_GRADE_INVALID")
    return BenchmarkScene(
        seed=seed,
        profile_id=profile_id,
        frontage_grade_deg=3.0 if float(grade) == 0.0 else float(grade),
    )


def _vary_pose(
    position: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up: tuple[float, float, float],
    *,
    yaw_deg: float,
    lateral_m: float,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    forward = _unit_vector(
        (
            look_at[0] - position[0],
            look_at[1] - position[1],
            look_at[2] - position[2],
        )
    )
    right = _unit_vector(_cross(forward, up))
    shifted_position = (
        position[0] + right[0] * lateral_m,
        position[1] + right[1] * lateral_m,
        position[2] + right[2] * lateral_m,
    )
    shifted_look = (
        look_at[0] + right[0] * lateral_m,
        look_at[1] + right[1] * lateral_m,
        look_at[2] + right[2] * lateral_m,
    )
    if yaw_deg == 0.0:
        return shifted_position, shifted_look
    distance = sqrt(sum((b - a) ** 2 for a, b in zip(position, look_at, strict=True)))
    angle = radians(yaw_deg)
    yawed = (
        forward[0] * cos(angle) + right[0] * sin(angle),
        forward[1] * cos(angle) + right[1] * sin(angle),
        forward[2] * cos(angle) + right[2] * sin(angle),
    )
    return (
        shifted_position,
        (
            shifted_position[0] + yawed[0] * distance,
            shifted_position[1] + yawed[1] * distance,
            shifted_position[2] + yawed[2] * distance,
        ),
    )


def _video_camera(
    route: tuple[CameraPose, ...],
    *,
    frame_index: int,
    frame_count: int,
    resolution_px: tuple[int, int],
) -> RenderCamera:
    phase = 0.0 if frame_count == 1 else frame_index / (frame_count - 1)
    scaled = phase * (len(route) - 1)
    left = min(len(route) - 1, int(scaled))
    right = min(len(route) - 1, left + 1)
    local = scaled - left
    position = _lerp(route[left][0], route[right][0], local)
    look_at = _lerp(route[left][1], route[right][1], local)
    up = _unit_vector(_lerp(route[left][2], route[right][2], local))
    left_id = BENCHMARK_CAMERA_IDS[left]
    right_id = BENCHMARK_CAMERA_IDS[right]
    fov = (
        m8_final_camera_fov(left_id) * (1.0 - local)
        + m8_final_camera_fov(right_id) * local
    )
    return RenderCamera.look_at(
        camera_id=f"flythrough-{frame_index:04d}",
        position_m=position,
        look_at_m=look_at,
        up=up,
        resolution_px=resolution_px,
        vertical_fov_deg=fov,
    )


def _animated_objects(
    specification: ResidentialSceneSpec,
    available: set[str],
) -> tuple[tuple[str, SceneObject, str], ...]:
    candidates = (
        _first_scene_object(specification, SceneObjectType.GATE, "gate"),
        _first_scene_object(specification, SceneObjectType.PANE, "window"),
        _first_scene_object(specification, SceneObjectType.CLUTTER, "clutter"),
        _first_scene_object(specification, SceneObjectType.HEDGE, "foliage"),
    )
    result = tuple(
        (semantic_id, item, type)
        for item, type in candidates
        if item is not None
        for semantic_id in (_available_semantic_id(item.semantic_id, available),)
        if semantic_id is not None
    )
    actual_kinds = {type for _, _, type in result}
    expected_kinds = {"gate", "window", "clutter", "foliage"}
    if actual_kinds != expected_kinds:
        raise ValueError(
            "RENDER_BENCHMARK_ANIMATION_TARGET_MISSING:"
            + ",".join(sorted(expected_kinds - actual_kinds))
        )
    return result


def _available_semantic_id(source_id: str, available: set[str]) -> str | None:
    for candidate in (source_id, f"asset.{source_id}"):
        if candidate in available:
            return candidate
    return None


def _first_scene_object(
    specification: ResidentialSceneSpec,
    type: SceneObjectType,
    animation_type: str,
) -> tuple[SceneObject | None, str]:
    return next(
        (item for item in specification.objects if item.scene_object_type is type),
        None,
    ), animation_type


def _video_frame(
    animated: tuple[tuple[str, SceneObject, str], ...],
    *,
    frame_index: int,
    frame_count: int,
    fps: int,
) -> RenderFrameSnapshot:
    if frame_index == 0:
        transforms: dict[str, Matrix4] = {}
    else:
        phase = 0.0 if frame_count == 1 else frame_index / (frame_count - 1)
        amplitude = sin(pi * phase)
        transforms = {
            semantic_id: _animated_matrix(item, animation_type, phase, amplitude)
            for semantic_id, item, animation_type in animated
        }
    return RenderFrameSnapshot(
        frame_id=f"motion-{frame_index:04d}",
        frame_index=frame_index,
        time_s=frame_index / fps,
        semantic_transforms=transforms,
    )


def _animated_matrix(
    item: SceneObject,
    animation_type: str,
    phase: float,
    amplitude: float,
) -> Matrix4:
    transform = item.geometry.shared_geometry.transform
    x_m = transform.translation.x_m
    roll = transform.roll_deg
    pitch = transform.pitch_deg
    yaw = transform.yaw_deg
    if animation_type == "gate":
        yaw += 22.0 * amplitude
    elif animation_type == "window":
        roll += 12.0 * amplitude
    elif animation_type == "clutter":
        x_m += 0.18 * amplitude
    elif animation_type == "foliage":
        pitch += 2.5 * sin(phase * 2.0 * pi)
    return _euler_matrix(
        (x_m, transform.translation.y_m, transform.translation.z_m),
        (roll, pitch, yaw),
    )


def _euler_matrix(
    translation: tuple[float, float, float],
    euler_deg: tuple[float, float, float],
) -> Matrix4:
    roll, pitch, yaw = (radians(value) for value in euler_deg)
    cr, sr = cos(roll), sin(roll)
    cp, sp = cos(pitch), sin(pitch)
    cy, sy = cos(yaw), sin(yaw)
    return (
        cy * cp,
        cy * sp * sr - sy * cr,
        cy * sp * cr + sy * sr,
        translation[0],
        sy * cp,
        sy * sp * sr + cy * cr,
        sy * sp * cr - cy * sr,
        translation[1],
        -sp,
        cp * sr,
        cp * cr,
        translation[2],
        0.0,
        0.0,
        0.0,
        1.0,
    )


def _lerp(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
    fraction: float,
) -> tuple[float, float, float]:
    first_x, first_y, first_z = first
    second_x, second_y, second_z = second
    return (
        first_x * (1.0 - fraction) + second_x * fraction,
        first_y * (1.0 - fraction) + second_y * fraction,
        first_z * (1.0 - fraction) + second_z * fraction,
    )


def _cross(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _unit_vector(
    value: tuple[float, float, float],
) -> tuple[float, float, float]:
    magnitude = sqrt(sum(component * component for component in value))
    if magnitude <= 1e-12:
        raise ValueError("RENDER_BENCHMARK_DEGENERATE_POSE")
    x_m, y_m, z_m = (component / magnitude for component in value)
    return (x_m, y_m, z_m)
