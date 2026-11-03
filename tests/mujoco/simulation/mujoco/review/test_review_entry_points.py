"""The review entry points run as scripts, so the scripts are what is tested.

A session can be perfect as an import and still be broken as a command: a flag
that no longer reaches the preset, a default that hides the wrong window, a
summary written to the wrong place. These run the entry point the way a person
does and read what it left on disk.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[5]
_REVIEW_SCENE = _REPO_ROOT / "scripts" / "manual-verification" / "review_scene.py"
_VIEW_WINDOW_PLAN = (
    _REPO_ROOT
    / "scripts"
    / "manual-verification"
    / "policy"
    / "features"
    / "cleaning"
    / "view_window_plan.py"
)


def _run(script: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        [sys.executable, str(script), *arguments],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert "Traceback" not in completed.stderr, completed.stderr
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return completed


def test_the_review_entry_point_writes_a_headless_summary(tmp_path: Path) -> None:
    """The generic instrument builds, measures, and keeps a session record."""
    completed = _run(
        _REVIEW_SCENE,
        "--headless",
        "--seed",
        "801",
        "--profile",
        "dublin-operable-windows",
        "--spawn",
        "approach",
        "--artifacts-dir",
        str(tmp_path),
    )

    summary = json.loads((tmp_path / "review-session.json").read_text())
    assert summary["seed"] == 801
    assert summary["profile"] == "dublin-operable-windows"
    assert summary["spawn_mode"] == "approach"
    assert summary["spawn"]["x_m"] == pytest.approx(7.06, abs=0.3)
    assert summary["selected_window_id"].startswith("house.window.")
    assert summary["reports"], "the headless pass reports the measurement once"
    assert "tilt" in summary["final_measurement"]
    assert [event["action"] for event in summary["events"]][0] == "START"
    assert [event["action"] for event in summary["events"]][-1] == "END"
    assert "REVIEW" in completed.stdout


def test_a_preset_entry_point_forces_its_own_preset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A caller's `--preset` cannot turn the plan entry point into another one."""
    module = _load(_VIEW_WINDOW_PLAN)
    forwarded: list[list[str]] = []

    def fake_review_main(argv: list[str]) -> int:
        forwarded.append(list(argv))
        return 0

    monkeypatch.setattr(module, "review_main", fake_review_main)
    monkeypatch.setattr(
        sys, "argv", [str(_VIEW_WINDOW_PLAN), "--preset", "freeform", "--headless"]
    )

    assert module.main() == 0

    arguments = forwarded[0]
    assert arguments[:2] == ["--preset", "plan"]
    assert arguments.count("--preset") == 1
    assert "freeform" not in arguments
    assert "--seed" in arguments and "--profile" in arguments


def _load(path: Path) -> ModuleType:
    """Import one script by path, the way the interpreter would run it."""
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
