"""Neutral ENV-012 corpus generation without seed retry or replacement."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    ENV_012_JOB_CONDITION_QUOTA_MINIMA,
    ENV_012_REQUIRED_COUNT,
    StructuralDiversitySignature,
    SynthesisCorpusReport,
    SynthesisPlan,
    SynthesisSceneResult,
    SynthesisSceneStatus,
    scene_manifest_digest,
    structural_diversity_signature,
)
from robot_cleaner.shared.geometry.primitives.primitives import Bounds3D, Polygon2D
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.infrastructure.validation.scene_validator import (
    SceneValidator,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectType

_REPORT_REVISION = "m8-env012-neutral-corpus-v1"


def generate_synthesis_corpus(
    plan: SynthesisPlan,
    output_dir: Path,
    *,
    count: int,
    generate_scene: Callable[[int, str], ResidentialSceneSpec] | None = None,
) -> SynthesisCorpusReport:
    """Consume the first ``count`` pinned entries exactly once and retain failures."""
    if count < 1 or count > len(plan.entries):
        raise ValueError("SYNTHESIS_COUNT_OUTSIDE_PLAN")
    generator = ResidentialSceneGenerator()
    generate = generate_scene or generator.generate
    results: list[SynthesisSceneResult] = []
    for entry in plan.entries[:count]:
        unit_id = (
            f"{plan.plan_revision}:{entry.ordinal}:{entry.profile_id}:{entry.seed}"
        )
        try:
            scene = generate(entry.seed, entry.profile_id)
            validation = SceneValidator().validate(scene)
            if not validation.valid:
                results.append(
                    _failed_result(
                        entry.ordinal,
                        entry.seed,
                        entry.profile_id,
                        unit_id,
                        "SCENE_VALIDATION_FAILED",
                        tuple(reason.value for reason in validation.reasons),
                    )
                )
                continue
            relative_path = Path("scenes") / f"{entry.ordinal:04d}" / "scene.json"
            manifest_digest = scene_manifest_digest(scene)
            _write_text(
                output_dir / relative_path,
                scene.model_dump_json(indent=2) + "\n",
            )
            results.append(
                SynthesisSceneResult(
                    ordinal=entry.ordinal,
                    seed=entry.seed,
                    profile_id=entry.profile_id,
                    status=SynthesisSceneStatus.GENERATED,
                    unit_id=unit_id,
                    generator_revision=scene.generator_revision,
                    asset_catalog_revision=scene.asset_catalog_revision,
                    manifest_relative_path=relative_path.as_posix(),
                    manifest_digest=manifest_digest,
                    structural_signature=structural_diversity_signature(scene),
                    derived_job_condition_quotas=derive_synthesis_job_condition_quotas(
                        scene
                    ),
                )
            )
        except Exception as error:  # noqa: BLE001 - failures are recorded in the corpus report
            results.append(
                _failed_result(
                    entry.ordinal,
                    entry.seed,
                    entry.profile_id,
                    unit_id,
                    f"{type(error).__name__}:{error}",
                )
            )
    report = _report(plan, count, tuple(results))
    _write_text(
        output_dir / "neutral-corpus-report.json",
        report.model_dump_json(indent=2) + "\n",
    )
    return report


def derive_synthesis_job_condition_quotas(
    scene: ResidentialSceneSpec,
) -> tuple[str, ...]:
    """Derive only job condition quotas shown by compiled topology, geometry, and materials."""
    job_condition_quotas: set[str] = set()
    topology = scene.topology
    if topology is not None:
        job_condition_quotas.add(
            f"settlement:{topology.settlement_family.value.lower()}"
        )
        job_condition_quotas.add("settlement-property-form")
        if topology.gate_variant == "SIDE":
            job_condition_quotas.add("side-access")
        if topology.gate_variant in {"FRONT", "WIDE"}:
            job_condition_quotas.add("front-access")
    materials = {item.material for item in scene.objects if item.material is not None}
    if materials & {MountingSurfaceMaterial.CONCRETE, MountingSurfaceMaterial.TARMAC}:
        job_condition_quotas.add("concrete-asphalt")
    if MountingSurfaceMaterial.GRASS in materials:
        job_condition_quotas.add("grass")
    if materials & {
        MountingSurfaceMaterial.STONE,
        MountingSurfaceMaterial.GRAVEL_LOOSE,
        MountingSurfaceMaterial.MUD_RISK,
    }:
        job_condition_quotas.add("rock-irregular-obstructed-terrain")
    grade = abs(scene.terrain_profile.frontage_grade_deg)
    if 1.0 <= grade <= 5.0:
        job_condition_quotas.add("positive-grade-1-through-5-degrees")
    elif 5.0 < grade <= 15.0:
        job_condition_quotas.add("positive-grade-over-5-through-15-degrees")
    elif 15.0 < grade <= 30.0:
        job_condition_quotas.add("positive-grade-over-15-through-30-degrees")
        if grade >= 27.0:
            job_condition_quotas.add("positive-grade-27-through-30-degrees")
    if grade > 5.0 or any(
        item.scene_object_type is SceneObjectType.STEP for item in scene.objects
    ):
        job_condition_quotas.add("raised-or-terraced-frontage")
    pane_centres = [
        item.geometry.center_z_m
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
    ]
    if pane_centres and max(pane_centres) - min(pane_centres) >= 1.0:
        job_condition_quotas.add("target-height")
    if scene.job_specification.water_supply_mode.value == "HOSE_CONNECTED":
        job_condition_quotas.add("hose-connected")
    else:
        job_condition_quotas.add("tank-reserve")
    if scene.job_specification.dynamic_job_site_changes:
        job_condition_quotas.add("solvable-dynamic-job-site-change")
    garden = scene.garden
    if garden is not None:
        traversable_regions = tuple(
            region for region in garden.regions.regions if region.traversable
        )
        traversable_widths = [
            _polygon_minimum_span(region.polygon) for region in traversable_regions
        ]
        if traversable_widths and min(traversable_widths) <= 1.0:
            job_condition_quotas.add("narrow-access")
        houses = tuple(
            item
            for item in scene.objects
            if item.scene_object_type is SceneObjectType.HOUSE
        )
        if houses:
            house_bounds = tuple(item.geometry.world_frame_bounds for item in houses)
            if any(
                max(point.y_m for point in region.polygon.vertices)
                > max(bounds.maximum.y_m for bounds in house_bounds)
                for region in traversable_regions
            ):
                job_condition_quotas.add("rear-access")
            if any(
                _region_runs_beside_house(region.polygon, house_bounds)
                for region in traversable_regions
            ):
                job_condition_quotas.add("side-access")
    return tuple(sorted(job_condition_quotas))


def _polygon_minimum_span(polygon: Polygon2D) -> float:
    points = polygon.vertices
    return min(
        max(point.x_m for point in points) - min(point.x_m for point in points),
        max(point.y_m for point in points) - min(point.y_m for point in points),
    )


def _region_runs_beside_house(
    polygon: Polygon2D, house_bounds: tuple[Bounds3D, ...]
) -> bool:
    points = polygon.vertices
    minimum_x = min(point.x_m for point in points)
    maximum_x = max(point.x_m for point in points)
    minimum_y = min(point.y_m for point in points)
    maximum_y = max(point.y_m for point in points)
    return any(
        maximum_y > bounds.minimum.y_m
        and minimum_y < bounds.maximum.y_m
        and (maximum_x <= bounds.minimum.x_m or minimum_x >= bounds.maximum.x_m)
        for bounds in house_bounds
    )


def _failed_result(
    ordinal: int,
    seed: int,
    profile_id: str,
    unit_id: str,
    failure_reason: str,
    validation_reasons: tuple[str, ...] = (),
) -> SynthesisSceneResult:
    return SynthesisSceneResult(
        ordinal=ordinal,
        seed=seed,
        profile_id=profile_id,
        status=SynthesisSceneStatus.FAILED,
        unit_id=unit_id,
        validation_reasons=validation_reasons,
        failure_reason=failure_reason,
    )


def _report(
    plan: SynthesisPlan,
    count: int,
    results: tuple[SynthesisSceneResult, ...],
) -> SynthesisCorpusReport:
    generated = tuple(
        result for result in results if result.status is SynthesisSceneStatus.GENERATED
    )
    job_condition_quotas = sorted(
        {item for result in generated for item in result.derived_job_condition_quotas}
    )
    job_condition_quota_counts = {
        job_condition_quota: sum(
            job_condition_quota in result.derived_job_condition_quotas
            for result in generated
        )
        for job_condition_quota in job_condition_quotas
    }
    required_minima = (
        ENV_012_JOB_CONDITION_QUOTA_MINIMA if count == ENV_012_REQUIRED_COUNT else {}
    )
    return SynthesisCorpusReport(
        report_revision=_REPORT_REVISION,
        plan_revision=plan.plan_revision,
        plan_digest=plan.digest,
        requested_count=count,
        consumed_count=len(results),
        generated_count=len(generated),
        unique_manifest_count=len({result.manifest_digest for result in generated}),
        unique_structural_signature_count=len(
            {
                cast(StructuralDiversitySignature, result.structural_signature).digest
                for result in generated
            }
        ),
        job_condition_quota_counts=job_condition_quota_counts,
        required_job_condition_quota_minima=required_minima,
        pane_coverage_failures=tuple(
            f"{job_condition_quota}:{job_condition_quota_counts.get(job_condition_quota, 0)}<{minimum}"
            for job_condition_quota, minimum in sorted(required_minima.items())
            if job_condition_quota_counts.get(job_condition_quota, 0) < minimum
        ),
        results=results,
    )


def _write_text(path: Path, contents: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents, encoding="utf-8")
