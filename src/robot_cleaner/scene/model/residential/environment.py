"""Versioned, simulator-neutral contracts for generated residential sites."""

from __future__ import annotations

from enum import StrEnum
from functools import cached_property
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.contracts.jobs.navigation import (
    Point2D,
    Polygon2D,
    WindowApproachPose,
)
from robot_cleaner.scene.model.geometry import (
    Bounds3D,
    ExtrudedPolygon,
    OrientedBox,
    Transform3D,
    TriangleMeshGeometry,
    Vec3,
    _bounds_from_array,
    _oriented_box_bounds_array,
    world_bounds,
)
from robot_cleaner.scene.model.materials import SurfaceMaterial
from robot_cleaner.scene.model.residential.access import ResidentialAccessPlan
from robot_cleaner.scene.model.residential.anchors import (
    AnchorConnection,
    ResidentialAnchor,
)
from robot_cleaner.scene.model.residential.garden import ResidentialGardenComposition
from robot_cleaner.scene.model.residential.openings import (
    ResidentialPaneSoiling,
    ResidentialPaneSurface,
)
from robot_cleaner.scene.model.residential.operable_gates import OperableGateState
from robot_cleaner.scene.model.residential.operable_windows import OperableWindowState
from robot_cleaner.scene.model.residential.topology import ResidentialSiteTopology


class InteractionRole(StrEnum):
    """Physics/materialization role owned by the simulator adapter."""

    DYNAMIC_RIGID = "DYNAMIC_RIGID"
    STATIC_COLLIDABLE = "STATIC_COLLIDABLE"
    KINEMATIC_VISUAL = "KINEMATIC_VISUAL"


class SceneObjectKind(StrEnum):
    """Stable semantic categories for procedurally composed residential context."""

    HOUSE = "HOUSE"
    FACADE = "FACADE"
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


class VegetationForm(StrEnum):
    """Low-resolution procedural forms that remain recognisable after decimation."""

    TRUNK = "TRUNK"
    ROOT = "ROOT"
    BRANCH = "BRANCH"
    CANOPY = "CANOPY"
    HEDGE = "HEDGE"
    SHRUB = "SHRUB"
    TOPIARY = "TOPIARY"
    PLANT = "PLANT"


class HeightFieldTerrain(BaseModel):
    """Deterministic local-frame terrain sampled for rendering and collision.

    Samples are signed integral height units.  `vertical_scale_m` converts them
    into metres, keeping the scene manifest compact and avoiding simulator
    specific terrain handles in policy code.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    origin_x_m: float
    origin_y_m: float
    horizontal_scale_m: Annotated[float, Field(gt=0.0)]
    vertical_scale_m: Annotated[float, Field(gt=0.0)]
    height_samples: tuple[tuple[int, ...], ...]

    @model_validator(mode="after")
    def validate_height_samples(self) -> "HeightFieldTerrain":
        """Require a rectangular grid suitable for Genesis height-field input."""
        if len(self.height_samples) < 2 or len(self.height_samples[0]) < 2:
            raise ValueError("terrain height field must contain at least a 2 by 2 grid")
        width = len(self.height_samples[0])
        if any(len(row) != width for row in self.height_samples):
            raise ValueError("terrain height field rows must have equal width")
        return self

    def height_at_m(self, x_m: float, y_m: float) -> float:
        """Return the nearest deterministic terrain sample in metres."""
        x_index = round((x_m - self.origin_x_m) / self.horizontal_scale_m)
        y_index = round((y_m - self.origin_y_m) / self.horizontal_scale_m)
        x_index = min(max(x_index, 0), len(self.height_samples) - 1)
        y_index = min(max(y_index, 0), len(self.height_samples[0]) - 1)
        return self.height_samples[x_index][y_index] * self.vertical_scale_m


class ResidentialTerrainProfile(BaseModel):
    """Neutral selection and support intent for a residential ground family.

    This is deliberately a semantic request, not a Genesis morph configuration.
    A simulator adapter maps the named case and difficulty to a pinned terrain
    family, then records the resulting :class:`HeightFieldTerrain` samples.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    profile_id: Annotated[str, Field(min_length=1)]
    terrain_case: Annotated[str, Field(min_length=1)]
    difficulty: Annotated[int, Field(ge=0, le=3)]
    generation_seed: Annotated[int, Field(ge=0)]
    support_intent: Annotated[str, Field(min_length=1)]
    frontage_grade_case: Annotated[str, Field(min_length=1)]
    # Requested signed terrain-severity band. Positive values raise the house
    # above the road and negative values lower it. For steep frontages the
    # realized house-to-road elevation is capped in magnitude; evidence records
    # the resulting signed macro grade separately from this request.
    frontage_grade_deg: Annotated[float, Field(ge=-30.0, le=30.0)]
    frontage_transition: Annotated[str, Field(min_length=1)]
    frontage_sampled_offset_m: Annotated[float | None, Field(ge=-1.5, le=1.5)] = None
    frontage_offset_distribution_revision: Annotated[
        str | None, Field(min_length=1)
    ] = None
    frontage_offset_stddev_m: Annotated[float | None, Field(gt=0.0)] = None
    frontage_target_rise_m: float | None = None
    frontage_elevation_cap_m: Annotated[float | None, Field(gt=0.0)] = None
    frontage_road_datum_y_m: float | None = None
    frontage_house_pad_datum_y_m: float | None = None
    frontage_road_surface_height_m: float | None = None
    frontage_road_base_height_m: float | None = None
    frontage_road_lower_edge_y_m: float | None = None
    frontage_road_upper_edge_y_m: float | None = None
    frontage_access_start_y_m: float | None = None
    frontage_grid_resolution_m: float | None = None
    frontage_grid_adjustment_m: float = 0.0

    @model_validator(mode="after")
    def validate_frontage_offset_distribution(self) -> "ResidentialTerrainProfile":
        distribution_fields = (
            self.frontage_sampled_offset_m,
            self.frontage_offset_distribution_revision,
            self.frontage_offset_stddev_m,
        )
        if any(value is not None for value in distribution_fields) and not all(
            value is not None for value in distribution_fields
        ):
            raise ValueError("O1_FRONTAGE_OFFSET_DISTRIBUTION_INCOMPLETE")
        return self


