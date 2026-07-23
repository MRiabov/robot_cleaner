"""Real runtime-camera evidence for the compiled O1 base stage."""

from hashlib import sha256
from json import loads
from math import atan2, degrees
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.genesis.environment.review import street_base
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    O1_COLLISION_TERRAIN_SDF_RESOLUTION,
    O1_RUNTIME_VIEW_IDS,
    materialize_o1_runtime_specification,
    o1_review_configuration_digest,
    o1_terrain_material_texture,
    render_o1_rigid_collision_review,
    render_o1_street_base,
    render_o1_street_base_review,
)
from robot_cleaner.simulation.genesis.geometry.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.genesis.geometry.terrain_proxy import (
    CI_TERRAIN_COLLISION_REPRESENTATION,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import build_genesis_scene
from robot_cleaner.simulation.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
    export_o1_street_base_stage,
)
from robot_cleaner.simulation.openusd.terrain_evidence import (
    collect_o1_terrain_evidence,
)

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script")


@pytest.mark.genesis
def test_corner_side_road_is_a_native_terrain_material_region() -> None:
    specification = materialize_o1_runtime_specification(205, "tralee-reference-10")
    objects = {item.semantic_id: item for item in specification.objects}
    side_road = objects["reference.street.side-road"]
    house = objects["house.main"].geometry.world_bounds
    texture = o1_terrain_material_texture(specification)
    terrain = specification.terrain
    x_index = round(
        (side_road.geometry.center_x_m - terrain.origin_x_m)
        / terrain.horizontal_scale_m
    )
    y_index = round(
        (side_road.geometry.center_y_m - terrain.origin_y_m)
        / terrain.horizontal_scale_m
    )

    assert "reference.street.side-road" in O1_TERRAIN_BOUND_SURFACE_IDS
    # Genesis terrain UVs use a lower-left origin, while image row zero is the
    # top. The public road was previously mirrored across y into the house.
    row_index = texture.shape[0] - 1 - y_index
    assert tuple(texture[row_index, x_index]) == (36, 38, 41)
    x_m = terrain.origin_x_m + np.arange(texture.shape[1]) * terrain.horizontal_scale_m
    y_m = (
        terrain.origin_y_m
        + (texture.shape[0] - 1 - np.arange(texture.shape[0]))
        * terrain.horizontal_scale_m
    )
    house_mask = (
        (x_m[None, :] >= house.minimum.x_m)
        & (x_m[None, :] <= house.maximum.x_m)
        & (y_m[:, None] >= house.minimum.y_m)
        & (y_m[:, None] <= house.maximum.y_m)
    )
    assert not np.any(house_mask & np.all(texture == (36, 38, 41), axis=2))


