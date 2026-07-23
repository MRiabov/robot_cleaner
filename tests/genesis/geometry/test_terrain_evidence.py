"""Acceptance evidence tests for O1's terrain, joins, and ground ownership."""

from itertools import pairwise
from math import atan2, cos, degrees, radians, tan
from pathlib import Path

import pytest

from robot_cleaner.contracts.jobs.navigation import Point2D
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    ResidentialSceneSpec,
)
from robot_cleaner.simulation.environment.residential.generation.site import (
    sample_frontage_grade_deg,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_pose import (
    terrain_aligned_reset,
    wheel_support_points,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.residential import (
    materialize_o1_terrain,
)
from robot_cleaner.simulation.openusd.street_base import (
    O1_TERRAIN_BOUND_SURFACE_IDS,
    export_o1_street_base_stage,
)
from robot_cleaner.simulation.openusd.terrain_evidence import (
    collect_o1_terrain_evidence,
)

_DRIVE_PROFILE_ID = "tralee-wide-gated-semi"


def test_o1_seeded_frontage_grade_uses_a_zero_biased_normal_distribution() -> None:
    """Ordinary sites are gentle; rare steep sites remain valid on both sides."""
    grades = tuple(sample_frontage_grade_deg(seed) for seed in range(2_048))

    assert all(-30.0 <= grade_deg <= 30.0 for grade_deg in grades)
    assert any(grade_deg < 0.0 for grade_deg in grades)
    assert any(grade_deg > 0.0 for grade_deg in grades)
    assert sum(abs(grade_deg) <= 5.0 for grade_deg in grades) > 2 * sum(
        abs(grade_deg) >= 20.0 for grade_deg in grades
    )
    assert grades == tuple(sample_frontage_grade_deg(seed) for seed in range(2_048))


def test_o1_signed_grade_binds_road_and_house_pad_in_both_directions() -> None:
    """The house-pad target is signed and the steep cap applies by magnitude."""
    uphill = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", frontage_grade_deg=30.0
    ).terrain_profile
    downhill = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", frontage_grade_deg=-30.0
    ).terrain_profile
    moderate = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", frontage_grade_deg=12.0
    ).terrain_profile

    assert uphill.frontage_target_rise_m == pytest.approx(1.5)
    assert downhill.frontage_target_rise_m == pytest.approx(-1.5)
    assert uphill.frontage_elevation_cap_m == pytest.approx(1.5)
    assert downhill.frontage_elevation_cap_m == pytest.approx(1.5)
    assert moderate.frontage_target_rise_m == pytest.approx(1.5)
    assert uphill.frontage_transition == downhill.frontage_transition


@pytest.mark.genesis
def test_o1_materialized_downhill_grade_keeps_the_signed_pad_on_the_single_map() -> (
    None
):
    """A downhill case is a real Genesis height field, not a sign-only manifest."""
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", -12.0
    )
    report = collect_o1_terrain_evidence(specification)
    foundation = next(
        item
        for item in specification.objects
        if item.semantic_id == "house.foundation.plinth"
    ).geometry.world_bounds

    assert specification.terrain_profile.frontage_target_rise_m == pytest.approx(-1.5)
    assert report.frontage_grade.signed_elevation_difference_m == pytest.approx(-1.5)
    assert report.frontage_grade.signed_macro_grade_deg < 0.0
    for x_m in (foundation.minimum.x_m, foundation.maximum.x_m):
        for y_m in (foundation.minimum.y_m, foundation.maximum.y_m):
            assert specification.terrain.height_at_m(x_m, y_m) == pytest.approx(
                foundation.minimum.z_m, abs=0.01
            )


