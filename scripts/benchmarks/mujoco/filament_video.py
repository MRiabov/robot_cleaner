"""Sustained Filament render of a 5 s drive on textured seed 801, headless (Vulkan, no window).

Runs with no window or display: Filament's default graphics API resolves to Vulkan. Importing
``mujoco.experimental.studio.window`` is still required to register Filament's material shaders.

usage: filament_video.py {flat,256,1k,2k} DETAIL WIDTH HEIGHT SECONDS
"""

import json
import resource
import subprocess
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textured_scene as rt  # noqa: E402

FPS, CONTROL_HZ = 25, 100
res, detail, W, H, SECONDS = (
    sys.argv[1],
    int(sys.argv[2]),
    int(sys.argv[3]),
    int(sys.argv[4]),
    float(sys.argv[5]),
)
OUT = Path.home() / "Videos/mjbench"

t_build = time.perf_counter()
m, d, target, counts = rt.build(res, detail)
build_s = time.perf_counter() - t_build

# Drop the robot onto the highest collidable geometry under the approach pose (skip visual group 2).
x, y = d.qpos[0], d.qpos[1]
park = d.qpos[:7].copy()
d.qpos[2] = -50
mujoco.mj_forward(m, d)
gid = np.zeros(1, np.int32)
top = target[2] + 3.0  # well above lawn slabs, below nothing tall at the approach pose
dist = mujoco.mj_ray(
    m,
    d,
    np.array([x, y, top]),
    np.array([0, 0, -1.0]),
    np.array([1, 1, 0, 1, 1, 1], np.uint8),
    1,
    -1,
    gid,
)
d.qpos[:7] = park
d.qpos[2] = top - dist + 0.2
mujoco.mj_forward(m, d)

from mujoco import mjrf  # noqa: E402

# Registers Filament's material shaders; needed even without a window.
from mujoco.experimental.studio import window  # noqa: E402,F401
from mujoco.rendering.filament import model_scene, renderer  # noqa: E402

t0 = time.perf_counter()
ctx = mjrf.Context(
    mjrf.ContextConfig(graphics_api=mjrf.GraphicsApi.GRAPHICS_API_DEFAULT)
)  # no window: Vulkan
r = renderer.Renderer(ctx)
scn = model_scene.ModelScene(ctx, m, r.scene("scn"))
buf = np.empty((H, W, 3), dtype=np.uint8)
r.target("out", buf)
renderer_setup_s = time.perf_counter() - t0

wheels = [
    m.actuator(f"wheel_{w}").id
    for w in ("front_left", "front_right", "rear_left", "rear_right")
]
sub = round(1 / (CONTROL_HZ * m.opt.timestep))
ticks_per_frame = CONTROL_HZ // FPS
heading = np.degrees(2 * np.arctan2(d.qpos[6], d.qpos[3]))
cam = mujoco.MjvCamera()
frames: list[np.ndarray] = []
render_ms: list[float] = []
physics_s = 0.0
t_loop = time.perf_counter()
for k in range(int(SECONDS * CONTROL_HZ)):
    t = time.perf_counter()
    d.ctrl[wheels] = (
        -3.0 if k > 50 else 0.0
    )  # settle 0.5 s, then reverse away from the front elevation
    for _ in range(sub):
        mujoco.mj_step(m, d)
    physics_s += time.perf_counter() - t
    if k % ticks_per_frame == 0:
        t = time.perf_counter()
        cam.lookat[:] = d.qpos[0:3] + [0, 0, 0.5]
        cam.distance, cam.azimuth, cam.elevation = (
            4.5,
            heading + 30 - 0.4 * k / ticks_per_frame,
            -14,
        )
        scn.update(d)
        r.render(
            [
                renderer.View(
                    scene="scn",
                    target="out",
                    camera=mujoco.mjv_camera2GLCamera(m, d, cam),
                )
            ]
        )
        frames.append(buf.copy())
        render_ms.append(1e3 * (time.perf_counter() - t))
loop_s = time.perf_counter() - t_loop

t = time.perf_counter()
path = OUT / f"filament_drive_{res}_d{detail}_{W}x{H}.mp4"
enc = subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        str(path),
    ],
    input=np.stack(frames).tobytes(),
    check=False,
)
encode_s = time.perf_counter() - t
rm = np.array(render_ms)
q = len(rm) // 4
print(
    json.dumps(
        {
            "video": str(path),
            "encode_ok": enc.returncode == 0,
            "frames": len(frames),
            "sim_s": SECONDS,
            "build_s": round(build_s, 2),
            "renderer_setup_s": round(renderer_setup_s, 2),
            "physics_s": round(physics_s, 2),
            "render_s": round(rm.sum() / 1e3, 2),
            "loop_wall_s": round(loop_s, 2),
            "encode_s": round(encode_s, 2),
            "total_wall_s": round(build_s + renderer_setup_s + loop_s + encode_s, 2),
            "render_ms_median": round(float(np.median(rm[3:])), 1),
            "render_ms_first_quarter_vs_last_quarter": [
                round(float(np.median(rm[3:q])), 1),
                round(float(np.median(rm[-q:])), 1),
            ],
            "base_moved_m": round(float(np.linalg.norm(d.qpos[0:2] - park[0:2])), 2),
            "finite": bool(np.isfinite(d.qpos).all()),
            "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
            **counts,
        }
    )
)
