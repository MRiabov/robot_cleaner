"""Compile robot-bound O5/O6 spawn and access truth from neutral geometry."""

from __future__ import annotations

from math import atan2

from robot_cleaner.contracts.jobs.navigation import (
    Point2D,
    Polygon2D,
    WindowApproachPose,
)
from robot_cleaner.scene.model.geometry import Bounds3D
from robot_cleaner.scene.model.residential.access import (
    AccessRouteMode,
    AccessRouteReason,
    BackyardAccessPoint,
    BackyardAccessProtection,
    BackyardAccessSide,
    ResidentialAccessPlan,
    ResidentialAccessRoute,
    RobotSpawnCandidate,
    SpawnQualificationCheck,
    SpawnQualificationEvidence,
    SpawnQualificationMethod,
)
from robot_cleaner.scene.model.residential.environment import (
    BoxGeometry,
    InteractionRole,
    SceneObject,
)
from robot_cleaner.scene.model.residential.openings import ResidentialPaneSurface
from robot_cleaner.simulation.environment.residential.generation.site.access_geometry import (
    deduplicate_points,
    nearby_regions,
    point_in_polygon,
    point_region_clearance,
    route_centerline_is_valid,
    route_region_clearance,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_obstacles import (
    project_route_obstacles,
)
from robot_cleaner.simulation.environment.residential.generation.site.route_planning import (
    plan_clear_route,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_pose import (
    CHASSIS_WIDTH_M as _CHASSIS_WIDTH_M,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    BOUNDARY_MARGIN_M as _BOUNDARY_MARGIN_M,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    RESET_ENVELOPE_RADIUS_M as _RESET_ENVELOPE_RADIUS_M,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    ROBOT_REVISION,
    SPAWN_SAMPLER_REVISION,
    sample_frontage_spawn,
)
from robot_cleaner.simulation.environment.residential.generation.site.spawn_sampling import (
    SWEPT_BOUNDARY_CLEARANCE_M as _SWEPT_BOUNDARY_CLEARANCE_M,
)

ACCESS_CONTRACT_REVISION = "m8-o5-o6-access-v8"
_ROUTE_ENVELOPE_RADIUS_M = _CHASSIS_WIDTH_M / 2.0
# Route turns own the same conservative chassis radius already qualified
# for reset; straight passage width remains a separate constraint.
_ROUTE_TURN_ENVELOPE_RADIUS_M = _RESET_ENVELOPE_RADIUS_M
_ROUTE_OBSTACLE_CLEARANCE_M = _ROUTE_TURN_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M + 0.02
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


def compile_scene_access(
    objects: tuple[SceneObject, ...],
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    approach_surfaces: tuple[ResidentialPaneSurface, ...],
    *,
    scene_seed: int,
    house_translation: Point2D,
    frontage_grade_deg: float,
    terrain_height_at: object,
    require_heightfield_support: bool = False,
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
    obstacle_regions = project_route_obstacles(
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
        scene_seed=scene_seed,
        frontage_grade_deg=frontage_grade_deg,
        terrain_height_at=terrain_height_at,
        require_heightfield_support=require_heightfield_support,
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
    _safe_completion_pose: Point2D,
    approach_poses: tuple[WindowApproachPose, ...],
    *,
    scene_seed: int,
    frontage_grade_deg: float = 0.0,
    terrain_height_at: object,
    object_bounds: tuple[tuple[SceneObject, Bounds3D], ...] | None = None,
    require_executable_front_route: bool = False,
    require_heightfield_support: bool = False,
    required_spawn_candidate: RobotSpawnCandidate | None = None,
) -> ResidentialAccessPlan:
    by_id = {item.semantic_id: item for item in objects}
    path = _box(by_id, "terrain.entrance-path")
    if object_bounds is None:
        object_bounds = tuple(
            (item, item.geometry.world_bounds)
            for item in objects
            if item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
        )
    candidate_id = "spawn.front.default"
    if required_spawn_candidate is not None and (
        required_spawn_candidate.candidate_id != candidate_id
        or required_spawn_candidate.scene_seed != scene_seed
        or required_spawn_candidate.sampler_revision != SPAWN_SAMPLER_REVISION
    ):
        raise ValueError("O5_REQUIRED_FRONTAGE_SPAWN_IDENTITY_MISMATCH")
    front_limit_y_m = (
        max(
            path.world_bounds.maximum.y_m,
            *(item.position.y_m for item in approach_poses),
        )
        + _ROUTE_OBSTACLE_CLEARANCE_M
    )
    obstacle_regions = project_route_obstacles(
        object_bounds, maximum_y_m=front_limit_y_m
    )
    required_position = (
        Point2D(
            x_m=required_spawn_candidate.initial_state.position_site_m.x_m,
            y_m=required_spawn_candidate.initial_state.position_site_m.y_m,
        )
        if required_spawn_candidate is not None
        else None
    )
    required_yaw_rad = None
    if required_spawn_candidate is not None:
        x, y, z, w = required_spawn_candidate.initial_state.quaternion_xyzw
        required_yaw_rad = atan2(
            2.0 * (w * z + x * y),
            1.0 - 2.0 * (y * y + z * z),
        )
    selection = sample_frontage_spawn(
        by_id,
        path,
        stay_region,
        no_go_regions,
        approach_poses,
        object_bounds,
        terrain_height_at,
        scene_seed=scene_seed,
        route_for_spawn=lambda spawn_xy: _front_route(
            candidate_id,
            spawn_xy,
            path,
            approach_poses,
            spawn_xy,
            stay_region,
            no_go_regions,
            obstacle_regions,
            frontage_grade_deg=frontage_grade_deg,
        ),
        require_executable_front_route=require_executable_front_route,
        require_heightfield_support=require_heightfield_support,
        required_position=required_position,
        required_yaw_rad=required_yaw_rad,
    )
    spawn_xy = selection.position
    state = selection.initial_state
    wheel_gaps_m = selection.wheel_support_gaps_m
    sampled_heights_m = selection.sampled_heights_m
    support_margin_m = selection.support_margin_m
    sampling_seed = selection.sampling_seed
    front_route = selection.front_route
    height_variation_m = max(sampled_heights_m) - min(sampled_heights_m)
    safe_completion_pose = spawn_xy
    side_passages = tuple(
        by_id[identifier]
        for identifier in ("access.side-passage", "access.side-passage.secondary")
        if identifier in by_id
    )
    rear_routes = tuple(
        _rear_route(
            candidate_id,
            spawn_xy,
            by_id,
            stay_region,
            no_go_regions,
            safe_completion_pose,
            passage_id=passage.semantic_id,
            route_id=(
                "route.rear.access"
                if passage.semantic_id == "access.side-passage"
                else "route.rear.access.secondary"
            ),
            frontage_grade_deg=frontage_grade_deg,
        )
        for passage in side_passages
    )
    backyard_accesses = tuple(
        BackyardAccessPoint(
            access_id=f"backyard.access.{side}",
            side=(
                BackyardAccessSide.WEST if side == "west" else BackyardAccessSide.EAST
            ),
            protection=(
                BackyardAccessProtection.GATED
                if gate_id in by_id
                else BackyardAccessProtection.OPEN
            ),
            passage_id=passage.semantic_id,
            route_id=route.route_id,
            gate_id=gate_id if gate_id in by_id else None,
        )
        for passage, route in zip(side_passages, rear_routes, strict=True)
        if "structural-backyard-access" in passage.tags
        for side in ("west" if "west" in passage.tags else "east",)
        for gate_id in (
            "access.side-gate"
            if passage.semantic_id == "access.side-passage"
            else "access.side-gate.secondary",
        )
    )
    support_id = "terrain.site.heightfield"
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
        scene_seed=scene_seed,
        sampling_seed=sampling_seed,
        sampler_revision=SPAWN_SAMPLER_REVISION,
        initial_state=state,
        wheel_support_gaps_m=wheel_gaps_m,
        evidence=evidence,
        qualified=True,
    )
    return ResidentialAccessPlan(
        contract_revision=ACCESS_CONTRACT_REVISION,
        robot_revision=ROBOT_REVISION,
        spawn_candidates=(spawn,),
        default_spawn_candidate_id=candidate_id,
        routes=(front_route, *rear_routes),
        backyard_accesses=backyard_accesses,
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
    *,
    frontage_grade_deg: float,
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
        spawn,
        path_waypoint,
        stay_region,
        combined_no_go,
        obstacle_regions,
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
        center_clearance_m=_ROUTE_TURN_ENVELOPE_RADIUS_M + _BOUNDARY_MARGIN_M,
    )
    # The site compiler models grades above three degrees with discrete steps
    # or stairs and already records that direct wheeled access is unavailable.
    # Geometry-only centerline planning cannot see those vertical transitions,
    # so it must not upgrade their 2D opening to an executable chassis route.
    if abs(frontage_grade_deg) > 3.0:
        return ResidentialAccessRoute(
            route_id="route.front.nominal",
            start_spawn_candidate_id=candidate_id,
            points=(
                points
                if points is not None
                else deduplicate_points((spawn, path_waypoint, safe_pose))
            ),
            approach_window_ids=tuple(item.window_id for item in selected),
            safe_completion_pose_included=True,
            minimum_clearance_m=0.0,
            mode=AccessRouteMode.BLOCKED,
            reason=AccessRouteReason.GRADE_BLOCKED,
            executable=False,
        )
    if points is None:
        return ResidentialAccessRoute(
            route_id="route.front.nominal",
            start_spawn_candidate_id=candidate_id,
            points=deduplicate_points((spawn, path_waypoint, safe_pose)),
            approach_window_ids=tuple(item.window_id for item in selected),
            safe_completion_pose_included=True,
            minimum_clearance_m=0.0,
            mode=AccessRouteMode.BLOCKED,
            reason=AccessRouteReason.OBSTACLE_BLOCKED,
            executable=False,
        )
    route_clearance_m = (
        route_region_clearance(points, stay_region, combined_no_go)
        - _ROUTE_TURN_ENVELOPE_RADIUS_M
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
    destination: Point2D,
    stay_region: Polygon2D,
    no_go_regions: tuple[Polygon2D, ...],
    obstacle_regions: tuple[tuple[str, Polygon2D], ...],
) -> tuple[Point2D, ...]:
    if _route_is_clear((spawn, destination), stay_region, no_go_regions):
        return ()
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
    *,
    passage_id: str,
    route_id: str,
    frontage_grade_deg: float,
) -> ResidentialAccessRoute:
    house = _box(by_id, "house.main")
    rear_ground = _box(by_id, "garden.rear-ground")
    passage = _box(by_id, passage_id)
    protrusion = by_id.get(f"{passage_id}.protrusion")
    split_level = by_id.get(f"{passage_id}.split-level-step")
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
    points = deduplicate_points(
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
        - _ROUTE_TURN_ENVELOPE_RADIUS_M,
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
    if abs(frontage_grade_deg) > 3.0:
        mode = AccessRouteMode.BLOCKED
        reason = AccessRouteReason.GRADE_BLOCKED
        executable = False
    elif split_level is not None:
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
        route_id=route_id,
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
        candidate_no_go = nearby_regions(
            (candidate,), no_go_regions, padding_m=_ROUTE_OBSTACLE_CLEARANCE_M
        )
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
            for candidate_no_go in (
                nearby_regions(
                    (candidate,),
                    no_go_regions,
                    padding_m=_ROUTE_OBSTACLE_CLEARANCE_M,
                ),
            )
            if point_in_polygon(candidate, stay_region)
            and not any(
                point_in_polygon(candidate, region) for region in candidate_no_go
            )
            and point_region_clearance(candidate, stay_region, candidate_no_go)
            - _ROUTE_TURN_ENVELOPE_RADIUS_M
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
    relevant_regions = nearby_regions(
        points, no_go_regions, padding_m=_ROUTE_OBSTACLE_CLEARANCE_M
    )
    return route_centerline_is_valid(points, stay_region, relevant_regions) and (
        route_region_clearance(points, stay_region, relevant_regions)
        - _ROUTE_TURN_ENVELOPE_RADIUS_M
        + 1.0e-9
        >= _BOUNDARY_MARGIN_M
    )


def _box(by_id: dict[str, SceneObject], semantic_id: str) -> BoxGeometry:
    return _box_geometry(by_id[semantic_id])


def _box_geometry(item: SceneObject) -> BoxGeometry:
    if not isinstance(item.geometry, BoxGeometry):
        raise ValueError(f"O5_O6_ACCESS_REQUIRES_BOX:{item.semantic_id}")
    return item.geometry
