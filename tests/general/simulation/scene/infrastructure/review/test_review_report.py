"""The review report: what one window says about its draw and its checkout.

The report is the block a reader copies and the readout the window draws, so
these tests pin the text, the git read behind it, and the clipboard writers it
is offered to. No tier here opens a window or renders.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.infrastructure.review import review_report
from robot_cleaner.simulation.scene.infrastructure.review.review_report import (
    ClipboardStatus,
    CompiledSceneCounts,
    ReviewCamera,
    ReviewReport,
    SceneReviewDiagnostics,
    SceneReviewSummary,
    WorktreeIdentity,
    copy_to_clipboard,
    read_worktree_identity,
)


def _summary() -> SceneReviewSummary:
    return SceneReviewSummary(
        seed=801,
        profile="dublin-operable-windows",
        generator_revision="generator-r4",
        asset_catalog_revision="catalogue-r3",
        windowed=True,
        compiled_scene=CompiledSceneCounts(
            semantic_id="scene-801",
            static_geom_count=41,
            dynamic_body_count=2,
            visual_geom_count=57,
            terrain_region_count=9,
            mesh_count=12,
            body_count=210,
            geom_count=480,
            degree_of_freedom_count=0,
            compile_seconds=0.412,
        ),
    )


def _worktree(dirty: bool = False) -> WorktreeIdentity:
    return WorktreeIdentity(
        path=Path("/worktrees/fix-scene-review-window"),
        branch="fix-scene-review-window",
        commit="4bb025da",
        dirty=dirty,
    )


def _camera() -> ReviewCamera:
    return ReviewCamera(
        lookat=Vec3(x_m=1.25, y_m=-3.5, z_m=5.75),
        distance_m=42.0,
        azimuth_deg=135.0,
        elevation_deg=-35.0,
    )


def _diagnostics() -> SceneReviewDiagnostics:
    return SceneReviewDiagnostics(
        summary=_summary(),
        worktree=_worktree(),
        camera=_camera(),
        reopen_invocation="cd /worktrees/review && uv run python view_generated_scene.py",
    )


def test_the_report_names_the_draw_the_camera_and_the_checkout() -> None:
    text = _diagnostics().as_text()
    assert "seed 801 profile dublin-operable-windows" in text
    assert "worktree: /worktrees/fix-scene-review-window" in text
    assert "fix-scene-review-window @ 4bb025da" in text
    assert "lookat (1.25, -3.50, 5.75) m" in text
    assert "distance 42.0 m" in text
    assert "azimuth 135.0 deg" in text
    assert "elevation -35.0 deg" in text
    assert "210 bodies, 480 geoms, 0 dof" in text
    assert "reopen: cd /worktrees/review" in text


def test_the_report_marks_a_checkout_with_uncommitted_changes() -> None:
    assert _worktree(dirty=True).label == "fix-scene-review-window @ 4bb025da+"
    assert _worktree().label == "fix-scene-review-window @ 4bb025da"


def test_the_summary_file_carries_the_draw_and_the_compiled_scene() -> None:
    document = _summary().as_json()
    assert document.endswith("\n")
    assert '"seed": 801' in document
    assert '"compiled_scene"' in document
    assert '"body_count": 210' in document


def _committed_checkout(path: Path) -> Path:
    # An empty home keeps the machine's own git identity out of the fixture.
    git_env = {
        **os.environ,
        "HOME": str(path),
        "GIT_AUTHOR_NAME": "Review",
        "GIT_AUTHOR_EMAIL": "review@example.invalid",
        "GIT_COMMITTER_NAME": "Review",
        "GIT_COMMITTER_EMAIL": "review@example.invalid",
    }
    (path / "scene.txt").write_text("one scene\n", encoding="utf-8")
    for argv in (
        ("git", "init", "-b", "review"),
        ("git", "add", "--all"),
        ("git", "commit", "-m", "one scene"),
    ):
        subprocess.run(
            argv,
            cwd=path,
            env=git_env,
            check=True,
            capture_output=True,
        )
    return path


def test_a_checkout_reports_the_branch_and_commit_it_stands_on(
    tmp_path: Path,
) -> None:
    checkout = _committed_checkout(tmp_path)
    identity = read_worktree_identity(checkout)
    assert identity.path == checkout.resolve()
    assert identity.branch == "review"
    assert len(identity.commit) >= 7
    assert not identity.dirty


def test_a_checkout_with_an_edited_file_reports_it(tmp_path: Path) -> None:
    checkout = _committed_checkout(tmp_path)
    (checkout / "scene.txt").write_text("an edited scene\n", encoding="utf-8")
    assert read_worktree_identity(checkout).dirty


def test_a_directory_git_cannot_read_is_still_reported(tmp_path: Path) -> None:
    identity = read_worktree_identity(tmp_path)
    assert identity.path == tmp_path
    assert identity.branch == "unknown"
    assert not identity.dirty


class _Finished:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode


class _ClipboardWriter:
    """Stand in for a desktop clipboard writer that takes or refuses the text.

    A `None` answer raises as a writer that is not installed on this machine.
    """

    def __init__(self, *answers: int | None) -> None:
        self._answers = list(answers)
        self.tried: list[list[str]] = []

    def __call__(
        self,
        argv: list[str],
        *,
        input: str,
        text: bool,
        check: bool,
        stdout: int,
        stderr: int,
        timeout: float,
    ) -> _Finished:
        del input, text, check, stdout, stderr, timeout
        self.tried.append(argv)
        answer = self._answers[len(self.tried) - 1]
        if answer is None:
            raise FileNotFoundError(argv[0])
        return _Finished(answer)


def test_the_first_writer_that_takes_the_text_reports_copied() -> None:
    writer = _ClipboardWriter(1, 0)
    status = copy_to_clipboard(
        "scene review", writers=(("missing-tool",), ("wl-copy",)), runner=writer
    )
    assert status is ClipboardStatus.COPIED
    assert writer.tried == [["missing-tool"], ["wl-copy"]]


def test_a_desktop_without_a_writer_reports_unavailable() -> None:
    writer = _ClipboardWriter(None, None)
    status = copy_to_clipboard(
        "scene review", writers=(("wl-copy",), ("xclip",)), runner=writer
    )
    assert status is ClipboardStatus.UNAVAILABLE


@pytest.mark.parametrize("returncode", [1, 2, 127])
def test_a_writer_that_refuses_the_text_reports_unavailable(returncode: int) -> None:
    status = copy_to_clipboard(
        "scene review",
        writers=(("wl-copy",),),
        runner=_ClipboardWriter(returncode),
    )
    assert status is ClipboardStatus.UNAVAILABLE


def _report() -> ReviewReport:
    return ReviewReport(
        _summary(), _worktree(), "cd /worktrees/review && uv run the review"
    )


def test_the_readout_names_the_draw_the_checkout_and_the_keys() -> None:
    readout = _report().readout()
    assert readout.header.splitlines() == [
        "seed 801  dublin-operable-windows",
        "worktree fix-scene-review-window @ 4bb025da",
    ]
    assert "wheel zoom" in readout.controls
    assert "C copy diagnostics" in readout.controls
    assert readout.status == ""


def test_a_copy_reports_the_camera_it_was_given(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def copied(_text: str) -> ClipboardStatus:
        return ClipboardStatus.COPIED

    monkeypatch.setattr(review_report, "copy_to_clipboard", copied)
    report = _report()
    assert report.copy(_camera()) is ClipboardStatus.COPIED
    printed = capsys.readouterr().out
    assert "camera: lookat (1.25, -3.50, 5.75) m" in printed
    assert report.readout().status == "diagnostics copied"


def test_a_copy_without_a_clipboard_tool_says_where_the_block_went(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable(_text: str) -> ClipboardStatus:
        return ClipboardStatus.UNAVAILABLE

    monkeypatch.setattr(review_report, "copy_to_clipboard", unavailable)
    report = _report()
    report.copy(_camera())
    assert report.readout().status == "no clipboard tool: the diagnostics are above"


def test_the_readout_carries_only_the_status_of_the_last_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = [ClipboardStatus.UNAVAILABLE, ClipboardStatus.COPIED]

    def next_answer(_text: str) -> ClipboardStatus:
        return answers.pop(0)

    monkeypatch.setattr(review_report, "copy_to_clipboard", next_answer)
    report = _report()
    report.copy(_camera())
    assert "no clipboard" in report.readout().status
    report.copy(_camera())
    assert report.readout().status == "diagnostics copied"
