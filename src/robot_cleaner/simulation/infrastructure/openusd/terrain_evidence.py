"""Typed O1 terrain, ownership, support, and join evidence.

This module deliberately operates on the simulator-neutral scene specification.
The paired Genesis review renders the same specification through the O1 USD
stage; neither source can certify the other by tags alone.
"""

from __future__ import annotations

from hashlib import sha256
from json import dumps
from math import atan2, cos, degrees, radians, sqrt

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Vec3
from robot_cleaner.simulation.scene.features.terrain.models import HeightFieldTerrain
from robot_cleaner.simulation.scene.infrastructure.queries.surfaces import (
    SurfaceQueryEngine,
    SurfaceReason,
)
from robot_cleaner.simulation.scene.models import (
    ResidentialSceneSpec,
    SceneObject,
    SceneObjectKind,
)

O1_EVIDENCE_REVISION = "m8-o1-terrain-evidence-v1"
# Two materialized vertical samples: the 5 mm Genesis terrain quantization plus
# one sample for the explicit hardscape join. This is a recorded approximation
# bound, not a visual waiver.
_JOIN_TOLERANCE_M = 0.010
_GROUND_KINDS = frozenset(
    {
        SceneObjectKind.ROAD,
        SceneObjectKind.FOOTPATH,
        SceneObjectKind.DRIVEWAY,
        SceneObjectKind.PATH,
        SceneObjectKind.LAWN,
        SceneObjectKind.DRAIN,
    }
)


class O1TerrainProbe(BaseModel):
    """A terrain sample observed through the shared surface-query contract."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    probe_id: str
    coordinate: Vec3
    height_m: float
    normal: Vec3
    grade_rad: float = Field(ge=0.0)
    support_reason: SurfaceReason


class O1JoinEvidence(BaseModel):
    """Measured ground and foundation joins, with touching rather than overlap."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    join_id: str
    separation_m: float
    tolerance_m: float = Field(gt=0.0)
    valid: bool


class O1FrontageGradeEvidence(BaseModel):
    """Measured road-to-house datums, never a profile-label substitute."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    road_datum: Vec3
    house_pad_datum: Vec3
    horizontal_run_m: float = Field(gt=0.0)
    signed_elevation_difference_m: float
    signed_macro_grade_deg: float
    transition: str
    outcomes: tuple[str, ...]


class O1TerrainEvidence(BaseModel):
    """Machine-readable O1 acceptance evidence bound to compiled geometry."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evidence_revision: str
    seed: int
    profile_id: str
    terrain_case: str
    terrain_height_field_sha256: str
    terrain_height_range_m: float = Field(ge=0.0)
    terrain_roughness_rms_m: float = Field(ge=0.0)
    probes: tuple[O1TerrainProbe, ...]
    public_ground_ids: tuple[str, ...]
    customer_ground_ids: tuple[str, ...]
    ownership_valid: bool
    public_surface_overlap_valid: bool
    joins: tuple[O1JoinEvidence, ...]
    drive_support_decision: str
    frontage_grade: O1FrontageGradeEvidence


