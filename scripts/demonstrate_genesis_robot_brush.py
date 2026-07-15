#!/usr/bin/env python3
"""Run the focused R4 brush-contact case or one fresh-process benchmark mode."""

from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
from typing import cast

from PIL import Image
from pydantic import BaseModel, ConfigDict, TypeAdapter

from robot_cleaner.simulation.genesis.brush_benchmark import (
    BrushBenchmarkResult,
    benchmark_brush_mode,
)
from robot_cleaner.simulation.genesis.brush_contact import (
    BrushCapabilityMode,
    BrushContactResult,
    BrushParameters,
    GenesisBrushContactEvaluator,
    brush_contact_passes,
)


class BrushContactManifest(BaseModel):
    """Validated compact output for the focused R4 contact reproducer."""

    model_config = ConfigDict(frozen=True)

    schema_revision: str = "m3-r4-brush-contact-v1"
    parameters: BrushParameters
    numeric_acceptance_pass: bool
    result: BrushContactResult
    frames: tuple[str, ...]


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
        Image.fromarray(rgb).save(path)
        frames.append(path.name)

    try:
        result = evaluator.run_contact_case(save_frame)
        evaluator.capture_particle_overlay("recovery-particle-overlay", save_frame)
        manifest = BrushContactManifest(
            parameters=parameters,
            numeric_acceptance_pass=brush_contact_passes(result, parameters),
            result=result,
            frames=tuple(frames),
        )
        _write_json(
            output_dir / "brush-contact-manifest.json",
            manifest.model_dump_json(indent=2),
        )
    finally:
        evaluator.close()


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
    return parser


def _write_json(path: Path, payload: str) -> None:
    path.write_text(payload + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
