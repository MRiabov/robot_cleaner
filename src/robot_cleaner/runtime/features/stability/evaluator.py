"""Repeatable support-polygon and overturning-moment feasibility gate."""

import json
from dataclasses import dataclass
from math import cos, pi, sin
from pathlib import Path

from robot_cleaner.runtime.features.stability.models import (
    Point2D,
    Point3D,
    StabilityAssessment,
    StabilityInput,
    StabilityParameters,
    StabilityReason,
    SupportEdgeAcceleration,
    SupportPoint,
    WindProfile,
    WindProfileType,
)
from robot_cleaner.shared.machine_parameters import mass_components_path
from robot_cleaner.simulation.hardware_definition.mass_components import (
    load_mass_components,
)


@dataclass(frozen=True)
class StabilityEvaluator:
    """Evaluate a versioned, conservative static stability approximation."""

    parameters: StabilityParameters

    def evaluate(self, inputs: StabilityInput) -> StabilityAssessment:
        """Return a stability decision that refuses with a reason for one simulation timestamp."""
        wind_x_n, wind_y_n = sample_wind(inputs.wind, inputs.evaluated_at_s)
        reasons = self._input_rejections(inputs)
        edge_accelerations = self._edge_accelerations(inputs, wind_x_n, wind_y_n)
        margin_g, edge = _limiting_margin(edge_accelerations)
        if margin_g < 0.0:
            reasons.append(StabilityReason.NEGATIVE_MARGIN)
        stable = not reasons
        maximums = self._maximums(inputs, wind_x_n, wind_y_n, stable)
        return StabilityAssessment(
            parameter_revision=self.parameters.revision,
            stable_now=stable,
            safe_to_move=stable
            and inputs.extension_m <= self.parameters.mobility_max_extension_m,
            safe_to_clean=stable,
            maximum_extension_m=maximums[0],
            maximum_yaw_rad=maximums[1],
            maximum_elevation_rad=maximums[2],
            stability_margin_g=margin_g,
            support_edge_accelerations=edge_accelerations,
            limiting_support_edge=edge,
            wind_force_x_n=wind_x_n,
            wind_force_y_n=wind_y_n,
            reasons=tuple(reasons),
        )

    def center_of_mass(self, inputs: StabilityInput) -> Point3D:
        """Return the current centre of mass in the ground frame."""
        return _weighted_center(self._mass_components(inputs))

    def projected_center_of_mass(self, inputs: StabilityInput) -> Point2D:
        """Return the current centre-of-mass ground projection in robot metres."""
        com = self.center_of_mass(inputs)
        return Point2D(x_m=com.x_m, y_m=com.y_m)

    def support_polygon(self) -> tuple[SupportPoint, ...]:
        """Return the counter-clockwise convex support polygon used by the gate."""
        return tuple(_convex_hull(self.parameters.support_points))

    def _input_rejections(self, inputs: StabilityInput) -> list[StabilityReason]:
        reasons: list[StabilityReason] = []
        if _is_stale(
            inputs.evaluated_at_s,
            inputs.support_observed_at_s,
            self.parameters.support_freshness_s,
        ):
            reasons.append(StabilityReason.STALE_SUPPORT_LOAD)
        if _is_stale(
            inputs.evaluated_at_s,
            inputs.wind.observed_at_s,
            self.parameters.wind_freshness_s,
        ):
            reasons.append(StabilityReason.STALE_WIND)
        if _is_stale(
            inputs.evaluated_at_s,
            inputs.tilt_observed_at_s,
            self.parameters.tilt_freshness_s,
        ):
            reasons.append(StabilityReason.STALE_TILT)
        if inputs.wind.uncertainty_n > self.parameters.maximum_wind_uncertainty_n:
            reasons.append(StabilityReason.EXCESSIVE_WIND_UNCERTAINTY)
        if (
            max(abs(inputs.tilt_roll_rad), abs(inputs.tilt_pitch_rad))
            > self.parameters.maximum_slope_rad
        ):
            reasons.append(StabilityReason.UNSAFE_SLOPE)
        loads = {item.support_id: item.load_n for item in inputs.support_loads}
        for support in self.parameters.support_points:
            load = loads.get(support.support_id)
            if load is None:
                _append_once(reasons, StabilityReason.MISSING_SUPPORT_LOAD)
            elif load < max(
                support.minimum_load_n, self.parameters.minimum_support_load_n
            ):
                _append_once(reasons, StabilityReason.INSUFFICIENT_SUPPORT_LOAD)
        return reasons

    def _edge_accelerations(
        self, inputs: StabilityInput, wind_x_n: float, wind_y_n: float
    ) -> tuple[SupportEdgeAcceleration, ...]:
        """Return the horizontal acceleration each support edge can absorb.

        The restoring moment about an edge is the gravity moment the pose still
        has, less the wind moment it loses. Dividing that by the mass and the
        centre-of-mass height gives the horizontal acceleration the edge can
        take before the centre of mass crosses it; the required acceleration is
        subtracted for the signed margin.
        """
        polygon = _convex_hull(self.parameters.support_points)
        if len(polygon) < 3:
            return ()
        components = self._mass_components(inputs)
        total_mass = sum(mass for mass, _ in components)
        gravity = self.parameters.gravity_mps2
        force = Point3D(
            x_m=total_mass * gravity * sin(inputs.tilt_pitch_rad),
            y_m=-total_mass
            * gravity
            * sin(inputs.tilt_roll_rad)
            * cos(inputs.tilt_pitch_rad),
            z_m=-total_mass
            * gravity
            * cos(inputs.tilt_roll_rad)
            * cos(inputs.tilt_pitch_rad),
        )
        com = _weighted_center(components)
        height_m = max(com.z_m, 1.0e-9)
        wind_position = self._wind_application_point(inputs)
        required_g = self.parameters.minimum_tipping_acceleration_g
        edges: list[SupportEdgeAcceleration] = []
        for start, end in _polygon_edges(polygon):
            edge_x = end.x_m - start.x_m
            edge_y = end.y_m - start.y_m
            length = (edge_x**2 + edge_y**2) ** 0.5
            gravity_torque = _torque_about_edge(com, force, start, edge_x, edge_y)
            wind_torque = _torque_about_edge(
                wind_position,
                Point3D(x_m=wind_x_n, y_m=wind_y_n, z_m=0.0),
                start,
                edge_x,
                edge_y,
            )
            restoring_moment_nm = -(gravity_torque + wind_torque) / length
            available_g = restoring_moment_nm / (total_mass * height_m * gravity)
            edges.append(
                SupportEdgeAcceleration(
                    support_edge=(start.support_id, end.support_id),
                    available_acceleration_g=available_g,
                    required_acceleration_g=required_g,
                    margin_g=available_g - required_g,
                )
            )
        return tuple(edges)

    def _mass_components(self, inputs: StabilityInput) -> list[tuple[float, Point3D]]:
        height_m = self.parameters.chassis_height_m
        components: list[tuple[float, Point3D]] = [
            (
                component.mass_kg,
                _above_ground(component.center_m, height_m),
            )
            for component in self.parameters.components
        ]
        components.append(
            (
                self.parameters.tank_capacity_kg * inputs.tank_fill_fraction,
                _lift(self.parameters.tank_com_m, height_m),
            )
        )
        mast = self.parameters.mast_cases[inputs.mast_case]
        mast_length = self.parameters.mast_retracted_length_m + inputs.extension_m
        direction = _mast_direction(inputs.yaw_rad, inputs.elevation_rad)
        mast_base = _lift(self.parameters.mast_base_m, height_m)
        mast_com = _advance(
            mast_base,
            direction,
            mast.center_offset_m(
                inputs.extension_m, self.parameters.mast_retracted_length_m
            ),
        )
        head_com = _advance(mast_base, direction, mast_length)
        components.append((mast.mass_kg, mast_com))
        components.append((self.parameters.cleaning_head_mass_kg, head_com))
        return components

    def _wind_application_point(self, inputs: StabilityInput) -> Point3D:
        mast = self.parameters.mast_cases[inputs.mast_case]
        return _advance(
            _lift(self.parameters.mast_base_m, self.parameters.chassis_height_m),
            _mast_direction(inputs.yaw_rad, inputs.elevation_rad),
            mast.center_offset_m(
                inputs.extension_m, self.parameters.mast_retracted_length_m
            ),
        )

    def _maximums(
        self, inputs: StabilityInput, wind_x_n: float, wind_y_n: float, stable: bool
    ) -> tuple[float, float, float]:
        if not stable:
            return 0.0, 0.0, 0.0
        return (
            self._maximum_safe(
                inputs,
                "extension_m",
                self.parameters.maximum_extension_m,
                wind_x_n,
                wind_y_n,
            ),
            self._maximum_safe_yaw(inputs, wind_x_n, wind_y_n),
            self._maximum_safe(
                inputs,
                "elevation_rad",
                self.parameters.maximum_elevation_rad,
                wind_x_n,
                wind_y_n,
            ),
        )

    def _maximum_safe_yaw(
        self, inputs: StabilityInput, wind_x_n: float, wind_y_n: float
    ) -> float:
        """Return a yaw magnitude that preserves the margin in both directions."""
        safe = 0.0
        for index in range(65):
            value = self.parameters.maximum_yaw_rad * index / 64
            positive_margin, _ = _limiting_margin(
                self._edge_accelerations(
                    inputs.model_copy(update={"yaw_rad": value}), wind_x_n, wind_y_n
                )
            )
            negative_margin, _ = _limiting_margin(
                self._edge_accelerations(
                    inputs.model_copy(update={"yaw_rad": -value}), wind_x_n, wind_y_n
                )
            )
            if min(positive_margin, negative_margin) >= 0.0:
                safe = value
        return safe

    def _maximum_safe(
        self,
        inputs: StabilityInput,
        field: str,
        upper: float,
        wind_x_n: float,
        wind_y_n: float,
    ) -> float:
        safe = 0.0
        for index in range(65):
            value = upper * index / 64
            candidate = inputs.model_copy(update={field: value})
            margin, _ = _limiting_margin(
                self._edge_accelerations(candidate, wind_x_n, wind_y_n)
            )
            if margin >= 0.0:
                safe = value
        return safe