def collect_o1_terrain_evidence(
    specification: ResidentialSceneSpec,
) -> O1TerrainEvidence:
    """Measure O1 terrain and surface joins, failing closed on ownership drift."""
    objects = {item.semantic_id: item for item in specification.objects}
    required = {
        "site.road",
        "site.kerb",
        "site.footpath",
        "terrain.entrance-path",
    }
    if missing := required - set(objects):
        raise ValueError(f"O1_EVIDENCE_MISSING_OBJECTS:{','.join(sorted(missing))}")
    if "house.foundation.plinth" not in objects and "house.main" not in objects:
        raise ValueError("O1_EVIDENCE_MISSING_FOUNDATION_SUPPORT")
    topology = specification.topology
    if topology is None:
        raise ValueError("O1_EVIDENCE_MISSING_TOPOLOGY")
    driveway_crossing = objects.get("site.driveway.crossing")
    driveway = objects.get("terrain.driveway")
    if (driveway_crossing is None) is not (driveway is None):
        raise ValueError("O1_EVIDENCE_PARTIAL_DRIVEWAY_ASSEMBLY")
    has_driveway = driveway is not None
    terrain_case = _decision(specification.generation_decisions, "terrain_case:")
    drive_decision = _decision(specification.generation_decisions, "drive_support:")
    terrain = specification.terrain
    samples_m = tuple(
        sample * terrain.vertical_scale_m
        for row in terrain.height_samples
        for sample in row
    )
    mean = sum(samples_m) / len(samples_m)
    roughness = sqrt(sum((sample - mean) ** 2 for sample in samples_m) / len(samples_m))
    engine = SurfaceQueryEngine((), terrain)
    probes = tuple(
        _probe(engine, terrain, probe_id, x_m, y_m)
        for probe_id, x_m, y_m in (
            ("soft-ground-south-west", -14.0, -14.0),
            ("soft-ground-north-west", -14.0, 17.0),
            ("soft-ground-north-east", 18.0, 18.0),
        )
    )
    public_ground_ids = tuple(
        sorted(
            item.semantic_id
            for item in objects.values()
            if item.owner == "public" and item.scene_object_kind in _GROUND_KINDS
        )
    )
    customer_ground_ids = tuple(
        sorted(
            item.semantic_id
            for item in objects.values()
            if item.owner == "customer" and item.scene_object_kind in _GROUND_KINDS
        )
    )
    foundation = _foundation_support_bounds(objects)
    road = objects["site.road"].geometry.world_bounds
    road_datum = Vec3(
        # The datum follows the entrance approach/access centreline, which may
        # sit within a wide shared drive rather than at the drive box centre.
        x_m=objects["terrain.entrance-path"].geometry.center_x_m,
        y_m=objects["site.road"].geometry.center_y_m,
        z_m=road.maximum.z_m,
    )
    house_pad_datum = Vec3(
        x_m=objects["terrain.entrance-path"].geometry.center_x_m,
        y_m=foundation.minimum.y_m,
        z_m=foundation.minimum.z_m,
    )
    horizontal_run_m = (
        (house_pad_datum.x_m - road_datum.x_m) ** 2
        + (house_pad_datum.y_m - road_datum.y_m) ** 2
    ) ** 0.5
    signed_elevation_difference_m = house_pad_datum.z_m - road_datum.z_m

    def foundation_support_height_m(x_m: float, y_m: float) -> float:
        """Resolve terrain or an explicit retained fill below the plinth.

        Steep O1 access deliberately uses collidable upper-platform fills in
        place of a fabricated terrain ramp.  At their shared boundary the
        terrain is correctly lower than the plinth, while the fill's top face
        is the actual support.  Only these named structural support members may
        substitute for terrain in foundation-contact evidence.
        """
        support_height_m = terrain.height_at_m(x_m, y_m)
        for semantic_id in (
            "site.grade.entrance-path-support",
            "site.grade.upper-platform-fill.west",
            "site.grade.upper-platform-fill.east",
        ):
            support = objects.get(semantic_id)
            if support is None:
                continue
            bounds = support.geometry.world_bounds
            if (
                bounds.minimum.x_m - _JOIN_TOLERANCE_M
                <= x_m
                <= bounds.maximum.x_m + _JOIN_TOLERANCE_M
                and bounds.minimum.y_m - _JOIN_TOLERANCE_M
                <= y_m
                <= bounds.maximum.y_m + _JOIN_TOLERANCE_M
            ):
                support_height_m = max(support_height_m, bounds.maximum.z_m)
        return support_height_m

    foundation_contact_error = max(
        abs(foundation_support_height_m(x_m, y_m) - foundation.minimum.z_m)
        for x_m in (foundation.minimum.x_m, foundation.maximum.x_m)
        for y_m in (foundation.minimum.y_m, foundation.maximum.y_m)
    )
    joins: list[O1JoinEvidence] = []
    if driveway_crossing is not None and driveway is not None:
        joins.append(
            _join(
                "public-crossing-to-customer-drive",
                _surface_max_y(driveway_crossing) - _surface_min_y(driveway),
            )
        )
    if has_driveway and (
        specification.terrain_profile.frontage_transition == "terraces-retaining-stairs"
    ):
        stairs = tuple(
            item
            for semantic_id, item in sorted(
                objects.items(),
                key=lambda pair: (
                    int(pair[0].rsplit(".", 1)[-1])
                    if pair[0].startswith("site.grade.stair.")
                    else -1
                ),
            )
            if semantic_id.startswith("site.grade.stair.")
        )
        if not stairs:
            raise ValueError("O1_EVIDENCE_STEEP_TRANSITION_MISSING_STAIRS")
        joins.extend(
            (
                _join(
                    "customer-drive-to-steep-stairs",
                    _surface_max_y(objects["terrain.driveway"])
                    - _surface_min_y(stairs[0]),
                ),
                _join(
                    "steep-stairs-to-entrance-path",
                    _surface_max_y(stairs[-1])
                    - _surface_min_y(objects["terrain.entrance-path"]),
                ),
            )
        )
    elif (
        has_driveway
        and specification.terrain_profile.frontage_transition == "slope-steps-landing"
    ):
        steps = tuple(
            item
            for semantic_id, item in sorted(
                objects.items(),
                key=lambda pair: (
                    int(pair[0].rsplit(".", 1)[-1])
                    if pair[0].startswith("site.grade.entrance-step.")
                    else -1
                ),
            )
            if semantic_id.startswith("site.grade.entrance-step.")
        )
        landing = objects.get("terrain.entrance-path")
        if not 1 <= len(steps) <= 4 or landing is None:
            raise ValueError("O1_EVIDENCE_MODERATE_TRANSITION_MISSING_STEPS")
        joins.extend(
            (
                _join(
                    "customer-drive-to-moderate-stairs",
                    _surface_max_y(objects["terrain.driveway"])
                    - _surface_min_y(steps[0]),
                ),
                *(
                    _join(
                        f"moderate-stair-{index}-to-{index + 1}",
                        _surface_max_y(steps[index - 1]) - _surface_min_y(steps[index]),
                    )
                    for index in range(1, len(steps))
                ),
                _join(
                    "moderate-stairs-to-landing",
                    _surface_max_y(steps[-1]) - _surface_min_y(landing),
                ),
            )
        )
    elif has_driveway:
        joins.append(
            _join(
                "customer-drive-to-entrance-path",
                _surface_max_y(objects["terrain.driveway"])
                - _surface_min_y(objects["terrain.entrance-path"]),
            )
        )
    joins.extend(
        (
            _join(
                "entrance-path-to-foundation",
                _surface_max_y(objects["terrain.entrance-path"])
                - foundation.minimum.y_m,
            ),
            _join("foundation-to-terrain", foundation_contact_error),
        )
    )
    if specification.terrain_profile.frontage_transition == "terraces-retaining-stairs":
        path_support = objects.get("site.grade.entrance-path-support")
        upper_platform_west = objects.get("site.grade.upper-platform-fill.west")
        upper_platform_east = objects.get("site.grade.upper-platform-fill.east")
        entrance_path = objects["terrain.entrance-path"]
        if signed_elevation_difference_m < 0.0:
            # In the signed downhill case the house pad is the lower datum.
            # The native upper-pad terrain reaches the final entrance-path
            # lower face directly; an uphill retained fill here would be a
            # duplicate, free-standing volume. Measure that real support
            # instead of treating an uphill-only component as a requirement.
            joins.append(
                _join(
                    "steep-downhill-entrance-path-to-terrain",
                    terrain.height_at_m(
                        entrance_path.geometry.center_x_m,
                        entrance_path.geometry.center_y_m,
                    )
                    - entrance_path.geometry.world_bounds.minimum.z_m,
                )
            )
        elif (
            path_support is None
            or upper_platform_west is None
            or upper_platform_east is None
        ):
            raise ValueError("O1_EVIDENCE_STEEP_TRANSITION_MISSING_RETAINED_FILL")
        else:
            support_bounds = path_support.geometry.world_bounds
            west_bounds = upper_platform_west.geometry.world_bounds
            east_bounds = upper_platform_east.geometry.world_bounds
            joins.extend(
                (
                    _join(
                        "steep-entrance-path-to-support",
                        support_bounds.maximum.z_m
                        - entrance_path.geometry.world_bounds.minimum.z_m,
                    ),
                    _join(
                        "steep-upper-platform-west-to-path-support",
                        west_bounds.maximum.x_m - support_bounds.minimum.x_m,
                    ),
                    _join(
                        "steep-upper-platform-east-to-path-support",
                        support_bounds.maximum.x_m - east_bounds.minimum.x_m,
                    ),
                    _join(
                        "steep-upper-platform-west-to-foundation",
                        max(west_bounds.maximum.y_m, east_bounds.maximum.y_m)
                        - foundation.minimum.y_m,
                    ),
                    _join(
                        "steep-upper-platform-east-to-foundation",
                        east_bounds.maximum.y_m - foundation.minimum.y_m,
                    ),
                )
            )
    joins_tuple = tuple(joins)
    public_surface_overlap_valid = driveway_crossing is None or not any(
        _has_positive_xy_overlap(
            driveway_crossing.geometry.world_bounds,
            objects[semantic_id].geometry.world_bounds,
        )
        for semantic_id in public_ground_ids
        if semantic_id != driveway_crossing.semantic_id
    )
    ownership_valid = (
        all(
            objects[semantic_id].geometry.world_bounds.maximum.y_m
            <= topology.lot_origin.y_m + _JOIN_TOLERANCE_M
            for semantic_id in public_ground_ids
        )
        and all(
            objects[semantic_id].geometry.world_bounds.minimum.x_m
            >= topology.lot_origin.x_m - _JOIN_TOLERANCE_M
            and objects[semantic_id].geometry.world_bounds.maximum.x_m
            <= topology.lot_origin.x_m + topology.lot_width_m + _JOIN_TOLERANCE_M
            and _surface_min_y(objects[semantic_id])
            >= topology.lot_origin.y_m - _JOIN_TOLERANCE_M
            and _surface_max_y(objects[semantic_id])
            <= topology.lot_origin.y_m + topology.lot_depth_m + _JOIN_TOLERANCE_M
            for semantic_id in customer_ground_ids
        )
        and all(join.valid for join in joins_tuple)
        and public_surface_overlap_valid
    )
    if not ownership_valid:
        raise ValueError("O1_EVIDENCE_GROUND_OWNERSHIP_OR_JOIN_INVALID")
    return O1TerrainEvidence(
        evidence_revision=O1_EVIDENCE_REVISION,
        seed=specification.seed,
        profile_id=specification.profile_id,
        terrain_case=terrain_case.removeprefix("terrain_case:"),
        terrain_height_field_sha256=sha256(
            dumps(terrain.height_samples, separators=(",", ":")).encode()
        ).hexdigest(),
        terrain_height_range_m=max(samples_m) - min(samples_m),
        terrain_roughness_rms_m=roughness,
        probes=probes,
        public_ground_ids=public_ground_ids,
        customer_ground_ids=customer_ground_ids,
        ownership_valid=ownership_valid,
        public_surface_overlap_valid=public_surface_overlap_valid,
        joins=joins_tuple,
        drive_support_decision=drive_decision,
        frontage_grade=O1FrontageGradeEvidence(
            road_datum=road_datum,
            house_pad_datum=house_pad_datum,
            horizontal_run_m=horizontal_run_m,
            signed_elevation_difference_m=signed_elevation_difference_m,
            signed_macro_grade_deg=degrees(
                atan2(signed_elevation_difference_m, horizontal_run_m)
            ),
            transition=specification.terrain_profile.frontage_transition,
            outcomes=tuple(
                decision
                for decision in specification.generation_decisions
                if decision.startswith("frontage_")
            ),
        ),
    )


