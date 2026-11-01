"""Digest-bound visual review contracts for Milestone 8 model-provider measurement."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

ISOLATED_VIEW_IDS = (
    "front",
    "rear",
    "left",
    "right",
    "top",
    "bottom",
    "perspective-north-east",
    "perspective-south-west",
)
SCENE_VIEW_IDS = (
    "overview",
    "street",
    "front-elevation-normal",
    "oblique",
    "robot-height",
    "cleaning-head",
    "side-access",
    "backyard",
)
M8_FINAL_VIEW_IDS = (
    "lot-entry",
    "front-garden-traverse",
    "front-elevation-normal",
    "front-elevation-oblique",
    "cleaning-head-front-elevation",
    "side-access-west",
    "side-access-east",
    "rear-garden-approach",
    "backyard-traverse",
    "rear-elevation",
    "frontage-grade",
)

CameraPose = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


def m8_final_camera_poses(
    specification: ResidentialSceneSpec,
) -> dict[str, CameraPose]:
    """Derive the canonical lot-local review cameras from neutral geometry."""
    objects = {item.semantic_id: item for item in specification.objects}
    house = objects["house.main"].geometry.world_frame_bounds
    rear = objects["garden.rear-ground"].geometry.world_frame_bounds
    entrance = objects["terrain.entrance-path"].geometry.world_frame_bounds
    cx = (house.minimum.x_m + house.maximum.x_m) / 2.0
    house_front_y = house.minimum.y_m
    frontage_z = specification.terrain.height_at_m(cx, house_front_y)
    windows = tuple(
        item.geometry.world_frame_bounds
        for item in specification.objects
        if item.semantic_id.startswith("house.window.front.")
        and item.semantic_id.endswith(".pane")
    )
    left_windows = tuple(
        item for item in windows if (item.minimum.x_m + item.maximum.x_m) / 2.0 < cx
    )
    front_elevation_x = (
        sum((item.minimum.x_m + item.maximum.x_m) / 2.0 for item in left_windows)
        / len(left_windows)
        if left_windows
        else cx
    )
    front_elevation_target = (front_elevation_x, house_front_y, frontage_z + 2.8)
    entrance_x = (entrance.minimum.x_m + entrance.maximum.x_m) / 2.0
    rear_target = (
        (rear.minimum.x_m + rear.maximum.x_m) / 2.0,
        (rear.minimum.y_m + rear.maximum.y_m) / 2.0,
        rear.minimum.z_m + 1.1,
    )

    def terrain_z(x_m: float, y_m: float, offset_m: float) -> float:
        return specification.terrain.height_at_m(x_m, y_m) + offset_m

    def passage_entry(semantic_id: str, fallback_side: float) -> CameraPose:
        passage_scene_object = objects.get(semantic_id)
        passage = (
            passage_scene_object.geometry.world_frame_bounds
            if passage_scene_object is not None
            else None
        )
        x_m = (
            (passage.minimum.x_m + passage.maximum.x_m) / 2.0
            if passage is not None
            else cx
            + fallback_side * ((house.maximum.x_m - house.minimum.x_m) / 2.0 + 0.75)
        )
        passage_min_y = passage.minimum.y_m if passage is not None else house_front_y
        passage_min_z = (
            passage.minimum.z_m
            if passage is not None
            else specification.terrain.height_at_m(x_m, house_front_y)
        )
        return (
            (
                x_m,
                passage_min_y - 5.0,
                terrain_z(x_m, passage_min_y - 5.0, 1.25),
            ),
            (x_m, passage_min_y + 1.2, passage_min_z + 1.0),
            (0.0, 0.0, 1.0),
        )

    return {
        "lot-entry": (
            (
                entrance_x,
                entrance.minimum.y_m - 1.0,
                terrain_z(entrance_x, entrance.minimum.y_m - 1.0, 1.25),
            ),
            (entrance_x, entrance.maximum.y_m, frontage_z + 1.35),
            (0.0, 0.0, 1.0),
        ),
        "front-garden-traverse": (
            (entrance_x, 2.0, terrain_z(entrance_x, 2.0, 1.2)),
            (entrance_x, house_front_y, frontage_z + 1.3),
            (0.0, 0.0, 1.0),
        ),
        "front-elevation-normal": (
            (
                front_elevation_x,
                house_front_y - 5.2,
                terrain_z(front_elevation_x, house_front_y - 5.2, 1.8),
            ),
            front_elevation_target,
            (0.0, 0.0, 1.0),
        ),
        "front-elevation-oblique": (
            (
                house.minimum.x_m - 1.5,
                house_front_y - 4.2,
                terrain_z(house.minimum.x_m - 1.5, house_front_y - 4.2, 1.65),
            ),
            front_elevation_target,
            (0.0, 0.0, 1.0),
        ),
        "cleaning-head-front-elevation": (
            (front_elevation_x, house_front_y - 1.4, frontage_z + 2.15),
            (front_elevation_x, house_front_y, frontage_z + 2.15),
            (0.0, 0.0, 1.0),
        ),
        "side-access-west": passage_entry("access.side-passage.secondary", -1.0),
        "side-access-east": passage_entry("access.side-passage", 1.0),
        "rear-garden-approach": (
            (
                rear_target[0],
                rear.maximum.y_m - 1.0,
                terrain_z(rear_target[0], rear.maximum.y_m - 1.0, 1.2),
            ),
            (rear_target[0], rear.minimum.y_m, rear.minimum.z_m + 1.2),
            (0.0, 0.0, 1.0),
        ),
        "backyard-traverse": (
            (
                rear_target[0] + 3.0,
                rear_target[1] + 1.5,
                terrain_z(rear_target[0] + 3.0, rear_target[1] + 1.5, 1.25),
            ),
            (rear_target[0], rear.minimum.y_m, rear.minimum.z_m + 1.4),
            (0.0, 0.0, 1.0),
        ),
        "rear-elevation": (
            (
                rear_target[0],
                rear.minimum.y_m + 3.2,
                terrain_z(rear_target[0], rear.minimum.y_m + 3.2, 1.8),
            ),
            (cx, house.maximum.y_m, house.minimum.z_m + 2.5),
            (0.0, 0.0, 1.0),
        ),
        "frontage-grade": (
            (
                entrance.maximum.x_m + 2.0,
                entrance.minimum.y_m,
                terrain_z(entrance.maximum.x_m + 2.0, entrance.minimum.y_m, 1.25),
            ),
            (entrance_x, entrance.maximum.y_m, frontage_z + 0.35),
            (0.0, 0.0, 1.0),
        ),
    }


def m8_final_camera_fov(view_id: str) -> float:
    """Return the canonical vertical field of view for an M8 review camera."""
    if view_id in {"lot-entry", "front-garden-traverse", "rear-garden-approach"}:
        return 58.0
    if view_id == "cleaning-head-front-elevation":
        return 62.0
    return 46.0


class ReviewVerdict(StrEnum):
    """The allowed outcome for one inspection criterion."""

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReviewCriterion(StrEnum):
    """Every required visual-inspection concern owned by one visual review."""

    GEOMETRY_COHERENCE = "GEOMETRY_COHERENCE"
    PROPORTIONS_SCALE = "PROPORTIONS_SCALE"
    ATTACHMENT_SUPPORT = "ATTACHMENT_SUPPORT"
    INTERSECTIONS_FLOATING = "INTERSECTIONS_FLOATING"
    NORMALS_TOPOLOGY = "NORMALS_TOPOLOGY"
    MATERIAL_UV = "MATERIAL_UV"
    TRANSPARENCY_GLASS = "TRANSPARENCY_GLASS"
    COLLISION_PROXY_FIT = "COLLISION_PROXY_FIT"
    LOD_TRANSITION = "LOD_TRANSITION"
    REPETITION = "REPETITION"
    LIGHTING = "LIGHTING"
    TASK_READABILITY = "TASK_READABILITY"


class ReviewDisposition(StrEnum):
    """The disposition of a defect found in a canonical review view."""

    RESOLVED = "RESOLVED"
    DEFERRED = "DEFERRED"


class ReviewDefect(BaseModel):
    """One defect with its view, affected semantics, and explicit resolution."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    view_id: Annotated[str, Field(min_length=1)]
    criterion: ReviewCriterion
    severity: Annotated[int, Field(ge=1, le=4)]
    description: Annotated[str, Field(min_length=1)]
    affected_semantic_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    disposition: ReviewDisposition
    resolution: Annotated[str, Field(min_length=1)]


