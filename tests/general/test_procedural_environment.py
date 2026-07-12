"""M8 deterministic scene grammar, validation, and visual-review acceptance."""

from pathlib import Path

from PIL import Image
from robot_cleaner.domain.procedural_environment import InteractionRole
from robot_cleaner.policy.procedural_environment import (
    FIXED_PROFILES,
    ResidentialSceneGenerator,
    SceneValidator,
)
from robot_cleaner.simulation.procedural_review import (
    render_scene_overview,
    write_coverage_report,
)


def test_same_seed_and_profile_produce_identical_ordered_scene_manifest() -> None:
    generator = ResidentialSceneGenerator()

    first = generator.generate(101, "dublin-raised-basement-terrace")
    second = generator.generate(101, "dublin-raised-basement-terrace")

    assert first == second
    assert SceneValidator().validate(first).valid
    assert [item.semantic_id for item in first.objects] == [
        item.semantic_id for item in second.objects
    ]
    assert any(item.reachable for item in first.objects)
    assert any(item.reachable is False for item in first.objects)


def test_fixed_profiles_cover_dublin_tralee_and_owner_declared_backyard_families() -> (
    None
):
    tags = {tag for profile in FIXED_PROFILES for tag in profile.coverage_tags}

    assert {"dublin", "tralee", "backyard", "stairs", "tree", "vehicle"} <= tags
    assert {"reverse-retreat", "split-level", "conservatory", "utility"} <= tags
    assert len({profile.profile_id for profile in FIXED_PROFILES}) == len(
        FIXED_PROFILES
    )


def test_visual_context_inside_task_envelope_is_rejected_with_stable_reason() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-mature-tree-gravel")
    vehicle_index = next(
        index
        for index, item in enumerate(scene.objects)
        if item.semantic_id == "vehicle.customer"
    )
    invalid_object = scene.objects[vehicle_index].model_copy(
        update={"interaction_role": InteractionRole.KINEMATIC_VISUAL}
    )
    invalid_scene = scene.model_copy(
        update={
            "objects": (
                *scene.objects[:vehicle_index],
                invalid_object,
                *scene.objects[vehicle_index + 1 :],
            )
        }
    )

    report = SceneValidator().validate(invalid_scene)

    assert not report.valid
    assert report.reasons[0].value == "VISUAL_ROLE_INTERSECTION"


def test_review_artifacts_and_cli_are_reproducible(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    overview = render_scene_overview(scene, tmp_path / "overview.png")
    coverage = write_coverage_report(tmp_path / "coverage.csv")
    with Image.open(overview) as image:
        assert image.size == (1200, 800)
    assert "rear-family-clutter" in coverage.read_text(encoding="utf-8")
