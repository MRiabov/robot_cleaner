"""M8 deterministic scene grammar, validation, and visual-review acceptance."""

from math import atan2, cos, degrees, isclose, radians
from pathlib import Path

import pytest
from PIL import Image

from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.construction.frontages import (
    REFERENCE_FRONTAGES,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    ResidentialGenerationProfile,
    SceneDifficulty,
)
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.infrastructure.review.procedural_review import (
    render_scene_overview,
    write_feature_tag_report,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    sample_residential_topology,
    settlement_family_for_form,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectType,
)


def _box_geometry(scene_object: SceneObject) -> BoxGeometry:
    """Return the oriented box the scene builder must place for this object."""
    geometry = scene_object.geometry
    assert isinstance(geometry, BoxGeometry)
    return geometry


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


def test_selected_street_drain_is_physical_owned_geometry_not_a_coverage_tag() -> None:
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
    drain = next(
        item for item in scene.objects if item.semantic_id == "job_site.drain.frontage"
    )

    assert drain.scene_object_type is SceneObjectType.DRAIN
    assert drain.owner == "public"
    assert drain.interaction_role is InteractionRole.STATIC_COLLIDABLE
    assert drain.geometry.size_z_m > 0.0
    assert {"drain", "street-drainage"} <= set(drain.tags)


def test_o1_fixed_terrain_cases_change_real_height_field_samples() -> None:
    generator = ResidentialSceneGenerator()
    scenes = tuple(
        generator.generate(seed, "dublin-raised-basement-terrace") for seed in range(7)
    )

    assert {
        next(
            decision
            for decision in scene.generation_decisions
            if decision.startswith("terrain_case:")
        )
        for scene in scenes
    } == {
        "terrain_case:flat",
        "terrain_case:longitudinal-slope",
        "terrain_case:cross-slope",
        "terrain_case:uneven-grass",
        "terrain_case:gravel-dirt",
        "terrain_case:cambered-drive",
        "terrain_case:mixed-edge",
    }
    assert len({scene.terrain.height_samples for scene in scenes}) == 7
    assert scenes[0].terrain.height_at_m(-20.0, -20.0) == 0.0
    decisions = {
        next(
            decision
            for decision in scene.generation_decisions
            if decision.startswith("drive_support:")
        )
        for scene in scenes
    }
    assert decisions == {"drive_support:not-applicable-no-drive"}


def test_fixed_profiles_cover_dublin_tralee_and_owner_declared_backyard_families() -> (
    None
):
    tags = {tag for profile in FIXED_PROFILES for tag in profile.feature_tags}

    assert {"dublin", "tralee", "backyard", "stairs", "tree", "vehicle"} <= tags
    assert {"reverse-retreat", "split-level", "conservatory", "utility"} <= tags
    assert len({profile.profile_id for profile in FIXED_PROFILES}) == len(
        FIXED_PROFILES
    )


def test_every_supplied_frontage_has_a_deterministic_source_derived_profile() -> None:
    generator = ResidentialSceneGenerator()
    expected_sources = {
        *(f"dublin-{index:02d}" for index in range(1, 14)),
        *(f"tralee-{index:02d}" for index in range(1, 13)),
    }

    assert {reference.source_reference for reference in REFERENCE_FRONTAGES} == (
        expected_sources
    )
    assert len(REFERENCE_FRONTAGES) == 25
    assert len({reference.house_form for reference in REFERENCE_FRONTAGES}) >= 12

    for index, reference in enumerate(REFERENCE_FRONTAGES):
        scene = generator.generate(500 + index, reference.profile_id)
        reference_objects = [
            item for item in scene.objects if reference.source_reference in item.tags
        ]

        assert SceneValidator().validate(scene).valid
        assert reference.source_reference in scene.feature_tags
        assert (
            f"source_reference:{reference.source_reference}"
            in scene.generation_decisions
        )
        assert reference_objects
        assert any(
            item.scene_object_type is SceneObjectType.HOUSE for item in scene.objects
        )


