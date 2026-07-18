#!/usr/bin/env python3
"""Capture one admitted M9 scene from the robot-mounted development rig."""

from __future__ import annotations

import argparse
from pathlib import Path

from robot_cleaner.simulation.genesis.environment.sensor_capture import (
    capture_registered_robot_sensor_rig,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    manifest_path = capture_registered_robot_sensor_rig(
        arguments.registration,
        arguments.output_dir,
    )
    print(manifest_path)


if __name__ == "__main__":
    main()
