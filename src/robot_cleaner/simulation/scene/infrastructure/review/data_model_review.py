"""Debug-only projected-bounds renderer; never M8 visual acceptance proof."""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from json import dumps
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    ISOLATED_VIEW_IDS,
    SCENE_VIEW_IDS,
    CameraManifest,
    ReviewUnit,
    VisualReview,
)
from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import (
    GEOMETRY_KERNEL_REVISION,
    world_frame_bounds,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

RENDERER_REVISION = "m8-bounds-diagram-debug-v1"
CAMERA_REVISION = "m8-canonical-cameras-v1"
OVERLAYS = (
    "solid",
    "wireframe",
    "face-normal",
    "semantic-id",
    "world-frame-bounds",
    "collision-proxy",
    "scale-reference",
)
FIXTURE_IDS = ("box", "sloped-gable", "imported-mesh-proxy", "complete-scene")
_DEBUG_VIEW_RESOLUTION = (640, 480)


def render_m8_review_unit(
    fixture_id: str,
    output_dir: Path,
    scene: ResidentialSceneSpec | None = None,
) -> ReviewUnit:
    """Render an optional geometry-debug diagram, explicitly excluded from review gates."""
    if fixture_id not in FIXTURE_IDS:
        raise ValueError(f"unknown M8 review data-model ID: {fixture_id}")
    if scene is None:
        scene = _default_review_scene()
    views = SCENE_VIEW_IDS if fixture_id == "complete-scene" else ISOLATED_VIEW_IDS
    output_dir.mkdir(parents=True, exist_ok=True)
    digester = sha256()
    for view_id in views:
        image = _draw_review_view(fixture_id, view_id, scene)
        target = output_dir / f"{view_id}.png"
        image.resize(_DEBUG_VIEW_RESOLUTION, Image.Resampling.LANCZOS).save(
            target, compress_level=1
        )
        digester.update(target.read_bytes())
    contact_sheet = _contact_sheet(output_dir, views)
    contact_sheet.save(output_dir / "contact-sheet.png", compress_level=1)
    digester.update((output_dir / "contact-sheet.png").read_bytes())
    camera = CameraManifest(
        camera_revision=CAMERA_REVISION,
        view_ids=views,
        overlays=OVERLAYS,
    )
    (output_dir / "camera-manifest.json").write_text(
        camera.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    data_model_digest = _digest(
        {
            "fixture_id": fixture_id,
            "scene": scene.model_dump(mode="json")
            if fixture_id == "complete-scene"
            else fixture_id,
            "renderer_revision": RENDERER_REVISION,
            "geometry_kernel_revision": GEOMETRY_KERNEL_REVISION,
            "camera": camera.model_dump(mode="json"),
        }
    )
    return ReviewUnit(
        review_unit_id=f"fixture.{fixture_id}",
        data_model_digest=data_model_digest,
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        renderer_revision=RENDERER_REVISION,
        camera_manifest=camera,
        semantic_ids=(
            tuple(item.semantic_id for item in scene.objects)
            if fixture_id == "complete-scene"
            else (f"fixture.{fixture_id}",)
        ),
    )


@lru_cache(maxsize=1)
def _default_review_scene() -> ResidentialSceneSpec:
    """Reuse kept debug input within one process without hiding file repeatability."""
    return ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")


def write_fixture_review(
    unit: ReviewUnit,
    scene_artifacts_dir: Path,
    visual_review_path: Path,
    reviewer_run_id: str,
) -> VisualReview:
    """Reject attempts to promote optional bounds diagrams into review records."""
    del unit, scene_artifacts_dir, visual_review_path, reviewer_run_id
    raise RuntimeError("M8_DEBUG_DIAGRAM_CANNOT_WRITE_VISUAL_REVIEW")


def _draw_review_view(
    fixture_id: str, view_id: str, scene: ResidentialSceneSpec
) -> Image.Image:
    image = Image.new("RGB", (1280, 960), "#e8edf2")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text(
        (28, 24),
        f"DEBUG BOUNDS DIAGRAM — NOT A 3D DETECTION | {fixture_id} | {view_id}",
        fill="#172033",
        font=font,
    )
    _grid(draw)
    if fixture_id == "complete-scene":
        _scene_shape(draw, view_id, scene)
    else:
        _fixture_shape(draw, fixture_id, view_id)
    _overlays(draw, fixture_id, view_id)
    return image


def _grid(draw: ImageDraw.ImageDraw) -> None:
    for coordinate in range(80, 860, 40):
        draw.line((coordinate, 80, coordinate, 860), fill="#c7d2de")
        draw.line((80, coordinate, 860, coordinate), fill="#c7d2de")
    draw.rectangle((80, 80, 860, 860), outline="#4b6278", width=2)
    draw.text(
        (82, 870),
        "grid: 1 m major / 0.5 m minor | robot reference: 0.75 m",
        fill="#172033",
    )


def _fixture_shape(draw: ImageDraw.ImageDraw, fixture_id: str, view_id: str) -> None:
    bounds = _oriented_bounds(view_id)
    if fixture_id == "sloped-gable":
        left, top, right, bottom = bounds
        ridge_x = (left + right) // 2
        draw.polygon(
            (
                (left, bottom),
                (left, top + 110),
                (ridge_x, top),
                (right, top + 110),
                (right, bottom),
            ),
            fill="#b9784a",
            outline="#172033",
        )
        draw.line((left, top + 110, right, top + 110), fill="#172033", width=3)
    elif fixture_id == "imported-mesh-proxy":
        left, top, right, bottom = bounds
        draw.polygon(
            (
                (left + 10, bottom - 30),
                (left + 80, top + 30),
                (right - 30, top + 70),
                (right + 10, bottom - 30),
            ),
            fill="#6c7d90",
            outline="#172033",
        )
        draw.rectangle(
            (left + 30, bottom - 120, right - 10, bottom), outline="#dc2626", width=4
        )
    else:
        draw.rectangle(bounds, fill="#9ab5d1", outline="#172033", width=3)
        if view_id in {"front", "rear"}:
            draw.rectangle(
                (bounds[0] + 85, bounds[1] + 110, bounds[0] + 145, bounds[3]),
                fill="#475569",
            )
        elif view_id in {"left", "right"}:
            draw.rectangle(
                (bounds[0], bounds[1] + 70, bounds[2], bounds[1] + 130), fill="#475569"
            )
    if view_id.startswith("perspective"):
        draw.line((320, 320, 390, 250), fill="#172033", width=3)
        draw.line((620, 320, 690, 250), fill="#172033", width=3)
    draw.text((330, 615), f"semantic: fixture.{fixture_id}", fill="#172033")


def _scene_shape(
    draw: ImageDraw.ImageDraw, view_id: str, scene: ResidentialSceneSpec
) -> None:
    """Draw the bounds of every compiled scene object from the actual neutral scene output."""
    side_elevation = view_id in {
        "street",
        "front-elevation-normal",
        "oblique",
        "robot-height",
        "cleaning-head",
    }
    if side_elevation:
        x_min, y_min = -8.0, -0.2

        def project(x_m: float, y_m: float, z_m: float) -> tuple[float, float]:
            del y_m
            return (100.0 + (x_m - x_min) * 26.0, 760.0 - (z_m - y_min) * 70.0)

    else:
        x_min, y_min = -8.0, -5.0

        def project(x_m: float, y_m: float, z_m: float) -> tuple[float, float]:
            del z_m
            return (100.0 + (x_m - x_min) * 26.0, 760.0 - (y_m - y_min) * 26.0)

    palette = ("#8ba9c3", "#d3a06e", "#6d7f92", "#62aac4", "#92b86f", "#b58b62")
    drawn = 0
    for item in sorted(
        scene.objects, key=lambda scene_object: scene_object.semantic_id
    ):
        bounds = world_frame_bounds(item.geometry.shared_geometry)
        if bounds is None:
            continue
        if not _include_in_scene_view(bounds, view_id):
            continue
        if side_elevation:
            left, bottom = project(bounds.minimum.x_m, 0.0, bounds.minimum.z_m)
            right, top = project(bounds.maximum.x_m, 0.0, bounds.maximum.z_m)
        else:
            left, bottom = project(bounds.minimum.x_m, bounds.minimum.y_m, 0.0)
            right, top = project(bounds.maximum.x_m, bounds.maximum.y_m, 0.0)
        if right - left < 1.0 or bottom - top < 1.0:
            continue
        fill = palette[drawn % len(palette)]
        outline = (
            "#172033"
            if item.interaction_role.value != "KINEMATIC_VISUAL"
            else "#718096"
        )
        draw.rectangle((left, top, right, bottom), fill=fill, outline=outline, width=1)
        if drawn % 24 == 0:
            draw.text((left + 2.0, top + 2.0), item.semantic_id, fill="#172033")
        drawn += 1
    draw.rectangle((100, 80, 828, 760), outline="#172033", width=2)
    draw.text(
        (110, 775), f"compiled objects: {drawn} | projection: {view_id}", fill="#172033"
    )


def _include_in_scene_view(bounds: Bounds3D, view_id: str) -> bool:
    """Select view-local bounds by coordinates only, never semantic type labels."""
    center_x_m = (bounds.minimum.x_m + bounds.maximum.x_m) / 2.0
    center_y_m = (bounds.minimum.y_m + bounds.maximum.y_m) / 2.0
    if view_id == "street":
        return center_y_m < 8.0
    if view_id == "cleaning-head":
        return True
    if view_id in {"front-elevation-normal", "robot-height"}:
        return 6.5 <= center_y_m <= 14.0
    if view_id == "side-access":
        return center_x_m <= 2.0
    if view_id == "backyard":
        return center_y_m >= 11.0
    return True


def _overlays(draw: ImageDraw.ImageDraw, fixture_id: str, view_id: str) -> None:
    draw.rectangle((890, 80, 1240, 860), fill="#f8fafc", outline="#4b6278")
    lines = (
        "solid + wireframe: navy edges",
        "normal: green arrows",
        "bounds: amber envelope",
        "collision: red proxy",
        "semantic/member ID: labels",
        f"view={view_id}",
        f"unit=fixture.{fixture_id}",
    )
    for index, line in enumerate(lines):
        draw.text((910, 115 + index * 34), line, fill="#172033")
    draw.line((510, 420, 510, 350), fill="#15803d", width=5)
    draw.polygon(((510, 340), (500, 360), (520, 360)), fill="#15803d")
    draw.rectangle((280, 270, 660, 630), outline="#d97706", width=3)
    draw.rectangle((300, 300, 640, 610), outline="#dc2626", width=2)


def _oriented_bounds(view_id: str) -> tuple[int, int, int, int]:
    if view_id == "rear":
        return (350, 320, 590, 600)
    if view_id in {"left", "right"}:
        return (390, 290, 550, 630)
    if view_id == "top":
        return (300, 390, 640, 540)
    if view_id == "bottom":
        return (340, 410, 600, 550)
    return (320, 320, 620, 600)


def _contact_sheet(output_dir: Path, views: tuple[str, ...]) -> Image.Image:
    sheet = Image.new("RGB", _DEBUG_VIEW_RESOLUTION, "#ffffff")
    for index, view_id in enumerate(views):
        with Image.open(output_dir / f"{view_id}.png") as source:
            thumbnail = source.resize((160, 120))
        sheet.paste(thumbnail, ((index % 4) * 160, (index // 4) * 120))
    return sheet


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
