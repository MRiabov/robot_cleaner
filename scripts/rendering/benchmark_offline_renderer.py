#!/usr/bin/env python3
"""Run the fixed M8 workload through the shared offline renderer seam."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from hashlib import sha256
from json import dumps
from pathlib import Path
from shutil import rmtree, which
from subprocess import run
from time import perf_counter
from typing import Any, NotRequired, TypedDict

from robot_cleaner.evaluation.infrastructure.render_benchmark import (
    OFFLINE_RENDER_BENCHMARK_REVISION,
    BenchmarkPreset,
    BenchmarkScene,
    build_still_request,
    build_video_request,
    select_benchmark_scenes,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    create_o1_visual_specification,
)
from robot_cleaner.simulation.infrastructure.openusd.neighbourhood_context import (
    export_o9_neighbourhood_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.infrastructure.openusd.presentation import (
    OPENUSD_PRESENTATION_REVISION,
    compose_offline_render_package,
)
from robot_cleaner.simulation.infrastructure.rendering.blender import (
    BlenderOfflineRenderer,
)
from robot_cleaner.simulation.infrastructure.rendering.factory import (
    RendererBackend,
    create_offline_renderer,
)
from robot_cleaner.simulation.infrastructure.rendering.offline import (
    Bounds3,
    Matrix4,
    OfflineRenderer,
    OfflineRenderRequest,
    OfflineRenderResult,
    PreparedRenderScene,
    RenderPass,
    RenderScenePackage,
)
from robot_cleaner.simulation.scene.features.imported_assets.textures import (
    PreparedResidentialTextureCatalog,
    load_prepared_texture_catalog,
)
from scripts.assets.asset_store import primary_checkout, repository_root

BUILD_EXPECTATION_S = 2.0
RENDER_EXPECTATION_S = 0.3
DEPTH_ABSOLUTE_TOLERANCE_M = 0.02
DEPTH_RELATIVE_TOLERANCE = 0.01
REPORT_SCHEMA_REVISION = "offline-render-benchmark-report-v1"


class SampleReport(TypedDict):
    """One successful render sample, as written to the report."""

    sample_id: str
    camera_id: str
    frame_id: str
    camera_world_frame_matrix: Matrix4
    timings_s: dict[str, float]
    depth_landmarks_m: tuple[float | None, ...]
    semantic_pixel_counts: dict[str, int]
    material_pixel_counts: dict[str, int]
    artifacts: list[dict[str, Any]]


class ResultSummary(TypedDict):
    """Backend-neutral result accounting with per-sample detail."""

    request_id: str
    complete: bool
    requested_samples: int
    successful_samples: int
    failed_samples: int
    timings_s: dict[str, float]
    counts: dict[str, int]
    peak_rss_bytes: int
    samples: list[SampleReport]
    failures: list[dict[str, Any]]


class PrepareReport(TypedDict):
    """The prepared-scene dumps, which are opaque JSON data."""

    cold: dict[str, Any]
    cached: dict[str, Any]


class PackageReport(TypedDict):
    """The composed render package identity written with the measurements."""

    presentation_openusd_stage: dict[str, Any]
    sidecar: dict[str, Any]
    asset_closure: dict[str, Any] | None
    semantic_count: int
    source_artifacts: list[dict[str, Any]]
    presentation_layers: list[dict[str, Any]]
    package_digest: str
    package_revision: str
    terrain_semantic_id: str
    material_ids: list[str]
    lighting_digest: str


class SemanticVisibilityReport(TypedDict):
    """Which semantic identities the stills actually show."""

    visible_semantic_ids: tuple[str, ...]
    visible_semantic_count: int
    inventory_context_house_ids: tuple[str, ...]
    inventory_context_house_count: int
    visible_context_house_ids: tuple[str, ...]
    visible_context_house_count: int


class PerformanceReport(TypedDict):
    """Timing aggregates for one scene, with report-only expectations."""

    cold_import_and_preparation_s: float
    cached_blend_load_s: float
    first_render_s: float
    warm_render_p50_s: float
    warm_render_p95_s: float
    build_expectation: str
    render_expectation: str


class ParityReport(TypedDict):
    """The measured agreement between the parity probe and the still batch."""

    status: str
    rgb_numeric_comparison: str
    imported_scene_bound_max_error_m: float
    camera_matrix_max_error: float
    depth_landmark_max_error_m: float
    depth_landmark_count: int
    depth_tolerance: str


class VideoReport(TypedDict):
    """One encoded flythrough clip and the render it was encoded from."""

    path: str
    sha256: str
    frames: int
    fps: int
    encode_s: float
    render: ResultSummary
    frame_zero_matches_static_scene: NotRequired[bool]


class SceneReport(TypedDict):
    """One benchmarked scene, as written to the report."""

    scene: dict[str, Any]
    package: PackageReport
    prepare: PrepareReport
    stills: ResultSummary
    semantic_visibility: SemanticVisibilityReport
    parity_probe: ResultSummary
    parity: ParityReport
    video: VideoReport | None
    performance: PerformanceReport


def _peak_rss_bytes(prepared: dict[str, Any]) -> int:
    """Read the measured peak RSS from a prepared-scene dump."""
    value = prepared["peak_rss_bytes"]
    if not isinstance(value, int):
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_PEAK_RSS_MISSING")
    return value


def main() -> int:
    """Create, render, validate, and report the requested workload."""
    arguments = _parse_arguments()
    root = repository_root()
    primary = primary_checkout(root)
    texture_path, o7_root, o8_root = _asset_paths(arguments, primary)
    texture_catalog = load_prepared_texture_catalog(texture_path)
    blender = _resolve_executable(arguments.blender)
    renderer = create_offline_renderer(
        RendererBackend.BLENDER,
        executable=blender,
        cache_dir=arguments.output_dir / ".blend-cache",
        timeout_s=arguments.timeout_s,
    )
    assert isinstance(renderer, BlenderOfflineRenderer)  # the requested backend
    if arguments.rebuild_cache and renderer.cache_dir.is_dir():
        rmtree(renderer.cache_dir)
    scenes = select_benchmark_scenes(arguments.preset, arguments.synthesis_plan)
    if arguments.max_scenes is not None:
        scenes = scenes[: arguments.max_scenes]
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    reports = [
        _benchmark_scene(
            scene,
            scene_index=index,
            arguments=arguments,
            renderer=renderer,
            texture_catalog=texture_catalog,
            o7_asset_root=o7_root,
            o8_asset_root=o8_root,
            root=root,
        )
        for index, scene in enumerate(scenes)
    ]
    report = _aggregate_report(
        arguments,
        reports,
        repository_revision=_git_revision(root),
        worker_revision=_digest(renderer.worker_path),
    )
    report_path = arguments.output_dir / "offline-render-benchmark.json"
    _write_json(report_path, report)
    print(report_path)  # noqa: T201 - executable run output
    return 0


def _parse_arguments() -> Namespace:
    parser = ArgumentParser()
    parser.add_argument(
        "--preset",
        type=BenchmarkPreset,
        choices=tuple(BenchmarkPreset),
        default=BenchmarkPreset.SMOKE,
    )
    parser.add_argument(
        "--synthesis-plan",
        type=Path,
        default=Path("config/procedural-environments/m8-synthesis-plan-v1.json"),
    )
    parser.add_argument("--texture-catalog", type=Path)
    parser.add_argument("--o7-asset-root", type=Path)
    parser.add_argument("--o8-asset-root", type=Path)
    parser.add_argument("--sky-texture", type=Path)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--max-scenes", type=int)
    parser.add_argument("--video-frames", type=int)
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--retain-video-frames", action="store_true")
    parser.add_argument("--rebuild-cache", action="store_true")
    parser.add_argument("--timeout-s", type=float, default=7200.0)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/performance/offline-renderer-m8"),
    )
    arguments = parser.parse_args()
    if arguments.width < 64 or arguments.height < 64:
        parser.error("resolution must be at least 64x64")
    if not 1 <= arguments.samples <= 4096:
        parser.error("samples must be between 1 and 4096")
    if arguments.max_scenes is not None and arguments.max_scenes < 1:
        parser.error("max-scenes must be positive")
    if arguments.video_frames is not None and arguments.video_frames < 1:
        parser.error("video-frames must be positive")
    if arguments.timeout_s <= 0.0:
        parser.error("timeout must be positive")
    return arguments


def _benchmark_scene(
    scene: BenchmarkScene,
    *,
    scene_index: int,
    arguments: Namespace,
    renderer: OfflineRenderer,
    texture_catalog: PreparedResidentialTextureCatalog,
    o7_asset_root: Path,
    o8_asset_root: Path,
    root: Path,
) -> SceneReport:
    scene_dir = (arguments.output_dir / scene.scene_id).resolve()
    package_dir = scene_dir / "package"
    specification = create_o1_visual_specification(
        scene.seed,
        scene.profile_id,
        scene.frontage_grade_deg,
    )
    source_dir = package_dir / "source"
    export_o9_neighbourhood_openusd_stage(
        specification,
        source_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
        catalog_profile=O8CatalogProfile.M8_REVIEW,
    )
    package = compose_offline_render_package(
        specification,
        source_openusd_stage_path=source_dir / "o9-neighbourhood.usda",
        source_sidecar_path=source_dir / "o9-neighbourhood.sidecar.json",
        texture_catalog=texture_catalog,
        sky_texture_path=(
            arguments.sky_texture
            or root / "assets/environment/irish-overcast-sky-dome-v1.png"
        ),
        output_dir=package_dir / "presentation",
    )
    prepared = renderer.prepare(package, scene_dir / "prepare")
    cached = renderer.prepare(package, scene_dir / "cached-prepare")
    if not cached.cache_hit:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_CACHE_REUSE_MISSING")

    variants = 1 if arguments.preset is BenchmarkPreset.SMOKE else 5
    still_request = build_still_request(
        cached,
        specification,
        output_dir=scene_dir / "stills",
        resolution_px=(arguments.width, arguments.height),
        samples_per_pixel=arguments.samples,
        variants_per_group=variants,
    )
    parity_request = _first_sample_request(still_request, scene_dir / "parity")
    parity_result = renderer.render(cached, parity_request)
    still_result = renderer.render(cached, still_request)
    _require_complete(parity_result)
    _require_complete(still_result)
    parity = _validate_parity(package, prepared, parity_result, still_result)

    video_report = None
    if scene_index == 0 and not arguments.skip_video:
        frame_count = arguments.video_frames or (
            30 if arguments.preset is BenchmarkPreset.SMOKE else 120
        )
        video_request = build_video_request(
            cached,
            specification,
            available_semantic_ids=package.semantic_ids,
            output_dir=scene_dir / "video-frames",
            resolution_px=(arguments.width, arguments.height),
            samples_per_pixel=arguments.samples,
            frame_count=frame_count,
        )
        video_result = renderer.render(cached, video_request)
        _require_complete(video_result)
        if video_request.frames[0].semantic_transforms:
            raise RuntimeError("OFFLINE_RENDER_BENCHMARK_FRAME_ZERO_NOT_STATIC")
        if (
            video_request.cameras[0].matrix_world
            != still_request.cameras[0].matrix_world
        ):
            raise RuntimeError("OFFLINE_RENDER_BENCHMARK_FRAME_ZERO_CAMERA_MISMATCH")
        video_report = _encode_video(
            video_result,
            scene_dir / "m8-offline-flythrough.mp4",
            fps=30,
            retain_frames=arguments.retain_video_frames,
        )
        video_report["frame_zero_matches_static_scene"] = True

    render_times = [sample.timings_s["render_s"] for sample in still_result.successes]
    build_s = prepared.timings_s.get("cold_usd_import_s", 0.0) + prepared.timings_s.get(
        "preparation_s", 0.0
    )
    context_house_inventory = tuple(
        sorted(
            {
                semantic_id.split(".house.", maxsplit=1)[0] + ".house"
                for semantic_id in package.semantic_ids
                if semantic_id.startswith("context.") and ".house." in semantic_id
            }
        )
    )
    visible_semantics = tuple(
        sorted(
            {
                semantic_id
                for sample in still_result.successes
                for semantic_id in sample.semantic_pixel_counts
            }
        )
    )
    visible_context_houses = tuple(
        sorted(
            {
                semantic_id.split(".house.", maxsplit=1)[0] + ".house"
                for semantic_id in visible_semantics
                if semantic_id.startswith("context.") and ".house." in semantic_id
            }
        )
    )
    return {
        "scene": scene.model_dump(mode="json"),
        "package": {
            "presentation_openusd_stage": package.openusd_stage.model_dump(mode="json"),
            "sidecar": package.sidecar.model_dump(mode="json"),
            "asset_closure": (
                package.asset_closure.model_dump(mode="json")
                if package.asset_closure is not None
                else None
            ),
            "semantic_count": len(package.semantic_ids),
            "source_artifacts": [
                item.model_dump(mode="json") for item in package.source_artifacts
            ],
            "presentation_layers": [
                item.model_dump(mode="json") for item in package.presentation_layers
            ],
            "package_digest": package.package_digest,
            "package_revision": package.package_revision,
            "terrain_semantic_id": specification.terrain.semantic_id,
            "material_ids": [item.material_id for item in package.materials],
            "lighting_digest": package.lighting.digest,
        },
        "prepare": {
            "cold": prepared.model_dump(mode="json"),
            "cached": cached.model_dump(mode="json"),
        },
        "stills": _result_summary(still_result),
        "semantic_visibility": {
            "visible_semantic_ids": visible_semantics,
            "visible_semantic_count": len(visible_semantics),
            "inventory_context_house_ids": context_house_inventory,
            "inventory_context_house_count": len(context_house_inventory),
            "visible_context_house_ids": visible_context_houses,
            "visible_context_house_count": len(visible_context_houses),
        },
        "parity_probe": _result_summary(parity_result),
        "parity": parity,
        "video": video_report,
        "performance": {
            "cold_import_and_preparation_s": build_s,
            "cached_blend_load_s": still_result.timings_s["cached_blend_load_s"],
            "first_render_s": parity_result.successes[0].timings_s["render_s"],
            "warm_render_p50_s": _percentile(render_times, 0.50),
            "warm_render_p95_s": _percentile(render_times, 0.95),
            "build_expectation": _expectation(build_s, BUILD_EXPECTATION_S),
            "render_expectation": _expectation(
                _percentile(render_times, 0.95), RENDER_EXPECTATION_S
            ),
        },
    }


def _first_sample_request(
    request: OfflineRenderRequest, output_dir: Path
) -> OfflineRenderRequest:
    sample = request.samples[0]
    return request.model_copy(
        update={
            "request_id": request.request_id + "-parity",
            "cameras": (request.cameras[0],),
            "samples": (sample,),
            "output_dir": output_dir,
        }
    )


def _validate_parity(
    package: RenderScenePackage,
    prepared: PreparedRenderScene,
    reference: OfflineRenderResult,
    actual: OfflineRenderResult,
) -> ParityReport:
    if prepared.semantic_ids != package.semantic_ids:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_SEMANTIC_INVENTORY_MISMATCH")
    bound_error = _maximum_bound_error(
        package.semantic_bounds_m, prepared.semantic_bounds_m
    )
    if bound_error > 0.002:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_SCENE_BOUND_MISMATCH")
    semantic_pass_render = next(
        scene_artifact
        for scene_artifact in actual.successes[0].artifacts
        if scene_artifact.pass_id is RenderPass.SEMANTIC_ID
    )
    if set(semantic_pass_render.index.values()) != set(package.semantic_ids):
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_SEMANTIC_PASS_MISMATCH")
    expected_camera = actual.successes[0].camera_world_frame_matrix
    actual_camera = reference.successes[0].camera_world_frame_matrix
    camera_error = max(
        abs(left - right)
        for left, right in zip(expected_camera, actual_camera, strict=True)
    )
    if camera_error > 1e-6:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_CAMERA_MATRIX_MISMATCH")
    depth_errors = _depth_errors(
        reference.successes[0].depth_landmarks_m,
        actual.successes[0].depth_landmarks_m,
    )
    return {
        "status": "PASS",
        "rgb_numeric_comparison": "NOT_PERFORMED",
        "imported_scene_bound_max_error_m": bound_error,
        "camera_matrix_max_error": camera_error,
        "depth_landmark_max_error_m": max(depth_errors),
        "depth_landmark_count": len(depth_errors),
        "depth_tolerance": "max(0.02 m, 1% of reference depth)",
    }


def _depth_errors(
    reference: tuple[float | None, ...],
    actual: tuple[float | None, ...],
) -> list[float]:
    errors: list[float] = []
    for expected, observed in zip(reference, actual, strict=True):
        if expected is None or observed is None:
            continue
        tolerance = max(
            DEPTH_ABSOLUTE_TOLERANCE_M,
            DEPTH_RELATIVE_TOLERANCE * expected,
        )
        error = abs(expected - observed)
        if error > tolerance:
            raise RuntimeError("OFFLINE_RENDER_BENCHMARK_DEPTH_LANDMARK_MISMATCH")
        errors.append(error)
    if not errors:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_DEPTH_LANDMARKS_UNAVAILABLE")
    return errors


def _maximum_bound_error(
    expected: dict[str, Bounds3],
    actual: dict[str, Bounds3],
) -> float:
    if set(expected) != set(actual):
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_BOUND_INVENTORY_MISMATCH")
    return max(
        abs(float(expected[semantic_id][side][axis]) - actual[semantic_id][side][axis])
        for semantic_id in expected
        for side in range(2)
        for axis in range(3)
    )


def _result_summary(result: OfflineRenderResult) -> ResultSummary:
    return {
        "request_id": result.request_id,
        "complete": result.complete,
        "requested_samples": len(result.requested_sample_ids),
        "successful_samples": len(result.successes),
        "failed_samples": len(result.failures),
        "timings_s": result.timings_s,
        "counts": result.counts,
        "peak_rss_bytes": result.peak_rss_bytes,
        "samples": [
            {
                "sample_id": sample.sample_id,
                "camera_id": sample.camera_id,
                "frame_id": sample.frame_id,
                "camera_world_frame_matrix": sample.camera_world_frame_matrix,
                "timings_s": sample.timings_s,
                "depth_landmarks_m": sample.depth_landmarks_m,
                "semantic_pixel_counts": sample.semantic_pixel_counts,
                "material_pixel_counts": sample.material_pixel_counts,
                "artifacts": [
                    scene_artifact.model_dump(mode="json")
                    for scene_artifact in sample.artifacts
                ],
            }
            for sample in result.successes
        ],
        "failures": [item.model_dump(mode="json") for item in result.failures],
    }


def _encode_video(
    result: OfflineRenderResult,
    output_path: Path,
    *,
    fps: int,
    retain_frames: bool,
) -> VideoReport:
    ffmpeg = which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("OFFLINE_RENDER_BENCHMARK_FFMPEG_MISSING")
    first_rgb = next(
        scene_artifact.path
        for scene_artifact in result.successes[0].artifacts
        if scene_artifact.pass_id is RenderPass.RGB
    )
    pattern = first_rgb.parent.parent / "video-%04d" / first_rgb.name
    started = perf_counter()
    run(
        (
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(pattern),
            "-frames:v",
            str(len(result.successes)),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ),
        check=True,
        capture_output=True,
        timeout=1800,
    )
    encode_s = perf_counter() - started
    report: VideoReport = {
        "path": str(output_path),
        "sha256": _digest(output_path),
        "frames": len(result.successes),
        "fps": fps,
        "encode_s": encode_s,
        "render": _result_summary(result),
    }
    if not retain_frames:
        rmtree(first_rgb.parent.parent)
    return report


def _aggregate_report(
    arguments: Namespace,
    scenes: list[SceneReport],
    *,
    repository_revision: str,
    worker_revision: str,
) -> dict[str, object]:
    still_samples = [
        sample for scene in scenes for sample in scene["stills"]["samples"]
    ]
    render_times = [sample["timings_s"]["render_s"] for sample in still_samples]
    build_times = [
        scene["performance"]["cold_import_and_preparation_s"] for scene in scenes
    ]
    peak_rss_values: list[int] = []
    for scene in scenes:
        peak_rss_values.append(_peak_rss_bytes(scene["prepare"]["cold"]))
        peak_rss_values.append(scene["parity_probe"]["peak_rss_bytes"])
        peak_rss_values.append(scene["stills"]["peak_rss_bytes"])
        video = scene["video"]
        peak_rss_values.append(
            video["render"]["peak_rss_bytes"] if video is not None else 0
        )
    peak_rss = max(peak_rss_values)
    return {
        "schema_revision": REPORT_SCHEMA_REVISION,
        "benchmark_revision": OFFLINE_RENDER_BENCHMARK_REVISION,
        "claim_limits": (
            "DEVELOPMENT_OFFLINE_RENDER_BENCHMARK_ONLY_NOT_M8_OR_DQA_ACCEPTANCE"
        ),
        "repository_revision": repository_revision,
        "openusd_presentation_revision": OPENUSD_PRESENTATION_REVISION,
        "worker_revision": worker_revision,
        "preset": arguments.preset.value,
        "resolution_px": [arguments.width, arguments.height],
        "samples_per_pixel": arguments.samples,
        "requested_scene_count": len(scenes),
        "requested_static_render_count": len(still_samples),
        "completed_scene_count": len(scenes),
        "completed_static_render_count": len(still_samples),
        "expectations_are_report_only": True,
        "aggregate": {
            "build_p50_s": _percentile(build_times, 0.50),
            "build_p95_s": _percentile(build_times, 0.95),
            "render_p50_s": _percentile(render_times, 0.50),
            "render_p95_s": _percentile(render_times, 0.95),
            "peak_rss_bytes": peak_rss,
            "build_expectation": _expectation(
                _percentile(build_times, 0.95), BUILD_EXPECTATION_S
            ),
            "render_expectation": _expectation(
                _percentile(render_times, 0.95), RENDER_EXPECTATION_S
            ),
        },
        "scenes": scenes,
    }


def _asset_paths(arguments: Namespace, primary: Path) -> tuple[Path, Path, Path]:
    root = primary / "data/distributed-assets"
    return (
        arguments.texture_catalog
        or root
        / "prepared-textures/m8/residential/development-v1/prepared-texture-catalog.json",
        arguments.o7_asset_root or root / "m8-o7-imported-vegetation-v2",
        arguments.o8_asset_root or root / "prepared-catalogs/m8/o8/development-v1",
    )


def _require_complete(result: OfflineRenderResult) -> None:
    if not result.complete:
        details = "; ".join(f"{item.sample_id}:{item.code}" for item in result.failures)
        raise RuntimeError(f"OFFLINE_RENDER_BENCHMARK_RENDER_FAILED:{details}")


def _expectation(value: float, target: float) -> str:
    return "MET" if value <= target else "MISSED"


def _percentile(values: list[float], quantile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("OFFLINE_RENDER_BENCHMARK_PERCENTILE_EMPTY")
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _resolve_executable(value: str) -> Path:
    resolved = which(value)
    if resolved is None:
        candidate = Path(value)
        if not candidate.is_file():
            raise ValueError(f"OFFLINE_RENDER_EXECUTABLE_MISSING:{value}")
        return candidate
    return Path(resolved)


def _git_revision(root: Path) -> str:
    return run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _digest(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        dumps(value, allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


if __name__ == "__main__":
    raise SystemExit(main())
