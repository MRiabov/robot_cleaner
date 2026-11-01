"""The scene's published data models: one semantic scene object and one scene specification."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.policy.features.navigation.models import WindowApproachPose
from robot_cleaner.shared.geometry.primitives.primitives import Point2D, Polygon2D
from robot_cleaner.simulation.scene.features.backyard.access_models import (
    ResidentialAccessPlan,
)
from robot_cleaner.simulation.scene.features.front_garden.garden_models import (
    ResidentialGardenComposition,
)
from robot_cleaner.simulation.scene.features.front_garden.operable_gate_models import (
    OperableGateMotion,
)
from robot_cleaner.simulation.scene.features.glazing.models import PolygonPaneGeometry
from robot_cleaner.simulation.scene.features.glazing.operable_window_models import (
    OperableWindowMotion,
)
from robot_cleaner.simulation.scene.features.house_structure.models import (
    BoxGeometry,
    GablePrismGeometry,
    HipRoofGeometry,
)
from robot_cleaner.simulation.scene.features.openings.models import (
    ResidentialPaneSoiling,
    ResidentialPaneSurface,
)
from robot_cleaner.simulation.scene.features.terrain.models import (
    HeightFieldTerrain,
    ResidentialTerrainProfile,
)
from robot_cleaner.simulation.scene.features.vegetation.models import VegetationGeometry
from robot_cleaner.simulation.scene.infrastructure.assembly.composition_models import (
    SceneCompositionContract,
)
from robot_cleaner.simulation.scene.infrastructure.construction.generation_profile import (
    SceneDifficulty,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.topology import (
    ResidentialJobSiteTopology,
)


class InteractionRole(StrEnum):
    """Physics interaction role owned by the simulator adapter."""

    DYNAMIC_RIGID = "DYNAMIC_RIGID"
    STATIC_COLLIDABLE = "STATIC_COLLIDABLE"
    KINEMATIC_VISUAL = "KINEMATIC_VISUAL"


class SceneObjectType(StrEnum):
    """Stable semantic categories for procedurally composed residential context."""

    HOUSE = "HOUSE"
    ELEVATION_WALL = "ELEVATION_WALL"
    ROOF = "ROOF"
    ROOF_RIDGE = "ROOF_RIDGE"
    ROOF_FASCIA = "ROOF_FASCIA"
    ROOF_SOFFIT = "ROOF_SOFFIT"
    GABLE = "GABLE"
    WINDOW_FRAME = "WINDOW_FRAME"
    WINDOW_SILL = "WINDOW_SILL"
    BAY = "BAY"
    PORCH = "PORCH"
    TERRAIN = "TERRAIN"
    CHIMNEY = "CHIMNEY"
    GUTTER = "GUTTER"
    DOWNPIPE = "DOWNPIPE"
    PANE = "PANE"
    DOOR = "DOOR"
    EXTENSION = "EXTENSION"
    DRIVEWAY = "DRIVEWAY"
    PATH = "PATH"
    LAWN = "LAWN"
    SOIL_BED = "SOIL_BED"
    PATIO = "PATIO"
    GRAVEL = "GRAVEL"
    WALL = "WALL"
    FENCE = "FENCE"
    GATE = "GATE"
    STEP = "STEP"
    TREE_TRUNK = "TREE_TRUNK"
    TREE_ROOT = "TREE_ROOT"
    TREE_BRANCH = "TREE_BRANCH"
    TREE_CANOPY = "TREE_CANOPY"
    VEHICLE = "VEHICLE"
    SHED = "SHED"
    GREENHOUSE = "GREENHOUSE"
    UTILITY = "UTILITY"
    OVERHEAD_WIRE = "OVERHEAD_WIRE"
    RAILING = "RAILING"
    HEDGE = "HEDGE"
    SHRUB = "SHRUB"
    PLANT = "PLANT"
    PLANTER = "PLANTER"
    BICYCLE = "BICYCLE"
    BIN = "BIN"
    CANOPY = "CANOPY"
    CLUTTER = "CLUTTER"
    ROAD = "ROAD"
    FOOTPATH = "FOOTPATH"
    DRAIN = "DRAIN"
    NEIGHBOUR_HOUSE = "NEIGHBOUR_HOUSE"
    WATER_EXCLUSION = "WATER_EXCLUSION"
    PERGOLA = "PERGOLA"
    RAISED_BED = "RAISED_BED"
    CLOTHESLINE = "CLOTHESLINE"
    STORAGE = "STORAGE"
    COMPOST = "COMPOST"
    WATER_SOURCE = "WATER_SOURCE"
    PANE_SOILING = "PANE_SOILING"
    INTERIOR_BACKDROP = "INTERIOR_BACKDROP"
    CURTAIN = "CURTAIN"
    LAMP = "LAMP"
    INTERIOR_DECOR = "INTERIOR_DECOR"


class WaterSupplyMode(StrEnum):
    """Generated job water source, independent from the valve channel state."""

    HOSE_CONNECTED = "HOSE_CONNECTED"
    TANK_RESERVE = "TANK_RESERVE"


class DynamicJobSiteResponse(StrEnum):
    """Expected safe policy response to a generated occupied job site change."""

    REPLAN = "REPLAN"
    SKIP = "SKIP"
    STOP = "STOP"
    INTERVENTION = "INTERVENTION"


class DynamicJobSiteChange(BaseModel):
    """Replayable simulation-time event tied to compiled semantic objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    event_id: Annotated[str, Field(min_length=1)]
    trigger_time_s: Annotated[float, Field(gt=0.0)]
    affected_scene_object_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    invalidates: Annotated[tuple[str, ...], Field(min_length=1)]
    expected_response: DynamicJobSiteResponse


