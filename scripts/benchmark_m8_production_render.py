#!/usr/bin/env python3
"""Benchmark one integrated M8 house while the canonical robot moves."""

from __future__ import annotations

import argparse
from pathlib import Path

from robot_cleaner.simulation.environment.residential_texture_catalog import (
    load_prepared_texture_catalog,
)
from robot_cleaner.simulation.genesis.environment.render_benchmark import (
    benchmark_integrated_m8_rendering,
)
from robot_cleaner.simulation.openusd.grass_model import load_prepared_grass_model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--texture-catalog", type=Path, required=True)
    parser.add_argument("--grass-model", type=Path)
    parser.add_argument("--without-modeled-grass", action="store_true")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=120)
    parser.add_argument("--target-fps", type=float, default=30.0)
    parser.add_argument("--report-only", action="store_true")
    arguments = parser.parse_args()
    if (arguments.grass_model is None) == (not arguments.without_modeled_grass):
        parser.error("provide --grass-model or --without-modeled-grass")
    grass_model = None
    if not arguments.without_modeled_grass:
        assert arguments.grass_model is not None
        grass_model = load_prepared_grass_model(arguments.grass_model)
    path = benchmark_integrated_m8_rendering(
        arguments.output_dir,
        texture_catalog=load_prepared_texture_catalog(arguments.texture_catalog),
        grass_model=grass_model,
        frame_count=arguments.frames,
        target_fps=arguments.target_fps,
        enforce_target=not arguments.report_only,
    )
    print(path)


if __name__ == "__main__":
    main()