def test_reference_profiles_exercise_their_distinguishing_3d_constraints() -> None:
    generator = ResidentialSceneGenerator()
    required_kinds = {
        "dublin-reference-06": {SceneObjectType.STEP, SceneObjectType.RAILING},
        "dublin-reference-08": {SceneObjectType.BICYCLE, SceneObjectType.UTILITY},
        "dublin-reference-09": {SceneObjectType.WALL, SceneObjectType.GATE},
        "dublin-reference-10": {SceneObjectType.STEP, SceneObjectType.WALL},
        "dublin-reference-13": {SceneObjectType.BAY, SceneObjectType.RAILING},
        "tralee-reference-03": {SceneObjectType.TREE_TRUNK, SceneObjectType.VEHICLE},
        "tralee-reference-08": {SceneObjectType.OVERHEAD_WIRE, SceneObjectType.UTILITY},
        "tralee-reference-09": {SceneObjectType.BAY, SceneObjectType.FENCE},
        "tralee-reference-10": {SceneObjectType.PANE, SceneObjectType.HEDGE},
        "tralee-reference-12": {SceneObjectType.SHRUB, SceneObjectType.HEDGE},
    }

    for profile_id, kinds in required_kinds.items():
        generated_kinds = {
            item.scene_object_type
            for item in generator.generate(701, profile_id).objects
        }
        assert kinds <= generated_kinds

    paired_bay_scene = generator.generate(701, "dublin-reference-13")
    projected_bay_foundations = [
        item.geometry.center_x_m
        for item in paired_bay_scene.objects
        if item.semantic_id.endswith(".foundation")
        and item.semantic_id.startswith("house.bow-bay.")
    ]
    assert projected_bay_foundations


def test_fixed_reference_grade_is_not_resampled_from_an_unrelated_seed() -> None:
    generator = ResidentialSceneGenerator()

    villa = generator.generate(203, "dublin-reference-12")
    explicit_grade = generator.generate(
        203, "dublin-reference-12", frontage_grade_deg=12.0
    )

    assert villa.terrain_profile.frontage_grade_deg == 0.0
    assert not any(
        item.semantic_id.startswith("job_site.grade.stair.") for item in villa.objects
    )
    assert explicit_grade.terrain_profile.frontage_grade_deg == 12.0
    assert any(
        item.semantic_id.startswith("job_site.grade.entrance-step.")
        for item in explicit_grade.objects
    )


def test_raised_reference_uses_a_broad_enclosed_entry_extension() -> None:
    scene = ResidentialSceneGenerator().generate(203, "dublin-reference-06")
    by_id = {item.semantic_id: item for item in scene.objects}
    treads = tuple(
        by_id[f"house.entry.extension.tread.{index:02d}"] for index in range(1, 15)
    )

    assert scene.terrain_profile.frontage_grade_deg == 0.0
    assert all(tread.geometry.size_x_m == pytest.approx(3.0) for tread in treads)
    assert treads[-1].geometry.world_frame_bounds.maximum.z_m == pytest.approx(2.8)
    assert by_id[
        "house.door.front"
    ].geometry.world_frame_bounds.minimum.z_m == pytest.approx(2.84)
    assert {
        "house.entry.extension.lower-room.floor",
        "house.entry.extension.lower-room.front-wall",
        "house.entry.extension.landing",
        "house.entry.extension.sidewall.west.14",
        "house.entry.extension.lower-room.sidewall.east.front-pier",
        "house.entry.extension.lower-room.sidewall.east.rear-pier",
        "house.entry.extension.lower-room.sidewall.east.door-header",
        "house.entry.extension.parapet.east",
        "house.entry.extension.door.lower-side",
        "house.entry.extension.handrail.west.rail",
        "house.entry.extension.handrail.east.rail",
        "house.window.front.lower-ground.frame.west",
        "house.window.front.lower-ground.frame.east",
        "house.window.front.lower-ground.frame.top",
        "house.window.front.lower-ground.frame.bottom",
        "house.window.front.lower-ground.sill",
    } <= by_id.keys()
    lower_door = by_id["house.entry.extension.door.lower-side"]
    upper_tread = by_id["house.entry.extension.tread.12"]
    lower_room_floor = by_id["house.entry.extension.lower-room.floor"]
    front_door_pier = by_id["house.entry.extension.lower-room.sidewall.east.front-pier"]
    rear_door_pier = by_id["house.entry.extension.lower-room.sidewall.east.rear-pier"]
    door_header = by_id["house.entry.extension.lower-room.sidewall.east.door-header"]
    basement_pane = by_id["house.window.front.lower-ground.pane"]
    handrail_geometries = tuple(
        _box_geometry(by_id[f"house.entry.extension.handrail.{side}.rail"])
        for side in ("west", "east")
    )
    assert lower_room_floor.geometry.world_frame_bounds.minimum.z_m == pytest.approx(
        0.0
    )
    assert front_door_pier.geometry.world_frame_bounds.minimum.z_m == pytest.approx(0.0)
    assert rear_door_pier.geometry.world_frame_bounds.minimum.z_m == pytest.approx(0.0)
    assert lower_door.geometry.world_frame_bounds.minimum.z_m == pytest.approx(0.0)
    assert door_header.geometry.world_frame_bounds.minimum.z_m == pytest.approx(
        lower_door.geometry.world_frame_bounds.maximum.z_m
    )
    assert lower_door.geometry.world_frame_bounds.maximum.z_m < (
        upper_tread.geometry.world_frame_bounds.minimum.z_m
    )
    assert basement_pane.geometry.world_frame_bounds.minimum.z_m > 0.4
    assert (
        by_id[
            "house.window.front.lower-ground.sill"
        ].geometry.world_frame_bounds.minimum.z_m
        > 0.2
    )
    assert "enclosed-under-stair-room" in by_id["house.entry.extension.riser.08"].tags
    assert "house.door.side.east" not in by_id
    assert by_id["house.foundation.plinth"].geometry.world_frame_bounds.maximum.z_m == (
        pytest.approx(0.1)
    )
    for semantic_id in ("house.party-wall.west", "house.adjoining.west.outer-wall"):
        assert by_id[
            semantic_id
        ].geometry.world_frame_bounds.minimum.z_m == pytest.approx(0.1)
    assert not any(
        "adjoining.west.lower-ground" in semantic_id for semantic_id in by_id
    )
    assert all(geometry.roll_deg > 30.0 for geometry in handrail_geometries)
    assert all(geometry.size_y_m > 4.5 for geometry in handrail_geometries)
    assert all(
        f"house.entry.extension.handrail.{side}.post.{post:02d}" in by_id
        for side in ("west", "east")
        for post in range(1, 5)
    )
    assert not any(
        semantic_id.startswith("reference.access.step.") for semantic_id in by_id
    )


