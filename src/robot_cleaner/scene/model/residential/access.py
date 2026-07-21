"""Robot-bound spawn and front/side/rear access truth for residential scenes."""

from __future__ import annotations

from enum import StrEnum
from math import isclose, sqrt
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.contracts.jobs.navigation import Point2D
from robot_cleaner.scene.model.geometry import Vec3


class InitialRobotMode(StrEnum):
    """Physical mode at reset; workflow state remains a separate runtime concern."""

    CHASSIS_TRAVEL = "CHASSIS_TRAVEL"


class SpawnQualificationCheck(StrEnum):
    """Required deterministic evidence classes for an O5 spawn candidate."""

    ROBOT_REVISION = "ROBOT_REVISION"
    RESET_STATE = "RESET_STATE"
    SUPPORT = "SUPPORT"
    STABILITY = "STABILITY"
    UNINTENDED_CONTACT = "UNINTENDED_CONTACT"
    SITE_BOUNDARY = "SITE_BOUNDARY"
    ROUTE = "ROUTE"
    RETREAT = "RETREAT"


class SpawnQualificationMethod(StrEnum):
    """Evidence boundary used to prevent preflight from claiming rigid proof."""

    DETERMINISTIC_SCENE_PREFLIGHT = "DETERMINISTIC_SCENE_PREFLIGHT"


class SpawnRejectionReason(StrEnum):
    """Stable fail-closed reasons retained for non-default spawn alternatives."""

    UNSUPPORTED = "UNSUPPORTED"
    UNSTABLE = "UNSTABLE"
    CONTACT = "CONTACT"
    OUTSIDE_BOUNDARY = "OUTSIDE_BOUNDARY"
    ROUTE_BLOCKED = "ROUTE_BLOCKED"
    RETREAT_BLOCKED = "RETREAT_BLOCKED"


class AccessRouteMode(StrEnum):
    """How a chassis may use one geometrically validated access corridor."""

    FORWARD = "FORWARD"
    REVERSE_ONLY = "REVERSE_ONLY"
    NO_TURNAROUND = "NO_TURNAROUND"
    BLOCKED = "BLOCKED"


class AccessRouteReason(StrEnum):
    """Stable route outcome independent from formatted review text."""

    VALID = "VALID"
    NARROW_PASSAGE = "NARROW_PASSAGE"
    NO_TURNAROUND = "NO_TURNAROUND"
    OBSTACLE_BLOCKED = "OBSTACLE_BLOCKED"
    GRADE_BLOCKED = "GRADE_BLOCKED"
    SPLIT_LEVEL_BLOCKED = "SPLIT_LEVEL_BLOCKED"
    NO_VALID_BASE = "NO_VALID_BASE"


class BackyardAccessSide(StrEnum):
    """The house side used by one independently addressable rear route."""

    WEST = "WEST"
    EAST = "EAST"


class BackyardAccessProtection(StrEnum):
    """Whether a physical backyard access is guarded by an operable door."""

    GATED = "GATED"
    OPEN = "OPEN"


class RobotInitialState(BaseModel):
    """Complete simulator-neutral reset state bound to one robot revision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    robot_revision: Annotated[str, Field(min_length=1)]
    position_site_m: Vec3
    quaternion_xyzw: tuple[float, float, float, float]
    base_linear_velocity_m_s: tuple[float, float, float]
    base_angular_velocity_rad_s: tuple[float, float, float]
    actuator_positions: dict[str, float]
    mode: InitialRobotMode

    @model_validator(mode="after")
    def validate_complete_safe_reset(self) -> RobotInitialState:
        """Reject partial, moving, or non-normalized initial states."""
        norm = sqrt(sum(component * component for component in self.quaternion_xyzw))
        if not isclose(norm, 1.0, abs_tol=1.0e-9):
            raise ValueError("O5_SPAWN_QUATERNION_NOT_NORMALIZED")
        if any(self.base_linear_velocity_m_s) or any(self.base_angular_velocity_rad_s):
            raise ValueError("O5_SPAWN_BASE_NOT_STATIONARY")
        required_actuators = {
            "mast.yaw",
            "mast.elevation",
            "mast.extension",
            "stabilizer.left",
            "stabilizer.right",
            "camera.elevated.extension",
        }
        if set(self.actuator_positions) != required_actuators:
            raise ValueError("O5_SPAWN_INITIAL_ACTUATORS_INCOMPLETE")
        return self


class SpawnQualificationEvidence(BaseModel):
    """Inspectable geometry evidence for one spawn check."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    check: SpawnQualificationCheck
    method: SpawnQualificationMethod
    passed: bool
    involved_ids: tuple[Annotated[str, Field(min_length=1)], ...]
    minimum_clearance_m: Annotated[float | None, Field(ge=0.0)] = None
    support_margin_m: Annotated[float | None, Field(ge=0.0)] = None
    maximum_height_variation_m: Annotated[float | None, Field(ge=0.0)] = None


