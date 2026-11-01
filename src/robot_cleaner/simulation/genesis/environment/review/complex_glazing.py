"""Actual Genesis-camera review artifacts for O4 complex glazing geometry."""

from __future__ import annotations

from hashlib import sha256
from importlib.metadata import version
from json import dumps
from os import environ
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Vec3
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    O2_RUNTIME_VIEW_IDS,
    HouseReviewScene,
    house_camera_poses,
    house_collision_colour,
    house_edge_rgb,
    house_material_colour,
    house_normal_rgb,
    house_review_reference_position,
    house_semantic_colours,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.infrastructure.openusd.complex_glazing import (
    export_o4_complex_glazing_openusd_stage,
)
from robot_cleaner.simulation.scene.features.glazing.operable_window_models import (
    WindowOperatingStyle,
)
from robot_cleaner.simulation.scene.features.glazing.operable_windows import (
    operable_motion_frame_geometries,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

O4_RUNTIME_REVIEW_REVISION = "m8-o4-runtime-review-v6"
O4_MOTION_REVIEW_REVISION = "m8-o4-motion-review-v2"
CameraPose = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]
O4_RUNTIME_VIEW_IDS = (
    *O2_RUNTIME_VIEW_IDS,
    "gable-closeup",
    "bay-closeup",
    "conservatory-closeup",
    "cleaning-head-closeup",
    "arch-closeup",
    "circle-closeup",
    "ellipse-closeup",
    "trapezoid-closeup",
    "bow-bay-closeup",
    "oriel-closeup",
    "dormer-closeup",
    "clerestory-closeup",
    "decorative-grid-closeup",
)


def render_o4_complex_glazing(seed: int, profile_id: str, output_dir: Path) -> Path:
    """Render the O4 in-scene overview and complete diagnostic portfolio."""
    render_o4_complex_glazing_review(seed, profile_id, output_dir)
    return output_dir / "o4-complex-glazing.png"