class ResidentialJobSpecification(BaseModel):
    """Generated counted job attempts and repeatable job site change inputs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    task_revision: Annotated[str, Field(min_length=1)]
    target_pane_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    eligible_pane_count: Annotated[int, Field(ge=1)]
    required_pane_count: Annotated[int, Field(ge=1)]
    expected_manual_pane_count: Annotated[int, Field(ge=0)]
    water_supply_mode: WaterSupplyMode
    dynamic_job_site_changes: tuple[DynamicJobSiteChange, ...] = ()

    @model_validator(mode="after")
    def require_coherent_target_pane_count(self) -> "ResidentialJobSpecification":
        if len(self.target_pane_ids) != len(set(self.target_pane_ids)):
            raise ValueError("TASK_TARGET_PANE_DUPLICATE")
        if self.required_pane_count > self.eligible_pane_count:
            raise ValueError("TASK_REQUIRED_EXCEEDS_ELIGIBLE")
        if len(self.target_pane_ids) != self.required_pane_count:
            raise ValueError("TASK_TARGET_PANE_COUNT_MISMATCH")
        return self


class SceneObject(BaseModel):
    """One semantic residential scene object without simulator-specific entity indexes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    scene_object_type: SceneObjectType
    interaction_role: InteractionRole
    geometry: Annotated[
        BoxGeometry
        | VegetationGeometry
        | GablePrismGeometry
        | HipRoofGeometry
        | PolygonPaneGeometry,
        Field(discriminator="geometry_type"),
    ]
    material: MountingSurfaceMaterial | None = None
    owner: Annotated[str, Field(min_length=1)]
    parent_id: str | None = None
    # Whether this object's visible top surface is a region of the scene's one
    # height field rather than a separate solid. The generator declares it; every
    # consumer (exporter, Genesis loader, MuJoCo builder) reads it. A backend
    # must not reconstruct this from semantic-id sets of its own.
    terrain_region: bool = False
    protected: bool = False
    reachable: bool | None = None
    tags: tuple[str, ...] = ()


