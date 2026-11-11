"""Render and analyse the preliminary robot-base internal packaging study."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypedDict

import matplotlib
import numpy as np
import trimesh
import trimesh.visual

matplotlib.use("Agg")
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

DEFAULT_STRUCTURE = Path(
    "docs/hardware/research/computation/base-internal-mass-layout/layout-v0.json"
)
DEFAULT_OUTPUT = Path(
    "docs/hardware/research/computation/base-internal-mass-layout/generated"
)
GROUP_ORDER = (
    "battery",
    "water",
    "actuation",
    "drive",
    "electronics",
    "structure",
)


class ScenarioSummary(TypedDict):
    """One tank-fill measurement: mass, centre, axle trim, and support margins."""

    tank_fill_fraction: float
    mast_case: str | None
    total_mass_kg: float
    center_of_mass_m: list[float]
    front_axle_load_fraction: float
    rear_axle_load_fraction: float
    front_axle_load_n: float
    rear_axle_load_n: float
    static_front_support_margin_nm: float
    static_lateral_support_margin_nm: float


@dataclass(frozen=True)
class MassItem:
    """One point-mass contribution to a scenario."""

    item_id: str
    mass_kg: float
    center_m: tuple[float, float, float]


def load_structure(path: Path) -> dict[str, Any]:
    """Load the study input without silently accepting a missing file."""
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def tank_geometric_capacity_l(scene_arrangement: dict[str, Any]) -> float:
    """Return the gross rectangular tank volume in litres."""
    tank = component(scene_arrangement, "tank_shell")
    return float(np.prod(tank["size_m"]) * 1000.0)


def component(scene_arrangement: dict[str, Any], item_id: str) -> dict[str, Any]:
    """Resolve a component by stable identifier."""
    for item in scene_arrangement["components"]:
        if item["id"] == item_id:
            return item
    raise KeyError(item_id)


def base_mass_items(
    scene_arrangement: dict[str, Any], tank_fill_fraction: float
) -> list[MassItem]:
    """Build base mass items for one tank-fill level."""
    if not 0.0 <= tank_fill_fraction <= 1.0:
        raise ValueError("tank_fill_fraction must be within [0, 1]")
    items = [
        MassItem(item["id"], float(item["mass_kg"]), tuple(item["center_m"]))
        for item in scene_arrangement["components"]
    ]
    tank = component(scene_arrangement, "tank_shell")
    usable_l = float(scene_arrangement["tank"]["usable_capacity_l"])
    density = float(scene_arrangement["tank"]["water_density_kg_per_l"])
    water_mass = usable_l * density * tank_fill_fraction
    if water_mass:
        items.append(MassItem("tank_water", water_mass, tuple(tank["center_m"])))
    return items


def mast_mass_items(
    scene_arrangement: dict[str, Any], case_name: str
) -> list[MassItem]:
    """Build the mast and head point masses for a documented pose."""
    mast_cases = scene_arrangement["mast_cases"]
    case = mast_cases[case_name]
    angle = math.radians(float(case["elevation_deg"]))
    direction = np.array((math.cos(angle), 0.0, math.sin(angle)))
    base = np.asarray(case["base_m"], dtype=float)
    length = float(case["length_m"])
    mast_center = base + direction * length * float(case["center_fraction"])
    head_center = base + direction * length
    return [
        MassItem(f"mast_{case_name}", float(case["mass_kg"]), tuple(mast_center)),
        MassItem(
            "cleaning_head", float(mast_cases["head_mass_kg"]), tuple(head_center)
        ),
    ]


def mass_properties(items: list[MassItem]) -> tuple[float, tuple[float, float, float]]:
    """Return total mass and mass-weighted centre."""
    total_mass = sum(item.mass_kg for item in items)
    weighted = sum(
        (item.mass_kg * np.asarray(item.center_m, dtype=float) for item in items),
        start=np.zeros(3),
    )
    return total_mass, tuple(weighted / total_mass)


def scenario_summary(
    scene_arrangement: dict[str, Any],
    tank_fill_fraction: float,
    mast_case: str | None = None,
) -> ScenarioSummary:
    """Calculate mass, centre of mass, wheel trim and static support margins."""
    items = base_mass_items(scene_arrangement, tank_fill_fraction)
    if mast_case:
        items.extend(mast_mass_items(scene_arrangement, mast_case))
    total_mass, center = mass_properties(items)
    rear_x = float(scene_arrangement["chassis"]["rear_axle_x_m"])
    front_x = float(scene_arrangement["chassis"]["front_axle_x_m"])
    front_fraction = (center[0] - rear_x) / (front_x - rear_x)
    gravity = 9.81
    front_support_x = 0.55
    lateral_support_y = 0.35
    return {
        "tank_fill_fraction": tank_fill_fraction,
        "mast_case": mast_case,
        "total_mass_kg": total_mass,
        "center_of_mass_m": list(center),
        "front_axle_load_fraction": front_fraction,
        "rear_axle_load_fraction": 1.0 - front_fraction,
        "front_axle_load_n": total_mass * gravity * front_fraction,
        "rear_axle_load_n": total_mass * gravity * (1.0 - front_fraction),
        "static_front_support_margin_nm": total_mass
        * gravity
        * (front_support_x - center[0]),
        "static_lateral_support_margin_nm": total_mass
        * gravity
        * (lateral_support_y - abs(center[1])),
    }


def power_summary(scene_arrangement: dict[str, Any]) -> dict[str, float]:
    """Calculate average energy and conservative required nominal capacity."""
    average_w = sum(
        float(load["rated_w"]) * float(load["duty_fraction"])
        for load in scene_arrangement["power_budget"]
    )
    energy_wh = average_w * 4.0
    battery = scene_arrangement["battery"]
    retained = float(battery["end_of_life_capacity_fraction"])
    usable = 1.0 - float(battery["operational_reserve_fraction"])
    required_wh = energy_wh / (retained * usable)
    cartridge_wh = float(battery["cartridge_energy_wh"])
    cartridge_count = float(battery["cartridge_count"])
    route_wh = float(battery["total_route_energy_wh"])
    return {
        "average_power_w": average_w,
        "four_hour_energy_wh": energy_wh,
        "required_route_energy_wh": required_wh,
        "cartridge_count": cartridge_count,
        "per_cartridge_energy_wh": cartridge_wh,
        "total_route_energy_wh": route_wh,
        "cartridge_beginning_of_life_runtime_h": cartridge_wh / average_w,
        "cartridge_end_of_life_runtime_to_reserve_h": cartridge_wh
        * retained
        * usable
        / average_w,
        "route_end_of_life_runtime_to_reserve_h": route_wh
        * retained
        * usable
        / average_w,
        "average_current_at_nominal_voltage_a": average_w
        / float(battery["nominal_voltage_v"]),
    }


def aabb(item: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Return the axis-aligned bounds used by the packaging clearance checks."""
    center = np.asarray(item["center_m"], dtype=float)
    half_size = np.asarray(item["size_m"], dtype=float) / 2.0
    return center - half_size, center + half_size