def test_o1_fixed_terrain_cases_supply_height_normal_grade_roughness_and_support() -> (
    None
):
    reports = tuple(
        collect_o1_terrain_evidence(
            materialize_o1_runtime_specification(
                seed,
                (
                    _DRIVE_PROFILE_ID
                    if seed % 2 == 0
                    else "dublin-raised-basement-terrace"
                ),
                frontage_grade_deg=0.0,
            )
        )
        for seed in range(7)
    )

    assert {report.terrain_case for report in reports} == {
        "flat",
        "longitudinal-slope",
        "cross-slope",
        "uneven-grass",
        "gravel-dirt",
        "cambered-drive",
        "mixed-edge",
    }
    assert all(
        probe.support_reason.value == "SUPPORTED"
        for report in reports
        for probe in report.probes
    )
    assert all(probe.normal.z_m > 0.0 for report in reports for probe in report.probes)
    assert reports[0].terrain_height_range_m == 0.0
    assert reports[0].terrain_roughness_rms_m == 0.0
    assert all(report.terrain_height_field_sha256 for report in reports)
    assert all(report.public_surface_overlap_valid for report in reports)
    assert all(join.valid for report in reports for join in report.joins)
    reports_with_drive = tuple(
        report
        for report in reports
        if report.drive_support_decision != "drive_support:not-applicable-no-drive"
    )
    reports_without_drive = tuple(
        report
        for report in reports
        if report.drive_support_decision == "drive_support:not-applicable-no-drive"
    )
    assert reports_with_drive
    assert reports_without_drive
    assert all(
        {join.join_id for join in report.joins}
        == {
            "public-crossing-to-customer-drive",
            "customer-drive-to-entrance-path",
            "entrance-path-to-foundation",
            "foundation-to-terrain",
        }
        for report in reports_with_drive
    )
    assert all(
        {join.join_id for join in report.joins}
        == {"entrance-path-to-foundation", "foundation-to-terrain"}
        for report in reports_without_drive
    )


@pytest.mark.genesis
def test_graded_sites_preserve_the_selected_genesis_terrain_family() -> None:
    flat = materialize_o1_runtime_specification(
        0, "dublin-raised-basement-terrace", frontage_grade_deg=3.0
    )
    uneven = materialize_o1_runtime_specification(
        3, "dublin-raised-basement-terrace", frontage_grade_deg=3.0
    )

    def natural_cross_section(scene: ResidentialSceneSpec) -> tuple[float, ...]:
        terrain = scene.terrain
        y_m = (
            terrain.origin_y_m
            + 0.8 * (len(terrain.height_samples[0]) - 1) * terrain.horizontal_scale_m
        )
        return tuple(
            terrain.height_at_m(terrain.origin_x_m + 2.0 + offset_m, y_m)
            for offset_m in range(11)
        )

    flat_heights = natural_cross_section(flat)
    uneven_heights = natural_cross_section(uneven)

    assert flat.terrain_profile.terrain_case == "flat"
    assert uneven.terrain_profile.terrain_case == "uneven-grass"
    assert max(flat_heights) - min(flat_heights) == pytest.approx(0.0)
    assert max(uneven_heights) - min(uneven_heights) >= 0.05


@pytest.mark.genesis
def test_level_support_preserves_the_native_height_field() -> None:
    scene = materialize_o1_runtime_specification(
        3, _DRIVE_PROFILE_ID, frontage_grade_deg=0.0
    )
    native = materialize_o1_terrain(scene.terrain_profile)

    assert scene.terrain.height_samples == native.height_samples


def test_o1_evidence_rejects_a_partial_driveway_assembly() -> None:
    specification = materialize_o1_runtime_specification(
        0, _DRIVE_PROFILE_ID, frontage_grade_deg=0.0
    )
    without_crossing = specification.model_copy(
        update={
            "objects": tuple(
                item
                for item in specification.objects
                if item.semantic_id != "site.driveway.crossing"
            )
        }
    )

    with pytest.raises(ValueError, match="O1_EVIDENCE_PARTIAL_DRIVEWAY_ASSEMBLY"):
        collect_o1_terrain_evidence(without_crossing)


def test_o1_ground_ownership_evidence_rejects_a_customer_drive_across_lot_boundary() -> (
    None
):
    scene = materialize_o1_runtime_specification(202, _DRIVE_PROFILE_ID)
    driveway_index = next(
        index
        for index, item in enumerate(scene.objects)
        if item.semantic_id == "terrain.driveway"
    )
    driveway = scene.objects[driveway_index]
    shifted = driveway.model_copy(
        update={
            "geometry": driveway.geometry.model_copy(
                update={"center_y_m": driveway.geometry.center_y_m - 0.1}
            )
        }
    )
    invalid_scene = scene.model_copy(
        update={
            "objects": (
                *scene.objects[:driveway_index],
                shifted,
                *scene.objects[driveway_index + 1 :],
            )
        }
    )

    with pytest.raises(
        ValueError, match="O1_EVIDENCE_GROUND_OWNERSHIP_OR_JOIN_INVALID"
    ):
        collect_o1_terrain_evidence(invalid_scene)


