"""Acceptance evidence tests for O1's terrain, joins, and ground ownership."""

import pytest

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.genesis.o1 import materialize_o1_runtime_specification
from robot_cleaner.simulation.openusd.o1_evidence import collect_o1_terrain_evidence


def test_o1_fixed_terrain_cases_supply_height_normal_grade_roughness_and_support() -> (
    None
):
    reports = tuple(
        collect_o1_terrain_evidence(
            ResidentialSceneGenerator().generate(seed, "dublin-raised-basement-terrace")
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
    assert len({report.terrain_height_field_sha256 for report in reports}) == 7
    assert all(report.public_surface_overlap_valid for report in reports)
    assert all(join.valid for report in reports for join in report.joins)
    assert all(
        {join.join_id for join in report.joins}
        == {
            "public-crossing-to-customer-drive",
            "customer-drive-to-entrance-path",
            "entrance-path-to-foundation",
            "foundation-to-terrain",
        }
        for report in reports
    )
    assert any(
        report.drive_support_decision == "drive_support:grade-rejected"
        for report in reports
    )


def test_o1_ground_ownership_evidence_rejects_a_customer_drive_across_lot_boundary() -> (
    None
):
    scene = ResidentialSceneGenerator().generate(202, "dublin-raised-basement-terrace")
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
                "dublin-raised-basement-terrace",
                frontage_grade_deg,
            )
        )
        for frontage_grade_deg, _, _ in cases
    )

    for report, (expected_grade_deg, transition, drive_decision) in zip(
        reports, cases, strict=True
    ):
        assert report.frontage_grade.transition == transition
        assert report.frontage_grade.signed_macro_grade_deg == pytest.approx(
            expected_grade_deg, abs=0.1
        )
        assert report.drive_support_decision == drive_decision
        assert report.frontage_grade.signed_elevation_difference_m > 0.0
        assert all(join.valid for join in report.joins)

    assert "frontage_route:steps-required" in reports[1].frontage_grade.outcomes
    assert "frontage_manual:required" in reports[2].frontage_grade.outcomes