def render_o4_operable_motion(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
    frame_count: int = 48,
    frames_per_second: int = 20,
) -> Path:
    """Capture three fixed-seed closed-to-open kinematic review clips."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O4_MOTION_REVIEW_RESOLUTION_TOO_SMALL")
    if frame_count < 3:
        raise ValueError("O4_MOTION_REVIEW_FRAME_COUNT_TOO_SMALL")
    if frames_per_second < 1:
        raise ValueError("O4_MOTION_REVIEW_FRAME_RATE_INVALID")
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    if not specification.operable_window_states:
        raise ValueError("O4_MOTION_REVIEW_REQUIRES_OPERABLE_WINDOWS")
    output_dir.mkdir(parents=True, exist_ok=True)
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o4_complex_glazing_openusd_stage(specification, openusd_stage_dir)
    final_geometries = operable_motion_frame_geometries(
        specification.objects, specification.operable_window_states, 1.0
    )
    moving_ids = frozenset(final_geometries)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    materials = {item.semantic_id: item.material for item in specification.objects}
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_dir / "o4-complex-glazing.usda",
        sidecar,
        build=False,
        material_colours={
            entry.semantic_id: _o4_material_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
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
        runtime_entities=runtime_entities,
        visual_only=True,
        custom_vertex_semantic_ids=moving_ids,
        review_reference_position=house_review_reference_position(specification),
    )
    typed = cast(HouseReviewScene, scene)
    poses = _operable_camera_poses(specification)
    camera_names = {
        "side-hung-closeup": "side-hung-motion",
        "top-hung-closeup": "top-hung-motion",
        "vertical-sash-closeup": "vertical-sash-motion",
    }
    camera_styles = {
        "side-hung-closeup": WindowOperatingStyle.SIDE_HUNG_CASEMENT,
        "top-hung-closeup": WindowOperatingStyle.TOP_HUNG_AWNING,
        "vertical-sash-closeup": WindowOperatingStyle.VERTICAL_SLIDING_SASH,
    }
    artifact_reference_digests: dict[str, str] = {}
    started_at = perf_counter()
    try:
        cameras = {
            view_id: typed.add_camera(
                res=resolution,
                pos=poses[view_id][0],
                lookat=poses[view_id][1],
                up=poses[view_id][2],
                fov=25.0,
                GUI=False,
                far=120.0,
            )
            for view_id in camera_names
        }
        build_genesis_scene(typed)
        typed.step()
        templates = {
            semantic_id: _normalised_vertex_template(
                runtime_entities[semantic_id], geometry
            )
            for semantic_id, geometry in final_geometries.items()
        }
        sample_indices = {0, frame_count // 2, frame_count - 1}
        samples: dict[str, list[tuple[int, np.ndarray]]] = {
            view_id: [] for view_id in camera_names
        }
        closed_geometries = operable_motion_frame_geometries(
            specification.objects, specification.operable_window_states, 0.0
        )
        states_by_style = {
            run_state.style: run_state
            for run_state in specification.operable_window_states
        }
        for view_id, camera in cameras.items():
            camera.start_recording()
            animated_opening = states_by_style[camera_styles[view_id]]
            for frame_index in range(frame_count):
                unit_progress = frame_index / (frame_count - 1)
                progress = unit_progress * unit_progress * (3.0 - 2.0 * unit_progress)
                active_geometries = operable_motion_frame_geometries(
                    specification.objects, (animated_opening,), progress
                )
                current = {**closed_geometries, **active_geometries}
                for semantic_id, geometry in current.items():
                    runtime_entities[semantic_id].set_vverts(
                        _world_frame_vertices(templates[semantic_id], geometry)
                    )
                typed.step()
                rgb, _, _, _ = camera.render(rgb=True, force_render=True)
                if rgb is None:
                    raise RuntimeError("O4_MOTION_REVIEW_NO_RGB")
                if frame_index in sample_indices:
                    samples[view_id].append((frame_index, np.asarray(rgb).copy()))
            video_path = output_dir / f"{camera_names[view_id]}.mp4"
            camera.stop_recording(
                save_to_filename=str(video_path), fps=frames_per_second
            )
            artifact_reference_digests[video_path.name] = _digest_file(video_path)
            strip_path = output_dir / f"{camera_names[view_id]}-frame-strip.png"
            _save_motion_frame_strip(
                samples[view_id], strip_path, frame_count, frames_per_second
            )
            artifact_reference_digests[strip_path.name] = _digest_file(strip_path)
    finally:
        typed.destroy()
    manifest = {
        "review_revision": O4_MOTION_REVIEW_REVISION,
        "preview_mode": "FAST_KINEMATIC_VISUAL",
        "claim_limits": (
            "Interpolated geometry and attached-hardware visibility only; custom "
            "visual vertices do not prove joints, forces, friction, collision, "
            "contact, dynamics, navigation or policy behavior."
        ),
        "seed": seed,
        "profile_id": profile_id,
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "scene_spec_digest": _scene_spec_digest(specification),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "runtime_mapping": mapping,
        "frame_count": frame_count,
        "frames_per_second": frames_per_second,
        "duration_s": frame_count / frames_per_second,
        "timeline": "CLOSED_TO_DECLARED_OPEN_POSE",
        "sequence_isolation": "ONE_ACTIVE_MECHANISM_OTHER_SECTIONS_CLOSED",
        "moving_semantic_ids": sorted(moving_ids),
        "operable_window_states": [
            run_state.model_dump(mode="json")
            for run_state in specification.operable_window_states
        ],
        "render_duration_s": perf_counter() - started_at,
        "artifact_reference_digests": artifact_reference_digests,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "o4-motion-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def render_o4_complex_glazing_review(
    seed: int,
    profile_id: str,
    output_dir: Path,
    *,
    resolution: tuple[int, int] = (960, 720),
) -> Path:
    """Render compiled O4 USD meshes in neutral and diagnostic Genesis passes."""
    if resolution[0] < 64 or resolution[1] < 64:
        raise ValueError("O4_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL")
    specification = ResidentialSceneGenerator().generate(seed, profile_id)
    openusd_stage_dir = output_dir / "openusd-stage"
    sidecar = export_o4_complex_glazing_openusd_stage(specification, openusd_stage_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = house_semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    materials = {item.semantic_id: item.material for item in specification.objects}
    passes = {
        "shaded": {
            entry.semantic_id: _o4_material_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: house_collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    artifact_reference_digests: dict[str, str] = {}
    runtime_mapping: dict[str, str] = {}
    gable = _optional_scene_object_bounds(
        specification, "house.window.gable.front.pane.triangle"
    )
    bay = _optional_prefix_bounds(specification, "house.bay.")
    conservatory = _optional_scene_object_bounds(
        specification, "house.conservatory.rear.pane.2"
    )
    by_id = {item.semantic_id: item for item in specification.objects}
    decorative_grid = (
        _optional_prefix_bounds(specification, "house.window.front.centre-west.")
        if any("between-glass-grid" in item.tags for item in specification.objects)
        else None
    )
    projected = {
        form: by_id[semantic_id].geometry.world_frame_bounds
        for form, semantic_id in {
            "bow-bay": "house.bow-bay.pane.front",
            "oriel": "house.corner-oriel.front.pane",
            "dormer": "house.dormer.pane",
            "clerestory": "house.clerestory.pane",
        }.items()
        if semantic_id in by_id
    }
    complex_forms = {
        form: by_id[f"house.window.complex.{form}.pane"].geometry.world_frame_bounds
        for form in ("arch", "circle", "ellipse", "trapezoid")
        if f"house.window.complex.{form}.pane" in by_id
    }
    poses = {
        **house_camera_poses(specification),
        **{
            f"{form}-closeup": (
                (
                    _bounds_center(bounds)[0],
                    bounds.minimum.y_m - 3.2,
                    _bounds_center(bounds)[2],
                ),
                _bounds_center(bounds),
                (0.0, 0.0, 1.0),
            )
            for form, bounds in complex_forms.items()
        },
        **{
            f"{form}-closeup": (
                (
                    _bounds_center(bounds)[0],
                    bounds.minimum.y_m - 3.6,
                    _bounds_center(bounds)[2],
                ),
                _bounds_center(bounds),
                (0.0, 0.0, 1.0),
            )
            for form, bounds in projected.items()
        },
    }
    if gable is not None:
        gable_center = _bounds_center(gable)
        poses["gable-closeup"] = (
            (gable_center[0], gable.minimum.y_m - 5.0, gable_center[2]),
            gable_center,
            (0.0, 0.0, 1.0),
        )
    if conservatory is not None:
        conservatory_center = _bounds_center(conservatory)
        poses["conservatory-closeup"] = (
            (
                conservatory_center[0],
                conservatory.maximum.y_m + 7.0,
                conservatory_center[2],
            ),
            conservatory_center,
            (0.0, 0.0, 1.0),
        )
    if decorative_grid is not None:
        decorative_grid_center = _bounds_center(decorative_grid)
        poses["decorative-grid-closeup"] = (
            (
                decorative_grid_center[0],
                decorative_grid.minimum.y_m - 3.2,
                decorative_grid_center[2],
            ),
            decorative_grid_center,
            (0.0, 0.0, 1.0),
        )
    if bay is not None:
        bay_center = _bounds_center(bay)
        bay_height_m = bay.maximum.z_m - bay.minimum.z_m
        # The close-up uses a 25-degree vertical field of view.  Keep the
        # complete one- or two-storey bay inside it with useful cap/base margin.
        bay_camera_distance_m = max(7.5, bay_height_m * 2.8)
        # The normal bay review is oblique so the diagnostic cleaning head
        # does not hide the physical strips.  The head-specific camera is a
        # separate interaction layer and is absent for elevations without bays.
        poses["bay-closeup"] = (
            (
                bay_center[0] - bay_camera_distance_m * 0.25,
                bay.minimum.y_m - bay_camera_distance_m,
                bay_center[2],
            ),
            bay_center,
            (0.0, 0.0, 1.0),
        )
        poses["cleaning-head-closeup"] = (
            (bay_center[0] + 0.30, bay.minimum.y_m - 3.4, bay_center[2]),
            (bay_center[0] + 0.30, bay_center[1], bay_center[2]),
            (0.0, 0.0, 1.0),
        )
    if "oriel" in projected:
        oriel_center = _bounds_center(projected["oriel"])
        poses["oriel-closeup"] = (
            (oriel_center[0] + 3.8, oriel_center[1] + 3.2, oriel_center[2]),
            oriel_center,
            (0.0, 0.0, 1.0),
        )
    if "clerestory" in projected:
        clerestory_bounds = projected["clerestory"]
        clerestory_center = _bounds_center(clerestory_bounds)
        poses["clerestory-closeup"] = (
            (
                clerestory_bounds.maximum.x_m + 3.6,
                clerestory_center[1],
                clerestory_center[2],
            ),
            clerestory_center,
            (0.0, 0.0, 1.0),
        )
    poses.update(_operable_camera_poses(specification))

    def capture_views(
        scene: object,
        mapping: dict[str, str],
        view_ids: tuple[str, ...],
        pass_id: str,
    ) -> None:
        """Write actual camera output from one built Genesis review scene."""
        typed = cast(HouseReviewScene, scene)
        try:
            cameras = {
                view_id: typed.add_camera(
                    res=resolution,
                    pos=poses[view_id][0],
                    lookat=poses[view_id][1],
                    up=poses[view_id][2],
                    fov=42.0 if "closeup" not in view_id else 25.0,
                    GUI=False,
                    far=120.0,
                )
                for view_id in view_ids
            }
            build_genesis_scene(typed)
            typed.step()
            for view_id, camera in cameras.items():
                rgb, _, _, normal = camera.render(
                    rgb=True, normal=pass_id == "shaded", force_render=True
                )
                if rgb is None:
                    raise RuntimeError("O4_RUNTIME_REVIEW_NO_RGB")
                image_path = output_dir / f"{view_id}-{pass_id}.png"
                _save_runtime_pass(
                    np.asarray(rgb), image_path, view_id, pass_id, mapping
                )
                artifact_reference_digests[image_path.name] = _digest_file(image_path)
                if pass_id == "shaded":
                    if normal is None:
                        raise RuntimeError("O4_RUNTIME_REVIEW_NO_NORMAL_PASS")
                    normal_path = output_dir / f"{view_id}-normal.png"
                    _save_runtime_pass(
                        house_normal_rgb(np.asarray(normal)),
                        normal_path,
                        view_id,
                        "normal",
                        mapping,
                    )
                    artifact_reference_digests[normal_path.name] = _digest_file(
                        normal_path
                    )
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_runtime_pass(
                        house_edge_rgb(np.asarray(normal)),
                        edge_path,
                        view_id,
                        "edge",
                        mapping,
                    )
                    artifact_reference_digests[edge_path.name] = _digest_file(edge_path)
        finally:
            typed.destroy()

    normal_view_ids = tuple(
        view_id for view_id in poses if view_id != "cleaning-head-closeup"
    )
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            openusd_stage_dir / "o4-complex-glazing.usda",
            sidecar,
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
            # Collision is a semantic colour pass here, not a contact measurement.
            visual_only=True,
            review_reference_position=house_review_reference_position(specification),
        )
        runtime_mapping = mapping
        capture_views(scene, mapping, normal_view_ids, pass_id)
        if bay is not None:
            bay_center = _bounds_center(bay)
            head_scene, head_mapping = build_usd_fixture_scene(
                openusd_stage_dir / "o4-complex-glazing.usda",
                sidecar,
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
                visual_only=True,
                review_reference_position=house_review_reference_position(
                    specification
                ),
                review_cleaning_head_position=(
                    bay_center[0] + 0.30,
                    bay.minimum.y_m - 0.42,
                    bay_center[2],
                ),
            )
            capture_views(head_scene, head_mapping, ("cleaning-head-closeup",), pass_id)
    overview = output_dir / "o4-complex-glazing.png"
    overview.write_bytes(
        (output_dir / "perspective-north-east-shaded.png").read_bytes()
    )
    artifact_reference_digests[overview.name] = _digest_file(overview)
    (output_dir / "o4-complex-glazing-mapping.json").write_text(
        dumps(runtime_mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest = {
        "review_revision": O4_RUNTIME_REVIEW_REVISION,
        "preview_mode": "FAST_KINEMATIC_VISUAL",
        "claim_limits": (
            "Geometry, transforms, materials, visibility, composition and camera "
            "framing only; collision colours are semantic diagnostics and do not "
            "prove joints, forces, friction, contact, dynamics, navigation or policy "
            "behavior."
        ),
        "genesis_version": version("genesis-world"),
        "renderer_backend": environ.get("PYOPENGL_PLATFORM", "unspecified"),
        "seed": seed,
        "profile_id": profile_id,
        "scene_spec_digest": _scene_spec_digest(specification),
        "openusd_stage_inventory_digest": sidecar.openusd_stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": tuple(poses),
        "passes": ("shaded", "semantic-id", "collision", "normal", "edge"),
        "runtime_mapping": runtime_mapping,
        "semantic_colours": semantic_colours,
        "operable_window_states": [
            run_state.model_dump(mode="json")
            for run_state in specification.operable_window_states
        ],
        "artifact_reference_digests": artifact_reference_digests,
        "review_status": "PENDING_VISUAL_INSPECTION",
    }
    manifest_path = output_dir / "o4-runtime-review-manifest.json"
    manifest_path.write_text(
        dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest_path


def _save_runtime_pass(
    image: np.ndarray, path: Path, view_id: str, pass_id: str, mapping: dict[str, str]
) -> None:
    rendered = Image.fromarray(image.astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(rendered)
    draw.text(
        (20, rendered.height - 58),
        "actual 1 m runtime reference",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    draw.text(
        (20, 18),
        f"Genesis runtime | O4 complex glazing | {view_id} | {pass_id}",
        fill="white",
        stroke_width=1,
        stroke_fill="black",
    )
    if pass_id in {"semantic-id", "collision"}:
        draw.text(
            (20, 38),
            f"runtime IDs: {len(mapping)} mapped; see o4-complex-glazing-mapping.json",
            fill="white",
            stroke_width=1,
            stroke_fill="black",
        )
    rendered.save(path)


def _o4_material_colour(
    material: MountingSurfaceMaterial | None,
) -> tuple[float, float, float]:
    if material is MountingSurfaceMaterial.GLASS:
        return (0.16, 0.42, 0.58)
    if material is MountingSurfaceMaterial.UPVC:
        return (0.82, 0.84, 0.83)
    if material is MountingSurfaceMaterial.TIMBER:
        return (0.32, 0.16, 0.08)
    if material is MountingSurfaceMaterial.STONE:
        return (0.58, 0.55, 0.49)
    return house_material_colour(material)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _scene_spec_digest(specification: ResidentialSceneSpec) -> str:
    return sha256(
        dumps(
            specification.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def _optional_scene_object_bounds(
    specification: ResidentialSceneSpec, semantic_id: str
) -> Bounds3D | None:
    """Return a required-form bound only when this grammar branch emits it."""
    item = next(
        (
            candidate
            for candidate in specification.objects
            if candidate.semantic_id == semantic_id
        ),
        None,
    )
    return item.geometry.world_frame_bounds if item is not None else None


def _optional_first_scene_object_bounds(
    specification: ResidentialSceneSpec, prefix: str, suffix: str
) -> Bounds3D | None:
    """Return a form's bounds when this grammar instance includes that form."""
    matching = sorted(
        (
            item
            for item in specification.objects
            if item.semantic_id.startswith(prefix) and item.semantic_id.endswith(suffix)
        ),
        key=lambda item: item.semantic_id,
    )
    return matching[0].geometry.world_frame_bounds if matching else None


