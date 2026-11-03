"""The live review session: one scene, one machine, and the review actions.

A session is what the review entry point drives. It owns the machine, the
runtime, the manual loop, and the viewer, and it exposes the actions a reviewer
performs with a key or a preset: report the measurement, select and plan a
window, place the machine at a working position, run that window's pass, and
shove the chassis so the IMU sees a real attitude change.

A placement is a review instrument, not a policy behaviour: it moves the
base to a qualified pose and says so in the log. No measurement is written; the
machine settles and the sensors report what they then measure.
"""

from __future__ import annotations

import shlex
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from math import cos, degrees, pi, sin, sqrt
from pathlib import Path
from random import Random
from types import TracebackType

import numpy as np
from pydantic import BaseModel, ConfigDict

from review.diagnostics import (
    RobotPose,
    SessionDiagnostics,
    compiled_counts,
)
from review.measure import ReviewMeasurement, mobility_runtime
from review.measure import measure as measure_machine
from review.window_pass import (
    PlannedWindowPass,
    WindowPassOptions,
    contact_depths,
    execute,
    nearest_window_id,
    plan_supported,
    window_ids_by_distance,
)
from robot_cleaner.policy.features.cleaning.window.executor import (
    prepare_window_cleaning,
)
from robot_cleaner.policy.features.cleaning.window.presentation import (
    plan_review_boxes,
)
from robot_cleaner.policy.features.cleaning.window.records import (
    WindowCleaningResult,
    WindowStrokeResult,
)
from robot_cleaner.policy.features.cleaning.window.review import plan_window_pass
from robot_cleaner.runtime.features.command_authorization.controller import (
    RuntimeController,
)
from robot_cleaner.runtime.features.command_authorization.models.workflow_state import (
    PhysicalMode,
)
from robot_cleaner.runtime.features.control_loop.manual_loop import (
    ManualDriveLoop,
    ManualInputSource,
)
from robot_cleaner.runtime.features.control_loop.models.manual import (
    DriveTarget,
    ManualInputEvent,
    MastVelocityTarget,
)
from robot_cleaner.shared.geometry.primitives.primitives import (
    Point2D,
    Polygon2D,
    Vec3,
)
from robot_cleaner.simulation.models import (
    ReviewBox,
    ReviewMarker,
    SimulationRuntimeStateSnapshot,
    yaw_from_quaternion,
)
from robot_cleaner.simulation.mujoco.backend import (
    MuJoCoBackend,
    MuJoCoSpawn,
    build_mujoco_backend,
)
from robot_cleaner.simulation.mujoco.kinematics import measure_mast_kinematics
from robot_cleaner.simulation.mujoco.models import BASE_CLEARANCE_M, MuJoCoCamera
from robot_cleaner.simulation.mujoco.recording import MuJoCoRecorder
from robot_cleaner.simulation.mujoco.viewer import (
    LEGEND_EXPANDED,
    MuJoCoViewer,
    Panel,
    brush_markers,
)
from robot_cleaner.simulation.scene.infrastructure.review.review_report import (
    ClipboardStatus,
    WorktreeIdentity,
    copy_to_clipboard,
    read_worktree_identity,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

# The review shove is a torque about the chassis axis, so it is the same on a
# flat scene whatever the heading. The default is bounded well below the torque
# that tips the machine, and it lasts long enough for the IMU to see it.
DEFAULT_SHOVE_TORQUE_NM = 140.0
DEFAULT_SHOVE_TICKS = 45

# The key the window sends for Esc, which also means quit.
ESCAPE = "\x1b"

# `session.py` lives at `scripts/manual-verification/review/session.py`.
_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def review_controls() -> tuple[str, ...]:
    """The driving legend with `C` given to the review's copy key."""
    return tuple(line.replace("   C straighten", "") for line in LEGEND_EXPANDED)


class ReviewAborted(RuntimeError):
    """A scripted action stopped because the review window was closed."""


class SessionAction(StrEnum):
    """The actions a session records beside its measurements."""

    START = "START"
    REPORT = "REPORT"
    PLAN = "PLAN"
    SELECT_WINDOW = "SELECT_WINDOW"
    PLACE = "PLACE"
    CLEAN = "CLEAN"
    SHOVE = "SHOVE"
    END_EPISODE = "END_EPISODE"
    RESTART = "RESTART"
    COPY = "COPY"
    END = "END"


class SessionEvent(BaseModel):
    """One recorded review action, timestamped in simulation time."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    action: SessionAction
    simulation_time_s: float = 0.0
    detail: str = ""


class ReviewSessionSummary(BaseModel):
    """The summary a session writes beside its event log."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: int
    profile: str
    spawn: MuJoCoSpawn
    spawn_mode: str
    selected_window_id: str
    reports: tuple[str, ...]
    events: tuple[SessionEvent, ...]
    final_measurement: str | None
    faults: tuple[str, ...]


@dataclass
class Shove:
    """One bounded physical shove applied to the chassis."""

    axis: tuple[float, float, float]
    torque_nm: float
    remaining_ticks: int


class ReviewInput:
    """Pass the manual vocabulary through and turn review keys into actions.

    The manual loop ignores a key it does not know in continuous mode, so a
    review key would otherwise be harmless but invisible. Intercepting the press
    edge keeps the review action in one place and leaves the loop's own keys
    untouched.
    """

    continuous = True

    def __init__(
        self,
        session: "ReviewSession",
        actions: Mapping[str, Callable[[], object]],
    ) -> None:
        self._session = session
        self._actions = actions

    def __enter__(self) -> "ReviewInput":
        self._source().__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._source().__exit__(exc_type, exc_value, traceback)

    def _source(self) -> ManualInputSource:
        source = self._session.viewer
        if source is None:
            raise RuntimeError("the review session has no input source")
        return source

    def read_available(self) -> tuple[ManualInputEvent, ...]:
        forwarded: list[ManualInputEvent] = []
        for event in self._source().read_available():
            action = self._actions.get(event.key.lower())
            if event.pressed and action is not None:
                try:
                    action()
                except Exception as error:  # noqa: BLE001 - a review must keep running
                    print(f"\n[review action failed] {error}")
                continue
            forwarded.append(event)
        return tuple(forwarded)


@dataclass
class ReviewSession:
    """One scene, one machine, and the review actions over it."""

    scene: ResidentialSceneSpec
    machine: MuJoCoBackend
    runtime: RuntimeController
    options: WindowPassOptions
    seed: int
    spawn_mode: str
    viewer: MuJoCoViewer | None = None
    recorder: MuJoCoRecorder | None = None
    log_path: Path | None = None
    selected_window_id: str = ""
    baseline_z_m: float = 0.0
    start_spawn: MuJoCoSpawn | None = None
    episode_message: str | None = None
    review_boxes: tuple[ReviewBox, ...] = ()
    shove: Shove | None = None
    loop: ManualDriveLoop = field(init=False)
    events: list[SessionEvent] = field(default_factory=list, init=False)
    reports: list[str] = field(default_factory=list, init=False)
    finished: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        self.baseline_z_m = float(self.machine.observe().chassis_position_m[2])
        if self.start_spawn is None:
            self.start_spawn = self.machine.spawn
        if not self.selected_window_id:
            position = self.machine.observe().chassis_position_m
            self.selected_window_id = self.options.window_id or nearest_window_id(
                self.scene, position[0], position[1]
            )
        self.loop = ManualDriveLoop(
            runtime=self.runtime,
            machine=self.machine,
            real_time_pacing=True,
            status=self._status,
            on_tick=self._on_tick,
            should_stop=None if self.viewer is None else lambda: self.viewer.closed,
        )
        self._log(SessionAction.START, f"spawn={self.spawn_mode}")
        print(
            f"Review session: seed {self.seed}, profile {self.scene.profile_id}, "
            f"spawn {self.spawn_mode}, window {self.selected_window_id}."
        )

    # -- readout -----------------------------------------------------------

    def measurement(self) -> ReviewMeasurement:
        """Return the current measured report."""
        return measure_machine(
            self.machine, self.runtime, baseline_z_m=self.baseline_z_m
        )

    def readout_lines(self) -> tuple[str, ...]:
        """Return the lines the window draws on every presented frame."""
        lines = self.measurement().format_lines()
        if self.episode_message is None:
            return lines
        return (self.episode_message, "B restart   Q quit", "", *lines)

    def report(self) -> None:
        """Print and log one complete measurement."""
        measurement = self.measurement()
        lines = measurement.format_lines()
        print("\n" + "\n".join(lines))
        self.reports.append(measurement.model_dump_json())
        self._log(SessionAction.REPORT, measurement.model_dump_json())

    def diagnostics(self, camera: MuJoCoCamera) -> SessionDiagnostics:
        """Snapshot the draw, the machine, the camera, and the checkout."""
        snapshot = self.machine.observe()
        worktree = read_worktree_identity(_REPOSITORY_ROOT)
        position = snapshot.chassis_position_m
        return SessionDiagnostics(
            seed=self.seed,
            profile=self.scene.profile_id,
            spawn_mode=self.spawn_mode,
            selected_window_id=self.selected_window_id,
            generator_revision=self.scene.generator_revision,
            asset_catalog_revision=self.scene.asset_catalog_revision,
            compiled=compiled_counts(self.machine.scene_stats),
            robot=RobotPose(
                position_m=Vec3(
                    x_m=float(position[0]),
                    y_m=float(position[1]),
                    z_m=float(position[2]),
                ),
                yaw_deg=degrees(yaw_from_quaternion(snapshot.chassis_quaternion_wxyz)),
            ),
            camera=camera,
            worktree=worktree,
            reopen_invocation=self._reopen_invocation(worktree),
        )

    def copy_diagnostics(self) -> ClipboardStatus:
        """Print and copy the block that reopens this session's view."""
        if self.viewer is None:
            raise RuntimeError("the review session has no window for a camera")
        diagnostics = self.diagnostics(self.viewer.camera)
        text = diagnostics.as_text()
        print(text, end="")
        copied = copy_to_clipboard(text)
        print(
            "diagnostics copied"
            if copied is ClipboardStatus.COPIED
            else "no clipboard tool: the diagnostics are above"
        )
        self._log(SessionAction.COPY, copied.value)
        return copied

    def _reopen_invocation(self, worktree: WorktreeIdentity) -> str:
        """Return the invocation that reopens this draw from its checkout."""
        script = Path(__file__).resolve().parents[1] / "review_scene.py"
        try:
            inside = script.relative_to(worktree.path)
        except ValueError:
            inside = script
        arguments = (
            f"--seed {self.seed} --profile {shlex.quote(self.scene.profile_id)} "
            f"--spawn {self.spawn_mode}"
        )
        if self.options.window_id:
            arguments += f" --window {shlex.quote(self.options.window_id)}"
        if self.spawn_mode == "at" and self.start_spawn is not None:
            spawn = self.start_spawn
            arguments += f" --at {spawn.x_m:.3f},{spawn.y_m:.3f},{spawn.yaw_rad:.4f}"
        if self.spawn_mode == "approach" and self.options.standoff_m is not None:
            arguments += f" --standoff {self.options.standoff_m:+.3f}"
        return (
            f"cd {shlex.quote(str(worktree.path))} && "
            f"uv run --locked --extra sim python {shlex.quote(str(inside))} "
            f"{arguments}"
        )

    def _status(
        self,
        mode: PhysicalMode,
        drive: DriveTarget,
        mast: MastVelocityTarget,
        snapshot: SimulationRuntimeStateSnapshot,
    ) -> None:
        del mode, drive, mast
        if int(snapshot.simulation_time_s * 2) % 2:
            return
        print(
            f"\r{snapshot.simulation_time_s:6.2f}s  "
            f"window={self.selected_window_id}  "
            f"R report  T/F shove  P plan  G clean  Y place  N next  C copy",
            end="",
            flush=True,
        )

    # -- window selection and plan ----------------------------------------

    def window_ids(self) -> tuple[str, ...]:
        """Return the approach windows nearest first from the machine."""
        position = self.machine.observe().chassis_position_m
        return window_ids_by_distance(self.scene, position[0], position[1])

    def select_next_window(self) -> str:
        """Advance the selected window to the next one by distance."""
        ordered = self.window_ids()
        index = (
            ordered.index(self.selected_window_id)
            if self.selected_window_id in ordered
            else -1
        )
        self.selected_window_id = ordered[(index + 1) % len(ordered)]
        self.review_boxes = ()
        print(f"\nSelected window {self.selected_window_id}.")
        self._log(SessionAction.SELECT_WINDOW, self.selected_window_id)
        return self.selected_window_id

    def _plan_supported(self, options: WindowPassOptions) -> PlannedWindowPass:
        """Plan at a stand-off whose outriggers can actually be prepared."""
        return plan_supported(self.scene, options, seed=self.seed)

    def plan_selected(self) -> tuple[ReviewBox, ...]:
        """Plan the selected window at its working position and draw it.

        The plan is measured on a prepared probe, so it is the run's plan even
        when the reviewed machine is somewhere else in the garden. Drawing it
        where it will run is the point of the preview.
        """
        options = self.options.model_copy(update={"window_id": self.selected_window_id})
        planned = self._plan_supported(options)
        self.review_boxes = plan_review_boxes(
            planned.plan.plan,
            planned.target.frame,
            contact_depths(planned.target, self.options),
        )
        print(
            f"\nPlanned {len(planned.plan.plan.strokes)} strokes for "
            f"{self.selected_window_id} at stand-off {planned.standoff_m:+.2f} m: "
            f"reachable floor {planned.plan.reachable_lower_y_m:.3f} m, head "
            f"{planned.plan.reachable_upper_y_m:.3f} m, planned pane coverage "
            f"{planned.plan.plan.planned_pane_coverage_ratio:.3f}."
        )
        self._log(
            SessionAction.PLAN,
            f"{self.selected_window_id}: {len(planned.plan.plan.strokes)} strokes",
        )
        return self.review_boxes

    # -- staging -----------------------------------------------------------

    def place_at_selected(self) -> None:
        """Move the machine to the selected window's working position."""
        options = self.options.model_copy(update={"window_id": self.selected_window_id})
        planned = self._plan_supported(options)
        self.place_to(planned.spawn)
        print(
            f"\nPlaced at {self.selected_window_id}, stand-off "
            f"{planned.standoff_m:+.2f} m; the machine is in mobility."
        )
        self._log(
            SessionAction.PLACE,
            f"{self.selected_window_id} standoff={planned.standoff_m:+.3f}",
        )

    def place_to(self, spawn: MuJoCoSpawn) -> None:
        """Place the machine at a validated pose and restart its runtime.

        The machine is rebuilt at the spawn rather than reset in place: the
        chassis anchor is a weld whose rest pose is fixed when the mechanism is
        compiled, so a reset at a new pose would still clamp the base to the old
        one. A rebuild is the only way to move the machine and keep the anchor
        honest. The window and the recorder are rebound to the new mechanism.
        """
        has_viewer = self.viewer is not None
        if self.viewer is not None:
            self.viewer.close()
        rebuilt = build_mujoco_backend(scene=self.scene, spawn=spawn, seed=self.seed)
        self.machine.close()
        self.machine = rebuilt
        self.runtime = mobility_runtime(rebuilt)
        self.loop.machine = rebuilt
        self.loop.runtime = self.runtime
        self.loop.reset()
        if self.recorder is not None:
            self.recorder.rebind(rebuilt)
        self.baseline_z_m = float(rebuilt.observe().chassis_position_m[2])
        self.review_boxes = ()
        self.shove = None
        self.episode_message = None
        if has_viewer:
            self.attach_viewer()

    def brush_markers(self) -> tuple[ReviewMarker, ...]:
        """Return the expected and measured brush points while the mast operates.

        The pair is the instrument for "the brush did not go where I asked": the
        yellow sphere is where the rigid kinematics believe the brush is, the
        red one is where the tuft tips actually are. They are drawn only while
        the mast owns the machine, because a mobility frame has nothing to
        compare.
        """
        if self.runtime.physical_mode is not PhysicalMode.MAST_OPERATION:
            return ()
        return brush_markers(self.machine)

    def attach_viewer(self) -> None:
        """Open the review window over the current machine."""
        viewer = MuJoCoViewer(
            self.machine,
            review_boxes=lambda: self.review_boxes,
            legend=review_controls() + ("",) + self.legend(),
            readout=self.readout_lines,
            panel=Panel.COLLAPSED,
            markers=self.brush_markers,
        )
        self.viewer = viewer
        self.loop.should_stop = lambda: viewer.closed
        viewer.open()

    # -- the window pass ---------------------------------------------------

    def run_selected(self) -> WindowCleaningResult:
        """Place, prepare, plan, and run the selected window's whole pass."""
        planned = self._plan_supported(
            self.options.model_copy(update={"window_id": self.selected_window_id})
        )
        self.place_to(planned.spawn)
        if self.viewer is not None:
            self.viewer.present(0, self.machine.observe())
        prepare_window_cleaning(self.machine, self.runtime)
        replanned = replace(
            planned,
            plan=plan_window_pass(
                planned.target,
                measure_mast_kinematics(self.machine),
                planned.planner,
                first_stroke=self.options.first_stroke,
                maximum_strokes=self.options.maximum_strokes,
            ),
        )
        print(
            f"\nCleaning {self.selected_window_id} with "
            f"{len(replanned.plan.plan.strokes)} strokes."
        )
        result = execute(
            self.machine,
            self.runtime,
            replanned,
            self.options,
            on_step=self._on_executor_step,
            on_stroke=self._on_stroke,
        )
        print(
            f"\nPass finished: pane coverage {result.pane_coverage_ratio:.3f}, "
            f"strokes {result.executed_strokes}, frame pass "
            f"{'complete' if result.frame_pass_complete else 'incomplete'}."
        )
        self._log(
            SessionAction.CLEAN,
            f"{self.selected_window_id} pane_coverage={result.pane_coverage_ratio:.3f}",
        )
        return result

    def _on_executor_step(self, snapshot: SimulationRuntimeStateSnapshot) -> None:
        if self.recorder is not None:
            self.recorder.capture(snapshot)
        if self.viewer is not None:
            self.viewer.present(0, snapshot)
            if self.viewer.closed:
                raise ReviewAborted("the review window closed during the pass")

    def _on_stroke(self, result: WindowStrokeResult) -> None:
        del result

    # -- the physical shove ------------------------------------------------

    def shove_about(self, axis: str) -> None:
        """Shove the chassis about its own roll or pitch axis for one second."""
        data = self.machine.data
        chassis = self.machine.binding.chassis_body_id
        rotation = np.asarray(data.xmat[chassis], dtype=float).reshape(3, 3)
        local = (
            np.array([1.0, 0.0, 0.0]) if axis == "roll" else np.array([0.0, 1.0, 0.0])
        )
        direction = rotation @ local
        self.shove = Shove(
            axis=(
                float(direction[0]),
                float(direction[1]),
                float(direction[2]),
            ),
            torque_nm=DEFAULT_SHOVE_TORQUE_NM,
            remaining_ticks=DEFAULT_SHOVE_TICKS,
        )
        self._apply_shove()
        self._log(
            SessionAction.SHOVE,
            f"axis={axis} torque={DEFAULT_SHOVE_TORQUE_NM:.1f} N m",
        )
        print(f"\nShoved about {axis} at {DEFAULT_SHOVE_TORQUE_NM:.0f} N m.")

    def advance_shove(self) -> None:
        """Count one tick of a shove down and clear the applied torque."""
        if self.shove is None:
            return
        self.shove.remaining_ticks -= 1
        if self.shove.remaining_ticks <= 0:
            self.shove = None
            self._clear_shove()
            return
        self._apply_shove()

    def _apply_shove(self) -> None:
        assert self.shove is not None
        index = self.machine.binding.chassis_body_id
        axis = self.shove.axis
        torque = self.shove.torque_nm
        self.machine.data.xfrc_applied[index][3:6] = (
            axis[0] * torque,
            axis[1] * torque,
            axis[2] * torque,
        )

    def _clear_shove(self) -> None:
        self.machine.data.xfrc_applied[self.machine.binding.chassis_body_id][:] = 0.0

    # -- the loop ----------------------------------------------------------

    def key_actions(self) -> Mapping[str, Callable[[], object]]:
        """Return the review keys and the action each performs."""
        return {
            "r": self.report,
            "t": lambda: self.shove_about("roll"),
            "f": lambda: self.shove_about("pitch"),
            "n": self.select_next_window,
            "p": self.plan_selected,
            "y": self.place_at_selected,
            "g": self.run_selected,
            "c": self.copy_diagnostics,
        }

    def legend(self) -> tuple[str, ...]:
        """Return the review key lines the window legend adds."""
        return (
            "REVIEW   R report   T/F shove roll/pitch   N next window",
            "         P plan   Y place   G clean   B restart after a failure",
            "         C copy diagnostics",
        )

    def run(self, maximum_ticks: int | None = None) -> int:
        """Run the manual loop, ending an episode cleanly instead of crashing.

        A rejected actuator command or any other failure inside the loop ends
        the episode: the window keeps drawing, the failure is named in the
        readout, and `B` rebuilds the machine at the episode's opening pose. A
        reviewer who just watched the machine fall over should not have to
        restart the process to see the next case.
        """
        assert self.viewer is not None
        try:
            while True:
                try:
                    return self.loop.run(
                        ReviewInput(self, self.key_actions()),
                        maximum_ticks=maximum_ticks,
                    )
                except ReviewAborted:
                    return self.loop.sequence_id
                except Exception as error:  # noqa: BLE001 - an episode ends, it does not crash
                    if not self._end_episode(error):
                        return self.loop.sequence_id
                    self.restart()
        finally:
            self.finish()

    def finish(self) -> None:
        """Mark the session's end once, whichever path drove it."""
        if self.finished:
            return
        self.finished = True
        self._log(SessionAction.END, f"ticks={self.loop.sequence_id}")

    def _end_episode(self, error: Exception) -> bool:
        """Name the failure, then offer a restart; return whether to restart."""
        reason = f"{type(error).__name__}: {error}"
        self.episode_message = f"EPISODE ENDED  {reason}"
        self._log(SessionAction.END_EPISODE, reason)
        print(f"\nEpisode ended: {reason}")
        if self.viewer is None:
            return False
        print("The window stays open. B restarts at the opening pose; Q quits.")
        return self._wait_for_restart()

    def _wait_for_restart(self) -> bool:
        """Keep drawing the paused window until the reviewer restarts or quits."""
        assert self.viewer is not None
        measured = self.machine.observe()
        while not self.viewer.closed:
            for event in self.viewer.read_available():
                if not event.pressed:
                    continue
                key = event.key.lower()
                if key == "b":
                    return True
                if key == "c":
                    self.copy_diagnostics()
                    continue
                if key in {"q", ESCAPE}:
                    return False
            self.viewer.present(0, measured)
            time.sleep(1.0 / 60.0)
        return False

    def restart(self) -> None:
        """Rebuild the machine at the episode's opening pose and resume."""
        spawn = self.start_spawn
        assert spawn is not None
        print(f"\nRestarting at x={spawn.x_m:+.2f} y={spawn.y_m:+.2f}.")
        self.place_to(spawn)
        self._log(SessionAction.RESTART, f"x={spawn.x_m:+.3f} y={spawn.y_m:+.3f}")

    def _on_tick(self, tick: int, snapshot: SimulationRuntimeStateSnapshot) -> None:
        del tick
        self.advance_shove()
        if self.recorder is not None:
            self.recorder.capture(snapshot)
        if self.viewer is not None:
            self.viewer.present(0, snapshot)

    # -- persistence -------------------------------------------------------

    def _log(self, action: SessionAction, detail: str = "") -> None:
        event = SessionEvent(
            action=action,
            simulation_time_s=self.machine.clock.now_s,
            detail=detail,
        )
        self.events.append(event)
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as stream:
                stream.write(event.model_dump_json() + "\n")

    def summary(self) -> ReviewSessionSummary:
        """Return the session summary a review keeps beside its log."""
        return ReviewSessionSummary(
            seed=self.seed,
            profile=self.scene.profile_id,
            spawn=self.machine.spawn,
            spawn_mode=self.spawn_mode,
            selected_window_id=self.selected_window_id,
            reports=tuple(self.reports),
            events=tuple(self.events),
            final_measurement=self.measurement().model_dump_json(),
            faults=tuple(fault.code.value for fault in self.machine.faults),
        )


def random_spawn(
    scene: ResidentialSceneSpec, rng: Random, *, radius_m: float
) -> MuJoCoSpawn:
    """Draw a drivable spawn on the job site near the qualified one.

    The draw stays inside the property's stay region, out of every no-go region,
    and on ground whose height across the wheelbase does not tilt the machine
    more than its own suspension can absorb. A failed draw falls back to the
    qualified candidate instead of placing the machine somewhere unsafe.
    """
    candidate = MuJoCoSpawn.for_scene(scene)
    for _ in range(200):
        angle = rng.uniform(0.0, 2.0 * pi)
        distance = radius_m * sqrt(rng.random())
        x_m = candidate.x_m + distance * cos(angle)
        y_m = candidate.y_m + distance * sin(angle)
        point = Point2D(x_m=x_m, y_m=y_m)
        if not point_in_polygon(point, scene.stay_region):
            continue
        if any(point_in_polygon(point, region) for region in scene.no_go_regions):
            continue
        if _height_spread_m(scene, x_m, y_m, candidate.yaw_rad) > 0.06:
            continue
        return MuJoCoSpawn(
            x_m=x_m,
            y_m=y_m,
            z_m=scene.terrain.height_at_m(x_m, y_m) + BASE_CLEARANCE_M,
            yaw_rad=candidate.yaw_rad + rng.uniform(-0.7, 0.7),
            roll_rad=candidate.roll_rad,
            pitch_rad=candidate.pitch_rad,
            mast_elevation_rad=0.26,
        )
    return candidate


def _height_spread_m(
    scene: ResidentialSceneSpec, x_m: float, y_m: float, heading_rad: float
) -> float:
    """Return the terrain height range under the four wheel contact points."""
    forward = np.array([cos(heading_rad), np.sin(heading_rad)])
    left = np.array([-forward[1], forward[0]])
    heights = [
        scene.terrain.height_at_m(
            x_m + forward[0] * along + left[0] * across,
            y_m + forward[1] * along + left[1] * across,
        )
        for along, across in (
            (0.21, 0.275),
            (0.21, -0.275),
            (-0.21, 0.275),
            (-0.21, -0.275),
        )
    ]
    return max(heights) - min(heights)


def point_in_polygon(point: Point2D, polygon: Polygon2D) -> bool:
    """Return whether a point is inside or on the edge of a polygon."""
    inside = False
    vertices = polygon.vertices
    for start, end in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
        if (start.y_m > point.y_m) != (end.y_m > point.y_m):
            crossing_x = (end.x_m - start.x_m) * (point.y_m - start.y_m) / (
                end.y_m - start.y_m
            ) + start.x_m
            if point.x_m < crossing_x:
                inside = not inside
    return inside


def default_log_path(directory: Path, seed: int) -> Path:
    """Return one session's event log path."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return directory / f"session-{seed}-{stamp}.jsonl"
