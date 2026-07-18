"""Compile robot-bound O5/O6 spawn and access truth from neutral geometry."""

from __future__ import annotations

from math import atan, atan2, ceil, cos, sin

from robot_cleaner.domain.navigation import Point2D, Polygon2D, WindowApproachPose
from robot_cleaner.domain.procedural_environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
    SceneObjectKind,
)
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
from robot_cleaner.domain.scene_geometry import Bounds3D, Vec3
from robot_cleaner.simulation.environment.site.residential.access_geometry import (
    point_in_polygon,
    point_region_clearance,
    polygon_bounds,
    route_centerline_is_valid,
    route_region_clearance,
)
from robot_cleaner.simulation.environment.site.residential.route_planning import (
    plan_clear_route,
)

ACCESS_CONTRACT_REVISION = "m8-o5-o6-access-v4"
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
_ROUTE_OBSTACLE_CLEARANCE_M = _ROUTE_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M + 0.02
_APPROACH_LATERAL_OFFSETS_M = (
    0.0,
    -0.25,
    0.25,
    -0.5,
    0.5,
    -0.75,
    0.75,
    -1.0,
    1.0,
    -1.25,
    1.25,
    -1.5,
    1.5,
    -1.75,
    1.75,
)
_TRAVERSABLE_ROUTE_KINDS = frozenset(
    {
        SceneObjectKind.TERRAIN,
        SceneObjectKind.DRIVEWAY,
        SceneObjectKind.PATH,
        SceneObjectKind.LAWN,
        SceneObjectKind.SOIL_BED,
        SceneObjectKind.PATIO,
        SceneObjectKind.GRAVEL,
        SceneObjectKind.ROAD,
        SceneObjectKind.FOOTPATH,
        SceneObjectKind.DRAIN,
    }
)
_CHASSIS_ROUTE_OBSTACLE_KINDS = frozenset(
    {
        SceneObjectKind.HOUSE,
        SceneObjectKind.BAY,
        SceneObjectKind.PORCH,
        SceneObjectKind.EXTENSION,
        SceneObjectKind.WALL,
        SceneObjectKind.FENCE,
        SceneObjectKind.GATE,
        SceneObjectKind.STEP,
        SceneObjectKind.TREE_TRUNK,
        SceneObjectKind.TREE_ROOT,
        SceneObjectKind.VEHICLE,
        SceneObjectKind.SHED,
        SceneObjectKind.GREENHOUSE,
        SceneObjectKind.UTILITY,
        SceneObjectKind.RAILING,
        SceneObjectKind.HEDGE,
        SceneObjectKind.SHRUB,
        SceneObjectKind.PLANTER,
        SceneObjectKind.BICYCLE,
        SceneObjectKind.BIN,
        SceneObjectKind.CLUTTER,
        SceneObjectKind.WATER_EXCLUSION,
        SceneObjectKind.RAISED_BED,
        SceneObjectKind.STORAGE,
        SceneObjectKind.COMPOST,
    }
)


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
    object_bounds = tuple((item, item.geometry.world_bounds) for item in objects)
    safe_pose = Point2D(
        x_m=2.0 + house_translation.x_m,
        y_m=max(
            2.0 + house_translation.y_m,
            min(point.y_m for point in stay_region.vertices)
            + _SWEPT_BOUNDARY_CLEARANCE_M,
        ),
    )
    approach_limit_y_m = (
        max(surface.boundary.transform.translation.y_m for surface in approach_surfaces)
        + _ROUTE_OBSTACLE_CLEARANCE_M
    )
    obstacle_regions = _route_obstacle_regions(
        object_bounds, maximum_y_m=approach_limit_y_m
    )
    stay_minimum_y_m = min(point.y_m for point in stay_region.vertices)
    approach_no_go_regions = (
        *(
            region
            for region in no_go_regions
            if min(point.y_m for point in region.vertices) >= stay_minimum_y_m
            and min(point.y_m for point in region.vertices) <= approach_limit_y_m
        ),
        *(
            region
            for _, region in obstacle_regions
            if min(point.y_m for point in region.vertices) <= approach_limit_y_m
            and max(point.y_m for point in region.vertices) >= stay_minimum_y_m
        ),
    )
    entrance_path = _box(
        {item.semantic_id: item for item in objects}, "terrain.entrance-path"
    )
    approach_route_origin = _path_staging_position(
        entrance_path, stay_region, approach_no_go_regions
    )
    east_entry_access = any(
        item.semantic_id == "house.entry.extension.lower-room.sidewall.east.door-header"
        for item in objects
    )
    ordered_surfaces = (
        tuple(
            sorted(
                approach_surfaces,
                key=lambda surface: (
                    -surface.boundary.transform.translation.x_m,
                    surface.window_id,
                ),
            )
        )
        if east_entry_access
        else approach_surfaces
    )
    approaches: list[WindowApproachPose] = []
    for surface in ordered_surfaces:
        try:
            position = _bounded_approach_position(
                surface,
                stay_region,
                approach_no_go_regions,
                approach_route_origin,
            )
        except ValueError:
            continue
        approaches.append(
            WindowApproachPose(
                window_id=surface.window_id,
                position=position,
                heading_rad=atan2(
                    -surface.approach_vector.y_m,
                    -surface.approach_vector.x_m,
                ),
            )
        )
        if len(approaches) == 2:
            break
    approaches = tuple(approaches)
    if len(approaches) != 2:
        raise ValueError("O5_FRONT_ROUTE_REQUIRES_TWO_APPROACHES")
    plan = compile_residential_access_plan(
        objects,
        stay_region,
        no_go_regions,
        safe_pose,
        approaches,
        terrain_height_at=terrain_height_at,
        object_bounds=object_bounds,
    )
    resolved_safe_pose = next(
        route.points[-1]
        for route in plan.routes
        if route.route_id == "route.front.nominal"
    )
    return resolved_safe_pose, approaches, plan