class BoxGeometry(BaseModel):
    """Local-frame box with an explicit orientation for architectural members.

    The box remains the collision proxy primitive.  Its `roll_deg` and `pitch_deg`
    support physically modelled pitched roofs and sloped architectural members;
    they are not a visual-only transform.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["BOX"] = "BOX"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    size_x_m: Annotated[float, Field(gt=0.0)]
    size_y_m: Annotated[float, Field(gt=0.0)]
    size_z_m: Annotated[float, Field(gt=0.0)]
    roll_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    pitch_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Return Genesis-compatible intrinsic XYZ Euler angles in degrees."""
        return (self.roll_deg, self.pitch_deg, self.yaw_deg)

    @property
    def shared_geometry(self) -> OrientedBox:
        """Expose the transitional box through the shared GEO-1 vocabulary."""
        return OrientedBox(
            size_x_m=self.size_x_m,
            size_y_m=self.size_y_m,
            size_z_m=self.size_z_m,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                ),
                roll_deg=self.roll_deg,
                pitch_deg=self.pitch_deg,
                yaw_deg=self.yaw_deg,
            ),
        )

    @property
    def world_bounds(self) -> Bounds3D:
        """Return centrally-derived bounds rather than a semantic-specific cache."""
        return _bounds_from_array(
            _oriented_box_bounds_array(
                (self.center_x_m, self.center_y_m, self.center_z_m),
                (self.size_x_m, self.size_y_m, self.size_z_m),
                self.euler_deg,
            )
        )

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return whether two horizontal footprints overlap with positive area."""
        return (
            abs(self.center_x_m - other.center_x_m)
            < (self.size_x_m + other.size_x_m) / 2.0
            and abs(self.center_y_m - other.center_y_m)
            < (self.size_y_m + other.size_y_m) / 2.0
        )


class VegetationGeometry(BoxGeometry):
    """Conservative bounds plus one deterministic recognisable vegetation mesh."""

    geometry_type: Literal["VEGETATION"] = "VEGETATION"
    form: VegetationForm
    variation_seed: Annotated[int, Field(ge=0)]

    @cached_property
    def shared_geometry(self) -> TriangleMeshGeometry:  # type: ignore[reportIncompatibleMethodOverride]
        """Compile the bounded form through the shared triangle-mesh vocabulary."""
        from robot_cleaner.scene.geometry.vegetation import build_vegetation_mesh

        return build_vegetation_mesh(
            form=self.form.value,
            size_m=(self.size_x_m, self.size_y_m, self.size_z_m),
            variation_seed=self.variation_seed,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m,
                    y_m=self.center_y_m,
                    z_m=self.center_z_m,
                ),
                roll_deg=self.roll_deg,
                pitch_deg=self.pitch_deg,
                yaw_deg=self.yaw_deg,
            ),
        )


class GablePrismGeometry(BaseModel):
    """Watertight triangular-prism attic/gable geometry in the site frame."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["GABLE_PRISM"] = "GABLE_PRISM"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    size_x_m: Annotated[float, Field(gt=0.0)]
    size_y_m: Annotated[float, Field(gt=0.0)]
    size_z_m: Annotated[float, Field(gt=0.0)]
    pitch_deg: float = 0.0

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Match the oriented-box geometry interface for semantic consumers."""
        return (0.0, 0.0, 0.0)

    @property
    def shared_geometry(self) -> TriangleMeshGeometry:
        """Return a closed vertical triangular prism, not a horizontal extrusion."""
        half_x = self.size_x_m / 2.0
        half_y = self.size_y_m / 2.0
        half_z = self.size_z_m / 2.0
        return TriangleMeshGeometry(
            vertices=(
                Vec3(x_m=-half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=0.0, y_m=-half_y, z_m=half_z),
                Vec3(x_m=-half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=0.0, y_m=half_y, z_m=half_z),
            ),
            faces=(
                (0, 1, 2),
                (3, 5, 4),
                (0, 2, 5),
                (0, 5, 3),
                (1, 4, 5),
                (1, 5, 2),
                (0, 3, 4),
                (0, 4, 1),
            ),
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                )
            ),
        )

    @property
    def world_bounds(self) -> Bounds3D:
        """Return the centrally-derived envelope used by later generic queries."""
        bounds = world_bounds(self.shared_geometry)
        if bounds is None:
            raise RuntimeError("gable triangle mesh must define world bounds")
        return bounds

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return conservative footprint overlap for validation envelopes."""
        return (
            abs(self.center_x_m - other.center_x_m)
            < (self.size_x_m + other.size_x_m) / 2.0
            and abs(self.center_y_m - other.center_y_m)
            < (self.size_y_m + other.size_y_m) / 2.0
        )


