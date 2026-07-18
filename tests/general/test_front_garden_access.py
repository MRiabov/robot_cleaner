"""O5 front-garden geometry, ownership, and failure coverage."""

from __future__ import annotations

from robot_cleaner.domain.procedural_environment import (
    InteractionRole,
    SceneObjectKind,
    SceneValidationReason,
)
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
    SceneValidator,
)


def test_o5_scene_contains_complete_recognizable_front_access_assemblies() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}

    assert {
        "garden.lawn.front",
        "garden.bed.edging.front",
        "garden.bed.edging.rear",
        "access.side-gate.post.1",
        "access.side-gate.picket.3",
        "access.entrance.landing",
        "access.entrance.railing.west.top",
        "garden.lightwell.floor",
        "garden.lightwell.grate.3",
        "garden.planter.front.west",
        "boundary.front-wall.coping",
    } <= set(by_id)
    assert by_id["garden.lawn.front"].kind is SceneObjectKind.LAWN
    assert by_id["access.entrance.railing.west.top"].kind is SceneObjectKind.RAILING
    assert by_id["garden.lightwell.floor"].protected


def test_front_lawn_uses_visible_imported_models_without_new_collision() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    lawn = next(
        item for item in scene.objects if item.semantic_id == "garden.lawn.front"
    )
    grass = tuple(item for item in scene.objects if "imported-grass-model" in item.tags)

    assert len(grass) >= 12
    assert lawn.interaction_role is InteractionRole.STATIC_COLLIDABLE
    assert all(item.kind is SceneObjectKind.PLANT for item in grass)
    assert all(
        item.interaction_role is InteractionRole.KINEMATIC_VISUAL for item in grass
    )
    assert all(item.parent_id == lawn.semantic_id for item in grass)
    assert all("visual-ground-dressing" in item.tags for item in grass)
    assert all(item.geometry.size_z_m >= 0.17 for item in grass)
    assert SceneValidator().validate(scene).valid


def test_o5_gate_variants_change_leaf_orientation_and_physical_members() -> None:
    scenes = tuple(
        ResidentialSceneGenerator().generate(seed, "dublin-mixed-lawn-drive-row")
        for seed in range(30)
    )
    signatures = {
        (
            scene.topology.gate_variant,
            next(
                item for item in scene.objects if item.semantic_id == "access.side-gate"
            ).geometry.size_x_m,
            next(
                item for item in scene.objects if item.semantic_id == "access.side-gate"
            ).geometry.size_y_m,
        )
        for scene in scenes
        if scene.topology is not None
    }

    assert {variant for variant, _, _ in signatures} == {"SIDE", "FRONT", "WIDE"}
    assert any(size_x_m > size_y_m for _, size_x_m, size_y_m in signatures)
    assert any(size_y_m > size_x_m for _, size_x_m, size_y_m in signatures)


def test_o5_full_bounds_validation_rejects_a_floating_out_of_region_planter() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    objects = tuple(
        item.model_copy(
            update={
                "geometry": item.geometry.model_copy(
                    update={"center_x_m": item.geometry.center_x_m + 8.0}
                )
            }
        )
        if item.semantic_id == "garden.planter.front.west"
        else item
        for item in scene.objects
    )

    report = SceneValidator().validate(scene.model_copy(update={"objects": objects}))

    assert not report.valid
    assert SceneValidationReason.INVALID_GARDEN_PLACEMENT in report.reasons
    assert any(
        "garden.planter.front.west" in item.involved_ids for item in report.evidence
    )
