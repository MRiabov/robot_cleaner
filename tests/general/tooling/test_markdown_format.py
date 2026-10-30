import subprocess
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
RUMDL = Path(sys.executable).with_name("rumdl")


def run_rumdl_check(*paths: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        (str(RUMDL), "check", "--config", "pyproject.toml", *map(str, paths)),
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_tracked_markdown_is_formatted_at_80_columns() -> None:
    result = run_rumdl_check(REPOSITORY_ROOT)

    assert result.returncode == 0, (
        "Markdown is not formatted; run `uv run --locked rumdl fmt .`\n" + result.stdout
    )


def test_unwrapped_prose_fails_the_gate(tmp_path: Path) -> None:
    document = tmp_path / "unwrapped.md"
    document.write_text("# Title\n\n" + "word " * 30 + "\n", encoding="utf-8")

    result = run_rumdl_check(document)

    assert result.returncode != 0
    assert "MD013" in result.stdout
