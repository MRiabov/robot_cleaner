"""Compile robot-bound O5/O6 spawn and access truth from neutral geometry."""

from __future__ import annotations

from math import atan, atan2, ceil, cos, sin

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
    SpawnQualificationMethod,
)
from robot_cleaner.domain.residential_openings import ResidentialPaneSurface
from robot_cleaner.domain.scene_geometry import Vec3
from robot_cleaner.simulation.environment.site.residential.access_geometry import (
    point_in_polygon,
    point_region_clearance,
    route_centerline_is_valid,
    route_region_clearance,
)

ACCESS_CONTRACT_REVISION = "m8-o5-o6-access-v3"
ROBOT_REVISION = "m3-r1-articulated-robot-v1"
_CHASSIS_WIDTH_M = 0.74
_CHASSIS_LENGTH_M = 0.92
# The articulated URDF root is the chassis centre. Its wheel centres are 0.055 m
# below that root and use 0.10 m radii, so 0.155 m places the wheel bottoms at
# the support datum used by the M3 rigid locomotion evaluators.
_CHASSIS_CENTER_HEIGHT_M = 0.155
_BOUNDARY_MARGIN_M = 0.12
# This bounds the end-to-end support change to approximately the same ten-degree
# attitude envelope exercised by the articulated M3 wheel qualification. Exact
# O1 terrain may require moving off the neutral planner's preferred point; the
# compiler searches the declared driveway rather than silently lifting the robot.
_MAXIMUM_SPAWN_HEIGHT_VARIATION_M = 0.17
_SPAWN_SEARCH_STEP_M = 0.25
_RESET_ENVELOPE_RADIUS_M = max(_CHASSIS_WIDTH_M, _CHASSIS_LENGTH_M) / 2.0
_ROUTE_ENVELOPE_RADIUS_M = _CHASSIS_WIDTH_M / 2.0
_SWEPT_BOUNDARY_CLEARANCE_M = _RESET_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M


def compile_scene_access(
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    approach_surfaces: tuple[ResidentialPaneSurface, ...],
    *,
    house_translation: Point2D,
    terrain_height_at: object,
) -> tuple[Point2D, tuple[WindowApproachPose, ...], ResidentialAccessPlan]:
    """Build scene poses and their robot-bound access plan as one contract."""
    safe_pose = Point2D(
        x_m=2.0 + house_translation.x_m,
        y_m=max(
            2.0 + house_translation.y_m,
            min(point.y_m for point in stay_region.vertices)
            + _SWEPT_BOUNDARY_CLEARANCE_M,
        ),
    )
    approaches = tuple(
        WindowApproachPose(
            window_id=surface.window_id,
            position=_bounded_approach_position(surface, stay_region),
            heading_rad=atan2(
                -surface.approach_vector.y_m,
                -surface.approach_vector.x_m,
            ),
        )
        for surface in approach_surfaces
    )
    return (
        safe_pose,
        approaches,
        compile_residential_access_plan(
            objects,
            stay_region,
            no_go_regions,
            safe_pose,
            approaches,
            terrain_height_at=terrain_height_at,
        ),
    )