class PolygonPaneGeometry(BaseModel):
    """A bounded vertical pane with an exact non-rectangular local outline.

    The neutral scene keeps architectural outline coordinates in the pane's
    horizontal/vertical local frame.  Its OpenUSD representation is a thin
    extruded polygon rotated into the site frame; this avoids claiming that a
    circle, arch or trapezoid is a rectangular collision proxy.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    geometry_type: Literal["POLYGON_PANE"] = "POLYGON_PANE"
    center_x_m: float
    center_y_m: float
    center_z_m: float
    vertices_xz_m: Annotated[tuple[tuple[float, float], ...], Field(min_length=3)]
    thickness_m: Annotated[float, Field(gt=0.0)]
    yaw_deg: Annotated[float, Field(ge=-180.0, le=180.0)] = 0.0

    @model_validator(mode="after")
    def validate_outline(self) -> "PolygonPaneGeometry":
        # Delegate simple-polygon and winding validation to the shared geometry
        # vocabulary at the domain boundary, not during USD rendering.
        _ = self.shared_geometry
        return self

    @property
    def euler_deg(self) -> tuple[float, float, float]:
        """Expose the site transform in the same form as architectural boxes."""
        return (90.0, 0.0, self.yaw_deg)

    @property
    def size_x_m(self) -> float:
        """Expose the exact outline span for legacy bounded consumers."""
        return max(point[0] for point in self.vertices_xz_m) - min(
            point[0] for point in self.vertices_xz_m
        )

    @property
    def size_y_m(self) -> float:
        """Return the physical pane thickness, not a visual approximation."""
        return self.thickness_m

    @property
    def size_z_m(self) -> float:
        """Expose the exact vertical outline span for bounded consumers."""
        return max(point[1] for point in self.vertices_xz_m) - min(
            point[1] for point in self.vertices_xz_m
        )

    @property
    def pitch_deg(self) -> float:
        """Retain the architectural geometry surface expected by shell reports."""
        return 0.0

    @property
    def shared_geometry(self) -> ExtrudedPolygon:
        """Return the exact vertical pane mesh used by OpenUSD and Genesis."""
        return ExtrudedPolygon(
            vertices_xy_m=self.vertices_xz_m,
            height_m=self.thickness_m,
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m,
                    y_m=self.center_y_m,
                    z_m=self.center_z_m,
                ),
                roll_deg=90.0,
                yaw_deg=self.yaw_deg,
            ),
        )

    @property
    def world_bounds(self) -> Bounds3D:
        """Return exact transformed outline bounds for policy consumers."""
        bounds = world_bounds(self.shared_geometry)
        if bounds is None:
            raise RuntimeError("polygon pane must define world bounds")
        return bounds

    def overlaps_xy(
        self,
        other: "BoxGeometry | GablePrismGeometry | HipRoofGeometry | PolygonPaneGeometry",
    ) -> bool:
        """Return conservative overlap using exact transformed footprint bounds."""
        first = self.world_bounds
        second = other.world_bounds
        return (
            first.minimum.x_m < second.maximum.x_m
            and second.minimum.x_m < first.maximum.x_m
            and first.minimum.y_m < second.maximum.y_m
            and second.minimum.y_m < first.maximum.y_m
        )


class HipRoofGeometry(BoxGeometry):
    """Watertight hipped roof envelope with a finite longitudinal ridge."""

    geometry_type: Literal["HIP_ROOF"] = "HIP_ROOF"

    @property
    def shared_geometry(self) -> TriangleMeshGeometry:  # type: ignore[reportIncompatibleMethodOverride]
        half_x = self.size_x_m / 2.0
        half_y = self.size_y_m / 2.0
        ridge_half_x = max(0.0, half_x - half_y)
        half_z = self.size_z_m / 2.0
        return TriangleMeshGeometry(
            vertices=(
                Vec3(x_m=-half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=-half_y, z_m=-half_z),
                Vec3(x_m=half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=-half_x, y_m=half_y, z_m=-half_z),
                Vec3(x_m=-ridge_half_x, y_m=0.0, z_m=half_z),
                Vec3(x_m=ridge_half_x, y_m=0.0, z_m=half_z),
            ),
            faces=(
                (0, 1, 5),
                (0, 5, 4),
                (3, 4, 5),
                (3, 5, 2),
                (0, 4, 3),
                (1, 2, 5),
                (0, 3, 2),
                (0, 2, 1),
            ),
            transform=Transform3D(
                translation=Vec3(
                    x_m=self.center_x_m, y_m=self.center_y_m, z_m=self.center_z_m
                )
            ),
        )


class SceneObject(BaseModel):
    """One semantic residential object without simulator-specific entity indexes."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    semantic_id: Annotated[str, Field(min_length=1)]
    kind: SceneObjectKind
    interaction_role: InteractionRole
    geometry: Annotated[
        BoxGeometry
        | VegetationGeometry
        | GablePrismGeometry
        | HipRoofGeometry
        | PolygonPaneGeometry,
        Field(discriminator="geometry_type"),
    ]
    material: SurfaceMaterial | None = None
    owner: Annotated[str, Field(min_length=1)]
    parent_id: str | None = None
    protected: bool = False
    reachable: bool | None = None
    tags: tuple[str, ...] = ()


