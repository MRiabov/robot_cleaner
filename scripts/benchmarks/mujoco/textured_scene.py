"""Frame cost of MuJoCo classic vs Filament on seed 801 with Poly Haven PBR textures.

Textures are CC0 Poly Haven ``<id>_{diff,nor_gl,arm}_<res>.png`` files in ``$MJBENCH_TEXTURES``
(MuJoCo loads PNG only). Optional icosphere canopies stand in for detailed vegetation meshes.

usage: textured_scene.py {classic,filament} {flat,256,1k,2k} DETAIL_SUBDIV(0=no meshes)
"""

import json
import os
import resource
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

import mujoco
import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "src")]
import residential_scene as rs  # noqa: E402

PH = Path(os.environ.get("MJBENCH_TEXTURES", "/tmp/mjbench/ph"))
OUT = Path(os.environ.get("MJBENCH_OUT", "/tmp/mjbench/render"))
W, H, N = 640, 480, 30
PANE = "house.window.front.centre-east.pane.column.1"

# scene-type keyword -> (poly haven id, metres per texture tile); first match wins, mirrors type_rgba order
MATERIALS = (
    (("PANE", "GLAZ"), None, 0),
    (("ROOF", "GABLE", "FASCIA", "SOFFIT", "RIDGE"), "roof_slates_02", 2.0),
    (("FRAME", "SILL", "MULLION"), "painted_plaster_wall", 1.0),
    (("LAWN", "GRASS", "VERGE"), "leafy_grass", 2.0),
    (("TREE", "HEDGE", "VEG", "SHRUB", "PLANT"), "leafy_grass", 1.0),
    (("CLUTTER", "BICYCLE", "BIN", "CAR", "VEHICLE"), "metal_plate_02", 1.0),
    (
        ("PATH", "DRIVE", "PAV", "STEP", "KERB", "ROAD", "FOOTPATH"),
        "concrete_pavers_02",
        1.5,
    ),
    (
        ("ELEVATION_WALL", "HOUSE", "WALL", "PIER", "LINTEL", "REVEAL"),
        "red_brick_03",
        1.5,
    ),
    (("FENCE", "GATE", "JOB-SITE-EDGE"), "wood_plank_wall", 1.5),
)
VEG = MATERIALS[4][0]


class BuildCounts(TypedDict, total=False):
    """Scene inventory produced while texturing, plus the compile cost."""

    textured_geoms: int
    detail_meshes: int
    detail_tris: int
    compile_s: float


def material_for(name: str) -> tuple[str, float] | None:
    for keys, ph, tile in MATERIALS:
        if any(k in name for k in keys):
            return (ph, tile) if ph else None
    return ("concrete_wall_003", 2.0)


def add_textures(
    spec: mujoco.MjSpec, scene: rs.ResidentialSceneSpec, res: str, detail: int
) -> BuildCounts:
    made: dict[str, str] = {}
    kinds = {
        o.semantic_id: f"{o.scene_object_type.value} {o.semantic_id.upper()}"
        for o in scene.objects
    }

    def material(ph: str, tile: float) -> str:
        key = f"{ph}@{tile}"
        if key not in made:
            roles = {}
            for role, suffix in (
                (mujoco.mjtTextureRole.mjTEXROLE_RGB, "diff"),
                (mujoco.mjtTextureRole.mjTEXROLE_NORMAL, "nor_gl"),
                (mujoco.mjtTextureRole.mjTEXROLE_ORM, "arm"),
            ):
                tex = f"{ph}_{suffix}_{res}"
                if spec.texture(tex) is None:
                    spec.add_texture(
                        name=tex,
                        type=mujoco.mjtTexture.mjTEXTURE_2D,
                        file=str(PH / f"{tex}.png"),
                        colorspace=mujoco.mjtColorSpace.mjCOLORSPACE_SRGB
                        if suffix == "diff"
                        else mujoco.mjtColorSpace.mjCOLORSPACE_LINEAR,
                    )
                roles[role] = tex
            mat = spec.add_material(
                name=key, texuniform=True, texrepeat=[1 / tile, 1 / tile]
            )
            textures = [""] * int(mujoco.mjtTextureRole.mjNTEXROLE)
            for role, tex in roles.items():
                textures[int(role)] = tex
            mat.textures = textures
            made[key] = key
        return made[key]

    counts: BuildCounts = {"textured_geoms": 0, "detail_meshes": 0, "detail_tris": 0}
    sphere = trimesh.creation.icosphere(subdivisions=detail) if detail else None
    for g in list(spec.geoms):
        type = kinds.get(g.name)
        if type is None:
            continue
        mt = material_for(type)
        if mt:
            g.material = material(*mt)
            g.rgba = [1, 1, 1, 1]
            counts["textured_geoms"] += 1
        if (
            sphere is not None
            and any(k in type for k in VEG)
            and g.type == mujoco.mjtGeom.mjGEOM_BOX
        ):
            # visual-only detailed canopy mesh replacing the box's look (collision box kept, hidden)
            mesh = f"veg{counts['detail_meshes']}"
            noisy = sphere.vertices * (
                1 + 0.15 * np.sin(7 * sphere.vertices).sum(1, keepdims=True)
            )
            spec.add_mesh(
                name=mesh,
                uservert=noisy.ravel().tolist(),
                userface=sphere.faces.ravel().tolist(),
                scale=list(g.size),
            )
            spec.worldbody.add_geom(
                type=mujoco.mjtGeom.mjGEOM_MESH,
                meshname=mesh,
                pos=g.pos,
                quat=g.quat,
                contype=0,
                conaffinity=0,
                material=g.material,
                rgba=[1, 1, 1, 1],
            )
            g.group = 3  # hide the conservative collision box
            counts["detail_meshes"] += 1
            counts["detail_tris"] += len(sphere.faces)
    return counts


