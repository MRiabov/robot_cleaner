import pytest

from robot_cleaner.simulation.render_performance import summarize_render_timings


def test_render_timing_summary_applies_p95_30_fps_gate() -> None:
    frame_times = (*([20.0] * 95), *([33.0] * 5))

    summary = summarize_render_timings(
        frame_times,
        tuple(2.0 for _ in frame_times),
        tuple(18.0 for _ in frame_times),
        target_fps=30.0,
    )

    assert summary.passes_target
    assert summary.p95_frame_ms <= 1000.0 / 30.0
    assert summary.frame_count == 100


def test_render_timing_summary_rejects_slow_or_misaligned_samples() -> None:
    slow = summarize_render_timings(
        tuple(40.0 for _ in range(20)),
        tuple(3.0 for _ in range(20)),
        tuple(37.0 for _ in range(20)),
        target_fps=30.0,
    )

    assert not slow.passes_target
    with pytest.raises(ValueError, match="RENDER_BENCHMARK_SAMPLE_LENGTH_INVALID"):
        summarize_render_timings((20.0,), (), (18.0,), target_fps=30.0)