class EnvironmentDifficulty(BaseModel):
    """Explicit orthogonal controls used to produce reproducible scene variation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    terrain: Annotated[int, Field(ge=0, le=3)] = 1
    access: Annotated[int, Field(ge=0, le=3)] = 1
    occlusion: Annotated[int, Field(ge=0, le=3)] = 1
    clutter: Annotated[int, Field(ge=0, le=3)] = 1
    vehicle_proximity: Annotated[int, Field(ge=0, le=3)] = 1


class WaterSupplyMode(StrEnum):
    """Generated job water source, independent from runtime valve state."""

    HOSE_CONNECTED = "HOSE_CONNECTED"
    TANK_RESERVE = "TANK_RESERVE"


class DynamicSiteResponse(StrEnum):
    """Expected safe policy response to a generated occupied-site change."""

    REPLAN = "REPLAN"
    SKIP = "SKIP"
    STOP = "STOP"
    INTERVENTION = "INTERVENTION"


class DynamicSiteMutationKind(StrEnum):
    """Supported deterministic mutation applied to one retained site object."""

    TRANSLATE = "TRANSLATE"


class DynamicSiteEventFamily(StrEnum):
    """Authored source of an occupied-site change, independent of response."""

    MOVABLE_OBJECT = "MOVABLE_OBJECT"
    VEHICLE = "VEHICLE"
    VEGETATION = "VEGETATION"


class DynamicSiteChange(BaseModel):
    """Replayable simulation-time event tied to compiled semantic objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    event_id: Annotated[str, Field(min_length=1)]
    event_family: DynamicSiteEventFamily
    trigger_time_s: Annotated[float, Field(gt=0.0)]
    affected_object_ids: Annotated[tuple[str, ...], Field(min_length=1, max_length=1)]
    invalidates: Annotated[tuple[str, ...], Field(min_length=1)]
    invalidated_route_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    mutation_kind: DynamicSiteMutationKind
    target_position: Point2D
    expected_response: DynamicSiteResponse