def test_o1_steep_frontage_exports_steps_terraces_and_retaining_faces(
    tmp_path: Path,
) -> None:
    scene = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", frontage_grade_deg=30.0
    )
    sidecar = export_o1_street_base_stage(scene, tmp_path)
    exported_ids = {entry.semantic_id for entry in sidecar.entries}

    assert any(
        semantic_id.startswith("site.grade.stair.") for semantic_id in exported_ids
    )
    assert any(
        semantic_id.startswith("site.grade.terrace.") for semantic_id in exported_ids
    )
    assert any(
        semantic_id.startswith("site.grade.retaining-wall.")
        for semantic_id in exported_ids
    )
    # Retaining faces flank the stair; a full-width wall would turn the central
    # non-drivable access climb into an unreadable solid block in road-facing
    # review and conceal the actual stair geometry.
    assert "site.grade.retaining-wall.1.west" in exported_ids
    assert "site.grade.retaining-wall.1.east" in exported_ids
    assert "site.grade.retaining-wall.1" not in exported_ids
    assert "site.grade.entrance-path-support" in exported_ids


def test_o1_grade_access_components_are_visible_or_explicitly_supported() -> None:
    """Moderate treads may not be buried; steep access has no retained void."""
    moderate = materialize_o1_runtime_specification(
        3012, _DRIVE_PROFILE_ID, frontage_grade_deg=12.0
    )
    moderate_objects = {item.semantic_id: item for item in moderate.objects}
    steps = tuple(
        moderate_objects[f"site.grade.entrance-step.{index}"] for index in range(1, 5)
    )
    drive_top_z_m = moderate_objects[
        "terrain.driveway"
    ].geometry.world_bounds.maximum.z_m
    landing_top_z_m = moderate_objects[
        "terrain.entrance-path"
    ].geometry.world_bounds.maximum.z_m
    step_tops = tuple(step.geometry.world_bounds.maximum.z_m for step in steps)
    assert drive_top_z_m < step_tops[0] < step_tops[1] < step_tops[2] < step_tops[3]
    assert step_tops[3] < landing_top_z_m

    steep = materialize_o1_runtime_specification(
        3030, "dublin-raised-basement-terrace", frontage_grade_deg=30.0
    )
    steep_objects = {item.semantic_id: item for item in steep.objects}
    support = steep_objects["site.grade.entrance-path-support"].geometry.world_bounds
    path = steep_objects["terrain.entrance-path"].geometry.world_bounds
    west_flank = steep_objects[
        "site.grade.upper-platform-fill.west"
    ].geometry.world_bounds
    east_flank = steep_objects[
        "site.grade.upper-platform-fill.east"
    ].geometry.world_bounds
    foundation = steep_objects["house.foundation.plinth"].geometry.world_bounds
    stairs = tuple(
        item.geometry.world_bounds
        for semantic_id, item in steep_objects.items()
        if semantic_id.startswith("site.grade.stair.")
    )
    assert support.maximum.z_m == pytest.approx(path.minimum.z_m)
    assert support.minimum.z_m == pytest.approx(
        min(stair.minimum.z_m for stair in stairs)
    )
    # The upper platform is partitioned into west flank, actual path support,
    # and east flank.  Their shared boundaries eliminate the former open void
    # behind the stair while retaining a visibly separate entrance path.
    assert west_flank.maximum.x_m == pytest.approx(support.minimum.x_m)
    assert support.maximum.x_m == pytest.approx(east_flank.minimum.x_m)
    assert west_flank.maximum.y_m == pytest.approx(foundation.minimum.y_m)
    assert east_flank.maximum.y_m == pytest.approx(foundation.minimum.y_m)
    assert west_flank.minimum.z_m == pytest.approx(support.minimum.z_m)
    assert east_flank.minimum.z_m == pytest.approx(support.minimum.z_m)
    assert west_flank.maximum.z_m == pytest.approx(foundation.minimum.z_m)
    assert east_flank.maximum.z_m == pytest.approx(foundation.minimum.z_m)