def load_stability_parameters(
    path: Path, components_path: Path | None = None
) -> StabilityParameters:
    """Load a versioned Pydantic parameter set from a checked-in JSON file.

    The mass rows are not repeated in the gate's file: they come from the one
    component list, so the mechanism and the gate cannot describe different
    machines. The tank's capacity and centre follow the tank shell.
    """
    mass = load_mass_components(components_path or mass_components_path())
    document = json.loads(path.read_text(encoding="utf-8"))
    x_m, y_m, z_m = mass.tank_center_m
    document.update(
        {
            "components": [component.model_dump() for component in mass.components],
            "chassis_height_m": mass.chassis_height_m,
            "tank_capacity_kg": mass.tank_capacity_kg,
            "tank_com_m": {"x_m": x_m, "y_m": y_m, "z_m": z_m},
        }
    )
    return StabilityParameters.model_validate_json(json.dumps(document))


def sample_wind(profile: WindProfile, at_s: float) -> tuple[float, float]:
    """Sample the profile deterministically; positive force follows its direction."""
    elapsed_s = max(0.0, at_s - profile.started_at_s)
    gust = profile.gust_force_n
    direction = profile.direction_rad
    if profile.wind_profile_type is WindProfileType.MEAN:
        magnitude = profile.mean_force_n
    elif profile.wind_profile_type is WindProfileType.RAMP:
        magnitude = profile.mean_force_n + gust * min(
            1.0, elapsed_s / profile.ramp_duration_s
        )
    elif profile.wind_profile_type is WindProfileType.STEP:
        magnitude = profile.mean_force_n + (
            gust if elapsed_s >= profile.ramp_duration_s else 0.0
        )
    elif profile.wind_profile_type is WindProfileType.REPEATED:
        phase = (elapsed_s % profile.period_s) / profile.period_s
        magnitude = profile.mean_force_n + (gust if phase < 0.5 else 0.0)
    else:
        magnitude = profile.mean_force_n + gust
        if elapsed_s >= profile.ramp_duration_s:
            direction += pi
    return magnitude * cos(direction), magnitude * sin(direction)