def axis_gap(first: dict[str, Any], second: dict[str, Any]) -> np.ndarray:
    """Return non-negative AABB separation on each axis."""
    first_min, first_max = aabb(first)
    second_min, second_max = aabb(second)
    return np.maximum(np.maximum(first_min - second_max, second_min - first_max), 0.0)


def horizontal_clearance(first: dict[str, Any], second: dict[str, Any]) -> float:
    """Return Euclidean XY clearance between two conservative AABBs."""
    return float(np.linalg.norm(axis_gap(first, second)[:2]))


def spatial_clearance(first: dict[str, Any], second: dict[str, Any]) -> float:
    """Return Euclidean XYZ clearance between two conservative AABBs."""
    return float(np.linalg.norm(axis_gap(first, second)))


def build_analysis(scene_arrangement: dict[str, Any]) -> dict[str, Any]:
    """Build the stable machine-readable report used by drawings and LaTeX."""
    scenario_specs = (
        ("base_empty", 0.0, None),
        ("base_half", 0.5, None),
        ("base_full", 1.0, None),
        ("travel_empty", 0.0, "travel"),
        ("travel_full", 1.0, "travel"),
        ("cleaning_empty", 0.0, "cleaning"),
        ("cleaning_full", 1.0, "cleaning"),
    )
    scenarios = {
        name: scenario_summary(scene_arrangement, fill, mast)
        for name, fill, mast in scenario_specs
    }
    battery = component(scene_arrangement, "battery_cartridge")
    servo = component(scene_arrangement, "yaw_servo")
    tank = component(scene_arrangement, "tank_shell")
    pump = component(scene_arrangement, "pump")
    hose_coupler = component(scene_arrangement, "rear_hose_coupler")
    supply_line = component(scene_arrangement, "external_supply_line")
    rear_motor = component(scene_arrangement, "motor_rear_right")
    return {
        "revision": scene_arrangement["revision"],
        "tank_gross_geometric_capacity_l": tank_geometric_capacity_l(scene_arrangement),
        "power": power_summary(scene_arrangement),
        "scenarios": scenarios,
        "clearances_m": {
            "battery_cartridge_to_servo": horizontal_clearance(battery, servo),
            "pump_to_tank": horizontal_clearance(pump, tank),
            "pump_to_servo": horizontal_clearance(pump, servo),
            "rear_hose_coupler_to_battery": horizontal_clearance(hose_coupler, battery),
            "supply_line_to_rear_motor": spatial_clearance(supply_line, rear_motor),
        },
    }


