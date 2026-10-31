import subprocess
from pathlib import Path

import pytest

from scripts.development.checks.docs.check_docs_images import (
    PER_FILE_BYTES,
    TOTAL_BYTES,
    check_files,
    main,
)


def write_image(path: Path, byte_count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * byte_count)


@pytest.mark.parametrize("byte_count", [0, PER_FILE_BYTES])
def test_image_at_the_per_file_limit_passes_silently(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], byte_count: int
) -> None:
    image = tmp_path / "figure.webp"
    write_image(image, byte_count)

    assert check_files([image]) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("byte_count", [PER_FILE_BYTES + 1, PER_FILE_BYTES * 8])
def test_oversized_image_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], byte_count: int
) -> None:
    image = tmp_path / "figure.png"
    write_image(image, byte_count)

    assert check_files([image]) == 1
    assert "ERROR" in capsys.readouterr().out


def test_images_within_the_per_file_limit_but_over_the_total_budget_fail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    images = []
    for index in range(TOTAL_BYTES // PER_FILE_BYTES + 1):
        image = tmp_path / f"figure-{index}.jpg"
        write_image(image, PER_FILE_BYTES)
        images.append(image)

    assert check_files(images) == 1
    assert "documentation images total" in capsys.readouterr().out


def test_no_paths_is_a_usage_error() -> None:
    with pytest.raises(SystemExit, match="2"):
        main([])


def test_all_tracked_fails_for_oversized_docs_image(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    write_image(tmp_path / "docs" / "images" / "oversized.png", PER_FILE_BYTES + 1)
    subprocess.run(("git", "add", "docs"), cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)

    assert main(["--all-tracked"]) == 1
    assert "oversized.png is 500 KB; the limit is 500 KB" in capsys.readouterr().out


def test_all_tracked_ignores_images_outside_docs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    write_image(tmp_path / "assets" / "texture.png", PER_FILE_BYTES * 4)
    subprocess.run(("git", "add", "assets"), cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)

    assert main(["--all-tracked"]) == 0
    assert capsys.readouterr().out == ""
