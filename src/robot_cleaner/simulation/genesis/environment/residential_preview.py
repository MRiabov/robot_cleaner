"""Fast visual-only review of the exact admitted M9 residential scene artifacts."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.simulation.genesis.environment.review.terrain_material import (
    o1_terrain_material_texture,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.robot.reset import (
    InitialPoseRobot,
    apply_robot_initial_pose,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    get_genesis_module,
    release_genesis_review_runtime,
    robot_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    RobotSpawnCandidate,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    UsdSidecar,
    canonical_json_sha256,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    canonical_data_model_digest,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.terrain_membership import (
    terrain_region_ids,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

M9_RESIDENTIAL_PREVIEW_REVISION = "m9-residential-admitted-preview-v6"
M9_RESIDENTIAL_CAMERA_REVISION = "m9-residential-canonical-cameras-v4"
M9_RESIDENTIAL_PREVIEW_VIEWS = (
    "job-site-overview",
    "street-approach",
    "front-elevation",
    "resolved-spawn",
    "backyard",
)


class _Camera(Protocol):
    def render(self, **kwargs: object) -> tuple[object, object, object, object]: ...


class _Scene(Protocol):
    def add_entity(self, morph: object, **kwargs: object) -> object: ...

    def add_camera(self, **kwargs: object) -> _Camera: ...

    def step(self) -> None: ...

    def destroy(self) -> None: ...


def render_registered_residential_preview(
    registration_path: Path,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render exact admitted geometry as a kinematic visual-review pass."""
    if resolution[0] < 320 or resolution[1] < 240:
        raise ValueError("M9_PREVIEW_RESOLUTION_TOO_SMALL")
    started = perf_counter()
    source = load_residential_registration_manifest(registration_path)
    artifacts = source.registration.artifacts
    specification = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    candidate = _default_candidate(
        specification, source.registration.default_spawn_candidate_id
    )
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    materials = {item.semantic_id: item.material for item in specification.objects}
    colours = {
        entry.semantic_id: _material_colour(materials[entry.semantic_id])
        for entry in sidecar.entries
    }
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    output_dir.mkdir(parents=True, exist_ok=True)
    release_genesis_review_runtime()
    gs = get_genesis_module(specification.seed)
    scene, mapping = build_usd_fixture_scene(
        Path(artifacts.openusd_stage.location),
        sidecar,
        seed=specification.seed,
        build=False,
        material_colours=colours,
        terrain_height_field=np.asarray(
            specification.terrain.height_samples, dtype=np.int16
        ),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_colour=(0.20, 0.42, 0.16),
        terrain_diffuse_texture=o1_terrain_material_texture(specification),
        native_terrain_semantic_id=specification.terrain.semantic_id,
        runtime_entities=runtime_entities,
        terrain_bound_semantic_ids=terrain_region_ids(
            specification.objects
        ).intersection(entry.semantic_id for entry in sidecar.entries),
        visual_only=True,
    )
    typed = cast(_Scene, scene)
    robot = _add_robot(gs, typed, candidate)
    poses = _camera_poses(specification, candidate)
    cameras = {
        view_id: typed.add_camera(
            res=resolution,
            pos=pose[0],
            lookat=pose[1],
            up=pose[2],
            fov=_camera_fov(view_id),
            GUI=False,
            far=160.0,
        )
        for view_id, pose in poses.items()
    }
    digests: dict[str, str] = {}
    build_started = perf_counter()
    try:
        build_genesis_scene(typed)
        build_duration_s = perf_counter() - build_started
        _require_kinematic((robot, *runtime_entities.values()))
        apply_robot_initial_pose(cast(InitialPoseRobot, robot), candidate.initial_pose)
        typed.step()
        render_started = perf_counter()
        paths: list[Path] = []
        for view_id, camera in cameras.items():
            rgb, _, _, _ = camera.render(rgb=True, force_render=True)
            if rgb is None:
                raise RuntimeError(f"M9_PREVIEW_RGB_MISSING:{view_id}")
            path = output_dir / f"{view_id}.png"
            _save_labeled(np.asarray(rgb), path, view_id)
            paths.append(path)
            digests[path.name] = sha256(path.read_bytes()).hexdigest()
        render_duration_s = perf_counter() - render_started
        contact_sheet = output_dir / "contact-sheet.png"
        _write_contact_sheet(tuple(paths), contact_sheet)
        digests[contact_sheet.name] = sha256(contact_sheet.read_bytes()).hexdigest()
    finally:
        typed.destroy()
        release_genesis_review_runtime()
    manifest = {
        "preview_revision": M9_RESIDENTIAL_PREVIEW_REVISION,
        "preview_mode": "FAST_VISUAL_ONLY",
        "camera_revision": M9_RESIDENTIAL_CAMERA_REVISION,
        "registration_sha256": sha256(registration_path.read_bytes()).hexdigest(),
        "scene_artifacts_digest": artifacts.digest,
        "scene_specification_digest": canonical_data_model_digest(specification),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "preview_mapping_digest": canonical_json_sha256(mapping),
        "spawn_candidate_id": candidate.candidate_id,
        "spawn_initial_pose_digest": canonical_data_model_digest(
            candidate.initial_pose
        ),
        "views": list(poses),
        "resolution_px": list(resolution),
        "camera_poses": poses,
        "artifact_reference_digests": digests,
        "scene_build": {
            "entity_type": "KinematicEntity",
            "scene_semantic_binding_count": len(mapping),
            "unique_scene_entity_count": len(
                {id(entity) for entity in runtime_entities.values()}
            ),
            "robot_entity_count": 1,
            "rigid_entity_count": 0,
            "collision_enabled": False,
        },
        "timings_s": {
            "build": build_duration_s,
            "render_all_views": render_duration_s,
            "total": perf_counter() - started,
        },
        "claim_limits": (
            "Visual geometry, transforms, scale, materials, visibility, composition, "
            "spawn placement, and camera framing only. Collision, contact, support, "
            "reset stability, dynamics, navigation, sensor observations, and policy "
            "behavior are NOT_EVALUATED."
        ),
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "preview-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _default_candidate(
    specification: ResidentialSceneSpec, candidate_id: str
) -> RobotSpawnCandidate:
    candidates = {
        candidate.candidate_id: candidate
        for candidate in specification.access_plan.spawn_candidates
    }
    candidate = candidates.get(candidate_id)
    if candidate is None or not candidate.qualified:
        raise ValueError("M9_PREVIEW_DEFAULT_SPAWN_NOT_QUALIFIED")
    return candidate


