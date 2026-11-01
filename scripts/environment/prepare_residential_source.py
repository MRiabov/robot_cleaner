#!/usr/bin/env python3
"""Prepare the O1--O6 development scene artifacts for M9 ENVF-1/LOAD-1 work."""

from __future__ import annotations

import argparse
from pathlib import Path

from robot_cleaner.simulation.genesis.environment.review.street_base import (
    build_o1_runtime_scene_specification,
)
from robot_cleaner.simulation.genesis.environment.terrain.residential import (
    O1_TERRAIN_ADAPTER_REVISION,
)
from robot_cleaner.simulation.infrastructure.openusd.residential_source import (
    write_development_residential_source,
)

_BACKEND_REVISION = "genesis-1.2.2-cpu"
_RENDERER_REVISION = "m8-o6-runtime-review-v2"
_SENSOR_RIG_REVISION = "m9-sensor-rig-development-v1"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=2)
    parser.add_argument("--profile", default="dublin-raised-basement-terrace")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-9/scene-source"),
    )
    arguments = parser.parse_args()
    if arguments.seed < 0:
        parser.error("--seed must be non-negative")
    scene = build_o1_runtime_scene_specification(
        arguments.seed,
        arguments.profile,
        require_executable_front_route=True,
    )
    registration = write_development_residential_source(
        scene,
        arguments.output_dir,
        renderer_revision=_RENDERER_REVISION,
        terrain_revision=O1_TERRAIN_ADAPTER_REVISION,
        backend_revision=_BACKEND_REVISION,
        sensor_rig_revision=_SENSOR_RIG_REVISION,
    )
    print(registration)


if __name__ == "__main__":
    main()