class ResidentialTaskTruth(BaseModel):
    """Generated task denominator and deterministic site-change inputs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    task_revision: Annotated[str, Field(min_length=1)]
    target_pane_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    eligible_pane_count: Annotated[int, Field(ge=1)]
    required_pane_count: Annotated[int, Field(ge=1)]
    expected_manual_pane_count: Annotated[int, Field(ge=0)]
    water_supply_mode: WaterSupplyMode
    dynamic_site_changes: tuple[DynamicSiteChange, ...] = ()

    @model_validator(mode="after")
    def require_coherent_denominator(self) -> "ResidentialTaskTruth":
        if len(self.target_pane_ids) != len(set(self.target_pane_ids)):
            raise ValueError("TASK_TARGET_PANE_DUPLICATE")
        if self.required_pane_count > self.eligible_pane_count:
            raise ValueError("TASK_REQUIRED_EXCEEDS_ELIGIBLE")
        if len(self.target_pane_ids) != self.required_pane_count:
            raise ValueError("TASK_TARGET_DENOMINATOR_MISMATCH")
        return self


class ResidentialGenerationProfile(BaseModel):
    """Constraints supplied to the compositional residential grammar.

    A profile describes a family of valid sites rather than a complete scene.
    A fixed seed selects one building form and a bounded subset of optional
    features, which permits large deterministic evaluation sets without losing
    the reference-derived constraints that motivated the profile.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    profile_id: Annotated[str, Field(min_length=1)]
    building_forms: Annotated[tuple[str, ...], Field(min_length=1)]
    required_features: tuple[str, ...] = ()
    optional_features: tuple[str, ...] = ()
    min_optional_features: Annotated[int, Field(ge=0)] = 0
    max_optional_features: Annotated[int, Field(ge=0)] = 0
    difficulty: EnvironmentDifficulty = EnvironmentDifficulty()
    source_reference: str | None = None

    @model_validator(mode="after")
    def validate_feature_sampling(self) -> "ResidentialGenerationProfile":
        """Keep supplied grammar constraints unambiguous and sampleable."""
        if len(set(self.building_forms)) != len(self.building_forms):
            raise ValueError("building forms must be unique")
        if len(set(self.required_features)) != len(self.required_features):
            raise ValueError("required features must be unique")
        if len(set(self.optional_features)) != len(self.optional_features):
            raise ValueError("optional features must be unique")
        if set(self.required_features) & set(self.optional_features):
            raise ValueError("required and optional features must not overlap")
        if self.min_optional_features > self.max_optional_features:
            raise ValueError("minimum optional features cannot exceed maximum")
        if self.max_optional_features > len(self.optional_features):
            raise ValueError("maximum optional features exceeds available features")
        return self


