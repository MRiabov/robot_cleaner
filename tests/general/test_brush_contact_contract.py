"""Fast deterministic checks for the R4 coarse-brush contract."""

from dataclasses import replace

import pytest

from robot_cleaner.simulation.genesis.brush_benchmark import (
    BrushBenchmarkComparison,
    BrushBenchmarkResult,
)
from robot_cleaner.simulation.genesis.brush_contact import (
    BrushCapabilityMode,
    BrushParameters,
)


def test_default_brush_stays_inside_the_frozen_particle_and_geometry_bounds() -> None:
    parameters = BrushParameters()

    assert parameters.particle_size_m >= 0.015
    assert parameters.particle_size_m == 0.050
    assert parameters.maximum_particles == 500
    assert parameters.brush_size_m == (0.060, 0.380, 0.120)
    assert parameters.backing_layer_thickness_m < parameters.brush_size_m[0]
    assert parameters.minimum_compression_m == 0.002
    assert parameters.maximum_compression_m == 0.020
    assert parameters.minimum_carrier_clearance_m == 0.002
    assert parameters.hold_time_s >= 0.5
    assert parameters.recovery_time_s <= 1.0


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("particle_size_m", 0.014),
        ("backing_layer_thickness_m", 0.060),
        ("contact_elevation_rad", 0.62),
        ("contact_elevation_rad", 0.08),
        ("maximum_particles", 0),
    ),
)
def test_invalid_brush_configuration_fails_closed(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        replace(BrushParameters(), **{field: value})


def test_benchmark_requires_soft_contact_to_stay_inside_both_budgets() -> None:
    visual = _benchmark(BrushCapabilityMode.VISUAL_ONLY, 0.000627, 400.0, 0)
    passing = _benchmark(BrushCapabilityMode.SOFT_CONTACT, 0.0265, 500.0, 76)
    slow = _benchmark(BrushCapabilityMode.SOFT_CONTACT, 0.031, 500.0, 76)
    large = _benchmark(BrushCapabilityMode.SOFT_CONTACT, 0.014, 529.0, 76)

    comparison = BrushBenchmarkComparison(visual, passing)
    assert comparison.median_step_time_ratio > 40.0
    assert comparison.passes
    assert not BrushBenchmarkComparison(visual, slow).passes
    assert not BrushBenchmarkComparison(visual, large).passes


def _benchmark(
    mode: BrushCapabilityMode,
    median_step_s: float,
    scene_peak_mib: float,
    particles: int,
) -> BrushBenchmarkResult:
    return BrushBenchmarkResult(
        capability_mode=mode,
        runner_identity="test-runner",
        steps=1000,
        warmup_steps=100,
        median_step_time_s=median_step_s,
        raw_step_times_s=(median_step_s,) * 1000,
        peak_rss_mib=1000.0 + scene_peak_mib,
        process_baseline_peak_rss_mib=1000.0,
        scene_peak_rss_increment_mib=scene_peak_mib,
        particle_count=particles,
    )
