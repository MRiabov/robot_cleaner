"""Contracts and deterministic workload selection for the Blender M8 POC."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps, loads
from math import sqrt
from pathlib import Path
from subprocess import CalledProcessError, run
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BLENDER_BENCHMARK_REVISION = "m8-blender-openusd-benchmark-v1"
BLENDER_BENCHMARK_CAMERA_IDS = (
    "lot-entry",
    "front-garden-traverse",
    "front-facade-normal",
    "front-facade-oblique",
    "side-access-west",
    "side-access-east",
    "rear-garden-approach",
    "backyard-traverse",
    "rear-facade",
    "frontage-grade",
)


class BlenderBenchmarkPreset(StrEnum):
    """Bounded proof workloads; the full shape is supported but not a PR gate."""

    SMOKE = "smoke"
    REPRESENTATIVE = "representative"
    FULL = "full"


class BlenderBenchmarkScene(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: int = Field(ge=0)
    profile_id: str = Field(min_length=1)
    frontage_grade_deg: float

    @property
    def scene_id(self) -> str:
        return f"{self.seed}-{self.profile_id}-grade-{self.frontage_grade_deg:g}"


class CameraPoseRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    view_id: str = Field(min_length=1)
    variant_id: str = Field(min_length=1)
    position_m: tuple[float, float, float]
    look_at_m: tuple[float, float, float]
    up: tuple[float, float, float]
    vertical_fov_deg: float = Field(gt=0.0, lt=180.0)
    matrix_world: tuple[float, ...] = Field(min_length=16, max_length=16)


class BlenderWorkerResult(BaseModel):
    """Strict subprocess result; extra output cannot silently alter accounting."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_revision: Literal["m8-blender-worker-result-v1"]
    worker_revision: str
    mode: Literal["prepare", "benchmark"]
    status: Literal["SUCCEEDED"]
    blender_version: str
    render_engine: str
    render_backend: str
    package_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    cache_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    cache_hit: bool
    timings_s: dict[str, float]
    counts: dict[str, int]
    semantic_ids: tuple[str, ...]
    semantic_bounds_m: dict[
        str, tuple[tuple[float, float, float], tuple[float, float, float]]
    ]
    camera_matrices: dict[str, tuple[float, ...]]
    render_samples: tuple[dict[str, object], ...]
    peak_rss_bytes: int = Field(ge=0)
    output_files: tuple[str, ...]


def select_benchmark_scenes(
    preset: BlenderBenchmarkPreset,
    synthesis_plan_path: Path,
) -> tuple[BlenderBenchmarkScene, ...]:
    """Choose exact contrasting scenes without a homogeneous plan prefix."""
    canonical = BlenderBenchmarkScene(
        seed=811, profile_id="dublin-street-close", frontage_grade_deg=3.0
    )
    if preset is BlenderBenchmarkPreset.SMOKE:
        return (canonical,)
    plan = loads(synthesis_plan_path.read_text(encoding="utf-8"))
    entries = plan.get("entries") or plan.get("scenes")
    if not isinstance(entries, list):
        raise ValueError("BLENDER_BENCHMARK_SYNTHESIS_PLAN_INVALID")
    first_by_profile: dict[str, dict[str, object]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("profile_id"), str):
            raise ValueError("BLENDER_BENCHMARK_SYNTHESIS_ENTRY_INVALID")
        first_by_profile.setdefault(entry["profile_id"], entry)
    profiles = (
        "dublin-raised-basement-terrace",
        "dublin-zero-setback-bay",
        "dublin-occupied-shallow-drive",
        "dublin-high-wall-narrow-gate",
        "dublin-dense-hedge",
        "dublin-mixed-lawn-drive-row",
        "tralee-mature-tree-gravel",
        "tralee-adjacent-occupied-drives",
        "tralee-wide-gated-semi",
        "tralee-car-occluded-hardstanding",
        "tralee-multi-glazed-bungalow",
        "tralee-hedge-pedestrian-gate",
        "rear-reverse-only",
        "rear-split-level",
        "rear-conservatory",
        "rear-family-clutter",
        "rear-utility-outbuilding",
        "rear-tree-soft-ground",
        "rear-shared-lane",
    )
    selected = tuple(
        _scene_from_plan(first_by_profile, profile) for profile in profiles
    )
    if preset is BlenderBenchmarkPreset.REPRESENTATIVE:
        return (canonical, selected[0], selected[6])
    result = (canonical, *selected)
    if len(result) != 20:
        raise RuntimeError("BLENDER_BENCHMARK_FULL_SCENE_COUNT_INVALID")
    return result


def camera_pose_variants(
    poses: dict[
        str,
        tuple[
            tuple[float, float, float],
            tuple[float, float, float],
            tuple[float, float, float],
        ],
    ],
    fovs: dict[str, float],
    *,
    variants_per_group: int,
) -> tuple[CameraPoseRecord, ...]:
    """Create deterministic low-cost pose perturbations around ten useful groups."""
    if variants_per_group not in {1, 5}:
        raise ValueError("BLENDER_BENCHMARK_CAMERA_VARIANT_COUNT_UNSUPPORTED")
    unknown = set(BLENDER_BENCHMARK_CAMERA_IDS) - set(poses)
    if unknown:
        raise ValueError("BLENDER_BENCHMARK_CAMERA_GROUP_MISSING")
    offsets = (
        ("canonical", 0.0, 0.0),
        ("yaw-minus-5", -5.0, 0.0),
        ("yaw-plus-5", 5.0, 0.0),
        ("lateral-minus-0.25m", 0.0, -0.25),
        ("lateral-plus-0.25m", 0.0, 0.25),
    )[:variants_per_group]
    records: list[CameraPoseRecord] = []
    for view_id in BLENDER_BENCHMARK_CAMERA_IDS:
        position, look_at, up = poses[view_id]
        for variant_id, yaw_deg, lateral_m in offsets:
            varied_position, varied_look = _vary_pose(
                position, look_at, up, yaw_deg=yaw_deg, lateral_m=lateral_m
            )
            records.append(
                CameraPoseRecord(
                    view_id=view_id,
                    variant_id=variant_id,
                    position_m=varied_position,
                    look_at_m=varied_look,
                    up=up,
                    vertical_fov_deg=fovs[view_id],
                    matrix_world=camera_matrix_world(varied_position, varied_look, up),
                )
            )
    return tuple(records)