class ResidentialSceneSpec(BaseModel):
    """Canonical deterministic scene output consumed by validators and adapters."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    generator_revision: Annotated[str, Field(min_length=1)]
    asset_catalog_revision: Annotated[str, Field(min_length=1)]
    profile_id: Annotated[str, Field(min_length=1)]
    frame_id: Annotated[str, Field(min_length=1)] = "site.local"
    difficulty: EnvironmentDifficulty
    terrain_profile: ResidentialTerrainProfile
    terrain: HeightFieldTerrain
    active_lot: Polygon2D
    topology: ResidentialSiteTopology | None = None
    garden: ResidentialGardenComposition | None = None
    access_plan: ResidentialAccessPlan
    stay_region: Polygon2D
    no_go_regions: tuple[Polygon2D, ...]
    safe_completion_pose: Point2D
    approach_poses: tuple[WindowApproachPose, ...]
    task_truth: ResidentialTaskTruth
    pane_surfaces: tuple[ResidentialPaneSurface, ...]
    pane_soiling: tuple[ResidentialPaneSoiling, ...] = ()
    operable_window_states: tuple[OperableWindowState, ...] = ()
    operable_gate_states: tuple[OperableGateState, ...] = ()
    objects: tuple[SceneObject, ...]
    composition: "SceneCompositionEvidence | None" = None
    generation_decisions: tuple[str, ...]
    coverage_tags: tuple[str, ...]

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
        if set(self.task_truth.target_pane_ids) - known_ids:
            raise ValueError("task truth references an unknown target pane")
        if set(self.task_truth.target_pane_ids) - set(pane_surface_ids):
            raise ValueError("TASK_TARGET_MISSING_PANE_SURFACE")
        soiled_pane_ids = [item.pane_id for item in self.pane_soiling]
        soiling_visual_ids = [
            visual_id
            for item in self.pane_soiling
            for visual_id in item.visual_object_ids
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
            objects_by_id[visual_id].kind is not SceneObjectKind.PANE_SOILING
            or objects_by_id[visual_id].parent_id != item.pane_id
            for item in self.pane_soiling
            for visual_id in item.visual_object_ids
        ):
            raise ValueError("PANE_SOILING_VISUAL_MISMATCH")
        operating_pane_ids = [state.pane_id for state in self.operable_window_states]
        if len(operating_pane_ids) != len(set(operating_pane_ids)):
            raise ValueError("O4_OPERABLE_PANE_STATE_DUPLICATE")
        if set(operating_pane_ids) - known_ids:
            raise ValueError("O4_OPERABLE_STATE_UNKNOWN_PANE")
        hardware_ids = {
            hardware_id
            for state in self.operable_window_states
            for hardware_id in state.hardware_ids
        }
        if hardware_ids - known_ids:
            raise ValueError("O4_OPERABLE_STATE_UNKNOWN_HARDWARE")
        if set(operating_pane_ids) & set(self.task_truth.target_pane_ids):
            raise ValueError("O4_OPEN_PANE_CANNOT_BE_CLEANING_TARGET")
        operating_gate_ids = [state.gate_id for state in self.operable_gate_states]
        if len(operating_gate_ids) != len(set(operating_gate_ids)):
            raise ValueError("O5_OPERABLE_GATE_STATE_DUPLICATE")
        if set(operating_gate_ids) - known_ids:
            raise ValueError("O5_OPERABLE_GATE_STATE_UNKNOWN_GATE")
        moving_gate_member_ids = {
            member_id
            for state in self.operable_gate_states
            for member_id in state.moving_member_ids
        }
        if moving_gate_member_ids - known_ids:
            raise ValueError("O5_OPERABLE_GATE_STATE_UNKNOWN_MEMBER")
        if any(
            set(event.affected_object_ids) - known_ids
            for event in self.task_truth.dynamic_site_changes
        ):
            raise ValueError("dynamic task truth references an unknown object")
        if any(
            objects_by_id[semantic_id].interaction_role
            is not InteractionRole.DYNAMIC_RIGID
            for event in self.task_truth.dynamic_site_changes
            for semantic_id in event.affected_object_ids
        ):
            raise ValueError("dynamic task truth requires a dynamic rigid object")
        route_ids = {route.route_id for route in self.access_plan.routes}
        if any(
            set(event.invalidated_route_ids) - route_ids
            for event in self.task_truth.dynamic_site_changes
        ):
            raise ValueError("dynamic task truth references an unknown route")
        routes_by_id = {route.route_id: route for route in self.access_plan.routes}
        if any(
            not routes_by_id[route_id].executable
            for event in self.task_truth.dynamic_site_changes
            for route_id in event.invalidated_route_ids
        ):
            raise ValueError("dynamic task truth cannot replan a blocked route")
        return self


class SceneValidationReason(StrEnum):
    """Stable failures emitted before a generated scene reaches Genesis or policy."""

    DUPLICATE_IDENTIFIER = "DUPLICATE_IDENTIFIER"
    VISUAL_ROLE_INTERSECTION = "VISUAL_ROLE_INTERSECTION"
    MISSING_PARENT = "MISSING_PARENT"
    PANE_OUTSIDE_FACADE = "PANE_OUTSIDE_FACADE"
    INVALID_APPROACH_POSE = "INVALID_APPROACH_POSE"
    INVALID_PANE_OWNERSHIP = "INVALID_PANE_OWNERSHIP"
    INVALID_PANE_GEOMETRY = "INVALID_PANE_GEOMETRY"
    INCOMPLETE_PANE_PARTITION = "INCOMPLETE_PANE_PARTITION"
    MISSING_REACHABLE_PANE = "MISSING_REACHABLE_PANE"
    MISSING_UNREACHABLE_PANE = "MISSING_UNREACHABLE_PANE"
    INVALID_POLYGON = "INVALID_POLYGON"
    COMPOSITION_CYCLE = "COMPOSITION_CYCLE"
    MISSING_REFERENCE = "MISSING_REFERENCE"
    LOT_CONTEXT_ESCAPE = "LOT_CONTEXT_ESCAPE"
    UNSUPPORTED_OBJECT = "UNSUPPORTED_OBJECT"
    FLOATING_OBJECT = "FLOATING_OBJECT"
    UNINTENDED_INTERSECTION = "UNINTENDED_INTERSECTION"
    CLEARANCE_FAILURE = "CLEARANCE_FAILURE"
    INCOHERENT_JOIN = "INCOHERENT_JOIN"
    INVALID_PARTIAL_SCENE = "INVALID_PARTIAL_SCENE"
    INVALID_GARDEN_PLACEMENT = "INVALID_GARDEN_PLACEMENT"
    INVALID_ACCESS_PLAN = "INVALID_ACCESS_PLAN"
    INVALID_VEGETATION_ASSEMBLY = "INVALID_VEGETATION_ASSEMBLY"
    INVALID_INTERIOR_BACKGROUND = "INVALID_INTERIOR_BACKGROUND"
    INVALID_OBJECT_ADJACENCY = "INVALID_OBJECT_ADJACENCY"


class SupportExpectation(BaseModel):
    """One object contact expected to rest on a named central support surface."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_id: Annotated[str, Field(min_length=1)]
    support_geometry_id: Annotated[str, Field(min_length=1)]
    contact_point: Vec3
    tolerance_m: Annotated[float, Field(gt=0.0)] = 0.02