class ReviewCheck(BaseModel):
    """A criterion verdict with a short inspection rationale."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    criterion: ReviewCriterion
    verdict: ReviewVerdict
    rationale: Annotated[str, Field(min_length=1)]


class CameraManifest(BaseModel):
    """Stable camera and named inspection source manifest rendered for one review unit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    camera_revision: Annotated[str, Field(min_length=1)]
    view_ids: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]
    overlays: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]


class ReviewUnit(BaseModel):
    """A visible compiled family that must retain one current visual review."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_unit_id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.-]*$")]
    data_model_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    generator_revision: Annotated[str, Field(min_length=1)]
    asset_catalog_revision: Annotated[str, Field(min_length=1)]
    renderer_revision: Annotated[str, Field(min_length=1)]
    camera_manifest: CameraManifest
    semantic_ids: Annotated[
        tuple[Annotated[str, Field(min_length=1)], ...], Field(min_length=1)
    ]

    @model_validator(mode="after")
    def validate_canonical_views(self) -> "ReviewUnit":
        """Require the mandatory isolated or whole-scene camera set."""
        required = (
            SCENE_VIEW_IDS
            if self.review_unit_id.endswith("complete-scene")
            else ISOLATED_VIEW_IDS
        )
        if self.camera_manifest.view_ids != required:
            raise ValueError(
                "review unit camera manifest is missing or reorders required views"
            )
        return self


class VisualReview(BaseModel):
    """One inspectable, digest-bound visual review that approves or fails one unit."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    review_unit_id: Annotated[str, Field(min_length=1)]
    data_model_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reviewer_run_id: Annotated[str, Field(min_length=1)]
    checks: tuple[ReviewCheck, ...]
    defects: tuple[ReviewDefect, ...] = ()
    artifact_reference_digests: dict[
        Annotated[str, Field(min_length=1)],
        Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")],
    ]

    @model_validator(mode="after")
    def require_complete(self) -> "VisualReview":
        """Forbid incomplete or physically meaningful unresolved approvals."""
        criteria = tuple(item.criterion for item in self.checks)
        if set(criteria) != set(ReviewCriterion) or len(criteria) != len(set(criteria)):
            raise ValueError(
                "review records require exactly one verdict for every criterion"
            )
        failed = {
            item.criterion for item in self.checks if item.verdict is ReviewVerdict.FAIL
        }
        not_implemented = {
            item.criterion
            for item in self.checks
            if item.verdict is ReviewVerdict.NOT_IMPLEMENTED
        }
        unresolved = [
            item
            for item in self.defects
            if item.disposition is not ReviewDisposition.RESOLVED
        ]
        if failed:
            raise ValueError(
                "failing review checks cannot receive a complete visual review"
            )
        if not_implemented or unresolved:
            raise ValueError(
                "deferred review checks or defects cannot receive a complete visual review"
            )
        if not self.artifact_reference_digests:
            raise ValueError(
                "visual reviews require inspected artifact-reference digests"
            )
        return self


