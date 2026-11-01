"""Storage and review artifacts for M9 robot-mounted raster capture."""

from hashlib import sha256
from numbers import Integral
from pathlib import Path
from time import perf_counter
from typing import Protocol, cast

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    CaptureChannelFile,
)
from robot_cleaner.evaluation.infrastructure.corpus.robot_sensor_rig import (
    CameraRole,
    RobotMountedCameraCapture,
)
from robot_cleaner.runtime.features.control_loop.models.policy_observation import (
    CameraCalibration,
)
from robot_cleaner.simulation.genesis.geometry.openusd import RuntimeEntityProtocol


class CaptureCamera(Protocol):
    _visualizer: object

    def render(self, **kwargs: object) -> tuple[object, object, object, object]: ...


class CaptureRobot(Protocol):
    idx: int


def capture_all_camera_channels(
    cameras: dict[CameraRole, CaptureCamera],
    calibrations: dict[CameraRole, CameraCalibration],
    runtime_entities: dict[str, RuntimeEntityProtocol],
    robot: CaptureRobot,
    output_dir: Path,
    *,
    scene_artifacts_root: Path | None = None,
) -> tuple[tuple[RobotMountedCameraCapture, ...], dict[str, str]]:
    """Write synchronized policy/training payloads and inspectable PNG views."""
    root = scene_artifacts_root or output_dir
    try:
        output_dir.relative_to(root)
    except ValueError as error:
        raise ValueError(
            "M9_SENSOR_CAPTURE_OUTPUT_OUTSIDE_SCENE_ARTIFACTS_ROOT"
        ) from error
    entity_semantics = _entity_semantics(runtime_entities, robot)
    captures: list[RobotMountedCameraCapture] = []
    review_digests: dict[str, str] = {}
    rgb_review_paths: list[Path] = []
    for role in CameraRole:
        camera = cameras[role]
        render_started = perf_counter()
        rgb, depth, semantic, normal = camera.render(
            rgb=True,
            depth=True,
            segmentation=True,
            colorize_seg=False,
            normal=True,
            force_render=True,
        )
        render_elapsed_s = perf_counter() - render_started
        arrays = _require_channels((rgb, depth, semantic, normal), calibrations[role])
        rgb_array, depth_array, semantic_array, normal_array = arrays
        stable_semantic, semantic_index = _compact_semantic_labels(
            semantic_array,
            entity_semantics,
            getattr(camera._visualizer, "segmentation_idx_dict"),
        )
        role_dir = output_dir / role.value
        rgb_path = role_dir / "policy" / "rgb.png"
        depth_path = role_dir / "policy" / "depth.npy"
        semantic_path = role_dir / "training-truth" / "semantic.npy"
        normal_path = role_dir / "training-truth" / "normal.npy"
        _save_array(rgb_path, rgb_array, image=True)
        _save_array(depth_path, depth_array)
        _save_array(semantic_path, stable_semantic)
        _save_array(normal_path, normal_array)
        review_paths = _write_review_images(
            role,
            role_dir / "review",
            rgb_array,
            depth_array,
            stable_semantic,
            normal_array,
        )
        rgb_review_paths.append(review_paths[0])
        review_digests.update(
            {
                path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
                for path in review_paths
            }
        )
        visible_labels = tuple(
            sorted(
                semantic_index[int(value)]
                for value in np.unique(stable_semantic)
                if int(value) >= 0
            )
        )
        captures.append(
            RobotMountedCameraCapture(
                role=role,
                calibration=calibrations[role],
                rgb=_capture_file_entry(rgb_path, rgb_array, root, "image/png"),
                depth=_capture_file_entry(depth_path, depth_array, root),
                semantic=_capture_file_entry(semantic_path, stable_semantic, root),
                normal=_capture_file_entry(normal_path, normal_array, root),
                semantic_index=semantic_index,
                visible_semantic_labels=visible_labels,
                render_elapsed_s=render_elapsed_s,
            )
        )
    contact_sheet = output_dir / "robot-view-contact-sheet.png"
    _write_contact_sheet(tuple(rgb_review_paths), contact_sheet)
    review_digests[contact_sheet.relative_to(root).as_posix()] = sha256(
        contact_sheet.read_bytes()
    ).hexdigest()
    return tuple(captures), review_digests


