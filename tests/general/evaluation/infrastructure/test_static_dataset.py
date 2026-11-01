"""Unit tests for the renderer-neutral static dataset writer."""
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownArgumentType=false

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import cast

import numpy as np
import OpenImageIO as oiio
import pytest
from PIL import Image

from robot_cleaner.evaluation.infrastructure.corpus.static_dataset import (
    write_static_dataset_frame,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    Matrix4,
    RenderPass,
    RenderPassOutput,
    RenderSampleSuccess,
)

WIDTH = 8
HEIGHT = 6


def test_writes_policy_and_truth_tree_from_offline_success(tmp_path: Path) -> None:
    sample = _sample(tmp_path)

    frame = write_static_dataset_frame(
        tmp_path,
        sample,
        view_id="lot-entry",
        resolution_px=(WIDTH, HEIGHT),
        pose=((0.0, -5.0, 1.5), (0.0, 0.0, 1.2), (0.0, 0.0, 1.0)),
        vertical_fov_deg=46.0,
        near_plane_m=0.05,
        far_plane_m=220.0,
    )

    dataset = tmp_path / "dataset" / "lot-entry"
    assert (dataset / "policy" / "rgb.png").is_file()
    depth = np.load(dataset / "policy" / "depth.npy")
    semantic = np.load(dataset / "training-truth" / "semantic.npy")
    normal = np.load(dataset / "training-truth" / "normal.npy")
    assert depth.shape == (HEIGHT, WIDTH)
    assert semantic.shape == (HEIGHT, WIDTH)
    assert normal.shape == (HEIGHT, WIDTH, 3)
    # Semantic labels are the crisp integer indices carried by the artifact.
    assert set(np.unique(semantic).tolist()).issubset({0, 2, 5})
    assert frame["semantic_index"] == {2: "house.main", 5: "terrain.lot"}
    assert frame["visible_semantic_labels"] == ("house.main", "terrain.lot")
    focal_length_px = cast(tuple[float, float], frame["focal_length_px"])
    assert focal_length_px[0] > 0.0


def test_antialiased_semantic_pixels_collapse_to_background(tmp_path: Path) -> None:
    sample = _sample(tmp_path, semantic_fill=3.4)

    write_static_dataset_frame(
        tmp_path,
        sample,
        view_id="v",
        resolution_px=(WIDTH, HEIGHT),
        pose=((0.0, -5.0, 1.5), (0.0, 0.0, 1.2), (0.0, 0.0, 1.0)),
        vertical_fov_deg=46.0,
        near_plane_m=0.05,
        far_plane_m=220.0,
    )

    semantic = np.load(tmp_path / "dataset" / "v" / "training-truth" / "semantic.npy")
    # 3.4 rounds to 3, which is not a known index (2, 5) -> dropped to background.
    assert np.array_equal(semantic, np.zeros((HEIGHT, WIDTH), dtype=semantic.dtype))


def test_missing_pass_fails_closed(tmp_path: Path) -> None:
    sample = _sample(tmp_path)
    reduced = RenderSampleSuccess(
        sample_id=sample.sample_id,
        camera_id=sample.camera_id,
        frame_id=sample.frame_id,
        camera_world_frame_matrix=sample.camera_world_frame_matrix,
        artifacts=tuple(
            item for item in sample.artifacts if item.pass_id is not RenderPass.DEPTH
        ),
        timings_s=sample.timings_s,
        depth_landmarks_m=sample.depth_landmarks_m,
        semantic_pixel_counts=sample.semantic_pixel_counts,
    )

    with pytest.raises(ValueError, match="STATIC_DATASET_MISSING_PASS"):
        write_static_dataset_frame(
            tmp_path,
            reduced,
            view_id="v",
            resolution_px=(WIDTH, HEIGHT),
            pose=((0.0, -5.0, 1.5), (0.0, 0.0, 1.2), (0.0, 0.0, 1.0)),
            vertical_fov_deg=46.0,
            near_plane_m=0.05,
            far_plane_m=220.0,
        )


def _sample(tmp_path: Path, *, semantic_fill: float = 2.0) -> RenderSampleSuccess:
    rgb_path = tmp_path / "src-rgb.png"
    depth_path = tmp_path / "src-depth.exr"
    normal_path = tmp_path / "src-normal.exr"
    semantic_path = tmp_path / "src-semantic.exr"
    Image.fromarray(np.full((HEIGHT, WIDTH, 3), 128, dtype=np.uint8)).save(rgb_path)
    _write_exr(depth_path, np.full((HEIGHT, WIDTH, 1), 3.5, dtype=np.float32))
    _write_exr(normal_path, np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32))
    semantic = np.full((HEIGHT, WIDTH, 1), semantic_fill, dtype=np.float32)
    if semantic_fill == 2.0:
        # Two labelled regions so both index entries are visible.
        semantic[:, WIDTH // 2 :, 0] = 5.0
    _write_exr(semantic_path, semantic)
    index = {2: "house.main", 5: "terrain.lot"}
    return RenderSampleSuccess(
        sample_id="s",
        camera_id="lot-entry",
        frame_id="static",
        camera_world_frame_matrix=cast(
            Matrix4,
            tuple(
                1.0 if column == row else 0.0 for row in range(4) for column in range(4)
            ),
        ),
        artifacts=(
            _capture_file_entry(RenderPass.RGB, rgb_path, "uint8", (HEIGHT, WIDTH, 3)),
            _capture_file_entry(
                RenderPass.DEPTH, depth_path, "float32", (HEIGHT, WIDTH)
            ),
            _capture_file_entry(
                RenderPass.NORMAL, normal_path, "float16", (HEIGHT, WIDTH, 3)
            ),
            _capture_file_entry(
                RenderPass.SEMANTIC_ID,
                semantic_path,
                "float32",
                (HEIGHT, WIDTH),
                index=index,
            ),
        ),
        timings_s={"render_s": 0.1},
        depth_landmarks_m=(3.5,),
        semantic_pixel_counts={
            "house.main": HEIGHT * WIDTH // 2,
            "terrain.lot": HEIGHT * WIDTH // 2,
        }
        if semantic_fill == 2.0
        else {"house.main": 1},
    )


def _capture_file_entry(
    pass_id: RenderPass,
    path: Path,
    dtype: str,
    shape: tuple[int, ...],
    *,
    index: dict[int, str] | None = None,
) -> RenderPassOutput:
    media = "image/png" if pass_id is RenderPass.RGB else "image/x-exr"
    return RenderPassOutput(
        pass_id=pass_id,
        path=path.resolve(),
        sha256=_digest(path),
        media_type=media,
        dtype=dtype,
        shape=shape,
        index=index or {},
    )


def _write_exr(path: Path, pixels: np.ndarray) -> None:
    spec = oiio.ImageSpec(pixels.shape[1], pixels.shape[0], pixels.shape[2], "float")
    output = oiio.ImageOutput.create(str(path))
    assert output is not None
    output.open(str(path), spec)
    output.write_image(pixels)
    output.close()


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()
