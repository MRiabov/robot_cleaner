"""One owner-run review's report: its draw, its camera, and its checkout.

A review window shows created geometry. Whoever reads the result — the owner a
week later, or a session the owner pastes into — needs what the window does not
say out loud: which worktree the code came from, which draw was on screen, and
where the camera pointed. The window shows the short form of that while it is
open, and one key copies the whole block.

Nothing here opens a window. The data models, the git read and the clipboard
write are what a review window is built from, so the report is testable without
a display; the window itself belongs to whoever launched one.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Protocol

import structlog
from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Vec3

logger = structlog.get_logger(__name__)

_GIT_TIMEOUT_S = 10.0
_CLIPBOARD_TIMEOUT_S = 5.0
_UNKNOWN = "unknown"
_DIRTY_MARK = "+"
# What a review window answers, drawn inside the 3D viewport so that the
# viewer's panel never covers it.
_CONTROLS_LEGEND = (
    "left-drag orbit   right-drag pan   wheel zoom\n"
    "Tab panels   C copy diagnostics   Esc or Q quit"
)


class WorktreeIdentity(BaseModel):
    """The checkout the reviewed code was read from."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    path: Path
    branch: Annotated[str, Field(min_length=1, max_length=255)]
    commit: Annotated[str, Field(min_length=4, max_length=64)]
    dirty: bool

    @property
    def label(self) -> str:
        """The short form the window shows; the path stays in the copied block."""
        return f"{self.branch} @ {self.commit}{_DIRTY_MARK if self.dirty else ''}"


class CompiledSceneCounts(BaseModel):
    """The compiled shape a reader compares between two runs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1, max_length=128)]
    static_geom_count: Annotated[int, Field(ge=0)]
    dynamic_body_count: Annotated[int, Field(ge=0)]
    visual_geom_count: Annotated[int, Field(ge=0)]
    terrain_region_count: Annotated[int, Field(ge=0)]
    mesh_count: Annotated[int, Field(ge=0)]
    body_count: Annotated[int, Field(ge=0)]
    geom_count: Annotated[int, Field(ge=0)]
    degree_of_freedom_count: Annotated[int, Field(ge=0)]
    compile_seconds: Annotated[float, Field(ge=0.0)]


class SceneReviewSummary(BaseModel):
    """One run's draw and the compiled scene it built."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    profile: Annotated[str, Field(min_length=1, max_length=128)]
    generator_revision: Annotated[str, Field(min_length=1, max_length=128)]
    asset_catalog_revision: Annotated[str, Field(min_length=1, max_length=128)]
    windowed: bool
    compiled_scene: CompiledSceneCounts

    def as_json(self) -> str:
        """Return the summary file the run leaves beside its verdict."""
        return self.model_dump_json(indent=2) + "\n"


class ReviewCamera(BaseModel):
    """Where the free camera pointed when the report was copied."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    lookat: Vec3
    distance_m: Annotated[float, Field(gt=0.0)]
    azimuth_deg: float
    elevation_deg: Annotated[float, Field(ge=-90.0, le=90.0)]


class SceneReviewDiagnostics(BaseModel):
    """Everything one reader needs to reopen the review that was on screen."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    summary: SceneReviewSummary
    worktree: WorktreeIdentity
    camera: ReviewCamera
    reopen_invocation: Annotated[str, Field(min_length=1)]

    def as_text(self) -> str:
        """Return the block one key puts on the clipboard."""
        counts = self.summary.compiled_scene
        camera = self.camera
        changes = " (uncommitted changes)" if self.worktree.dirty else ""
        return (
            "\n".join(
                (
                    f"scene review: seed {self.summary.seed} "
                    f"profile {self.summary.profile}",
                    f"worktree: {self.worktree.path} "
                    f"[{self.worktree.branch} @ {self.worktree.commit}{changes}]",
                    "scene revisions: "
                    f"generator {self.summary.generator_revision}, "
                    f"catalogue {self.summary.asset_catalog_revision}",
                    f"compiled: {counts.body_count} bodies, "
                    f"{counts.geom_count} geoms, "
                    f"{counts.degree_of_freedom_count} dof in "
                    f"{counts.compile_seconds:.3f} s",
                    f"camera: lookat ({camera.lookat.x_m:.2f}, "
                    f"{camera.lookat.y_m:.2f}, {camera.lookat.z_m:.2f}) m, "
                    f"distance {camera.distance_m:.1f} m, "
                    f"azimuth {camera.azimuth_deg:.1f} deg, "
                    f"elevation {camera.elevation_deg:.1f} deg",
                    f"reopen: {self.reopen_invocation}",
                )
            )
            + "\n"
        )