def compile_residential_access_plan(
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    safe_completion_pose: Point2D,
    approach_poses: tuple[WindowApproachPose, ...],
    *,
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...] | None = None,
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
    if object_bounds is None:
        object_bounds = tuple((item, item.geometry.world_bounds) for item in objects)
    sampled_heights_m = _spawn_support_heights(spawn_xy, height_at)
    height_variation_m = max(sampled_heights_m) - min(sampled_heights_m)
    obstacle_ids = _spawn_obstacle_ids(
        spawn_xy, object_bounds, support, max(sampled_heights_m)
    )
    if height_variation_m > _MAXIMUM_SPAWN_HEIGHT_VARIATION_M or obstacle_ids:
        alternative = (
            _stable_support_spawn(
                support,
                spawn_xy,
                stay_region,
                no_go_regions,
                height_at,
                object_bounds,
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
                object_bounds,
            )
            if alternative is not None:
                support = None
        if alternative is not None:
            spawn_xy, sampled_heights_m = alternative
            height_variation_m = max(sampled_heights_m) - min(sampled_heights_m)
            obstacle_ids = _spawn_obstacle_ids(
                spawn_xy, object_bounds, support, max(sampled_heights_m)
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
    safe_completion_pose = spawn_xy
    front_limit_y_m = (
        max(
            path.world_bounds.maximum.y_m,
            *(item.position.y_m for item in approach_poses),
        )
        + _ROUTE_OBSTACLE_CLEARANCE_M
    )
    obstacle_regions = _route_obstacle_regions(
        object_bounds, maximum_y_m=front_limit_y_m
    )
    front_route = _front_route(
        candidate_id,
        spawn_xy,
        path,
        approach_poses,
        safe_completion_pose,
        stay_region,
        no_go_regions,
        obstacle_regions,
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
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
) -> tuple[Point2D, tuple[float, ...]] | None:
    """Choose the nearest deterministic stable pose on the declared support."""
    stay_bounds = polygon_bounds(stay_region)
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
        heights = _qualified_spawn_heights(
            candidate,
            stay_region,
            no_go_regions,
            terrain_height_at,
            object_bounds,
            support,
            stay_bounds,
        )
        if heights is not None:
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
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
) -> tuple[Point2D, tuple[float, ...]] | None:
    """Find the nearest stable terrain-supported fallback outside fixed obstacles."""
    stay_bounds = polygon_bounds(stay_region)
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
        heights = _qualified_spawn_heights(
            candidate,
            stay_region,
            no_go_regions,
            terrain_height_at,
            object_bounds,
            None,
            stay_bounds,
        )
        if heights is not None:
            return candidate, heights
    return None


def _qualified_spawn_heights(
    candidate: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    support: BoxGeometry | None,
    stay_bounds: tuple[float, float, float, float],
) -> tuple[float, ...] | None:
    footprint = _spawn_footprint(candidate)
    if any(
        point.x_m < stay_bounds[0]
        or point.x_m > stay_bounds[1]
        or point.y_m < stay_bounds[2]
        or point.y_m > stay_bounds[3]
        for point in footprint
    ):
        return None
    nearby_no_go = _nearby_regions((candidate,), no_go_regions)
    if any(
        any(point_in_polygon(point, region) for point in footprint)
        for region in nearby_no_go
    ):
        return None
    stay_clearance_m = min(
        candidate.x_m - stay_bounds[0],
        stay_bounds[1] - candidate.x_m,
        candidate.y_m - stay_bounds[2],
        stay_bounds[3] - candidate.y_m,
    )
    clearance_m = (
        min(
            stay_clearance_m,
            point_region_clearance(candidate, stay_region, nearby_no_go),
        )
        if nearby_no_go
        else stay_clearance_m
    )
    if clearance_m - _RESET_ENVELOPE_RADIUS_M < _BOUNDARY_MARGIN_M:
        return None
    heights = _spawn_support_heights(candidate, terrain_height_at)
    if max(heights) - min(heights) > _MAXIMUM_SPAWN_HEIGHT_VARIATION_M:
        return None
    if _spawn_obstacle_ids(candidate, object_bounds, support, max(heights)):
        return None
    return heights


def _spawn_support_heights(
    spawn: Point2D, terrain_height_at: object
) -> tuple[float, ...]:
    return tuple(
        float(terrain_height_at(point.x_m, point.y_m))  # type: ignore[operator]
        for point in (spawn, *_spawn_footprint(spawn))
    )


def _spawn_obstacle_ids(
    spawn: Point2D,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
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
    for item, bounds in object_bounds:
        if item.semantic_id == support_id or "traversable" in item.tags:
            continue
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


def _route_obstacle_regions(
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...],
    *,
    maximum_y_m: float,
) -> tuple[tuple[str, Polygon2D], ...]:
    """Project collidable non-support geometry into conservative route obstacles."""
    root_hosts = {
        item.parent_id
        for item, _ in object_bounds
        if item.kind is SceneObjectKind.TREE_ROOT and item.parent_id is not None
    }
    return tuple(
        (item.semantic_id, _bounds_polygon(bounds))
        for item, bounds in object_bounds
        if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        and item.kind in _CHASSIS_ROUTE_OBSTACLE_KINDS
        and item.kind not in _TRAVERSABLE_ROUTE_KINDS
        and "traversable" not in item.tags
        and bounds.minimum.y_m <= maximum_y_m
        # A root envelope contains its trunk in plan and therefore owns the
        # tree's single route obstacle. Keeping both polygons adds redundant
        # visibility-graph nodes without changing collision truth.
        and not (
            item.kind is SceneObjectKind.TREE_TRUNK and item.semantic_id in root_hosts
        )
    )


def _bounds_polygon(source: SceneObject | Bounds3D) -> Polygon2D:
    bounds = source.geometry.world_bounds if isinstance(source, SceneObject) else source
    return Polygon2D(
        vertices=(
            Point2D(x_m=bounds.minimum.x_m, y_m=bounds.minimum.y_m),
            Point2D(x_m=bounds.maximum.x_m, y_m=bounds.minimum.y_m),
            Point2D(x_m=bounds.maximum.x_m, y_m=bounds.maximum.y_m),
            Point2D(x_m=bounds.minimum.x_m, y_m=bounds.maximum.y_m),
        )
    )


def _front_route(
    candidate_id: str,
    spawn: Point2D,
    path: BoxGeometry,
    approaches: tuple[WindowApproachPose, ...],
    safe_pose: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    obstacle_regions: tuple[tuple[str, Polygon2D], ...],
) -> ResidentialAccessRoute:
    selected = approaches[:2]
    if len(selected) != 2:
        raise ValueError("O5_FRONT_ROUTE_REQUIRES_TWO_APPROACHES")
    # The entrance path terminates in the modeled entry steps.  Stage one
    # complete chassis envelope before that non-traversable transition rather
    # than claiming the wheeled base can occupy the stair geometry.
    front_limit_y_m = (
        max(
            path.world_bounds.maximum.y_m,
            *(item.position.y_m for item in selected),
        )
        + _ROUTE_OBSTACLE_CLEARANCE_M
    )
    stay_minimum_y_m = min(point.y_m for point in stay_region.vertices)
    combined_no_go = (
        *(
            region
            for region in no_go_regions
            if min(point.y_m for point in region.vertices) >= stay_minimum_y_m
            and min(point.y_m for point in region.vertices) <= front_limit_y_m
        ),
        *(
            region
            for _, region in obstacle_regions
            if min(point.y_m for point in region.vertices) <= front_limit_y_m
            and max(point.y_m for point in region.vertices) >= stay_minimum_y_m
        ),
    )
    path_waypoint = _path_staging_position(path, stay_region, combined_no_go)
    vehicle_bypass = _vehicle_bypass_points(
        spawn, stay_region, combined_no_go, obstacle_regions
    )
    grade_bypass = _grade_bypass_points(spawn, path_waypoint, obstacle_regions)
    route_entry = (
        grade_bypass[-1]
        if grade_bypass
        else vehicle_bypass[-1]
        if vehicle_bypass
        else spawn
    )
    path_waypoint = _approach_visible_staging_position(
        path_waypoint,
        route_entry,
        selected,
        stay_region,
        combined_no_go,
    )
    grade_bypass = _grade_bypass_points(spawn, path_waypoint, obstacle_regions)
    required_points = (
        spawn,
        *vehicle_bypass,
        *grade_bypass,
        path_waypoint,
        selected[0].position,
        path_waypoint,
        selected[1].position,
        path_waypoint,
        *reversed(grade_bypass),
        *reversed(vehicle_bypass),
        safe_pose,
    )
    points = plan_clear_route(
        required_points,
        stay_region,
        combined_no_go,
        center_clearance_m=_ROUTE_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M,
    )
    if points is None:
        return ResidentialAccessRoute(
            route_id="route.front.nominal",
            start_spawn_candidate_id=candidate_id,
            points=_deduplicate_points((spawn, path_waypoint, safe_pose)),
            approach_window_ids=tuple(item.window_id for item in selected),
            safe_completion_pose_included=True,
            minimum_clearance_m=0.0,
            mode=AccessRouteMode.BLOCKED,
            reason=AccessRouteReason.OBSTACLE_BLOCKED,
            executable=False,
        )
    route_clearance_m = (
        route_region_clearance(points, stay_region, combined_no_go)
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


def _vehicle_bypass_points(
    spawn: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    obstacle_regions: tuple[tuple[str, Polygon2D], ...],
) -> tuple[Point2D, ...]:
    vehicle = next(
        (
            region
            for semantic_id, region in obstacle_regions
            if semantic_id == "vehicle.customer"
        ),
        None,
    )
    if vehicle is None:
        return ()
    minimum_x_m = min(point.x_m for point in vehicle.vertices)
    maximum_x_m = max(point.x_m for point in vehicle.vertices)
    maximum_y_m = max(point.y_m for point in vehicle.vertices)
    if spawn.y_m >= maximum_y_m + _ROUTE_OBSTACLE_CLEARANCE_M:
        return ()
    bypass_x_m = (
        minimum_x_m - _ROUTE_OBSTACLE_CLEARANCE_M
        if spawn.x_m < minimum_x_m
        else maximum_x_m + _ROUTE_OBSTACLE_CLEARANCE_M
    )
    bypass = Point2D(
        x_m=bypass_x_m,
        y_m=maximum_y_m + _ROUTE_OBSTACLE_CLEARANCE_M,
    )
    if _route_is_clear((spawn, bypass), stay_region, no_go_regions):
        return (bypass,)
    return ()


def _approach_visible_staging_position(
    preferred: Point2D,
    route_entry: Point2D,
    approaches: tuple[WindowApproachPose, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> Point2D:
    candidates = tuple(
        Point2D(x_m=preferred.x_m, y_m=preferred.y_m - index * 0.25)
        for index in range(13)
    )
    return next(
        (
            candidate
            for candidate in candidates
            if _route_is_clear((route_entry, candidate), stay_region, no_go_regions)
            and all(
                _route_is_clear(
                    (candidate, approach.position), stay_region, no_go_regions
                )
                for approach in approaches
            )
        ),
        preferred,
    )


def _grade_bypass_points(
    spawn: Point2D,
    destination: Point2D,
    obstacle_regions: tuple[tuple[str, Polygon2D], ...],
) -> tuple[Point2D, ...]:
    """Route through the declared central openings in frontage grade walls."""
    by_id = dict(obstacle_regions)
    points: list[Point2D] = []
    lower_y_m = min(spawn.y_m, destination.y_m)
    upper_y_m = max(spawn.y_m, destination.y_m)
    for west_id, west in obstacle_regions:
        if not west_id.startswith("site.grade.retaining-wall.") or not west_id.endswith(
            ".west"
        ):
            continue
        east = by_id.get(f"{west_id.removesuffix('.west')}.east")
        if east is None:
            continue
        wall_y_m = sum(vertex.y_m for vertex in west.vertices) / len(west.vertices)
        if not lower_y_m < wall_y_m < upper_y_m:
            continue
        points.append(
            Point2D(
                x_m=(
                    max(vertex.x_m for vertex in west.vertices)
                    + min(vertex.x_m for vertex in east.vertices)
                )
                / 2.0,
                y_m=wall_y_m,
            )
        )
    return tuple(
        sorted(points, key=lambda point: point.y_m, reverse=spawn.y_m > destination.y_m)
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
    passage_front = Point2D(x_m=passage_x_m, y_m=spawn.y_m)
    passage_rear = Point2D(x_m=passage_x_m, y_m=house.world_bounds.maximum.y_m + 0.7)
    rear_bypass = _rear_region_bypass(no_go_regions, stay_region)
    points = _deduplicate_points(
        (
            spawn,
            passage_front,
            passage_rear,
            *rear_bypass,
            Point2D(
                x_m=rear_ground.center_x_m,
                y_m=rear_ground.world_bounds.minimum.y_m + 0.8,
            ),
            *reversed(rear_bypass),
            passage_rear,
            passage_front,
            safe_pose,
        )
    )
    combined_no_go = no_go_regions
    region_valid = route_centerline_is_valid(points, stay_region, combined_no_go)
    region_clearance_m = max(
        route_region_clearance(points, stay_region, combined_no_go)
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


def _rear_region_bypass(
    no_go_regions: tuple[Polygon2D, ...], stay_region: Polygon2D
) -> tuple[Point2D, ...]:
    stay_minimum_y_m = min(point.y_m for point in stay_region.vertices)
    interior = tuple(
        region
        for region in no_go_regions
        if min(point.y_m for point in region.vertices) > stay_minimum_y_m
    )
    if not interior:
        return ()
    region = interior[-1]
    bypass_y_m = (
        min(point.y_m for point in region.vertices) - _ROUTE_OBSTACLE_CLEARANCE_M
    )
    return (
        Point2D(
            x_m=max(point.x_m for point in region.vertices)
            + _ROUTE_OBSTACLE_CLEARANCE_M,
            y_m=bypass_y_m,
        ),
        Point2D(
            x_m=min(point.x_m for point in region.vertices)
            - _ROUTE_OBSTACLE_CLEARANCE_M,
            y_m=bypass_y_m,
        ),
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
    no_go_regions: tuple[Polygon2D, ...],
    route_origin: Point2D,
) -> Point2D:
    """Choose the closest collision-clear chassis pose that retains pane reach."""
    clearance_m = _ROUTE_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M
    minimum_x_m = min(point.x_m for point in stay_region.vertices) + clearance_m
    maximum_x_m = max(point.x_m for point in stay_region.vertices) - clearance_m
    minimum_y_m = min(point.y_m for point in stay_region.vertices) + clearance_m
    maximum_y_m = max(point.y_m for point in stay_region.vertices) - clearance_m
    origin = surface.boundary.transform.translation
    tangent_x_m = -surface.approach_vector.y_m
    tangent_y_m = surface.approach_vector.x_m
    candidate_parameters = (
        *(
            (distance_m, lateral_m)
            for distance_m in (1.65, 1.9, 2.15, 2.4)
            for lateral_m in _APPROACH_LATERAL_OFFSETS_M
        ),
        *((1.5, lateral_m) for lateral_m in (*_APPROACH_LATERAL_OFFSETS_M, -2.0, 2.0)),
    )
    candidates = tuple(
        Point2D(
            x_m=min(
                maximum_x_m,
                max(
                    minimum_x_m,
                    origin.x_m
                    + distance_m * surface.approach_vector.x_m
                    + lateral_m * tangent_x_m,
                ),
            ),
            y_m=min(
                maximum_y_m,
                max(
                    minimum_y_m,
                    origin.y_m
                    + distance_m * surface.approach_vector.y_m
                    + lateral_m * tangent_y_m,
                ),
            ),
        )
        for distance_m, lateral_m in candidate_parameters
    )
    fallback: Point2D | None = None
    for candidate in candidates:
        candidate_no_go = _nearby_regions((candidate,), no_go_regions)
        if any(point_in_polygon(candidate, region) for region in candidate_no_go):
            continue
        if (
            point_region_clearance(candidate, stay_region, candidate_no_go)
            - _ROUTE_ENVELOPE_RADIUS_M
            + 1.0e-9
            < _BOUNDARY_MARGIN_M
        ):
            continue
        if fallback is None:
            fallback = candidate
        if _route_is_clear((route_origin, candidate), stay_region, no_go_regions):
            return candidate
    if fallback is None:
        raise ValueError(f"O5_WINDOW_APPROACH_BLOCKED:{surface.window_id}")
    return fallback


def _path_staging_position(
    path: BoxGeometry,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> Point2D:
    """Stop before the first obstacle spanning the entrance-path centreline."""
    path_x_m = path.center_x_m
    stay_minimum_y_m = min(vertex.y_m for vertex in stay_region.vertices)
    forward_obstacles = tuple(
        min(vertex.y_m for vertex in region.vertices)
        for region in no_go_regions
        if min(vertex.x_m for vertex in region.vertices) - _ROUTE_OBSTACLE_CLEARANCE_M
        <= path_x_m
        <= max(vertex.x_m for vertex in region.vertices) + _ROUTE_OBSTACLE_CLEARANCE_M
        and min(vertex.y_m for vertex in region.vertices) >= stay_minimum_y_m
        and max(vertex.y_m for vertex in region.vertices)
        >= path.world_bounds.minimum.y_m
    )
    obstacle_front_y_m = min(
        forward_obstacles,
        default=path.world_bounds.maximum.y_m + _ROUTE_OBSTACLE_CLEARANCE_M,
    )
    preferred_y_m = (
        min(path.world_bounds.maximum.y_m, obstacle_front_y_m)
        - _ROUTE_OBSTACLE_CLEARANCE_M
    )
    candidates = tuple(
        Point2D(x_m=path_x_m, y_m=preferred_y_m - index * 0.25) for index in range(21)
    )
    selected = next(
        (
            candidate
            for candidate in candidates
            for candidate_no_go in (_nearby_regions((candidate,), no_go_regions),)
            if point_in_polygon(candidate, stay_region)
            and not any(
                point_in_polygon(candidate, region) for region in candidate_no_go
            )
            and point_region_clearance(candidate, stay_region, candidate_no_go)
            - _ROUTE_ENVELOPE_RADIUS_M
            + 1.0e-9
            >= _BOUNDARY_MARGIN_M
        ),
        None,
    )
    if selected is None:
        return Point2D(
            x_m=path_x_m,
            y_m=max(
                stay_minimum_y_m + _ROUTE_OBSTACLE_CLEARANCE_M,
                preferred_y_m,
            ),
        )
    return selected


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


def _route_is_clear(
    points: tuple[Point2D, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
) -> bool:
    nearby_regions = _nearby_regions(points, no_go_regions)
    return route_centerline_is_valid(points, stay_region, nearby_regions) and (
        route_region_clearance(points, stay_region, nearby_regions)
        - _ROUTE_ENVELOPE_RADIUS_M
        + 1.0e-9
        >= _BOUNDARY_MARGIN_M
    )


def _nearby_regions(
    points: tuple[Point2D, ...], regions: tuple[Polygon2D, ...]
) -> tuple[Polygon2D, ...]:
    padding_m = _ROUTE_OBSTACLE_CLEARANCE_M
    minimum_x_m = min(point.x_m for point in points) - padding_m
    maximum_x_m = max(point.x_m for point in points) + padding_m
    minimum_y_m = min(point.y_m for point in points) - padding_m
    maximum_y_m = max(point.y_m for point in points) + padding_m
    return tuple(
        region
        for region in regions
        if (bounds := polygon_bounds(region))[1] >= minimum_x_m
        and bounds[0] <= maximum_x_m
        and bounds[3] >= minimum_y_m
        and bounds[2] <= maximum_y_m
    )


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