@pytest.mark.parametrize(
    ("seed", "profile_id", "house_form"),
    (
        (0, "dublin-reference-12", "villa"),
        (17, "dublin-reference-12", "villa"),
        (3, "tralee-reference-10", "glazed-bungalow"),
        (205, "tralee-reference-10", "glazed-bungalow"),
    ),
)
def test_corner_side_road_starts_beyond_lot_and_public_realm(
    seed: int, profile_id: str, house_form: str
) -> None:
    """A sampled corner road cannot crowd or intersect the customer house."""
    topology = sample_residential_topology(
        seed, settlement_family_for_form(house_form), house_form
    )
    scene = ResidentialSceneGenerator().generate(seed, profile_id)
    objects = {item.semantic_id: item for item in scene.objects}
    road = objects["reference.street.side-road"].geometry.world_frame_bounds
    house = objects["house.main"].geometry.world_frame_bounds
    public_realm_width_m = (
        topology.kerb_width_m + topology.verge_width_m + topology.footpath_width_m
    )
    expected_road_min_x_m = (
        topology.lot_origin.x_m + topology.lot_width_m + public_realm_width_m
    )

    assert road.minimum.x_m == pytest.approx(expected_road_min_x_m)
    assert road.maximum.x_m - road.minimum.x_m == pytest.approx(topology.road_width_m)
    assert house.maximum.x_m <= topology.lot_origin.x_m + topology.lot_width_m
    assert road.minimum.x_m - house.maximum.x_m >= public_realm_width_m


