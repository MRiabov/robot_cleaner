"""Deterministic review renders and coverage reports for residential scene specs."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from robot_cleaner.shared.geometry.primitives.primitives import Polygon2D
from robot_cleaner.simulation.scene.infrastructure.construction.profiles import (
    FIXED_PROFILES,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObjectKind,
)

_COLORS = {
    SceneObjectKind.HOUSE: "#d9a679",
    SceneObjectKind.ELEVATION_WALL: "#b9784a",
    SceneObjectKind.PANE: "#63c7ee",
    SceneObjectKind.DRIVEWAY: "#a7a7a7",
    SceneObjectKind.LAWN: "#7cbf63",
    SceneObjectKind.ROAD: "#4e5660",
    SceneObjectKind.FOOTPATH: "#d7d0c4",
    SceneObjectKind.VEHICLE: "#b54343",
    SceneObjectKind.TREE_TRUNK: "#714b2d",
    SceneObjectKind.TREE_CANOPY: "#337a42",
    SceneObjectKind.HEDGE: "#245f31",
    SceneObjectKind.SHRUB: "#4e8d45",
    SceneObjectKind.RAILING: "#323a46",
    SceneObjectKind.OVERHEAD_WIRE: "#1f2937",
    SceneObjectKind.PLANTER: "#8a5b35",
    SceneObjectKind.BICYCLE: "#27364a",
    SceneObjectKind.BIN: "#3b4b47",
    SceneObjectKind.WALL: "#8a7464",
    SceneObjectKind.CLUTTER: "#d78b32",
    SceneObjectKind.NEIGHBOUR_HOUSE: "#91a6bc",
}


def render_scene_overview(scene: ResidentialSceneSpec, output_path: Path) -> Path:
    """Render a labelled top-down review image from neutral geometry only."""
    image = Image.new("RGB", (1200, 800), "#eff3f7")
    draw = ImageDraw.Draw(image)
    scale = 40.0
    origin = (260.0, 700.0)
    draw.text(
        (24, 20),
        f"M8 residential scene | {scene.profile_id} | seed {scene.seed}",
        fill="#172033",
        font=ImageFont.load_default(),
    )
    for item in scene.objects:
        geometry = item.geometry
        left = origin[0] + (geometry.center_x_m - geometry.size_x_m / 2.0) * scale
        right = origin[0] + (geometry.center_x_m + geometry.size_x_m / 2.0) * scale
        top = origin[1] - (geometry.center_y_m + geometry.size_y_m / 2.0) * scale
        bottom = origin[1] - (geometry.center_y_m - geometry.size_y_m / 2.0) * scale
        color = _COLORS.get(item.scene_object_kind, "#9676b3")
        outline = (
            "#25324a"
            if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
            else "#7d95ad"
        )
        draw.rectangle((left, top, right, bottom), fill=color, outline=outline, width=2)
        if item.scene_object_kind in {
            SceneObjectKind.HOUSE,
            SceneObjectKind.VEHICLE,
            SceneObjectKind.TREE_CANOPY,
        }:
            draw.text(
                (left + 3.0, top + 3.0),
                item.semantic_id.split(".")[-1],
                fill="#111827",
                font=ImageFont.load_default(),
            )
    _draw_polygon(draw, scene.stay_region, scale, origin, "#147d42", "stay")
    for region in scene.no_go_regions:
        _draw_polygon(draw, region, scale, origin, "#bd2735", "no-go")
    for pose in scene.approach_poses:
        x = origin[0] + pose.position.x_m * scale
        y = origin[1] - pose.position.y_m * scale
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill="#1948a8")
        draw.text(
            (x + 8, y - 6),
            pose.window_id,
            fill="#1948a8",
            font=ImageFont.load_default(),
        )
    draw.text(
        (820, 90),
        "Solid outline: collidable",
        fill="#25324a",
        font=ImageFont.load_default(),
    )
    draw.text(
        (820, 110),
        "Muted outline: visual-only context",
        fill="#7d95ad",
        font=ImageFont.load_default(),
    )
    draw.text(
        (820, 150), "Coverage tags:", fill="#172033", font=ImageFont.load_default()
    )
    for index, tag in enumerate(scene.coverage_tags):
        draw.text(
            (820, 172 + 18 * index), tag, fill="#172033", font=ImageFont.load_default()
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)
    return output_path


def write_coverage_report(output_path: Path) -> Path:
    """Write a deterministic fixed-profile-to-coverage-tag report."""
    lines = ["profile_id,coverage_tags"]
    lines.extend(
        f"{profile.profile_id},{'|'.join(profile.coverage_tags)}"
        for profile in FIXED_PROFILES
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def _draw_polygon(
    draw: ImageDraw.ImageDraw,
    polygon: Polygon2D,
    scale: float,
    origin: tuple[float, float],
    color: str,
    label: str,
) -> None:
    points = [
        (origin[0] + point.x_m * scale, origin[1] - point.y_m * scale)
        for point in polygon.vertices
    ]
    draw.line(points + [points[0]], fill=color, width=3)
    draw.text(points[0], label, fill=color, font=ImageFont.load_default())