class ResidentialSceneSpec(BaseModel):
    """Canonical repeatable scene output consumed by validators and adapters."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    generator_revision: Annotated[str, Field(min_length=1)]
    asset_catalog_revision: Annotated[str, Field(min_length=1)]
    profile_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)] = "job_site.local"
    difficulty: SceneDifficulty
    terrain_profile: ResidentialTerrainProfile
    terrain: HeightFieldTerrain
    active_lot: Polygon2D
    topology: ResidentialJobSiteTopology | None = None
    garden: ResidentialGardenComposition | None = None
    access_plan: ResidentialAccessPlan
    stay_region: Polygon2D
    no_go_regions: tuple[Polygon2D, ...]
    safe_job_completion_pose: Point2D
    approach_poses: tuple[WindowApproachPose, ...]
    job_specification: ResidentialJobSpecification
    pane_surfaces: tuple[ResidentialPaneSurface, ...]
    pane_soiling: tuple[ResidentialPaneSoiling, ...] = ()
    operable_window_states: tuple[OperableWindowMotion, ...] = ()
    operable_gate_states: tuple[OperableGateMotion, ...] = ()
    objects: tuple[SceneObject, ...]
    composition: "SceneCompositionContract | None" = None
    generation_decisions: tuple[str, ...]
    feature_tags: tuple[str, ...]

    @model_validator(mode="after")
    def validate_identifiers(self) -> "ResidentialSceneSpec":
        """Keep semantic objects and task targets stable and unambiguous."""
        identifiers = [item.semantic_id for item in self.objects]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("scene semantic identifiers must be unique")
        if any(pose.frame_id != self.frame_id for pose in self.approach_poses):
            raise ValueError("approach poses must use the scene frame")
        known_ids = set(identifiers)
        for access in self.access_plan.backyard_accesses:
            if access.passage_id not in known_ids:
                raise ValueError("BACKYARD_ACCESS_MISSING_PASSAGE")
            if access.gate_id is not None and access.gate_id not in known_ids:
                raise ValueError("BACKYARD_ACCESS_MISSING_GATE")
        pane_surface_ids = [surface.pane_id for surface in self.pane_surfaces]
        if len(pane_surface_ids) != len(set(pane_surface_ids)):
            raise ValueError("O3_PANE_SURFACE_DUPLICATE")
        if set(pane_surface_ids) - known_ids:
            raise ValueError("O3_PANE_SURFACE_UNKNOWN_PANE")
        if set(self.job_specification.target_pane_ids) - known_ids:
            raise ValueError("job specification references an unknown target pane")
        if set(self.job_specification.target_pane_ids) - set(pane_surface_ids):
            raise ValueError("TASK_TARGET_MISSING_PANE_SURFACE")
        soiled_pane_ids = [item.pane_id for item in self.pane_soiling]
        soiling_visual_ids = [
            visual_id
            for item in self.pane_soiling
            for visual_id in item.visual_scene_object_ids
        ]
        if len(soiled_pane_ids) != len(set(soiled_pane_ids)):
            raise ValueError("PANE_SOILING_DUPLICATE_PANE")
        if len(soiling_visual_ids) != len(set(soiling_visual_ids)):
            raise ValueError("PANE_SOILING_DUPLICATE_VISUAL")
        if set(soiled_pane_ids) - set(pane_surface_ids):
            raise ValueError("PANE_SOILING_UNKNOWN_PANE")
        if set(soiling_visual_ids) - known_ids:
            raise ValueError("PANE_SOILING_UNKNOWN_VISUAL")
        pane_windows = {
            surface.pane_id: surface.window_id for surface in self.pane_surfaces
        }
        if any(
            pane_windows[item.pane_id] != item.window_id for item in self.pane_soiling
        ):
            raise ValueError("PANE_SOILING_WINDOW_MISMATCH")
        objects_by_id = {item.semantic_id: item for item in self.objects}
        if any(
            objects_by_id[visual_id].scene_object_type
            is not SceneObjectType.PANE_SOILING
            or objects_by_id[visual_id].parent_id != item.pane_id
            for item in self.pane_soiling
            for visual_id in item.visual_scene_object_ids
        ):
            raise ValueError("PANE_SOILING_VISUAL_MISMATCH")
        operating_pane_ids = [
            run_state.pane_id for run_state in self.operable_window_states
        ]
        if len(operating_pane_ids) != len(set(operating_pane_ids)):
            raise ValueError("O4_OPERABLE_PANE_POSITION_DUPLICATE")
        if set(operating_pane_ids) - known_ids:
            raise ValueError("O4_OPERABLE_POSITION_UNKNOWN_PANE")
        hardware_ids = {
            hardware_id
            for run_state in self.operable_window_states
            for hardware_id in run_state.hardware_ids
        }
        if hardware_ids - known_ids:
            raise ValueError("O4_OPERABLE_POSITION_UNKNOWN_HARDWARE")
        if set(operating_pane_ids) & set(self.job_specification.target_pane_ids):
            raise ValueError("O4_OPEN_PANE_CANNOT_BE_CLEANING_TARGET")
        operating_gate_ids = [
            run_state.gate_id for run_state in self.operable_gate_states
        ]
        if len(operating_gate_ids) != len(set(operating_gate_ids)):
            raise ValueError("O5_OPERABLE_GATE_POSITION_DUPLICATE")
        if set(operating_gate_ids) - known_ids:
            raise ValueError("O5_OPERABLE_GATE_POSITION_UNKNOWN_GATE")
        moving_gate_member_ids = {
            member_id
            for run_state in self.operable_gate_states
            for member_id in run_state.moving_member_ids
        }
        if moving_gate_member_ids - known_ids:
            raise ValueError("O5_OPERABLE_GATE_POSITION_UNKNOWN_MEMBER")
        if any(
            set(event.affected_scene_object_ids) - known_ids
            for event in self.job_specification.dynamic_job_site_changes
        ):
            raise ValueError(
                "dynamic job specification references an unknown scene object"
            )
        return self