class ReviewRegistry(BaseModel):
    """The policy qualification gate for current visual reviews."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    registry_revision: Annotated[str, Field(min_length=1)]
    units: tuple[ReviewUnit, ...]
    records: tuple[VisualReview, ...]

    @property
    def digest(self) -> str:
        """Return a canonical digest that invalidates changed review inputs."""
        return sha256(
            dumps(
                self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
            ).encode()
        ).hexdigest()

    def policy_qualification_failures(self) -> tuple[str, ...]:
        """Identify every visible unit without a matching current complete review."""
        by_id = {entry.review_unit_id: entry for entry in self.records}
        failures: list[str] = []
        for unit in self.units:
            entry = by_id.get(unit.review_unit_id)
            if any(
                debug_revision in unit.renderer_revision
                for debug_revision in ("bounds-diagram", "reconstructed-bounds")
            ):
                failures.append(f"DEBUG_ONLY_EVIDENCE:{unit.review_unit_id}")
            elif entry is None:
                failures.append(f"UNREVIEWED:{unit.review_unit_id}")
            elif entry.data_model_digest != unit.data_model_digest:
                failures.append(f"STALE:{unit.review_unit_id}")
        return tuple(failures)

    def visible_semantic_failures(
        self, visible_semantic_ids: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Refuse with a reason when a compiled visible scene object lacks a current unit."""
        current_units = {
            unit.review_unit_id: unit
            for unit in self.units
            if not any(
                failure.endswith(unit.review_unit_id)
                for failure in self.policy_qualification_failures()
            )
        }
        registered_ids = {
            semantic_id
            for unit in current_units.values()
            for semantic_id in unit.semantic_ids
        }
        return tuple(
            f"UNREGISTERED:{semantic_id}:{sha256(semantic_id.encode()).hexdigest()}"
            for semantic_id in visible_semantic_ids
            if semantic_id not in registered_ids
        )