def _box_mesh(item: dict[str, Any]) -> trimesh.Trimesh:
    transform = trimesh.transformations.translation_matrix(item["center_m"])
    return trimesh.creation.box(extents=item["size_m"], transform=transform)


def _cylinder_mesh(item: dict[str, Any]) -> trimesh.Trimesh:
    size = item["size_m"]
    axis = item["shape"].removeprefix("cylinder_")
    height = size[{"x": 0, "y": 1, "z": 2}[axis]]
    radius = max(size) / 2.0 if axis == "y" else size[0] / 2.0
    mesh = trimesh.creation.cylinder(radius=radius, height=height, sections=48)
    if axis == "y":
        mesh.apply_transform(
            trimesh.transformations.rotation_matrix(math.pi / 2.0, (1.0, 0.0, 0.0))
        )
    mesh.apply_translation(item["center_m"])
    return mesh


def export_glb(scene_arrangement: dict[str, Any], output: Path) -> None:
    """Export the concept as a named-component GLB scene."""
    scene = trimesh.Scene()
    for item in scene_arrangement["components"]:
        if item.get("render") == "mass_only":
            continue
        if item["shape"] == "box":
            mesh = _box_mesh(item)
        elif item["shape"].startswith("cylinder_"):
            mesh = _cylinder_mesh(item)
        else:
            continue
        rgba = matplotlib.colors.to_rgba(item["color"])
        alpha = 45 if item.get("render") == "wireframe" else 235
        mesh.visual = trimesh.visual.ColorVisuals(
            mesh=mesh,
            face_colors=[
                round(rgba[0] * 255),
                round(rgba[1] * 255),
                round(rgba[2] * 255),
                alpha,
            ],
        )
        scene.add_geometry(mesh, node_name=item["id"], geom_name=item["id"])
    scene.export(output, file_type="glb")


def _drawable_components(scene_arrangement: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for item in scene_arrangement["components"]
        if item.get("render") not in {"mass_only", "wireframe"}
    ]


def _legend(scene_arrangement: dict[str, Any]) -> list[Patch]:
    colors = {
        group: next(
            item["color"]
            for item in scene_arrangement["components"]
            if item["group"] == group
        )
        for group in GROUP_ORDER
    }
    return [
        Patch(facecolor=colors[group], label=group.title()) for group in GROUP_ORDER
    ]


