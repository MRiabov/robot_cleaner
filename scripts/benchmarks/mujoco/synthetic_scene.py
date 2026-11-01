"""MuJoCo CPU cost benchmark: P0 robot in a synthetic residential-like scene.

Measurement for decision 03 in docs/simulation/ADR.md; see docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md. Runs in a
throwaway virtualenv with `mujoco==3.17.0` (not yet a locked project dependency).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

import mujoco
import numpy as np

REPOSITORY = Path(__file__).resolve().parents[3]
URDF = REPOSITORY / "src/robot_cleaner/simulation/hardware_definition/p0_robot.urdf"
ROBOT_CONTYPE, ROBOT_CONAFF = 1, 0  # robot collides with the scene only, never itself
SCENE_CONTYPE, SCENE_CONAFF = 0, 1
EI = 125e9 * np.pi / 64 * (0.050**4 - 0.048**4)  # outer-tube bending stiffness, N m^2
HF_HALF, HF_N, HF_TOP = 20.0, 256, 0.30
CLEAN_XY = np.array([0.0, 0.0])
DRIVE_XY = np.array([-14.0, 0.0])


class RunResult(TypedDict):
    """One measured phase: wall-clock cost, contact statistics, and a pose digest."""

    sim_s: float
    wall_s: float
    rtf: float
    steps_per_s: float
    mean_contacts: float
    max_contacts: int
    mean_solver_iters: float
    brush_mean_compression_mm: float
    brush_contacts_mean: float
    base_drift_mm: float
    base_travel_m: float
    finite: bool
    qpos_sha: str


def terrain(rng: np.random.Generator) -> np.ndarray:
    """Smooth hills, flattened to height 0 near the house so the clean pose is level."""
    xs = np.linspace(-HF_HALF, HF_HALF, HF_N)
    gx, gy = np.meshgrid(xs, xs)  # row = y, col = x (MuJoCo hfield convention)
    h = np.zeros_like(gx)
    for _ in range(12):
        kx, ky = rng.uniform(0.1, 0.6, 2)
        h += (
            rng.uniform(0.2, 1.0)
            * np.sin(kx * gx + rng.uniform(0, 6))
            * np.cos(ky * gy + rng.uniform(0, 6))
        )
    h = (h - h.min()) / (h.max() - h.min())
    flat = np.clip(
        (-3.0 - gx) / 3.0, 0.0, 1.0
    )  # 0 for x > -3 m, ramps to 1 by x = -6 m
    return h * flat


def height_at(h: np.ndarray, x: float, y: float) -> float:
    c = (x + HF_HALF) / (2 * HF_HALF) * (HF_N - 1)
    r = (y + HF_HALF) / (2 * HF_HALF) * (HF_N - 1)
    return float(h[round(r), round(c)] * HF_TOP)


def load_robot(mast_segments: int) -> mujoco.MjSpec:
    text = URDF.read_text()
    text = text.replace(
        '<robot name="robot_cleaner_p0">',
        '<robot name="robot_cleaner_p0"><mujoco><compiler fusestatic="false" discardvisual="true" '
        'balanceinertia="true"/></mujoco>',
    )
    spec = mujoco.MjSpec.from_string(text)
    chassis = spec.body("chassis")
    chassis.add_freejoint(name="base")
    for g in spec.geoms:
        g.contype, g.conaffinity = ROBOT_CONTYPE, ROBOT_CONAFF
        g.friction = [1.0, 0.01, 0.001]
    if mast_segments:
        replace_mast_with_reduced_beam(spec, mast_segments)
    else:
        # URDF mast: 5 elastic tubes (y,x pairs); stiffness EI/h with h ~ tube length.
        for j in spec.joints:
            if j.name.startswith("mast_elastic"):
                set_spring(j, EI / 1.25, 0.7)
    add_brush(spec)
    add_actuators(spec, mast_segments)
    return spec


def set_spring(j: mujoco.MjsJoint, k: float, zeta: float, inertia: float = 6.0) -> None:
    j.stiffness = [k, 0.0, 0.0]
    j.damping = [2 * zeta * np.sqrt(k * inertia), 0.0, 0.0]
    j.armature = 1e-3


def replace_mast_with_reduced_beam(spec: mujoco.MjSpec, n: int) -> None:
    """Decision 03 shape (docs/simulation/hardware-definition/ADR.md): n x 0.25 m collision cylinders, each with two passive hinges."""
    head_parent = spec.body("mast_elastic_y_0")
    spec.delete(
        spec.body("mast_elastic_x_0")
    )  # drops boom, stages, head, brush visuals
    seg_h, parent = 0.25, head_parent
    radii = np.linspace(0.025, 0.013, n)
    for i in range(n):
        b = parent.add_body(name=f"beam_{i}", pos=[0, 0, 0 if i == 0 else seg_h])
        b.mass, b.inertia = 1.5 / n, [1e-3, 1e-3, 1e-4]
        b.ipos = [0, 0, seg_h / 2]
        for ax, nm in (([0, 1, 0], "y"), ([1, 0, 0], "x")):
            j = b.add_joint(
                name=f"beam_{nm}_{i}", type=mujoco.mjtJoint.mjJNT_HINGE, axis=ax
            )
            j.range, j.limited = [-0.2, 0.2], 1
            downstream = (n - i) * seg_h
            set_spring(
                j,
                EI / seg_h,
                0.7,
                inertia=(1.5 * (n - i) / n + 0.5) * downstream**2 / 3,
            )
        b.add_geom(
            type=mujoco.mjtGeom.mjGEOM_CAPSULE,
            fromto=[0, 0, 0.01, 0, 0, seg_h - 0.01],
            size=[radii[i], 0, 0],
            contype=ROBOT_CONTYPE,
            conaffinity=ROBOT_CONAFF,
        )
        parent = b
    head = parent.add_body(name="cleaning_head", pos=[0, 0, seg_h])
    head.mass, head.inertia = 0.5, [0.001, 0.006, 0.006]
    head.add_geom(
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=[0.055, 0.21, 0.07],
        contype=ROBOT_CONTYPE,
        conaffinity=ROBOT_CONAFF,
    )


def add_brush(spec: mujoco.MjSpec) -> None:
    """24 spring tufts: 3 rows x 8 cols along the head +x (pane-normal) axis."""
    head = spec.body("cleaning_head")
    k, m = 100.0, 0.005
    for r, z in enumerate((-0.04, 0.0, 0.04)):
        for c, y in enumerate(np.linspace(-0.175, 0.175, 8)):
            b = head.add_body(name=f"tuft_{r}_{c}", pos=[0.10, y, z])
            b.mass, b.inertia = m, [1e-7, 1e-7, 1e-7]
            j = b.add_joint(
                name=f"tuft_{r}_{c}", type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[1, 0, 0]
            )
            j.range, j.limited = [-0.03, 0.0], 1
            j.stiffness, j.damping, j.armature = (
                [k, 0.0, 0.0],
                [2 * 0.5 * np.sqrt(k * m), 0.0, 0.0],
                1e-4,
            )
            b.add_geom(
                type=mujoco.mjtGeom.mjGEOM_SPHERE,
                size=[0.012, 0, 0],
                pos=[0.058, 0, 0],
                contype=ROBOT_CONTYPE,
                conaffinity=ROBOT_CONAFF,
                friction=[0.4, 0.01, 0.001],
                solref=[-5000.0, -5.0],
            )  # explicit 5 kN/m contact; mass-scaled default is ~12 N/m here


def add_actuators(spec: mujoco.MjSpec, mast_segments: int) -> None:
    def pos(name: str, kp: float, frc: float) -> None:
        a = spec.add_actuator(name=name, target=name, trntype=mujoco.mjtTrn.mjTRN_JOINT)
        a.set_to_position(kp=kp, kv=0.1 * kp)
        a.forcelimited, a.forcerange = 1, [-frc, frc]

    for w in ("front_left", "front_right", "rear_left", "rear_right"):
        a = spec.add_actuator(
            name=f"wheel_{w}", target=f"wheel_{w}", trntype=mujoco.mjtTrn.mjTRN_JOINT
        )
        a.set_to_velocity(kv=20.0)
        a.forcelimited, a.forcerange = 1, [-35, 35]
    pos("mast_yaw", 2000, 100)
    pos("mast_elevation", 4000, 400)
    pos("stabilizer_left", 20000, 300)
    pos("stabilizer_right", 20000, 300)
    if not mast_segments:
        for s, f in (
            ("mast_extension", 200),
            ("mast_extension_tube_2", 160),
            ("mast_extension_tube_3", 120),
            ("mast_extension_tube_4", 80),
        ):
            pos(s, 20000, f)


def add_scene(
    spec: mujoco.MjSpec,
    rng: np.random.Generator,
    n_prims: int,
    n_meshes: int,
    mesh_verts: int,
    h: np.ndarray,
    glass: np.ndarray,
    glass_quat: np.ndarray,
) -> None:
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    w = spec.worldbody
    kw = dict(contype=SCENE_CONTYPE, conaffinity=SCENE_CONAFF)
    spec.add_hfield(
        name="terrain",
        nrow=HF_N,
        ncol=HF_N,
        size=[HF_HALF, HF_HALF, HF_TOP, 0.5],
        userdata=h.ravel().tolist(),
    )
    w.add_geom(type=mujoco.mjtGeom.mjGEOM_HFIELD, hfieldname="terrain", **kw)
    # Window patch in the brush frame: local x = pane normal, y = width, z = along the mast.
    # A wristless mast presses the brush on a pane parallel to the mast, so the patch leans
    # with the elevation angle; the vertical house body stands clear behind it.
    box = mujoco.mjtGeom.mjGEOM_BOX
    f = w.add_body(name="elevation", pos=glass.tolist(), quat=glass_quat.tolist())
    hw, hh = 0.6, 0.5
    f.add_geom(
        type=box,
        pos=[0.01, 0, 0],
        size=[0.01, hw, hh],
        friction=[0.3, 0.005, 0.0001],
        **kw,
    )
    for sgn in (-1, 1):
        f.add_geom(
            type=box, pos=[-0.04, sgn * (hw - 0.03), 0], size=[0.05, 0.03, hh], **kw
        )
        f.add_geom(
            type=box, pos=[-0.04, 0, sgn * (hh - 0.03)], size=[0.05, hw, 0.03], **kw
        )
        f.add_geom(
            type=box, pos=[0.1, sgn * (hw + 0.7), 0], size=[0.1, 0.7, hh + 0.4], **kw
        )
        f.add_geom(type=box, pos=[0.1, 0, sgn * (hh + 0.2)], size=[0.1, hw, 0.2], **kw)
    hx = float(glass[0]) + 0.8
    w.add_geom(type=box, pos=[hx + 5, 0, 4], size=[5, 5, 4], **kw)  # house body

    # Scattered static clutter on the hilly drive region.
    def spot() -> tuple[float, float]:
        while True:
            x, y = rng.uniform(-19, -4), rng.uniform(-8, 8)
            if abs(y) > 1.2 or abs(x - DRIVE_XY[0]) > 1.5:  # keep a lane mostly open
                return x, y

    for _ in range(n_prims):
        x, y = spot()
        s = rng.uniform(0.1, 0.5, 3)
        typ = [box, mujoco.mjtGeom.mjGEOM_CAPSULE, mujoco.mjtGeom.mjGEOM_CYLINDER][
            rng.integers(3)
        ]
        w.add_geom(
            type=typ, pos=[x, y, height_at(h, x, y) + s[2] * 0.8], size=s.tolist(), **kw
        )
    for i in range(n_meshes):
        x, y = spot()
        pts = rng.normal(size=(mesh_verts, 3)) * rng.uniform(0.1, 0.4, 3)
        spec.add_mesh(name=f"m{i}", uservert=pts.ravel().tolist())
        w.add_geom(
            type=mujoco.mjtGeom.mjGEOM_MESH,
            meshname=f"m{i}",
            pos=[x, y, height_at(h, x, y) + 0.2],
            **kw,
        )
    # A few rocks straddling the drive lane so the drive phase actually hits clutter.
    for d in (3.0, 5.5, 8.0):
        x = DRIVE_XY[0] + d
        w.add_geom(
            type=mujoco.mjtGeom.mjGEOM_SPHERE,
            pos=[x, rng.uniform(-0.2, 0.2), height_at(h, x, 0)],
            size=[0.06, 0, 0],
            **kw,
        )


def clean_pose_targets(m: mujoco.MjModel, mast_segments: int) -> dict[str, float]:
    t = {
        "mast_yaw": 0.0,
        "mast_elevation": 0.2,
        "stabilizer_left": 0.3,
        "stabilizer_right": 0.3,
    }
    if not mast_segments:
        t |= {
            "mast_extension": 0.6,
            "mast_extension_tube_2": 0.6,
            "mast_extension_tube_3": 0.6,
            "mast_extension_tube_4": 0.3,
        }
    return t


def set_qpos(
    m: mujoco.MjModel,
    d: mujoco.MjData,
    xy: np.ndarray,
    z: float,
    targets: dict[str, float],
) -> None:
    mujoco.mj_resetData(m, d)
    d.qpos[0:3] = [xy[0], xy[1], z]
    for name, v in targets.items():
        d.qpos[m.joint(name).qposadr[0]] = v
        d.ctrl[m.actuator(name).id] = v


def build(
    args: argparse.Namespace,
) -> tuple[mujoco.MjModel, dict[str, float], np.ndarray]:
    """Compile the scene and return it with the measured costs and settled pose."""
    rng = np.random.default_rng(args.seed)
    timings: dict[str, float] = {}
    t0 = time.perf_counter()
    spec = load_robot(args.mast_segments)
    timings["parse_robot_s"] = time.perf_counter() - t0
    # Probe compile (robot only) to locate the brush tips and ground offset at the clean pose.
    probe = spec.copy()
    probe.option.timestep = 0.002
    probe.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    probe.worldbody.add_geom(
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[5, 5, 0.1],
        contype=SCENE_CONTYPE,
        conaffinity=SCENE_CONAFF,
    )
    pm = probe.compile()
    pd = mujoco.MjData(pm)
    set_qpos(pm, pd, CLEAN_XY, 0.0, clean_pose_targets(pm, args.mast_segments))
    mujoco.mj_forward(pm, pd)
    wheel_bottom = (
        min(pd.xpos[pm.body(f"wheel_{w}").id][2] for w in ("front_left", "rear_left"))
        - 0.1
    )
    set_qpos(
        pm,
        pd,
        CLEAN_XY,
        -wheel_bottom + 0.002,
        clean_pose_targets(pm, args.mast_segments),
    )
    for _ in range(
        1000
    ):  # settle 2 s on flat ground, then locate the pane from the real pose
        mujoco.mj_step(pm, pd)
    head = pm.body("cleaning_head").id
    hpos, hx = pd.xpos[head].copy(), pd.xmat[head].reshape(3, 3)[:, 0]
    tips = np.array(
        [
            pd.geom_xpos[g]
            for g in range(pm.ngeom)
            if pm.body(pm.geom_bodyid[g]).name.startswith("tuft_")
        ]
    )
    reach = (
        float(((tips - hpos) @ hx).max()) + 0.012 + 0.005
    )  # 5 mm clearance; pressing is commanded
    pivot = pd.xanchor[pm.joint("mast_elevation").id]
    timings["press_rad"] = args.compression / float(np.linalg.norm(hpos - pivot))
    settled_qpos = pd.qpos.copy()
    glass = hpos + hx * reach
    glass_quat = pd.xquat[head].copy()
    ground_z = float(pd.qpos[2])
    timings["glass_height_m"] = float(glass[2])
    t0 = time.perf_counter()
    h = terrain(rng)
    add_scene(spec, rng, args.prims, args.meshes, args.mesh_verts, h, glass, glass_quat)
    timings["author_scene_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    m = spec.compile()
    timings["compile_s"] = time.perf_counter() - t0
    timings["ground_z"] = ground_z
    timings["drive_ground_z"] = height_at(h, *DRIVE_XY) + ground_z
    return m, timings, settled_qpos


def run(
    m: mujoco.MjModel,
    xy: np.ndarray,
    z: float,
    targets: dict[str, float],
    wheel: float,
    stroke: str | None,
    seconds: float,
    settle: float,
    control_hz: float = 100.0,
    start_qpos: np.ndarray | None = None,
    press_rad: float = 0.0,
    on_tick: Callable[[mujoco.MjData], None] | None = None,
) -> RunResult:
    d = mujoco.MjData(m)
    set_qpos(m, d, xy, z, targets)
    if start_qpos is not None:
        d.qpos[:] = start_qpos
    tuft_adr = np.array(
        [
            m.joint(j).qposadr[0]
            for j in range(m.njnt)
            if m.joint(j).name.startswith("tuft_")
        ]
    )
    wheels = [
        m.actuator(f"wheel_{w}").id
        for w in ("front_left", "front_right", "rear_left", "rear_right")
    ]
    tuft_geoms = {
        g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name.startswith("tuft_")
    }
    sub = max(1, round(1 / (control_hz * m.opt.timestep)))
    n_settle = int(settle / m.opt.timestep)
    elev = m.actuator("mast_elevation").id
    e0 = d.ctrl[elev]
    for i in range(
        n_settle
    ):  # press the brush in over the first half of the settle window
        d.ctrl[elev] = e0 + press_rad * min(1.0, 2 * i / n_settle)
        mujoco.mj_step(m, d)
        if on_tick is not None and (i + 1) % sub == 0:
            on_tick(d)
    base0 = d.qpos[0:3].copy()
    stroke_id = m.actuator(stroke).id if stroke else -1
    s0 = d.ctrl[stroke_id] if stroke else 0.0
    ncon: list[int] = []
    iters: list[int] = []
    comp: list[float] = []
    brush_con: list[int] = []
    ticks = int(seconds * control_hz)
    t0 = time.perf_counter()
    for k in range(ticks):
        # 100 Hz control tick: one vectorised read + ctrl write, as the runtime hot loop would.
        q = d.qpos[tuft_adr]
        comp.append(-q.mean())
        d.ctrl[wheels] = wheel
        if stroke:
            d.ctrl[stroke_id] = s0 + 0.25 * np.sin(2 * np.pi * 0.2 * k / control_hz)
        for _ in range(sub):
            mujoco.mj_step(m, d)
        if on_tick is not None:
            on_tick(d)
        ncon.append(d.ncon)
        iters.append(d.solver_niter[0])
        if k % 10 == 0:
            c = d.contact[: d.ncon]
            brush_con.append(
                int(
                    np.isin(c.geom1, list(tuft_geoms)).sum()
                    + np.isin(c.geom2, list(tuft_geoms)).sum()
                )
            )
    wall = time.perf_counter() - t0
    return {
        "sim_s": seconds,
        "wall_s": wall,
        "rtf": seconds / wall,
        "steps_per_s": ticks * sub / wall,
        "mean_contacts": float(np.mean(ncon)),
        "max_contacts": int(np.max(ncon)),
        "mean_solver_iters": float(np.mean(iters)),
        "brush_mean_compression_mm": 1000 * float(np.mean(comp[len(comp) // 2 :]))
        if len(tuft_adr)
        else 0.0,
        "brush_contacts_mean": float(np.mean(brush_con)),
        "base_drift_mm": 1000 * float(np.linalg.norm(d.qpos[0:2] - base0[0:2])),
        "base_travel_m": float(np.linalg.norm(d.qpos[0:2] - base0[0:2])),
        "finite": bool(np.isfinite(d.qpos).all()),
        "qpos_sha": hashlib.sha256(d.qpos.tobytes()).hexdigest()[:12],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=7)
    p.add_argument(
        "--mast-segments", type=int, default=0, help="0 = URDF mast; N = reduced beam"
    )
    p.add_argument("--prims", type=int, default=60)
    p.add_argument("--meshes", type=int, default=30)
    p.add_argument("--mesh-verts", type=int, default=200)
    p.add_argument("--timestep", type=float, default=0.002)
    p.add_argument(
        "--compression",
        type=float,
        default=0.025,
        help="commanded press depth at the head, m",
    )
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--phases", default="drive,clean")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    m, timings, settled_qpos = build(a)
    m.opt.timestep = a.timestep
    out: dict[str, object] = {
        "args": vars(a),
        "build": timings,
        "mechanism": {
            "nq": m.nq,
            "nv": m.nv,
            "nbody": m.nbody,
            "ngeom": m.ngeom,
            "nmesh": m.nmesh,
            "nu": m.nu,
        },
    }
    targets = clean_pose_targets(m, a.mast_segments)
    if "drive" in a.phases:
        stowed = {k: 0.0 for k in targets}
        out["drive"] = run(
            m,
            DRIVE_XY,
            timings["drive_ground_z"] + 0.02,
            stowed,
            5.0,
            None,
            a.seconds,
            1.0,
        )
    if "clean" in a.phases:
        stroke = None if a.mast_segments else "mast_extension_tube_4"
        out["clean"] = run(
            m,
            CLEAN_XY,
            timings["ground_z"],
            targets,
            0.0,
            stroke,
            a.seconds,
            2.0,
            start_qpos=settled_qpos,
            press_rad=timings["press_rad"],
        )
    print(json.dumps(out, indent=None if a.json else 2, default=float))


if __name__ == "__main__":
    main()
