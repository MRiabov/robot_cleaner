"""Renderer-neutral static dataset writer for offline render results.

Consumes an :class:`OfflineRenderResult` produced by any offline backend and
writes the canonical per-view dataset tree plus review previews. The arrangement and
manifest schema are preserved from the Genesis review path so downstream truth
binding, probe adequacy, and DQA acceptance contracts remain valid:

    <output>/dataset/<view>/policy/rgb.png
    <output>/dataset/<view>/policy/depth.npy
    <output>/dataset/<view>/training-truth/semantic.npy
    <output>/dataset/<view>/training-truth/normal.npy

Pixels originate from the backend's compressed pass artifacts (PNG/EXR); this
writer re-materialises them into the established ``.npy`` truth format. The
format itself is scheduled for a separate compression upgrade and is preserved
here deliberately to avoid mixing an unrelated change into the renderer transfer.
"""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false

from __future__ import annotations

from hashlib import sha256
from math import radians, tan
from pathlib import Path

import numpy as np
import OpenImageIO as oiio
from PIL import Image

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    CameraPose,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    RenderPass,
    RenderPassOutput,
    RenderSampleSuccess,
)

DATASET_ROOT = "dataset"


def write_static_dataset_frame(
    output_dir: Path,
    sample: RenderSampleSuccess,
    *,
    view_id: str,
    resolution_px: tuple[int, int],
    pose: CameraPose,
    vertical_fov_deg: float,
    near_plane_m: float,
    far_plane_m: float,
) -> dict[str, object]:
    """Write one view's policy/truth tree from an offline render success.

    Returns the frame manifest dict matching the established dataset schema.
    """
    artifacts = {
        scene_artifact.pass_id: scene_artifact for scene_artifact in sample.artifacts
    }
    _require_passes(artifacts, view_id)

    rgb = _read_rgb(artifacts[RenderPass.RGB])
    depth = _read_scalar(artifacts[RenderPass.DEPTH])
    # Sky/background "no-hit" pixels come back as a large sentinel; bound them to
    # the far plane so the stored depth is finite and usable as ML truth.
    depth = np.minimum(np.nan_to_num(depth, posinf=far_plane_m), far_plane_m).astype(
        np.float32, copy=False
    )
    normal = _read_vector(artifacts[RenderPass.NORMAL])
    semantic, semantic_index = _read_indexed(artifacts[RenderPass.SEMANTIC_ID])

    frame_dir = output_dir / DATASET_ROOT / view_id
    paths = {
        "rgb": frame_dir / "policy" / "rgb.png",
        "depth": frame_dir / "policy" / "depth.npy",
        "semantic": frame_dir / "training-truth" / "semantic.npy",
        "normal": frame_dir / "training-truth" / "normal.npy",
    }
    paths["rgb"].parent.mkdir(parents=True, exist_ok=True)
    paths["semantic"].parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).save(paths["rgb"])
    np.save(paths["depth"], depth, allow_pickle=False)
    np.save(paths["semantic"], semantic, allow_pickle=False)
    np.save(paths["normal"], normal, allow_pickle=False)

    focal = resolution_px[1] / (2.0 * tan(radians(vertical_fov_deg) / 2.0))
    return {
        "camera_id": view_id,
        "resolution_px": resolution_px,
        "job_site_position_m": pose[0],
        "job_site_lookat_m": pose[1],
        "job_site_up": pose[2],
        "vertical_fov_deg": vertical_fov_deg,
        "focal_length_px": (focal, focal),
        "principal_point_px": (
            (resolution_px[0] - 1) / 2.0,
            (resolution_px[1] - 1) / 2.0,
        ),
        "near_plane_m": near_plane_m,
        "far_plane_m": far_plane_m,
        "semantic_granularity": "STABLE_RENDERER_SEMANTIC_ID",
        "semantic_index": semantic_index,
        "visible_semantic_labels": tuple(
            sorted(
                semantic_index[int(value)]
                for value in np.unique(semantic)
                if int(value) in semantic_index
            )
        ),
        "artifacts": {
            channel: {
                "relative_path": path.relative_to(output_dir).as_posix(),
                "digest": _digest_file(path),
            }
            for channel, path in paths.items()
        },
    }


def semantic_preview(semantic: np.ndarray) -> np.ndarray:
    """Repeatable false-colour preview of an integer semantic label image."""
    values = semantic.astype(np.int64, copy=False)
    output = np.zeros((*values.shape[:2], 3), dtype=np.uint8)
    visible = values > 0
    output[..., 0][visible] = (values[visible] * 73 + 41) % 255
    output[..., 1][visible] = (values[visible] * 151 + 83) % 255
    output[..., 2][visible] = (values[visible] * 199 + 127) % 255
    return output


def _require_passes(
    artifacts: dict[RenderPass, RenderPassOutput], view_id: str
) -> None:
    required = {
        RenderPass.RGB,
        RenderPass.DEPTH,
        RenderPass.NORMAL,
        RenderPass.SEMANTIC_ID,
    }
    missing = required - set(artifacts)
    if missing:
        raise ValueError(
            "STATIC_DATASET_MISSING_PASS:"
            + view_id
            + ":"
            + ",".join(sorted(item.value for item in missing))
        )


def _read_rgb(scene_artifact: RenderPassOutput) -> np.ndarray:
    with Image.open(scene_artifact.path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.uint8)


def _read_scalar(scene_artifact: RenderPassOutput) -> np.ndarray:
    return _read_exr(scene_artifact.path)[..., 0].astype(np.float32, copy=False)


def _read_vector(scene_artifact: RenderPassOutput) -> np.ndarray:
    return _read_exr(scene_artifact.path)[..., :3].astype(np.float32, copy=False)


def _read_indexed(
    scene_artifact: RenderPassOutput,
) -> tuple[np.ndarray, dict[int, str]]:
    pixels = _read_exr(scene_artifact.path)[..., 0]
    labels = np.rint(pixels).astype(np.int32)
    # Drop antialiased edge pixels that do not resolve to a known index so
    # the persisted label image only carries crisp integer identities.
    known = np.zeros(labels.shape, dtype=bool)
    for index in scene_artifact.index:
        known |= labels == index
    labels[~known] = 0
    return labels, dict(scene_artifact.index)


def _read_exr(path: Path) -> np.ndarray:
    image = oiio.ImageInput.open(str(path))
    if image is None:
        raise ValueError(f"STATIC_DATASET_EXR_OPEN_FAILED:{path.name}")
    try:
        channels = image.spec().nchannels
        pixels = np.asarray(image.read_image(0, 0, 0, channels, "float"))
        if pixels.ndim == 2:
            pixels = pixels[..., np.newaxis]
        return pixels
    finally:
        image.close()


def _digest_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
