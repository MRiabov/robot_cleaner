"""Real runtime-camera evidence for the compiled O1 base stage."""

from hashlib import sha256
from json import loads
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from robot_cleaner.domain.procedural_environment import ResidentialSceneSpec
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.genesis import o1 as o1_runtime_review
from robot_cleaner.simulation.genesis.o1 import (
    O1_RUNTIME_VIEW_IDS,
    materialize_o1_runtime_specification,
    o1_review_configuration_digest,
    render_o1_rigid_collision_review,
    render_o1_street_base,
    render_o1_street_base_review,
)
from robot_cleaner.simulation.genesis.openusd import (
    RuntimeEntityProtocol,
    build_usd_fixture_scene,
)
from robot_cleaner.simulation.openusd.o1 import export_o1_street_base_stage
from robot_cleaner.simulation.openusd.o1_evidence import collect_o1_terrain_evidence

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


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
    assert {
        "street-overview",
        "robot-height-drive",
        "foundation-entrance-path-join-close-up",
    } <= set(manifest["views"])
    assert manifest["terrain_adapter_revision"] == "m8-o1-genesis-terrain-v7"
    assert len(manifest["review_configuration_digest"]) == 64
    assert manifest["render_materialization"] == {
        "entity_kind": "KINEMATIC_VISUAL",
        "collision_enabled": False,
        "reason": "camera review does not create physics evidence",
    }
    assert len(manifest["terrain_height_field_sha256"]) == 64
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


def test_o1_camera_review_uses_kinematic_entities_for_actual_geometry(
    tmp_path: Path,
) -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace"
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
        visual_only=True,
        runtime_entities=runtime_entities,
    )
    try:
        scene.build()
        assert runtime_entities
        assert {type(entity).__name__ for entity in runtime_entities.values()} == {
            "KinematicEntity"
        }
        # The review must bind the same compiled height field as O1 evidence,
        # rather than independently rebuilding terrain patches with a visually
        # divergent seam at the steep upper pad.
        assert "m8.native.terrain" in runtime_entities
        assert not any(
            semantic_id.startswith("m8.native.terrain.patch.")
            for semantic_id in runtime_entities
        )
    finally:
        scene.destroy()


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
        scene.build()
        assert set(runtime_entities) >= {"m8.native.terrain"}
        assert not any(
            semantic_id.startswith("m8.native.terrain.patch.")
            for semantic_id in runtime_entities
        )
    finally:
        scene.destroy()


def test_o1_profile_terrain_without_the_compiled_field_fails_closed(
    tmp_path: Path,
) -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", 30.0
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)
    with pytest.raises(
        ValueError, match="GENESIS_TERRAIN_PROFILE_REQUIRES_COMPILED_HEIGHT_FIELD"
    ):
        build_usd_fixture_scene(
            tmp_path / "o1-street-base.usda",
            sidecar,
            terrain_profile=specification.terrain_profile,
        )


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


def test_o1_fixed_frontage_grades_are_measured_from_materialized_datums() -> None:
    reports = tuple(
        collect_o1_terrain_evidence(
            materialize_o1_runtime_specification(
                202, "dublin-raised-basement-terrace", grade
            )
        )
        for grade in (3.0, 12.0, 30.0)
    )

    assert [
        round(report.frontage_grade.signed_macro_grade_deg) for report in reports
    ] == [
        3,
        12,
        7,
    ]
    assert all(
        abs(report.frontage_grade.signed_macro_grade_deg - expected_grade_deg) <= 0.5
        for report, expected_grade_deg in zip(reports[:2], (3.0, 12.0), strict=True)
    )
    assert reports[2].frontage_grade.signed_elevation_difference_m <= 1.5
    assert reports[0].drive_support_decision == "drive_support:allowed"
    assert reports[1].drive_support_decision == "drive_support:grade-rejected"
    assert reports[2].drive_support_decision == "drive_support:manual-required"
    assert reports[2].frontage_grade.transition == "terraces-retaining-stairs"


def test_o1_terrain_portfolio_materializes_each_case_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Digest calculation and rendering share one native terrain result per case."""
    calls: list[tuple[int, str, float | None]] = []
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
        return ResidentialSceneGenerator().generate(
            seed, profile_id, frontage_grade_deg=frontage_grade_deg
        )

    def matching_manifest(
        _manifest_path: Path,
        *,
        scene_spec_digest: str,
        review_configuration_digest: str,
    ) -> bool:
        del scene_spec_digest, review_configuration_digest
        return True

    monkeypatch.setattr(
        o1_runtime_review, "materialize_o1_runtime_specification", fake_materialize
    )
    monkeypatch.setattr(
        o1_runtime_review,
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

    o1_runtime_review.render_o1_terrain_case_portfolio(
        "dublin-raised-basement-terrace", tmp_path
    )

    assert calls == [
        *((seed, "dublin-raised-basement-terrace", None) for seed in range(7)),
        (3003, "dublin-raised-basement-terrace", 3.0),
        (3012, "dublin-raised-basement-terrace", 12.0),
        (3030, "dublin-raised-basement-terrace", 30.0),
    ]
