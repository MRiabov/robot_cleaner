"""Cheap full-trajectory regression for the exact M8 cleaning review."""

import pytest

from scripts.analyze_m5_mounted_clearance import run_preflight


def test_exact_m8_window_trajectory_has_no_analytic_clearance_blocker() -> None:
    report = run_preflight(701, "dublin-zero-setback-bay")

    assert report["brush_width_m"] == 0.35
    assert report["narrowest_panel_width_m"] == pytest.approx(0.38176)
    assert report["planned_coverage_ratio"] == pytest.approx(0.80)
    assert report["interpolated_step_count"] > report["logical_target_count"]
    assert report["first_failure"] is None
    assert report["status"] == "PASS"