def build(
    res: str, detail: int
) -> tuple[mujoco.MjModel, mujoco.MjData, np.ndarray, BuildCounts]:
    scene = rs.ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    spec = rs.robot_spec()
    rs.add_scene(spec, scene)
    counts = add_textures(spec, scene, res, detail) if res != "flat" else BuildCounts()
    spec.add_texture(
        name="sky",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.55, 0.7, 0.9],
        rgb2=[0.95, 0.95, 0.97],
        width=512,
        height=3072,
    )
    spec.worldbody.add_light(
        type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL,
        dir=[-0.4, 0.3, -1.0],
        castshadow=True,
        diffuse=[0.9, 0.9, 0.85],
    )
    spec.compiler.discardvisual = (
        False  # robot loader discards visuals, which also drops materials
    )
    t0 = time.perf_counter()
    m = spec.compile()
    counts["compile_s"] = round(time.perf_counter() - t0, 3)
    d = mujoco.MjData(m)
    pane = next(o.geometry for o in scene.objects if o.semantic_id == PANE)
    ap = next(a for a in scene.approach_poses if PANE.startswith(a.window_id))
    x, y = ap.position.x_m, ap.position.y_m
    d.qpos[:3] = [x, y, scene.terrain.height_at_m(x, y) + 0.3]
    d.qpos[3:7] = [np.cos(ap.heading_rad / 2), 0, 0, np.sin(ap.heading_rad / 2)]
    mujoco.mj_forward(m, d)
    return m, d, np.array([pane.center_x_m, pane.center_y_m, pane.center_z_m]), counts


def camera(target: np.ndarray, i: int) -> mujoco.MjvCamera:
    cam = mujoco.MjvCamera()
    cam.lookat[:] = target - [0, 0, 0.8]
    cam.distance, cam.azimuth, cam.elevation = 7.0, -140 + i, -10
    return cam


def frames(
    render_one: Callable[[int], np.ndarray],
) -> tuple[dict[str, float], np.ndarray]:
    times = []
    for i in range(N):
        t = time.perf_counter()
        img = render_one(i)
        times.append(time.perf_counter() - t)
    return {
        "frame_ms_median": round(1e3 * float(np.median(times[3:])), 2),
        "frame_ms_p90": round(1e3 * float(np.percentile(times[3:], 90)), 2),
        "first_ms": round(1e3 * times[0], 1),
    }, img


def classic(
    m: mujoco.MjModel, d: mujoco.MjData, target: np.ndarray
) -> tuple[dict[str, float], np.ndarray]:
    t0 = time.perf_counter()
    r = mujoco.Renderer(m, H, W)
    setup = time.perf_counter() - t0

    def one(i: int) -> np.ndarray:
        r.update_scene(d, camera(target, i))
        return r.render()

    res, img = frames(one)
    return {"setup_s": round(setup, 3), **res}, img


def filament(
    m: mujoco.MjModel, d: mujoco.MjData, target: np.ndarray
) -> tuple[dict[str, float], np.ndarray]:
    from mujoco import mjrf
    from mujoco.experimental.studio import window
    from mujoco.rendering.filament import model_scene, renderer

    t0 = time.perf_counter()
    win = window.Window("bench", W, H, "opengl_headless")  # noqa: F841  owns the GL context
    ctx = mjrf.Context(
        mjrf.ContextConfig(graphics_api=mjrf.GraphicsApi.GRAPHICS_API_DEFAULT)
    )
    r = renderer.Renderer(ctx)
    scn = model_scene.ModelScene(ctx, m, r.scene("scn"))
    buf = np.empty((H, W, 3), dtype=np.uint8)
    r.target("out", buf)
    setup = time.perf_counter() - t0

    def one(i: int) -> np.ndarray:
        scn.update(d)
        r.render(
            [
                renderer.View(
                    scene="scn",
                    target="out",
                    camera=mujoco.mjv_camera2GLCamera(m, d, camera(target, i)),
                )
            ]
        )
        return buf.copy()

    res, img = frames(one)
    return {"setup_s": round(setup, 3), **res}, img


if __name__ == "__main__":
    which, res, detail = sys.argv[1], sys.argv[2], int(sys.argv[3])
    m, d, target, counts = build(res, detail)
    out, img = {"classic": classic, "filament": filament}[which](m, d, target)
    tag = f"{which}_{res}_d{detail}"
    Image.fromarray(img).save(OUT / f"{tag}.png")
    print(
        json.dumps(
            {
                "run": tag,
                **out,
                **counts,
                "ntex": m.ntex,
                "nmat": m.nmat,
                "ngeom": m.ngeom,
                "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                // 1024,
            }
        )
    )