def render_plan(
    scene_arrangement: dict[str, Any], analysis: dict[str, Any], output: Path
) -> None:
    """Render a dimensioned top view."""
    figure, axis = plt.subplots(figsize=(12, 8), constrained_layout=True)
    axis.set_facecolor("#f5f7fa")
    axis.add_patch(Rectangle((-0.375, -0.2), 0.75, 0.4, fill=False, lw=2.0))
    labels = {
        "battery_cartridge": "256 Wh\ncartridge",
        "yaw_servo": "Yaw\nservo",
        "extension_drive": "Winch",
        "tank_shell": "10 L baffled\ntank",
        "pump": "Pump",
        "rear_hose_coupler": "Rear hose\ninlet",
    }
    label_offsets = {
        "battery_cartridge": (0.0, 0.06),
        "extension_drive": (0.0, -0.015),
        "rear_hose_coupler": (0.015, 0.0),
    }
    for item in _drawable_components(scene_arrangement):
        if item["shape"] == "cylinder_z":
            circle = plt.Circle(item["center_m"][:2], item["size_m"][0] / 2.0)
            circle.set(facecolor=item["color"], edgecolor="white", alpha=0.88)
            axis.add_patch(circle)
        else:
            x, y, _ = item["center_m"]
            length, width, _ = item["size_m"]
            axis.add_patch(
                Rectangle(
                    (x - length / 2.0, y - width / 2.0),
                    length,
                    width,
                    facecolor=item["color"],
                    edgecolor="white",
                    alpha=0.88,
                )
            )
        if item["id"] in labels:
            offset_x, offset_y = label_offsets.get(item["id"], (0.0, 0.0))
            axis.text(
                item["center_m"][0] + offset_x,
                item["center_m"][1] + offset_y,
                labels[item["id"]],
                ha="center",
                va="center",
                fontsize=7,
                color="black",
            )
    for name, marker, color in (
        ("base_empty", "x", "#b71c1c"),
        ("base_full", "+", "#004d40"),
        ("travel_full", "*", "#1a237e"),
    ):
        center = analysis["scenarios"][name]["center_of_mass_m"]
        axis.scatter(center[0], center[1], marker=marker, s=130, c=color, zorder=8)
    axis.annotate(
        "",
        xy=(0.375, -0.245),
        xytext=(-0.375, -0.245),
        arrowprops={"arrowstyle": "<->", "color": "black"},
    )
    axis.text(0.0, -0.26, "750 mm", ha="center", va="top")
    axis.annotate(
        "",
        xy=(0.42, 0.2),
        xytext=(0.42, -0.2),
        arrowprops={"arrowstyle": "<->", "color": "black"},
    )
    axis.text(0.435, 0.0, "400 mm", va="center", rotation=90)
    axis.axvline(-0.27, color="#607d8b", ls="--", lw=0.8)
    axis.axvline(0.27, color="#607d8b", ls="--", lw=0.8)
    axis.text(-0.27, 0.29, "rear axle", ha="center", fontsize=8)
    axis.text(0.27, 0.29, "front axle", ha="center", fontsize=8)
    axis.set(xlim=(-0.48, 0.48), ylim=(-0.31, 0.31), aspect="equal")
    axis.set_xlabel("X forward [m]")
    axis.set_ylabel("Y left [m]")
    axis.set_title("Recommended internal packaging - dimensioned plan")
    com_handles = [
        Line2D([], [], marker="x", ls="", color="#b71c1c", label="CoM empty"),
        Line2D([], [], marker="+", ls="", color="#004d40", label="CoM full"),
        Line2D([], [], marker="*", ls="", color="#1a237e", label="CoM travel/full"),
    ]
    axis.legend(
        handles=_legend(scene_arrangement) + com_handles, ncol=3, loc="lower center"
    )
    figure.savefig(output, dpi=220)
    plt.close(figure)