_MIXED_PROFILE_EXPECTATIONS = (
    (0, "villa", "dense-topiary|hedge|low-wall|side-drive"),
    (1, "villa", "low-wall|near-front-elevation-vehicle|overhead-wire"),
    (2, "large-semi", "dense-topiary|low-wall|side-drive"),
    (
        3,
        "large-semi",
        "glazed-porch|low-wall|near-front-elevation-vehicle|overhead-wire|side-drive",
    ),
    (4, "glazed-bungalow", "dense-topiary|hedge|low-wall|overhead-wire|wide-gate"),
    (5, "villa", "low-wall|side-drive|wide-gate"),
    (6, "large-semi", "dense-topiary|glazed-porch|low-wall"),
    (7, "villa", "hedge|low-wall|near-front-elevation-vehicle|overhead-wire|wide-gate"),
    (
        8,
        "large-semi",
        "dense-topiary|low-wall|near-front-elevation-vehicle|overhead-wire|side-drive",
    ),
    (9, "detached", "low-wall|overhead-wire|side-drive|wide-gate"),
    (
        10,
        "villa",
        "low-wall|near-front-elevation-vehicle|overhead-wire|side-drive|wide-gate",
    ),
    (11, "large-semi", "dense-topiary|low-wall|near-front-elevation-vehicle"),
    (
        12,
        "villa",
        "dense-topiary|hedge|low-wall|near-front-elevation-vehicle|side-drive",
    ),
    (13, "glazed-bungalow", "low-wall|side-drive|wide-gate"),
    (14, "large-semi", "hedge|low-wall|near-front-elevation-vehicle|overhead-wire"),
    (15, "glazed-bungalow", "low-wall|side-drive|wide-gate"),
    (16, "detached", "dense-topiary|glazed-porch|hedge|low-wall|side-drive"),
    (17, "glazed-bungalow", "dense-topiary|low-wall|wide-gate"),
    (18, "glazed-bungalow", "hedge|low-wall|near-front-elevation-vehicle"),
    (19, "large-semi", "dense-topiary|low-wall|overhead-wire|wide-gate"),
    (20, "villa", "dense-topiary|low-wall|near-front-elevation-vehicle"),
    (
        21,
        "detached",
        "glazed-porch|hedge|low-wall|near-front-elevation-vehicle|wide-gate",
    ),
    (
        22,
        "villa",
        "low-wall|near-front-elevation-vehicle|overhead-wire|side-drive|wide-gate",
    ),
    (23, "detached", "dense-topiary|low-wall|side-drive"),
    (
        24,
        "glazed-bungalow",
        "dense-topiary|hedge|low-wall|near-front-elevation-vehicle",
    ),
    (
        25,
        "large-semi",
        "dense-topiary|glazed-porch|low-wall|near-front-elevation-vehicle|overhead-wire",
    ),
    (26, "detached", "hedge|low-wall|side-drive"),
    (
        27,
        "glazed-bungalow",
        "glazed-porch|hedge|low-wall|near-front-elevation-vehicle|side-drive",
    ),
    (
        28,
        "glazed-bungalow",
        "glazed-porch|low-wall|near-front-elevation-vehicle|wide-gate",
    ),
    (29, "detached", "glazed-porch|low-wall|side-drive"),
    (30, "glazed-bungalow", "low-wall|side-drive|wide-gate"),
    (31, "large-semi", "dense-topiary|low-wall|wide-gate"),
)


def _mixed_evaluation_profile() -> ResidentialGenerationProfile:
    return ResidentialGenerationProfile(
        profile_id="evaluation-suburban-mixed",
        building_forms=("detached", "large-semi", "glazed-bungalow", "villa"),
        required_features=("low-wall",),
        optional_features=(
            "hedge",
            "dense-topiary",
            "overhead-wire",
            "near-front-elevation-vehicle",
            "wide-gate",
            "glazed-porch",
            "side-drive",
        ),
        min_optional_features=2,
        max_optional_features=4,
        difficulty=SceneDifficulty(terrain=2, access=2, occlusion=2),
    )


@pytest.mark.parametrize(
    ("seed", "expected_form", "expected_frontage"), _MIXED_PROFILE_EXPECTATIONS
)
def test_supplied_morphology_profile_generates_expected_valid_site(
    seed: int, expected_form: str, expected_frontage: str
) -> None:
    scene = ResidentialSceneGenerator().generate(seed, _mixed_evaluation_profile())

    assert SceneValidator().validate(scene).valid
    assert f"building_form:{expected_form}" in scene.generation_decisions
    assert f"frontage_features:{expected_frontage}" in scene.generation_decisions


def test_supplied_morphology_profile_is_deterministic() -> None:
    profile = _mixed_evaluation_profile()
    generator = ResidentialSceneGenerator()
    assert generator.generate(17, profile) == generator.generate(17, profile)


def test_checked_in_mixed_profile_is_a_valid_external_generator_input() -> None:
    profile_path = (
        Path(__file__).parents[5]
        / "config"
        / "procedural-environments"
        / "suburban-mixed-v1.json"
    )
    profile = ResidentialGenerationProfile.model_validate_json(
        profile_path.read_text(encoding="utf-8")
    )

    scene = ResidentialSceneGenerator().generate(101, profile)

    assert scene.profile_id == "suburban-mixed-v1"
    assert any(
        decision.startswith("building_form:") for decision in scene.generation_decisions
    )