def _is_stale(now_s: float, observed_at_s: float, maximum_age_s: float) -> bool:
    age_s = now_s - observed_at_s
    return age_s < 0.0 or age_s > maximum_age_s


def _append_once(reasons: list[StabilityReason], reason: StabilityReason) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _mast_direction(yaw_rad: float, elevation_rad: float) -> Point3D:
    horizontal = cos(elevation_rad)
    return Point3D(
        x_m=horizontal * cos(yaw_rad),
        y_m=horizontal * sin(yaw_rad),
        z_m=sin(elevation_rad),
    )


def _advance(origin: Point3D, direction: Point3D, distance_m: float) -> Point3D:
    return Point3D(
        x_m=origin.x_m + direction.x_m * distance_m,
        y_m=origin.y_m + direction.y_m * distance_m,
        z_m=origin.z_m + direction.z_m * distance_m,
    )


def _lift(point: Point3D, height_m: float) -> Point3D:
    """Return a chassis-frame point in the ground frame the supports sit in."""
    return Point3D(x_m=point.x_m, y_m=point.y_m, z_m=point.z_m + height_m)


def _above_ground(center_m: tuple[float, float, float], height_m: float) -> Point3D:
    """Return a component centre in the ground frame."""
    x_m, y_m, z_m = center_m
    return Point3D(x_m=x_m, y_m=y_m, z_m=z_m + height_m)