def render_side(scene_arrangement: dict[str, Any], output: Path) -> None:
    """Render a longitudinal section showing vertical packaging."""
    figure, axis = plt.subplots(figsize=(12, 6), constrained_layout=True)
    axis.set_facecolor("#f5f7fa")
    axis.add_patch(Rectangle((-0.375, 0.0), 0.75, 0.18, fill=False, lw=2.0))
    for item in _drawable_components(scene_arrangement):
        x, _, z = item["center_m"]
        length, _, height = item["size_m"]
        if item["shape"] == "cylinder_y":
            circle = plt.Circle((x, z), height / 2.0)
            circle.set(facecolor=item["color"], edgecolor="white", alpha=0.8)
            axis.add_patch(circle)
        else:
            axis.add_patch(
                Rectangle(
                    (x - length / 2.0, z - height / 2.0),
                    length,
                    height,
                    facecolor=item["color"],
                    edgecolor="white",
                    alpha=0.82,
                )
            )
    axis.axhline(0.1325, color="#0277bd", ls="--", lw=0.9)
    axis.text(0.36, 0.134, "sealed dry-tray datum", fontsize=8, va="bottom")
    axis.set(xlim=(-0.48, 0.48), ylim=(-0.06, 0.29), aspect="equal")
    axis.set_xlabel("X forward [m]")
    axis.set_ylabel("Z up [m]")
    axis.set_title("Longitudinal section - heavy items remain below the axle-top plane")
    axis.legend(handles=_legend(scene_arrangement), ncol=3, loc="upper right")
    figure.savefig(output, dpi=220)
    plt.close(figure)


def render_isometric(scene_arrangement: dict[str, Any], output: Path) -> None:
    """Render a lightweight isometric packaging view."""
    figure = plt.figure(figsize=(11, 8), constrained_layout=True)
    axis = figure.add_subplot(111, projection="3d")
    axis.set_facecolor("#f5f7fa")
    for item in _drawable_components(scene_arrangement):
        if item["shape"] == "box":
            center = np.asarray(item["center_m"])
            size = np.asarray(item["size_m"])
            lower = center - size / 2.0
            axis.bar3d(*lower, *size, color=item["color"], alpha=0.78, shade=True)
        elif item["shape"] == "cylinder_z":
            theta = np.linspace(0, 2 * math.pi, 40)
            z = np.linspace(
                item["center_m"][2] - item["size_m"][2] / 2.0,
                item["center_m"][2] + item["size_m"][2] / 2.0,
                2,
            )
            theta_grid, z_grid = np.meshgrid(theta, z)
            radius = item["size_m"][0] / 2.0
            x_grid = item["center_m"][0] + radius * np.cos(theta_grid)
            y_grid = item["center_m"][1] + radius * np.sin(theta_grid)
            axis.plot_surface(x_grid, y_grid, z_grid, color=item["color"], alpha=0.8)
    axis.set(xlim=(-0.4, 0.4), ylim=(-0.26, 0.26), zlim=(0.0, 0.3))
    axis.set_box_aspect((0.8, 0.52, 0.3))
    axis.view_init(elev=28, azim=-58)
    axis.set_xlabel("X forward")
    axis.set_ylabel("Y left")
    axis.set_zlabel("Z up")
    axis.set_title(
        "Exploded-shell isometric - conceptual packaging, not fabrication CAD"
    )
    figure.savefig(output, dpi=220)
    plt.close(figure)


