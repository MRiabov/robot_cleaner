"""O3 rectangular window and entrance assembly invariants."""

from robot_cleaner.domain.procedural_environment import SceneObjectKind
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator


def test_o3_front_window_partitions_opening_with_frames_members_and_cleanable_panes() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    prefix = "house.window.front.left"

    panes = [
        by_id[f"{prefix}.{suffix}"]
        for suffix in (
            "pane",
            "pane.lower.right",
            "pane.upper.left",
            "pane.upper.right",
        )
    ]
    assert all(pane.kind is SceneObjectKind.PANE for pane in panes)
    assert all("cleanable" in pane.tags for pane in panes)
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.bottom",
        f"{prefix}.frame.top",
        f"{prefix}.mullion.center",
        f"{prefix}.transom.center",
        f"{prefix}.reveal.west",
        f"{prefix}.reveal.east",
        f"{prefix}.lintel",
        f"{prefix}.sill",
    } <= set(by_id)
    assert len({pane.geometry.center_x_m for pane in panes}) == 2
    assert len({pane.geometry.center_z_m for pane in panes}) == 2


def test_o3_entrance_has_a_frame_threshold_and_non_target_glazing() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    prefix = "house.door.front"

    assert by_id[f"{prefix}.threshold"].kind is SceneObjectKind.STEP
    assert by_id[f"{prefix}.glazing"].kind is SceneObjectKind.PANE
    assert by_id[f"{prefix}.glazing"].reachable is False
    assert {
        f"{prefix}.frame.west",
        f"{prefix}.frame.east",
        f"{prefix}.frame.top",
    } <= set(by_id)