class ClearanceExpectation(BaseModel):
    """A required generic geometric clearance between two compiled objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    first_object_id: Annotated[str, Field(min_length=1)]
    second_object_id: Annotated[str, Field(min_length=1)]
    minimum_clearance_m: Annotated[float, Field(ge=0.0)]


class AdjacencyExpectation(BaseModel):
    """Require an object to remain beside a named wall or storage support."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    object_id: Annotated[str, Field(min_length=1)]
    support_object_id: Annotated[str, Field(min_length=1)]
    maximum_standoff_m: Annotated[float, Field(ge=0.0)]


class SceneCompositionEvidence(BaseModel):
    """Immutable aggregate and interface evidence validated before any consumer runs."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    compiled_object_ids: tuple[Annotated[str, Field(min_length=1)], ...]
    anchors: tuple[ResidentialAnchor, ...] = ()
    connections: tuple[AnchorConnection, ...] = ()
    support_expectations: tuple[SupportExpectation, ...] = ()
    exclusive_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    clearance_expectations: tuple[ClearanceExpectation, ...] = ()
    adjacency_expectations: tuple[AdjacencyExpectation, ...] = ()
    context_object_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()


class SceneValidationEvidence(BaseModel):
    """Structured reason, involved IDs, and numeric values for a composition check."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    reason: SceneValidationReason
    involved_ids: tuple[str, ...]
    numeric_values: dict[str, float] = Field(default_factory=dict)


class SceneValidationReport(BaseModel):
    """Machine-readable validation outcome retained with the generated manifest."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    valid: bool
    reasons: tuple[SceneValidationReason, ...] = ()
    evidence: tuple[SceneValidationEvidence, ...] = ()
    promoted_visual_ids: tuple[str, ...] = ()
