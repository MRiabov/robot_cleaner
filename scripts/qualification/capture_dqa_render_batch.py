#!/usr/bin/env python3
"""Render a deterministic, shardable O1--O9 source batch for downstream DQA."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from collections import defaultdict
from hashlib import sha256
from json import loads
from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.visual_review import (
    M8_FINAL_VIEW_IDS,
)
from robot_cleaner.evaluation.infrastructure.corpus.dqa_render_batch import (
    DqaRenderBatchReport,
    DqaRenderCapture,
    DqaRenderFailure,
    DqaRenderSample,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    scene_manifest_digest,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_visual_specification,
)
from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from robot_cleaner.simulation.infrastructure.rendering.factory import (
    RendererBackend,
    create_offline_renderer,
)
from robot_cleaner.simulation.infrastructure.rendering.final_scene_offline import (
    M8_FINAL_OFFLINE_RENDER_REVISION,
    render_m8_final_scene_offline,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.dqa_render_batch_samples import (
    DEFAULT_DQA_IMAGES_PER_SEED,
    DEFAULT_DQA_PROFILE,
    DEFAULT_DQA_SEED_COUNT,
    build_batch_samples,
    shard_output_dir,
)
from scripts.assets.asset_store import primary_checkout, repository_root
from scripts.qualification.final_scene_assets import materialize_final_scene_assets


def capture_batch(options: Namespace) -> Path:
    """Render every predeclared sample once and retain all failures."""
    samples = build_batch_samples(
        seed_start=options.seed_start,
        seed_count=options.seed_count,
        images_per_seed=options.images_per_seed,
        profile_id=options.profile,
        shard_index=options.shard_index,
        shard_count=options.shard_count,
        camera_ids=M8_FINAL_VIEW_IDS,
    )
    output_dir = shard_output_dir(
        options.output_dir, options.shard_index, options.shard_count
    )
    root = repository_root()
    primary = primary_checkout(root)
    assets = materialize_final_scene_assets(
        root=root,
        primary=primary,
        texture_manifest_path=options.texture_manifest,
        o8_manifest_path=options.o8_manifest,
        o7_source_manifest_path=options.o7_source_manifest,
        cache_root=options.cache_root or primary / "data/distributed-assets",
        o7_asset_root=options.o7_asset_root,
        o8_catalog_profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW,
    )
    renderer = create_offline_renderer(
        RendererBackend.BLENDER,
        executable=options.blender,
        cache_dir=output_dir / ".blend-cache",
    )
    sky_environment_path = (
        options.sky_environment
        or root / "assets/environment/irish-overcast-sky-dome-v1.png"
    )
    by_seed: dict[int, list[DqaRenderSample]] = defaultdict(list)
    for sample in samples:
        by_seed[sample.seed].append(sample)
    captures: list[DqaRenderCapture] = []
    failures: list[DqaRenderFailure] = []
    for seed, seed_samples in by_seed.items():
        try:
            first = seed_samples[0]
            specification = materialize_o1_visual_specification(
                seed,
                first.profile_id,
                first.frontage_grade_deg,
            )
            group_dir = output_dir / "groups" / first.reconstruction_group_id
            manifest_path = render_m8_final_scene_offline(
                seed,
                first.profile_id,
                first.frontage_grade_deg,
                group_dir,
                renderer=renderer,
                texture_catalog=assets.texture_catalog,
                o7_asset_root=assets.o7_asset_root,
                o8_asset_root=assets.o8_asset_root,
                sky_environment_path=sky_environment_path,
                o8_catalog_profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW,
                resolution=(options.width, options.height),
                specification=specification,
                view_ids=tuple(sample.camera_id for sample in seed_samples),
            )
            payload = loads(manifest_path.read_text(encoding="utf-8"))
            frames = {frame["camera_id"]: frame for frame in payload["dataset_frames"]}
            for sample in seed_samples:
                frame = frames[sample.camera_id]
                rgb = frame["artifacts"]["rgb"]
                captures.append(
                    DqaRenderCapture(
                        sample_id=sample.sample_id,
                        seed=sample.seed,
                        camera_id=sample.camera_id,
                        reconstruction_group_id=sample.reconstruction_group_id,
                        scene_manifest_digest=scene_manifest_digest(specification),
                        render_manifest_relative_path=manifest_path.relative_to(
                            output_dir
                        ).as_posix(),
                        render_manifest_digest=sha256(
                            manifest_path.read_bytes()
                        ).hexdigest(),
                        rgb_relative_path=(group_dir / rgb["relative_path"])
                        .relative_to(output_dir)
                        .as_posix(),
                        rgb_digest=rgb["digest"],
                    )
                )
        except Exception as error:  # noqa: BLE001 - exact failures are batch output
            failures.extend(
                DqaRenderFailure(
                    sample_id=sample.sample_id,
                    reason=f"{type(error).__name__}:{error}",
                )
                for sample in seed_samples
            )
    report = DqaRenderBatchReport(
        renderer_revision=M8_FINAL_OFFLINE_RENDER_REVISION,
        global_seed_start=options.seed_start,
        global_seed_count=options.seed_count,
        images_per_seed=options.images_per_seed,
        shard_index=options.shard_index,
        shard_count=options.shard_count,
        requested_samples=samples,
        captures=tuple(captures),
        failures=tuple(failures),
        claim_boundary=(
            "Static lot-local O1--O9 RGB/depth source frames and physically separate "
            "semantic/normal training truth with exact camera calibration and scene "
            "provenance. 2D labels may be derived from stable semantic rasters; "
            "multiple views from one reconstruction_group_id share exact scene "
            "geometry. Temporal continuity, measured robot state, physics, policy "
            "behavior, dataset adequacy, and model qualification are NOT_EVALUATED."
        ),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / (
        f"dqa-render-batch-shard-{options.shard_index:04d}-of-"
        f"{options.shard_count:04d}.json"
    )
    report_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return report_path


def parse_arguments(arguments: list[str] | None = None) -> Namespace:
    parser = ArgumentParser()
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument("--seed-count", type=int, default=DEFAULT_DQA_SEED_COUNT)
    parser.add_argument(
        "--images-per-seed", type=int, default=DEFAULT_DQA_IMAGES_PER_SEED
    )
    parser.add_argument("--profile", default=DEFAULT_DQA_PROFILE)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/dqa/render-source-batch"),
    )
    parser.add_argument(
        "--texture-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-residential-textures-development-v1.json"),
    )
    parser.add_argument(
        "--o8-manifest",
        type=Path,
        default=Path("config/assets/locks/m8-o8-development-v1.json"),
    )
    parser.add_argument(
        "--o7-source-manifest",
        type=Path,
        default=Path(
            "config/procedural-environments/m8-o7-imported-vegetation-v2.json"
        ),
    )
    parser.add_argument("--o7-asset-root", type=Path)
    parser.add_argument("--cache-root", type=Path)
    parser.add_argument("--blender", type=Path, default=Path("blender"))
    parser.add_argument("--sky-environment", type=Path)
    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    options = parse_arguments(arguments)
    report_path = capture_batch(options)
    report = DqaRenderBatchReport.model_validate_json(
        report_path.read_text(encoding="utf-8")
    )
    print(report_path)  # noqa: T201 - command result
    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
