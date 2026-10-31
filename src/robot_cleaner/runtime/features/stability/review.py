"""Deterministic review artifacts for Milestone 4 stability scenarios."""

import csv
import json
from dataclasses import dataclass
from math import atan2, cos, sin
from pathlib import Path
from typing import Callable, TypeAlias

from PIL import Image, ImageDraw, ImageFont

from robot_cleaner.runtime.features.stability.evaluator import (
    StabilityEvaluator,
    sample_wind,
)
from robot_cleaner.runtime.features.stability.models import (
    Point2D,
    StabilityAssessment,
    StabilityInput,
    StabilityParameters,
    StabilityReviewManifest,
    SupportPoint,
)

_CANVAS = (1200, 820)


@dataclass(frozen=True)
class StabilityReviewArtifacts:
    """Paths written by one deterministic review-artifact generation run."""

    scenario_images: tuple[Path, ...]
    margin_plot: Path
    summary_csv: Path
    summary_json: Path


def load_review_manifest(path: Path) -> StabilityReviewManifest:
    """Load the fixed-seed evidence manifest through its strict Pydantic contract."""
    return StabilityReviewManifest.model_validate_json(path.read_text())


def write_stability_review_artifacts(
    parameters: StabilityParameters,
    manifest: StabilityReviewManifest,
    output_dir: Path,
) -> StabilityReviewArtifacts:
    """Write top-down scenario images, extension-margin plot, and data summaries."""
    output_dir.mkdir(parents=True, exist_ok=True)
    evaluator = StabilityEvaluator(parameters)
    rows: list[dict[str, object]] = []
    images: list[Path] = []
    for scenario in manifest.scenarios:
        assessment = evaluator.evaluate(scenario.inputs)
        path = output_dir / f"{scenario.scenario_id}.png"
        _draw_scenario(
            path,
            evaluator,
            scenario.scenario_id,
            scenario.seed,
            scenario.inputs,
            assessment,
        )
        images.append(path)
        rows.append(
            _summary_row(
                scenario.scenario_id, scenario.seed, scenario.inputs, assessment
            )
        )
    margin_plot = output_dir / "margin-vs-extension.png"
    _draw_margin_plot(margin_plot, evaluator, manifest.scenarios[0].inputs)
    summary_csv = output_dir / "scenario-summary.csv"
    _write_csv(summary_csv, rows)
    summary_json = output_dir / "scenario-summary.json"
    summary_json.write_text(json.dumps(rows, indent=2) + "\n")
    return StabilityReviewArtifacts(
        tuple(images), margin_plot, summary_csv, summary_json
    )


def _draw_scenario(
    path: Path,
    evaluator: StabilityEvaluator,
    scenario_id: str,
    seed: int,
    inputs: StabilityInput,
    assessment: StabilityAssessment,
) -> None:
    image = Image.new("RGB", _CANVAS, "#f4f7fa")
    draw = ImageDraw.Draw(image)
    plot = (50, 90, 760, 760)
    draw.rectangle(plot, fill="#ffffff", outline="#64748b", width=2)
    _text(draw, (50, 30), f"Stability review: {scenario_id}  |  fixed seed {seed}", 2)
    polygon = evaluator.support_polygon()
    com = evaluator.projected_center_of_mass(inputs)
    project = _projector(polygon, com, plot)
    polygon_pixels = [project(point) for point in polygon]
    safe_fill = "#d1fae5" if assessment.stable_now else "#fee2e2"
    safe_outline = "#059669" if assessment.stable_now else "#dc2626"
    draw.polygon(polygon_pixels, fill=safe_fill, outline=safe_outline, width=4)
    _draw_chassis(draw, project)
    for support in polygon:
        x, y = project(support)
        draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill="#f59e0b", outline="#78350f")
        _text(draw, (x + 10, y - 12), support.support_id, 0)
    com_x, com_y = project(com)
    draw.ellipse(
        (com_x - 9, com_y - 9, com_x + 9, com_y + 9), fill="#2563eb", outline="#172554"
    )
    _text(draw, (com_x + 12, com_y + 8), "projected COM", 0)
    _draw_wind(draw, project, com, inputs)
    _draw_limiting_edge(draw, project, polygon, assessment)
    _panel(draw, (800, 90), inputs, assessment)
    decision = "SAFE_TO_CLEAN" if assessment.safe_to_clean else "REJECTED"
    color = "#15803d" if assessment.safe_to_clean else "#b91c1c"
    draw.rounded_rectangle((800, 650, 1150, 725), radius=12, fill=color)
    _text(draw, (825, 670), decision, 2, fill="white")
    reasons = (
        ", ".join(reason.value for reason in assessment.reasons)
        or "margin within threshold"
    )
    _text(draw, (800, 745), f"Reason: {reasons}", 0)
    image.save(path)