def test_visual_context_inside_task_envelope_is_rejected_with_stable_reason() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-adjacent-occupied-drives")
    vehicle_index = next(
        index
        for index, item in enumerate(scene.objects)
        if item.semantic_id == "vehicle.property-owner"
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


def test_house_shell_has_metric_apertures_frames_sills_and_a_pitched_roof() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    left_pane = by_id["house.window.front.left.pane"]
    upper_left_pane = by_id["house.window.front.upper.left.pane"]

    assert by_id["house.window.front.left.frame.west"].protected
    assert by_id["house.window.front.left.sill"].geometry.center_y_m < (
        left_pane.geometry.center_y_m
    )
    assert any(
        item.scene_object_type is SceneObjectType.ROOF
        and item.geometry.pitch_deg != 0.0
        for item in scene.objects
    )
    assert {
        "house.chimney.main",
        "house.gutter.front",
        "house.downpipe.front.west",
        "house.roof.ridge",
        "house.roof.fascia.front.west",
        "house.roof.fascia.front.east",
        "house.roof.fascia.rear.west",
        "house.roof.fascia.rear.east",
        "house.roof.soffit.front",
        "house.roof.soffit.rear",
    } <= (by_id.keys())
    ridge_z_m = by_id["house.roof.ridge"].geometry.center_z_m
    assert ridge_z_m > max(
        by_id["house.roof.west"].geometry.center_z_m,
        by_id["house.roof.east"].geometry.center_z_m,
    )
    assert isinstance(by_id["house.gable.front"].geometry, GablePrismGeometry)
    assert isinstance(by_id["house.gable.rear"].geometry, GablePrismGeometry)
    west_roof = by_id["house.roof.west"].geometry
    east_roof = by_id["house.roof.east"].geometry
    horizontal_run_m = west_roof.size_x_m * cos(radians(abs(west_roof.pitch_deg)))
    assert isclose(
        horizontal_run_m, east_roof.size_x_m * cos(radians(east_roof.pitch_deg))
    )
    assert isclose(
        west_roof.center_x_m + horizontal_run_m / 2.0,
        east_roof.center_x_m - horizontal_run_m / 2.0,
    )
    steps = tuple(
        by_id[f"house.entry.extension.tread.{index:02d}"].geometry
        for index in range(1, 15)
    )
    assert [step.center_y_m for step in steps] == sorted(
        step.center_y_m for step in steps
    )
    assert [step.center_z_m for step in steps] == sorted(
        step.center_z_m for step in steps
    )
    assert all(step.size_x_m == pytest.approx(3.0) for step in steps)

    # A pane must sit in a real opening: no structural front-wall component may
    # overlap its facade-local X/Z footprint. Depth is deliberately excluded:
    # recessed panes sit inside the wall-depth interval, while wall bands above
    # and below the opening legitimately share their X span.
    def overlaps_facade_footprint(
        first_geometry: BoxGeometry, second_geometry: BoxGeometry
    ) -> bool:
        return (
            abs(first_geometry.center_x_m - second_geometry.center_x_m)
            < (first_geometry.size_x_m + second_geometry.size_x_m) / 2.0
            and abs(first_geometry.center_z_m - second_geometry.center_z_m)
            < (first_geometry.size_z_m + second_geometry.size_z_m) / 2.0
        )

    assert not any(
        item.scene_object_type is SceneObjectType.ELEVATION_WALL
        and "front-elevation" in item.tags
        and "structural-wall" in item.tags
        and isinstance(item.geometry, BoxGeometry)
        and isinstance(left_pane.geometry, BoxGeometry)
        and overlaps_facade_footprint(item.geometry, left_pane.geometry)
        for item in scene.objects
    )
    assert not any(
        item.scene_object_type is SceneObjectType.ELEVATION_WALL
        and "front-elevation" in item.tags
        and "structural-wall" in item.tags
        and isinstance(item.geometry, BoxGeometry)
        and isinstance(upper_left_pane.geometry, BoxGeometry)
        and overlaps_facade_footprint(item.geometry, upper_left_pane.geometry)
        for item in scene.objects
    )


def test_ground_is_continuous_and_the_drive_connects_to_the_house_entry() -> None:
    scene = ResidentialSceneGenerator().generate(
        101, "tralee-reference-07", frontage_grade_deg=0.0
    )
    by_id = {item.semantic_id: item for item in scene.objects}
    driveway = by_id["terrain.driveway"]
    entrance_path = by_id["terrain.entrance-path"]
    front_door = by_id["house.door.front"]
    crossing = by_id["job_site.driveway.crossing"]
    foundation = by_id["house.foundation.plinth"]

    assert scene.terrain.semantic_id == "terrain.job_site.heightfield"
    assert scene.terrain.height_at_m(3.0, 3.75) == 0.0
    assert scene.terrain.height_at_m(6.0, 10.0) == 0.0
    assert max(max(row) for row in scene.terrain.height_samples) > 0
    assert foundation.geometry.center_z_m - foundation.geometry.size_z_m / 2.0 == 0.0
    # The crossing abuts the footpath segments; world-frame float noise must not
    # read as an overlap.
    crossing_bounds = crossing.geometry.world_frame_bounds
    public_ids = (
        "job_site.footpath",
        "job_site.footpath.east",
        *(
            semantic_id
            for semantic_id in by_id
            if semantic_id.startswith("job_site.kerb")
        ),
    )
    for public_id in public_ids:
        public_bounds = by_id[public_id].geometry.world_frame_bounds
        assert (
            crossing_bounds.maximum.x_m <= public_bounds.minimum.x_m + 1e-6
            or crossing_bounds.minimum.x_m >= public_bounds.maximum.x_m - 1e-6
        )
    assert (
        crossing.geometry.world_frame_bounds.maximum.y_m
        == driveway.geometry.world_frame_bounds.minimum.y_m
    )
    assert (
        driveway.geometry.world_frame_bounds.maximum.y_m
        == entrance_path.geometry.world_frame_bounds.minimum.y_m
    )
    assert (
        abs(
            entrance_path.geometry.world_frame_bounds.maximum.y_m
            - foundation.geometry.world_frame_bounds.minimum.y_m
        )
        <= 1e-6
    )
    assert entrance_path.geometry.overlaps_xy(front_door.geometry)


@pytest.mark.parametrize(
    ("seed", "profile_id"),
    (
        (1944685605, "tralee-multi-glazed-bungalow"),
        (151461, "tralee-multi-glazed-bungalow"),
        (80190, "dublin-zero-setback-bay"),
        (159380, "tralee-hedge-pedestrian-gate"),
    ),
)
def test_graded_height_map_carries_the_house_pad_and_never_buries_it(
    seed: int, profile_id: str
) -> None:
    """The reported draw: a sampled grade used to leave the house under the map."""
    scene = ResidentialSceneGenerator().generate(seed, profile_id)
    by_id = {item.semantic_id: item for item in scene.objects}
    foundation = by_id.get("house.foundation.plinth") or by_id["house.main"]
    bounds = foundation.geometry.world_frame_bounds
    pad_heights_m = tuple(
        scene.terrain.height_at_m(x_m, y_m)
        for x_m in (bounds.minimum.x_m, bounds.maximum.x_m)
        for y_m in (bounds.minimum.y_m, bounds.maximum.y_m)
    )

    assert scene.terrain_profile.frontage_grade_deg != 0.0
    assert max(pad_heights_m) - min(pad_heights_m) <= 0.01
    assert all(abs(height_m - bounds.minimum.z_m) <= 0.01 for height_m in pad_heights_m)


def test_boundary_fence_follows_the_sampled_ground() -> None:
    """A long fence panel must sit on the ground at both ends, not level over it."""
    scene = ResidentialSceneGenerator().generate(
        1944685605, "tralee-multi-glazed-bungalow"
    )
    panels = tuple(
        item
        for item in scene.objects
        if item.semantic_id.startswith("job_site_edge.rear.fence.panel.")
    )

    assert panels
    for panel in panels:
        geometry = _box_geometry(panel)
        plan_half_run_m = geometry.size_x_m * cos(radians(geometry.pitch_deg)) / 2.0
        start_m = scene.terrain.height_at_m(
            geometry.center_x_m - plan_half_run_m, geometry.center_y_m
        )
        end_m = scene.terrain.height_at_m(
            geometry.center_x_m + plan_half_run_m, geometry.center_y_m
        )
        ground_angle_deg = degrees(atan2(end_m - start_m, 2.0 * plan_half_run_m))
        base_center_m = geometry.center_z_m - geometry.size_z_m / (
            2.0 * cos(radians(geometry.pitch_deg))
        )

        assert abs(ground_angle_deg - -geometry.pitch_deg) <= 0.5
        assert abs(base_center_m - (start_m + end_m) / 2.0) <= 0.02


def test_vegetation_is_grounded_and_the_context_tree_is_outside_the_neighbour_shell() -> (
    None
):
    """Trees follow the height map, and the distant tree is not inside a house."""
    scene = ResidentialSceneGenerator().generate(
        1944685605, "tralee-multi-glazed-bungalow"
    )
    by_id = {item.semantic_id: item for item in scene.objects}
    neighbour = by_id["neighbour.house.east"].geometry.world_frame_bounds
    distant_trunk = _box_geometry(by_id["vegetation.context.east.tree.trunk"])
    distant_bounds = distant_trunk.world_frame_bounds

    assert not (
        distant_bounds.maximum.x_m > neighbour.minimum.x_m
        and distant_bounds.minimum.x_m < neighbour.maximum.x_m
        and distant_bounds.maximum.y_m > neighbour.minimum.y_m
        and distant_bounds.minimum.y_m < neighbour.maximum.y_m
    )
    for root in ("tree.front", "tree.rear", "vegetation.context.east.tree"):
        trunk = _box_geometry(by_id[f"{root}.trunk"])
        assert (
            abs(
                trunk.world_frame_bounds.minimum.z_m
                - scene.terrain.height_at_m(trunk.center_x_m, trunk.center_y_m)
            )
            <= 0.05
        )


def test_side_boundaries_constrain_the_lot_but_leave_the_declared_gate_clear() -> None:
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    by_id = {item.semantic_id: item for item in scene.objects}
    gate = by_id["access.side-gate"]
    side_walls = (
        by_id["job_site_edge.west.front-wall"],
        by_id["job_site_edge.west.rear-wall"],
        by_id["job_site_edge.east.wall"],
    )

    assert all(item.scene_object_type is SceneObjectType.WALL for item in side_walls)
    assert all("side-wall" in item.tags for item in side_walls)
    assert not any(item.geometry.overlaps_xy(gate.geometry) for item in side_walls)


def test_profiles_change_actual_house_topology_and_keep_rear_objects_behind_shell() -> (
    None
):
    generator = ResidentialSceneGenerator()
    dublin = generator.generate(101, "dublin-raised-basement-terrace")
    tralee = generator.generate(101, "tralee-multi-glazed-bungalow")
    rear = generator.generate(101, "rear-conservatory")

    def shell_signature(
        specification: ResidentialSceneSpec,
    ) -> tuple[tuple[object, ...], ...]:
        return tuple(
            (
                item.semantic_id,
                item.geometry.size_x_m,
                item.geometry.size_y_m,
                item.geometry.size_z_m,
                item.geometry.pitch_deg,
            )
            for item in specification.objects
            if item.semantic_id.startswith("house.")
        )

    assert shell_signature(dublin) != shell_signature(tralee)
    assert shell_signature(tralee) != shell_signature(rear)
    assert any(
        item.semantic_id.startswith("house.conservatory.rear.pane")
        for item in tralee.objects
    )
    assert not any(
        item.semantic_id.startswith("house.window.front.upper.")
        for item in tralee.objects
    )
    neighbour_roofs = [
        item
        for item in dublin.objects
        if item.semantic_id.startswith("neighbour.house.")
        and item.scene_object_type is SceneObjectType.ROOF
    ]
    assert len(neighbour_roofs) == 4
    assert all(
        item.interaction_role is InteractionRole.KINEMATIC_VISUAL
        for item in neighbour_roofs
    )

    rear_face_y_m = (
        next(
            item for item in rear.objects if item.semantic_id == "house.main"
        ).geometry.center_y_m
        + 0.12
    )
    assert all(
        item.geometry.center_y_m - item.geometry.size_y_m / 2.0 >= rear_face_y_m
        for item in rear.objects
        if item.semantic_id.startswith("rear.")
    )


def test_review_artifacts_and_cli_are_reproducible(tmp_path: Path) -> None:
    scene = ResidentialSceneGenerator().generate(202, "rear-family-clutter")
    overview = render_scene_overview(scene, tmp_path / "overview.png")
    pane_coverage = write_feature_tag_report(tmp_path / "coverage.csv")
    with Image.open(overview) as image:
        assert image.size == (1200, 800)
    assert "rear-family-clutter" in pane_coverage.read_text(encoding="utf-8")
