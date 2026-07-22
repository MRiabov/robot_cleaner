#!/usr/bin/env python3
"""Benchmark the current M8 OpenUSD environment through headless Blender."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from shutil import rmtree, which
from subprocess import run
from time import perf_counter

from robot_cleaner.evaluation.blender_openusd_benchmark import (
    BLENDER_BENCHMARK_REVISION,
    BlenderBenchmarkPreset,
    BlenderBenchmarkScene,
    BlenderWorkerResult,
    blender_cache_key,
    camera_pose_variants,
    run_blender_worker,
    select_benchmark_scenes,
    validate_worker_accounting,
)
from robot_cleaner.simulation.environment.residential.textures import (
    load_prepared_texture_catalog,
)
from robot_cleaner.simulation.genesis.environment.review.final_scene import (
    m8_final_camera_poses,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.openusd.blender_render_package import (
    build_blender_render_package,
)
from robot_cleaner.simulation.openusd.neighbourhood_context import (
    export_o9_neighbourhood_stage,
)
from robot_cleaner.simulation.openusd.ordinary_asset_catalog import O8CatalogProfile
from scripts.assets.asset_store import primary_checkout, repository_root

BUILD_EXPECTATION_S = 2.0
RENDER_EXPECTATION_S = 0.3
DEPTH_ABSOLUTE_TOLERANCE_M = 0.02
DEPTH_RELATIVE_TOLERANCE = 0.01


def main() -> int:
    arguments = _parse_arguments()
    root = repository_root()
    primary = primary_checkout(root)
    defaults = _asset_defaults(primary)
    texture_catalog_path = arguments.texture_catalog or defaults[0]
    o7_asset_root = arguments.o7_asset_root or defaults[1]
    o8_asset_root = arguments.o8_asset_root or defaults[2]
    texture_catalog = load_prepared_texture_catalog(texture_catalog_path)
    blender = _resolve_blender(arguments.blender)
    blender_version = _blender_version(blender)
    worker_path = root / "scripts/blender/m8_openusd_benchmark_worker.py"
    worker_sha256 = _digest_file(worker_path)
    scenes = select_benchmark_scenes(arguments.preset, arguments.synthesis_plan)
    if arguments.max_scenes is not None:
        scenes = scenes[: arguments.max_scenes]
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    scene_reports: list[dict[str, object]] = []
    for index, scene in enumerate(scenes):
        scene_reports.append(
            _benchmark_scene(
                scene,
                index=index,
                arguments=arguments,
                blender=blender,
                blender_version=blender_version,
                worker_path=worker_path,
                worker_sha256=worker_sha256,
                texture_catalog=texture_catalog,
                o7_asset_root=o7_asset_root,
                o8_asset_root=o8_asset_root,
            )
        )
    report = _aggregate_report(
        arguments,
        scene_reports,
        blender_version=blender_version,
        worker_sha256=worker_sha256,
        repository_revision=_git_revision(root),
    )
    report_path = arguments.output_dir / "blender-openusd-benchmark.json"
    report_path.write_text(
        dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(report_path)  # noqa: T201 - command result
    return 0


def _parse_arguments() -> Namespace:
    parser = ArgumentParser()
    parser.add_argument(
        "--preset",
        type=BlenderBenchmarkPreset,
        choices=tuple(BlenderBenchmarkPreset),
        default=BlenderBenchmarkPreset.SMOKE,
    )
    parser.add_argument(
        "--synthesis-plan",
        type=Path,
        default=Path("config/procedural-environments/m8-synthesis-plan-v1.json"),
    )
    parser.add_argument("--texture-catalog", type=Path)
    parser.add_argument("--o7-asset-root", type=Path)
    parser.add_argument("--o8-asset-root", type=Path)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--max-scenes", type=int)
    parser.add_argument("--video-frames", type=int)
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--rebuild-cache", action="store_true")
    parser.add_argument("--retain-video-frames", action="store_true")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/performance/blender-openusd-m8"),
    )
    arguments = parser.parse_args()
    if arguments.width < 64 or arguments.height < 64:
        parser.error("resolution must be at least 64x64")
    if not 1 <= arguments.samples <= 256:
        parser.error("samples must be between 1 and 256")
    if arguments.max_scenes is not None and arguments.max_scenes < 1:
        parser.error("max-scenes must be positive")
    if arguments.video_frames is not None and arguments.video_frames < 1:
        parser.error("video-frames must be positive")
    return arguments


def _benchmark_scene(
    scene: BlenderBenchmarkScene,
    *,
    index: int,
    arguments: Namespace,
    blender: Path,
    blender_version: str,
    worker_path: Path,
    worker_sha256: str,
    texture_catalog: object,
    o7_asset_root: Path,
    o8_asset_root: Path,
) -> dict[str, object]:
    scene_dir = arguments.output_dir / scene.scene_id
    package_dir = scene_dir / "package"
    specification = materialize_o1_runtime_specification(
        scene.seed, scene.profile_id, scene.frontage_grade_deg
    )
    source_dir = package_dir / "source"
    sidecar = export_o9_neighbourhood_stage(
        specification,
        source_dir,
        o8_asset_root=o8_asset_root,
        o7_asset_root=o7_asset_root,
        catalog_profile=O8CatalogProfile.M8_REVIEW,
    )
    manifest_path = build_blender_render_package(
        specification,
        source_dir / "o9-neighbourhood.usda",
        sidecar,
        texture_catalog,
        package_dir,
    )
    manifest = loads(manifest_path.read_text(encoding="utf-8"))
    variants_per_group = 1 if arguments.preset is BlenderBenchmarkPreset.SMOKE else 5
    poses = m8_final_camera_poses(specification)
    fovs = {view_id: _camera_fov(view_id) for view_id in poses}
    cameras = camera_pose_variants(poses, fovs, variants_per_group=variants_per_group)
    package_digest = str(manifest["package_digest"])
    cache_key = blender_cache_key(
        package_digest=package_digest,
        blender_version=blender_version,
        worker_sha256=worker_sha256,
        resolution=(arguments.width, arguments.height),
        samples=arguments.samples,
    )
    cache_dir = arguments.output_dir / ".blend-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{cache_key}.blend"
    prepare_result_path = cache_dir / f"{cache_key}.prepare.json"
    base_config = {
        "stage_path": manifest["stage_path"],
        "package_digest": package_digest,
        "cache_key": cache_key,
        "cache_path": str(cache_path.resolve()),
        "semantic_ids": manifest["semantic_ids"],
        "resolution": [arguments.width, arguments.height],
        "samples": arguments.samples,
        "cameras": [record.model_dump(mode="json") for record in cameras],
    }
    if arguments.rebuild_cache or not (
        cache_path.is_file() and prepare_result_path.is_file()
    ):
        prepare_config = {
            **base_config,
            "mode": "prepare",
            "result_path": str(prepare_result_path.resolve()),
            "output_dir": str((scene_dir / "cold").resolve()),
            "cameras": [cameras[0].model_dump(mode="json")],
            "video": {"enabled": False, "frames": 0, "fps": 30},
        }
        run_blender_worker(
            blender, worker_path, _write_config(scene_dir, "prepare", prepare_config)
        )
    cold = BlenderWorkerResult.model_validate_json(
        prepare_result_path.read_text(encoding="utf-8")
    )
    video_enabled = index == 0 and not arguments.skip_video
    video_frames = arguments.video_frames or (
        30 if arguments.preset is BlenderBenchmarkPreset.SMOKE else 120
    )
    warm_result_path = scene_dir / "warm-result.json"
    warm_config = {
        **base_config,
        "mode": "benchmark",
        "result_path": str(warm_result_path.resolve()),
        "output_dir": str((scene_dir / "warm").resolve()),
        "video": {
            "enabled": video_enabled,
            "frames": video_frames if video_enabled else 0,
            "fps": 30,
        },
    }
    run_blender_worker(
        blender, worker_path, _write_config(scene_dir, "benchmark", warm_config)
    )
    warm = BlenderWorkerResult.model_validate_json(
        warm_result_path.read_text(encoding="utf-8")
    )
    expected_camera_keys = {
        f"{camera.view_id}--{camera.variant_id}" for camera in cameras
    }
    validate_worker_accounting(warm, expected_camera_keys)
    parity = _validate_parity(manifest, cameras, cold, warm)
    video_report = None
    if video_enabled:
        frame_zero_matches_static = (
            warm.counts.get("video_frame_zero_transform_mismatches") == 0
        )
        if not frame_zero_matches_static:
            raise ValueError("BLENDER_BENCHMARK_VIDEO_FRAME_ZERO_MISMATCH")
        for kind in ("gate", "window", "clutter", "foliage"):
            if warm.counts.get(f"animated_{kind}_objects") != 1:
                raise ValueError(f"BLENDER_BENCHMARK_VIDEO_{kind.upper()}_MISSING")
        video_report = _encode_video(
            scene_dir, video_frames, arguments.retain_video_frames
        )
        video_report["frame_zero_matches_static"] = frame_zero_matches_static
    render_times = [float(sample["render_s"]) for sample in warm.render_samples]
    build_s = cold.timings_s["cold_usd_import_s"] + cold.timings_s["preparation_s"]
    return {
        "scene": scene.model_dump(mode="json"),
        "package": manifest,
        "cache_key": cache_key,
        "cold": cold.model_dump(mode="json"),
        "warm": warm.model_dump(mode="json"),
        "parity": parity,
        "video": video_report,
        "performance": {
            "cold_import_and_preparation_s": build_s,
            "first_render_s": render_times[0],
            "warm_render_p50_s": _percentile(render_times[1:] or render_times, 0.50),
            "warm_render_p95_s": _percentile(render_times[1:] or render_times, 0.95),
            "build_expectation": "MET" if build_s <= BUILD_EXPECTATION_S else "MISSED",
            "render_expectation": (
                "MET"
                if _percentile(render_times, 0.95) <= RENDER_EXPECTATION_S
                else "MISSED"
            ),
        },
    }


def _write_config(scene_dir: Path, name: str, config: dict[str, object]) -> Path:
    path = scene_dir / f"{name}-worker-config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _validate_parity(
    manifest: dict[str, object],
    cameras: tuple[object, ...],
    cold: BlenderWorkerResult,
    warm: BlenderWorkerResult,
) -> dict[str, object]:
    expected_ids = tuple(sorted(manifest["semantic_ids"]))
    if cold.semantic_ids != expected_ids or warm.semantic_ids != expected_ids:
        raise ValueError("BLENDER_BENCHMARK_SEMANTIC_INVENTORY_MISMATCH")
    expected_bounds = dict(manifest["source_bounds_m"])
    expected_bounds[str(manifest["terrain_semantic_id"])] = manifest["terrain_bounds_m"]
    maximum_bound_error = _maximum_bound_error(expected_bounds, cold.semantic_bounds_m)
    cached_bound_error = _maximum_bound_error(
        cold.semantic_bounds_m, warm.semantic_bounds_m
    )
    if maximum_bound_error > 0.002 or cached_bound_error > 1e-6:
        raise ValueError("BLENDER_BENCHMARK_WORLD_BOUND_MISMATCH")
    maximum_camera_error = 0.0
    for camera in cameras:
        key = f"{camera.view_id}--{camera.variant_id}"
        actual = warm.camera_matrices[key]
        maximum_camera_error = max(
            maximum_camera_error,
            max(abs(a - b) for a, b in zip(camera.matrix_world, actual, strict=True)),
        )
    if maximum_camera_error > 1e-5:
        raise ValueError("BLENDER_BENCHMARK_CAMERA_MATRIX_MISMATCH")
    cold_depth = cold.render_samples[0]["depth_landmarks_m"]
    warm_depth = warm.render_samples[0]["depth_landmarks_m"]
    depth_errors = []
    for reference, actual in zip(cold_depth, warm_depth, strict=True):
        if reference is None or actual is None:
            continue
        tolerance = max(
            DEPTH_ABSOLUTE_TOLERANCE_M, DEPTH_RELATIVE_TOLERANCE * float(reference)
        )
        error = abs(float(reference) - float(actual))
        depth_errors.append(error)
        if error > tolerance:
            raise ValueError("BLENDER_BENCHMARK_DEPTH_LANDMARK_MISMATCH")
    if not depth_errors:
        raise ValueError("BLENDER_BENCHMARK_DEPTH_LANDMARKS_UNAVAILABLE")
    return {
        "status": "PASS",
        "rgb_numeric_comparison": "NOT_PERFORMED",
        "source_bound_max_error_m": maximum_bound_error,
        "cached_bound_max_error_m": cached_bound_error,
        "camera_matrix_max_error": maximum_camera_error,
        "depth_landmark_max_error_m": max(depth_errors),
        "depth_landmark_count": len(depth_errors),
        "depth_tolerance": "max(0.02 m, 1% of reference depth)",
    }


def _maximum_bound_error(
    expected: dict[str, object], actual: dict[str, object]
) -> float:
    if set(expected) != set(actual):
        raise ValueError("BLENDER_BENCHMARK_WORLD_BOUND_INVENTORY_MISMATCH")
    return max(
        abs(
            float(expected[semantic_id][side][axis])
            - float(actual[semantic_id][side][axis])
        )
        for semantic_id in expected
        for side in range(2)
        for axis in range(3)
    )


def _encode_video(
    scene_dir: Path, frames: int, retain_frames: bool
) -> dict[str, object]:
    frames_dir = scene_dir / "warm/video-frames"
    output_path = scene_dir / "m8-blender-flythrough.mp4"
    ffmpeg = which("ffmpeg")
    if ffmpeg is None:
        raise ValueError("BLENDER_BENCHMARK_FFMPEG_MISSING")
    started = perf_counter()
    run(
        (
            ffmpeg,
            "-y",
            "-framerate",
            "30",
            "-i",
            str(frames_dir / "frame-%04d.png"),
            "-frames:v",
            str(frames),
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
    report = {
        "path": str(output_path),
        "sha256": _digest_file(output_path),
        "frames": frames,
        "fps": 30,
        "encode_s": encode_s,
    }
    if not retain_frames:
        rmtree(frames_dir)
    return report


def _aggregate_report(
    arguments: Namespace,
    scenes: list[dict[str, object]],
    *,
    blender_version: str,
    worker_sha256: str,
    repository_revision: str,
) -> dict[str, object]:
    render_times = [
        float(sample["render_s"])
        for scene in scenes
        for sample in scene["warm"]["render_samples"]
    ]
    build_times = [
        float(scene["performance"]["cold_import_and_preparation_s"]) for scene in scenes
    ]
    return {
        "schema_revision": "m8-blender-openusd-benchmark-report-v1",
        "benchmark_revision": BLENDER_BENCHMARK_REVISION,
        "claim_boundary": "DEVELOPMENT_RENDER_BENCHMARK_ONLY_NOT_M8_OR_DQA_EVIDENCE",
        "repository_revision": repository_revision,
        "preset": arguments.preset.value,
        "blender_version": blender_version,
        "worker_sha256": worker_sha256,
        "resolution": [arguments.width, arguments.height],
        "samples": arguments.samples,
        "requested_scene_count": len(scenes),
        "requested_static_render_count": len(render_times),
        "completed_scene_count": len(scenes),
        "completed_static_render_count": len(render_times),
        "expectations_are_report_only": True,
        "aggregate": {
            "build_p50_s": _percentile(build_times, 0.50),
            "build_p95_s": _percentile(build_times, 0.95),
            "render_p50_s": _percentile(render_times, 0.50),
            "render_p95_s": _percentile(render_times, 0.95),
            "peak_rss_bytes": max(scene["warm"]["peak_rss_bytes"] for scene in scenes),
            "build_expectation": (
                "MET"
                if _percentile(build_times, 0.95) <= BUILD_EXPECTATION_S
                else "MISSED"
            ),
            "render_expectation": (
                "MET"
                if _percentile(render_times, 0.95) <= RENDER_EXPECTATION_S
                else "MISSED"
            ),
        },
        "scenes": scenes,
    }


def _asset_defaults(primary: Path) -> tuple[Path, Path, Path]:
    root = primary / "data/distributed-assets"
    return (
        root
        / "prepared-textures/m8/residential/development-v1/prepared-texture-catalog.json",
        root / "m8-o7-imported-vegetation-v2",
        root / "prepared-catalogs/m8/o8/development-v1",
    )


def _resolve_blender(value: str) -> Path:
    resolved = which(value)
    if resolved is None:
        candidate = Path(value)
        if not candidate.is_file():
            raise ValueError(f"BLENDER_BENCHMARK_EXECUTABLE_MISSING:{value}")
        resolved = str(candidate)
    # Snap application aliases are symlinks to the generic ``snap`` launcher;
    # resolving the alias drops the application name and makes the invocation
    # invalid. Preserve the executable path exactly as discovered.
    return Path(resolved)


def _blender_version(blender: Path) -> str:
    completed = run(
        (str(blender), "--background", "--version"),
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return next(
        (
            line.strip()
            for line in completed.stdout.splitlines()
            if line.startswith("Blender ")
        ),
        "Blender version unavailable",
    )


def _git_revision(root: Path) -> str:
    return run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _camera_fov(view_id: str) -> float:
    if view_id in {"lot-entry", "front-garden-traverse", "rear-garden-approach"}:
        return 58.0
    return 46.0


def _percentile(values: list[float], quantile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("BLENDER_BENCHMARK_PERCENTILE_EMPTY")
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _digest_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
