"""Seeded, property-relative M8 robot spawn candidate sampling."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import atan, atan2, hypot, pi
from random import Random
from typing import Callable

from robot_cleaner.contracts.control.manual import (
    MOBILITY_HOLD_ELEVATION_RAD,
    MOBILITY_HOLD_EXTENSION_M,
    MOBILITY_HOLD_YAW_RAD,
)
from robot_cleaner.contracts.jobs.navigation import (
    Point2D,
    Polygon2D,
    WindowApproachPose,
)
from robot_cleaner.scene.model.geometry import Bounds3D, Vec3
from robot_cleaner.scene.model.residential.access import (
    InitialRobotMode,
    ResidentialAccessRoute,
    RobotInitialState,
)
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
)
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    point_in_polygon,
    point_region_clearance,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_pose import (
    CHASSIS_LENGTH_M,
    CHASSIS_WIDTH_M,
    WHEEL_TRACK_M,
    WHEELBASE_M,
    bidirectional_yaw,
    chassis_footprint,
    roll_pitch,
    terrain_aligned_reset,
    wheel_support_points,
)

SPAWN_SAMPLER_REVISION = "m8-o5-frontage-spawn-v2"
# Keep the random stream stable across sampler acceptance bug fixes. The
# sampler revision records changed qualification semantics independently.
_SPAWN_SEED_DERIVATION_REVISION = "m8-o5-frontage-spawn-v1"
ROBOT_REVISION = "m3-r1-articulated-robot-v1"
BOUNDARY_MARGIN_M = 0.12
RESET_ENVELOPE_RADIUS_M = max(CHASSIS_WIDTH_M, CHASSIS_LENGTH_M) / 2.0
SWEPT_BOUNDARY_CLEARANCE_M = RESET_ENVELOPE_RADIUS_M + BOUNDARY_MARGIN_M

_MAXIMUM_SPAWN_HEIGHT_VARIATION_M = 0.17
_MAXIMUM_WHEEL_SUPPORT_GAP_M = 0.01
# The mobility stability contract accepts natural chassis attitude through
# 0.12 rad on either slope axis.  Spawn preflight must use that same symmetric
# bound: a separate near-level pitch preference would reject physically valid
# four-wheel support and contradict the property-relative sampling contract.
_MAXIMUM_PREFLIGHT_ROLL_RAD = 0.12
_MAXIMUM_PREFLIGHT_PITCH_RAD = 0.12
_SPAWN_COLLIDER_CLEARANCE_M = 0.05
_SPAWN_STREET_SETBACK_M = 1.0
_SPAWN_SAMPLE_ATTEMPTS = 1024
_SPAWN_LATERAL_HALF_SPAN_M = 1.75
_SPAWN_EXPANDED_LATERAL_HALF_SPAN_M = 7.0
_SPAWN_EXPANSION_ATTEMPT = 256
_MAXIMUM_SPAWN_YAW_JITTER_RAD = 90.0 * pi / 180.0


@dataclass(frozen=True, slots=True)
class FrontageSpawnSelection:
    """One fully qualified randomized spawn and its route evidence."""

    position: Point2D
    initial_state: RobotInitialState
    wheel_support_gaps_m: tuple[float, float, float, float]
    sampled_heights_m: tuple[float, ...]
    support_margin_m: float
    sampling_seed: int
    front_route: ResidentialAccessRoute


def sample_frontage_spawn(
    by_id: dict[str, SceneObject],
    path: BoxGeometry,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    approach_poses: tuple[WindowApproachPose, ...],
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    terrain_height_at: object,
    *,
    scene_seed: int,
    route_for_spawn: Callable[[Point2D], ResidentialAccessRoute],
    require_executable_front_route: bool,
    require_heightfield_support: bool,
    required_position: Point2D | None = None,
    required_yaw_rad: float | None = None,
) -> FrontageSpawnSelection:
    """Sample one bounded support-qualified frontage pose reproducibly."""
    sampling_seed = _sampling_seed(scene_seed)
    if (required_position is None) is not (required_yaw_rad is None):
        raise ValueError("O5_REQUIRED_FRONTAGE_SPAWN_INCOMPLETE")
    if required_position is not None and required_yaw_rad is not None:
        qualified = _qualified_frontage_spawn(
            required_position,
            required_yaw_rad,
            stay_region,
            no_go_regions,
            terrain_height_at,
            object_bounds,
            allow_generated_ground_support=not require_heightfield_support,
        )
        if qualified is None:
            raise ValueError("O5_REQUIRED_FRONTAGE_SPAWN_UNQUALIFIED")
        state, wheel_gaps_m, sampled_heights_m, support_margin_m = qualified
        route = route_for_spawn(required_position)
        if require_executable_front_route and not route.executable:
            raise ValueError("O5_REQUIRED_FRONTAGE_ROUTE_NOT_EXECUTABLE")
        return FrontageSpawnSelection(
            position=required_position,
            initial_state=state,
            wheel_support_gaps_m=wheel_gaps_m,
            sampled_heights_m=sampled_heights_m,
            support_margin_m=support_margin_m,
            sampling_seed=sampling_seed,
            front_route=route,
        )
    random = Random(sampling_seed)
    (
        houseward,
        lateral,
        minimum_forward_m,
        maximum_forward_m,
        center_lateral_m,
    ) = _frontage_sampling_frame(by_id, stay_region, path, approach_poses)
    route_heading_rad = atan2(houseward[1], houseward[0])
    fallback: FrontageSpawnSelection | None = None
    for attempt in range(_SPAWN_SAMPLE_ATTEMPTS):
        forward_m = random.uniform(minimum_forward_m, maximum_forward_m)
        lateral_half_span_m = (
            _SPAWN_LATERAL_HALF_SPAN_M
            if attempt < _SPAWN_EXPANSION_ATTEMPT
            else _SPAWN_EXPANDED_LATERAL_HALF_SPAN_M
        )
        lateral_m = random.uniform(
            center_lateral_m - lateral_half_span_m,
            center_lateral_m + lateral_half_span_m,
        )
        position = Point2D(
            x_m=houseward[0] * forward_m + lateral[0] * lateral_m,
            y_m=houseward[1] * forward_m + lateral[1] * lateral_m,
        )
        yaw_rad = bidirectional_yaw(
            route_heading_rad
            + random.uniform(
                -_MAXIMUM_SPAWN_YAW_JITTER_RAD,
                _MAXIMUM_SPAWN_YAW_JITTER_RAD,
            )
        )
        qualified = _qualified_frontage_spawn(
            position,
            yaw_rad,
            stay_region,
            no_go_regions,
            terrain_height_at,
            object_bounds,
            allow_generated_ground_support=not require_heightfield_support,
        )
        if qualified is None:
            continue
        state, wheel_gaps_m, sampled_heights_m, support_margin_m = qualified
        selection = FrontageSpawnSelection(
            position=position,
            initial_state=state,
            wheel_support_gaps_m=wheel_gaps_m,
            sampled_heights_m=sampled_heights_m,
            support_margin_m=support_margin_m,
            sampling_seed=sampling_seed,
            front_route=route_for_spawn(position),
        )
        if selection.front_route.executable:
            return selection
        if fallback is None:
            fallback = selection
        if not require_executable_front_route:
            return selection
    if fallback is not None and not require_executable_front_route:
        return fallback
    raise ValueError("O5_FRONTAGE_SPAWN_SAMPLE_EXHAUSTED")


def _sampling_seed(scene_seed: int) -> int:
    digest = sha256(f"{_SPAWN_SEED_DERIVATION_REVISION}:{scene_seed}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def _frontage_sampling_frame(
    by_id: dict[str, SceneObject],
    stay_region: Polygon2D,
    path: BoxGeometry,
    approach_poses: tuple[WindowApproachPose, ...],
) -> tuple[
    tuple[float, float],
    tuple[float, float],
    float,
    float,
    float,
]:
    road = _box(by_id, "site.road")
    door_item = by_id.get("house.door.front")
    door = _box_geometry(door_item) if door_item is not None else path
    delta_x_m = door.center_x_m - road.center_x_m
    delta_y_m = door.center_y_m - road.center_y_m
    distance_m = hypot(delta_x_m, delta_y_m)
    if distance_m <= 1.0e-9:
        raise ValueError("O5_FRONTAGE_FRAME_DEGENERATE")
    houseward = (delta_x_m / distance_m, delta_y_m / distance_m)
    lateral = (-houseward[1], houseward[0])
    stay_forward = tuple(_project(point, houseward) for point in stay_region.vertices)
    minimum_forward_m = (
        min(stay_forward) + SWEPT_BOUNDARY_CLEARANCE_M + _SPAWN_STREET_SETBACK_M
    )
    maximum_forward_m = (
        min(_project(item.position, houseward) for item in approach_poses)
        - SWEPT_BOUNDARY_CLEARANCE_M
    )
    if maximum_forward_m <= minimum_forward_m:
        raise ValueError("O5_FRONTAGE_SAMPLING_REGION_EMPTY")
    center_lateral_m = _project(
        Point2D(x_m=path.center_x_m, y_m=path.center_y_m), lateral
    )
    return (
        houseward,
        lateral,
        minimum_forward_m,
        maximum_forward_m,
        center_lateral_m,
    )


def _qualified_frontage_spawn(
    spawn: Point2D,
    yaw_rad: float,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    allow_generated_ground_support: bool,
) -> (
    tuple[
        RobotInitialState,
        tuple[float, float, float, float],
        tuple[float, ...],
        float,
    ]
    | None
):
    footprint = chassis_footprint(spawn, yaw_rad)
    if not all(point_in_polygon(point, stay_region) for point in footprint):
        return None
    if any(
        any(point_in_polygon(point, region) for point in footprint)
        for region in no_go_regions
    ):
        return None
    support_margin_m = (
        point_region_clearance(spawn, stay_region, no_go_regions)
        - RESET_ENVELOPE_RADIUS_M
    )
    if support_margin_m + 1.0e-9 < BOUNDARY_MARGIN_M:
        return None
    if _spawn_static_overlap_ids(
        spawn,
        yaw_rad,
        object_bounds,
    ):
        return None
    sampled_heights_m = _wheel_support_heights(
        spawn,
        terrain_height_at,
        object_bounds,
        yaw_rad=yaw_rad,
        include_generated_ground=allow_generated_ground_support,
    )
    if max(sampled_heights_m) - min(sampled_heights_m) > (
        _MAXIMUM_SPAWN_HEIGHT_VARIATION_M
    ):
        return None
    quaternion_xyzw, chassis_center_z_m, wheel_gaps_m = terrain_aligned_reset(
        sampled_heights_m, yaw_rad=yaw_rad
    )
    if max(wheel_gaps_m) > _MAXIMUM_WHEEL_SUPPORT_GAP_M:
        return None
    roll_rad, pitch_rad = roll_pitch(quaternion_xyzw)
    support_uncertainty_m = max(wheel_gaps_m)
    if (
        abs(roll_rad) + atan(support_uncertainty_m / WHEEL_TRACK_M)
        > _MAXIMUM_PREFLIGHT_ROLL_RAD
        or abs(pitch_rad) + atan(support_uncertainty_m / WHEELBASE_M)
        > _MAXIMUM_PREFLIGHT_PITCH_RAD
    ):
        return None
    state = _robot_initial_state(
        spawn,
        quaternion_xyzw=quaternion_xyzw,
        chassis_center_z_m=chassis_center_z_m,
    )
    return state, wheel_gaps_m, sampled_heights_m, support_margin_m


def _project(point: Point2D, axis: tuple[float, float]) -> float:
    return point.x_m * axis[0] + point.y_m * axis[1]


def _robot_initial_state(
    spawn: Point2D,
    *,
    quaternion_xyzw: tuple[float, float, float, float],
    chassis_center_z_m: float,
) -> RobotInitialState:
    return RobotInitialState(
        robot_revision=ROBOT_REVISION,
        position_site_m=Vec3(
            x_m=spawn.x_m,
            y_m=spawn.y_m,
            z_m=chassis_center_z_m,
        ),
        quaternion_xyzw=quaternion_xyzw,
        base_linear_velocity_m_s=(0.0, 0.0, 0.0),
        base_angular_velocity_rad_s=(0.0, 0.0, 0.0),
        actuator_positions={
            "mast.yaw": MOBILITY_HOLD_YAW_RAD,
            "mast.elevation": MOBILITY_HOLD_ELEVATION_RAD,
            "mast.extension": MOBILITY_HOLD_EXTENSION_M,
            "stabilizer.left": 0.0,
            "stabilizer.right": 0.0,
            "camera.elevated.extension": 0.0,
        },
        mode=InitialRobotMode.CHASSIS_TRAVEL,
    )


def _wheel_support_heights(
    spawn: Point2D,
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    yaw_rad: float,
    include_generated_ground: bool,
) -> tuple[float, ...]:
    return tuple(
        _ground_support_height_at(
            point,
            terrain_height_at,
            object_bounds,
            include_generated_ground=include_generated_ground,
        )
        for point in wheel_support_points(spawn, yaw_rad)
    )


def _ground_support_height_at(
    point: Point2D,
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    include_generated_ground: bool,
) -> float:
    heights_m = [
        float(terrain_height_at(point.x_m, point.y_m))  # type: ignore[operator]
    ]
    if include_generated_ground:
        heights_m.extend(
            bounds.maximum.z_m
            for item, bounds in object_bounds
            if _is_ground_support(item)
            and bounds.minimum.x_m <= point.x_m <= bounds.maximum.x_m
            and bounds.minimum.y_m <= point.y_m <= bounds.maximum.y_m
        )
    return max(heights_m)


def _is_ground_support(item: SceneObject) -> bool:
    return "traversable" in item.tags or "front-lawn" in item.tags


def _spawn_static_overlap_ids(
    spawn: Point2D,
    yaw_rad: float,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
) -> tuple[str, ...]:
    footprint = chassis_footprint(spawn, yaw_rad)
    minimum_x_m = min(point.x_m for point in footprint) - _SPAWN_COLLIDER_CLEARANCE_M
    maximum_x_m = max(point.x_m for point in footprint) + _SPAWN_COLLIDER_CLEARANCE_M
    minimum_y_m = min(point.y_m for point in footprint) - _SPAWN_COLLIDER_CLEARANCE_M
    maximum_y_m = max(point.y_m for point in footprint) + _SPAWN_COLLIDER_CLEARANCE_M
    return tuple(
        item.semantic_id
        for item, bounds in object_bounds
        if item.interaction_role is InteractionRole.STATIC_COLLIDABLE
        # Terrain-bound hardscape and lawn identifiers resolve to the one
        # native Genesis heightfield rather than separate protruding rigid
        # bodies. They provide optional neutral support heights, but can never
        # be counted as static obstacles to the same spawn footprint.
        and not _is_ground_support(item)
        and bounds.maximum.x_m > minimum_x_m
        and bounds.minimum.x_m < maximum_x_m
        and bounds.maximum.y_m > minimum_y_m
        and bounds.minimum.y_m < maximum_y_m
    )


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    return _box_geometry(by_id[semantic_id])


def _box_geometry(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O5_O6_ACCESS_REQUIRES_BOX:{item.semantic_id}")
    return item.geometry
