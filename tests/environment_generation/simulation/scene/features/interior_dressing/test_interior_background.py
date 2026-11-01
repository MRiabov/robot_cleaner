"""BG-1 neutral room geometry and fail-closed contract coverage."""

from pathlib import Path
from typing import cast

import pytest

from robot_cleaner.simulation.infrastructure.openusd.building_structure import (
    export_o2_house_structural_openusd_stage,
)
from robot_cleaner.simulation.scene.features.interior_dressing.interior_background import (
    INTERIOR_BACKGROUND_REVISION,
    INTERIOR_BACKGROUND_TAG,
    interior_background_summary,
    validate_interior_background,
)
from robot_cleaner.simulation.scene.features.openings.panes import (
    compile_o3_pane_surfaces,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    select_cleanable_panes,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    SceneObject,
    SceneObjectType,
)


def test_generated_house_has_full_depth_kinematic_rooms_for_head_camera() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    background = _background(scene.objects)

    assert {item.scene_object_type for item in background} == {
        SceneObjectType.INTERIOR_BACKDROP,
        SceneObjectType.CURTAIN,
        SceneObjectType.LAMP,
        SceneObjectType.INTERIOR_DECOR,
    }
    assert all(
        item.interaction_role is InteractionRole.KINEMATIC_VISUAL for item in background
    )
    assert all(item.parent_id == "house.main" for item in background)
    assert {
        "table",
        "chair",
        "sofa",
        "bookcase",
        "radiator",
        "interior-plant",
        "interior-lamp",
        "room-floor",
        "ceiling",
    } <= {tag for item in background for tag in item.tags}

    front_pane = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.window.front.left.pane"
    )
    partition = next(
        item
        for item in background
        if item.semantic_id == "house.interior.storey.0.partition.middle"
    )
    assert partition.geometry.center_y_m - front_pane.geometry.center_y_m >= 2.0
    validate_interior_background(scene.objects)


def test_single_storey_room_background_has_no_phantom_upper_floor() -> None:
    scene = ResidentialSceneGenerator().generate(205, "tralee-reference-10")
    background = _background(scene.objects)

    assert {
        tag for item in background for tag in item.tags if tag.startswith("storey:")
    } == {"storey:0"}
    assert not any("storey.1" in item.semantic_id for item in background)


def test_wide_profile_interior_plant_clears_the_side_window_sill() -> None:
    scene = ResidentialSceneGenerator().generate(3012, "tralee-wide-gated-semi")
    objects = {item.semantic_id: item for item in scene.objects}
    foliage = objects["house.interior.storey.0.room.front.plant.foliage"]
    sill = objects["house.window.side.east.front.sill"]

    assert foliage.geometry.world_frame_bounds.maximum.x_m < (
        sill.geometry.world_frame_bounds.minimum.x_m
    )
    validate_interior_background(scene.objects)


def test_background_is_deterministic_but_seeded_curtain_selection_changes() -> None:
    generator = ResidentialSceneGenerator()
    first = generator.generate(202, "dublin-raised-basement-terrace")
    repeated = generator.generate(202, "dublin-raised-basement-terrace")
    changed = generator.generate(203, "dublin-raised-basement-terrace")

    assert _background(first.objects) == _background(repeated.objects)
    assert {
        (item.semantic_id, item.tags)
        for item in _background(first.objects)
        if item.scene_object_type is SceneObjectType.CURTAIN
    } != {
        (item.semantic_id, item.tags)
        for item in _background(changed.objects)
        if item.scene_object_type is SceneObjectType.CURTAIN
    }
    summary = interior_background_summary(first.objects)
    assert summary["revision"] == INTERIOR_BACKGROUND_REVISION
    curtain_states = cast(tuple[str, ...], summary["curtain_states"])
    assert set(curtain_states) == {
        "closed",
        "open",
        "partly-drawn",
        "tied",
    }
    assert summary["changes_exterior_job_specification"] is False


def test_background_does_not_change_panes_cleanability_or_task_denominator() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    exterior_objects = tuple(
        item for item in scene.objects if INTERIOR_BACKGROUND_TAG not in item.tags
    )
    exterior_surfaces = compile_o3_pane_surfaces(exterior_objects)
    exterior_targets = select_cleanable_panes(exterior_objects, exterior_surfaces)

    assert exterior_surfaces == scene.pane_surfaces
    assert tuple(item.semantic_id for item in exterior_targets) == tuple(
        scene.job_specification.target_pane_ids
    )


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("rigid", "M8_INTERIOR_BACKGROUND_ROLE_INVALID"),
        ("outside", "M8_INTERIOR_BACKGROUND_OUTSIDE_SHELL"),
        ("pane-intersection", "M8_INTERIOR_BACKGROUND_EXTERIOR_INTERSECTION"),
    ),
)
def test_invalid_background_fails_before_genesis(mutation: str, reason: str) -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    target = next(
        item
        for item in scene.objects
        if item.semantic_id.endswith("curtain.house.window.front.left.panel.west")
    )
    pane = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.window.front.left.pane"
    )
    if mutation == "rigid":
        changed = target.model_copy(
            update={"interaction_role": InteractionRole.STATIC_COLLIDABLE}
        )
    elif mutation == "outside":
        changed = target.model_copy(
            update={
                "geometry": target.geometry.model_copy(
                    update={"center_x_m": target.geometry.center_x_m + 20.0}
                )
            }
        )
    else:
        changed = target.model_copy(
            update={
                "geometry": target.geometry.model_copy(
                    update={
                        "center_x_m": pane.geometry.center_x_m,
                        "center_y_m": pane.geometry.center_y_m,
                        "center_z_m": pane.geometry.center_z_m,
                    }
                )
            }
        )
    objects = tuple(changed if item is target else item for item in scene.objects)

    with pytest.raises(ValueError, match=f"^{reason}$"):
        validate_interior_background(objects)


def test_openusd_stage_preserves_visual_only_room_roles(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    sidecar = export_o2_house_structural_openusd_stage(scene, tmp_path)
    background_entries = tuple(
        entry
        for entry in sidecar.entries
        if entry.semantic_id.startswith("house.interior.")
    )

    assert len(background_entries) == len(_background(scene.objects))
    assert all(
        entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
        and entry.collision_enabled is False
        for entry in background_entries
    )


def _background(objects: tuple[SceneObject, ...]) -> tuple[SceneObject, ...]:
    return tuple(item for item in objects if INTERIOR_BACKGROUND_TAG in item.tags)
