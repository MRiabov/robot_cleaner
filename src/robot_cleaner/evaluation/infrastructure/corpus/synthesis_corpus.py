"""Repeatable ENV-012 synthesis-corpus contracts and structural identity."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from json import dumps
from typing import Annotated, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedSplit,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObject

STRUCTURAL_SIGNATURE_REVISION = "m8-structural-diversity-v1"
HORIZONTAL_QUANTIZATION_M = 0.10
VERTICAL_QUANTIZATION_M = 0.10
ANGLE_QUANTIZATION_DEG = 2.0
ENV_012_REQUIRED_COUNT = 1_000
ENV_012_JOB_CONDITION_QUOTA_MINIMA = {
    "settlement:terrace": 200,
    "settlement:semi_detached": 200,
    "settlement:detached": 200,
    "settlement:bungalow": 200,
    "front-access": 200,
    "side-access": 200,
    "rear-access": 200,
    "settlement-property-form": 100,
    "target-height": 100,
    "concrete-asphalt": 100,
    "grass": 100,
    "rock-irregular-obstructed-terrain": 100,
    "positive-grade-1-through-5-degrees": 100,
    "positive-grade-over-5-through-15-degrees": 100,
    "positive-grade-over-15-through-30-degrees": 100,
    "positive-grade-27-through-30-degrees": 20,
    "raised-or-terraced-frontage": 100,
    "narrow-access": 100,
    "hose-connected": 100,
    "tank-reserve": 100,
    "solvable-dynamic-job-site-change": 100,
}


class SynthesisSceneStatus(StrEnum):
    """Unfiltered result of consuming one preregistered scene exactly once."""

    GENERATED = "GENERATED"
    FAILED = "FAILED"


class SynthesisPlanEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    ordinal: Annotated[int, Field(ge=0)]
    seed: Annotated[int, Field(ge=0)]
    profile_id: Annotated[str, Field(min_length=1)]


class SynthesisPlan(BaseModel):
    """Pinned ordered seed set; runners may not replace or reorder entries."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Annotated[int, Field(ge=1)]
    plan_revision: Annotated[str, Field(min_length=1)]
    split: SeedSplit
    entries: Annotated[tuple[SynthesisPlanEntry, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def require_ordered_unique_entries(self) -> "SynthesisPlan":
        if self.split is not SeedSplit.SYNTHESIS:
            raise ValueError("SYNTHESIS_PLAN_SPLIT_INVALID")
        if tuple(entry.ordinal for entry in self.entries) != tuple(
            range(len(self.entries))
        ):
            raise ValueError("SYNTHESIS_PLAN_ORDINAL_INVALID")
        if len({entry.seed for entry in self.entries}) != len(self.entries):
            raise ValueError("SYNTHESIS_PLAN_SEED_DUPLICATE")
        return self

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


class StructuralDiversitySignature(BaseModel):
    """Material identity separate from complete scene-manifest identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str = STRUCTURAL_SIGNATURE_REVISION
    horizontal_quantization_m: float = HORIZONTAL_QUANTIZATION_M
    vertical_quantization_m: float = VERTICAL_QUANTIZATION_M
    angle_quantization_deg: float = ANGLE_QUANTIZATION_DEG
    digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SynthesisSceneResult(BaseModel):
    """One kept attempt, including failures rather than hiding them."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    ordinal: Annotated[int, Field(ge=0)]
    seed: Annotated[int, Field(ge=0)]
    profile_id: Annotated[str, Field(min_length=1)]
    status: SynthesisSceneStatus
    unit_id: Annotated[str, Field(min_length=1)]
    generator_revision: str | None = Field(default=None, min_length=1)
    asset_catalog_revision: str | None = Field(default=None, min_length=1)
    manifest_relative_path: str | None = Field(default=None, min_length=1)
    manifest_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    structural_signature: StructuralDiversitySignature | None = None
    derived_job_condition_quotas: tuple[str, ...] = ()
    validation_reasons: tuple[str, ...] = ()
    failure_reason: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_status_measurement(self) -> "SynthesisSceneResult":
        generated = self.status is SynthesisSceneStatus.GENERATED
        measurement_present = (
            self.manifest_relative_path is not None
            and self.manifest_digest is not None
            and self.structural_signature is not None
            and self.generator_revision is not None
            and self.asset_catalog_revision is not None
            and not self.failure_reason
        )
        if generated != measurement_present:
            raise ValueError("SYNTHESIS_RESULT_STATUS_MEASUREMENT_MISMATCH")
        if not generated and self.failure_reason is None:
            raise ValueError("SYNTHESIS_RESULT_FAILURE_REASON_MISSING")
        return self


class SynthesisCorpusReport(BaseModel):
    """Complete neutral-phase report; runtime/render measurements belong to a later phase."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    report_revision: Annotated[str, Field(min_length=1)]
    plan_revision: Annotated[str, Field(min_length=1)]
    plan_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    requested_count: Annotated[int, Field(ge=1)]
    consumed_count: Annotated[int, Field(ge=0)]
    generated_count: Annotated[int, Field(ge=0)]
    unique_manifest_count: Annotated[int, Field(ge=0)]
    unique_structural_signature_count: Annotated[int, Field(ge=0)]
    job_condition_quota_counts: dict[str, Annotated[int, Field(ge=0)]]
    required_job_condition_quota_minima: dict[str, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict
    )
    pane_coverage_failures: tuple[str, ...] = ()
    results: tuple[SynthesisSceneResult, ...]

    @model_validator(mode="after")
    def require_reproducible_counts(self) -> "SynthesisCorpusReport":
        if self.consumed_count != len(self.results):
            raise ValueError("SYNTHESIS_REPORT_CONSUMED_COUNT_MISMATCH")
        generated = tuple(
            result
            for result in self.results
            if result.status is SynthesisSceneStatus.GENERATED
        )
        if self.generated_count != len(generated):
            raise ValueError("SYNTHESIS_REPORT_GENERATED_COUNT_MISMATCH")
        if self.unique_manifest_count != len(
            {result.manifest_digest for result in generated}
        ):
            raise ValueError("SYNTHESIS_REPORT_MANIFEST_COUNT_MISMATCH")
        if self.unique_structural_signature_count != len(
            {
                cast(StructuralDiversitySignature, result.structural_signature).digest
                for result in generated
            }
        ):
            raise ValueError("SYNTHESIS_REPORT_SIGNATURE_COUNT_MISMATCH")
        expected_job_condition_quotas = {
            job_condition_quota: sum(
                job_condition_quota in result.derived_job_condition_quotas
                for result in generated
            )
            for job_condition_quota in sorted(
                {
                    job_condition_quota
                    for result in generated
                    for job_condition_quota in result.derived_job_condition_quotas
                }
            )
        }
        if self.job_condition_quota_counts != expected_job_condition_quotas:
            raise ValueError("SYNTHESIS_REPORT_JOB_CONDITION_QUOTA_COUNT_MISMATCH")
        expected_failures = tuple(
            f"{job_condition_quota}:{self.job_condition_quota_counts.get(job_condition_quota, 0)}<{minimum}"
            for job_condition_quota, minimum in sorted(
                self.required_job_condition_quota_minima.items()
            )
            if self.job_condition_quota_counts.get(job_condition_quota, 0) < minimum
        )
        if self.pane_coverage_failures != expected_failures:
            raise ValueError("SYNTHESIS_REPORT_PANE_COVERAGE_FAILURE_MISMATCH")
        return self

    @property
    def neutral_phase_complete(self) -> bool:
        """This cannot claim the simulator built it, or that a person accepted it."""
        return (
            self.requested_count
            == self.consumed_count
            == self.generated_count
            == self.unique_manifest_count
            == self.unique_structural_signature_count
            and not self.pane_coverage_failures
        )

    @property
    def digest(self) -> str:
        return _digest(self.model_dump(mode="json"))


def structural_diversity_signature(
    scene: ResidentialSceneSpec,
) -> StructuralDiversitySignature:
    """Hash compiled task-relevant structure after coarse fixed quantization."""
    objects_by_id = {item.semantic_id: item for item in scene.objects}
    approach_window_kinds = _approach_window_kinds(scene, objects_by_id)
    scene_object_records = []
    for item in scene.objects:
        parent = objects_by_id.get(item.parent_id or "")
        owner = objects_by_id.get(item.owner)
        geometry = item.geometry.model_dump(mode="json")
        scene_object_records.append(
            {
                "geometry_type": type(item.geometry).__name__,
                "geometry": _quantize_mapping(geometry),
                "scene_object_type": item.scene_object_type.value,
                "material": item.material.value if item.material is not None else None,
                "interaction_role": item.interaction_role.value,
                "parent_type": parent.scene_object_type.value
                if parent is not None
                else None,
                "owner_type": owner.scene_object_type.value
                if owner is not None
                else None,
                "protected": item.protected,
                "reachable": item.reachable,
                "tags": sorted(item.tags),
            }
        )
    terrain_heights = [
        [_quantize_m(sample * scene.terrain.vertical_scale_m) for sample in row]
        for row in scene.terrain.height_samples
    ]
    structure = {
        "active_lot": _polygon(scene.active_lot),
        "stay_region": _polygon(scene.stay_region),
        "no_go_regions": sorted(
            (_polygon(region) for region in scene.no_go_regions), key=_canonical
        ),
        "safe_job_completion_pose": _point(scene.safe_job_completion_pose),
        "approach_poses": sorted(
            (
                {
                    "position": _point(pose.position),
                    "heading": _quantize_angle_rad(pose.heading_rad),
                    "window_type": approach_window_kinds[pose.window_id],
                }
                for pose in scene.approach_poses
            ),
            key=_canonical,
        ),
        "difficulty": scene.difficulty.model_dump(mode="json"),
        "terrain": {
            "case": scene.terrain_profile.terrain_case,
            "support_intent": scene.terrain_profile.support_intent,
            "frontage_transition": scene.terrain_profile.frontage_transition,
            "frontage_grade": _quantize_deg(scene.terrain_profile.frontage_grade_deg),
            "horizontal_scale": _quantize_m(scene.terrain.horizontal_scale_m),
            "heights": terrain_heights,
        },
        "task": {
            "eligible_pane_count": scene.job_specification.eligible_pane_count,
            "required_pane_count": scene.job_specification.required_pane_count,
            "expected_manual_pane_count": (
                scene.job_specification.expected_manual_pane_count
            ),
            "water_supply_mode": scene.job_specification.water_supply_mode.value,
            "dynamic_job_site_changes": sorted(
                (
                    {
                        "trigger_time": _quantize_m(event.trigger_time_s),
                        "affected_kinds": sorted(
                            objects_by_id[item_id].scene_object_type.value
                            for item_id in event.affected_scene_object_ids
                        ),
                        "invalidates": sorted(event.invalidates),
                        "expected_response": event.expected_response.value,
                    }
                    for event in scene.job_specification.dynamic_job_site_changes
                ),
                key=_canonical,
            ),
        },
        "objects": sorted(scene_object_records, key=_canonical),
    }
    return StructuralDiversitySignature(digest=_digest(structure))


def _approach_window_kinds(
    scene: ResidentialSceneSpec,
    objects_by_id: dict[str, SceneObject],
) -> dict[str, str]:
    """Resolve concrete or assembly-level approach references to scene object types."""
    kinds: dict[str, str] = {}
    for pose in scene.approach_poses:
        if item := objects_by_id.get(pose.window_id):
            kinds[pose.window_id] = item.scene_object_type.value
            continue
        owned_pane_kinds = {
            objects_by_id[pane_surface.pane_id].scene_object_type.value
            for pane_surface in scene.pane_surfaces
            if pane_surface.window_id == pose.window_id
            and pane_surface.pane_id in objects_by_id
        }
        if len(owned_pane_kinds) != 1:
            raise ValueError(
                f"STRUCTURAL_SIGNATURE_APPROACH_WINDOW_UNRESOLVED:{pose.window_id}"
            )
        kinds[pose.window_id] = owned_pane_kinds.pop()
    return kinds


def scene_manifest_digest(scene: ResidentialSceneSpec) -> str:
    return _digest(scene.model_dump(mode="json"))


def _quantize_mapping(value: object, key: str = "") -> object:
    if isinstance(value, dict):
        return {
            item_key: _quantize_mapping(item_value, item_key)
            for item_key, item_value in sorted(value.items())
        }
    if isinstance(value, list):
        return [_quantize_mapping(item, key) for item in value]
    if isinstance(value, float):
        return _quantize_deg(value) if key.endswith("_deg") else _quantize_m(value)
    return value


def _point(point: object) -> tuple[int, int]:
    return (_quantize_m(getattr(point, "x_m")), _quantize_m(getattr(point, "y_m")))


def _polygon(polygon: object) -> tuple[tuple[int, int], ...]:
    points = tuple(_point(point) for point in getattr(polygon, "vertices"))
    variants = tuple(points[index:] + points[:index] for index in range(len(points)))
    reversed_points = tuple(reversed(points))
    variants += tuple(
        reversed_points[index:] + reversed_points[:index]
        for index in range(len(reversed_points))
    )
    return min(variants)


def _quantize_m(value: float) -> int:
    return round(value / HORIZONTAL_QUANTIZATION_M)


def _quantize_deg(value: float) -> int:
    return round(value / ANGLE_QUANTIZATION_DEG)


def _quantize_angle_rad(value: float) -> int:
    return _quantize_deg(value * 180.0 / 3.141592653589793)


def _canonical(value: object) -> str:
    return dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True)


def _digest(value: object) -> str:
    return sha256(_canonical(value).encode()).hexdigest()