def _probe(
    engine: SurfaceQueryEngine,
    terrain: HeightFieldTerrain,
    probe_id: str,
    x_m: float,
    y_m: float,
) -> O1TerrainProbe:
    # The engine remains the authority for both terrain height and normal
    # selection; the direct height call supplies a zero-clearance query point.
    height_m = terrain.height_at_m(x_m, y_m)
    evidence = engine.query(Vec3(x_m=x_m, y_m=y_m, z_m=height_m))
    if (
        evidence.height_m is None
        or evidence.normal is None
        or evidence.grade_rad is None
        or evidence.reason is not SurfaceReason.SUPPORTED
    ):
        raise ValueError("O1_EVIDENCE_TERRAIN_PROBE_UNSUPPORTED")
    return O1TerrainProbe(
        probe_id=probe_id,
        coordinate=evidence.coordinate,
        height_m=evidence.height_m,
        normal=evidence.normal,
        grade_rad=evidence.grade_rad,
        support_reason=evidence.reason,
    )


def _join(join_id: str, separation_m: float) -> O1JoinEvidence:
    return O1JoinEvidence(
        join_id=join_id,
        separation_m=separation_m,
        tolerance_m=_JOIN_TOLERANCE_M,
        valid=abs(separation_m) <= _JOIN_TOLERANCE_M,
    )


