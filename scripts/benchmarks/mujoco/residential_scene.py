"""MuJoCo CPU benchmark on a real generated residential scene (simulator-neutral spec).

Measurement for decision 03 in docs/simulation/ADR.md; see docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md. Runs in a
throwaway virtualenv with `mujoco==3.17.0` plus the scene generator's light dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import mujoco
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src"))
sys.path.insert(0, str(HERE))

import synthetic_scene as bench  # noqa: E402

from robot_cleaner.simulation.scene.features.house_structure.models import (  # noqa: E402
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (  # noqa: E402
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.models import (  # noqa: E402
    InteractionRole,
    ResidentialSceneSpec,
)

# Bitmasks: robot(1) hits static+dynamic; static(2) hits robot+dynamic; dynamic(4) hits all.
ROBOT = dict(contype=1, conaffinity=0)
STATIC = dict(contype=2, conaffinity=1 | 4)
DYNAMIC = dict(contype=4, conaffinity=1 | 2 | 4)
VISUAL = dict(contype=0, conaffinity=0, group=2)
BOX = mujoco.mjtGeom.mjGEOM_BOX


def quat_wxyz(roll: float, pitch: float, yaw: float) -> list[float]:
    x, y, z, w = Rotation.from_euler("XYZ", [roll, pitch, yaw], degrees=True).as_quat()
    return [w, x, y, z]


def type_rgba(type: str) -> list[float]:
    for keys, rgba in (
        (("PANE", "GLAZ"), [0.55, 0.8, 1.0, 0.45]),
        (("ROOF", "GABLE", "FASCIA", "SOFFIT", "RIDGE"), [0.5, 0.2, 0.15, 1]),
        (("FRAME", "SILL", "MULLION"), [0.95, 0.95, 0.92, 1]),
        (("LAWN", "GRASS", "VERGE"), [0.3, 0.6, 0.25, 1]),
        (("TREE", "HEDGE", "VEG", "SHRUB", "PLANT"), [0.1, 0.4, 0.15, 1]),
        (("CLUTTER", "BICYCLE", "BIN", "CAR", "VEHICLE"), [1.0, 0.45, 0.1, 1]),
        (
            ("PATH", "DRIVE", "PAV", "STEP", "KERB", "ROAD", "FOOTPATH"),
            [0.72, 0.72, 0.7, 1],
        ),
        (
            ("ELEVATION_WALL", "HOUSE", "WALL", "PIER", "LINTEL", "REVEAL"),
            [0.82, 0.72, 0.58, 1],
        ),
        (("FENCE", "GATE", "JOB-SITE-EDGE"), [0.45, 0.33, 0.2, 1]),
    ):
        if any(k in type for k in keys):
            return rgba
    return [0.6, 0.6, 0.6, 1]


def add_scene(spec: mujoco.MjSpec, scene: ResidentialSceneSpec) -> dict[str, int]:
    w = spec.worldbody
    t = scene.terrain
    h = (
        np.asarray(t.height_samples, dtype=float).T * t.vertical_scale_m
    )  # [y][x] rows for MuJoCo
    lo, hi = float(h.min()), float(h.max())
    span = max(hi - lo, 1e-3)
    ny, nx = h.shape
    half_x, half_y = (
        (nx - 1) * t.horizontal_scale_m / 2,
        (ny - 1) * t.horizontal_scale_m / 2,
    )
    spec.add_hfield(
        name="terrain",
        nrow=ny,
        ncol=nx,
        size=[half_x, half_y, span, 0.5],
        userdata=((h - lo) / span).ravel().tolist(),
    )
    w.add_geom(
        type=mujoco.mjtGeom.mjGEOM_HFIELD,
        hfieldname="terrain",
        rgba=[0.45, 0.4, 0.3, 1],
        pos=[t.origin_x_m + half_x, t.origin_y_m + half_y, lo],
        **STATIC,
    )
    counts = {"static": 0, "dynamic": 0, "visual": 0, "mesh": 0, "skipped_visual": 0}
    for i, o in enumerate(scene.objects):
        g = o.geometry
        role = o.interaction_role
        rgba = type_rgba(f"{o.scene_object_type.value} {o.semantic_id.upper()}")
        match g:
            case GablePrismGeometry() | HipRoofGeometry():
                tri = g.shared_geometry
                spec.add_mesh(
                    name=f"mesh{i}",
                    uservert=[c for v in tri.vertices for c in (v.x_m, v.y_m, v.z_m)],
                )
                tr = tri.transform
                kw = dict(
                    type=mujoco.mjtGeom.mjGEOM_MESH,
                    meshname=f"mesh{i}",
                    pos=[tr.translation.x_m, tr.translation.y_m, tr.translation.z_m],
                    quat=quat_wxyz(tr.roll_deg, tr.pitch_deg, tr.yaw_deg),
                )
                counts["mesh"] += 1
            case BoxGeometry():  # includes VegetationGeometry: collide with its conservative bounds
                kw = dict(
                    type=BOX,
                    pos=[g.center_x_m, g.center_y_m, g.center_z_m],
                    size=[g.size_x_m / 2, g.size_y_m / 2, g.size_z_m / 2],
                    quat=quat_wxyz(g.roll_deg, g.pitch_deg, g.yaw_deg),
                )
            case _:
                counts[
                    "skipped_visual"
                    if role == InteractionRole.KINEMATIC_VISUAL
                    else "unsupported"
                ] = counts.get("unsupported", 0) + 1
                continue
        match role:
            case InteractionRole.STATIC_COLLIDABLE:
                w.add_geom(
                    name=o.semantic_id,
                    friction=[0.8, 0.005, 0.0001],
                    rgba=rgba,
                    **STATIC,
                    **kw,
                )
                counts["static"] += 1
            case InteractionRole.DYNAMIC_RIGID:
                b = w.add_body(
                    name=o.semantic_id, pos=kw.pop("pos"), quat=kw.pop("quat")
                )
                b.add_freejoint()
                b.add_geom(mass=8.0, rgba=rgba, **DYNAMIC, **kw)
                counts["dynamic"] += 1
            case _:
                w.add_geom(
                    name=o.semantic_id,
                    rgba=rgba[:3] + [min(rgba[3], 0.6)],
                    **VISUAL,
                    **kw,
                )
                counts["visual"] += 1
    return counts


def robot_spec() -> mujoco.MjSpec:
    spec = bench.load_robot(0)
    for g in spec.geoms:
        g.contype, g.conaffinity = ROBOT["contype"], ROBOT["conaffinity"]
        g.rgba = [0.15, 0.4, 0.9, 1]
    for b in spec.bodies:
        if b.name.startswith("tuft_"):
            for g in b.geoms:
                g.rgba = [1.0, 0.85, 0.1, 1]
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1280, 720
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    return spec


def yaw_quat(yaw: float) -> np.ndarray:
    return np.array([np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])


STAGES = (
    "mast_extension",
    "mast_extension_tube_2",
    "mast_extension_tube_3",
    "mast_extension_tube_4",
)


def clean_targets(elev: float, ext_total: float) -> dict[str, float]:
    t = {
        "mast_yaw": 0.0,
        "mast_elevation": elev,
        "stabilizer_left": 0.3,
        "stabilizer_right": 0.3,
    }
    per = np.clip(ext_total / 4, 0.0, 1.25)
    return t | {s: float(per) for s in STAGES}


def settled_probe(
    spec: mujoco.MjSpec, heading: float, targets: dict[str, float]
) -> tuple[np.ndarray, np.ndarray, float]:
    """Settle the robot on a flat plane at the origin; return qpos and brush-face centre."""
    probe = spec.copy()
    probe.worldbody.add_geom(
        type=mujoco.mjtGeom.mjGEOM_PLANE, size=[5, 5, 0.1], **STATIC
    )
    m = probe.compile()
    d = mujoco.MjData(m)
    bench.set_qpos(m, d, np.zeros(2), 0.17, targets)
    d.qpos[3:7] = yaw_quat(heading)
    for _ in range(1500):
        mujoco.mj_step(m, d)
    head = m.body("cleaning_head").id
    hx = d.xmat[head].reshape(3, 3)[:, 0]
    tips = np.array(
        [
            d.geom_xpos[g]
            for g in range(m.ngeom)
            if m.body(m.geom_bodyid[g]).name.startswith("tuft_")
        ]
    )
    face = tips.mean(axis=0)
    face += hx * (
        float(((tips - face) @ hx).max()) + 0.012
    )  # foremost tuft face on the brush axis
    reach = float(np.linalg.norm(face - d.xanchor[m.joint("mast_elevation").id]))
    return d.qpos.copy(), face, reach


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--profile", default="dublin-operable-windows")
    p.add_argument("--seed", type=int, default=801)
    p.add_argument("--pane", default="house.window.front.centre-east.pane.column.1")
    p.add_argument("--elevation", type=float, default=0.35)
    p.add_argument("--press", type=float, default=0.025)
    p.add_argument("--timestep", type=float, default=0.002)
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--json", action="store_true")
    p.add_argument(
        "--video",
        default="",
        help="directory for drive.mp4 / clean.mp4 (timings then include rendering)",
    )
    a = p.parse_args()
    out: dict[str, object] = {"args": vars(a)}
    t0 = time.perf_counter()
    scene = ResidentialSceneGenerator().generate(a.seed, a.profile)
    out["generate_scene_s"] = time.perf_counter() - t0

    # Clean pose: aim the brush face at the outer pane surface of the target pane.
    if (
        a.pane == "auto"
    ):  # first target pane that has an approach pose and a collidable box
        ids = {o.semantic_id for o in scene.objects}
        a.pane = next(
            pid
            for pid in scene.job_specification.target_pane_ids
            if pid in ids
            and any(pid.startswith(ap.window_id) for ap in scene.approach_poses)
        )
        out["pane"] = a.pane
    pane = next(o.geometry for o in scene.objects if o.semantic_id == a.pane)
    approach = next(
        ap for ap in scene.approach_poses if a.pane.startswith(ap.window_id)
    )
    heading = approach.heading_rad
    n = np.array(
        [np.cos(heading), np.sin(heading), 0.0]
    )  # robot faces the front elevation along +n
    thin = min(pane.size_x_m, pane.size_y_m) / 2
    target = np.array([pane.center_x_m, pane.center_y_m, pane.center_z_m]) - n * thin

    spec = robot_spec()
    t0 = time.perf_counter()
    counts = add_scene(spec, scene)
    out["author_scene_s"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    m = spec.compile()
    out["compile_s"] = time.perf_counter() - t0
    m.opt.timestep = a.timestep
    out["scene_counts"] = counts
    out["mechanism"] = {
        "nq": m.nq,
        "nv": m.nv,
        "nbody": m.nbody,
        "ngeom": m.ngeom,
        "nmesh": m.nmesh,
        "hfield": [int(m.hfield_nrow[0]), int(m.hfield_ncol[0])],
    }

    # Support height = highest collidable geometry (terrain, lawn slabs, paths) under the footprint.
    rd = mujoco.MjData(m)
    rd.qpos[2] = -50.0  # park the robot underground so rays only see the scene
    mujoco.mj_forward(m, rd)
    groups = np.array([1, 1, 0, 1, 1, 1], dtype=np.uint8)  # skip visual-only group 2
    gid = np.zeros(1, dtype=np.int32)

    def ground(xy: np.ndarray, yaw: float) -> float:
        c, s_ = np.cos(yaw), np.sin(yaw)
        best = -np.inf
        for dx, dy in ((0.3, 0.25), (0.3, -0.25), (-0.3, 0.25), (-0.3, -0.25), (0, 0)):
            px, py = xy[0] + c * dx - s_ * dy, xy[1] + s_ * dx + c * dy
            top = (
                scene.terrain.height_at_m(px, py) + 1.0
            )  # below canopies, above lawn/path slabs
            dist = mujoco.mj_ray(
                m,
                rd,
                np.array([px, py, top]),
                np.array([0, 0, -1.0]),
                groups,
                1,
                -1,
                gid,
            )
            if dist >= 0:
                best = max(best, top - dist)
        return float(best)

    rspec = robot_spec()
    t0 = time.perf_counter()
    ext, base_xy = 2.0, target[:2] - n[:2] * 1.2
    for _ in range(
        5
    ):  # extension sets brush height; base slides so the brush face meets the pane
        q, face, reach = settled_probe(rspec, heading, clean_targets(a.elevation, ext))
        g = ground(base_xy, heading)
        err = target[2] - (face[2] + g)
        base_xy = (
            target[:2] - face[:2] - n[:2] * 0.005
        )  # 5 mm clearance; pressing is commanded
        ext += err / np.cos(a.elevation)
        if abs(err) < 0.003:
            break
    out["probe_s"] = time.perf_counter() - t0
    out["extension_total_m"] = ext
    out["brush_height_error_m"] = err
    q[0:2] = base_xy
    q[2] += (
        ground(base_xy, heading) + 0.05
    )  # drop in from 5 cm rather than spawn interpenetrating
    press_rad = a.press / reach

    # Robot qpos occupies the first 7 + joints; dynamic clutter free joints follow it.
    nq_robot = len(q)
    full_clean = m.qpos0.copy()
    full_clean[:nq_robot] = q
    spawn = scene.access_plan.spawn_candidates[0].initial_pose
    sx, sy = spawn.position_job_site_m.x_m, spawn.position_job_site_m.y_m
    qx, qy, qz, qw = spawn.quaternion_xyzw
    drive_targets = {k: 0.0 for k in clean_targets(0, 0)}
    dm = mujoco.MjData(m)
    bench.set_qpos(m, dm, np.array([sx, sy]), 0.0, drive_targets)
    full_drive = m.qpos0.copy()
    full_drive[:nq_robot] = dm.qpos[:nq_robot]
    full_drive[0:3] = [
        sx,
        sy,
        ground(np.array([sx, sy]), 2 * np.arctan2(qz, qw)) + 0.162,
    ]
    full_drive[3:7] = [qw, qx, qy, qz]
    out["drive_start"] = [sx, sy, float(full_drive[2])]
    out["clean_base"] = [float(v) for v in q[0:3]]

    rec_drive = rec_clean = None
    if a.video:
        from video import Recorder

        head = m.body("cleaning_head").id
        hdeg = np.degrees(heading)
        rec_drive = Recorder(
            m,
            Path(a.video) / "drive.mp4",
            f"{a.profile} DRIVE",
            [
                lambda d: (
                    d.qpos[0:3] + [0, 0, 0.6],
                    5.0,
                    np.degrees(2 * np.arctan2(d.qpos[6], d.qpos[3])) + 30,
                    -35,
                ),
                lambda d: (d.qpos[0:3], 11.0, -60.0, -65),
            ],
        )
        rec_clean = Recorder(
            m,
            Path(a.video) / "clean.mp4",
            f"{a.profile} CLEAN",
            [
                lambda d: ((d.qpos[0:3] + d.xpos[head]) / 2, 7.0, hdeg + 40, -12),
                lambda d: (d.xpos[head], 1.3, hdeg + 55, -8),
            ],
        )
    out["drive"] = bench.run(
        m,
        np.zeros(2),
        0.0,
        drive_targets,
        5.0,
        None,
        a.seconds,
        1.0,
        start_qpos=full_drive,
        on_tick=rec_drive,
    )
    out["clean"] = bench.run(
        m,
        np.zeros(2),
        0.0,
        clean_targets(a.elevation, ext),
        0.0,
        None,
        a.seconds,
        2.0,
        start_qpos=full_clean,
        press_rad=press_rad,
        on_tick=rec_clean,
    )
    if a.video:
        assert rec_drive is not None and rec_clean is not None  # built above
        out["drive_video"], out["clean_video"] = rec_drive.close(), rec_clean.close()
    # Who does the brush touch? Re-run 3 s and tally partner geoms of tuft contacts.
    d = mujoco.MjData(m)
    bench.set_qpos(m, d, np.zeros(2), 0.0, clean_targets(a.elevation, ext))
    d.qpos[:] = full_clean
    el = m.actuator("mast_elevation").id
    e0 = d.ctrl[el]
    for i in range(1500):
        d.ctrl[el] = e0 + press_rad * min(1.0, i / 500)
        mujoco.mj_step(m, d)
    partners: dict[str, int] = {}
    for c in d.contact[: d.ncon]:
        names = [
            m.geom(int(g)).name or m.body(m.geom_bodyid[int(g)]).name
            for g in (c.geom1, c.geom2)
        ]
        partners[" <-> ".join(sorted(names))] = (
            partners.get(" <-> ".join(sorted(names)), 0) + 1
        )
    out["clean_contact_pairs"] = dict(
        sorted(partners.items(), key=lambda kv: -kv[1])[:12]
    )
    print(json.dumps(out, indent=None if a.json else 2, default=float))


if __name__ == "__main__":
    main()