def _require_channels(
    channels: tuple[object, object, object, object],
    calibration: CameraCalibration,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if any(channel is None for channel in channels):
        raise RuntimeError("M9_SENSOR_CAPTURE_CHANNEL_MISSING")
    arrays = cast(
        tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
        tuple(np.asarray(channel) for channel in channels),
    )
    expected = (calibration.height_px, calibration.width_px)
    if any(array.shape[:2] != expected for array in arrays):
        raise RuntimeError("M9_SENSOR_CAPTURE_CHANNEL_RESOLUTION_MISMATCH")
    return arrays


def _entity_semantics(
    runtime_entities: dict[str, RuntimeEntityProtocol], robot: CaptureRobot
) -> dict[int, str]:
    semantics: dict[int, str] = {}
    for semantic_id, entity in sorted(runtime_entities.items()):
        semantics.setdefault(int(getattr(entity, "idx")), semantic_id)
    semantics[int(robot.idx)] = "robot"
    return semantics


def _compact_semantic_labels(
    array: np.ndarray,
    entity_semantics: dict[int, str],
    renderer_index: dict[object, object],
) -> tuple[np.ndarray, dict[int, str]]:
    compact = {
        int(compact_id): entity_semantics[int(entity_id)]
        for compact_id, entity_id in renderer_index.items()
        if isinstance(entity_id, Integral) and int(entity_id) in entity_semantics
    }
    background = {
        int(compact_id)
        for compact_id, entity_id in renderer_index.items()
        if entity_id == -1
    }
    unknown = set(int(value) for value in np.unique(array)) - set(compact) - background
    if unknown:
        raise RuntimeError(
            f"M9_SENSOR_CAPTURE_SEMANTIC_INDEX_UNKNOWN:{sorted(unknown)}"
        )
    index = {
        number: label for number, label in enumerate(sorted(set(compact.values())))
    }
    by_label = {label: number for number, label in index.items()}
    combined = np.full(array.shape, -1, dtype=np.int16)
    for compact_id, label in compact.items():
        combined[array == compact_id] = by_label[label]
    return combined, index


def _save_array(path: Path, array: np.ndarray, *, image: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if image:
        Image.fromarray(array.astype(np.uint8, copy=False)).save(path)
    else:
        np.save(path, array, allow_pickle=False)


def _capture_file_entry(
    path: Path,
    array: np.ndarray,
    root: Path,
    media_type: str = "application/x-npy",
) -> CaptureChannelFile:
    return CaptureChannelFile(
        relative_path=path.relative_to(root).as_posix(),
        digest=sha256(path.read_bytes()).hexdigest(),
        media_type=media_type,
        dtype=str(array.dtype),
        shape=tuple(int(dimension) for dimension in array.shape),
    )


def _write_review_images(
    role: CameraRole,
    review_dir: Path,
    rgb: np.ndarray,
    depth: np.ndarray,
    semantic: np.ndarray,
    normal: np.ndarray,
) -> tuple[Path, ...]:
    review_dir.mkdir(parents=True, exist_ok=True)
    arrays = {
        "rgb": rgb.astype(np.uint8, copy=False),
        "depth": _depth_preview(depth),
        "semantic": _semantic_preview(semantic),
        "normal": _normal_preview(normal),
    }
    paths: list[Path] = []
    for channel, array in arrays.items():
        path = review_dir / f"{channel}.png"
        image = Image.fromarray(array)
        draw = ImageDraw.Draw(image)
        label = (
            f"M9 robot-mounted {role.value} | {channel} | NOT POLICY/PHYSICS EVIDENCE"
        )
        draw.rectangle((0, 0, min(image.width, 620), 24), fill=(245, 245, 245))
        draw.text((8, 6), label, fill=(20, 20, 20))
        image.save(path)
        paths.append(path)
    return tuple(paths)


def _depth_preview(depth: np.ndarray) -> np.ndarray:
    values = np.asarray(depth, dtype=np.float32)
    finite = values[np.isfinite(values) & (values > 0.0)]
    if finite.size == 0:
        return np.zeros((*values.shape[:2], 3), dtype=np.uint8)
    lower, upper = np.percentile(finite, (2.0, 98.0))
    if upper <= lower:
        upper = lower + 1.0
    scaled = np.clip((values - lower) / (upper - lower), 0.0, 1.0)
    gray = ((1.0 - scaled) * 255.0).astype(np.uint8)
    return np.repeat(gray[..., None], 3, axis=2)


def _semantic_preview(semantic: np.ndarray) -> np.ndarray:
    ids = np.asarray(semantic, dtype=np.int64)
    output = np.zeros((*ids.shape[:2], 3), dtype=np.uint8)
    visible = ids >= 0
    output[..., 0][visible] = (ids[visible] * 73 + 41) % 255
    output[..., 1][visible] = (ids[visible] * 151 + 83) % 255
    output[..., 2][visible] = (ids[visible] * 199 + 127) % 255
    return output


def _normal_preview(normal: np.ndarray) -> np.ndarray:
    values = np.asarray(normal)
    if values.dtype == np.uint8:
        return values
    clipped = np.clip((values.astype(np.float32) + 1.0) * 127.5, 0.0, 255.0)
    return clipped.astype(np.uint8)


def _write_contact_sheet(paths: tuple[Path, ...], output_path: Path) -> None:
    images = tuple(Image.open(path).convert("RGB") for path in paths)
    try:
        width, height = images[0].size
        sheet = Image.new("RGB", (width * 2, height * 2), "white")
        for index, image in enumerate(images):
            sheet.paste(image, ((index % 2) * width, (index // 2) * height))
        sheet.save(output_path)
    finally:
        for image in images:
            image.close()