class ReviewReadout(BaseModel):
    """What a review window draws while it is open."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    header: str
    controls: str
    status: str


class CameraHandle(Protocol):
    """The free camera fields a launched window exposes under `cam`."""

    lookat: Sequence[float]
    distance: float
    azimuth: float
    elevation: float


class WindowHandle(Protocol):
    """The calls a review makes on a launched window, and nothing else."""

    @property
    def cam(self) -> CameraHandle: ...

    def lock(self) -> AbstractContextManager[None]: ...


def read_worktree_identity(root: Path) -> WorktreeIdentity:
    """Read the checkout behind `root`: its path in git, branch, commit, changes."""
    checkout = _git_output(root, "rev-parse", "--show-toplevel")
    branch = _git_output(root, "rev-parse", "--abbrev-ref", "HEAD")
    commit = _git_output(root, "rev-parse", "--short", "HEAD")
    changes = _git_output(root, "status", "--porcelain")
    if checkout is None or branch is None or commit is None or changes is None:
        logger.warning("review.worktree.unread", path=str(root))
        return WorktreeIdentity(
            path=root, branch=_UNKNOWN, commit=_UNKNOWN, dirty=False
        )
    return WorktreeIdentity(
        path=Path(checkout),
        branch="detached" if branch == "HEAD" else branch,
        commit=commit,
        dirty=bool(changes),
    )


def _git_output(root: Path, *arguments: str) -> str | None:
    try:
        completed = subprocess.run(
            ("git", "-C", str(root), *arguments),
            capture_output=True,
            text=True,
            check=False,
            timeout=_GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


class ClipboardStatus(StrEnum):
    """Whether a review report reached the desktop clipboard."""

    COPIED = "copied"
    UNAVAILABLE = "unavailable"


def clipboard_writers() -> tuple[tuple[str, ...], ...]:
    """Return the clipboard writers to try, in order, on this desktop."""
    if sys.platform == "darwin":
        return (("pbcopy",),)
    if sys.platform == "win32":
        return (("clip",),)
    writers: list[tuple[str, ...]] = []
    if os.environ.get("WAYLAND_DISPLAY"):
        writers.append(("wl-copy",))
    writers.append(("xclip", "-selection", "clipboard"))
    writers.append(("xsel", "--clipboard", "--input"))
    return tuple(writers)


def copy_to_clipboard(
    text: str,
    *,
    writers: Sequence[Sequence[str]] | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> ClipboardStatus:
    """Put `text` on the desktop clipboard, or say that no writer took it.

    A review runs on whatever desktop the owner has, so the writers are tried in
    turn and a missing one is not an error: the caller still has the text.

    Every one of these writers forks a child that keeps serving the selection
    after the writer itself exits. That child inherits any pipe left open, so
    the output goes to the void rather than to a captured stream: waiting for a
    pipe that the child still holds would time out on a copy that worked.
    """
    for writer in clipboard_writers() if writers is None else writers:
        try:
            completed = runner(
                list(writer),
                input=text,
                text=True,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_CLIPBOARD_TIMEOUT_S,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if completed.returncode == 0:
            return ClipboardStatus.COPIED
    return ClipboardStatus.UNAVAILABLE


class ReviewReport:
    """One review's report: the draw, the checkout, the camera, and the copy.

    The camera arrives per copy, because the mouse moves it; everything else is
    fixed when the report opens, so a copy names the checkout the running code
    was read from rather than whatever that checkout holds now.
    """

    def __init__(
        self,
        summary: SceneReviewSummary,
        worktree: WorktreeIdentity,
        reopen_invocation: str,
    ) -> None:
        self._summary = summary
        self._worktree = worktree
        self._reopen_invocation = reopen_invocation
        self._status = ""

    def diagnostics(self, camera: ReviewCamera) -> SceneReviewDiagnostics:
        """Snapshot the review as the reader sees it now."""
        return SceneReviewDiagnostics(
            summary=self._summary,
            worktree=self._worktree,
            camera=camera,
            reopen_invocation=self._reopen_invocation,
        )

    def copy(self, camera: ReviewCamera) -> ClipboardStatus:
        """Print the block, put it on the clipboard, and remember what happened."""
        text = self.diagnostics(camera).as_text()
        print(text, end="")
        copied = copy_to_clipboard(text)
        self._status = (
            "diagnostics copied"
            if copied is ClipboardStatus.COPIED
            else "no clipboard tool: the diagnostics are above"
        )
        logger.info("scene.review.reported", clipboard=copied.value)
        return copied

    def readout(self) -> ReviewReadout:
        """Return what the window draws: the draw, the checkout, and the keys."""
        return ReviewReadout(
            header=f"seed {self._summary.seed}  {self._summary.profile}\n"
            f"worktree {self._worktree.label}",
            controls=_CONTROLS_LEGEND,
            status=self._status,
        )
