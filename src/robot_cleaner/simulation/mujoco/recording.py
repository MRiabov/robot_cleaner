"""Write a MuJoCo run to an MP4 with a physics-sanity inset.

Rendering is review output, never a CI gate: the recorder is a thin harness
over the backend's `render_rgb` and the machine's ffmpeg.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from robot_cleaner.simulation.models import (
    SimulationRuntimeStateSnapshot,
    yaw_from_quaternion,
)
from robot_cleaner.simulation.mujoco.backend import MuJoCoCamera

CameraFactory = Callable[[SimulationRuntimeStateSnapshot], MuJoCoCamera]


class MuJoCoRecorder:
    """Write a labelled, multi-view MP4 from one backend's frames."""

    def __init__(
        self,
        backend: Any,
        path: Path,
        label: str,
        views: tuple[CameraFactory, ...],
        *,
        size: tuple[int, int] = (640, 360),
        fps: int = 25,
        control_hz: int = 100,
    ) -> None:
        self._backend = backend
        self._path = path
        self._label = label
        self._views = views
        self._size = size
        self._every = max(1, round(control_hz / fps))
        self._tick = 0
        self._maximum_speed = 0.0
        self._minimum_z = np.inf
        self._maximum_z = -np.inf
        path.parent.mkdir(parents=True, exist_ok=True)
        width = size[0] * len(views)
        self._process = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                f"{width}x{size[1]}",
                "-r",
                str(fps),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "24",
                str(path),
            ],
            stdin=subprocess.PIPE,
        )
        if self._process.stdin is None:
            raise RuntimeError("ffmpeg stdin was not created")
        self._stdin = self._process.stdin

    def rebind(self, backend: Any) -> None:
        """Point the recorder at a rebuilt backend after a staged reset."""
        self._backend = backend

    def __call__(self, tick: int, snapshot: SimulationRuntimeStateSnapshot) -> None:
        del tick
        self.capture(snapshot)

    def capture(self, snapshot: SimulationRuntimeStateSnapshot) -> None:
        """Capture one runtime state snapshot; the recorder keeps its own counter."""
        speed = float(
            np.linalg.norm(np.asarray(snapshot.chassis_velocity[:3], dtype=float))
        )
        self._maximum_speed = max(self._maximum_speed, speed)
        self._minimum_z = min(self._minimum_z, snapshot.chassis_position_m[2])
        self._maximum_z = max(self._maximum_z, snapshot.chassis_position_m[2])
        self._tick += 1
        if self._tick % self._every:
            return
        tiles = [
            self._backend.render_rgb(
                view(snapshot), width=self._size[0], height=self._size[1]
            )
            for view in self._views
        ]
        image = Image.fromarray(np.concatenate(tiles, axis=1))
        draw = ImageDraw.Draw(image)
        text = (
            f"{self._label}  t={snapshot.simulation_time_s:5.2f}s  "
            f"base=({snapshot.chassis_position_m[0]:+.2f},"
            f"{snapshot.chassis_position_m[1]:+.2f},"
            f"{snapshot.chassis_position_m[2]:.3f})m  "
            f"|v|={speed:.2f}m/s  brush={snapshot.maximum_brush_compression_m or 0.0:.4f}m"
        )
        draw.rectangle([0, 0, image.width, 18], fill=(0, 0, 0))
        draw.text((6, 3), text, fill=(255, 255, 255))
        self._stdin.write(np.asarray(image).tobytes())

    def close(self) -> dict[str, float]:
        self._stdin.close()
        self._process.wait()
        return {
            "max_base_speed_m_s": self._maximum_speed,
            "minimum_base_z_m": float(self._minimum_z),
            "maximum_base_z_m": float(self._maximum_z),
        }


def follow_camera(
    backend: Any,
    snapshot: SimulationRuntimeStateSnapshot,
    *,
    distance_m: float = 5.0,
    azimuth_offset_deg: float = 135.0,
    elevation_deg: float = -20.0,
    height_offset_m: float = 0.6,
) -> MuJoCoCamera:
    """Track the chassis from behind its heading, not from a fixed scene angle."""
    del backend
    w, x, y, z = snapshot.chassis_quaternion_wxyz
    yaw_deg = np.degrees(yaw_from_quaternion((w, x, y, z)))
    position = snapshot.chassis_position_m
    return MuJoCoCamera(
        lookat=(position[0], position[1], position[2] + height_offset_m),
        distance_m=distance_m,
        azimuth_deg=yaw_deg + azimuth_offset_deg,
        elevation_deg=elevation_deg,
    )