def camera_matrix_world(
    position: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up: tuple[float, float, float],
) -> tuple[float, ...]:
    """Return Blender's camera-to-world matrix using local -Z forward and +Y up."""
    backward = _normalize(tuple(a - b for a, b in zip(position, look_at, strict=True)))
    right = _normalize(_cross(up, backward))
    camera_up = _cross(backward, right)
    return (
        right[0],
        camera_up[0],
        backward[0],
        position[0],
        right[1],
        camera_up[1],
        backward[1],
        position[1],
        right[2],
        camera_up[2],
        backward[2],
        position[2],
        0.0,
        0.0,
        0.0,
        1.0,
    )


def validate_worker_accounting(
    result: BlenderWorkerResult,
    expected_camera_keys: set[str],
) -> None:
    samples = result.render_samples
    keys = {str(sample["camera_key"]) for sample in samples}
    if keys != expected_camera_keys or len(samples) != len(expected_camera_keys):
        raise ValueError("BLENDER_BENCHMARK_RENDER_ACCOUNTING_MISMATCH")
    if result.semantic_ids != tuple(sorted(result.semantic_ids)):
        raise ValueError("BLENDER_BENCHMARK_SEMANTIC_INVENTORY_NONCANONICAL")


def blender_cache_key(
    *,
    package_digest: str,
    blender_version: str,
    worker_sha256: str,
    resolution: tuple[int, int],
    samples: int,
) -> str:
    """Invalidate prepared scenes for every input that changes rendered work."""
    return canonical_digest(
        {
            "package_digest": package_digest,
            "blender_version": blender_version,
            "worker_sha256": worker_sha256,
            "resolution": resolution,
            "samples": samples,
        }
    )


def run_blender_worker(
    blender: Path,
    worker: Path,
    config: Path,
    *,
    timeout_s: float = 7200.0,
) -> None:
    """Run one isolated worker and reject missing or unsuccessful JSON output."""
    command = (
        str(blender),
        "--background",
        "--factory-startup",
        "--python",
        str(worker),
        "--",
        "--config",
        str(config),
    )
    try:
        completed = run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except CalledProcessError as error:
        detail = "\n".join((error.stdout or "", error.stderr or ""))[-8000:]
        raise RuntimeError(
            f"BLENDER_BENCHMARK_WORKER_FAILED:{error.returncode}\n{detail}"
        ) from error
    config_payload = loads(config.read_text(encoding="utf-8"))
    result_path = Path(config_payload["result_path"])
    if not result_path.is_file():
        detail = "\n".join((completed.stdout, completed.stderr))[-8000:]
        raise RuntimeError(f"BLENDER_BENCHMARK_WORKER_RESULT_MISSING\n{detail}")


def canonical_digest(value: object) -> str:
    return sha256(
        dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _scene_from_plan(
    first_by_profile: dict[str, dict[str, object]], profile_id: str
) -> BlenderBenchmarkScene:
    try:
        entry = first_by_profile[profile_id]
    except KeyError as error:
        raise ValueError(f"BLENDER_BENCHMARK_PROFILE_MISSING:{profile_id}") from error
    seed = entry.get("seed")
    if not isinstance(seed, int):
        raise ValueError("BLENDER_BENCHMARK_SYNTHESIS_SEED_INVALID")
    grade = entry.get("frontage_grade_deg", 3.0)
    if not isinstance(grade, int | float):
        raise ValueError("BLENDER_BENCHMARK_SYNTHESIS_GRADE_INVALID")
    if float(grade) == 0.0:
        grade = 3.0
    return BlenderBenchmarkScene(
        seed=seed, profile_id=profile_id, frontage_grade_deg=float(grade)
    )


def _vary_pose(
    position: tuple[float, float, float],
    look_at: tuple[float, float, float],
    up: tuple[float, float, float],
    *,
    yaw_deg: float,
    lateral_m: float,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    import math

    forward = _normalize(tuple(b - a for a, b in zip(position, look_at, strict=True)))
    right = _normalize(_cross(forward, up))
    shifted_position = tuple(
        value + right[index] * lateral_m for index, value in enumerate(position)
    )
    shifted_look = tuple(
        value + right[index] * lateral_m for index, value in enumerate(look_at)
    )
    if yaw_deg == 0.0:
        return shifted_position, shifted_look
    distance = sqrt(sum((b - a) ** 2 for a, b in zip(position, look_at, strict=True)))
    angle = math.radians(yaw_deg)
    yawed = tuple(
        forward[index] * math.cos(angle) + right[index] * math.sin(angle)
        for index in range(3)
    )
    return shifted_position, tuple(
        shifted_position[index] + yawed[index] * distance for index in range(3)
    )


def _cross(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _normalize(value: tuple[float, float, float]) -> tuple[float, float, float]:
    magnitude = sqrt(sum(component * component for component in value))
    if magnitude <= 1e-12:
        raise ValueError("BLENDER_BENCHMARK_DEGENERATE_CAMERA_POSE")
    return tuple(component / magnitude for component in value)
