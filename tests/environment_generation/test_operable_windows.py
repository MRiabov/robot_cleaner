"""O4 generated operating sections, limits, and attached hardware."""

import pytest
from pydantic import ValidationError

from robot_cleaner.simulation.environment.residential.generation.architecture.operable_windows import (
    operable_motion_frame_geometries,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.features.glazing.operable_window_models import (
    WindowHingeEdge,
    WindowOperatingStyle,
)
from robot_cleaner.simulation.scene.features.house_structure.models import BoxGeometry
from robot_cleaner.simulation.scene.infrastructure.materials import SurfaceMaterial
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectKind


@pytest.fixture
def operable_scene() -> ResidentialSceneSpec:
    return ResidentialSceneGenerator().generate(801, "dublin-operable-windows")


def test_o4_open_sections_substitute_closed_panes_and_keep_real_hardware(
    operable_scene: ResidentialSceneSpec,
) -> None:
    by_id = {item.semantic_id: item for item in operable_scene.objects}
    states = operable_scene.operable_window_states

    assert {state.style for state in states} == set(WindowOperatingStyle)
    assert len(states) == 3
    side_hung = next(
        state
        for state in states
        if state.style is WindowOperatingStyle.SIDE_HUNG_CASEMENT
    )
    top_hung = next(
        state for state in states if state.style is WindowOperatingStyle.TOP_HUNG_AWNING
    )
    vertical_sash = next(
        state
        for state in states
        if state.style is WindowOperatingStyle.VERTICAL_SLIDING_SASH
    )
    assert side_hung.pane_id == "house.window.front.left.pane.column.1"
    assert side_hung.hinge_edge is WindowHingeEdge.RIGHT
    assert top_hung.pane_id == "house.window.front.left.pane"
    assert vertical_sash.pane_id == "house.window.front.upper.centre.pane"
    for state in states:
        assert (
            sum(item.semantic_id == state.pane_id for item in operable_scene.objects)
            == 1
        )
        pane = by_id[state.pane_id]
        assert pane.kind is SceneObjectKind.PANE
        assert {"open-state", "operable-leaf", "do-not-clean"} <= set(pane.tags)
        assert state.pane_id not in operable_scene.task_truth.target_pane_ids
        assert state.pane_id not in {
            surface.pane_id for surface in operable_scene.pane_surfaces
        }
        assert len(state.hardware_ids) == 2
        assert all(
            by_id[hardware_id].protected
            and by_id[hardware_id].material is SurfaceMaterial.METAL
            for hardware_id in state.hardware_ids
        )


def test_o4_hinged_sections_never_exceed_ninety_degrees_and_move_their_stays(
    operable_scene: ResidentialSceneSpec,
) -> None:
    by_id = {item.semantic_id: item for item in operable_scene.objects}
    hinged = tuple(
        state
        for state in operable_scene.operable_window_states
        if state.style is not WindowOperatingStyle.VERTICAL_SLIDING_SASH
    )

    assert len(hinged) == 2
    assert all(
        state.opening_angle_deg is not None
        and state.maximum_opening_angle_deg is not None
        and 0.0 < state.opening_angle_deg <= state.maximum_opening_angle_deg <= 90.0
        for state in hinged
    )

    fixed_frame_front_y_m = by_id[
        "house.window.front.left.frame.top"
    ].geometry.world_bounds.minimum.y_m
    for state in hinged:
        moving_ids = {
            state.pane_id,
            *(
                item.semantic_id
                for item in operable_scene.objects
                if item.semantic_id.startswith(f"{state.pane_id}.sash-frame.")
            ),
        }
        assert all(
            by_id[semantic_id].geometry.world_bounds.maximum.y_m < fixed_frame_front_y_m
            for semantic_id in moving_ids
        )
        rebate_ids = {
            f"{state.pane_id}.closed-rebate.{edge}"
            for edge in ("west", "east", "bottom", "top")
        }
        assert rebate_ids <= set(by_id)
        assert all(
            "closed-sash-rebate" in by_id[semantic_id].tags
            and by_id[semantic_id].geometry.world_bounds.maximum.y_m
            < fixed_frame_front_y_m
            for semantic_id in rebate_ids
        )
    assert all(
        "opening-restrictor" in by_id[hardware_id].tags
        for state in hinged
        for hardware_id in state.hardware_ids
    )
    assert all(
        isinstance(by_id[state.pane_id].geometry, BoxGeometry)
        and (
            by_id[state.pane_id].geometry.yaw_deg != 0.0
            or by_id[state.pane_id].geometry.roll_deg != 0.0
        )
        for state in hinged
    )


def test_o4_vertical_sash_moves_in_tracks_without_becoming_a_rotated_panel(
    operable_scene: ResidentialSceneSpec,
) -> None:
    by_id = {item.semantic_id: item for item in operable_scene.objects}
    state = next(
        item
        for item in operable_scene.operable_window_states
        if item.style is WindowOperatingStyle.VERTICAL_SLIDING_SASH
    )
    leaf = by_id[state.pane_id].geometry

    assert isinstance(leaf, BoxGeometry)
    assert leaf.roll_deg == leaf.pitch_deg == leaf.yaw_deg == 0.0
    assert state.travel_m == pytest.approx(0.28)
    assert state.maximum_travel_m == pytest.approx(0.36)
    assert all(
        "sash-balance-channel" in by_id[hardware_id].tags
        for hardware_id in state.hardware_ids
    )


def test_o4_operable_state_rejects_missing_hardware_reference(
    operable_scene: ResidentialSceneSpec,
) -> None:
    missing_id = operable_scene.operable_window_states[0].hardware_ids[0]
    payload = operable_scene.model_dump()
    payload["objects"] = tuple(
        item for item in payload["objects"] if item["semantic_id"] != missing_id
    )

    with pytest.raises(ValidationError, match="O4_OPERABLE_STATE_UNKNOWN_HARDWARE"):
        ResidentialSceneSpec.model_validate(payload)


def test_o4_motion_frames_start_closed_end_at_scene_truth_and_never_clip_frame(
    operable_scene: ResidentialSceneSpec,
) -> None:
    by_id = {item.semantic_id: item for item in operable_scene.objects}
    fixed_frame_front_y_m = by_id[
        "house.window.front.left.frame.top"
    ].geometry.world_bounds.minimum.y_m
    final = operable_motion_frame_geometries(
        operable_scene.objects, operable_scene.operable_window_states, 1.0
    )

    assert all(
        geometry == by_id[semantic_id].geometry
        for semantic_id, geometry in final.items()
    )
    for progress in (0.0, 0.25, 0.5, 0.75, 1.0):
        frame = operable_motion_frame_geometries(
            operable_scene.objects, operable_scene.operable_window_states, progress
        )
        for state in operable_scene.operable_window_states:
            leaf = frame[state.pane_id]
            if state.style is WindowOperatingStyle.VERTICAL_SLIDING_SASH:
                assert leaf.roll_deg == leaf.pitch_deg == leaf.yaw_deg == 0.0
                continue
            moving = {
                semantic_id: geometry
                for semantic_id, geometry in frame.items()
                if semantic_id == state.pane_id
                or semantic_id.startswith(f"{state.pane_id}.sash-frame.")
            }
            assert all(
                geometry.world_bounds.maximum.y_m < fixed_frame_front_y_m
                for geometry in moving.values()
            )

    closed = operable_motion_frame_geometries(
        operable_scene.objects, operable_scene.operable_window_states, 0.0
    )
    assert all(
        closed[state.pane_id].roll_deg == closed[state.pane_id].yaw_deg == 0.0
        for state in operable_scene.operable_window_states
    )


def test_o4_motion_frame_rejects_invalid_progress(
    operable_scene: ResidentialSceneSpec,
) -> None:
    with pytest.raises(ValueError, match="O4_OPERABLE_MOTION_PROGRESS_OUT_OF_RANGE"):
        operable_motion_frame_geometries(
            operable_scene.objects, operable_scene.operable_window_states, 1.01
        )


def test_o4_motion_frame_can_isolate_one_operating_section(
    operable_scene: ResidentialSceneSpec,
) -> None:
    states = operable_scene.operable_window_states

    for active_state in states:
        frame = operable_motion_frame_geometries(
            operable_scene.objects, (active_state,), 0.5
        )

        assert active_state.pane_id in frame
        assert not {state.pane_id for state in states if state != active_state} & set(
            frame
        )
