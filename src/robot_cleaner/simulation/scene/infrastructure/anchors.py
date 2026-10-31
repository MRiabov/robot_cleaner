"""Typed, geometry-neutral anchors and deterministic residential join checks."""

from __future__ import annotations

from enum import StrEnum
from math import sqrt
from typing import Annotated, Iterable, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.geometry.primitives.primitives import Vec3


class AnchorKind(StrEnum):
    """The restricted anchor categories used by residential aggregate interfaces."""

    FOUNDATION = "FOUNDATION"
    TERRAIN_SUPPORT = "TERRAIN_SUPPORT"
    FACADE_OPENING = "FACADE_OPENING"
    DOOR_THRESHOLD = "DOOR_THRESHOLD"
    EXTENSION_ATTACHMENT = "EXTENSION_ATTACHMENT"
    GATE = "GATE"
    STEP = "STEP"
    PATH = "PATH"


class AnchorConnectionKind(StrEnum):
    """Supported intentional interfaces; arbitrary graph edges are not public."""

    FOUNDATION_TERRAIN = "FOUNDATION_TERRAIN"
    DOOR_STEP = "DOOR_STEP"
    STEP_PATH = "STEP_PATH"
    GATE_PATH = "GATE_PATH"
    EXTENSION_HOUSE = "EXTENSION_HOUSE"


class AnchorValidationReason(StrEnum):
    """Stable reasons that reject incoherent world-space aggregate joins."""

    DUPLICATE_ANCHOR = "DUPLICATE_ANCHOR"
    MISSING_ANCHOR = "MISSING_ANCHOR"
    WRONG_ANCHOR_KIND = "WRONG_ANCHOR_KIND"
    WRONG_OWNER = "WRONG_OWNER"
    GAP = "GAP"
    OVERLAP = "OVERLAP"
    ELEVATION_MISMATCH = "ELEVATION_MISMATCH"
    REVERSED_NORMAL = "REVERSED_NORMAL"


class AnchorValidationError(ValueError):
    """Named validation rejection retaining every identifier involved in the join."""

    def __init__(
        self, reason: AnchorValidationReason, involved_ids: Iterable[str]
    ) -> None:
        self.reason = reason
        self.involved_ids = tuple(sorted(involved_ids))
        super().__init__(f"{reason}: {', '.join(self.involved_ids)}")


class SceneAnchor(BaseModel):
    """Shared site-frame contact datum for deliberately connected aggregates."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    anchor_id: Annotated[str, Field(min_length=1)]
    owner_id: Annotated[str, Field(min_length=1)]
    position: Vec3
    outward_normal: Vec3

    @model_validator(mode="after")
    def validate_normal(self) -> "SceneAnchor":
        magnitude = _magnitude(self.outward_normal)
        if abs(magnitude - 1.0) > 1.0e-6:
            raise ValueError("anchor outward_normal must be a unit vector")
        return self


class FoundationAnchor(SceneAnchor):
    """Foundation footprint, datum, and intended terrain support contact."""

    anchor_kind: Literal[AnchorKind.FOUNDATION] = AnchorKind.FOUNDATION
    footprint: Annotated[tuple[Vec3, ...], Field(min_length=3)]
    datum_z_m: float


class TerrainSupportAnchor(SceneAnchor):
    """Terrain contact deliberately supporting a named building foundation."""

    anchor_kind: Literal[AnchorKind.TERRAIN_SUPPORT] = AnchorKind.TERRAIN_SUPPORT


class FacadeOpeningAnchor(SceneAnchor):
    """A typed facade aperture datum for a door or window aggregate."""

    anchor_kind: Literal[AnchorKind.FACADE_OPENING] = AnchorKind.FACADE_OPENING
    width_m: Annotated[float, Field(gt=0.0)]
    height_m: Annotated[float, Field(gt=0.0)]


class DoorThresholdAnchor(SceneAnchor):
    """Door-floor contact available to exactly intentional access interfaces."""

    anchor_kind: Literal[AnchorKind.DOOR_THRESHOLD] = AnchorKind.DOOR_THRESHOLD


class ExtensionAttachmentAnchor(SceneAnchor):
    """Structural attachment face for an extension-to-house interface."""

    anchor_kind: Literal[AnchorKind.EXTENSION_ATTACHMENT] = (
        AnchorKind.EXTENSION_ATTACHMENT
    )


class GateAnchor(SceneAnchor):
    """Traversable gate endpoint used by a path connection."""

    anchor_kind: Literal[AnchorKind.GATE] = AnchorKind.GATE


class StepAnchor(SceneAnchor):
    """A step's intentional contact endpoint for a door or path."""

    anchor_kind: Literal[AnchorKind.STEP] = AnchorKind.STEP


class PathAnchor(SceneAnchor):
    """Path endpoint available to a step or gate, rather than inferred proximity."""

    anchor_kind: Literal[AnchorKind.PATH] = AnchorKind.PATH


ResidentialAnchor: TypeAlias = (
    FoundationAnchor
    | TerrainSupportAnchor
    | FacadeOpeningAnchor
    | DoorThresholdAnchor
    | ExtensionAttachmentAnchor
    | GateAnchor
    | StepAnchor
    | PathAnchor
)


