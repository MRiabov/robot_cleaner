"""CLI coverage for reproducible O1 review entry points."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from robot_cleaner.orchestration.cli import main as cli


def test_o1_rigid_collision_command_forwards_the_fixed_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[int, str, Path, float | None]] = []

    def render(
        seed: int,
        profile: str,
        output_dir: Path,
        *,
        frontage_grade_deg: float | None,
    ) -> Path:
        calls.append((seed, profile, output_dir, frontage_grade_deg))
        return output_dir / "o1-rigid-collision-review-manifest.json"

    monkeypatch.setattr(cli, "render_o1_rigid_collision_review", render)
    result = CliRunner().invoke(
        cli.app,
        [
            "render-m8-o1-rigid-collision",
            "--seed",
            "3012",
            "--profile",
            "dublin-raised-basement-terrace",
            "--frontage-grade-deg",
            "-12",
            "--output-dir",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0
    assert calls == [(3012, "dublin-raised-basement-terrace", tmp_path, -12.0)]