def _draw_chassis(draw: ImageDraw.ImageDraw, project: "_Project") -> None:
    corners = [
        Point2D(x_m=-0.375, y_m=-0.2),
        Point2D(x_m=0.375, y_m=-0.2),
        Point2D(x_m=0.375, y_m=0.2),
        Point2D(x_m=-0.375, y_m=0.2),
    ]
    draw.polygon(
        [project(point) for point in corners],
        fill="#38bdf8",
        outline="#0369a1",
        width=3,
    )
    _text(draw, project(Point2D(x_m=-0.12, y_m=0.0)), "chassis", 1)


def _draw_wind(
    draw: ImageDraw.ImageDraw, project: "_Project", com: Point2D, inputs: StabilityInput
) -> None:
    force_x, force_y = sample_wind(inputs.wind, inputs.evaluated_at_s)
    start_x, start_y = project(com)
    magnitude = (force_x**2 + force_y**2) ** 0.5
    display_length_m = min(0.45, magnitude / 100.0)
    direction_x = force_x / magnitude if magnitude else 0.0
    direction_y = force_y / magnitude if magnitude else 0.0
    end_x, end_y = project(
        Point2D(
            x_m=com.x_m + direction_x * display_length_m,
            y_m=com.y_m + direction_y * display_length_m,
        )
    )
    draw.line((start_x, start_y, end_x, end_y), fill="#7c3aed", width=5)
    angle = atan2(end_y - start_y, end_x - start_x)
    arrow = [(end_x, end_y)]
    for offset in (2.6, -2.6):
        arrow.append(
            (
                int(end_x - 16 * cos(angle + offset)),
                int(end_y - 16 * sin(angle + offset)),
            )
        )
    draw.polygon(arrow, fill="#7c3aed")
    _text(draw, (end_x + 8, end_y + 8), f"wind {force_x:.1f}, {force_y:.1f} N", 0)


def _draw_limiting_edge(
    draw: ImageDraw.ImageDraw,
    project: "_Project",
    polygon: tuple[SupportPoint, ...],
    assessment: StabilityAssessment,
) -> None:
    if assessment.limiting_support_edge is None:
        return
    ids = set(assessment.limiting_support_edge)
    edge = [point for point in polygon if point.support_id in ids]
    if len(edge) == 2:
        draw.line((*project(edge[0]), *project(edge[1])), fill="#ef4444", width=6)
        midpoint = Point2D(
            x_m=(edge[0].x_m + edge[1].x_m) / 2, y_m=(edge[0].y_m + edge[1].y_m) / 2
        )
        _text(
            draw,
            project(midpoint),
            f"margin {assessment.stability_margin_nm:.1f} N·m",
            1,
            fill="#991b1b",
        )


def _panel(
    draw: ImageDraw.ImageDraw,
    origin: tuple[int, int],
    inputs: StabilityInput,
    assessment: StabilityAssessment,
) -> None:
    x, y = origin
    draw.rounded_rectangle(
        (x, y, x + 350, y + 510), radius=12, fill="#e2e8f0", outline="#64748b"
    )
    lines = [
        ("Mast case", inputs.mast_case.value),
        ("Extension", f"{inputs.extension_m:.2f} m"),
        ("Yaw", f"{inputs.yaw_rad:.2f} rad"),
        ("Elevation", f"{inputs.elevation_rad:.2f} rad"),
        ("Tank fill", f"{inputs.tank_fill_fraction:.0%}"),
        (
            "Slope",
            f"roll {inputs.slope_roll_rad:.2f}, pitch {inputs.slope_pitch_rad:.2f} rad",
        ),
        ("Safe now", str(assessment.stable_now)),
        ("Safe to move", str(assessment.safe_to_move)),
        ("Safe to clean", str(assessment.safe_to_clean)),
        ("Max extension", f"{assessment.maximum_extension_m:.2f} m"),
        ("Max yaw", f"±{assessment.maximum_yaw_rad:.2f} rad"),
        ("Max elevation", f"{assessment.maximum_elevation_rad:.2f} rad"),
        ("Parameter revision", assessment.parameter_revision),
    ]
    for index, (label, value) in enumerate(lines):
        _text(draw, (x + 18, y + 20 + index * 32), f"{label}: {value}", 0)