class AnchorConnection(BaseModel):
    """One explicit owner-checked connection between compatible anchor types."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    connection_id: Annotated[str, Field(min_length=1)]
    anchor_connection_kind: AnchorConnectionKind
    source_anchor_id: Annotated[str, Field(min_length=1)]
    target_anchor_id: Annotated[str, Field(min_length=1)]
    source_owner_id: Annotated[str, Field(min_length=1)]
    target_owner_id: Annotated[str, Field(min_length=1)]


class AnchorConnectionEvidence(BaseModel):
    """World-space numeric evidence retained for each accepted connection."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    connection_id: str
    source_anchor_id: str
    target_anchor_id: str
    horizontal_gap_m: float
    signed_normal_separation_m: float
    elevation_difference_m: float
    normal_dot_product: float


class AnchorValidationReport(BaseModel):
    """Immutable connection evidence emitted only after all anchor joins validate."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    anchor_connection_results: tuple[AnchorConnectionEvidence, ...]


def validate_anchor_interfaces(
    anchors: Iterable[ResidentialAnchor],
    connections: Iterable[AnchorConnection],
    *,
    position_tolerance_m: Annotated[float, Field(gt=0.0)] = 0.02,
    elevation_tolerance_m: Annotated[float, Field(gt=0.0)] = 0.02,
) -> AnchorValidationReport:
    """Validate declared joins in world space and return their measured evidence."""
    anchor_by_id = _anchors_by_id(anchors)
    reports: list[AnchorConnectionEvidence] = []
    for connection in connections:
        source = anchor_by_id.get(connection.source_anchor_id)
        target = anchor_by_id.get(connection.target_anchor_id)
        if source is None or target is None:
            raise AnchorValidationError(
                AnchorValidationReason.MISSING_ANCHOR,
                (
                    connection.connection_id,
                    connection.source_anchor_id,
                    connection.target_anchor_id,
                ),
            )
        expected = _EXPECTED_KINDS[connection.anchor_connection_kind]
        if (
            source.anchor_kind is not expected[0]
            or target.anchor_kind is not expected[1]
        ):
            raise AnchorValidationError(
                AnchorValidationReason.WRONG_ANCHOR_KIND,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        if (
            source.owner_id != connection.source_owner_id
            or target.owner_id != connection.target_owner_id
        ):
            raise AnchorValidationError(
                AnchorValidationReason.WRONG_OWNER,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        delta = _subtract(target.position, source.position)
        elevation = abs(delta.z_m)
        if elevation > elevation_tolerance_m:
            raise AnchorValidationError(
                AnchorValidationReason.ELEVATION_MISMATCH,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        normal_dot = _dot(source.outward_normal, target.outward_normal)
        expected_dot = (
            1.0
            if connection.anchor_connection_kind
            is AnchorConnectionKind.FOUNDATION_TERRAIN
            else -1.0
        )
        if abs(normal_dot - expected_dot) > 1.0e-6:
            raise AnchorValidationError(
                AnchorValidationReason.REVERSED_NORMAL,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        separation = _dot(delta, source.outward_normal)
        if separation > position_tolerance_m:
            raise AnchorValidationError(
                AnchorValidationReason.GAP,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        if separation < -position_tolerance_m:
            raise AnchorValidationError(
                AnchorValidationReason.OVERLAP,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        horizontal_gap = sqrt(delta.x_m**2 + delta.y_m**2)
        if horizontal_gap > position_tolerance_m:
            raise AnchorValidationError(
                AnchorValidationReason.GAP,
                (connection.connection_id, source.anchor_id, target.anchor_id),
            )
        reports.append(
            AnchorConnectionEvidence(
                connection_id=connection.connection_id,
                source_anchor_id=source.anchor_id,
                target_anchor_id=target.anchor_id,
                horizontal_gap_m=horizontal_gap,
                signed_normal_separation_m=separation,
                elevation_difference_m=elevation,
                normal_dot_product=normal_dot,
            )
        )
    return AnchorValidationReport(anchor_connection_results=tuple(reports))


_EXPECTED_KINDS: dict[AnchorConnectionKind, tuple[AnchorKind, AnchorKind]] = {
    AnchorConnectionKind.FOUNDATION_TERRAIN: (
        AnchorKind.FOUNDATION,
        AnchorKind.TERRAIN_SUPPORT,
    ),
    AnchorConnectionKind.DOOR_STEP: (AnchorKind.DOOR_THRESHOLD, AnchorKind.STEP),
    AnchorConnectionKind.STEP_PATH: (AnchorKind.STEP, AnchorKind.PATH),
    AnchorConnectionKind.GATE_PATH: (AnchorKind.GATE, AnchorKind.PATH),
    AnchorConnectionKind.EXTENSION_HOUSE: (
        AnchorKind.EXTENSION_ATTACHMENT,
        AnchorKind.EXTENSION_ATTACHMENT,
    ),
}


def _anchors_by_id(
    anchors: Iterable[ResidentialAnchor],
) -> dict[str, ResidentialAnchor]:
    by_id: dict[str, ResidentialAnchor] = {}
    for anchor in anchors:
        if anchor.anchor_id in by_id:
            raise AnchorValidationError(
                AnchorValidationReason.DUPLICATE_ANCHOR, (anchor.anchor_id,)
            )
        by_id[anchor.anchor_id] = anchor
    return by_id


def _magnitude(vector: Vec3) -> float:
    return sqrt(vector.x_m**2 + vector.y_m**2 + vector.z_m**2)


def _dot(first: Vec3, second: Vec3) -> float:
    return first.x_m * second.x_m + first.y_m * second.y_m + first.z_m * second.z_m


def _subtract(first: Vec3, second: Vec3) -> Vec3:
    return Vec3(
        x_m=first.x_m - second.x_m,
        y_m=first.y_m - second.y_m,
        z_m=first.z_m - second.z_m,
    )