def _decision(decisions: tuple[str, ...], prefix: str) -> str:
    try:
        return next(decision for decision in decisions if decision.startswith(prefix))
    except StopIteration as error:
        raise ValueError(f"O1_EVIDENCE_MISSING_DECISION:{prefix}") from error


def _foundation_support_bounds(objects: dict[str, SceneObject]) -> Bounds3D:
    """Use the shell floor only when a ground-floor form has no raised plinth."""
    support = objects.get("house.foundation.plinth") or objects.get("house.main")
    if support is None:
        raise ValueError("O1_EVIDENCE_MISSING_FOUNDATION_SUPPORT")
    return support.geometry.world_bounds


def _has_positive_xy_overlap(first: Bounds3D, second: Bounds3D) -> bool:
    return (
        min(first.maximum.x_m, second.maximum.x_m)
        - max(first.minimum.x_m, second.minimum.x_m)
        > _JOIN_TOLERANCE_M
        and min(first.maximum.y_m, second.maximum.y_m)
        - max(first.minimum.y_m, second.minimum.y_m)
        > _JOIN_TOLERANCE_M
    )


def _surface_min_y(item: SceneObject) -> float:
    """Return the planned horizontal start of a box's top support surface."""
    geometry = item.geometry
    return geometry.center_y_m - geometry.size_y_m / 2.0 * cos(
        radians(geometry.euler_deg[0])
    )


def _surface_max_y(item: SceneObject) -> float:
    """Return the planned horizontal end of a box's top support surface."""
    geometry = item.geometry
    return geometry.center_y_m + geometry.size_y_m / 2.0 * cos(
        radians(geometry.euler_deg[0])
    )
