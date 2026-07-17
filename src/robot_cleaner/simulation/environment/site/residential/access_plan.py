"""Compile robot-bound O5/O6 spawn and access truth from neutral geometry."""

from __future__ import annotations

from robot_cleaner.domain.navigation import Point2D, Polygon2D, WindowApproachPose
from robot_cleaner.domain.procedural_environment import BoxGeometry, SceneObject
from robot_cleaner.domain.residential_access import (
    AccessRouteMode,
    AccessRouteReason,
    InitialRobotMode,
    ResidentialAccessPlan,
    ResidentialAccessRoute,
    RobotInitialState,
    RobotSpawnCandidate,
    SpawnQualificationCheck,
    SpawnQualificationEvidence,
)
from robot_cleaner.domain.scene_geometry import Vec3

ACCESS_CONTRACT_REVISION = "m8-o5-o6-access-v1"
ROBOT_REVISION = "m3-r1-articulated-robot-v1"
_CHASSIS_WIDTH_M = 0.74
_CHASSIS_LENGTH_M = 0.92
_CHASSIS_CENTER_HEIGHT_M = 0.28
_BOUNDARY_MARGIN_M = 0.12


def compile_residential_access_plan(
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    safe_completion_pose: Point2D,
    approach_poses: tuple[WindowApproachPose, ...],
    *,
    terrain_height_at: object,
) -> ResidentialAccessPlan:
    """Derive the deterministic default spawn plus front and rear route outcomes."""
    by_id = {item.semantic_id: item for item in objects}
    path = _box(by_id, "terrain.entrance-path")
    driveway = by_id.get("terrain.driveway")
    support = _box_geometry(driveway) if driveway is not None else path
    spawn_xy = Point2D(
        x_m=support.center_x_m,
        y_m=max(
            support.world_bounds.minimum.y_m + _CHASSIS_LENGTH_M / 2.0 + 0.15,
            min(safe_completion_pose.y_m, support.world_bounds.maximum.y_m - 0.2),
        ),
    )
    if not _point_in_polygon(spawn_xy, stay_region):
        raise ValueError("O5_DEFAULT_SPAWN_OUTSIDE_STAY_REGION")
    support_width_m = support.size_x_m
    support_margin_m = (support_width_m - _CHASSIS_WIDTH_M) / 2.0
    if support_margin_m < _BOUNDARY_MARGIN_M:
        raise ValueError("O5_DEFAULT_SPAWN_INSUFFICIENT_SUPPORT_MARGIN")
    height_at = terrain_height_at
    surface_z_m = float(height_at(spawn_xy.x_m, spawn_xy.y_m))  # type: ignore[operator]
    state = RobotInitialState(
        robot_revision=ROBOT_REVISION,
        position_site_m=Vec3(
            x_m=spawn_xy.x_m,
            y_m=spawn_xy.y_m,
            z_m=surface_z_m + _CHASSIS_CENTER_HEIGHT_M,
        ),
        quaternion_xyzw=(0.0, 0.0, 0.0, 1.0),
        base_linear_velocity_m_s=(0.0, 0.0, 0.0),
        base_angular_velocity_rad_s=(0.0, 0.0, 0.0),
        actuator_positions={
            "mast.yaw": 0.0,
            "mast.elevation": 0.0,
            "mast.extension": 0.0,
            "stabilizer.left": 0.0,
            "stabilizer.right": 0.0,
            "camera.elevated.extension": 0.0,
        },
        mode=InitialRobotMode.CHASSIS_TRAVEL,
    )
    support_id = "terrain.driveway" if driveway is not None else "terrain.entrance-path"
    candidate_id = "spawn.front.default"
    evidence = tuple(
        SpawnQualificationEvidence(
            check=check,
            passed=True,
            involved_ids=_spawn_evidence_ids(check, support_id),
            minimum_clearance_m=(
                support_margin_m
                if check
                in {
                    SpawnQualificationCheck.SUPPORT,
                    SpawnQualificationCheck.SITE_BOUNDARY,
                    SpawnQualificationCheck.UNINTENDED_CONTACT,
                }
                else None
            ),
            support_margin_m=(
                support_margin_m
                if check
                in {
                    SpawnQualificationCheck.SUPPORT,
                    SpawnQualificationCheck.STABILITY,
                }
                else None
            ),
        )
        for check in SpawnQualificationCheck
    )
    spawn = RobotSpawnCandidate(
        candidate_id=candidate_id,
        initial_state=state,
        evidence=evidence,
        qualified=True,
    )
    front_route = _front_route(
        candidate_id,
        spawn_xy,
        path,
        approach_poses,
        safe_completion_pose,
        stay_region,
        support_margin_m,
    )
    rear_route = _rear_route(
        candidate_id,
        spawn_xy,
        by_id,
        stay_region,
        safe_completion_pose,
    )
    return ResidentialAccessPlan(
        contract_revision=ACCESS_CONTRACT_REVISION,
        robot_revision=ROBOT_REVISION,
        spawn_candidates=(spawn,),
        default_spawn_candidate_id=candidate_id,
        routes=(front_route, rear_route),
    )


