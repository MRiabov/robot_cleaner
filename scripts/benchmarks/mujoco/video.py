"""Coarse two-view MP4 recorder for MuJoCo runs, with a physics-sanity annotation layer."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

import mujoco
import numpy as np
from PIL import Image, ImageDraw

CamFn = Callable[
    [mujoco.MjData], tuple[np.ndarray, float, float, float]
]  # lookat, dist, azim, elev


class RecordingSummary(TypedDict):
    """Physics-sanity metrics written beside one recorded clip."""

    max_base_speed_m_s: float
    base_z_range_m: list[float]


class Recorder:
    def __init__(
        self,
        m: mujoco.MjModel,
        path: Path,
        label: str,
        views: list[CamFn],
        size: tuple[int, int] = (560, 420),
        fps: int = 25,
        control_hz: int = 100,
    ) -> None:
        self.m, self.label, self.views, self.size = m, label, views, size
        self.every = control_hz // fps
        self.tick = 0
        self.renderer = mujoco.Renderer(m, size[1], size[0])
        self.cam = mujoco.MjvCamera()
        self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.opt = mujoco.MjvOption()
        self.opt.flags[mujoco.mjtVisFlag.mjVIS_CONTACTPOINT] = True
        path.parent.mkdir(parents=True, exist_ok=True)
        w = size[0] * len(views)
        self.proc = subprocess.Popen(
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
                f"{w}x{size[1]}",
                "-r",
                str(fps),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "26",
                str(path),
            ],
            stdin=subprocess.PIPE,
        )
        assert self.proc.stdin is not None  # PIPE was requested above
        self.stdin = self.proc.stdin
        self.max_speed = self.max_z = 0.0
        self.min_z = np.inf

    def __call__(self, d: mujoco.MjData) -> None:
        speed = float(np.linalg.norm(d.qvel[0:3]))
        self.max_speed = max(self.max_speed, speed)
        self.max_z, self.min_z = (
            max(self.max_z, float(d.qpos[2])),
            min(self.min_z, float(d.qpos[2])),
        )
        self.tick += 1
        if self.tick % self.every:
            return
        tiles = []
        for view in self.views:
            lookat, dist, azim, elev = view(d)
            self.cam.lookat[:] = lookat
            self.cam.distance, self.cam.azimuth, self.cam.elevation = dist, azim, elev
            self.renderer.update_scene(d, self.cam, self.opt)
            tiles.append(self.renderer.render())
        img = Image.fromarray(np.concatenate(tiles, axis=1))
        draw = ImageDraw.Draw(img)
        up = d.xmat[1].reshape(3, 3)[:, 2]  # chassis is body 1
        tilt = np.degrees(np.arccos(np.clip(up[2], -1, 1)))
        text = (
            f"{self.label}  t={d.time:5.2f}s  base=({d.qpos[0]:.2f},{d.qpos[1]:.2f},{d.qpos[2]:.3f})m  "
            f"|v|={speed:.2f}m/s  tilt={tilt:4.1f}deg  contacts={d.ncon}"
        )
        draw.rectangle([0, 0, img.width, 18], fill=(0, 0, 0))
        draw.text((6, 3), text, fill=(255, 255, 255))
        self.stdin.write(np.asarray(img).tobytes())

    def close(self) -> RecordingSummary:
        self.stdin.close()
        self.proc.wait()
        self.renderer.close()
        return {
            "max_base_speed_m_s": self.max_speed,
            "base_z_range_m": [self.min_z, self.max_z],
        }