@pytest.mark.genesis
def test_o1_moderate_hardscape_walking_planes_follow_materialized_grade() -> None:
    """The 12-degree drive/path surface must not cut diagonally through grass."""
    scene = materialize_o1_runtime_specification(3012, _DRIVE_PROFILE_ID, 12.0)
    objects = {item.semantic_id: item for item in scene.objects}

    driveway = objects["terrain.driveway"].geometry
    assert isinstance(driveway, BoxGeometry)
    assert driveway.roll_deg > 0.0
    projected_half_run_m = driveway.size_y_m * cos(radians(driveway.roll_deg)) / 2
    top_offset_m = driveway.size_z_m / (2 * cos(radians(driveway.roll_deg)))
    # Query one terrain lattice spacing inside each slab endpoint. The exact
    # lower driveway endpoint joins the separately-owned public crossing,
    # where the named construction separation is tested below.
    interior_margin_m = scene.terrain.horizontal_scale_m
    for y_m in (
        driveway.center_y_m - projected_half_run_m + interior_margin_m,
        driveway.center_y_m + projected_half_run_m - interior_margin_m,
    ):
        walking_surface_z_m = (
            driveway.center_z_m
            + (y_m - driveway.center_y_m) * tan(radians(driveway.roll_deg))
            + top_offset_m
        )
        terrain_z_m = scene.terrain.height_at_m(driveway.center_x_m, y_m)
        assert walking_surface_z_m == pytest.approx(terrain_z_m, abs=0.03)

    landing = objects["terrain.entrance-path"].geometry
    assert isinstance(landing, BoxGeometry)
    assert landing.roll_deg == pytest.approx(0.0)
    assert scene.terrain.height_at_m(
        landing.center_x_m, landing.center_y_m
    ) == pytest.approx(landing.world_bounds.minimum.z_m, abs=0.03)

    drive = driveway
    crossing = objects["site.driveway.crossing"].geometry
    assert isinstance(drive, BoxGeometry)
    drive_start_y_m = (
        drive.center_y_m - drive.size_y_m * cos(radians(drive.roll_deg)) / 2
    )
    drive_start_top_z_m = (
        drive.center_z_m
        + (drive_start_y_m - drive.center_y_m) * tan(radians(drive.roll_deg))
        + drive.size_z_m / (2 * cos(radians(drive.roll_deg)))
    )
    assert drive_start_top_z_m == pytest.approx(
        crossing.world_bounds.maximum.z_m,
        abs=0.03,
    )


@pytest.mark.genesis
def test_o1_no_drive_grade_has_one_terrain_bound_front_approach() -> None:
    """No-drive paving and lawn must not become overlapping raised ground boxes."""
    scene = materialize_o1_runtime_specification(
        6, "dublin-raised-basement-terrace", 5.0
    )
    objects = {item.semantic_id: item for item in scene.objects}

    assert "site.grade.pedestrian-approach" not in objects
    assert {
        "garden.lawn.front",
        "terrain.front-gate-path",
    } <= O1_TERRAIN_BOUND_SURFACE_IDS

    approach = objects["terrain.front-gate-path"].geometry
    assert isinstance(approach, BoxGeometry)
    assert approach.roll_deg > 0.0
    projected_half_run_m = approach.size_y_m * cos(radians(approach.roll_deg)) / 2.0
    top_offset_m = approach.size_z_m / (2.0 * cos(radians(approach.roll_deg)))
    support_heights_m: list[float] = []
    for y_m in (
        approach.center_y_m - projected_half_run_m + 0.5,
        approach.center_y_m,
        approach.center_y_m + projected_half_run_m - 0.5,
    ):
        expected_support_z_m = (
            approach.center_z_m
            + (y_m - approach.center_y_m) * tan(radians(approach.roll_deg))
            + top_offset_m
            - 0.015
        )
        terrain_z_m = scene.terrain.height_at_m(approach.center_x_m, y_m)
        support_heights_m.append(terrain_z_m)
        assert terrain_z_m == pytest.approx(expected_support_z_m, abs=0.015)
    assert support_heights_m[-1] - support_heights_m[0] > 0.5

    cross_section_start_x_m = approach.world_bounds.minimum.x_m - 0.5
    cross_section_m = tuple(
        scene.terrain.height_at_m(
            cross_section_start_x_m + index * scene.terrain.horizontal_scale_m,
            approach.center_y_m,
        )
        for index in range(
            round(
                (approach.world_bounds.maximum.x_m - cross_section_start_x_m + 0.5)
                / scene.terrain.horizontal_scale_m
            )
            + 1
        )
    )
    assert (
        max(
            abs(right_height_m - left_height_m)
            for left_height_m, right_height_m in pairwise(cross_section_m)
        )
        < 0.1
    )


