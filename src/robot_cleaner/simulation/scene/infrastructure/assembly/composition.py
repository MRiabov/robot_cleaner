"""Aggregate compilation and composition contract helpers."""

from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Vec3
from robot_cleaner.simulation.scene.features.front_garden.aggregates import (
    GardenAggregateInput,
    GardenRegion,
)
from robot_cleaner.simulation.scene.features.house_structure.aggregates import (
    HouseAggregateInput,
    HouseStructuralMember,
)
from robot_cleaner.simulation.scene.features.openings.aggregates import (
    WindowAssemblyInput,
    WindowMember,
)
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.infrastructure.anchors import (
    AnchorConnection,
    AnchorConnectionType,
    DoorThresholdAnchor,
    ExtensionAttachmentAnchor,
    FoundationAnchor,
    GateAnchor,
    PathAnchor,
    StepAnchor,
    TerrainSupportAnchor,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.aggregates import (
    ResidentialAggregateInput,
    compile_scene_objects,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.composition_models import (
    AdjacencyExpectation,
    ClearanceExpectation,
    SceneCompositionContract,
    SupportExpectation,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import SceneGeometry
from robot_cleaner.simulation.scene.models import SceneObject


def _compile_generated_objects(objects: list[SceneObject]) -> tuple[SceneObject, ...]:
    """Compile generated scene objects through restricted house, window, and job site aggregates."""
    house_records = [
        item
        for item in objects
        if item.semantic_id.startswith("house.")
        and not item.semantic_id.startswith("house.window.")
    ]
    window_records = [
        item for item in objects if item.semantic_id.startswith("house.window.")
    ]
    job_site_scene_objects = [
        item for item in objects if not item.semantic_id.startswith("house.")
    ]
    if not house_records or not job_site_scene_objects:
        raise ValueError(
            "generated scene must provide house and job site aggregate roots"
        )
    shared_geometry_by_id: dict[str, SceneGeometry] = {
        item.semantic_id: item.geometry.shared_geometry for item in objects
    }
    house = _house_aggregate(house_records, shared_geometry_by_id)
    window_groups: dict[str, list[SceneObject]] = {}
    for item in window_records:
        window_groups.setdefault(_window_assembly_id(item.semantic_id), []).append(item)
    windows = tuple(
        WindowAssemblyInput(
            aggregate_id=f"window.{window_id}",
            house_aggregate_id=house.aggregate_id,
            host_member_id=house.root_member_id,
            # A subdivided operable assembly owns the fixed opening members,
            # moving sash, paired stays, closed-seat rebate, and one visual
            # film mesh per dirty pane. Keep the graph finitely bounded.
            maximum_members=40,
            members=tuple(
                WindowMember(
                    semantic_id=item.semantic_id,
                    geometry=shared_geometry_by_id[item.semantic_id],
                    interaction_role=item.interaction_role,
                )
                for item in sorted(records, key=lambda item: item.semantic_id)
            ),
        )
        for window_id, records in sorted(window_groups.items())
    )
    job_site_root = next(
        (
            item
            for item in job_site_scene_objects
            if item.semantic_id == "job_site.road"
        ),
        job_site_scene_objects[0],
    )
    garden = _job_site_aggregate(
        job_site_root, job_site_scene_objects, shared_geometry_by_id
    )
    return compile_scene_objects(
        ResidentialAggregateInput(houses=(house,), windows=windows, gardens=(garden,)),
        objects,
        shared_geometry_by_id=shared_geometry_by_id,
    )


def _window_assembly_id(semantic_id: str) -> str:
    """Return the opening-level owner of one bounded window member."""
    member_stems = {"frame", "pane", "sill", "mullion", "transom", "reveal", "lintel"}
    parts = semantic_id.split(".")
    for index, part in enumerate(parts):
        if part in member_stems:
            return ".".join(parts[:index])
    raise ValueError(f"window member lacks an assembly stem: {semantic_id}")


def _house_aggregate(
    records: list[SceneObject], shared_geometry_by_id: dict[str, SceneGeometry]
) -> HouseAggregateInput:
    root_id = "house.main"
    identifiers = {item.semantic_id for item in records}
    children = _children_by_parent(records, root_id, identifiers)
    return HouseAggregateInput(
        aggregate_id="house.main.aggregate",
        root_member_id=root_id,
        members=tuple(
            HouseStructuralMember(
                semantic_id=item.semantic_id,
                geometry=shared_geometry_by_id[item.semantic_id],
                child_ids=children[item.semantic_id],
                interaction_role=item.interaction_role,
            )
            for item in sorted(records, key=lambda item: item.semantic_id)
        ),
    )


def _job_site_aggregate(
    root: SceneObject,
    records: list[SceneObject],
    shared_geometry_by_id: dict[str, SceneGeometry],
) -> GardenAggregateInput:
    identifiers = {item.semantic_id for item in records}
    children = _children_by_parent(records, root.semantic_id, identifiers)
    return GardenAggregateInput(
        aggregate_id="job-job_site.garden.aggregate",
        root_region_id=root.semantic_id,
        regions=tuple(
            GardenRegion(
                semantic_id=item.semantic_id,
                geometry=shared_geometry_by_id[item.semantic_id],
                child_ids=children[item.semantic_id],
                interaction_role=item.interaction_role,
            )
            for item in sorted(records, key=lambda item: item.semantic_id)
        ),
    )


def _children_by_parent(
    records: list[SceneObject], root_id: str, identifiers: set[str]
) -> dict[str, tuple[str, ...]]:
    children: dict[str, list[str]] = {identifier: [] for identifier in identifiers}
    for item in records:
        parent = item.parent_id if item.parent_id in identifiers else root_id
        if item.semantic_id != root_id:
            children[parent].append(item.semantic_id)
    return {
        identifier: tuple(sorted(values)) for identifier, values in children.items()
    }


def _composition_contract(
    objects: tuple[SceneObject, ...],
    translation: Point2D,
    gate_position: Point2D,
    terrain: HeightFieldTerrain,
) -> SceneCompositionContract:
    """Declare compiled completeness and the intentional world frame interface contract."""

    def point(x_m: float, y_m: float, z_m: float) -> Vec3:
        return Vec3(
            x_m=x_m + translation.x_m,
            y_m=y_m + translation.y_m,
            z_m=z_m,
        )

    def vector(x_m: float, y_m: float, z_m: float) -> Vec3:
        return Vec3(x_m=x_m, y_m=y_m, z_m=z_m)

    def support_point(x_m: float, y_m: float) -> Vec3:
        position = point(x_m, y_m, 0.0)
        return position.model_copy(
            update={"z_m": terrain.height_at_m(position.x_m, position.y_m)}
        )

    up, outward, inward = (
        vector(0.0, 0.0, 1.0),
        vector(0.0, -1.0, 0.0),
        vector(0.0, 1.0, 0.0),
    )
    anchors = (
        FoundationAnchor(
            anchor_id="foundation",
            owner_id="house.main",
            position=point(6.0, 8.0, 0.0),
            outward_normal=up,
            footprint=(
                point(1.0, 7.0, 0.0),
                point(11.0, 7.0, 0.0),
                point(6.0, 13.0, 0.0),
            ),
            datum_z_m=0.0,
        ),
        TerrainSupportAnchor(
            anchor_id="terrain-support",
            owner_id="terrain.job-job_site.heightfield",
            position=point(6.0, 8.0, 0.0),
            outward_normal=up,
        ),
        DoorThresholdAnchor(
            anchor_id="door",
            owner_id="house.door.front",
            position=point(5.45, 7.3, 0.0),
            outward_normal=outward,
        ),
        StepAnchor(
            anchor_id="step-door",
            owner_id="entry.steps",
            position=point(5.45, 7.3, 0.0),
            outward_normal=inward,
        ),
        StepAnchor(
            anchor_id="step-path",
            owner_id="entry.steps",
            position=point(5.45, 7.8, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="path-step",
            owner_id="terrain.entrance-path",
            position=point(5.45, 7.8, 0.0),
            outward_normal=inward,
        ),
        GateAnchor(
            anchor_id="gate",
            owner_id="access.front-gate",
            position=point(gate_position.x_m, gate_position.y_m, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="path-gate",
            owner_id="terrain.front-gate-path",
            position=point(gate_position.x_m, gate_position.y_m, 0.0),
            outward_normal=inward,
        ),
        ExtensionAttachmentAnchor(
            anchor_id="extension",
            owner_id="rear.extension",
            position=point(6.0, 13.3, 0.0),
            outward_normal=vector(0.0, 1.0, 0.0),
        ),
        ExtensionAttachmentAnchor(
            anchor_id="house-extension",
            owner_id="house.main",
            position=point(6.0, 13.3, 0.0),
            outward_normal=vector(0.0, -1.0, 0.0),
        ),
    )
    connections = (
        AnchorConnection(
            connection_id="foundation-terrain",
            anchor_connection_type=AnchorConnectionType.FOUNDATION_TERRAIN,
            source_anchor_id="foundation",
            target_anchor_id="terrain-support",
            source_owner_id="house.main",
            target_owner_id="terrain.job-job_site.heightfield",
        ),
        AnchorConnection(
            connection_id="door-step",
            anchor_connection_type=AnchorConnectionType.DOOR_STEP,
            source_anchor_id="door",
            target_anchor_id="step-door",
            source_owner_id="house.door.front",
            target_owner_id="entry.steps",
        ),
        AnchorConnection(
            connection_id="step-path",
            anchor_connection_type=AnchorConnectionType.STEP_PATH,
            source_anchor_id="step-path",
            target_anchor_id="path-step",
            source_owner_id="entry.steps",
            target_owner_id="terrain.entrance-path",
        ),
        AnchorConnection(
            connection_id="gate-path",
            anchor_connection_type=AnchorConnectionType.GATE_PATH,
            source_anchor_id="gate",
            target_anchor_id="path-gate",
            source_owner_id="access.front-gate",
            target_owner_id="terrain.front-gate-path",
        ),
        AnchorConnection(
            connection_id="extension-house",
            anchor_connection_type=AnchorConnectionType.EXTENSION_HOUSE,
            source_anchor_id="extension",
            target_anchor_id="house-extension",
            source_owner_id="rear.extension",
            target_owner_id="house.main",
        ),
    )
    has_driveway = any(item.semantic_id == "terrain.driveway" for item in objects)
    support_expectations = (
        *(
            (
                SupportExpectation(
                    scene_object_id="terrain.driveway",
                    support_geometry_id="terrain.job-job_site.heightfield",
                    contact_point=support_point(3.0, 3.75),
                ),
            )
            if has_driveway
            else ()
        ),
        SupportExpectation(
            scene_object_id="terrain.entrance-path",
            support_geometry_id="terrain.job-job_site.heightfield",
            contact_point=support_point(5.45, 7.3),
        ),
    )
    return SceneCompositionContract(
        compiled_scene_object_ids=tuple(item.semantic_id for item in objects),
        anchors=anchors,
        connections=connections,
        support_expectations=support_expectations,
        exclusive_scene_object_ids=("vehicle.property-owner", "rear.shed"),
        clearance_expectations=(
            ClearanceExpectation(
                first_scene_object_id="vehicle.property-owner",
                second_scene_object_id="rear.shed",
                minimum_clearance_m=2.0,
            ),
        ),
        adjacency_expectations=tuple(
            AdjacencyExpectation(
                scene_object_id=item.semantic_id,
                support_scene_object_id=tag.removeprefix("adjacent-support:"),
                maximum_standoff_m=0.25,
            )
            for item in objects
            for tag in item.tags
            if tag.startswith("adjacent-support:")
        ),
        context_scene_object_ids=("rear.extension",),
    )
