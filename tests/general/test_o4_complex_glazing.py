"""O4 complex glazing regression coverage."""

from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    GablePrismGeometry,
    PolygonPaneGeometry,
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
    assert any("applied-strip" in item.tags for item in by_id.values())
    assert any("bonded-strip" in item.tags for item in by_id.values())
    assert any("removable-strip" in item.tags for item in by_id.values())
    between_glass = next(
        item for item in by_id.values() if "between-glass-strip" in item.tags
    )
    assert between_glass.interaction_role.name == "KINEMATIC_VISUAL"
    assert "non-colliding-grid" in between_glass.tags
    assert any("printed-grid" in item.tags for item in by_id.values())
    fixed_leaf = next(
        item for item in by_id.values() if item.semantic_id.endswith(".casement.fixed")
    )
    open_leaf = next(
        item for item in by_id.values() if item.semantic_id.endswith(".casement.open")
    )
    envelope = next(
        item
        for item in by_id.values()
        if item.semantic_id.endswith(".casement.motion-envelope")
    )
    assert fixed_leaf.interaction_role.name == "STATIC_COLLIDABLE"
    assert open_leaf.interaction_role.name == "STATIC_COLLIDABLE"
    assert open_leaf.geometry.center_y_m < fixed_leaf.geometry.center_y_m
    assert envelope.interaction_role.name == "KINEMATIC_VISUAL"
    assert "transform-derived" in envelope.tags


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
    extension = next(
        item for item in scene.objects if item.semantic_id == "rear.extension"
    )
    assert all(
        pane.geometry.world_bounds.minimum.y_m
        >= extension.geometry.world_bounds.maximum.y_m
        for pane in panes
    )
    side_panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.side.")
    ]
    roof_panes = [
        item
        for item in scene.objects
        if item.semantic_id.startswith("house.conservatory.roof.")
    ]
    assert len(side_panes) == 2
    assert len(roof_panes) == 2
    assert all("multi-plane" in item.tags for item in (*side_panes, *roof_panes))
    assert all(isinstance(item.geometry, BoxGeometry) for item in roof_panes)
    assert any(
        isinstance(item.geometry, BoxGeometry) and item.geometry.roll_deg != 0.0
        for item in roof_panes
    )


def test_o4_gable_glazing_is_a_triangular_mesh_not_a_box_fallback() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    pane = next(
        item
        for item in scene.objects
        if item.semantic_id == "house.window.gable.front.pane.triangle"
    )

    assert isinstance(pane.geometry, GablePrismGeometry)
    assert {"triangular-pane", "complex-glazing", "non-target"} <= set(pane.tags)


def test_o4_supported_shaped_panes_keep_exact_outlines_and_physical_surrounds() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}

    for form in ("arch", "circle", "ellipse", "trapezoid"):
        pane = by_id[f"house.window.complex.{form}.pane"]
        assert isinstance(pane.geometry, PolygonPaneGeometry)
        assert pane.geometry.shared_geometry.geometry_type == "EXTRUDED_POLYGON"
        assert {"complex-glazing", "exact-boundary", "non-target"} <= set(pane.tags)
        surround = [
            item
            for item in scene.objects
            if item.semantic_id.startswith(f"house.window.complex.{form}.frame.")
        ]
        assert len(surround) == 4
        assert all("exterior-member" in item.tags for item in surround)


def test_o4_projected_and_high_glazing_classes_are_real_separate_panes() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    by_id = {item.semantic_id: item for item in scene.objects}

    expected = (
        "house.bow-bay.pane.west",
        "house.bow-bay.pane.front",
        "house.bow-bay.pane.east",
        "house.corner-oriel.front.pane",
        "house.corner-oriel.side.pane",
        "house.corner-oriel.corner.pane",
        "house.dormer.pane",
        "house.clerestory.pane",
    )
    assert all(
        by_id[semantic_id].kind is SceneObjectKind.PANE for semantic_id in expected
    )
    assert all(by_id[semantic_id].reachable is False for semantic_id in expected)
    bow_panes = [by_id[semantic_id] for semantic_id in expected[:3]]
    assert all("true-divided-light" in item.tags for item in bow_panes)
    assert all(isinstance(item.geometry, BoxGeometry) for item in bow_panes)
    assert (
        len(
            {
                item.geometry.yaw_deg
                for item in bow_panes
                if isinstance(item.geometry, BoxGeometry)
            }
        )
        == 3
    )
    assert {"dormer", "clerestory"} <= {
        tag for semantic_id in expected for tag in by_id[semantic_id].tags
    }
    clerestory = by_id["house.clerestory.pane"]
    east_facade_maximum_x_m = max(
        item.geometry.world_bounds.maximum.x_m
        for item in scene.objects
        if item.semantic_id.startswith("house.facade.east.")
    )
    assert clerestory.geometry.world_bounds.minimum.x_m >= east_facade_maximum_x_m