@pytest.mark.genesis
def test_o1_downhill_moderate_steps_follow_the_actual_drive_endpoint() -> None:
    """A negative roll must not use the drive AABB's opposite high corner."""
    scene = materialize_o1_runtime_specification(
        202, _DRIVE_PROFILE_ID, frontage_grade_deg=-12.0
    )
    objects = {item.semantic_id: item for item in scene.objects}
    drive = objects["terrain.driveway"].geometry
    assert isinstance(drive, BoxGeometry)
    projected_half_run_m = drive.size_y_m * cos(radians(drive.roll_deg)) / 2.0
    drive_end_y_m = drive.center_y_m + projected_half_run_m
    drive_end_top_z_m = (
        drive.center_z_m
        + (drive_end_y_m - drive.center_y_m) * tan(radians(drive.roll_deg))
        + drive.size_z_m / (2.0 * cos(radians(drive.roll_deg)))
    )
    landing_top_z_m = objects["terrain.entrance-path"].geometry.world_bounds.maximum.z_m
    step_tops = tuple(
        objects[f"site.grade.entrance-step.{index}"].geometry.world_bounds.maximum.z_m
        for index in range(1, 5)
    )

    assert drive.roll_deg < 0.0
    assert drive_end_top_z_m > step_tops[0] > step_tops[1] > step_tops[2] > step_tops[3]
    assert step_tops[3] > landing_top_z_m
    assert drive_end_top_z_m - step_tops[0] < 0.16
    landing = objects["terrain.entrance-path"].geometry
    assert isinstance(landing, BoxGeometry)
    assert landing.roll_deg == pytest.approx(0.0)
    assert objects[
        "site.grade.entrance-step.4"
    ].geometry.world_bounds.maximum.y_m == pytest.approx(
        landing.world_bounds.minimum.y_m
    )

    # Materialize the same native Genesis field used for review.  Every
    # moderate tread must have a named support down to one grounded stair base,
    # while the final level landing meets the field at its lower face. A thin
    # overlapping inclined path is not support evidence.
    runtime_scene = materialize_o1_runtime_specification(202, _DRIVE_PROFILE_ID, -12.0)
    runtime_objects = {item.semantic_id: item for item in runtime_scene.objects}
    runtime_steps = tuple(
        runtime_objects[f"site.grade.entrance-step.{index}"].geometry
        for index in range(1, 5)
    )
    assert all(isinstance(geometry, BoxGeometry) for geometry in runtime_steps)
    support_floor_z_m = min(
        geometry.world_bounds.minimum.z_m for geometry in runtime_steps
    )
    for index, geometry in enumerate(runtime_steps, start=1):
        assert isinstance(geometry, BoxGeometry)
        support = runtime_objects.get(f"site.grade.entrance-step-support.{index}")
        if support is None:
            assert geometry.world_bounds.minimum.z_m == pytest.approx(support_floor_z_m)
        else:
            support_bounds = support.geometry.world_bounds
            assert support_bounds.maximum.z_m == pytest.approx(
                geometry.world_bounds.minimum.z_m
            )
            assert support_bounds.minimum.z_m == pytest.approx(support_floor_z_m)
        assert (
            runtime_scene.terrain.height_at_m(geometry.center_x_m, geometry.center_y_m)
            <= geometry.world_bounds.minimum.z_m + 0.03
        )

    runtime_landing = runtime_objects["terrain.entrance-path"].geometry
    assert isinstance(runtime_landing, BoxGeometry)
    assert runtime_scene.terrain.height_at_m(
        runtime_landing.center_x_m, runtime_landing.center_y_m
    ) == pytest.approx(runtime_landing.world_bounds.minimum.z_m, abs=0.03)


def test_o1_road_facing_grade_camera_clears_the_road_slab() -> None:
    """The declared road-to-pad review cannot aim through the road itself."""
    from robot_cleaner.simulation.genesis.environment.review.street_base import (
        o1_runtime_camera_poses,
    )

    scene = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", frontage_grade_deg=-12.0
    )
    road = next(item for item in scene.objects if item.semantic_id == "site.road")
    camera_position, target, _ = o1_runtime_camera_poses(scene)[
        "road-facing-grade-elevation"
    ]

    assert camera_position[2] >= road.geometry.world_bounds.maximum.z_m + 4.0
    assert camera_position[2] > target[2] + 3.0
    assert target[1] == pytest.approx(
        scene.terrain_profile.frontage_house_pad_datum_y_m
    )


def test_o1_robot_height_camera_uses_entrance_path_without_driveway() -> None:
    """A valid no-drive variant still receives an inspectable access view."""
    from robot_cleaner.simulation.genesis.environment.review.street_base import (
        o1_runtime_camera_poses,
    )

    scene = materialize_o1_runtime_specification(1, "dublin-raised-basement-terrace")
    objects = {item.semantic_id: item for item in scene.objects}
    assert "terrain.driveway" not in objects
    assert "site.driveway.crossing" not in objects

    entrance_path = objects["terrain.entrance-path"].geometry.world_bounds
    camera_position, target, _ = o1_runtime_camera_poses(scene)["robot-height-drive"]
    expected_center_x = (entrance_path.minimum.x_m + entrance_path.maximum.x_m) / 2.0

    assert camera_position[0] == pytest.approx(expected_center_x)
    assert camera_position[1] == pytest.approx(entrance_path.minimum.y_m - 1.8)
    assert target == pytest.approx(
        (
            expected_center_x,
            entrance_path.maximum.y_m - 0.45,
            entrance_path.maximum.z_m,
        )
    )