class RobotSpawnCandidate(BaseModel):
    """Stable O5 reset choice with complete qualification or rejection truth."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    candidate_id: Annotated[str, Field(min_length=1)]
    scene_seed: Annotated[int, Field(ge=0)]
    sampling_seed: Annotated[int, Field(ge=0)]
    sampler_revision: Annotated[str, Field(min_length=1)]
    initial_state: RobotInitialState
    wheel_support_gaps_m: tuple[
        Annotated[float, Field(ge=0.0, le=0.01)],
        Annotated[float, Field(ge=0.0, le=0.01)],
        Annotated[float, Field(ge=0.0, le=0.01)],
        Annotated[float, Field(ge=0.0, le=0.01)],
    ]
    evidence: tuple[SpawnQualificationEvidence, ...]
    qualified: bool
    rejection_reason: SpawnRejectionReason | None = None

    @model_validator(mode="after")
    def validate_qualification(self) -> RobotSpawnCandidate:
        checks = tuple(item.check for item in self.evidence)
        if len(checks) != len(set(checks)):
            raise ValueError("O5_SPAWN_DUPLICATE_CHECK")
        required = set(SpawnQualificationCheck)
        if set(checks) != required:
            raise ValueError("O5_SPAWN_INCOMPLETE_QUALIFICATION")
        all_passed = all(item.passed for item in self.evidence)
        if self.qualified != all_passed:
            raise ValueError("O5_SPAWN_QUALIFICATION_MISMATCH")
        if self.qualified != (self.rejection_reason is None):
            raise ValueError("O5_SPAWN_REJECTION_MISMATCH")
        return self


class ResidentialAccessRoute(BaseModel):
    """One replayable chassis corridor and its stable nominal/recovery outcome."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    route_id: Annotated[str, Field(min_length=1)]
    start_spawn_candidate_id: Annotated[str, Field(min_length=1)]
    points: Annotated[tuple[Point2D, ...], Field(min_length=2)]
    approach_window_ids: tuple[Annotated[str, Field(min_length=1)], ...] = ()
    safe_completion_pose_included: bool
    minimum_clearance_m: Annotated[float, Field(ge=0.0)]
    mode: AccessRouteMode
    reason: AccessRouteReason
    executable: bool

    @model_validator(mode="after")
    def validate_outcome(self) -> ResidentialAccessRoute:
        if self.executable == (self.mode is AccessRouteMode.BLOCKED):
            raise ValueError("O5_O6_ROUTE_EXECUTABILITY_MISMATCH")
        if self.executable != (self.reason is AccessRouteReason.VALID):
            permitted_recovery = self.executable and self.reason in {
                AccessRouteReason.NARROW_PASSAGE,
                AccessRouteReason.NO_TURNAROUND,
            }
            if not permitted_recovery:
                raise ValueError("O5_O6_ROUTE_REASON_MISMATCH")
        if any(first == second for first, second in zip(self.points, self.points[1:])):
            raise ValueError("O5_O6_ROUTE_ZERO_LENGTH_SEGMENT")
        return self


class BackyardAccessPoint(BaseModel):
    """One structural side access and its route/gate identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    access_id: Annotated[str, Field(min_length=1)]
    side: BackyardAccessSide
    protection: BackyardAccessProtection
    passage_id: Annotated[str, Field(min_length=1)]
    route_id: Annotated[str, Field(min_length=1)]
    gate_id: Annotated[str | None, Field(min_length=1)] = None

    @model_validator(mode="after")
    def validate_protection(self) -> BackyardAccessPoint:
        if (self.gate_id is None) != (self.protection is BackyardAccessProtection.OPEN):
            raise ValueError("O6_BACKYARD_ACCESS_PROTECTION_MISMATCH")
        return self


class ResidentialAccessPlan(BaseModel):
    """O5/O6 spawn, default, approach, retreat, and rear-access contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    contract_revision: Annotated[str, Field(min_length=1)]
    robot_revision: Annotated[str, Field(min_length=1)]
    spawn_candidates: Annotated[tuple[RobotSpawnCandidate, ...], Field(min_length=1)]
    default_spawn_candidate_id: Annotated[str, Field(min_length=1)]
    routes: Annotated[tuple[ResidentialAccessRoute, ...], Field(min_length=1)]
    backyard_accesses: Annotated[tuple[BackyardAccessPoint, ...], Field(max_length=2)]

    @model_validator(mode="after")
    def validate_references(self) -> ResidentialAccessPlan:
        candidate_ids = tuple(item.candidate_id for item in self.spawn_candidates)
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("O5_SPAWN_CANDIDATE_DUPLICATE")
        qualified = {
            item.candidate_id for item in self.spawn_candidates if item.qualified
        }
        if self.default_spawn_candidate_id not in qualified:
            raise ValueError("O5_DEFAULT_SPAWN_NOT_QUALIFIED")
        if any(
            item.initial_state.robot_revision != self.robot_revision
            for item in self.spawn_candidates
        ):
            raise ValueError("O5_SPAWN_ROBOT_REVISION_MISMATCH")
        if any(item.start_spawn_candidate_id not in qualified for item in self.routes):
            raise ValueError("O5_O6_ROUTE_START_NOT_QUALIFIED")
        route_ids = tuple(item.route_id for item in self.routes)
        if len(route_ids) != len(set(route_ids)):
            raise ValueError("O5_O6_ROUTE_DUPLICATE")
        access_ids = tuple(item.access_id for item in self.backyard_accesses)
        access_sides = tuple(item.side for item in self.backyard_accesses)
        passage_ids = tuple(item.passage_id for item in self.backyard_accesses)
        if len(access_ids) != len(set(access_ids)):
            raise ValueError("O6_BACKYARD_ACCESS_DUPLICATE")
        if len(access_sides) != len(set(access_sides)):
            raise ValueError("O6_BACKYARD_ACCESS_SIDE_DUPLICATE")
        if any(item.route_id not in route_ids for item in self.backyard_accesses):
            raise ValueError("O6_BACKYARD_ACCESS_ROUTE_UNKNOWN")
        if len(passage_ids) != len(set(passage_ids)):
            raise ValueError("O6_BACKYARD_ACCESS_PASSAGE_DUPLICATE")
        return self

    @property
    def usable_backyard_access_count(self) -> int:
        """Count structural accesses whose complete route is executable."""
        route_by_id = {item.route_id: item for item in self.routes}
        return sum(
            route_by_id[item.route_id].executable for item in self.backyard_accesses
        )
