#!/usr/bin/env python3
"""Capture OS-level Genesis keyboard teleoperation measurements under Xvfb."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from argparse import ArgumentParser, Namespace
from math import ceil, hypot
from pathlib import Path
from statistics import median
from typing import Final

from PIL import Image, ImageDraw, ImageGrab

_DISPLAY_WIDTH: Final = 1280
_DISPLAY_HEIGHT: Final = 900
_READY_EVENT: Final = "simulation.manual_viewer_input_waiting_for_first_event"
_RECEIVED_EVENT: Final = "simulation.manual_viewer_input_received"
_STATUS_PATTERN: Final = re.compile(
    r"pose x=(?P<x>[+-]\d+\.\d+) y=(?P<y>[+-]\d+\.\d+) "
    r"yaw=(?P<yaw>[+-]\d+\.\d+)"
)
_BUILD_TIMEOUT_S: Final = 900.0
_MOTION_TIMEOUT_S: Final = 120.0
_MINIMUM_VISIBLE_DISPLACEMENT_M: Final = 0.10
_LATENCY_SAMPLE_COUNT: Final = 10


class X11Keyboard:
    """Focus one X11 window and inject real keyboard events through XTest."""

    def __init__(self, display_name: str) -> None:
        self._x11 = ctypes.CDLL("libX11.so.6")
        self._xtst = ctypes.CDLL("libXtst.so.6")
        self._configure_signatures()
        self._display = self._x11.XOpenDisplay(display_name.encode())
        if not self._display:
            raise RuntimeError(f"X11_DISPLAY_OPEN_FAILED:{display_name}")

    def close(self) -> None:
        if self._display:
            self._x11.XCloseDisplay(self._display)
            self._display = None

    def focus_genesis_window(self) -> int:
        """Find and focus the live Genesis top-level window."""
        root = self._x11.XDefaultRootWindow(self._display)
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            for window in self._children(root):
                name = self._window_name(window)
                if "Genesis" not in name:
                    continue
                self._x11.XRaiseWindow(self._display, window)
                self._x11.XSetInputFocus(self._display, window, 2, 0)
                self._x11.XFlush(self._display)
                return window
            time.sleep(0.1)
        raise RuntimeError("GENESIS_X11_WINDOW_NOT_FOUND")

    def key(self, name: str, *, pressed: bool) -> None:
        """Inject one key edge into the currently focused X11 window."""
        symbol = self._x11.XStringToKeysym(name.encode())
        if symbol == 0:
            raise ValueError(f"X11_KEYSYM_UNKNOWN:{name}")
        keycode = self._x11.XKeysymToKeycode(self._display, symbol)
        if keycode == 0:
            raise RuntimeError(f"X11_KEYCODE_UNAVAILABLE:{name}")
        accepted = self._xtst.XTestFakeKeyEvent(self._display, keycode, pressed, 0)
        self._x11.XFlush(self._display)
        if accepted == 0:
            raise RuntimeError(f"X11_KEY_INJECTION_FAILED:{name}:{pressed}")

    def _children(self, window: int) -> tuple[int, ...]:
        root = ctypes.c_ulong()
        parent = ctypes.c_ulong()
        children = ctypes.POINTER(ctypes.c_ulong)()
        count = ctypes.c_uint()
        accepted = self._x11.XQueryTree(
            self._display,
            window,
            ctypes.byref(root),
            ctypes.byref(parent),
            ctypes.byref(children),
            ctypes.byref(count),
        )
        if accepted == 0:
            return ()
        try:
            return tuple(int(children[index]) for index in range(count.value))
        finally:
            if children:
                self._x11.XFree(children)

    def _window_name(self, window: int) -> str:
        name = ctypes.c_char_p()
        if self._x11.XFetchName(self._display, window, ctypes.byref(name)) == 0:
            return ""
        try:
            return name.value.decode(errors="replace") if name.value else ""
        finally:
            if name:
                self._x11.XFree(name)

    def _configure_signatures(self) -> None:
        display_pointer = ctypes.c_void_p
        window = ctypes.c_ulong
        self._x11.XOpenDisplay.argtypes = (ctypes.c_char_p,)
        self._x11.XOpenDisplay.restype = display_pointer
        self._x11.XCloseDisplay.argtypes = (display_pointer,)
        self._x11.XDefaultRootWindow.argtypes = (display_pointer,)
        self._x11.XDefaultRootWindow.restype = window
        self._x11.XQueryTree.argtypes = (
            display_pointer,
            window,
            ctypes.POINTER(window),
            ctypes.POINTER(window),
            ctypes.POINTER(ctypes.POINTER(window)),
            ctypes.POINTER(ctypes.c_uint),
        )
        self._x11.XQueryTree.restype = ctypes.c_int
        self._x11.XFetchName.argtypes = (
            display_pointer,
            window,
            ctypes.POINTER(ctypes.c_char_p),
        )
        self._x11.XFetchName.restype = ctypes.c_int
        self._x11.XFree.argtypes = (ctypes.c_void_p,)
        self._x11.XRaiseWindow.argtypes = (display_pointer, window)
        self._x11.XSetInputFocus.argtypes = (
            display_pointer,
            window,
            ctypes.c_int,
            ctypes.c_ulong,
        )
        self._x11.XFlush.argtypes = (display_pointer,)
        self._x11.XStringToKeysym.argtypes = (ctypes.c_char_p,)
        self._x11.XStringToKeysym.restype = ctypes.c_ulong
        self._x11.XKeysymToKeycode.argtypes = (display_pointer, ctypes.c_ulong)
        self._x11.XKeysymToKeycode.restype = ctypes.c_ubyte
        self._xtst.XTestFakeKeyEvent.argtypes = (
            display_pointer,
            ctypes.c_uint,
            ctypes.c_bool,
            ctypes.c_ulong,
        )
        self._xtst.XTestFakeKeyEvent.restype = ctypes.c_int


def main() -> None:
    arguments = _parser().parse_args()
    scene_artifacts_dir = arguments.output_dir.resolve()
    scene_artifacts_dir.mkdir(parents=True, exist_ok=True)
    display_name = _available_display()
    xvfb_log = scene_artifacts_dir / "xvfb.log"
    console_path = scene_artifacts_dir / "control-console.txt"
    structured_log = scene_artifacts_dir / "control-events.jsonl"
    xvfb = _start_xvfb(display_name, xvfb_log)
    controller: subprocess.Popen[bytes] | None = None
    keyboard: X11Keyboard | None = None
    try:
        controller = _start_controller(
            arguments, display_name, console_path, structured_log
        )
        _wait_for_log_event(controller, structured_log, _READY_EVENT, _BUILD_TIMEOUT_S)
        keyboard = X11Keyboard(display_name)
        window_id = keyboard.focus_genesis_window()
        initial_pose = _wait_for_pose(controller, console_path, _BUILD_TIMEOUT_S)
        input_to_actuator_command_latencies_s = (
            _measure_input_to_actuator_command_latencies(keyboard, structured_log)
        )
        initial_frame = scene_artifacts_dir / "01-before-w.png"
        _capture_display(display_name, initial_frame)

        movement_started_at = time.perf_counter()
        keyboard.key("w", pressed=True)
        _wait_for_input(structured_log, key="w", pressed=True, timeout_s=30.0)
        moving_pose = _wait_for_displacement(
            controller,
            console_path,
            initial_pose,
            _MINIMUM_VISIBLE_DISPLACEMENT_M,
            _MOTION_TIMEOUT_S,
        )
        movement_wall_duration_s = time.perf_counter() - movement_started_at
        time.sleep(0.5)
        moving_frame = scene_artifacts_dir / "02-w-held-moving.png"
        _capture_display(display_name, moving_frame)

        keyboard.key("w", pressed=False)
        _wait_for_input(structured_log, key="w", pressed=False, timeout_s=30.0)
        time.sleep(2.0)
        stopped_pose = _latest_pose(console_path)
        stopped_frame = scene_artifacts_dir / "03-after-w-release.png"
        _capture_display(display_name, stopped_frame)

        keyboard.key("q", pressed=True)
        keyboard.key("q", pressed=False)
        controller.wait(timeout=120.0)
        if controller.returncode != 0:
            raise RuntimeError(f"CONTROL_PROCESS_FAILED:{controller.returncode}")

        contact_sheet = scene_artifacts_dir / "keyboard-measurement-contact-sheet.png"
        _contact_sheet(
            (
                ("BEFORE W", initial_frame),
                ("W HELD / MOVING", moving_frame),
                ("AFTER RELEASE", stopped_frame),
            ),
            contact_sheet,
        )
        displacement = hypot(
            moving_pose[0] - initial_pose[0], moving_pose[1] - initial_pose[1]
        )
        report = {
            "schema_version": "m8-keyboard-measurement-v2",
            "outcome": "PASSED",
            "input_source": "X11 XTest OS-level key events",
            "display": display_name,
            "genesis_window_id": window_id,
            "key_sequence": ["W_DOWN", "W_UP", "Q_DOWN", "Q_UP"],
            "initial_pose_xy_yaw": initial_pose,
            "moving_pose_xy_yaw": moving_pose,
            "stopped_pose_xy_yaw": stopped_pose,
            "visible_displacement_m": displacement,
            "movement_wall_duration_s": movement_wall_duration_s,
            "effective_wall_speed_mps": displacement / movement_wall_duration_s,
            "received_w_hold_events": _count_input_events(
                structured_log, key="w", pressed=True
            ),
            "received_w_release_events": _count_input_events(
                structured_log, key="w", pressed=False
            ),
            "input_to_actuator_command_latency_source": (
                "X11 C press/release edge to simulation.manual_input_applied"
            ),
            "input_to_actuator_command_latency_sample_count": len(
                input_to_actuator_command_latencies_s
            ),
            "input_to_actuator_command_latency_p50_s": median(
                input_to_actuator_command_latencies_s
            ),
            "input_to_actuator_command_latency_p95_s": _percentile(
                input_to_actuator_command_latencies_s, 0.95
            ),
            "screenshots": {
                path.name: _sha256(path)
                for path in (initial_frame, moving_frame, stopped_frame, contact_sheet)
            },
            "claim_limits": (
                "Developer measurement of OS-level keyboard delivery through the "
                "Genesis viewer and visible controller-backed chassis displacement "
                "in one integrated full-physics session. This is not M8 acceptance, "
                "M9 policy qualification, route execution, cleaning contact, or policy measurement."
            ),
        }
        report_path = scene_artifacts_dir / "keyboard-measurement.json"
        report_path.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(report_path)
        print(contact_sheet)
    finally:
        if keyboard is not None:
            keyboard.close()
        if controller is not None and controller.poll() is None:
            controller.terminate()
            try:
                controller.wait(timeout=15.0)
            except subprocess.TimeoutExpired:
                controller.kill()
                controller.wait()
        xvfb.terminate()
        try:
            xvfb.wait(timeout=10.0)
        except subprocess.TimeoutExpired:
            xvfb.kill()
            xvfb.wait()


def _parser() -> ArgumentParser:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=811)
    parser.add_argument("--profile", default="dublin-street-close")
    parser.add_argument("--frontage-grade-deg", type=float, default=3.0)
    parser.add_argument(
        "--runtime-dir",
        type=Path,
        default=Path(
            "artifacts/milestone-8/final-runtime-keyboard-measurement/runtime"
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/milestone-8/final-runtime-keyboard-measurement"),
    )
    return parser


def _available_display() -> str:
    for display_number in range(91, 111):
        if not Path(f"/tmp/.X{display_number}-lock").exists():
            return f":{display_number}"
    raise RuntimeError("X11_MEASUREMENT_DISPLAY_UNAVAILABLE")


def _start_xvfb(display_name: str, log_path: Path) -> subprocess.Popen[bytes]:
    log_stream = log_path.open("wb")
    process = subprocess.Popen(
        (
            "Xvfb",
            display_name,
            "-screen",
            "0",
            f"{_DISPLAY_WIDTH}x{_DISPLAY_HEIGHT}x24",
            "-nolisten",
            "tcp",
        ),
        stdout=log_stream,
        stderr=subprocess.STDOUT,
    )
    deadline = time.monotonic() + 10.0
    socket_path = Path(f"/tmp/.X11-unix/X{display_name.removeprefix(':')}")
    while time.monotonic() < deadline:
        if socket_path.exists():
            return process
        if process.poll() is not None:
            raise RuntimeError(f"XVFB_START_FAILED:{process.returncode}")
        time.sleep(0.05)
    process.terminate()
    raise TimeoutError("XVFB_START_TIMEOUT")


def _start_controller(
    arguments: Namespace,
    display_name: str,
    console_path: Path,
    structured_log: Path,
) -> subprocess.Popen[bytes]:
    simulator_backend = dict(os.environ)
    simulator_backend.update(DISPLAY=display_name, PYTHONUNBUFFERED="1")
    simulator_backend.setdefault("PYOPENGL_PLATFORM", "glx")
    actuator_command = (
        sys.executable,
        "-m",
        "scripts.robot.control_final_scene",
        "--seed",
        str(arguments.seed),
        "--profile",
        str(arguments.profile),
        "--frontage-grade-deg",
        str(arguments.frontage_grade_deg),
        "--runtime-dir",
        str(arguments.runtime_dir),
        "--logs-path",
        str(structured_log),
    )
    console_stream = console_path.open("wb")
    return subprocess.Popen(
        actuator_command,
        env=simulator_backend,
        stdout=console_stream,
        stderr=subprocess.STDOUT,
    )


def _measure_input_to_actuator_command_latencies(
    keyboard: X11Keyboard, path: Path
) -> tuple[float, ...]:
    samples: list[float] = []
    for _ in range(_LATENCY_SAMPLE_COUNT):
        for pressed in (True, False):
            offset = path.stat().st_size
            started_at = time.perf_counter()
            keyboard.key("c", pressed=pressed)
            _wait_for_applied_actuator_command(path, offset=offset, timeout_s=30.0)
            samples.append(time.perf_counter() - started_at)
    return tuple(samples)


def _wait_for_applied_actuator_command(
    path: Path, *, offset: int, timeout_s: float
) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        with path.open("r", encoding="utf-8") as stream:
            stream.seek(offset)
            for line in stream:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if (
                    event.get("event") == "simulation.manual_input_applied"
                    and event.get("input_event_count", 0) > 0
                ):
                    return
        time.sleep(0.01)
    raise TimeoutError("MANUAL_INPUT_ACTUATOR_COMMAND_APPLICATION_TIMEOUT")


def _percentile(values: tuple[float, ...], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, ceil(fraction * len(ordered)) - 1)]


def _wait_for_log_event(
    process: subprocess.Popen[bytes], path: Path, event: str, timeout_s: float
) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        _require_running(process)
        if path.is_file() and event in path.read_text(encoding="utf-8"):
            return
        time.sleep(0.2)
    raise TimeoutError(f"LOG_EVENT_TIMEOUT:{event}")


def _wait_for_input(path: Path, *, key: str, pressed: bool, timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if _count_input_events(path, key=key, pressed=pressed) > 0:
            return
        time.sleep(0.05)
    raise TimeoutError(f"VIEWER_INPUT_TIMEOUT:{key}:{pressed}")


def _count_input_events(path: Path, *, key: str, pressed: bool) -> int:
    if not path.is_file():
        return 0
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            entry.get("event") == _RECEIVED_EVENT
            and entry.get("key") == key
            and entry.get("pressed") is pressed
        ):
            count += 1
    return count


def _wait_for_pose(
    process: subprocess.Popen[bytes], path: Path, timeout_s: float
) -> tuple[float, float, float]:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        _require_running(process)
        pose = _latest_pose(path)
        if pose is not None:
            return pose
        time.sleep(0.1)
    raise TimeoutError("CONTROL_POSE_TIMEOUT")


def _wait_for_displacement(
    process: subprocess.Popen[bytes],
    path: Path,
    initial: tuple[float, float, float],
    minimum_m: float,
    timeout_s: float,
) -> tuple[float, float, float]:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        _require_running(process)
        pose = _latest_pose(path)
        if (
            pose is not None
            and hypot(pose[0] - initial[0], pose[1] - initial[1]) >= minimum_m
        ):
            return pose
        time.sleep(0.1)
    raise TimeoutError(f"VISIBLE_DISPLACEMENT_TIMEOUT:{minimum_m}")


def _latest_pose(path: Path) -> tuple[float, float, float] | None:
    if not path.is_file():
        return None
    matches = tuple(_STATUS_PATTERN.finditer(path.read_text(encoding="utf-8")))
    if not matches:
        return None
    latest = matches[-1]
    x_m, y_m, yaw_deg = (float(latest.group(name)) for name in ("x", "y", "yaw"))
    return (x_m, y_m, yaw_deg)


def _require_running(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        raise RuntimeError(f"CONTROL_PROCESS_EXITED:{process.returncode}")


def _capture_display(display_name: str, output_path: Path) -> None:
    ImageGrab.grab(xdisplay=display_name).save(output_path)


def _contact_sheet(frames: tuple[tuple[str, Path], ...], output_path: Path) -> None:
    frame_width = 600
    frame_height = round(frame_width * _DISPLAY_HEIGHT / _DISPLAY_WIDTH)
    label_height = 36
    sheet = Image.new(
        "RGB", (frame_width * len(frames), frame_height + label_height), "white"
    )
    draw = ImageDraw.Draw(sheet)
    for index, (label, path) in enumerate(frames):
        frame = Image.open(path).convert("RGB")
        frame.thumbnail((frame_width, frame_height))
        left = index * frame_width
        sheet.paste(frame, (left, label_height))
        draw.text((left + 12, 10), label, fill="black")
    sheet.save(output_path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    main()
