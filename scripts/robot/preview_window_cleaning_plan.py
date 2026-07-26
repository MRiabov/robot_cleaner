"""Deterministic 3D preview of the M5 cleaning plan (no physics, no Genesis).

Drives the REAL planner and the REAL window provider, so the brush box follows
exactly the poses the workflow would command. Renders an mp4 in seconds.

Usage:
    PYTHONPATH=src python preview_m5_plan.py [--seed 701] [--fps 30] [--out path.mp4]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.animation as animation  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

import robot_cleaner.orchestration.qualification.residential_cleaning as rc  # noqa: E402
from robot_cleaner.contracts.jobs.cleaning import (  # noqa: E402
    CleaningStrokeSurface,
)
from robot_cleaner.orchestration.jobs.window_cleaning_support import (  # noqa: E402
    stroke_waypoints,
)
from robot_cleaner.policy.cleaning.window_coverage import (  # noqa: E402
    TopFirstWindowPlanner,
)
from robot_cleaner.simulation.robot.brush import BrushParameters  # noqa: E402

STROKE_WAYPOINT_SPACING_M = 0.25
REACHABLE_LOWER_Y_M = 0.286
PANE_ID = "house.window.front.left.pane"
PROFILE_ID = "dublin-zero-setback-bay"
ALL_FRAME_SURFACES = frozenset(
    (
        CleaningStrokeSurface.FRAME_STILE,
        CleaningStrokeSurface.FRAME_MULLION,
        CleaningStrokeSurface.REVEAL,
        CleaningStrokeSurface.LINTEL,
    )
)
# Real member thickness along the facade normal, measured from the exact M8
# source geometry. Drawing members as solid boxes of the right depth is what
# makes occlusion readable: a flat plane cannot show the brush stopping on a
# proud face versus passing through it.
MEMBER_DEPTH_M = {
    "FRAME_TOP": 0.080,
    "FRAME_STILE": 0.080,
    "FRAME_MULLION": 0.080,
    "REVEAL": 0.060,
    "LINTEL": 0.340,
}
# Drawn depth cap. The lintel is genuinely 340 mm deep, which at these view
# angles swamps the window and hides the members behind it. Its *proud face* --
# the surface the brush has to reach -- is positioned from real geometry either
# way, so truncating the body it extends back into costs no fidelity where it
# matters.
MAXIMUM_DRAWN_DEPTH_M = 0.10
# Exact-M8 top rail height: it spans glass top (z 2.596) to lintel bottom
# (z 2.706). Short, because it is let in between full-height stiles.
TOP_RAIL_HEIGHT_M = 0.110
SURFACE_COLOURS = {
    "FRAME_TOP": "#8e44ad",
    "FRAME_STILE": "#2980b9",
    "FRAME_MULLION": "#16a085",
    "REVEAL": "#d35400",
    "LINTEL": "#c0392b",
    "GLASS": "#27ae60",
}


Vertex = tuple[float, float, float]


def box_faces(
    center: tuple[float, float, float], size: tuple[float, float, float]
) -> list[list[Vertex]]:
    """Return the 6 quad faces of an axis-aligned box."""
    cx, cy, cz = center
    sx, sy, sz = (v / 2.0 for v in size)
    x0, x1 = cx - sx, cx + sx
    y0, y1 = cy - sy, cy + sy
    z0, z1 = cz - sz, cz + sz
    return [
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
        [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=701)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--hold", type=int, default=2, help="frames per waypoint")
    parser.add_argument("--out", type=Path, default=Path("m5-plan-preview.mp4"))
    parser.add_argument("--elev", type=float, default=6.0)
    parser.add_argument("--azim", type=float, default=-96.0, help="-90 = face-on")
    parser.add_argument("--dpi", type=int, default=100)
    parser.add_argument(
        "--all-frames",
        action="store_true",
        help="sweep every frame region, ignoring this scene's clearance gating",
    )
    args = parser.parse_args()

    review = rc.build_m5_residential_review_scene(args.seed, PROFILE_ID, PANE_ID)
    geometry = review.target.geometry
    provider = review.window_provider
    brush = BrushParameters(seed=args.seed)
    planner = TopFirstWindowPlanner(
        brush_width_m=brush.brush_size_m[1],
        brush_height_m=brush.brush_size_m[2],
        frame_surfaces=(
            ALL_FRAME_SURFACES if args.all_frames else rc.M5_REVIEW_SWEPT_FRAME_SURFACES
        ),
    )
    plan = planner.plan(geometry, reachable_lower_y_m=REACHABLE_LOWER_Y_M)

    # Expand the plan into the exact commanded head positions, in world metres.
    frames: list[dict] = []
    for stroke in plan.strokes:
        points = stroke_waypoints(stroke, STROKE_WAYPOINT_SPACING_M)
        for order, point in enumerate(points):
            # Pass the surface: a frame member stands proud of the glass, so
            # rendering its stroke at the glass depth would draw the brush
            # buried inside the member and invent a penetration that the plan
            # does not command.
            head = provider.contact_head_target_for(
                review.target, point, stroke.surface
            )
            frames.append(
                {
                    "head": head,
                    "stroke": stroke.stroke_index,
                    "region": stroke.contact_region_id,
                    "phase": str(stroke.phase),
                    "surface": str(stroke.surface),
                    "pane_xy": (point.x_m, point.y_m),
                    "first": order == 0,
                }
            )
    print(f"strokes={len(plan.strokes)} waypoints={len(frames)}")

    # Pane corners in world space, via the same mapping the runtime uses.
    mapping = provider.mapping
    pane_x = mapping.pane_front_x_m
    half_w = geometry.width_m / 2.0
    y_left = mapping.pane_center_y_m + mapping.pane_x_to_world_y_sign * (0.0 - half_w)
    y_right = mapping.pane_center_y_m + mapping.pane_x_to_world_y_sign * (
        geometry.width_m - half_w
    )
    z_bottom = mapping.pane_center_z_m - geometry.height_m / 2.0
    z_top = z_bottom + geometry.height_m
    y_lo, y_hi = min(y_left, y_right), max(y_left, y_right)

    figure = plt.figure(figsize=(11, 7))
    axes = figure.add_subplot(111, projection="3d")

    trail_world: list[tuple[float, float, float]] = []

    def draw(index: int) -> None:
        axes.clear()
        item = timeline[index]

        # Glass pane.
        axes.plot_surface(
            np.array([[pane_x, pane_x], [pane_x, pane_x]]),
            np.array([[y_lo, y_hi], [y_lo, y_hi]]),
            np.array([[z_bottom, z_bottom], [z_top, z_top]]),
            color="#7fb3d5",
            alpha=0.25,
            shade=False,
        )
        # Panel split lines (mullion gaps) so partitioning is visible.
        for panel in geometry.panels:
            for edge_x in (panel.lower_x_m, panel.upper_x_m):
                y = mapping.pane_center_y_m + mapping.pane_x_to_world_y_sign * (
                    edge_x - half_w
                )
                axes.plot(
                    [pane_x, pane_x],
                    [y, y],
                    [z_bottom, z_top],
                    color="#1b4f72",
                    linewidth=1.2,
                    alpha=0.9,
                )
        # The top rail is NOT a frame_region -- the dedicated top-frame pass
        # owns it, so the planner deliberately leaves it out -- but omitting it
        # from the drawing leaves a gap between the glass top and the lintel and
        # makes the frame look broken. Draw it from the same measured proudness
        # as the other members. It is a short piece let in between full-height
        # stiles (110 mm tall against their 1650 mm), which is how the real M8
        # frame is jointed.
        top_proud_m = provider.surface_depths.proud_of_glass_m.get(
            CleaningStrokeSurface.FRAME_TOP, 0.0
        )
        top_face_x = pane_x - top_proud_m
        top_depth_m = min(
            MEMBER_DEPTH_M["FRAME_TOP"], MAXIMUM_DRAWN_DEPTH_M
        )
        axes.add_collection3d(
            Poly3DCollection(
                box_faces(
                    (
                        top_face_x + top_depth_m / 2.0,
                        (y_lo + y_hi) / 2.0,
                        z_top + TOP_RAIL_HEIGHT_M / 2.0,
                    ),
                    (top_depth_m, y_hi - y_lo, TOP_RAIL_HEIGHT_M),
                ),
                facecolor=SURFACE_COLOURS["FRAME_TOP"],
                edgecolor="#33333355",
                linewidths=0.4,
                alpha=0.55,
            )
        )

        # Frame regions (stiles, reveals, lintel) drawn at their own proud
        # depth, so it is visible whether the brush reaches each member's face
        # rather than the glass plane behind it.
        for region in geometry.frame_regions:
            surface_name = str(region.surface).split(".")[-1]
            proud_m = provider.surface_depths.proud_of_glass_m.get(region.surface, 0.0)
            depth_m = min(
                MEMBER_DEPTH_M.get(surface_name, 0.08), MAXIMUM_DRAWN_DEPTH_M
            )
            edge_y = sorted(
                mapping.pane_center_y_m
                + mapping.pane_x_to_world_y_sign * (edge_x - half_w)
                for edge_x in (region.lower_x_m, region.upper_x_m)
            )
            z_lo = z_bottom + region.lower_y_m
            z_hi = z_bottom + region.upper_y_m
            # The proud face sits `proud_m` in front of the glass; the body
            # extends back from there by the member's real thickness.
            face_x = pane_x - proud_m
            axes.add_collection3d(
                Poly3DCollection(
                    box_faces(
                        (
                            face_x + depth_m / 2.0,
                            (edge_y[0] + edge_y[1]) / 2.0,
                            (z_lo + z_hi) / 2.0,
                        ),
                        (depth_m, edge_y[1] - edge_y[0], z_hi - z_lo),
                    ),
                    facecolor=SURFACE_COLOURS.get(surface_name, "#999"),
                    edgecolor="#33333355",
                    linewidths=0.4,
                    alpha=0.55,
                )
            )

        # Reachable lower limit — everything below is never cleaned.
        z_reach = z_bottom + REACHABLE_LOWER_Y_M
        axes.plot(
            [pane_x, pane_x],
            [y_lo, y_hi],
            [z_reach, z_reach],
            color="#c0392b",
            linewidth=1.6,
            linestyle="--",
        )

        # Swept trail of the commanded head path.
        if len(trail_world) <= index:
            trail_world.append(item["head"])
        if len(trail_world) > 1:
            trail = np.array(trail_world[: index + 1])
            # Draw the trail at the glass plane and thick enough to represent the
            # brush width, so uncovered bands are visually obvious.
            axes.plot(
                np.full(len(trail), pane_x),
                trail[:, 1],
                trail[:, 2],
                color="#27ae60",
                linewidth=7.0,
                alpha=0.35,
                solid_capstyle="round",
            )
            axes.plot(
                trail[:, 0],
                trail[:, 1],
                trail[:, 2],
                color="#145a32",
                linewidth=1.2,
                alpha=0.9,
            )

        # Brush box (non-colliding, drawn at the commanded head pose).

        faces = box_faces(item["head"], brush.brush_size_m)
        axes.add_collection3d(
            Poly3DCollection(
                faces, facecolor="#e67e22", edgecolor="#873600", alpha=0.95
            )
        )

        pad = 0.18
        # Depth only has to contain the proudest member plus the brush; a wider
        # span squashes the window face into an unreadable sliver.
        depth_m = max(provider.surface_depths.proud_of_glass_m.values(), default=0.0)
        axes.set_xlim(pane_x - depth_m - 0.20, pane_x + 0.06)
        axes.set_ylim(y_lo - pad, y_hi + pad)
        axes.set_zlim(z_bottom - pad, z_top + pad)
        axes.set_xlabel("x (m)  ← robot side", labelpad=2, fontsize=8)
        # The mapping flips pane-x into world-y (pane_x_to_world_y_sign = -1),
        # so the WEST member appears on the RIGHT of this plot. Say so on the
        # axis: without it a "region=west" title next to a brush on the right
        # reads as a bug.
        axes.set_ylabel(
            "y (m)  window width  (west → right)", labelpad=6, fontsize=8
        )
        axes.set_zlabel("z (m)  height", labelpad=6, fontsize=8)
        axes.tick_params(labelsize=7, pad=1)
        axes.view_init(elev=args.elev, azim=args.azim)
        # Foreshorten depth so width and height stay true to each other and the
        # window reads as a window.
        axes.set_box_aspect(
            (0.35, (y_hi - y_lo) + 2 * pad, geometry.height_m + 2 * pad)
        )
        region = item["region"].rsplit(".", 1)[-1]
        axes.set_title(
            f"M5 plan preview — seed {args.seed}\n"
            f"stroke {item['stroke'] + 1}/{len(plan.strokes)}  "
            f"[{item['phase'].split('.')[-1]}]  region={region}   "
            f"pane(x={item['pane_xy'][0]:.3f}, y={item['pane_xy'][1]:.3f})",
            fontsize=10,
        )

    # Interpolate between commanded waypoints so the motion is legible; the
    # waypoints themselves stay exact (sub-steps are pure visual easing).
    timeline: list[dict] = []
    for index, item in enumerate(frames):
        if index == 0:
            timeline.append({**item, "head": item["head"], "waypoint": True})
            continue
        previous = np.array(frames[index - 1]["head"], dtype=float)
        current = np.array(item["head"], dtype=float)
        # A new stroke starts with a longer repositioning move: give it more
        # sub-steps so transitions do not flash past.
        steps = args.hold * (3 if item["first"] else 1)
        for step in range(1, steps + 1):
            blend = step / steps
            timeline.append(
                {
                    **item,
                    "head": tuple(previous + (current - previous) * blend),
                    "waypoint": step == steps,
                }
            )

    anim = animation.FuncAnimation(
        figure,
        lambda k: draw(k),
        frames=len(timeline),
        interval=1000 / args.fps,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    writer = animation.FFMpegWriter(
        fps=args.fps,
        codec="libx264",
        extra_args=["-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast"],
    )
    anim.save(str(args.out), writer=writer, dpi=args.dpi)
    duration_s = len(timeline) / args.fps
    print(f"wrote {args.out} ({duration_s:.1f}s, {len(timeline)} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
