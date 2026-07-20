"""CLI coverage for reproducible O2 review entry points."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from robot_cleaner.orchestration.cli import main as cli


def test_o2_rigid_collision_command_forwards_the_fixed_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[int, str, Path]] = []

    def render(seed: int, profile: str, output_dir: Path) -> Path:
        calls.append((seed, profile, output_dir))
        return output_dir / "o2-rigid-collision-review-manifest.json"

    monkeypatch.setattr(cli, "render_o2_rigid_collision_review", render)
    result = CliRunner().invoke(
        cli.app,
        [
            "render-m8-o2-rigid-collision",
            "--seed",
            "201",
            "--profile",
            "dublin-reference-01",
            "--output-dir",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0
    assert calls == [(201, "dublin-reference-01", tmp_path)]
