"""Acceptance mutations for M8 CMP-3 full composition validation."""

from __future__ import annotations

from pathlib import Path

import pytest

from robot_cleaner.contracts.jobs.navigation import Point2D
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    ClearanceExpectation,
    GablePrismGeometry,
    InteractionRole,
    PolygonPaneGeometry,
    ResidentialSceneSpec,
    SceneValidationReason,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    FIXED_PROFILES,
    ResidentialProfile,
    SceneValidator,
)
from robot_cleaner.simulation.genesis.environment import procedural
from robot_cleaner.simulation.genesis.environment.procedural import (
    GenesisProceduralScene,
    _geometry_mesh_data,
    _material_for_role,
    _morph_for_geometry,
    _render_appearance,
    _render_box_batches,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)


class _FakeMorphs:
    @staticmethod
    def Box(**kwargs: object) -> dict[str, object]:
        return kwargs


class _FakeMaterials:
    @staticmethod
    def Kinematic() -> str:
        return "kinematic"


def test_overview_geometry_batches_preserve_every_source_surface(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    specification = materialize_o1_runtime_specification(202, "rear-family-clutter")
    monkeypatch.setattr(procedural, "gettempdir", lambda: str(tmp_path))
    batchable = tuple(
        item
        for item in specification.objects
        if isinstance(
            item.geometry, (BoxGeometry, GablePrismGeometry, PolygonPaneGeometry)
        )
        and "pane-soiling-textured-film" not in item.tags
    )

    batches, remaining = _render_box_batches(specification)

    expected_groups = {_render_appearance(item) for item in batchable}
    assert len(batches) == len(expected_groups)
    assert len(remaining) == len(specification.objects) - len(batchable)
    assert any("pane-soiling-textured-film" in item.tags for item in remaining)
    lines = [
        line
        for path, _, _ in batches
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    mesh_data = tuple(_geometry_mesh_data(item.geometry) for item in batchable)
    assert sum(line.startswith("v ") for line in lines) == sum(
        len(vertices) for vertices, _ in mesh_data
    )
    assert sum(line.startswith("f ") for line in lines) == sum(
        len(faces) for _, faces in mesh_data
    )


def test_context_glazing_uses_muted_opaque_review_appearance() -> None:
    specification = materialize_o1_runtime_specification(811, "dublin-street-close")
    glazing = next(
        item for item in specification.objects if "non-target-glazing" in item.tags
    )

    assert glazing.material.value == "GLASS"
    assert _render_appearance(glazing) == ((0.22, 0.36, 0.42), None)


class _FakeGenesis:
    morphs = _FakeMorphs()
    materials = _FakeMaterials()


def _scene() -> ResidentialSceneSpec:
    return materialize_o1_runtime_specification(101, "dublin-raised-basement-terrace")


def _reasons(scene: ResidentialSceneSpec) -> set[SceneValidationReason]:
    return set(SceneValidator().validate(scene).reasons)


def _replace_object(
    scene: ResidentialSceneSpec, semantic_id: str, **update: object
) -> ResidentialSceneSpec:
    objects = tuple(
        item.model_copy(update=update) if item.semantic_id == semantic_id else item
        for item in scene.objects
    )
    return scene.model_copy(update={"objects": objects})


def test_procedural_collision_is_explicit_and_role_bounded() -> None:
    geometry = BoxGeometry(
        center_x_m=0.0,
        center_y_m=0.0,
        center_z_m=0.5,
        size_x_m=1.0,
        size_y_m=1.0,
        size_z_m=1.0,
    )

    visual = _morph_for_geometry(
        _FakeGenesis(),
        geometry,
        InteractionRole.STATIC_COLLIDABLE,
        collision_enabled=False,
    )
    physical = _morph_for_geometry(
        _FakeGenesis(),
        geometry,
        InteractionRole.STATIC_COLLIDABLE,
        collision_enabled=True,
    )
    kinematic = _morph_for_geometry(
        _FakeGenesis(),
        geometry,
        InteractionRole.KINEMATIC_VISUAL,
        collision_enabled=True,
    )

    assert visual["collision"] is False
    assert physical["collision"] is True
    assert kinematic["collision"] is False


def test_collision_disabled_procedural_entities_use_kinematic_solver() -> None:
    genesis = _FakeGenesis()

    assert (
        _material_for_role(
            genesis,
            InteractionRole.STATIC_COLLIDABLE,
            collision_enabled=False,
        )
        == "kinematic"
    )
    assert (
        _material_for_role(
            genesis,
            InteractionRole.KINEMATIC_VISUAL,
            collision_enabled=True,
        )
        == "kinematic"
    )
    assert (
        _material_for_role(
            genesis,
            InteractionRole.STATIC_COLLIDABLE,
            collision_enabled=True,
        )
        is None
    )


@pytest.mark.parametrize(
    "profile",
    FIXED_PROFILES,
    ids=lambda profile: profile.profile_id,
)
def test_every_fixed_scene_compiles_to_complete_composition_evidence(
    profile: ResidentialProfile,
) -> None:
    scene = materialize_o1_runtime_specification(300, profile.profile_id)
    assert scene.composition is not None
    assert set(scene.composition.compiled_object_ids) == {
        item.semantic_id for item in scene.objects
    }
    assert SceneValidator().validate(scene).valid


def test_invalid_polygon_and_parent_cycle_have_distinct_reasons() -> None:
    scene = _scene()
    invalid_polygon = scene.model_copy(
        update={
            "active_lot": scene.active_lot.model_copy(
                update={
                    "vertices": (
                        Point2D(x_m=0.0, y_m=0.0),
                        Point2D(x_m=1.0, y_m=1.0),
                        Point2D(x_m=0.0, y_m=1.0),
                        Point2D(x_m=1.0, y_m=0.0),
                    )
                }
            )
        }
    )
    first = _replace_object(scene, "vehicle.customer", parent_id="rear.shed")
    cyclic = _replace_object(first, "rear.shed", parent_id="vehicle.customer")

    assert SceneValidationReason.INVALID_POLYGON in _reasons(invalid_polygon)
    assert SceneValidationReason.COMPOSITION_CYCLE in _reasons(cyclic)


def test_missing_anchor_and_window_reference_have_distinct_reasons() -> None:
    scene = _scene()
    assert scene.composition is not None
    connection = scene.composition.connections[0].model_copy(
        update={"target_anchor_id": "missing.anchor"}
    )
    missing_anchor = scene.model_copy(
        update={
            "composition": scene.composition.model_copy(
                update={"connections": (connection, *scene.composition.connections[1:])}
            )
        }
    )
    missing_window = scene.model_copy(
        update={
            "approach_poses": (
                scene.approach_poses[0].model_copy(
                    update={"window_id": "missing.window"}
                ),
            )
        }
    )

    assert SceneValidationReason.INCOHERENT_JOIN in _reasons(missing_anchor)
    assert SceneValidationReason.MISSING_REFERENCE in _reasons(missing_window)


def test_context_escape_unsupported_and_floating_support_fail_closed() -> None:
    scene = _scene()
    assert scene.composition is not None
    extension = next(
        item for item in scene.objects if item.semantic_id == "rear.extension"
    )
    escaped = _replace_object(
        scene,
        "rear.extension",
        geometry=BoxGeometry(
            center_x_m=30.0,
            center_y_m=extension.geometry.center_y_m,
            center_z_m=extension.geometry.center_z_m,
            size_x_m=extension.geometry.size_x_m,
            size_y_m=extension.geometry.size_y_m,
            size_z_m=extension.geometry.size_z_m,
        ),
    )
    unsupported_requirement = scene.composition.support_expectations[0].model_copy(
        update={"support_geometry_id": "missing.surface"}
    )
    unsupported = scene.model_copy(
        update={
            "composition": scene.composition.model_copy(
                update={
                    "support_expectations": (
                        unsupported_requirement,
                        *scene.composition.support_expectations[1:],
                    )
                }
            )
        }
    )
    floating_requirement = scene.composition.support_expectations[0].model_copy(
        update={
            "contact_point": scene.composition.support_expectations[
                0
            ].contact_point.model_copy(update={"z_m": 1.0})
        }
    )
    floating = scene.model_copy(
        update={
            "composition": scene.composition.model_copy(
                update={
                    "support_expectations": (
                        floating_requirement,
                        *scene.composition.support_expectations[1:],
                    )
                }
            )
        }
    )

    assert SceneValidationReason.LOT_CONTEXT_ESCAPE in _reasons(escaped)
    assert SceneValidationReason.UNSUPPORTED_OBJECT in _reasons(unsupported)
    assert SceneValidationReason.FLOATING_OBJECT in _reasons(floating)


def test_unintended_intersection_clearance_and_partial_scene_fail_closed() -> None:
    scene = _scene()
    assert scene.composition is not None
    vehicle = next(
        item for item in scene.objects if item.semantic_id == "vehicle.customer"
    )
    intersecting = _replace_object(
        scene,
        "rear.shed",
        geometry=vehicle.geometry.model_copy(),
    )
    clearance = scene.model_copy(
        update={
            "composition": scene.composition.model_copy(
                update={
                    "clearance_expectations": (
                        ClearanceExpectation(
                            first_object_id="vehicle.customer",
                            second_object_id="rear.shed",
                            minimum_clearance_m=100.0,
                        ),
                    )
                }
            )
        }
    )
    partial = scene.model_copy(
        update={
            "composition": scene.composition.model_copy(
                update={
                    "compiled_object_ids": scene.composition.compiled_object_ids[1:]
                }
            )
        }
    )

    assert SceneValidationReason.UNINTENDED_INTERSECTION in _reasons(intersecting)
    assert SceneValidationReason.CLEARANCE_FAILURE in _reasons(clearance)
    assert SceneValidationReason.INVALID_PARTIAL_SCENE in _reasons(partial)
    with pytest.raises(ValueError, match="invalid procedural scene"):
        GenesisProceduralScene(partial)


def test_spatial_and_genesis_materialization_do_not_branch_on_semantic_kind() -> None:
    root = Path(__file__).parents[3]
    spatial_source = (root / "src/robot_cleaner/scene/queries/spatial.py").read_text()
    materialization_source = (
        root / "src/robot_cleaner/simulation/genesis/environment/procedural.py"
    ).read_text()

    assert "SceneObjectKind" not in spatial_source
    assert "SceneObjectKind" not in materialization_source
