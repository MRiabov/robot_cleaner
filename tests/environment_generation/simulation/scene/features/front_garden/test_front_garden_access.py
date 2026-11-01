"""O5 front-garden geometry, ownership, and failure coverage."""

from __future__ import annotations

import pytest

from robot_cleaner.simulation.scene.features.front_garden.operable_gates import (
    operable_gate_motion_frame_geometries,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.validation.models import (
    SceneValidationReason,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import SceneObjectType


def test_o5_scene_contains_complete_recognizable_front_access_assemblies() -> None:
    dublin = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    tralee = ResidentialSceneGenerator().generate(0, "tralee-reference-07")
    by_id = {item.semantic_id: item for item in dublin.objects}
    tralee_by_id = {item.semantic_id: item for item in tralee.objects}

    assert {
        "garden.lawn.front",
        "garden.bed.edging.front",
        "garden.bed.edging.rear",
        "access.front-gate",
        "access.front-gate.post.1",
        "access.front-gate.handle",
        "access.front-gate.hinge-strap.1",
        "access.front-gate.frame.rail.middle",
        "access.side-gate",
        "access.side-gate.post.1",
        "access.side-gate.handle",
        "access.side-gate.fixed-panel",
        "access.side-gate.frame.stile.west",
        "access.entrance.landing",
        "access.entrance.railing.west.top",
        "garden.lightwell.floor",
        "garden.lightwell.grate.3",
        "garden.planter.front.west",
    } <= set(by_id)
    assert {
        "access.driveway-gate.opening-panel.west",
        "access.driveway-gate.opening-panel.east",
        "access.driveway-gate.post.west",
        "access.driveway-gate.opening-panel.west.bar.01",
    } <= set(tralee_by_id)
    assert by_id["garden.lawn.front"].scene_object_type is SceneObjectType.LAWN
    assert (
        by_id["access.entrance.railing.west.top"].scene_object_type
        is SceneObjectType.RAILING
    )
    assert by_id["garden.lightwell.floor"].protected
    for gate_id in ("access.front-gate", "access.side-gate"):
        gate = by_id[gate_id].geometry.world_frame_bounds
        handle = by_id[f"{gate_id}.handle"].geometry.world_frame_bounds
        straps = (
            by_id[f"{gate_id}.hinge-strap.{index}"].geometry.world_frame_bounds
            for index in (1, 2)
        )
        assert handle.minimum.z_m > gate.minimum.z_m + 0.20
        assert all(strap.minimum.z_m > gate.minimum.z_m + 0.20 for strap in straps)
    if by_id["job_site_edge.front-wall"].scene_object_type is SceneObjectType.WALL:
        assert "job_site_edge.front-wall.coping" in by_id
    else:
        assert "job_site_edge.front-wall.coping" not in by_id


def test_o5_gate_variants_keep_distinct_hinged_front_and_side_gates() -> None:
    # One recorded scene per deterministic topology variant exercises the
    # complete assembly contract without redundantly rebuilding 30 houses.
    variant_seeds = (0, 1, 4)  # WIDE, SIDE, FRONT
    scenes = tuple(
        ResidentialSceneGenerator().generate(
            seed, "dublin-mixed-lawn-drive-row", frontage_grade_deg=0.0
        )
        for seed in variant_seeds
    )
    widths_by_variant: dict[str, set[float]] = {}
    gated_scene_count = 0
    for scene in scenes:
        assert scene.topology is not None
        by_id = {item.semantic_id: item for item in scene.objects}
        front_gate = by_id["access.front-gate"]
        widths_by_variant.setdefault(scene.topology.gate_variant, set()).add(
            front_gate.geometry.size_x_m
        )

        assert {"front-pedestrian-gate", "operable-hinged"} <= set(front_gate.tags)
        side_gate = by_id.get("access.side-gate")
        if side_gate is None:
            assert scene.access_plan.backyard_accesses == ()
            continue
        gated_scene_count += 1
        side_passage = by_id["access.side-passage"]
        assert {"side-passage-gate", "operable-hinged"} <= set(side_gate.tags)
        assert front_gate.geometry.size_y_m == pytest.approx(0.12)
        assert side_gate.geometry.size_y_m == pytest.approx(0.12)
        run_state = next(
            run_state
            for run_state in scene.operable_gate_states
            if run_state.gate_id == side_gate.semantic_id
        )
        closed_gate = operable_gate_motion_frame_geometries(
            scene.objects, run_state, 0.0
        )[run_state.gate_id].world_frame_bounds
        passage_bounds = side_passage.geometry.world_frame_bounds
        assert closed_gate.minimum.x_m < passage_bounds.maximum.x_m
        assert closed_gate.maximum.x_m > passage_bounds.minimum.x_m
        driveway = by_id.get("terrain.driveway")
        if driveway is not None:
            assert not front_gate.geometry.overlaps_xy(driveway.geometry)

    assert gated_scene_count > 0
    assert set(widths_by_variant) == {"SIDE", "FRONT", "WIDE"}
    assert widths_by_variant == {
        "SIDE": {0.95},
        "FRONT": {1.05},
        "WIDE": {1.10},
    }


def test_o5_side_gate_has_bounded_hinge_motion_for_the_complete_leaf() -> None:
    scene = ResidentialSceneGenerator().generate(1, "dublin-mixed-lawn-drive-row")
    run_state = scene.operable_gate_states[0]
    by_id = {item.semantic_id: item for item in scene.objects}
    closed = operable_gate_motion_frame_geometries(scene.objects, run_state, 0.0)
    opened = operable_gate_motion_frame_geometries(scene.objects, run_state, 1.0)

    assert run_state.gate_id == "access.side-gate"
    assert run_state.opening_angle_deg == pytest.approx(78.0)
    assert run_state.maximum_opening_angle_deg == pytest.approx(90.0)
    assert {
        "access.side-gate",
        "access.side-gate.handle",
        "access.side-gate.hinge-strap.1",
    } <= set(run_state.moving_member_ids)
    assert "access.side-gate.post.1" not in run_state.moving_member_ids
    assert closed[run_state.gate_id].yaw_deg == pytest.approx(0.0)
    assert abs(opened[run_state.gate_id].yaw_deg) == pytest.approx(90.0)
    assert opened[run_state.gate_id].center_y_m > closed[run_state.gate_id].center_y_m
    assert "gate-position:open" in by_id[run_state.gate_id].tags
    assert "opening-angle-deg:78.0" in by_id[run_state.gate_id].tags


def test_o5_narrowed_path_still_closes_the_physical_side_passage() -> None:
    """A narrowed path must not turn its open gate into a freestanding leaf."""
    scene = ResidentialSceneGenerator().generate(
        100005,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=0.1,
    )
    assert scene.topology is not None
    by_id = {item.semantic_id: item for item in scene.objects}
    house = by_id["house.main"].geometry.world_frame_bounds
    passage = by_id["access.side-passage"].geometry.world_frame_bounds
    infill = by_id["access.side-gate.fixed-panel"].geometry.world_frame_bounds
    run_state = next(
        run_state
        for run_state in scene.operable_gate_states
        if run_state.gate_id == "access.side-gate"
    )
    closed = operable_gate_motion_frame_geometries(scene.objects, run_state, 0.0)[
        run_state.gate_id
    ].world_frame_bounds

    assert passage.maximum.x_m - passage.minimum.x_m == pytest.approx(1.25)
    assert closed.minimum.x_m == pytest.approx(house.maximum.x_m + 0.15)
    assert infill.minimum.x_m == pytest.approx(closed.maximum.x_m)
    assert infill.maximum.x_m == pytest.approx(
        scene.topology.lot_origin.x_m + scene.topology.lot_width_m - 0.15
    )
    assert infill.maximum.x_m - infill.minimum.x_m > 1.0


def test_o5_boundary_heights_vary_within_reference_family_ranges() -> None:
    scenes = tuple(
        ResidentialSceneGenerator().generate(
            seed, "dublin-mixed-lawn-drive-row", frontage_grade_deg=0.0
        )
        for seed in range(30)
    )
    frontage_heights: set[float] = set()
    side_heights: set[float] = set()
    for scene in scenes:
        assert scene.topology is not None
        by_id = {item.semantic_id: item for item in scene.objects}
        height_m = by_id["job_site_edge.front-wall"].geometry.size_z_m
        assert 0.55 <= height_m <= 0.90
        frontage_heights.add(height_m)
        side_heights.add(by_id["job_site_edge.west.front-wall"].geometry.size_z_m)

    assert len(frontage_heights) > 1
    assert len(side_heights) > 1
    assert all(1.45 <= height_m <= 1.90 for height_m in side_heights)


def test_o5_side_walls_are_continuous_and_extend_to_the_scene_datum() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-mixed-lawn-drive-row")
    by_id = {item.semantic_id: item for item in scene.objects}
    front = by_id["job_site_edge.west.front-wall"].geometry.world_frame_bounds
    rear = by_id["job_site_edge.west.rear-wall"].geometry.world_frame_bounds

    assert front.maximum.y_m == pytest.approx(rear.minimum.y_m)
    assert front.maximum.z_m == pytest.approx(rear.maximum.z_m)
    assert front.minimum.z_m <= 0.0
    assert rear.minimum.z_m <= 0.0


def test_o5_frontage_gates_and_boundaries_share_one_opening_plane() -> None:
    scene = ResidentialSceneGenerator().generate(0, "tralee-reference-07")
    by_id = {item.semantic_id: item for item in scene.objects}
    front_gate = by_id["access.front-gate"].geometry
    front_wall = by_id["job_site_edge.front-wall"].geometry
    driveway_west = by_id["access.driveway-gate.opening-panel.west"].geometry
    driveway_east = by_id["access.driveway-gate.opening-panel.east"].geometry
    front_west_post = by_id["access.front-gate.post.1"].geometry.world_frame_bounds
    front_east_post = by_id["access.front-gate.post.2"].geometry.world_frame_bounds

    assert front_wall.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_west.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_east.center_y_m == pytest.approx(front_gate.center_y_m)
    assert driveway_east.world_frame_bounds.maximum.x_m == pytest.approx(
        front_west_post.minimum.x_m
    )
    assert front_gate.world_frame_bounds.minimum.x_m == pytest.approx(
        front_west_post.maximum.x_m
    )
    assert front_gate.world_frame_bounds.maximum.x_m == pytest.approx(
        front_east_post.minimum.x_m
    )
    assert front_wall.world_frame_bounds.minimum.x_m == pytest.approx(
        front_east_post.maximum.x_m
    )
    for opening_panel in (driveway_west, driveway_east):
        assert opening_panel.world_frame_bounds.minimum.z_m == pytest.approx(
            front_gate.world_frame_bounds.minimum.z_m
        )


@pytest.mark.parametrize(
    "profile_id",
    (
        "dublin-mixed-lawn-drive-row",
        "tralee-reference-07",
        "tralee-reference-12",
    ),
)
def test_o5_vehicle_capable_driveways_always_have_a_complete_car_gate(
    profile_id: str,
) -> None:
    for seed in range(12):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        assert scene.topology is not None
        by_id = {item.semantic_id: item for item in scene.objects}
        driveway = by_id.get("terrain.driveway")
        if scene.topology.drive_variant == "NONE":
            assert driveway is None
            assert not any(
                semantic_id.startswith("access.driveway-gate") for semantic_id in by_id
            )
            continue

        assert driveway is not None
        vehicle = by_id["vehicle.property-owner"]
        west = by_id["access.driveway-gate.opening-panel.west"]
        east = by_id["access.driveway-gate.opening-panel.east"]
        assert driveway.geometry.size_x_m >= vehicle.geometry.size_x_m + 0.40
        assert west.geometry.world_frame_bounds.minimum.x_m <= (
            driveway.geometry.world_frame_bounds.minimum.x_m + 1.0e-9
        )
        assert east.geometry.world_frame_bounds.maximum.x_m >= (
            driveway.geometry.world_frame_bounds.maximum.x_m - 1.0e-9
        )
        assert {
            "driveway-vehicle-gate",
            "operable-hinged",
            "paired-opening-panel",
        } <= set(west.tags)
        assert {
            "driveway-vehicle-gate",
            "operable-hinged",
            "paired-opening-panel",
        } <= set(east.tags)
        assert all(
            not hedge.geometry.overlaps_xy(west.geometry)
            and not hedge.geometry.overlaps_xy(east.geometry)
            for hedge in scene.objects
            if "neighbour-job_site_edge" in hedge.tags
        )


def test_o5_vehicle_and_windows_clear_the_raised_entry_stair() -> None:
    scene = ResidentialSceneGenerator().generate(0, "dublin-raised-basement-terrace")
    assert scene.topology is not None
    by_id = {item.semantic_id: item for item in scene.objects}
    vehicle = by_id["vehicle.property-owner"].geometry.world_frame_bounds
    stair = by_id["house.entry.extension.tread.01"].geometry.world_frame_bounds
    left_window = by_id[
        "house.window.front.left.frame.bottom"
    ].geometry.world_frame_bounds
    right_window = by_id[
        "house.window.front.right.frame.bottom"
    ].geometry.world_frame_bounds
    window_centres = (
        (left_window.minimum.x_m + left_window.maximum.x_m) / 2.0,
        (right_window.minimum.x_m + right_window.maximum.x_m) / 2.0,
    )
    house_centre_x_m = by_id["house.main"].geometry.center_x_m

    assert vehicle.maximum.x_m <= stair.minimum.x_m - 0.50
    assert "street-parking" in by_id["vehicle.property-owner"].tags
    assert vehicle.maximum.y_m < scene.topology.lot_origin.y_m
    assert len(window_centres) == 2
    assert abs(sum(window_centres) / 2.0 - house_centre_x_m) <= 0.35
    assert left_window.maximum.x_m < stair.minimum.x_m
    assert right_window.minimum.x_m > stair.maximum.x_m


def test_o5_reference_profiles_preserve_coherent_irish_gate_families() -> None:
    dublin = ResidentialSceneGenerator().generate(0, "dublin-reference-06")
    tralee = ResidentialSceneGenerator().generate(0, "tralee-reference-07")
    dublin_by_id = {item.semantic_id: item for item in dublin.objects}
    tralee_by_id = {item.semantic_id: item for item in tralee.objects}

    assert dublin.topology is not None
    assert dublin.topology.drive_variant == "NONE"
    assert "terrain.driveway" not in dublin_by_id
    assert not any(
        semantic_id.startswith("access.driveway-gate") for semantic_id in dublin_by_id
    )
    assert (
        "frontage-style:dublin-iron-terrace" in dublin_by_id["access.front-gate"].tags
    )
    assert "open-bar-opening-panel" in dublin_by_id["access.front-gate"].tags
    assert dublin_by_id["access.front-gate"].geometry.size_z_m == pytest.approx(0.10)
    dublin_gate_height_m = float(
        next(
            tag.removeprefix("gate-opening-panel-height-m:")
            for tag in dublin_by_id["access.front-gate"].tags
            if tag.startswith("gate-opening-panel-height-m:")
        )
    )
    assert 1.12 <= dublin_gate_height_m <= 1.34
    assert (
        len(
            [
                semantic_id
                for semantic_id in dublin_by_id
                if semantic_id.startswith("access.front-gate.bar.")
            ]
        )
        >= 3
    )
    assert "iron-railing-plinth" in dublin_by_id["job_site_edge.front-wall"].tags

    assert tralee.topology is not None
    assert tralee.topology.drive_variant == "SINGLE"
    assert "terrain.driveway" in tralee_by_id
    assert (
        "frontage-style:tralee-rendered-drive"
        in tralee_by_id["access.driveway-gate.opening-panel.west"].tags
    )
    assert tralee_by_id[
        "access.driveway-gate.opening-panel.west"
    ].geometry.size_z_m == (pytest.approx(0.10))
    tralee_gate_height_m = float(
        next(
            tag.removeprefix("gate-opening-panel-height-m:")
            for tag in tralee_by_id["access.driveway-gate.opening-panel.west"].tags
            if tag.startswith("gate-opening-panel-height-m:")
        )
    )
    assert 1.12 <= tralee_gate_height_m <= 1.38
    assert (
        tralee_by_id["job_site_edge.front-wall"].material
        is MountingSurfaceMaterial.RENDER
    )
    assert "recessed-timber-side-door" in tralee_by_id["access.side-gate"].tags
    assert tralee_by_id["access.side-gate.fixed-panel"].material == (
        tralee_by_id["access.side-gate"].material
    )


def test_o5_reference_family_varies_frontage_without_breaking_compatibility() -> None:
    scenes = tuple(
        ResidentialSceneGenerator().generate(seed, "dublin-reference-06")
        for seed in range(12)
    )
    gate_heights: set[str] = set()
    gate_patterns: set[str] = set()
    railing_heights: set[float] = set()
    side_gate_heights: set[float] = set()
    for scene in scenes:
        assert scene.topology is not None
        assert scene.topology.drive_variant == "NONE"
        by_id = {item.semantic_id: item for item in scene.objects}
        gate = by_id["access.front-gate"]
        gate_heights.update(
            tag for tag in gate.tags if tag.startswith("gate-opening-panel-height-m:")
        )
        gate_patterns.update(
            tag for tag in gate.tags if tag.startswith("gate-opening-panel-pattern:")
        )
        railing = by_id["job_site_edge.front-wall.railing.bar.01"].geometry
        railing_heights.add(railing.size_z_m)
        gate_height_m = float(
            next(
                tag.removeprefix("gate-opening-panel-height-m:")
                for tag in gate.tags
                if tag.startswith("gate-opening-panel-height-m:")
            )
        )
        assert railing.world_frame_bounds.maximum.z_m == pytest.approx(
            gate.geometry.world_frame_bounds.minimum.z_m + gate_height_m + 0.20
        )
        side_gate_heights.add(by_id["access.side-gate"].geometry.size_z_m)
        assert (
            "job-site-edge-family:low-masonry-iron"
            in by_id["job_site_edge.front-wall"].tags
        )
        assert "pier-family:slim-metal-post" in gate.tags
        assert "opening-arrangement:pedestrian-only" in gate.tags

    assert len(gate_heights) >= 4
    assert gate_patterns == {
        "gate-opening-panel-pattern:plain-vertical",
        "gate-opening-panel-pattern:diamond-braced",
    }
    assert len(railing_heights) >= 4
    assert len(side_gate_heights) >= 4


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
        "garden.planter.front.west" in item.involved_ids
        for item in report.validation_results
    )


def test_o5_a_graded_frontage_grounds_the_front_gate_on_its_footpath() -> None:
    """A boundary gate follows the pedestrian grade, not the road's outer edge."""
    scene = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    by_id = {item.semantic_id: item for item in scene.objects}
    footpath_top_m = max(
        item.geometry.world_frame_bounds.maximum.z_m
        for item in scene.objects
        if item.semantic_id.startswith("job_site.footpath")
    )

    for identifier in (
        "access.front-gate",
        "access.front-gate.post.1",
        "access.front-gate.post.2",
    ):
        bottom_m = by_id[identifier].geometry.world_frame_bounds.minimum.z_m
        assert bottom_m <= footpath_top_m + 0.01
        assert bottom_m >= footpath_top_m - 0.10


def test_o5_entrance_path_pavers_are_grounded_finish() -> None:
    """The paver course reaches the ground instead of hovering over it."""
    for seed, profile_id in (
        (435486148, "tralee-bungalow-estate"),
        (0, "dublin-raised-basement-terrace"),
    ):
        scene = ResidentialSceneGenerator().generate(seed, profile_id)
        pavers = tuple(
            item
            for item in scene.objects
            if item.semantic_id.startswith("access.entrance-path.paver.")
        )

        assert pavers
        for paver in pavers:
            bounds = paver.geometry.world_frame_bounds
            support_z_m = scene.terrain.height_at_m(
                paver.geometry.center_x_m, paver.geometry.center_y_m
            )
            assert bounds.minimum.z_m == pytest.approx(support_z_m, abs=0.02)
            assert bounds.maximum.z_m > support_z_m


def test_o5_party_wall_closes_the_frontage_at_the_shared_wall() -> None:
    """An attached house does not own the strip in front of its neighbour.

    The front wall and the side wall meet on the party line, so the garden
    closes at the shared wall instead of running across the adjoining house.
    """
    scene = ResidentialSceneGenerator().generate(2033054197, "dublin-reference-09")
    by_id = {item.semantic_id: item for item in scene.objects}
    assert scene.topology is not None
    house = by_id["house.main"].geometry.world_frame_bounds
    front = by_id["job_site_edge.front-wall.west"].geometry.world_frame_bounds
    side = by_id["job_site_edge.west.front-wall"].geometry.world_frame_bounds

    assert scene.topology.lot_origin.x_m == pytest.approx(house.minimum.x_m)
    assert front.minimum.x_m == pytest.approx(house.minimum.x_m + 0.12)
    assert side.minimum.x_m == pytest.approx(house.minimum.x_m)
    assert side.maximum.y_m == pytest.approx(house.minimum.y_m - 0.12)