def _draw_margin_plot(
    path: Path, evaluator: StabilityEvaluator, inputs: StabilityInput
) -> None:
    image = Image.new("RGB", (1200, 600), "#ffffff")
    draw = ImageDraw.Draw(image)
    plot = (100, 70, 1120, 500)
    draw.rectangle(plot, outline="#64748b", width=2)
    _text(draw, (100, 25), "Stability margin across mast extension", 2)
    values: list[tuple[float, float]] = []
    for index in range(61):
        extension = evaluator.parameters.maximum_extension_m * index / 60
        assessment = evaluator.evaluate(
            inputs.model_copy(update={"extension_m": extension})
        )
        values.append((extension, assessment.stability_margin_nm))
    maximum_abs = max(20.0, *(abs(value) for _, value in values))
    zero_y = _plot_y(0.0, maximum_abs, plot)
    draw.line((plot[0], zero_y, plot[2], zero_y), fill="#dc2626", width=3)
    _text(draw, (plot[0] + 8, zero_y + 6), "reject threshold", 0, fill="#991b1b")
    points = [
        (
            plot[0]
            + int(
                (extension / evaluator.parameters.maximum_extension_m)
                * (plot[2] - plot[0])
            ),
            _plot_y(margin, maximum_abs, plot),
        )
        for extension, margin in values
    ]
    draw.line(points, fill="#2563eb", width=4)
    _text(draw, (plot[0], plot[3] + 25), "0 m", 0)
    _text(
        draw,
        (plot[2] - 65, plot[3] + 25),
        f"{evaluator.parameters.maximum_extension_m:.1f} m",
        0,
    )
    _text(draw, (plot[0] - 75, plot[1]), f"+{maximum_abs:.0f}", 0)
    _text(draw, (plot[0] - 75, plot[3] - 10), f"-{maximum_abs:.0f}", 0)
    image.save(path)


def _summary_row(
    scenario_id: str, seed: int, inputs: StabilityInput, assessment: StabilityAssessment
) -> dict[str, object]:
    return {
        "scenario_id": scenario_id,
        "seed": seed,
        "parameter_revision": assessment.parameter_revision,
        "mast_case": inputs.mast_case.value,
        "extension_m": inputs.extension_m,
        "yaw_rad": inputs.yaw_rad,
        "elevation_rad": inputs.elevation_rad,
        "tank_fill_fraction": inputs.tank_fill_fraction,
        "stable_now": assessment.stable_now,
        "safe_to_clean": assessment.safe_to_clean,
        "stability_margin_nm": assessment.stability_margin_nm,
        "reason_codes": ";".join(reason.value for reason in assessment.reasons),
    }


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _projector(
    polygon: tuple[SupportPoint, ...], com: Point2D, plot: tuple[int, int, int, int]
) -> "_Project":
    points = [*polygon, com, Point2D(x_m=-0.375, y_m=-0.2), Point2D(x_m=0.375, y_m=0.2)]
    extent = (
        max(
            1.0,
            *(
                abs(coordinate)
                for point in points
                for coordinate in (point.x_m, point.y_m)
            ),
        )
        * 1.35
    )
    center_x = (plot[0] + plot[2]) / 2
    center_y = (plot[1] + plot[3]) / 2
    scale = min(plot[2] - plot[0], plot[3] - plot[1]) / (2 * extent)

    def project(point: Point2D) -> tuple[int, int]:
        return int(center_x + point.x_m * scale), int(center_y - point.y_m * scale)

    return project


def _plot_y(value: float, maximum_abs: float, plot: tuple[int, int, int, int]) -> int:
    mid_y = (plot[1] + plot[3]) / 2
    return int(mid_y - value / maximum_abs * (plot[3] - plot[1]) / 2)


def _text(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    text: str,
    scale: int,
    *,
    fill: str = "#0f172a",
) -> None:
    font = ImageFont.load_default(size=12 + scale * 8)
    draw.text(position, text, font=font, fill=fill)


_Project: TypeAlias = Callable[[Point2D], tuple[int, int]]
