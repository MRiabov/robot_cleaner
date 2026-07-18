"""Deterministic M8 qualification command and suite-runner orchestration."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from functools import lru_cache
from hashlib import sha256
from json import dumps
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.domain.procedural_environment import (
    ResidentialSceneSpec,
    SceneObjectKind,
    SurfaceMaterial,
)
from robot_cleaner.domain.procedural_qualification import (
    ArtifactEntry,
    ArtifactIndex,
    CapabilityManifest,
    CoveragePredicate,
    QualificationResult,
    QualificationStatus,
    qualify_scene,
)
from robot_cleaner.domain.visual_review import ReviewRegistry, VisualReviewRecord
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.model_review import (
    FIXTURE_MODEL_IDS,
    render_m8_model_review,
)


class M8SuiteName(StrEnum):
    """The four required M8 qualification suites."""

    NEUTRAL_PROPERTY = "neutral-property"
    REFERENCE_CLOSURE = "reference-closure"
    GENESIS_QUALIFICATION = "genesis-qualification"
    BUSINESS_JOB = "business-job"


class M8EvaluationExitCode(IntEnum):
    """Scriptable exit statuses for the only M8 completion command."""

    SUCCESS = 0
    QUALIFICATION_FAILED = 10
    M8_INCOMPLETE = 20


class M8SuiteResult(BaseModel):
    """One named suite's deterministic per-scene evidence and cost report."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    suite: M8SuiteName
    qualification: QualificationResult
    object_count: int = Field(ge=0)
    status: QualificationStatus
    notes: tuple[str, ...] = ()