@pytest.mark.parametrize(
    ("seed", "profile_id", "semantic_id", "expected_colour"),
    (
        (202, "dublin-reference-04", "reference.access.side-drive", (121, 113, 99)),
        (202, "dublin-reference-04", "reference.garden.lawn", (53, 106, 43)),
        (
            701,
            "dublin-reference-13",
            "reference.terrain.gravel",
            (112, 105, 90),
        ),
    ),
)
@pytest.mark.genesis
def test_reference_ground_finishes_are_native_terrain_material_regions(
    seed: int,
    profile_id: str,
    semantic_id: str,
    expected_colour: tuple[int, int, int],
) -> None:
    specification = materialize_o1_runtime_specification(seed, profile_id)
    item = next(
        item for item in specification.objects if item.semantic_id == semantic_id
    )
    texture = o1_terrain_material_texture(specification)
    terrain = specification.terrain
    x_index = round(
        (item.geometry.center_x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
    )
    y_index = round(
        (item.geometry.center_y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
    )

    assert semantic_id in O1_TERRAIN_BOUND_SURFACE_IDS
    assert "terrain-bound-material-region" in item.tags
    row_index = texture.shape[0] - 1 - y_index
    assert tuple(texture[row_index, x_index]) == expected_colour


@pytest.mark.genesis
def test_front_lawn_is_grass_on_native_terrain_not_a_grey_slab() -> None:
    specification = materialize_o1_runtime_specification(
        6, "dublin-raised-basement-terrace", 5.0
    )
    lawn = next(
        item
        for item in specification.objects
        if item.semantic_id == "garden.lawn.front"
    )
    terrain = specification.terrain
    texture = o1_terrain_material_texture(specification)
    x_index = round(
        (lawn.geometry.center_x_m - terrain.origin_x_m) / terrain.horizontal_scale_m
    )
    y_index = round(
        (lawn.geometry.center_y_m - terrain.origin_y_m) / terrain.horizontal_scale_m
    )

    assert lawn.semantic_id in O1_TERRAIN_BOUND_SURFACE_IDS
    row_index = texture.shape[0] - 1 - y_index
    assert tuple(texture[row_index, x_index]) == (53, 106, 43)


@pytest.mark.genesis
@pytest.mark.genesis_case("o1-review")
def test_o1_runtime_review_renders_compiled_street_base_with_native_terrain(
    tmp_path: Path,
) -> None:
    image_path = render_o1_street_base(202, "dublin-raised-basement-terrace", tmp_path)

    image = Image.open(image_path)
    assert image.size == (960, 720)
    assert (tmp_path / "o1-street-base-mapping.json").is_file()
    assert (tmp_path / "stage" / "o1-street-base.usda").is_file()
    manifest_path = tmp_path / "o1-runtime-review-manifest.json"
    assert manifest_path.is_file()
    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    assert set(manifest["passes"]) == {
        "shaded",
        "semantic-id",
        "normal",
        "edge",
        "world-bounds",
    }
    assert set(manifest["terrain_bound_material_region_ids"]) == {
        "garden.lawn.front",
        "site.road",
        "terrain.front-gate-path",
    }
    assert {
        manifest["runtime_mapping"][semantic_id]
        for semantic_id in manifest["terrain_bound_material_region_ids"]
    } == {"m8.native.terrain"}
    assert {
        "street-overview",
        "robot-height-drive",
        "foundation-entrance-path-join-close-up",
    } <= set(manifest["views"])
    assert (
        manifest["terrain_adapter_revision"] == street_base.O1_TERRAIN_ADAPTER_REVISION
    )
    assert len(manifest["review_configuration_digest"]) == 64
    assert manifest["render_materialization"] == {
        "entity_kind": "KINEMATIC_VISUAL",
        "collision_enabled": False,
        "reason": "camera review does not create physics evidence",
    }
    assert len(manifest["terrain_height_field_sha256"]) == 64
    assert len(manifest["terrain_material_texture_sha256"]) == 64
    for view_id in O1_RUNTIME_VIEW_IDS:
        for pass_id in manifest["passes"]:
            artifact = tmp_path / f"{view_id}-{pass_id}.png"
            assert artifact.is_file()
            assert (
                manifest["artifact_digests"][artifact.name]
                == sha256(artifact.read_bytes()).hexdigest()
            )
    assert '"ownership_valid": true' in (
        tmp_path / "o1-terrain-evidence.json"
    ).read_text(encoding="utf-8")


def test_o1_runtime_review_rejects_too_small_images(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="O1_RUNTIME_REVIEW_RESOLUTION_TOO_SMALL"):
        render_o1_street_base_review(
            202,
            "dublin-raised-basement-terrace",
            tmp_path,
            resolution=(63, 720),
        )


def test_o1_review_configuration_digest_changes_with_camera_or_resolution() -> None:
    poses = {
        "front": ((0.0, 0.0, 1.0), (0.0, 1.0, 1.0), (0.0, 0.0, 1.0)),
    }
    baseline = o1_review_configuration_digest(
        poses=poses,
        pass_ids=("shaded", "semantic-id"),
        resolution=(960, 720),
    )

    assert baseline != o1_review_configuration_digest(
        poses=poses,
        pass_ids=("shaded", "semantic-id"),
        resolution=(1280, 720),
    )
    altered_poses = dict(poses)
    position, lookat, up = altered_poses["front"]
    altered_poses["front"] = ((position[0] + 0.1, *position[1:]), lookat, up)
    assert baseline != o1_review_configuration_digest(
        poses=altered_poses,
        pass_ids=("shaded", "semantic-id"),
        resolution=(960, 720),
    )


@pytest.mark.genesis
@pytest.mark.genesis_case("o1-review")
def test_o1_camera_review_uses_kinematic_entities_for_actual_geometry(
    tmp_path: Path,
) -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)
    terrain_bound_ids = O1_TERRAIN_BOUND_SURFACE_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    scene, _ = build_usd_fixture_scene(
        tmp_path / "o1-street-base.usda",
        sidecar,
        build=False,
        terrain_height_field=np.asarray(specification.terrain.height_samples),
        terrain_horizontal_scale_m=specification.terrain.horizontal_scale_m,
        terrain_vertical_scale_m=specification.terrain.vertical_scale_m,
        terrain_position=(
            specification.terrain.origin_x_m,
            specification.terrain.origin_y_m,
            0.0,
        ),
        review_reference_position=(0.0, 0.0, 0.0),
        visual_only=True,
        runtime_entities=runtime_entities,
        terrain_bound_semantic_ids=terrain_bound_ids,
    )
    try:
        build_genesis_scene(scene)
        assert runtime_entities
        assert {type(entity).__name__ for entity in runtime_entities.values()} == {
            "KinematicEntity"
        }
        # The review must bind the same compiled height field as O1 evidence,
        # rather than independently rebuilding terrain patches with a visually
        # divergent seam at the steep upper pad.
        assert "m8.native.terrain" in runtime_entities
        assert {runtime_entities[semantic_id] for semantic_id in terrain_bound_ids} == {
            runtime_entities["m8.native.terrain"]
        }
        assert not any(
            semantic_id.startswith("m8.native.terrain.patch.")
            for semantic_id in runtime_entities
        )
    finally:
        scene.destroy()


@pytest.mark.genesis
@pytest.mark.genesis_case("o1-profile-terrain")
def test_o1_profile_metadata_cannot_reintroduce_terrain_patches(
    tmp_path: Path,
) -> None:
    """A compiled O1 field remains one native terrain even with profile metadata."""
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", 30.0
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)
    runtime_entities: dict[str, RuntimeEntityProtocol] = {}
    scene, _ = build_usd_fixture_scene(
        tmp_path / "o1-street-base.usda",
        sidecar,
        build=False,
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
    try:
        build_genesis_scene(scene)
        assert set(runtime_entities) >= {"m8.native.terrain"}
        assert not any(
            semantic_id.startswith("m8.native.terrain.patch.")
            for semantic_id in runtime_entities
        )
    finally:
        scene.destroy()


def test_o1_profile_terrain_without_the_compiled_field_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    specification = materialize_o1_runtime_specification(
        202,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=30.0,
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)
    monkeypatch.setattr(
        "robot_cleaner.simulation.genesis.geometry.openusd.get_genesis_module",
        lambda **_kwargs: pytest.fail("invalid terrain input requested Genesis"),
    )
    with pytest.raises(
        ValueError, match="GENESIS_TERRAIN_PROFILE_REQUIRES_COMPILED_HEIGHT_FIELD"
    ):
        build_usd_fixture_scene(
            tmp_path / "o1-street-base.usda",
            sidecar,
            terrain_profile=specification.terrain_profile,
        )


def test_o1_compiled_height_field_has_distinct_ground_material_regions() -> None:
    specification = materialize_o1_runtime_specification(
        4,
        "tralee-wide-gated-semi",
        frontage_grade_deg=0.0,
    )
    texture = o1_terrain_material_texture(specification)

    assert texture.dtype == np.uint8
    assert texture.ndim == 3
    assert texture.shape[-1] == 3
    # The regions are a material binding on the one terrain mesh, not omitted
    # garden boxes or a tag-only claim. This seed deterministically contains
    # grass, soil/dirt, and one gravel or mud variant.
    colours = {tuple(value) for value in texture.reshape(-1, 3)}
    assert (36, 38, 41) in colours
    assert (53, 106, 43) in colours
    assert (85, 57, 36) in colours or (112, 77, 45) in colours
    assert colours & {(112, 105, 90), (132, 124, 105), (78, 62, 45)}

    objects = {item.semantic_id: item for item in specification.objects}
    for semantic_id in ("site.road", "site.driveway.crossing", "terrain.driveway"):
        item = objects[semantic_id]
        x_index = round(
            (item.geometry.center_x_m - specification.terrain.origin_x_m)
            / specification.terrain.horizontal_scale_m
        )
        y_index = round(
            (item.geometry.center_y_m - specification.terrain.origin_y_m)
            / specification.terrain.horizontal_scale_m
        )
        expected = {
            SurfaceMaterial.TARMAC: (36, 38, 41),
            SurfaceMaterial.CONCRETE: (109, 108, 103),
            SurfaceMaterial.PAVING: (121, 113, 99),
        }[item.material]
        row_index = texture.shape[0] - 1 - y_index
        assert tuple(texture[row_index, x_index]) == expected


@pytest.mark.genesis
@pytest.mark.genesis_case("o1-collision")
def test_o1_rigid_collision_review_binds_actual_collision_entities(
    tmp_path: Path,
) -> None:
    manifest_path = render_o1_rigid_collision_review(
        202,
        "dublin-raised-basement-terrace",
        tmp_path,
        resolution=(320, 240),
        view_ids=("road-facing-grade-elevation",),
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["collision_representation"] == "GENESIS_RIGID_ENTITY"
    assert manifest["collision_enabled"] is True
    assert (
        manifest["terrain_sdf_resolution"] == O1_COLLISION_TERRAIN_SDF_RESOLUTION == 16
    )
    assert manifest["ci_terrain_grid_size"] == 16
    assert manifest["ci_terrain_collision_proxy"] == CI_TERRAIN_COLLISION_REPRESENTATION
    assert manifest["rigid_collision_ids"]
    assert {
        manifest["runtime_entity_types"][semantic_id]
        for semantic_id in manifest["rigid_collision_ids"]
    } == {"RigidEntity"}
    image_path = tmp_path / "road-facing-grade-elevation-rigid-collision.png"
    assert (
        manifest["artifact_digests"][image_path.name]
        == sha256(image_path.read_bytes()).hexdigest()
    )


@pytest.mark.genesis
def test_o1_fixed_frontage_grades_are_measured_from_materialized_datums() -> None:
    reports = tuple(
        collect_o1_terrain_evidence(
            materialize_o1_runtime_specification(202, "tralee-wide-gated-semi", grade)
        )
        for grade in (3.0, 12.0, 30.0)
    )

    # Requested 12° and 30° remain fixed coverage strata, but the site-wide
    # road-to-pad macro grade must never violate the universal ±1.5 m pad cap.
    # The requested local access form and realized macro grade are deliberately
    # distinct O1 evidence fields.
    assert [
        round(report.frontage_grade.signed_macro_grade_deg) for report in reports
    ] == [
        3,
        7,
        7,
    ]
    assert reports[0].frontage_grade.signed_macro_grade_deg == pytest.approx(
        3.0, abs=0.5
    )
    for report in reports[1:]:
        assert report.frontage_grade.signed_elevation_difference_m <= 1.5
        assert report.frontage_grade.signed_macro_grade_deg == pytest.approx(
            degrees(
                atan2(
                    report.frontage_grade.signed_elevation_difference_m,
                    report.frontage_grade.horizontal_run_m,
                )
            ),
            abs=0.1,
        )
    assert reports[0].drive_support_decision == "drive_support:allowed"
    assert reports[1].drive_support_decision == "drive_support:grade-rejected"
    assert reports[2].drive_support_decision == "drive_support:manual-required"
    assert reports[2].frontage_grade.transition == "terraces-retaining-stairs"


def test_o1_terrain_portfolio_materializes_each_case_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Digest calculation and rendering share one native terrain result per case."""
    calls: list[tuple[int, str, float | None]] = []
    material_texture_digests: list[str] = []
    terrain_cases = (
        "flat",
        "longitudinal-slope",
        "cross-slope",
        "uneven-grass",
        "gravel-dirt",
        "cambered-drive",
        "mixed-edge",
    )

    def fake_materialize(
        seed: int, profile_id: str, frontage_grade_deg: float | None = None
    ) -> ResidentialSceneSpec:
        calls.append((seed, profile_id, frontage_grade_deg))
        return materialize_o1_runtime_specification(
            seed, profile_id, frontage_grade_deg=frontage_grade_deg
        )

    def matching_manifest(
        _manifest_path: Path,
        *,
        scene_spec_digest: str,
        review_configuration_digest: str,
        terrain_material_texture_sha256: str,
    ) -> bool:
        del scene_spec_digest, review_configuration_digest
        material_texture_digests.append(terrain_material_texture_sha256)
        return True

    monkeypatch.setattr(
        street_base, "materialize_o1_runtime_specification", fake_materialize
    )
    monkeypatch.setattr(
        street_base,
        "_manifest_matches_current_review",
        matching_manifest,
    )
    for seed, terrain_case in enumerate(terrain_cases):
        case_dir = tmp_path / f"terrain-{seed}"
        case_dir.mkdir()
        (case_dir / "o1-runtime-review-manifest.json").write_text(
            "{}", encoding="utf-8"
        )
        (case_dir / "o1-terrain-evidence.json").write_text(
            '{"terrain_case": "'
            + terrain_case
            + '", "frontage_grade": {"signed_macro_grade_deg": 0.0}}',
            encoding="utf-8",
        )
    for grade in (3, 12, 30):
        case_dir = tmp_path / f"frontage-{grade}-degree"
        case_dir.mkdir()
        (case_dir / "o1-runtime-review-manifest.json").write_text(
            "{}", encoding="utf-8"
        )
        (case_dir / "o1-terrain-evidence.json").write_text(
            '{"terrain_case": "flat", "frontage_grade": '
            + '{"signed_macro_grade_deg": '
            + str(float(grade))
            + "}}",
            encoding="utf-8",
        )

    street_base.render_o1_terrain_case_portfolio(
        "dublin-raised-basement-terrace", tmp_path
    )

    assert calls == [
        *((seed, "dublin-raised-basement-terrace", None) for seed in range(7)),
        (3003, "dublin-raised-basement-terrace", 3.0),
        (3012, "dublin-raised-basement-terrace", 12.0),
        (3030, "dublin-raised-basement-terrace", 30.0),
    ]
    assert len(material_texture_digests) == len(calls)
    assert all(len(digest) == 64 for digest in material_texture_digests)