@pytest.mark.genesis
def test_o1_steep_retained_fill_is_required_by_machine_readable_join_evidence() -> None:
    """A retained stair landing must not regress to path-only support."""
    scene = materialize_o1_runtime_specification(
        3030, "dublin-raised-basement-terrace", 30.0
    )
    report = collect_o1_terrain_evidence(scene)
    joins = {join.join_id: join for join in report.joins}

    assert {
        "steep-entrance-path-to-support",
        "steep-upper-platform-west-to-path-support",
        "steep-upper-platform-east-to-path-support",
        "steep-upper-platform-west-to-foundation",
        "steep-upper-platform-east-to-foundation",
    } <= joins.keys()
    assert all(join.valid for join in joins.values())


@pytest.mark.genesis
def test_o1_downhill_steep_path_uses_measured_native_terrain_support() -> None:
    """Downhill steep access must not require an uphill retained-fill assembly."""
    scene = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace", -30.0
    )
    joins = {join.join_id: join for join in collect_o1_terrain_evidence(scene).joins}

    assert "steep-downhill-entrance-path-to-terrain" in joins
    assert joins["steep-downhill-entrance-path-to-terrain"].valid
    assert "steep-entrance-path-to-support" not in joins


@pytest.mark.genesis
def test_o1_fixed_frontage_grade_cases_measure_materialized_datums_and_access() -> None:
    cases = (
        (3.0, "continuous-slope", "drive_support:allowed"),
        (12.0, "slope-steps-landing", "drive_support:grade-rejected"),
        (30.0, "terraces-retaining-stairs", "drive_support:manual-required"),
    )

    reports = tuple(
        collect_o1_terrain_evidence(
            materialize_o1_runtime_specification(
                202,
                _DRIVE_PROFILE_ID,
                frontage_grade_deg,
            )
        )
        for frontage_grade_deg, _, _ in cases
    )

    for report, (requested_grade_deg, transition, drive_decision) in zip(
        reports, cases, strict=True
    ):
        assert report.frontage_grade.transition == transition
        assert report.drive_support_decision == drive_decision
        assert report.frontage_grade.signed_elevation_difference_m > 0.0
        assert all(join.valid for join in report.joins)

        if abs(requested_grade_deg) <= 3.0:
            assert report.frontage_grade.signed_macro_grade_deg == pytest.approx(
                requested_grade_deg, abs=0.1
            )

    steep_specification = materialize_o1_runtime_specification(
        202, _DRIVE_PROFILE_ID, 30.0
    )
    steep_profile = steep_specification.terrain_profile
    assert steep_profile.frontage_target_rise_m == pytest.approx(1.5)
    assert steep_profile.frontage_elevation_cap_m == pytest.approx(1.5)
    assert reports[2].frontage_grade.signed_elevation_difference_m <= 1.5
    assert reports[2].frontage_grade.signed_macro_grade_deg == pytest.approx(
        degrees(
            atan2(
                reports[2].frontage_grade.signed_elevation_difference_m,
                reports[2].frontage_grade.horizontal_run_m,
            )
        )
    )
    steep_objects = {item.semantic_id: item for item in steep_specification.objects}
    stairs = tuple(steep_objects[f"site.grade.stair.{index}"] for index in range(1, 11))
    step_tops = tuple(stair.geometry.world_bounds.maximum.z_m for stair in stairs)
    assert (
        max(later - earlier for earlier, later in zip(step_tops, step_tops[1:])) <= 0.16
    )
    stair_run_m = stairs[0].geometry.size_y_m
    assert degrees(atan2(step_tops[1] - step_tops[0], stair_run_m)) == pytest.approx(
        31.0, abs=1.0
    )

    assert "frontage_route:steps-required" in reports[1].frontage_grade.outcomes
    assert "frontage_manual:required" in reports[2].frontage_grade.outcomes


