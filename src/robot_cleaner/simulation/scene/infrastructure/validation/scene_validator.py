"""Deterministic semantic and spatial validation for generated scenes."""

from weakref import ReferenceType, ref

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    Point2D,
    Polygon2D,
)
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
)
from robot_cleaner.simulation.scene.features.interior_dressing.interior_background import (
    INTERIOR_BACKGROUND_TAG,
    validate_interior_background,
)
from robot_cleaner.simulation.scene.features.openings.models import (
    PaneCleanability,
    ResidentialPaneSurface,
)
from robot_cleaner.simulation.scene.features.openings.panes import (
    compile_o3_pane_surfaces,
    invalid_o3_window_partitions,
)
from robot_cleaner.simulation.scene.infrastructure.anchors import (
    AnchorValidationError,
    validate_anchor_interfaces,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import world_bounds
from robot_cleaner.simulation.scene.infrastructure.queries.spatial import (
    SpatialEntry,
    SpatialIndex,
)
from robot_cleaner.simulation.scene.infrastructure.queries.surfaces import (
    SurfaceQueryEngine,
    SurfaceReason,
)
from robot_cleaner.simulation.scene.infrastructure.validation.models import (
    SceneValidationEvidence,
    SceneValidationReason,
    SceneValidationReport,
)
from robot_cleaner.simulation.scene.models import (
    InteractionRole,
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
)

_VALIDATION_CACHE: dict[
    int, tuple[ReferenceType[ResidentialSceneSpec], SceneValidationReport]
] = {}


class SceneValidator:
    """Reject invalid scene semantics before materialization or policy evaluation."""

    def validate(self, scene: ResidentialSceneSpec) -> SceneValidationReport:
        """Reuse validation only for the same live immutable scene instance."""
        scene_id = id(scene)
        cached = _VALIDATION_CACHE.get(scene_id)
        if cached is not None and cached[0]() is scene:
            return cached[1]
        report = self._validate_uncached(scene)

        def discard(reference: ReferenceType[ResidentialSceneSpec]) -> None:
            current = _VALIDATION_CACHE.get(scene_id)
            if current is not None and current[0] is reference:
                _VALIDATION_CACHE.pop(scene_id, None)

        _VALIDATION_CACHE[scene_id] = (ref(scene, discard), report)
        return report

    def _validate_uncached(self, scene: ResidentialSceneSpec) -> SceneValidationReport:
        """Return stable failures for references, pane ownership, task, and visual roles."""
        identifiers = {item.semantic_id for item in scene.objects}
        reasons: list[SceneValidationReason] = []
        validation_results: list[SceneValidationEvidence] = []

        def reject(
            reason: SceneValidationReason,
            involved_ids: tuple[str, ...] = (),
            **numeric_values: float,
        ) -> None:
            reasons.append(reason)
            validation_results.append(
                SceneValidationEvidence(
                    reason=reason,
                    involved_ids=tuple(sorted(involved_ids)),
                    numeric_values=numeric_values,
                )
            )

        if len(identifiers) != len(scene.objects):
            reject(SceneValidationReason.DUPLICATE_IDENTIFIER)
        if not all(
            _polygon_has_area(polygon)
            for polygon in (scene.active_lot, scene.stay_region, *scene.no_go_regions)
        ):
            reject(SceneValidationReason.INVALID_POLYGON)
        for item in scene.objects:
            if item.parent_id is not None and item.parent_id not in identifiers:
                reject(
                    SceneValidationReason.MISSING_PARENT,
                    (item.semantic_id, item.parent_id),
                )
            if (
                item.scene_object_kind is SceneObjectKind.PANE
                and item.parent_id
                not in {
                    "house.main",
                    "rear.extension",
                }
            ):
                reject(SceneValidationReason.PANE_OUTSIDE_FACADE, (item.semantic_id,))
            if (
                item.interaction_role is InteractionRole.KINEMATIC_VISUAL
                and _intersects_task_envelope(item.geometry)
                and not {
                    "non-colliding-grid",
                    "transform-derived",
                    INTERIOR_BACKGROUND_TAG,
                }.intersection(item.tags)
            ):
                reject(
                    SceneValidationReason.VISUAL_ROLE_INTERSECTION, (item.semantic_id,)
                )
        if _has_parent_cycle(scene.objects):
            reject(SceneValidationReason.COMPOSITION_CYCLE)
        if not scene.approach_poses:
            reject(SceneValidationReason.INVALID_APPROACH_POSE)
        elif any(
            pose.window_id not in {surface.window_id for surface in scene.pane_surfaces}
            for pose in scene.approach_poses
        ):
            reject(SceneValidationReason.MISSING_REFERENCE)
        selectable_panes = select_cleanable_panes(scene.objects, scene.pane_surfaces)
        if not selectable_panes:
            reject(SceneValidationReason.MISSING_REACHABLE_PANE)
        if (
            len({surface.window_id for surface in scene.pane_surfaces}) < 2
            or len(selectable_panes) < 4
        ):
            reject(SceneValidationReason.MISSING_REACHABLE_PANE)
        if len({pose.window_id for pose in scene.approach_poses}) < 2:
            reject(SceneValidationReason.INVALID_APPROACH_POSE)
        if not any(
            item.scene_object_kind is SceneObjectKind.PANE
            and item not in selectable_panes
            for item in scene.objects
        ):
            reject(SceneValidationReason.MISSING_UNREACHABLE_PANE)
        self._validate_pane_surfaces(scene, reject)
        invalid_partitions = invalid_o3_window_partitions(scene.objects)
        if invalid_partitions:
            reject(
                SceneValidationReason.INCOMPLETE_PANE_PARTITION,
                invalid_partitions,
            )
        self._validate_opening_joins(scene, reject)
        self._validate_composition(scene, identifiers, reject)
        self._validate_garden(scene, identifiers, reject)
        self._validate_access(scene, reject)
        self._validate_vegetation(scene, reject)
        try:
            validate_interior_background(scene.objects, require=False)
        except ValueError:
            reject(
                SceneValidationReason.INVALID_INTERIOR_BACKGROUND,
                tuple(
                    item.semantic_id
                    for item in scene.objects
                    if INTERIOR_BACKGROUND_TAG in item.tags
                ),
            )
        return SceneValidationReport(
            valid=not reasons,
            reasons=tuple(sorted(set(reasons), key=str)),
            validation_results=tuple(validation_results),
        )

    def _validate_vegetation(self, scene: ResidentialSceneSpec, reject: object) -> None:
        """Require grounded trees with distinct root, branch, and canopy semantics."""
        by_id = {item.semantic_id: item for item in scene.objects}
        for trunk in (
            item
            for item in scene.objects
            if item.scene_object_kind is SceneObjectKind.TREE_TRUNK
        ):
            root_id = f"{trunk.semantic_id.removesuffix('.trunk')}.root"
            member_prefix = trunk.semantic_id.removesuffix(".trunk")
            root = by_id.get(root_id)
            branches = tuple(
                item
                for item in scene.objects
                if item.semantic_id.startswith(f"{member_prefix}.branch.")
                and item.scene_object_kind is SceneObjectKind.TREE_BRANCH
            )
            canopy = by_id.get(f"{member_prefix}.canopy")
            if (
                root is None
                or not branches
                or canopy is None
                or canopy.scene_object_kind is not SceneObjectKind.TREE_CANOPY
            ):
                reject(  # type: ignore[operator]
                    SceneValidationReason.INVALID_VEGETATION_ASSEMBLY,
                    (trunk.semantic_id,),
                )
                continue
            support_z_m = scene.terrain.height_at_m(
                trunk.geometry.center_x_m, trunk.geometry.center_y_m
            )
            for grounded in (trunk, root):
                gap_m = abs(grounded.geometry.world_bounds.minimum.z_m - support_z_m)
                if gap_m > 0.08:
                    reject(  # type: ignore[operator]
                        SceneValidationReason.INVALID_VEGETATION_ASSEMBLY,
                        (grounded.semantic_id,),
                        support_gap_m=gap_m,
                    )

    def _validate_pane_surfaces(
        self, scene: ResidentialSceneSpec, reject: object
    ) -> None:
        """Require pane truth to be a lossless derivation of O3 geometry."""
        expected = {
            surface.pane_id: surface
            for surface in compile_o3_pane_surfaces(scene.objects)
        }
        actual = {surface.pane_id: surface for surface in scene.pane_surfaces}
        if set(expected) != set(actual):
            reject(  # type: ignore[operator]
                SceneValidationReason.INVALID_PANE_OWNERSHIP,
                tuple(sorted(set(expected) ^ set(actual))),
            )
        for pane_id in sorted(set(expected) & set(actual)):
            expected_surface = expected[pane_id]
            actual_surface = actual[pane_id]
            if (
                actual_surface.window_id != expected_surface.window_id
                or actual_surface.facade_id != expected_surface.facade_id
            ):
                reject(  # type: ignore[operator]
                    SceneValidationReason.INVALID_PANE_OWNERSHIP,
                    (pane_id,),
                )
            if (
                actual_surface.pane_surface_boundary
                != expected_surface.pane_surface_boundary
                or actual_surface.approach_vector != expected_surface.approach_vector
                or actual_surface.cleanability != expected_surface.cleanability
            ):
                reject(  # type: ignore[operator]
                    SceneValidationReason.INVALID_PANE_GEOMETRY,
                    (pane_id,),
                )
        selected_ids = {
            pane.semantic_id
            for pane in select_cleanable_panes(scene.objects, scene.pane_surfaces)
        }
        if scene.access_plan.usable_backyard_access_count == 0:
            selected_ids -= {
                surface.pane_id
                for surface in scene.pane_surfaces
                if surface.approach_vector.y_m > 0.5
            }
        if selected_ids != set(scene.job_specification.target_pane_ids):
            reject(  # type: ignore[operator]
                SceneValidationReason.INVALID_PANE_GEOMETRY,
                tuple(
                    sorted(selected_ids ^ set(scene.job_specification.target_pane_ids))
                ),
            )

    def _validate_opening_joins(
        self, scene: ResidentialSceneSpec, reject: object
    ) -> None:
        """Reject doors or panes moved back into their structural facade."""
        by_id = {item.semantic_id: item for item in scene.objects}
        facades_by_tag: dict[str, list[SceneObject]] = {}
        for item in scene.objects:
            if item.scene_object_kind is not SceneObjectKind.ELEVATION_WALL:
                continue
            for tag in item.tags:
                if tag.endswith("-facade"):
                    facades_by_tag.setdefault(tag, []).append(item)
        bounds_by_object: dict[int, Bounds3D] = {}

        def bounds(item: SceneObject) -> Bounds3D:
            object_id = id(item)
            cached = bounds_by_object.get(object_id)
            if cached is None:
                cached = item.geometry.world_bounds
                bounds_by_object[object_id] = cached
            return cached

        for item in scene.objects:
            if item.scene_object_kind not in {
                SceneObjectKind.DOOR,
                SceneObjectKind.PANE,
            } or not item.semantic_id.startswith(("house.door.", "house.window.")):
                continue
            facade = next(
                (
                    tag.removesuffix("-door")
                    for tag in item.tags
                    if tag.endswith("-door")
                ),
                None,
            )
            if facade is None:
                facade = next(
                    (
                        tag.removesuffix("-glazing")
                        for tag in item.tags
                        if tag.endswith("-glazing")
                    ),
                    None,
                )
            if facade is None:
                continue
            for wall in facades_by_tag.get(f"{facade}-facade", ()):
                if _opening_overlaps_facade(bounds(item), bounds(wall), facade):
                    reject(
                        SceneValidationReason.INCOHERENT_JOIN,
                        (item.semantic_id, wall.semantic_id),
                    )  # type: ignore[operator]
            if item.scene_object_kind is SceneObjectKind.DOOR:
                threshold = by_id.get(f"{item.semantic_id}.threshold")
                if threshold is None or not _threshold_joins_door(
                    bounds(item), bounds(threshold)
                ):
                    reject(
                        SceneValidationReason.INCOHERENT_JOIN,
                        (item.semantic_id, f"{item.semantic_id}.threshold"),
                    )  # type: ignore[operator]

    def _validate_garden(
        self,
        scene: ResidentialSceneSpec,
        identifiers: set[str],
        reject: object,
    ) -> None:
        """Validate compiled garden ownership against the actual scene records."""
        if scene.garden is None:
            reject(SceneValidationReason.INVALID_GARDEN_PLACEMENT)  # type: ignore[operator]
            return
        try:
            scene.garden.validate_placement_evidence()
        except ValueError:
            reject(SceneValidationReason.INVALID_GARDEN_PLACEMENT)  # type: ignore[operator]
            return
        by_id = {item.semantic_id: item for item in scene.objects}
        for placement in scene.garden.placements:
            item = by_id.get(placement.semantic_id)
            if item is None or placement.semantic_id not in identifiers:
                reject(
                    SceneValidationReason.INVALID_GARDEN_PLACEMENT,
                    (placement.semantic_id,),
                )  # type: ignore[operator]
                continue
            region = scene.garden.region(placement.region_id)
            centre = Point2D(
                x_m=item.geometry.center_x_m,
                y_m=item.geometry.center_y_m,
            )
            if not _point_in_polygon(centre, region.polygon):
                reject(
                    SceneValidationReason.INVALID_GARDEN_PLACEMENT,
                    (item.semantic_id, region.region_id),
                )  # type: ignore[operator]
            if _requires_full_garden_bounds(item) and not _bounds_inside_polygon(
                item.geometry.world_bounds, region.polygon
            ):
                reject(
                    SceneValidationReason.INVALID_GARDEN_PLACEMENT,
                    (item.semantic_id, region.region_id),
                )  # type: ignore[operator]

    def _validate_access(self, scene: ResidentialSceneSpec, reject: object) -> None:
        """Bind spawn and route truth back to the scene boundary and approaches."""
        plan = scene.access_plan
        default = next(
            (
                item
                for item in plan.spawn_candidates
                if item.candidate_id == plan.default_spawn_candidate_id
            ),
            None,
        )
        if default is None or not default.qualified:
            reject(SceneValidationReason.INVALID_ACCESS_PLAN)  # type: ignore[operator]
            return
        spawn_point = Point2D(
            x_m=default.initial_state.position_site_m.x_m,
            y_m=default.initial_state.position_site_m.y_m,
        )
        if not _point_in_polygon(spawn_point, scene.stay_region) or any(
            _point_in_polygon(spawn_point, region) for region in scene.no_go_regions
        ):
            reject(
                SceneValidationReason.INVALID_ACCESS_PLAN,
                (default.candidate_id,),
            )  # type: ignore[operator]
        known_windows = {surface.window_id for surface in scene.pane_surfaces}
        for route in plan.routes:
            if (
                (
                    route.executable
                    and any(
                        not _point_in_polygon(point, scene.stay_region)
                        for point in route.points
                    )
                )
                or set(route.approach_window_ids) - known_windows
                or (route.executable and route.minimum_clearance_m <= 0.0)
                or (
                    route.safe_completion_pose_included
                    and route.points[-1] != scene.safe_completion_pose
                )
                or (
                    route.executable
                    and any(
                        _point_in_polygon(point, region)
                        for point in route.points
                        for region in scene.no_go_regions
                    )
                )
            ):
                reject(
                    SceneValidationReason.INVALID_ACCESS_PLAN,
                    (route.route_id,),
                )  # type: ignore[operator]

    def _validate_composition(
        self,
        scene: ResidentialSceneSpec,
        identifiers: set[str],
        reject: object,
    ) -> None:
        if scene.composition is None:
            reject(SceneValidationReason.INVALID_PARTIAL_SCENE)  # type: ignore[operator]
            return
        composition = scene.composition
        if set(composition.compiled_object_ids) != identifiers:
            reject(SceneValidationReason.INVALID_PARTIAL_SCENE)  # type: ignore[operator]
        try:
            validate_anchor_interfaces(composition.anchors, composition.connections)
        except AnchorValidationError as error:
            reject(SceneValidationReason.INCOHERENT_JOIN, error.involved_ids)  # type: ignore[operator]
        objects = {item.semantic_id: item for item in scene.objects}
        entries = tuple(
            SpatialEntry.model_construct(
                geometry_id=item.semantic_id, geometry=item.geometry.shared_geometry
            )
            for item in scene.objects
        )
        index = SpatialIndex(entries)
        for identifier in composition.context_object_ids:
            item = objects.get(identifier)
            if item is None:
                reject(SceneValidationReason.MISSING_REFERENCE, (identifier,))  # type: ignore[operator]
                continue
            bounds = world_bounds(item.geometry.shared_geometry)
            if bounds is None or not _bounds_inside_polygon(bounds, scene.active_lot):
                reject(SceneValidationReason.LOT_CONTEXT_ESCAPE, (identifier,))  # type: ignore[operator]
        surface = SurfaceQueryEngine((), scene.terrain)
        for requirement in composition.support_expectations:
            if requirement.object_id not in objects:
                reject(
                    SceneValidationReason.MISSING_REFERENCE, (requirement.object_id,)
                )  # type: ignore[operator]
                continue
            result = surface.query(requirement.contact_point, requirement.tolerance_m)
            if (
                result.reason is SurfaceReason.UNSUPPORTED
                or result.geometry_id != requirement.support_geometry_id
            ):
                reject(
                    SceneValidationReason.UNSUPPORTED_OBJECT,
                    (requirement.object_id, requirement.support_geometry_id),
                )  # type: ignore[operator]
            elif result.reason is SurfaceReason.FLOATING:
                reject(
                    SceneValidationReason.FLOATING_OBJECT,
                    (requirement.object_id,),
                    clearance_m=result.clearance_m or 0.0,
                )  # type: ignore[operator]
        exclusive = tuple(
            identifier
            for identifier in composition.exclusive_object_ids
            if identifier in objects
        )
        for first_index, first_id in enumerate(exclusive):
            for second_id in exclusive[first_index + 1 :]:
                result = index.query(first_id, second_id)
                if result.intersects:
                    reject(
                        SceneValidationReason.UNINTENDED_INTERSECTION,
                        (first_id, second_id),
                    )  # type: ignore[operator]
        for requirement in composition.clearance_expectations:
            if (
                requirement.first_object_id not in objects
                or requirement.second_object_id not in objects
            ):
                reject(
                    SceneValidationReason.MISSING_REFERENCE,
                    (requirement.first_object_id, requirement.second_object_id),
                )  # type: ignore[operator]
                continue
            result = index.query(
                requirement.first_object_id, requirement.second_object_id
            )
            if result.distance_m < requirement.minimum_clearance_m:
                reject(
                    SceneValidationReason.CLEARANCE_FAILURE,
                    (requirement.first_object_id, requirement.second_object_id),
                    distance_m=result.distance_m,
                    minimum_clearance_m=requirement.minimum_clearance_m,
                )  # type: ignore[operator]
        for requirement in composition.adjacency_expectations:
            if (
                requirement.object_id not in objects
                or requirement.support_object_id not in objects
            ):
                reject(
                    SceneValidationReason.MISSING_REFERENCE,
                    (requirement.object_id, requirement.support_object_id),
                )  # type: ignore[operator]
                continue
            result = index.query(requirement.object_id, requirement.support_object_id)
            if result.distance_m > requirement.maximum_standoff_m:
                reject(
                    SceneValidationReason.INVALID_OBJECT_ADJACENCY,
                    (requirement.object_id, requirement.support_object_id),
                    distance_m=result.distance_m,
                    maximum_standoff_m=requirement.maximum_standoff_m,
                )  # type: ignore[operator]


def select_cleanable_panes(
    objects: tuple[SceneObject, ...],
    pane_surfaces: tuple[ResidentialPaneSurface, ...],
) -> tuple[SceneObject, ...]:
    """Select O3 targets from exact compiled pane truth, never legacy flags."""
    cleanable_ids = {
        surface.pane_id
        for surface in pane_surfaces
        if surface.cleanability is PaneCleanability.CLEANABLE
    }
    return tuple(
        sorted(
            (
                item
                for item in objects
                if item.scene_object_kind is SceneObjectKind.PANE
                and item.semantic_id in cleanable_ids
            ),
            key=lambda item: item.semantic_id,
        )
    )


def _opening_overlaps_facade(
    opening_bounds: Bounds3D, facade_bounds: Bounds3D, orientation: str
) -> bool:
    """Check aperture occupancy in the two coordinates shared with its wall."""
    horizontal_overlap = (
        opening_bounds.minimum.x_m < facade_bounds.maximum.x_m
        and facade_bounds.minimum.x_m < opening_bounds.maximum.x_m
        if orientation in {"front", "rear"}
        else opening_bounds.minimum.y_m < facade_bounds.maximum.y_m
        and facade_bounds.minimum.y_m < opening_bounds.maximum.y_m
    )
    vertical_overlap = (
        opening_bounds.minimum.z_m < facade_bounds.maximum.z_m
        and facade_bounds.minimum.z_m < opening_bounds.maximum.z_m
    )
    return horizontal_overlap and vertical_overlap


def _threshold_joins_door(door_bounds: Bounds3D, threshold_bounds: Bounds3D) -> bool:
    """Require a threshold to touch its door at ground level in plan and height."""
    plan_overlap = (
        door_bounds.minimum.x_m < threshold_bounds.maximum.x_m
        and threshold_bounds.minimum.x_m < door_bounds.maximum.x_m
        and door_bounds.minimum.y_m < threshold_bounds.maximum.y_m
        and threshold_bounds.minimum.y_m < door_bounds.maximum.y_m
    )
    # A threshold is grounded relative to its host door/foundation, not to the
    # global road datum.  A raised but plumb house therefore remains a valid
    # assembly on a graded site.
    vertical_contact = (
        threshold_bounds.minimum.z_m - 0.02
        <= door_bounds.minimum.z_m
        <= threshold_bounds.maximum.z_m + 0.02
    )
    return plan_overlap and vertical_contact


def _intersects_task_envelope(
    geometry: BoxGeometry | GablePrismGeometry | PolygonPaneGeometry,
) -> bool:
    bounds = geometry.world_bounds
    return (
        bounds.maximum.x_m >= -0.5
        and bounds.minimum.x_m <= 12.5
        and bounds.maximum.y_m >= -0.5
        and bounds.minimum.y_m <= 12.5
    )


def _polygon_has_area(polygon: Polygon2D) -> bool:
    vertices = polygon.vertices
    return (
        abs(
            sum(
                first.x_m * second.y_m - second.x_m * first.y_m
                for first, second in zip(vertices, (*vertices[1:], vertices[0]))
            )
        )
        > 1.0e-9
    )


def _has_parent_cycle(objects: tuple[SceneObject, ...]) -> bool:
    parents = {item.semantic_id: item.parent_id for item in objects}
    for start in parents:
        seen: set[str] = set()
        current = start
        while (parent := parents.get(current)) is not None:
            if parent in seen:
                return True
            seen.add(current)
            current = parent
    return False


def _bounds_inside_polygon(bounds: Bounds3D, polygon: Polygon2D) -> bool:
    minimum = bounds.minimum
    maximum = bounds.maximum
    return all(
        _point_in_polygon(point, polygon)
        for point in (
            Point2D(x_m=minimum.x_m, y_m=minimum.y_m),
            Point2D(x_m=minimum.x_m, y_m=maximum.y_m),
            Point2D(x_m=maximum.x_m, y_m=minimum.y_m),
            Point2D(x_m=maximum.x_m, y_m=maximum.y_m),
        )
    )


def _requires_full_garden_bounds(item: SceneObject) -> bool:
    """Apply O5/O6's full-bounds rule to every newly owned assembly member."""
    return item.semantic_id.startswith(
        (
            "access.",
            "garden.bed.edging.",
            "garden.deck.",
            "garden.lawn.front",
            "garden.lightwell.",
            "garden.planter.front.",
            "front.clutter.",
            "garden.raised-bed.",
            "garden.water-exclusion.edge.",
            "rear.shed.",
            "rear.greenhouse.",
            "rear.pergola.",
            "rear.clothesline.",
            "rear.storage-box",
            "rear.compost-bin",
            "rear.utility.",
        )
    )


def _point_in_polygon(point: Point2D, polygon: Polygon2D) -> bool:
    crossings = 0
    vertices = polygon.vertices
    for first, second in zip(vertices, (*vertices[1:], vertices[0])):
        if (first.y_m > point.y_m) != (second.y_m > point.y_m):
            x_at_y = (second.x_m - first.x_m) * (point.y_m - first.y_m) / (
                second.y_m - first.y_m
            ) + first.x_m
            if point.x_m <= x_at_y:
                crossings += 1
    return crossings % 2 == 1