def _optional_prefix_bounds(
    specification: ResidentialSceneSpec, prefix: str
) -> Bounds3D | None:
    """Return aggregate bounds for a complete emitted assembly."""
    matching = tuple(
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith(prefix)
    )
    if not matching:
        return None
    return Bounds3D(
        minimum=Vec3(
            x_m=min(bounds.minimum.x_m for bounds in matching),
            y_m=min(bounds.minimum.y_m for bounds in matching),
            z_m=min(bounds.minimum.z_m for bounds in matching),
        ),
        maximum=Vec3(
            x_m=max(bounds.maximum.x_m for bounds in matching),
            y_m=max(bounds.maximum.y_m for bounds in matching),
            z_m=max(bounds.maximum.z_m for bounds in matching),
        ),
    )


def _bounds_center(bounds: Bounds3D) -> tuple[float, float, float]:
    return (
        (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0,
        (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0,
        (bounds.minimum.z_m + bounds.maximum.z_m) / 2.0,
    )


def _operable_camera_poses(
    specification: ResidentialSceneSpec,
) -> dict[str, CameraPose]:
    operable_bounds = {
        run_state.style: _combined_bounds(
            tuple(
                item.geometry.world_frame_bounds
                for item in specification.objects
                if item.semantic_id == run_state.pane_id
                or item.semantic_id.startswith(f"{run_state.pane_id}.sash-frame.")
                or item.semantic_id.startswith(f"{run_state.pane_id}.closed-rebate.")
                or item.semantic_id in run_state.hardware_ids
            )
        )
        for run_state in specification.operable_window_states
    }
    poses: dict[str, CameraPose] = {}
    if side_bounds := operable_bounds.get(WindowOperatingStyle.SIDE_HUNG_CASEMENT):
        side_center = _bounds_center(side_bounds)
        poses["side-hung-closeup"] = (
            (
                side_center[0] + 1.8,
                side_bounds.minimum.y_m - 2.7,
                side_center[2] + 0.10,
            ),
            side_center,
            (0.0, 0.0, 1.0),
        )
    if top_bounds := operable_bounds.get(WindowOperatingStyle.TOP_HUNG_AWNING):
        top_center = _bounds_center(top_bounds)
        poses["top-hung-closeup"] = (
            (
                top_center[0] - 1.25,
                top_bounds.minimum.y_m - 2.5,
                top_center[2] - 0.35,
            ),
            top_center,
            (0.0, 0.0, 1.0),
        )
    if sash_bounds := operable_bounds.get(WindowOperatingStyle.VERTICAL_SLIDING_SASH):
        sash_center = _bounds_center(sash_bounds)
        poses["vertical-sash-closeup"] = (
            (
                sash_center[0] + 1.35,
                sash_bounds.minimum.y_m - 2.7,
                sash_center[2] + 0.05,
            ),
            sash_center,
            (0.0, 0.0, 1.0),
        )
    return poses


def _normalised_vertex_template(
    entity: RuntimeEntityProtocol, final_geometry: BoxGeometry
) -> np.ndarray:
    vertices = _numpy_value(entity.get_vverts())
    if vertices.ndim == 3:
        vertices = vertices[0]
    translation = np.asarray(
        (
            final_geometry.center_x_m,
            final_geometry.center_y_m,
            final_geometry.center_z_m,
        ),
        dtype=np.float64,
    )
    rotation = np.asarray(final_geometry.shared_geometry.transform.rotation_matrix)
    local = (vertices - translation) @ rotation
    return local / np.asarray(
        (
            final_geometry.size_x_m,
            final_geometry.size_y_m,
            final_geometry.size_z_m,
        ),
        dtype=np.float64,
    )


def _world_frame_vertices(template: np.ndarray, geometry: BoxGeometry) -> np.ndarray:
    local = template * np.asarray(
        (geometry.size_x_m, geometry.size_y_m, geometry.size_z_m),
        dtype=np.float64,
    )
    rotation = np.asarray(geometry.shared_geometry.transform.rotation_matrix)
    translation = np.asarray(
        (geometry.center_x_m, geometry.center_y_m, geometry.center_z_m),
        dtype=np.float64,
    )
    return local @ rotation.T + translation


def _numpy_value(value: Any) -> np.ndarray:
    resolved = value
    for method_name in ("detach", "cpu"):
        method = getattr(resolved, method_name, None)
        if method is not None:
            resolved = method()
    to_numpy = getattr(resolved, "numpy", None)
    return np.asarray(to_numpy() if to_numpy is not None else resolved)


def _save_motion_frame_strip(
    samples: list[tuple[int, np.ndarray]],
    path: Path,
    frame_count: int,
    frames_per_second: int,
) -> None:
    if len(samples) != 3:
        raise RuntimeError("O4_MOTION_REVIEW_SAMPLE_COUNT_INVALID")
    images = [
        Image.fromarray(rgb.astype(np.uint8)).convert("RGB") for _, rgb in samples
    ]
    strip = Image.new(
        "RGB", (sum(image.width for image in images), images[0].height + 30)
    )
    draw = ImageDraw.Draw(strip)
    offset_x = 0
    for (frame_index, _), rendered in zip(samples, images, strict=True):
        strip.paste(rendered, (offset_x, 30))
        draw.text(
            (offset_x + 8, 8),
            (
                f"frame {frame_index + 1}/{frame_count} | "
                f"t={frame_index / frames_per_second:.2f}s"
            ),
            fill="white",
        )
        offset_x += rendered.width
    strip.save(path)


def _combined_bounds(bounds: tuple[Bounds3D, ...]) -> Bounds3D:
    if not bounds:
        raise ValueError("O4_RUNTIME_REVIEW_EMPTY_OPERABLE_BOUNDS")
    return Bounds3D(
        minimum=Vec3(
            x_m=min(item.minimum.x_m for item in bounds),
            y_m=min(item.minimum.y_m for item in bounds),
            z_m=min(item.minimum.z_m for item in bounds),
        ),
        maximum=Vec3(
            x_m=max(item.maximum.x_m for item in bounds),
            y_m=max(item.maximum.y_m for item in bounds),
            z_m=max(item.maximum.z_m for item in bounds),
        ),
    )
