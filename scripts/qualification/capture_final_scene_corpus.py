#!/usr/bin/env python3
"""Render an exact neutral corpus prefix through the integrated O1--O9 path."""

from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
from json import loads
from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.render_corpus import (
    FinalSceneCorpusCapture,
    FinalSceneCorpusCaptureReport,
    GenesisCaptureFailure,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    SynthesisCorpusReport,
    SynthesisSceneStatus,
    scene_manifest_digest,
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
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec
from scripts.assets.asset_store import primary_checkout, repository_root
from scripts.qualification.final_scene_assets import materialize_final_scene_assets


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--neutral-report", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--output-dir", type=Path, required=True)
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
    options = parser.parse_args(arguments)
    neutral = SynthesisCorpusReport.model_validate_json(
        options.neutral_report.read_text(encoding="utf-8")
    )
    if options.count < 1 or options.count > len(neutral.results):
        raise ValueError("FINAL_CAPTURE_COUNT_OUTSIDE_NEUTRAL_REPORT")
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
        cache_dir=options.output_dir / ".blend-cache",
    )
    sky_environment_path = (
        options.sky_environment
        or root / "assets/environment/irish-overcast-sky-dome-v1.png"
    )
    captures: list[FinalSceneCorpusCapture] = []
    failures: list[GenesisCaptureFailure] = []
    neutral_root = options.neutral_report.parent
    selected = neutral.results[: options.count]
    for result in selected:
        try:
            if (
                result.status is not SynthesisSceneStatus.GENERATED
                or result.manifest_relative_path is None
            ):
                raise ValueError("FINAL_CAPTURE_NEUTRAL_SOURCE_UNAVAILABLE")
            if result.manifest_digest is None:
                raise ValueError("FINAL_CAPTURE_NEUTRAL_SOURCE_DIGEST_UNAVAILABLE")
            specification = ResidentialSceneSpec.model_validate_json(
                (neutral_root / result.manifest_relative_path).read_text(
                    encoding="utf-8"
                )
            )
            if scene_manifest_digest(specification) != result.manifest_digest:
                raise ValueError("FINAL_CAPTURE_SCENE_MANIFEST_DIGEST_MISMATCH")
            unit_dir = options.output_dir / "units" / f"{result.ordinal:04d}"
            manifest_path = render_m8_final_scene_offline(
                specification.seed,
                specification.profile_id,
                specification.terrain_profile.frontage_grade_deg,
                unit_dir,
                renderer=renderer,
                texture_catalog=assets.texture_catalog,
                o7_asset_root=assets.o7_asset_root,
                o8_asset_root=assets.o8_asset_root,
                sky_environment_path=sky_environment_path,
                o8_catalog_profile=O8CatalogProfile.QUICK_PIPELINE_REVIEW,
                resolution=(options.width, options.height),
                specification=specification,
            )
            payload = loads(manifest_path.read_text(encoding="utf-8"))
            frames = payload["dataset_frames"]
            captures.append(
                FinalSceneCorpusCapture(
                    unit_id=result.unit_id,
                    scene_manifest_digest=result.manifest_digest,
                    renderer_revision=M8_FINAL_OFFLINE_RENDER_REVISION,
                    render_manifest_relative_path=manifest_path.relative_to(
                        options.output_dir
                    ).as_posix(),
                    render_manifest_digest=sha256(
                        manifest_path.read_bytes()
                    ).hexdigest(),
                    camera_ids=tuple(frame["camera_id"] for frame in frames),
                    frame_count=len(frames),
                )
            )
        except Exception as error:  # noqa: BLE001 - retain every requested failure
            failures.append(
                GenesisCaptureFailure(
                    unit_id=result.unit_id,
                    reason=f"{type(error).__name__}:{error}",
                )
            )
    report = FinalSceneCorpusCaptureReport(
        neutral_report_digest=neutral.digest,
        requested_unit_ids=tuple(result.unit_id for result in selected),
        captures=tuple(captures),
        failures=tuple(failures),
    )
    options.output_dir.mkdir(parents=True, exist_ok=True)
    report_path = options.output_dir / "final-scene-corpus-capture-report.json"
    report_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(report_path)
    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