def _add_robot(gs: Any, scene: _Scene, candidate: RobotSpawnCandidate) -> object:
    run_state = candidate.initial_pose
    xyzw = run_state.quaternion_xyzw
    return scene.add_entity(
        gs.morphs.URDF(
            file=str(robot_description_path()),
            pos=(
                run_state.position_job_site_m.x_m,
                run_state.position_job_site_m.y_m,
                run_state.position_job_site_m.z_m,
            ),
            quat=(xyzw[3], xyzw[0], xyzw[1], xyzw[2]),
            fixed=True,
            merge_fixed_links=False,
            collision=False,
        ),
        material=gs.materials.Kinematic(),
        name="p0_robot",
    )


def _require_kinematic(entities: tuple[object, ...]) -> None:
    kinds = {type(entity).__name__ for entity in entities}
    if kinds != {"KinematicEntity"}:
        raise RuntimeError(f"M9_PREVIEW_NON_KINEMATIC_ENTITY:{sorted(kinds)}")


def _camera_poses(
    specification: ResidentialSceneSpec,
    candidate: RobotSpawnCandidate,
) -> dict[
    str,
    tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ],
]:
    objects = {item.semantic_id: item for item in specification.objects}
    house = objects["house.main"].geometry.world_frame_bounds
    rear = objects["garden.rear-ground"].geometry.world_frame_bounds
    house_center = (
        (house.minimum.x_m + house.maximum.x_m) / 2.0,
        (house.minimum.y_m + house.maximum.y_m) / 2.0,
        (house.minimum.z_m + house.maximum.z_m) / 2.0,
    )
    spawn = candidate.initial_pose.position_job_site_m
    spawn_target = (spawn.x_m, spawn.y_m, spawn.z_m + 0.7)
    rear_target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        rear.minimum.z_m + 1.2,
    )
    return {
        "job-site-overview": (
            (house_center[0] + 15.0, house_center[1] - 18.0, 15.0),
            (house_center[0], house_center[1], 2.0),
            (0.0, 0.0, 1.0),
        ),
        "street-approach": (
            (spawn.x_m, house.minimum.y_m - 18.0, 5.2),
            (
                (spawn.x_m + house_center[0]) / 2.0,
                (spawn.y_m + house.minimum.y_m) / 2.0,
                2.5,
            ),
            (0.0, 0.0, 1.0),
        ),
        "front-elevation": (
            (house_center[0], house.minimum.y_m - 16.5, 6.5),
            (house_center[0], house.minimum.y_m, 3.2),
            (0.0, 0.0, 1.0),
        ),
        "resolved-spawn": (
            # Stay on the frontage side of the sampled pose and look over the
            # job-site edge at an oblique angle. A fixed houseward offset can enter
            # façade geometry when a valid spawn lies deeper in the garden.
            (spawn.x_m + 2.8, spawn.y_m - 1.5, spawn.z_m + 3.0),
            spawn_target,
            (0.0, 0.0, 1.0),
        ),
        "backyard": (
            (rear_target[0] + 11.0, rear_target[1] + 11.0, 8.0),
            rear_target,
            (0.0, 0.0, 1.0),
        ),
    }