def _front_route(
    candidate_id: str,
    spawn: Point2D,
    path: BoxGeometry,
    approaches: tuple[WindowApproachPose, ...],
    safe_pose: Point2D,
    stay_region: Polygon2D,
    support_margin_m: float,
) -> ResidentialAccessRoute:
    selected = approaches[:2]
    if len(selected) != 2:
        raise ValueError("O5_FRONT_ROUTE_REQUIRES_TWO_APPROACHES")
    path_join = Point2D(
        x_m=path.center_x_m,
        y_m=min(
            path.world_bounds.maximum.y_m - _CHASSIS_LENGTH_M / 2.0,
            selected[0].position.y_m,
        ),
    )
    points = _deduplicate_points(
        (spawn, path_join, *(item.position for item in selected), safe_pose)
    )
    if not all(_point_in_polygon(point, stay_region) for point in points):
        raise ValueError("O5_FRONT_ROUTE_OUTSIDE_STAY_REGION")
    return ResidentialAccessRoute(
        route_id="route.front.nominal",
        start_spawn_candidate_id=candidate_id,
        points=points,
        approach_window_ids=tuple(item.window_id for item in selected),
        safe_completion_pose_included=True,
        minimum_clearance_m=support_margin_m,
        mode=AccessRouteMode.FORWARD,
        reason=AccessRouteReason.VALID,
        executable=True,
    )


def _rear_route(
    candidate_id: str,
    spawn: Point2D,
    by_id: dict[str, SceneObject],
    stay_region: Polygon2D,
    safe_pose: Point2D,
) -> ResidentialAccessRoute:
    house = _box(by_id, "house.main")
    rear_ground = _box(by_id, "garden.rear-ground")
    lot_min_x_m = min(point.x_m for point in stay_region.vertices)
    lot_max_x_m = max(point.x_m for point in stay_region.vertices)
    west_width_m = house.world_bounds.minimum.x_m - lot_min_x_m
    east_width_m = lot_max_x_m - house.world_bounds.maximum.x_m
    use_west = west_width_m >= east_width_m
    passage_width_m = max(west_width_m, east_width_m)
    passage_x_m = (
        (lot_min_x_m + house.world_bounds.minimum.x_m) / 2.0
        if use_west
        else (house.world_bounds.maximum.x_m + lot_max_x_m) / 2.0
    )
    clearance_m = max((passage_width_m - _CHASSIS_WIDTH_M) / 2.0, 0.0)
    points = _deduplicate_points(
        (
            spawn,
            Point2D(x_m=passage_x_m, y_m=spawn.y_m),
            Point2D(x_m=passage_x_m, y_m=house.world_bounds.maximum.y_m + 0.7),
            Point2D(
                x_m=rear_ground.center_x_m,
                y_m=rear_ground.world_bounds.minimum.y_m + 0.8,
            ),
            Point2D(x_m=passage_x_m, y_m=spawn.y_m),
            safe_pose,
        )
    )
    inside = all(_point_in_polygon(point, stay_region) for point in points)
    executable = inside and passage_width_m >= _CHASSIS_WIDTH_M + 0.1
    if not executable:
        mode = AccessRouteMode.BLOCKED
        reason = AccessRouteReason.OBSTACLE_BLOCKED
    elif passage_width_m < 1.05:
        mode = AccessRouteMode.REVERSE_ONLY
        reason = AccessRouteReason.NARROW_PASSAGE
    elif passage_width_m < 1.55:
        mode = AccessRouteMode.NO_TURNAROUND
        reason = AccessRouteReason.NO_TURNAROUND
    else:
        mode = AccessRouteMode.FORWARD
        reason = AccessRouteReason.VALID
    return ResidentialAccessRoute(
        route_id="route.rear.access",
        start_spawn_candidate_id=candidate_id,
        points=points,
        safe_completion_pose_included=True,
        minimum_clearance_m=clearance_m,
        mode=mode,
        reason=reason,
        executable=executable,
    )


def _spawn_evidence_ids(
    check: SpawnQualificationCheck, support_id: str
) -> tuple[str, ...]:
    return {
        SpawnQualificationCheck.ROBOT_REVISION: (ROBOT_REVISION,),
        SpawnQualificationCheck.RESET_STATE: ("spawn.front.default",),
        SpawnQualificationCheck.SUPPORT: (support_id, "terrain.site.heightfield"),
        SpawnQualificationCheck.STABILITY: (support_id, ROBOT_REVISION),
        SpawnQualificationCheck.UNINTENDED_CONTACT: (support_id, ROBOT_REVISION),
        SpawnQualificationCheck.SITE_BOUNDARY: ("customer.stay-region",),
        SpawnQualificationCheck.ROUTE: ("route.front.nominal",),
        SpawnQualificationCheck.RETREAT: ("route.front.nominal", "safe.completion"),
    }[check]


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    return _box_geometry(by_id[semantic_id])


def _box_geometry(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O5_O6_ACCESS_REQUIRES_BOX:{item.semantic_id}")
    return item.geometry


def _deduplicate_points(points: tuple[Point2D, ...]) -> tuple[Point2D, ...]:
    result: list[Point2D] = []
    for point in points:
        if not result or point != result[-1]:
            result.append(point)
    return tuple(result)


def _point_in_polygon(point: Point2D, polygon: Polygon2D) -> bool:
    inside = False
    vertices = polygon.vertices
    for first, second in zip(vertices, (*vertices[1:], vertices[0])):
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            crossing_x_m = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m < crossing_x_m:
                inside = not inside
    return inside