def render_balance(scene_arrangement: dict[str, Any], output: Path) -> None:
    """Render tank-fill sensitivity and the assumed average power budget."""
    fills = np.linspace(0.0, 1.0, 21)
    summaries = [scenario_summary(scene_arrangement, float(fill)) for fill in fills]
    centers_mm = [summary["center_of_mass_m"][0] * 1000.0 for summary in summaries]
    front_percent = [
        summary["front_axle_load_fraction"] * 100.0 for summary in summaries
    ]
    loads = scene_arrangement["power_budget"]
    labels = [load["load"] for load in loads]
    average = [load["rated_w"] * load["duty_fraction"] for load in loads]

    figure, (balance_axis, power_axis) = plt.subplots(
        1, 2, figsize=(14, 6), constrained_layout=True
    )
    balance_axis.plot(fills * 100.0, centers_mm, lw=2.5, label="Base CoM X")
    twin = balance_axis.twinx()
    twin.plot(fills * 100.0, front_percent, color="#e67e22", lw=2.5)
    balance_axis.axhline(0.0, color="#777777", lw=0.8)
    balance_axis.set_xlabel("Tank fill [%]")
    balance_axis.set_ylabel("CoM X [mm], + forward")
    twin.set_ylabel("Front axle static load [%]", color="#e67e22")
    balance_axis.set_title("Fill-level sensitivity")
    balance_axis.grid(alpha=0.25)

    order = np.argsort(average)
    power_axis.barh(
        np.asarray(labels)[order], np.asarray(average)[order], color="#2f80ed"
    )
    power_axis.set_xlabel("Assumed time-averaged power [W]")
    power_axis.set_title("Four-hour sizing duty-cycle assumptions")
    power_axis.grid(axis="x", alpha=0.25)
    figure.savefig(output, dpi=220)
    plt.close(figure)


def write_report_values(analysis: dict[str, Any], output: Path) -> None:
    """Write LaTeX macros so report numbers cannot drift from the data model."""
    power = analysis["power"]
    empty = analysis["scenarios"]["base_empty"]
    full = analysis["scenarios"]["base_full"]
    travel = analysis["scenarios"]["travel_full"]
    lines = [
        f"\\newcommand{{\\DryMass}}{{{empty['total_mass_kg']:.1f}}}",
        f"\\newcommand{{\\WetMass}}{{{full['total_mass_kg']:.1f}}}",
        f"\\newcommand{{\\EmptyComX}}{{{empty['center_of_mass_m'][0] * 1000:.0f}}}",
        f"\\newcommand{{\\FullComX}}{{{full['center_of_mass_m'][0] * 1000:.0f}}}",
        f"\\newcommand{{\\TravelComX}}{{{travel['center_of_mass_m'][0] * 1000:.0f}}}",
        f"\\newcommand{{\\EmptyFrontLoad}}{{{empty['front_axle_load_fraction'] * 100:.1f}}}",
        f"\\newcommand{{\\FullFrontLoad}}{{{full['front_axle_load_fraction'] * 100:.1f}}}",
        f"\\newcommand{{\\AveragePower}}{{{power['average_power_w']:.0f}}}",
        f"\\newcommand{{\\FourHourEnergy}}{{{power['four_hour_energy_wh']:.0f}}}",
        f"\\newcommand{{\\RequiredEnergy}}{{{power['required_route_energy_wh']:.0f}}}",
        f"\\newcommand{{\\CartridgeEnergy}}{{{power['per_cartridge_energy_wh']:.0f}}}",
        f"\\newcommand{{\\RouteEnergy}}{{{power['total_route_energy_wh']:.0f}}}",
        f"\\newcommand{{\\CartridgeRuntime}}{{{power['cartridge_end_of_life_runtime_to_reserve_h']:.1f}}}",
        f"\\newcommand{{\\RouteRuntime}}{{{power['route_end_of_life_runtime_to_reserve_h']:.1f}}}",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="ascii")


def render_all(structure_path: Path, output_dir: Path) -> dict[str, Any]:
    """Generate all review artifacts from one source dataset."""
    scene_arrangement = load_structure(structure_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    analysis = build_analysis(scene_arrangement)
    (output_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2) + "\n", encoding="utf-8"
    )
    export_glb(scene_arrangement, output_dir / "arrangement-v0.glb")
    render_plan(scene_arrangement, analysis, output_dir / "arrangement-plan.png")
    render_side(scene_arrangement, output_dir / "arrangement-side.png")
    render_isometric(scene_arrangement, output_dir / "arrangement-isometric.png")
    render_balance(scene_arrangement, output_dir / "mass-power-balance.png")
    write_report_values(analysis, output_dir / "report-values.tex")
    return analysis


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arrangement", type=Path, default=DEFAULT_STRUCTURE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    analysis = render_all(args.scene_arrangement, args.output_dir)
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()