def _weighted_center(components: list[tuple[float, Point3D]]) -> Point3D:
    total_mass = sum(mass for mass, _ in components)
    return Point3D(
        x_m=sum(mass * point.x_m for mass, point in components) / total_mass,
        y_m=sum(mass * point.y_m for mass, point in components) / total_mass,
        z_m=sum(mass * point.z_m for mass, point in components) / total_mass,
    )


def _limiting_margin(
    edges: tuple[SupportEdgeAcceleration, ...],
) -> tuple[float, tuple[str, str] | None]:
    """Return the smallest signed edge margin and the edge that carries it."""
    if not edges:
        return -float("inf"), None
    limiting = min(edges, key=lambda edge: edge.margin_g)
    return limiting.margin_g, limiting.support_edge


def _torque_about_edge(
    position: Point3D,
    force: Point3D,
    edge_start: SupportPoint,
    edge_x: float,
    edge_y: float,
) -> float:
    relative_x = position.x_m - edge_start.x_m
    relative_y = position.y_m - edge_start.y_m
    torque_x = relative_y * force.z_m - position.z_m * force.y_m
    torque_y = position.z_m * force.x_m - relative_x * force.z_m
    return torque_x * edge_x + torque_y * edge_y


def _convex_hull(points: tuple[SupportPoint, ...]) -> list[SupportPoint]:
    unique = {point.support_id: point for point in points}
    ordered = sorted(unique.values(), key=lambda point: (point.x_m, point.y_m))
    if len(ordered) <= 2:
        return ordered

    def cross(first: Point2D, second: Point2D, third: Point2D) -> float:
        return (second.x_m - first.x_m) * (third.y_m - first.y_m) - (
            second.y_m - first.y_m
        ) * (third.x_m - first.x_m)

    lower: list[SupportPoint] = []
    for point in ordered:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0.0:
            lower.pop()
        lower.append(point)
    upper: list[SupportPoint] = []
    for point in reversed(ordered):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0.0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def _polygon_edges(
    points: list[SupportPoint],
) -> list[tuple[SupportPoint, SupportPoint]]:
    return [
        (points[index], points[(index + 1) % len(points)])
        for index in range(len(points))
    ]
