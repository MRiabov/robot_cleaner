"""O4 complex glazing regression coverage."""

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    GablePrismGeometry,
    SceneObjectKind,
)
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator


def test_o4_box_bay_has_real_angled_glass_and_a_physical_exterior_member() -> None:
    scene = ResidentialSceneGenerator().generate(701, "dublin-reference-13")
    by_id = {item.semantic_id: item for item in scene.objects}
    side_panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.bay.") and "angled-side" in item.tags
    ]

    assert side_panes
    assert all(item.kind is SceneObjectKind.PANE for item in side_panes)
    assert all("complex-glazing" in item.tags for item in side_panes)
    assert any(
        isinstance(item.geometry, BoxGeometry) and abs(item.geometry.yaw_deg) == 32.0
        for item in side_panes
    )
    assert any(
        item.semantic_id.endswith(".front.mullion") and "exterior-member" in item.tags
        for item in by_id.values()
    )


def test_o4_conservatory_retains_non_target_panes_and_physical_mullions() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.rear.pane.")
    ]
    mullions = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.rear.mullion.")
    ]

    assert len(panes) == 3
    assert all(
        item.kind is SceneObjectKind.PANE and item.reachable is False for item in panes
    )
    assert len(mullions) == 4
    assert all(item.kind is SceneObjectKind.WINDOW_FRAME for item in mullions)


def test_o4_gable_glazing_is_a_triangular_mesh_not_a_box_fallback() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    pane = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.window.gable.front.pane.triangle"
    )

    assert isinstance(pane.geometry, GablePrismGeometry)
    assert {"triangular-pane", "complex-glazing", "non-target"} <= set(pane.tags)
