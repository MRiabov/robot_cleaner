"""Deterministic pre-build catalog for ordinary Genesis CI cases."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.environment.assets.review import (
    render_composed_runtime_asset_reference,
    render_prepared_runtime_asset,
    render_prepared_runtime_asset_review,
)
from robot_cleaner.simulation.genesis.environment.procedural import (
    GenesisProceduralScene,
    render_procedural_scene,
)
from robot_cleaner.simulation.genesis.environment.review.building_structure import (
    render_o2_house_structural,
    render_o2_rigid_collision_review,
)
from robot_cleaner.simulation.genesis.environment.review.complex_glazing import (
    render_o4_complex_glazing_review,
)
from robot_cleaner.simulation.genesis.environment.review.defects import (
    RuntimeReviewDefectId,
    render_runtime_review_defect,
)
from robot_cleaner.simulation.genesis.environment.review.opening_assemblies import (
    render_o3_doors_windows,
)
from robot_cleaner.simulation.genesis.environment.review.runtime import (
    render_runtime_fixture_review,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
    render_o1_rigid_collision_review,
    render_o1_street_base,
)
from robot_cleaner.simulation.genesis.geometry.fixture import render_p1_fixture
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
    materialize_usd_boxes,
)
from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
    GenesisArticulationEvaluator,
)
from robot_cleaner.simulation.genesis.runtime.adapter import (
    GenesisEnvironment,
    GenesisStaticUrdfAsset,
    single_pane_description_path,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import GenesisSceneBlueprint
from robot_cleaner.simulation.openusd.assets import (
    PreparedRuntimeAsset,
    RuntimeAssetRequest,
    prepare_runtime_asset,
)
from robot_cleaner.simulation.openusd.stage import export_fixture_stage
from robot_cleaner.simulation.openusd.street_base import export_o1_street_base_stage

# Append new slots: reordering changes fixed-frame physics coordinates.
_STABLE_SLOT_ORDER = (
    "wheel-motion",
    "robot-environment",
    "single-pane",
    "p1-fixture",
    "p1-review",
    "openusd-role-aware",
    "o1-openusd",
    "o1-review",
    "o1-collision",
    "o1-profile-terrain",
    "o2-visual",
    "o2-collision",
    "o3-review",
    "o4-review",
    "procedural-scene",
    "procedural-render",
    "runtime-asset-direct",
    "runtime-asset-composed",
    "runtime-asset-review",
    *(f"runtime-defect-{defect_id.value}" for defect_id in RuntimeReviewDefectId),
)


def genesis_scene_blueprint(slot_id: str, catalog_root: Path) -> GenesisSceneBlueprint:
    """Resolve one stable, role-preserving slot preparation."""
    preparations = {
        "robot-environment": lambda: GenesisEnvironment(
            seed=17, camera_resolution=(360, 480)
        ),
        "single-pane": lambda: GenesisEnvironment(
            seed=17,
            static_urdf_assets=(
                GenesisStaticUrdfAsset(
                    path=single_pane_description_path(),
                    position_m=(1.8, 0.0, 1.2),
                ),
            ),
        ),
        "p1-fixture": lambda: render_p1_fixture(catalog_root / "p1-fixture"),
        "p1-review": lambda: render_runtime_fixture_review(
            catalog_root / "p1-review", resolution=(320, 240)
        ),
        "openusd-role-aware": lambda: _prepare_openusd_role_aware(
            catalog_root / "openusd-role-aware"
        ),
        "o1-openusd": lambda: _prepare_o1_openusd(catalog_root / "o1-openusd"),
        "o1-review": lambda: render_o1_street_base(
            202,
            "dublin-raised-basement-terrace",
            catalog_root / "o1-review",
        ),
        "o1-collision": lambda: render_o1_rigid_collision_review(
            202,
            "dublin-raised-basement-terrace",
            catalog_root / "o1-collision",
            resolution=(320, 240),
            view_ids=("road-facing-grade-elevation",),
        ),
        "o1-profile-terrain": lambda: _prepare_o1_profile_terrain(
            catalog_root / "o1-profile-terrain"
        ),
        "o2-visual": lambda: render_o2_house_structural(
            202,
            "dublin-raised-basement-terrace",
            catalog_root / "o2-visual",
        ),
        "o2-collision": lambda: render_o2_rigid_collision_review(
            202,
            "dublin-raised-basement-terrace",
            catalog_root / "o2-collision",
            resolution=(320, 240),
        ),
        "o3-review": lambda: render_o3_doors_windows(
            202,
            "dublin-raised-basement-terrace",
            catalog_root / "o3-review",
        ),
        "o4-review": lambda: render_o4_complex_glazing_review(
            101,
            "tralee-multi-glazed-bungalow",
            catalog_root / "o4-review",
            resolution=(160, 120),
        ),
        "procedural-scene": lambda: GenesisProceduralScene(
            ResidentialSceneGenerator().generate(303, "tralee-reference-09")
        ),
        "procedural-render": lambda: render_procedural_scene(
            ResidentialSceneGenerator().generate(202, "rear-family-clutter"),
            catalog_root / "procedural-render" / "overview.png",
        ),
        "runtime-asset-direct": lambda: render_prepared_runtime_asset(
            _prepared_runtime_asset(catalog_root / "runtime-asset"),
            catalog_root / "runtime-asset-direct",
        ),
        "runtime-asset-composed": lambda: render_composed_runtime_asset_reference(
            _prepared_runtime_asset(catalog_root / "runtime-asset"),
            catalog_root / "runtime-asset-composed",
        ),
        "runtime-asset-review": lambda: render_prepared_runtime_asset_review(
            _prepared_runtime_asset(catalog_root / "runtime-asset"),
            catalog_root / "runtime-asset-review",
            resolution=(160, 120),
        ),
        # R2 and R3 have the same ground and canonical robot entities. Prepare
        # the camera superset once; each evaluator reconfigures controllers.
        "wheel-motion": lambda: GenesisArticulationEvaluator(render_frames=True),
        **{
            f"runtime-defect-{defect_id.value}": (
                lambda selected=defect_id: render_runtime_review_defect(
                    selected,
                    catalog_root / f"runtime-defect-{selected.value}",
                    resolution=(320, 240),
                )
            )
            for defect_id in RuntimeReviewDefectId
        },
    }
    try:
        prepare = preparations[slot_id]
    except KeyError as error:
        raise RuntimeError(f"GENESIS_ATLAS_UNKNOWN_BLUEPRINT:{slot_id}") from error
    return GenesisSceneBlueprint(
        slot_id=slot_id,
        prepare=prepare,
        seed=17,
        fixed_world_frame=slot_id == "wheel-motion",
        world_origin=(float((_STABLE_SLOT_ORDER.index(slot_id) + 1) * 4096), 0.0, 0.0),
    )


def _prepare_o1_openusd(root: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o1_street_base_stage(specification, root)
    materialize_usd_boxes(root / "o1-street-base.usda", sidecar)


def _prepare_openusd_role_aware(root: Path) -> None:
    sidecar = export_fixture_stage(root)
    materialize_usd_boxes(root / "p1-fixture.usda", sidecar)


def _prepare_o1_profile_terrain(root: Path) -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", 30.0
    )
    sidecar = export_o1_street_base_stage(specification, root)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    build_usd_fixture_scene(
        root / "o1-street-base.usda",
        sidecar,
        build=True,
        terrain_height_field=np.asarray(specification.terrain.height_samples),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        terrain_profile=specification.terrain_profile,
        visual_only=True,
        runtime_entities=runtime_entities,
    )


def _prepared_runtime_asset(root: Path) -> PreparedRuntimeAsset:
    source = root / "source.glb"
    source.parent.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.creation.box(extents=(1.0, 0.5, 0.25))
    mesh.unmerge_vertices()
    texture = Image.new("RGB", (2, 2))
    texture.putdata(((210, 80, 30), (35, 125, 210), (35, 125, 210), (210, 80, 30)))
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.tile(
            np.array(
                (
                    (0.0, 0.0),
                    (1.0, 0.0),
                    (1.0, 1.0),
                    (0.0, 0.0),
                    (1.0, 1.0),
                    (0.0, 1.0),
                )
            ),
            (6, 1),
        ),
        image=texture,
    )
    mesh.export(source, file_type="glb")
    return prepare_runtime_asset(
        RuntimeAssetRequest(
            asset_id="fixture.textured-box",
            source_glb=source,
            source_sha256=sha256(source.read_bytes()).hexdigest(),
            license_id="PROJECT-OWNED",
            source_uri="project://m8/fixtures/textured-box",
            source_revision="fixture-v1",
            target_triangles=12,
            texture_max_px=1024,
        ),
        root / "prepared",
    )
