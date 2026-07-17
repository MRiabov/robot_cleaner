"""Actual Genesis-camera review artifacts for O4 complex glazing geometry."""

from __future__ import annotations

from hashlib import sha256
from importlib.metadata import version
from json import dumps
from os import environ
from pathlib import Path
from typing import cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.domain.residential_operable_windows import WindowOperatingStyle
from robot_cleaner.domain.scene_geometry import Bounds3D, Vec3
from robot_cleaner.domain.surface_material import SurfaceMaterial
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    O2_RUNTIME_VIEW_IDS,
    HouseReviewScene,
    house_camera_poses,
    house_collision_colour,
    house_edge_rgb,
    house_normal_rgb,
    house_review_reference_position,
    house_semantic_colours,
    house_surface_colour,
)
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.complex_glazing import (
    export_o4_complex_glazing_stage,
)

O4_RUNTIME_REVIEW_REVISION = "m8-o4-runtime-review-v5"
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
)


def render_o4_complex_glazing(seed: int, profile_id: str, output_dir: Path) -> Path:
    """Render the O4 in-scene overview and complete diagnostic portfolio."""
    render_o4_complex_glazing_review(seed, profile_id, output_dir)
    return output_dir / "o4-complex-glazing.png"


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
    stage_dir = output_dir / "stage"
    sidecar = export_o4_complex_glazing_stage(specification, stage_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    semantic_colours = house_semantic_colours(
        tuple(entry.semantic_id for entry in sidecar.entries)
    )
    materials = {item.semantic_id: item.material for item in specification.objects}
    passes = {
        "shaded": {
            entry.semantic_id: _o4_surface_colour(materials[entry.semantic_id])
            for entry in sidecar.entries
        },
        "semantic-id": semantic_colours,
        "collision": {
            entry.semantic_id: house_collision_colour(entry.interaction_role)
            for entry in sidecar.entries
        },
    }
    artifact_digests: dict[str, str] = {}
    runtime_mapping: dict[str, str] = {}
    gable = _optional_object_bounds(
        specification, "house.window.gable.front.pane.triangle"
    )
    bay = _optional_prefix_bounds(specification, "house.bay.")
    conservatory = _optional_object_bounds(
        specification, "house.conservatory.rear.pane.2"
    )
    by_id = {item.semantic_id: item for item in specification.objects}
    operable_bounds = {
        state.style: _combined_bounds(
            tuple(
                item.geometry.world_bounds
                for item in specification.objects
                if item.semantic_id == state.pane_id
                or item.semantic_id.startswith(f"{state.pane_id}.sash-frame.")
                or item.semantic_id in state.hardware_ids
            )
        )
        for state in specification.operable_window_states
    }
    projected = {
        form: by_id[semantic_id].geometry.world_bounds
        for form, semantic_id in {
            "bow-bay": "house.bow-bay.pane.front",
            "oriel": "house.corner-oriel.front.pane",
            "dormer": "house.dormer.pane",
            "clerestory": "house.clerestory.pane",
        }.items()
        if semantic_id in by_id
    }
    complex_forms = {
        form: by_id[f"house.window.complex.{form}.pane"].geometry.world_bounds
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
    if bay is not None:
        bay_center = _bounds_center(bay)
        bay_height_m = bay.maximum.z_m - bay.minimum.z_m
        # The close-up uses a 25-degree vertical field of view.  Keep the
        # complete one- or two-storey bay inside it with useful cap/base margin.
        bay_camera_distance_m = max(7.5, bay_height_m * 2.8)
        # The normal bay review is oblique so the diagnostic cleaning head
        # does not hide the physical strips.  The head-specific camera is a
        # separate interaction overlay and is absent for facades without bays.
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
    if sash_bounds := operable_bounds.get(
        WindowOperatingStyle.VERTICAL_SLIDING_SASH
    ):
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
                artifact_digests[image_path.name] = _digest_file(image_path)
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
                    artifact_digests[normal_path.name] = _digest_file(normal_path)
                    edge_path = output_dir / f"{view_id}-edge.png"
                    _save_runtime_pass(
                        house_edge_rgb(np.asarray(normal)),
                        edge_path,
                        view_id,
                        "edge",
                        mapping,
                    )
                    artifact_digests[edge_path.name] = _digest_file(edge_path)
        finally:
            typed.destroy()

    normal_view_ids = tuple(
        view_id for view_id in poses if view_id != "cleaning-head-closeup"
    )
    for pass_id, colours in passes.items():
        scene, mapping = build_usd_fixture_scene(
            stage_dir / "o4-complex-glazing.usda",
            sidecar,
            build=False,
            surface_colours=colours,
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
            # Collision is a semantic colour pass here, not contact evidence.
            visual_only=True,
            review_reference_position=house_review_reference_position(specification),
        )
        runtime_mapping = mapping
        capture_views(scene, mapping, normal_view_ids, pass_id)
        if bay is not None:
            bay_center = _bounds_center(bay)
            head_scene, head_mapping = build_usd_fixture_scene(
                stage_dir / "o4-complex-glazing.usda",
                sidecar,
                build=False,
                surface_colours=colours,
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
    artifact_digests[overview.name] = _digest_file(overview)
    (output_dir / "o4-complex-glazing-mapping.json").write_text(
        dumps(runtime_mapping, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest = {
        "review_revision": O4_RUNTIME_REVIEW_REVISION,
        "preview_mode": "FAST_KINEMATIC_VISUAL",
        "claim_boundary": (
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
        "stage_inventory_digest": sidecar.stage_inventory_digest,
        "sidecar_inventory_digest": sidecar.inventory_digest,
        "views": tuple(poses),
        "passes": ("shaded", "semantic-id", "collision", "normal", "edge"),
        "runtime_mapping": runtime_mapping,
        "semantic_colours": semantic_colours,
        "operable_window_states": [
            state.model_dump(mode="json")
            for state in specification.operable_window_states
        ],
        "artifact_digests": artifact_digests,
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


def _o4_surface_colour(material: SurfaceMaterial | None) -> tuple[float, float, float]:
    if material is SurfaceMaterial.GLASS:
        return (0.16, 0.42, 0.58)
    if material is SurfaceMaterial.UPVC:
        return (0.82, 0.84, 0.83)
    if material is SurfaceMaterial.TIMBER:
        return (0.32, 0.16, 0.08)
    if material is SurfaceMaterial.STONE:
        return (0.58, 0.55, 0.49)
    return house_surface_colour(material)


def _digest_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _scene_spec_digest(specification: ResidentialSceneSpec) -> str:
    return sha256(
        dumps(
            specification.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def _optional_object_bounds(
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
    return item.geometry.world_bounds if item is not None else None


def _optional_first_object_bounds(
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
    return matching[0].geometry.world_bounds if matching else None


def _optional_prefix_bounds(
    specification: ResidentialSceneSpec, prefix: str
) -> Bounds3D | None:
    """Return aggregate bounds for a complete emitted assembly."""
    matching = tuple(
        item.geometry.world_bounds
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