def _camera_fov(view_id: str) -> float:
    if view_id == "resolved-spawn":
        return 44.0
    if view_id in {"front-elevation", "street-approach"}:
        return 48.0
    return 48.0


def _material_colour(material: object) -> tuple[float, float, float]:
    text = str(material)
    palette = {
        "BRICK": (0.58, 0.27, 0.16),
        "RENDER": (0.78, 0.68, 0.53),
        "SLATE": (0.16, 0.19, 0.23),
        "GLASS": (0.25, 0.62, 0.78),
        "CONCRETE": (0.45, 0.45, 0.43),
        "PAVING": (0.66, 0.62, 0.54),
        "TARMAC": (0.14, 0.15, 0.16),
        "GRASS": (0.20, 0.48, 0.18),
        "SOIL": (0.30, 0.16, 0.08),
        "TIMBER": (0.46, 0.30, 0.16),
        "METAL": (0.24, 0.27, 0.30),
        "UPVC": (0.88, 0.88, 0.84),
    }
    return next(
        (colour for key, colour in palette.items() if key in text), (0.58, 0.50, 0.42)
    )


def _save_labeled(pixels: np.ndarray, path: Path, view_id: str) -> None:
    image = Image.fromarray(pixels.astype(np.uint8, copy=False))
    draw = ImageDraw.Draw(image)
    label = f"M9 exact admitted visual preview | {view_id} | NOT PHYSICS EVIDENCE"
    draw.rectangle((0, 0, min(image.width, 570), 24), fill=(245, 245, 245))
    draw.text((8, 6), label, fill=(20, 20, 20))
    image.save(path)


def _write_contact_sheet(paths: tuple[Path, ...], output_path: Path) -> None:
    images = tuple(Image.open(path).convert("RGB") for path in paths)
    try:
        width = max(image.width for image in images)
        height = max(image.height for image in images)
        columns = 2
        rows = (len(images) + columns - 1) // columns
        sheet = Image.new("RGB", (width * columns, height * rows), "white")
        for index, image in enumerate(images):
            sheet.paste(image, ((index % columns) * width, (index // columns) * height))
        sheet.save(output_path)
    finally:
        for image in images:
            image.close()