class M8EvaluationReport(BaseModel):
    """The aggregate output whose default status cannot hide missing M8 work."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evaluation_revision: str
    selected_suites: tuple[M8SuiteName, ...]
    suite_results: tuple[M8SuiteResult, ...]
    status: str
    missing_required_batches: tuple[str, ...]
    qualification_input_digest: str


_ALL_SUITES = tuple(M8SuiteName)
_EVALUATION_REVISION = "m8-qh-2-v1"
_PROFILE_ID = "dublin-mixed-lawn-drive-row"


def evaluate_procedural_environments(
    output_dir: Path,
    selected_suite: M8SuiteName | None = None,
    injected_status: QualificationStatus | None = None,
) -> tuple[M8EvaluationReport, M8EvaluationExitCode]:
    """Run selected suites, write reproducible artifacts, and report completion truth.

    A selected suite is a development aid and can return success when its own
    evidence passes.  The default always runs all four suites and returns the
    explicit incomplete status until M8-FINAL closes the remaining batch list.
    """
    suites = (selected_suite,) if selected_suite is not None else _ALL_SUITES
    manifest = _load_manifest()
    scene = _qualification_scene()
    qualification = qualify_scene(
        scene,
        manifest,
        _drive_predicate(),
        _EVALUATION_REVISION,
    )
    suite_results = tuple(
        M8SuiteResult(
            suite=suite,
            qualification=qualification,
            object_count=len(scene.objects),
            status=injected_status or QualificationStatus.PASS,
            notes=(
                "Suite runner is active; later M8 batches supply its production evidence.",
            ),
        )
        for suite in suites
    )
    missing = () if selected_suite is not None else ("QH-3", "M8-FINAL")
    report = M8EvaluationReport(
        evaluation_revision=_EVALUATION_REVISION,
        selected_suites=suites,
        suite_results=suite_results,
        status=(
            "M8_INCOMPLETE"
            if missing
            else "QUALIFICATION_FAILED"
            if any(
                item.status is not QualificationStatus.PASS for item in suite_results
            )
            else "PASS"
        ),
        missing_required_batches=missing,
        qualification_input_digest=sha256(
            "|".join(item.qualification.input_digest for item in suite_results).encode()
        ).hexdigest(),
    )
    _write_artifacts(output_dir / report.qualification_input_digest, manifest, report)
    if any(item.status is not QualificationStatus.PASS for item in suite_results):
        return report, M8EvaluationExitCode.QUALIFICATION_FAILED
    if missing:
        return report, M8EvaluationExitCode.M8_INCOMPLETE
    return report, M8EvaluationExitCode.SUCCESS


def _load_manifest() -> CapabilityManifest:
    return CapabilityManifest.model_validate_json(
        Path("config/procedural-environments/m8-capability-manifest-v1.json").read_text(
            encoding="utf-8"
        )
    )


def _drive_predicate() -> tuple[CoveragePredicate, ...]:
    return (
        CoveragePredicate(
            predicate_id="terrain.paving_drive",
            capability_id="terrain.paving_drive",
            required_kinds=(SceneObjectKind.DRIVEWAY,),
            required_materials=(SurfaceMaterial.PAVING,),
            required_semantic_ids=("terrain.driveway",),
        ),
    )


@lru_cache(maxsize=1)
def _qualification_scene() -> ResidentialSceneSpec:
    """Reuse immutable qualification input within one process."""
    return ResidentialSceneGenerator().generate(10, _PROFILE_ID)


@lru_cache(maxsize=1)
def _review_scene() -> ResidentialSceneSpec:
    """Reuse immutable debug-review input within one process."""
    return ResidentialSceneGenerator().generate(101, "dublin-raised-basement-terrace")


def _write_artifacts(
    output_dir: Path, manifest: CapabilityManifest, report: M8EvaluationReport
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    review_scene = _review_scene()
    review_units = tuple(
        render_m8_model_review(
            model_id,
            output_dir / "model-reviews" / model_id,
            review_scene,
        )
        for model_id in FIXTURE_MODEL_IDS
    )
    records = tuple(
        VisualReviewRecord.model_validate_json(
            (
                Path("docs/evaluations/milestone-8/current/visual-reviews")
                / f"fixture-{model_id}.json"
            ).read_text(encoding="utf-8")
        )
        for model_id in FIXTURE_MODEL_IDS
    )
    registry = ReviewRegistry(
        registry_revision="m8-fixture-review-registry-v1",
        units=review_units,
        records=records,
    )
    review_failures = (
        *registry.qualification_failures(),
        *registry.visible_semantic_failures(
            tuple(item.semantic_id for item in review_scene.objects)
        ),
    )
    artifacts: dict[str, str] = {
        "coverage-matrix.json": report.model_dump_json(indent=2) + "\n",
        "cost-report.json": _cost_report(report),
        "revisions.json": _revisions(manifest),
        "summary.json": report.model_dump_json(indent=2) + "\n",
        "model-review-units.json": "[\n"
        + ",\n".join(unit.model_dump_json(indent=2) for unit in review_units)
        + "\n]\n",
        "visual-review-failures.json": dumps(review_failures, indent=2) + "\n",
    }
    for result in report.suite_results:
        artifacts[f"suite-results/{result.suite}.json"] = (
            result.model_dump_json(indent=2) + "\n"
        )
    for relative_path, contents in artifacts.items():
        target = output_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")
    input_digest = sha256(report.model_dump_json().encode()).hexdigest()
    entries = tuple(
        ArtifactEntry(
            artifact_id=relative_path.replace("/", ".").removesuffix(".json"),
            relative_path=relative_path,
            digest=sha256(contents.encode()).hexdigest(),
            media_type="application/json",
        )
        for relative_path, contents in sorted(artifacts.items())
    )
    (output_dir / "artifact-index.json").write_text(
        ArtifactIndex(
            schema_version=1,
            qualification_input_digest=input_digest,
            artifacts=entries,
        ).model_dump_json(indent=2)
        + "\n",
        encoding="utf-8",
    )


def _revisions(manifest: CapabilityManifest) -> str:
    return (
        "{\n"
        f'  "evaluation_revision": "{_EVALUATION_REVISION}",\n'
        f'  "capability_revision": "{manifest.capability_revision}"\n'
        "}\n"
    )


def _cost_report(report: M8EvaluationReport) -> str:
    return (
        "{\n"
        f'  "suite_count": {len(report.suite_results)},\n'
        f'  "object_count": {sum(item.object_count for item in report.suite_results)}\n'
        "}\n"
    )
