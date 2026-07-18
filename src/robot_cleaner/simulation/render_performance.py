"""Hardware-sensitive steady-state render benchmark summaries."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class RenderTimingSummary(BaseModel):
    """One explicit p95 FPS gate over a moving production-scene frame loop."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    frame_count: int = Field(ge=1)
    target_fps: float = Field(gt=0.0)
    target_frame_ms: float = Field(gt=0.0)
    median_frame_ms: float = Field(ge=0.0)
    p95_frame_ms: float = Field(ge=0.0)
    maximum_frame_ms: float = Field(ge=0.0)
    measured_p95_fps: float = Field(gt=0.0)
    passes_target: bool
    median_robot_update_and_step_ms: float = Field(ge=0.0)
    median_rgb_render_ms: float = Field(ge=0.0)
    frame_times_ms: tuple[float, ...]


def summarize_render_timings(
    frame_times_ms: tuple[float, ...],
    update_and_step_times_ms: tuple[float, ...],
    rgb_render_times_ms: tuple[float, ...],
    *,
    target_fps: float,
) -> RenderTimingSummary:
    """Summarize equal-length samples and apply the conservative p95 gate."""
    if not frame_times_ms or not (
        len(frame_times_ms) == len(update_and_step_times_ms) == len(rgb_render_times_ms)
    ):
        raise ValueError("RENDER_BENCHMARK_SAMPLE_LENGTH_INVALID")
    if target_fps <= 0.0 or any(value <= 0.0 for value in frame_times_ms):
        raise ValueError("RENDER_BENCHMARK_SAMPLE_VALUE_INVALID")
    target_frame_ms = 1000.0 / target_fps
    p95_frame_ms = float(np.percentile(frame_times_ms, 95.0))
    return RenderTimingSummary(
        frame_count=len(frame_times_ms),
        target_fps=target_fps,
        target_frame_ms=target_frame_ms,
        median_frame_ms=float(np.median(frame_times_ms)),
        p95_frame_ms=p95_frame_ms,
        maximum_frame_ms=max(frame_times_ms),
        measured_p95_fps=1000.0 / p95_frame_ms,
        passes_target=p95_frame_ms <= target_frame_ms,
        median_robot_update_and_step_ms=float(np.median(update_and_step_times_ms)),
        median_rgb_render_ms=float(np.median(rgb_render_times_ms)),
        frame_times_ms=frame_times_ms,
    )