@pytest.mark.genesis
def test_o1_grade_compiler_declares_grid_adjustment_before_terrain_materialization() -> (
    None
):
    """A non-grid-aligned sampled frontage must not reach Genesis unchanged."""
    specification = materialize_o1_runtime_specification(
        3012,
        "dublin-raised-basement-terrace",
        12.0,
    )
    profile = specification.terrain_profile
    assert profile.frontage_grid_resolution_m == pytest.approx(0.25)
    assert profile.frontage_grid_adjustment_m == pytest.approx(-0.09)
    assert profile.frontage_road_datum_y_m is not None
    assert profile.frontage_house_pad_datum_y_m is not None
    assert profile.frontage_road_lower_edge_y_m is not None
    assert profile.frontage_road_upper_edge_y_m is not None
    assert (profile.frontage_house_pad_datum_y_m - profile.frontage_road_datum_y_m) == (
        pytest.approx(12.0)
    )
    report = collect_o1_terrain_evidence(specification)
    assert report.frontage_grade.signed_macro_grade_deg == pytest.approx(
        degrees(atan2(1.5, report.frontage_grade.horizontal_run_m)), abs=0.1
    )
    road = next(
        item for item in specification.objects if item.semantic_id == "site.road"
    )
    # The road is a material region on the native terrain, not a second slab.
    assert specification.terrain.height_at_m(
        road.geometry.center_x_m, road.geometry.center_y_m
    ) == pytest.approx(
        road.geometry.world_bounds.maximum.z_m,
        abs=0.005,
    )


@pytest.mark.genesis
def test_o1_graded_site_mounts_customer_components_on_materialized_ground() -> None:
    """A grade must not leave garden/context components at the flat-site datum."""
    specification = materialize_o1_runtime_specification(
        3012,
        _DRIVE_PROFILE_ID,
        12.0,
    )
    objects = {item.semantic_id: item for item in specification.objects}
    for semantic_id in (
        "garden.bed",
        "garden.deck",
        "tree.front.trunk",
        "vehicle.customer",
        "boundary.west.front-wall",
    ):
        item = objects[semantic_id]
        support_height_m = specification.terrain.height_at_m(
            item.geometry.center_x_m, item.geometry.world_bounds.minimum.y_m
        )
        assert item.geometry.world_bounds.minimum.z_m >= support_height_m - 0.01


@pytest.mark.genesis
def test_o1_steep_site_varies_native_lawn_roughness_without_disturbing_support() -> (
    None
):
    """Rough lawn regions must remain distinct from road and plinth support."""
    specification = materialize_o1_runtime_specification(
        3030,
        _DRIVE_PROFILE_ID,
        30.0,
    )
    objects = {item.semantic_id: item for item in specification.objects}
    road_item = objects["site.road"]
    road = road_item.geometry.world_bounds
    foundation = objects["house.foundation.plinth"].geometry.world_bounds
    profile = specification.terrain_profile
    assert profile.frontage_road_datum_y_m is not None
    assert profile.frontage_house_pad_datum_y_m is not None
    assert profile.frontage_target_rise_m is not None
    assert profile.frontage_road_surface_height_m is not None
    road_datum_y_m = profile.frontage_road_datum_y_m
    house_pad_y_m = profile.frontage_house_pad_datum_y_m
    target_rise_m = profile.frontage_target_rise_m
    road_surface_height_m = profile.frontage_road_surface_height_m

    def macro_height_m(y_m: float) -> float:
        fraction = min(
            max(
                (y_m - road_datum_y_m) / (house_pad_y_m - road_datum_y_m),
                0.0,
            ),
            1.0,
        )
        smooth_fraction = fraction * fraction * (3.0 - 2.0 * fraction)
        return road_surface_height_m + target_rise_m * smooth_fraction

    def roughness_range_m(
        x_start_m: float, y_start_m: float, width_m: float, depth_m: float
    ) -> float:
        heights = tuple(
            specification.terrain.height_at_m(x_start_m + x_m, y_start_m + y_m)
            - macro_height_m(y_start_m + y_m)
            for x_m in (0.5, 1.5, 2.5, 3.5)
            for y_m in (0.5, 1.5, 2.5, 3.5)
            if x_m < width_m and y_m < depth_m
        )
        return max(heights) - min(heights)

    # The physical west lawn is rolling, while the east lawn receives a
    # smaller broken-ground variation. Start beyond the two-metre engineered
    # road transition so these samples measure the native field rather than
    # the hardscape-to-lawn join.
    west_roughness_m = roughness_range_m(
        road.minimum.x_m,
        road.maximum.y_m + 2.0,
        5.0,
        5.0,
    )
    east_roughness_m = roughness_range_m(
        foundation.maximum.x_m,
        road.maximum.y_m + 2.0,
        3.0,
        3.0,
    )
    assert west_roughness_m >= 0.15
    assert 0.02 <= east_roughness_m <= 0.12
    assert west_roughness_m > east_roughness_m

    assert specification.terrain.height_at_m(
        road_item.geometry.center_x_m, road_item.geometry.center_y_m
    ) == pytest.approx(
        road.maximum.z_m,
        abs=0.005,
    )
    for x_m in (foundation.minimum.x_m, foundation.maximum.x_m):
        for y_m in (foundation.minimum.y_m, foundation.maximum.y_m):
            assert specification.terrain.height_at_m(x_m, y_m) == pytest.approx(
                foundation.minimum.z_m,
                abs=0.01,
            )