def compile_residential_access_plan(
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    safe_completion_pose: Point2D,
    approach_poses: tuple[WindowApproachPose, ...],
    *,
    terrain_height_at: object,
) -> ResidentialAccessPlan:
    """Derive the deterministic default spawn plus front and rear route outcomes."""
    by_id = {item.semantic_id: item for item in objects}
    path = _box(by_id, "terrain.entrance-path")
    driveway = by_id.get("terrain.driveway")
    driveway_geometry = _box_geometry(driveway) if driveway is not None else None
    stay_minimum_y_m = min(point.y_m for point in stay_region.vertices)
    support = (
        driveway_geometry
        if driveway_geometry is not None
        and driveway_geometry.world_bounds.maximum.y_m - stay_minimum_y_m
        >= _CHASSIS_WIDTH_M + 2.0 * _BOUNDARY_MARGIN_M
        else None
    )
    spawn_xy = Point2D(
        x_m=(support.center_x_m if support is not None else safe_completion_pose.x_m),
        y_m=(
            max(
                support.world_bounds.minimum.y_m + _SWEPT_BOUNDARY_CLEARANCE_M,
                min(
                    safe_completion_pose.y_m,
                    support.world_bounds.maximum.y_m
                    - _CHASSIS_WIDTH_M / 2.0
                    - _BOUNDARY_MARGIN_M,
                ),
            )
            if support is not None
            else safe_completion_pose.y_m
        ),
    )
    height_at = terrain_height_at
    sampled_heights_m = _spawn_support_heights(spawn_xy, height_at)
    height_variation_m = max(sampled_heights_m) - min(sampled_heights_m)
    obstacle_ids = _spawn_obstacle_ids(
        spawn_xy, objects, support, max(sampled_heights_m)
    )
    if height_variation_m > _MAXIMUM_SPAWN_HEIGHT_VARIATION_M or obstacle_ids:
        alternative = (
            _stable_support_spawn(
                support,
                spawn_xy,
                stay_region,
                no_go_regions,
                height_at,
                objects,
            )
            if support is not None
            else None
        )
        if alternative is None:
            alternative = _stable_task_region_spawn(
                safe_completion_pose,
                stay_region,
                no_go_regions,
                height_at,
                objects,
            )
            if alternative is not None:
                support = None
        if alternative is not None:
            spawn_xy, sampled_heights_m = alternative
            height_variation_m = max(sampled_heights_m) - min(sampled_heights_m)
            obstacle_ids = _spawn_obstacle_ids(
                spawn_xy, objects, support, max(sampled_heights_m)
            )
    footprint = _spawn_footprint(spawn_xy)
    if not all(point_in_polygon(point, stay_region) for point in footprint):
        raise ValueError("O5_DEFAULT_SPAWN_OUTSIDE_STAY_REGION")
    if any(
        any(point_in_polygon(point, region) for point in footprint)
        for region in no_go_regions
    ):
        raise ValueError("O5_DEFAULT_SPAWN_INTERSECTS_NO_GO_REGION")
    support_margin_m = (
        min(
            spawn_xy.x_m - support.world_bounds.minimum.x_m - _CHASSIS_LENGTH_M / 2.0,
            support.world_bounds.maximum.x_m - spawn_xy.x_m - _CHASSIS_LENGTH_M / 2.0,
            spawn_xy.y_m - support.world_bounds.minimum.y_m - _CHASSIS_WIDTH_M / 2.0,
            support.world_bounds.maximum.y_m - spawn_xy.y_m - _CHASSIS_WIDTH_M / 2.0,
        )
        if support is not None
        else point_region_clearance(spawn_xy, stay_region, no_go_regions)
        - _RESET_ENVELOPE_RADIUS_M
    )
    if support_margin_m + 1.0e-9 < _BOUNDARY_MARGIN_M:
        raise ValueError("O5_DEFAULT_SPAWN_INSUFFICIENT_SUPPORT_MARGIN")
    if height_variation_m > _MAXIMUM_SPAWN_HEIGHT_VARIATION_M:
        raise ValueError("O5_DEFAULT_SPAWN_UNSTABLE_TERRAIN_VARIATION")
    if obstacle_ids:
        raise ValueError(
            f"O5_DEFAULT_SPAWN_UNINTENDED_CONTACT:{','.join(obstacle_ids)}"
        )
    reset_quaternion_xyzw, chassis_center_z_m = _terrain_aligned_reset(
        spawn_xy, sampled_heights_m
    )
    state = RobotInitialState(
        robot_revision=ROBOT_REVISION,
        position_site_m=Vec3(
            x_m=spawn_xy.x_m,
            y_m=spawn_xy.y_m,
            z_m=chassis_center_z_m,
        ),
        quaternion_xyzw=reset_quaternion_xyzw,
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
    candidate_id = "spawn.front.default"
    front_route = _front_route(
        candidate_id,
        spawn_xy,
        path,
        approach_poses,
        safe_completion_pose,
        stay_region,
        no_go_regions,
    )
    rear_route = _rear_route(
        candidate_id,
        spawn_xy,
        by_id,
        stay_region,
        no_go_regions,
        safe_completion_pose,
    )
    support_id = (
        "terrain.driveway" if support is not None else "terrain.site.heightfield"
    )
    site_clearance_m = point_region_clearance(spawn_xy, stay_region, no_go_regions)
    if site_clearance_m < _RESET_ENVELOPE_RADIUS_M:
        raise ValueError("O5_DEFAULT_SPAWN_INSUFFICIENT_BOUNDARY_CLEARANCE")
    evidence = tuple(
        SpawnQualificationEvidence(
            check=check,
            method=SpawnQualificationMethod.DETERMINISTIC_SCENE_PREFLIGHT,
            passed=True,
            involved_ids=_spawn_evidence_ids(check, support_id),
            minimum_clearance_m=_spawn_check_clearance(
                check,
                support_margin_m=support_margin_m,
                site_clearance_m=site_clearance_m - _RESET_ENVELOPE_RADIUS_M,
                route_clearance_m=front_route.minimum_clearance_m,
            ),
            support_margin_m=(
                support_margin_m
                if check
                in {SpawnQualificationCheck.SUPPORT, SpawnQualificationCheck.STABILITY}
                else None
            ),
            maximum_height_variation_m=(
                height_variation_m
                if check is SpawnQualificationCheck.STABILITY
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
    return ResidentialAccessPlan(
        contract_revision=ACCESS_CONTRACT_REVISION,
        robot_revision=ROBOT_REVISION,
        spawn_candidates=(spawn,),
        default_spawn_candidate_id=candidate_id,
        routes=(front_route, rear_route),
    )


def _stable_support_spawn(
    support: BoxGeometry,
    preferred: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    terrain_height_at: object,
    objects: tuple[SceneObject, ...],
) -> tuple[Point2D, tuple[float, ...]] | None:
    """Choose the nearest deterministic stable pose on the declared support."""
    bounds = support.world_bounds
    minimum_x_m = bounds.minimum.x_m + _CHASSIS_LENGTH_M / 2.0 + _BOUNDARY_MARGIN_M
    maximum_x_m = bounds.maximum.x_m - _CHASSIS_LENGTH_M / 2.0 - _BOUNDARY_MARGIN_M
    minimum_y_m = bounds.minimum.y_m + _CHASSIS_WIDTH_M / 2.0 + _BOUNDARY_MARGIN_M
    maximum_y_m = bounds.maximum.y_m - _CHASSIS_WIDTH_M / 2.0 - _BOUNDARY_MARGIN_M
    if minimum_x_m > maximum_x_m or minimum_y_m > maximum_y_m:
        return None
    candidates = tuple(
        Point2D(x_m=x_m, y_m=y_m)
        for x_m in _bounded_axis_samples(minimum_x_m, maximum_x_m)
        for y_m in _bounded_axis_samples(minimum_y_m, maximum_y_m)
    )
    ordered = sorted(
        candidates,
        key=lambda point: (
            (point.x_m - preferred.x_m) ** 2 + (point.y_m - preferred.y_m) ** 2,
            point.x_m,
            point.y_m,
        ),
    )
    for candidate in ordered:
        footprint = _spawn_footprint(candidate)
        if not all(point_in_polygon(point, stay_region) for point in footprint):
            continue
        if (
            point_region_clearance(candidate, stay_region, no_go_regions)
            - _RESET_ENVELOPE_RADIUS_M
            < _BOUNDARY_MARGIN_M
        ):
            continue
        if any(
            any(point_in_polygon(point, region) for point in footprint)
            for region in no_go_regions
        ):
            continue
        heights = _spawn_support_heights(candidate, terrain_height_at)
        if max(heights) - min(
            heights
        ) <= _MAXIMUM_SPAWN_HEIGHT_VARIATION_M and not _spawn_obstacle_ids(
            candidate, objects, support, max(heights)
        ):
            return candidate, heights
    return None


def _bounded_axis_samples(minimum_m: float, maximum_m: float) -> tuple[float, ...]:
    count = max(1, ceil((maximum_m - minimum_m) / _SPAWN_SEARCH_STEP_M))
    return tuple(
        minimum_m + (maximum_m - minimum_m) * index / count
        for index in range(count + 1)
    )


def _stable_task_region_spawn(
    preferred: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    terrain_height_at: object,
    objects: tuple[SceneObject, ...],
) -> tuple[Point2D, tuple[float, ...]] | None:
    """Find the nearest stable terrain-supported fallback outside fixed obstacles."""
    offsets = tuple(index * _SPAWN_SEARCH_STEP_M for index in range(-12, 13))
    candidates = sorted(
        (
            Point2D(x_m=preferred.x_m + x_offset, y_m=preferred.y_m + y_offset)
            for x_offset in offsets
            for y_offset in offsets
        ),
        key=lambda point: (
            (point.x_m - preferred.x_m) ** 2 + (point.y_m - preferred.y_m) ** 2,
            point.x_m,
            point.y_m,
        ),
    )
    for candidate in candidates:
        footprint = _spawn_footprint(candidate)
        if not all(point_in_polygon(point, stay_region) for point in footprint):
            continue
        if (
            point_region_clearance(candidate, stay_region, no_go_regions)
            - _RESET_ENVELOPE_RADIUS_M
            < _BOUNDARY_MARGIN_M
        ):
            continue
        if any(
            any(point_in_polygon(point, region) for point in footprint)
            for region in no_go_regions
        ):
            continue
        heights = _spawn_support_heights(candidate, terrain_height_at)
        if max(heights) - min(
            heights
        ) <= _MAXIMUM_SPAWN_HEIGHT_VARIATION_M and not _spawn_obstacle_ids(
            candidate, objects, None, max(heights)
        ):
            return candidate, heights
    return None


def _spawn_support_heights(
    spawn: Point2D, terrain_height_at: object
) -> tuple[float, ...]:
    return tuple(
        float(terrain_height_at(point.x_m, point.y_m))  # type: ignore[operator]
        for point in (spawn, *_spawn_footprint(spawn))
    )


def _spawn_obstacle_ids(
    spawn: Point2D,
    objects: tuple[SceneObject, ...],
    support: BoxGeometry | None,
    support_height_m: float,
) -> tuple[str, ...]:
    """Return protruding colliders overlapping the complete neutral-yaw footprint."""
    footprint = _spawn_footprint(spawn)
    minimum_x_m = min(point.x_m for point in footprint) - _BOUNDARY_MARGIN_M
    maximum_x_m = max(point.x_m for point in footprint) + _BOUNDARY_MARGIN_M
    minimum_y_m = min(point.y_m for point in footprint) - _BOUNDARY_MARGIN_M
    maximum_y_m = max(point.y_m for point in footprint) + _BOUNDARY_MARGIN_M
    support_id = "terrain.driveway" if support is not None else None
    obstacle_ids: list[str] = []
    for item in objects:
        if item.semantic_id == support_id or "traversable" in item.tags:
            continue
        bounds = item.geometry.world_bounds
        overlaps = (
            bounds.maximum.x_m > minimum_x_m
            and bounds.minimum.x_m < maximum_x_m
            and bounds.maximum.y_m > minimum_y_m
            and bounds.minimum.y_m < maximum_y_m
        )
        if overlaps and bounds.maximum.z_m > support_height_m + _BOUNDARY_MARGIN_M:
            obstacle_ids.append(item.semantic_id)
    return tuple(sorted(obstacle_ids))


def _terrain_aligned_reset(
    spawn: Point2D, sampled_heights_m: tuple[float, ...]
) -> tuple[tuple[float, float, float, float], float]:
    """Align the URDF local-Z axis to the sampled support plane without penetration."""
    if len(sampled_heights_m) != 5:
        raise ValueError("O5_SPAWN_SUPPORT_SAMPLE_COUNT_INVALID")
    center_height_m, *corner_heights_m = sampled_heights_m
    x_gradient = (
        (corner_heights_m[2] + corner_heights_m[3]) / 2.0
        - (corner_heights_m[0] + corner_heights_m[1]) / 2.0
    ) / _CHASSIS_LENGTH_M
    y_gradient = (
        (corner_heights_m[1] + corner_heights_m[3]) / 2.0
        - (corner_heights_m[0] + corner_heights_m[2]) / 2.0
    ) / _CHASSIS_WIDTH_M
    roll_rad = atan(y_gradient)
    pitch_rad = -atan(x_gradient)
    half_roll = roll_rad / 2.0
    half_pitch = pitch_rad / 2.0
    quaternion_xyzw = (
        sin(half_roll) * cos(half_pitch),
        cos(half_roll) * sin(half_pitch),
        sin(half_roll) * sin(half_pitch),
        cos(half_roll) * cos(half_pitch),
    )
    footprint = _spawn_footprint(spawn)
    support_intercept_m = max(
        height_m
        - x_gradient * (point.x_m - spawn.x_m)
        - y_gradient * (point.y_m - spawn.y_m)
        for point, height_m in zip(footprint, corner_heights_m, strict=True)
    )
    support_intercept_m = max(support_intercept_m, center_height_m)
    vertical_root_offset_m = _CHASSIS_CENTER_HEIGHT_M / (cos(roll_rad) * cos(pitch_rad))
    return quaternion_xyzw, support_intercept_m + vertical_root_offset_m


def _front_route(
    candidate_id: str,
    spawn: Point2D,
    path: BoxGeometry,
    approaches: tuple[WindowApproachPose, ...],
    safe_pose: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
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
    if not route_centerline_is_valid(points, stay_region, no_go_regions):
        raise ValueError("O5_FRONT_ROUTE_OUTSIDE_STAY_REGION")
    route_clearance_m = (
        route_region_clearance(points, stay_region, no_go_regions)
        - _ROUTE_ENVELOPE_RADIUS_M
    )
    if route_clearance_m + 1.0e-9 < _BOUNDARY_MARGIN_M:
        raise ValueError("O5_FRONT_ROUTE_INSUFFICIENT_SWEPT_CLEARANCE")
    return ResidentialAccessRoute(
        route_id="route.front.nominal",
        start_spawn_candidate_id=candidate_id,
        points=points,
        approach_window_ids=tuple(item.window_id for item in selected),
        safe_completion_pose_included=True,
        minimum_clearance_m=route_clearance_m,
        mode=AccessRouteMode.FORWARD,
        reason=AccessRouteReason.VALID,
        executable=True,
    )


def _rear_route(
    candidate_id: str,
    spawn: Point2D,
    by_id: dict[str, SceneObject],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    safe_pose: Point2D,
) -> ResidentialAccessRoute:
    house = _box(by_id, "house.main")
    rear_ground = _box(by_id, "garden.rear-ground")
    passage = _box(by_id, "access.side-passage")
    protrusion = by_id.get("access.side-passage.protrusion")
    split_level = by_id.get("access.side-passage.split-level-step")
    passage_width_m = passage.size_x_m
    passage_x_m = passage.center_x_m
    deliberate_blocker = False
    if protrusion is not None:
        protrusion_geometry = _box_geometry(protrusion)
        passage_width_m = max(passage_width_m - protrusion_geometry.size_x_m, 0.0)
        deliberate_blocker = "deliberate-blocker" in protrusion.tags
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
    region_valid = route_centerline_is_valid(points, stay_region, no_go_regions)
    region_clearance_m = max(
        route_region_clearance(points, stay_region, no_go_regions)
        - _ROUTE_ENVELOPE_RADIUS_M,
        0.0,
    )
    minimum_clearance_m = min(clearance_m, region_clearance_m)
    executable = (
        region_valid
        and region_clearance_m + 1.0e-9 >= _BOUNDARY_MARGIN_M
        and not deliberate_blocker
        and split_level is None
        and passage_width_m >= _CHASSIS_WIDTH_M + 0.1
    )
    if split_level is not None:
        mode = AccessRouteMode.BLOCKED
        reason = AccessRouteReason.SPLIT_LEVEL_BLOCKED
    elif not executable:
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
        minimum_clearance_m=minimum_clearance_m,
        mode=mode,
        reason=reason,
        executable=executable,
    )


def _spawn_evidence_ids(
    check: SpawnQualificationCheck, support_id: str
) -> tuple[str, ...]:
    support_ids = (
        (support_id,)
        if support_id == "terrain.site.heightfield"
        else (support_id, "terrain.site.heightfield")
    )
    return {
        SpawnQualificationCheck.ROBOT_REVISION: (ROBOT_REVISION,),
        SpawnQualificationCheck.RESET_STATE: ("spawn.front.default",),
        SpawnQualificationCheck.SUPPORT: support_ids,
        SpawnQualificationCheck.STABILITY: (support_id, ROBOT_REVISION),
        SpawnQualificationCheck.UNINTENDED_CONTACT: (support_id, ROBOT_REVISION),
        SpawnQualificationCheck.SITE_BOUNDARY: ("customer.stay-region",),
        SpawnQualificationCheck.ROUTE: ("route.front.nominal",),
        SpawnQualificationCheck.RETREAT: ("route.front.nominal", "safe.completion"),
    }[check]


def _bounded_approach_position(
    surface: ResidentialPaneSurface,
    stay_region: Polygon2D,
) -> Point2D:
    """Keep a chassis approach centre inside the customer route envelope."""
    clearance_m = _ROUTE_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M
    minimum_x_m = min(point.x_m for point in stay_region.vertices) + clearance_m
    maximum_x_m = max(point.x_m for point in stay_region.vertices) - clearance_m
    minimum_y_m = min(point.y_m for point in stay_region.vertices) + clearance_m
    maximum_y_m = max(point.y_m for point in stay_region.vertices) - clearance_m
    target_x_m = (
        surface.boundary.transform.translation.x_m + 1.5 * surface.approach_vector.x_m
    )
    target_y_m = (
        surface.boundary.transform.translation.y_m + 1.5 * surface.approach_vector.y_m
    )
    return Point2D(
        x_m=min(maximum_x_m, max(minimum_x_m, target_x_m)),
        y_m=min(maximum_y_m, max(minimum_y_m, target_y_m)),
    )


def _spawn_check_clearance(
    check: SpawnQualificationCheck,
    *,
    support_margin_m: float,
    site_clearance_m: float,
    route_clearance_m: float,
) -> float | None:
    if check in {SpawnQualificationCheck.SUPPORT, SpawnQualificationCheck.STABILITY}:
        return support_margin_m
    if check in {
        SpawnQualificationCheck.UNINTENDED_CONTACT,
        SpawnQualificationCheck.SITE_BOUNDARY,
    }:
        return site_clearance_m
    if check in {SpawnQualificationCheck.ROUTE, SpawnQualificationCheck.RETREAT}:
        return route_clearance_m
    return None


def _spawn_footprint(center: Point2D) -> tuple[Point2D, ...]:
    """Return the complete axis-aligned chassis footprint at neutral reset yaw."""
    return tuple(
        Point2D(x_m=center.x_m + x_offset, y_m=center.y_m + y_offset)
        for x_offset in (-_CHASSIS_LENGTH_M / 2.0, _CHASSIS_LENGTH_M / 2.0)
        for y_offset in (-_CHASSIS_WIDTH_M / 2.0, _CHASSIS_WIDTH_M / 2.0)
    )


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
