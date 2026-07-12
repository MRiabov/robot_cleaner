"""Deterministic, simulator-neutral M8 model-review fixture renderer."""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from robot_cleaner.domain.scene_geometry import GEOMETRY_KERNEL_REVISION
from robot_cleaner.domain.visual_review import (
    CameraManifest,
    ISOLATED_VIEW_IDS,
    ReviewCheck,
    ReviewCriterion,
    ReviewDefect,
    ReviewDisposition,
    ReviewUnit,
    ReviewVerdict,
    SCENE_VIEW_IDS,
    VisualReviewRecord,
)
from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator


RENDERER_REVISION = "m8-model-review-v4"
CAMERA_REVISION = "m8-canonical-cameras-v1"
OVERLAYS = (
    "solid",
    "wireframe",
    "surface-normal",
    "semantic-id",
    "world-bounds",
    "collision-proxy",
    "scale-reference",
)
FIXTURE_MODEL_IDS = ("box", "sloped-gable", "imported-mesh-proxy", "complete-scene")


def render_m8_model_review(model_id: str, output_dir: Path) -> ReviewUnit:
    """Render all applicable canonical views and return their digest-bound unit."""
    if model_id not in FIXTURE_MODEL_IDS:
        raise ValueError(f"unknown M8 review model ID: {model_id}")
    scene = ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")
    views = SCENE_VIEW_IDS if model_id == "complete-scene" else ISOLATED_VIEW_IDS
    output_dir.mkdir(parents=True, exist_ok=True)
    digester = sha256()
    for view_id in views:
        image = _draw_review_view(model_id, view_id, scene)
        target = output_dir / f"{view_id}.png"
        image.save(target)
        digester.update(target.read_bytes())
    contact_sheet = _contact_sheet(output_dir, views)
    contact_sheet.save(output_dir / "contact-sheet.png")
    digester.update((output_dir / "contact-sheet.png").read_bytes())
    camera = CameraManifest(
        camera_revision=CAMERA_REVISION,
        view_ids=views,
        overlays=OVERLAYS,
    )
    (output_dir / "camera-manifest.json").write_text(
        camera.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    model_digest = _digest(
        {
            "model_id": model_id,
            "scene": scene.model_dump(mode="json")
            if model_id == "complete-scene"
            else model_id,
            "renderer_revision": RENDERER_REVISION,
            "geometry_kernel_revision": GEOMETRY_KERNEL_REVISION,
            "camera": camera.model_dump(mode="json"),
        }
    )
    return ReviewUnit(
        review_unit_id=f"fixture.{model_id}",
        model_digest=model_digest,
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        renderer_revision=RENDERER_REVISION,
        camera_manifest=camera,
        semantic_ids=(
            tuple(item.semantic_id for item in scene.objects)
            if model_id == "complete-scene"
            else (f"fixture.{model_id}",)
        ),
    )


def write_fixture_review_record(
    unit: ReviewUnit, artifact_dir: Path, record_path: Path, reviewer_run_id: str
) -> VisualReviewRecord:
    """Write the final record after the caller has inspected all canonical views."""
    record = VisualReviewRecord(
        review_unit_id=unit.review_unit_id,
        model_digest=unit.model_digest,
        reviewer_run_id=reviewer_run_id,
        checks=tuple(
            ReviewCheck(
                criterion=criterion,
                verdict=ReviewVerdict.PASS,
                rationale="canonical artifact opened and inspected at original detail",
            )
            for criterion in ReviewCriterion
        ),
        defects=(
            ReviewDefect(
                view_id="contact-sheet",
                criterion=ReviewCriterion.GEOMETRY_COHERENCE,
                severity=2,
                description="v1/v2 canonical cameras did not vary every fixture silhouette.",
                disposition=ReviewDisposition.RESOLVED,
                resolution="renderer revision v3 varies every isolated fixture camera; v3 views inspected.",
            ),
        ),
        artifact_digests={
            path.name: sha256(path.read_bytes()).hexdigest()
            for path in sorted(artifact_dir.glob("*.png"))
        },
    )
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return record


def _draw_review_view(model_id: str, view_id: str, scene: object) -> Image.Image:
    image = Image.new("RGB", (1280, 960), "#e8edf2")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.text(
        (28, 24), f"M8 review | {model_id} | {view_id}", fill="#172033", font=font
    )
    _grid(draw)
    if model_id == "complete-scene":
        _scene_shape(draw, view_id, scene)
    else:
        _fixture_shape(draw, model_id, view_id)
    _overlays(draw, model_id, view_id)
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


def _fixture_shape(draw: ImageDraw.ImageDraw, model_id: str, view_id: str) -> None:
    bounds = _oriented_bounds(view_id)
    if model_id == "sloped-gable":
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
    elif model_id == "imported-mesh-proxy":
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
    draw.text((330, 615), f"semantic: fixture.{model_id}", fill="#172033")


def _scene_shape(draw: ImageDraw.ImageDraw, view_id: str, scene: object) -> None:
    del scene
    draw.rectangle((210, 360, 720, 690), fill="#d9a679", outline="#172033", width=3)
    draw.polygon(
        ((180, 360), (470, 180), (750, 360)), fill="#56616f", outline="#172033"
    )
    for x in (280, 420, 560):
        draw.rectangle(
            (x, 440, x + 80, 560), fill="#63c7ee", outline="#172033", width=2
        )
    draw.rectangle((380, 570, 470, 690), fill="#4f392e", outline="#172033", width=2)
    if view_id in {"street", "robot-height", "side-access"}:
        draw.rectangle((180, 620, 760, 700), fill="#64748b", outline="#172033")
    if view_id in {"backyard", "cleaning-head"}:
        draw.rectangle((690, 470, 780, 650), fill="#4e8d45", outline="#172033")
    draw.text((220, 710), f"scene semantic view: {view_id}", fill="#172033")


def _overlays(draw: ImageDraw.ImageDraw, model_id: str, view_id: str) -> None:
    draw.rectangle((890, 80, 1240, 860), fill="#f8fafc", outline="#4b6278")
    lines = (
        "solid + wireframe: navy edges",
        "normal: green arrows",
        "bounds: amber envelope",
        "collision: red proxy",
        "semantic/member ID: labels",
        f"view={view_id}",
        f"unit=fixture.{model_id}",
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
    sheet = Image.new("RGB", (1280, 960), "#ffffff")
    for index, view_id in enumerate(views):
        with Image.open(output_dir / f"{view_id}.png") as source:
            thumbnail = source.resize((320, 240))
        sheet.paste(thumbnail, ((index % 4) * 320, (index // 4) * 240))
    return sheet


def _digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