@pytest.mark.genesis
def test_o1_random_uniform_lawn_relief_changes_with_the_profile_seed() -> None:
    """The rugged lawn cannot be a fixed-seed decorative terrain patch."""
    first = materialize_o1_runtime_specification(
        202,
        "dublin-raised-basement-terrace",
        30.0,
    )
    second = materialize_o1_runtime_specification(
        3030,
        "dublin-raised-basement-terrace",
        30.0,
    )

    assert first.terrain.height_samples != second.terrain.height_samples


@pytest.mark.genesis
def test_o1_uneven_grass_is_not_flattened_across_the_active_lot() -> None:
    """Spawn qualification must consume the real non-flat Genesis family."""
    specification = materialize_o1_runtime_specification(
        3,
        "dublin-reference-01",
    )
    minimum_x_m = min(point.x_m for point in specification.stay_region.vertices)
    maximum_x_m = max(point.x_m for point in specification.stay_region.vertices)
    minimum_y_m = min(point.y_m for point in specification.stay_region.vertices)
    maximum_y_m = max(point.y_m for point in specification.stay_region.vertices)
    sampled_heights_m = tuple(
        specification.terrain.height_at_m(x_m, y_m)
        for x_m in (minimum_x_m, (minimum_x_m + maximum_x_m) / 2.0, maximum_x_m)
        for y_m in (minimum_y_m, (minimum_y_m + maximum_y_m) / 2.0, maximum_y_m)
    )

    assert specification.terrain_profile.terrain_case == "uneven-grass"
    assert max(sampled_heights_m) - min(sampled_heights_m) >= 0.05
    assert specification.access_plan.spawn_candidates[0].qualified


@pytest.mark.genesis
@pytest.mark.parametrize("seed", (100020, 100091))
def test_final_terrain_is_compiled_before_preregistered_spawn_selection(
    seed: int,
) -> None:
    """Known exact-support failures must generate valid final spawns in one pass."""
    specification = materialize_o1_runtime_specification(
        seed,
        "dublin-raised-basement-terrace",
    )
    candidate = specification.access_plan.spawn_candidates[0]
    state = candidate.initial_state
    x, y, z, w = state.quaternion_xyzw
    yaw_rad = atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    spawn_xy = Point2D(x_m=state.position_site_m.x_m, y_m=state.position_site_m.y_m)
    support_heights_m = tuple(
        specification.terrain.height_at_m(point.x_m, point.y_m)
        for point in wheel_support_points(spawn_xy, yaw_rad)
    )
    quaternion_xyzw, chassis_z_m, wheel_gaps_m = terrain_aligned_reset(
        support_heights_m,
        yaw_rad=yaw_rad,
    )

    assert candidate.qualified
    assert candidate.sampler_revision == "m8-o5-frontage-spawn-v4"
    assert max(candidate.wheel_support_gaps_m) <= 0.0025
    assert candidate.wheel_support_gaps_m == pytest.approx(wheel_gaps_m)
    assert state.position_site_m.z_m == pytest.approx(chassis_z_m)
    assert state.quaternion_xyzw == pytest.approx(quaternion_xyzw)


@pytest.mark.genesis
def test_o1_continuous_grade_native_pad_supports_every_foundation_corner() -> None:
    """The rotated native slope may not choose an unrelated raw-array pad height."""
    specification = materialize_o1_runtime_specification(
        3003,
        "dublin-raised-basement-terrace",
        3.0,
    )
    foundation = next(
        item
        for item in specification.objects
        if item.semantic_id == "house.foundation.plinth"
    ).geometry.world_bounds

    for x_m in (foundation.minimum.x_m, foundation.maximum.x_m):
        for y_m in (foundation.minimum.y_m, foundation.maximum.y_m):
            assert specification.terrain.height_at_m(x_m, y_m) == pytest.approx(
                foundation.minimum.z_m,
                abs=0.01,
            )
