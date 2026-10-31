import subprocess
from pathlib import Path

import pytest

from scripts.development.checks.folder_structure.check_python_file_size import (
    check_files,
    main,
)


def write_lines(path: Path, line_count: int) -> None:
    path.write_text("line\n" * line_count, encoding="utf-8")


@pytest.mark.parametrize("line_count", [0, 799])
def test_file_below_warning_limit_passes_silently(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line_count: int
) -> None:
    source_file = tmp_path / "source.py"
    write_lines(source_file, line_count)

    assert check_files([source_file]) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("line_count", [800, 1199])
def test_large_file_warns_without_failing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line_count: int
) -> None:
    source_file = tmp_path / "source.py"
    write_lines(source_file, line_count)

    assert check_files([source_file]) == 0
    assert "WARNING" in capsys.readouterr().out


@pytest.mark.parametrize("line_count", [1200, 1400])
def test_oversized_file_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line_count: int
) -> None:
    source_file = tmp_path / "source.py"
    write_lines(source_file, line_count)

    assert check_files([source_file]) == 1
    assert "ERROR" in capsys.readouterr().out


def test_no_paths_is_a_usage_error() -> None:
    with pytest.raises(SystemExit, match="2"):
        main([])


def test_all_tracked_fails_for_oversized_python_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    source_file = tmp_path / "oversized.py"
    write_lines(source_file, 1200)
    subprocess.run(("git", "add", "oversized.py"), cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)

    assert main(["--all-tracked"]) == 1
    assert "oversized.py has 1200 lines" in capsys.readouterr().out
