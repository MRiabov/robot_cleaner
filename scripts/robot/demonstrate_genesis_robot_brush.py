#!/usr/bin/env python3
"""Run the focused R4 brush-contact case or one fresh-process benchmark mode."""

from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
from os import environ
from pathlib import Path
from subprocess import run
from sys import executable
from typing import cast

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict, TypeAdapter

from robot_cleaner.simulation.genesis.robot.cleaning.benchmark import (
    BrushBenchmarkComparison,
    BrushBenchmarkResult,
    benchmark_brush_mode,
)
from robot_cleaner.simulation.genesis.robot.cleaning.contact import (
    BrushContactResult,
    GenesisBrushContactEvaluator,
    brush_contact_passes,
)
from robot_cleaner.simulation.genesis.runtime.adapter import robot_description_path
from robot_cleaner.simulation.hardware_definition.brush import (
    BrushCapabilityMode,
    BrushParameters,
)


class BrushContactManifest(BaseModel):
    """Validated compact output for the focused R4 contact reproducer."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r4-brush-contact-v1"
    genesis_revision: str = "1.2.2"
    preview_mode: str = "full_physics_scene"
    visual_review_status: str = "PENDING_VISUAL_INSPECTION"
    robot_description_sha256: str
    parameters: BrushParameters
    numeric_acceptance_pass: bool
    result: BrushContactResult
    frames: tuple[str, ...]
    frame_sha256: dict[str, str]


class BrushBenchmarkManifest(BaseModel):
    """Validated paired fresh-process R4 benchmark output."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r4-brush-benchmark-v1"
    comparison: BrushBenchmarkComparison
    benchmark_acceptance_pass: bool


BENCHMARK_ADAPTER = TypeAdapter(BrushBenchmarkResult)


def main() -> None:
    arguments = _parser().parse_args()
    output_dir = cast(Path, arguments.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    parameters = replace(BrushParameters(), seed=cast(int, arguments.seed))
    benchmark_mode = cast(str | None, arguments.benchmark_mode)
    if benchmark_mode is not None:
        result = benchmark_brush_mode(
            BrushCapabilityMode(benchmark_mode),
            parameters,
            steps=cast(int, arguments.steps),
            warmup_steps=cast(int, arguments.warmup_steps),
        )
        _write_json(
            output_dir / f"benchmark-{benchmark_mode}.json",
            BENCHMARK_ADAPTER.dump_json(result, indent=2).decode(),
        )
        return

    evaluator = GenesisBrushContactEvaluator(parameters, render_frames=True)
    frames: list[str] = []

    def save_frame(phase: str, rgb: object) -> None:
        path = output_dir / f"brush-{phase}.png"
        # Genesis hands over an RGB array, but the simulator publishes no types,
        # so the contact-case callback stays unannotated.
        Image.fromarray(cast(np.ndarray, rgb)).save(path)
        frames.append(path.name)

    try:
        result = evaluator.run_contact_case(save_frame)
        manifest = BrushContactManifest(
            robot_description_sha256=sha256(
                robot_description_path().read_bytes()
            ).hexdigest(),
            parameters=parameters,
            numeric_acceptance_pass=brush_contact_passes(result, parameters),
            result=result,
            frames=tuple(frames),
            frame_sha256={
                name: sha256((output_dir / name).read_bytes()).hexdigest()
                for name in frames
            },
        )
        _write_json(
            output_dir / "brush-contact-manifest.json",
            manifest.model_dump_json(indent=2),
        )
    finally:
        evaluator.close()
    if not cast(bool, arguments.skip_benchmark):
        comparison = _run_paired_benchmark(
            output_dir,
            seed=parameters.seed,
            steps=cast(int, arguments.steps),
            warmup_steps=cast(int, arguments.warmup_steps),
        )
        benchmark_manifest = BrushBenchmarkManifest(
            comparison=comparison,
            benchmark_acceptance_pass=comparison.passes,
        )
        _write_json(
            output_dir / "brush-benchmark-manifest.json",
            benchmark_manifest.model_dump_json(indent=2),
        )


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=41)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--benchmark-mode",
        choices=tuple(mode.value for mode in BrushCapabilityMode),
    )
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--warmup-steps", type=int, default=100)
    parser.add_argument("--skip-benchmark", action="store_true")
    return parser


def _run_paired_benchmark(
    output_dir: Path, *, seed: int, steps: int, warmup_steps: int
) -> BrushBenchmarkComparison:
    results: dict[BrushCapabilityMode, BrushBenchmarkResult] = {}
    child_process_env = dict(environ)
    child_process_env.setdefault("PYOPENGL_PLATFORM", "egl")
    for mode in BrushCapabilityMode:
        run(
            (
                executable,
                str(Path(__file__).resolve()),
                "--seed",
                str(seed),
                "--output-dir",
                str(output_dir),
                "--benchmark-mode",
                mode.value,
                "--steps",
                str(steps),
                "--warmup-steps",
                str(warmup_steps),
            ),
            check=True,
            env=child_process_env,
        )
        path = output_dir / f"benchmark-{mode.value}.json"
        results[mode] = BENCHMARK_ADAPTER.validate_json(path.read_bytes())
    return BrushBenchmarkComparison(
        visual_only=results[BrushCapabilityMode.VISUAL_ONLY],
        soft_contact=results[BrushCapabilityMode.SOFT_CONTACT],
    )


def _write_json(path: Path, document: str) -> None:
    path.write_text(document + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
