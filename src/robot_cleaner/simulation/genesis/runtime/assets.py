"""Canonical checked-in asset paths used by Genesis runtime assembly."""

from pathlib import Path


def robot_description_path() -> Path:
    return Path(__file__).resolve().parents[2] / "hardware_definition" / "p0_robot.urdf"


def single_pane_description_path() -> Path:
    """Return M5's fixed rectangular-pane Genesis asset."""
    return Path(__file__).resolve().parents[1] / "assets" / "single_pane.urdf"
