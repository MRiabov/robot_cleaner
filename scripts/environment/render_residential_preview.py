#!/usr/bin/env python3
"""Render the exact admitted M9 residential scene artifacts for visual review."""

from __future__ import annotations

import argparse
from pathlib import Path

from robot_cleaner.simulation.genesis.environment.residential_preview import (
    render_registered_residential_preview,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=720)
    arguments = parser.parse_args()
    path = render_registered_residential_preview(
        arguments.registration,
        arguments.output_dir,
        resolution=(arguments.width, arguments.height),
    )
    print(path)


if __name__ == "__main__":
    main()
