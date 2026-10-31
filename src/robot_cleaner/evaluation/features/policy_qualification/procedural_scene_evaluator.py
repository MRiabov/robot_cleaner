"""Artifact-driven four-suite M8 final qualification orchestrator."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    PopulationCatalog,
)
from robot_cleaner.evaluation.features.policy_qualification.procedural_qualification import (
    ArtifactEntry,
    ArtifactIndex,
    PolicyQualificationStatus,
)
from robot_cleaner.evaluation.features.policy_qualification.scene_qualification import (
    M8CorpusExecutionReport,
    M8CoverageReport,
    M8CoverageSpecification,
    M8PopulationAudit,
    M8ReviewSelection,
    M8VisualReviewClosure,
)
from robot_cleaner.evaluation.infrastructure.corpus.corpus_analysis import (
    audit_population_catalog,
    build_coverage_report,
    select_visual_review_sample,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    ENV_012_REQUIRED_COUNT,
    ENV_012_STRATUM_MINIMA,
    SynthesisCorpusReport,
    scene_manifest_digest,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec


class M8SuiteName(StrEnum):
    """The four required M8 qualification suites."""

    NEUTRAL_PROPERTY = "neutral-property"
    REFERENCE_CLOSURE = "reference-closure"
    GENESIS_POLICY_QUALIFICATION = "genesis-policy-qualification"
    BUSINESS_JOB = "business-job"


class M8EvaluationExitCode(IntEnum):
    SUCCESS = 0
    POLICY_QUALIFICATION_FAILED = 10
    M8_INCOMPLETE = 20


class M8SuiteCheck(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    check_id: str = Field(min_length=1)
    passed: bool
    detail: str = Field(min_length=1)


class M8SuiteResult(BaseModel):
    """One suite's checks; status is derived rather than caller-injected."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    qualification_suite: M8SuiteName
    checks: tuple[M8SuiteCheck, ...] = Field(min_length=1)
    status: PolicyQualificationStatus


class M8EvaluationReport(BaseModel):
    """Aggregate M8 outcome with explicit missing and invalid evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    evaluation_revision: str
    selected_suites: tuple[M8SuiteName, ...]
    suite_results: tuple[M8SuiteResult, ...]
    status: str
    missing_required_artifacts: tuple[str, ...]
    invalid_artifacts: tuple[str, ...]
    policy_qualification_input_digest: str
    input_artifact_digests: dict[str, str]


_ALL_SUITES = tuple(M8SuiteName)
_EVALUATION_REVISION = "m8-final-qualification-v1"
_REQUIRED_FILES = {
    "neutral": "neutral-corpus-report.json",
    "execution": "m8-corpus-execution-report.json",
    "coverage": "m8-coverage-report.json",
    "coverage_specification": "m8-coverage-specification.json",
    "review_selection": "m8-review-selection.json",
    "review_closure": "m8-visual-review-closure.json",
    "population_catalog": "m8-population-catalog.json",
}
_ModelT = TypeVar("_ModelT", bound=BaseModel)


def evaluate_procedural_environments(
    output_dir: Path,
    selected_suite: M8SuiteName | None = None,
    *,
    evidence_dir: Path = Path("artifacts/milestone-8/final-qualification"),
) -> tuple[M8EvaluationReport, M8EvaluationExitCode]:
    """Evaluate real corpus artifacts; never synthesize passing evidence."""
    suites = (selected_suite,) if selected_suite is not None else _ALL_SUITES
    missing: list[str] = []
    invalid: list[str] = []
    digests: dict[str, str] = {}
    loaded: dict[str, BaseModel] = {}
    model_types: dict[str, type[BaseModel]] = {
        "neutral": SynthesisCorpusReport,
        "execution": M8CorpusExecutionReport,
        "coverage": M8CoverageReport,
        "coverage_specification": M8CoverageSpecification,
        "review_selection": M8ReviewSelection,
        "review_closure": M8VisualReviewClosure,
        "population_catalog": PopulationCatalog,
    }
    for artifact_id, relative_path in _REQUIRED_FILES.items():
        path = evidence_dir / relative_path
        if not path.is_file():
            missing.append(artifact_id)
            continue
        contents = path.read_bytes()
        digests[artifact_id] = sha256(contents).hexdigest()
        try:
            loaded[artifact_id] = model_types[artifact_id].model_validate_json(contents)
        except ValueError as error:
            invalid.append(f"{artifact_id}:{type(error).__name__}:{error}")
    neutral = _as(loaded.get("neutral"), SynthesisCorpusReport)
    execution = _as(loaded.get("execution"), M8CorpusExecutionReport)
    coverage = _as(loaded.get("coverage"), M8CoverageReport)
    coverage_specification = _as(
        loaded.get("coverage_specification"), M8CoverageSpecification
    )
    review_selection = _as(loaded.get("review_selection"), M8ReviewSelection)
    review_closure = _as(loaded.get("review_closure"), M8VisualReviewClosure)
    catalog = _as(loaded.get("population_catalog"), PopulationCatalog)
    population_audit = (
        audit_population_catalog(
            catalog, tuple(ENV_012_STRATUM_MINIMA), artifact_root=evidence_dir
        )
        if catalog is not None
        else None
    )
    results_by_suite = {
        M8SuiteName.NEUTRAL_PROPERTY: _neutral_suite(neutral, execution, evidence_dir),
        M8SuiteName.REFERENCE_CLOSURE: _reference_suite(
            coverage_specification,
            coverage,
            execution,
            review_selection,
            review_closure,
        ),
        M8SuiteName.GENESIS_POLICY_QUALIFICATION: _genesis_suite(
            neutral, execution, evidence_dir
        ),
        M8SuiteName.BUSINESS_JOB: _business_suite(
            neutral, coverage, catalog, population_audit
        ),
    }
    suite_results = tuple(results_by_suite[suite] for suite in suites)
    input_digest = sha256(
        dumps(digests, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    incomplete = bool(missing)
    failed = bool(invalid) or any(
        item.status is not PolicyQualificationStatus.PASS for item in suite_results
    )
    status = (
        "M8_INCOMPLETE"
        if incomplete
        else "POLICY_QUALIFICATION_FAILED"
        if failed
        else "PASS"
    )
    report = M8EvaluationReport(
        evaluation_revision=_EVALUATION_REVISION,
        selected_suites=suites,
        suite_results=suite_results,
        status=status,
        missing_required_artifacts=tuple(sorted(missing)),
        invalid_artifacts=tuple(sorted(invalid)),
        policy_qualification_input_digest=input_digest,
        input_artifact_digests=dict(sorted(digests.items())),
    )
    _write_artifacts(output_dir / input_digest, report, population_audit, execution)
    if incomplete:
        return report, M8EvaluationExitCode.M8_INCOMPLETE
    if failed:
        return report, M8EvaluationExitCode.POLICY_QUALIFICATION_FAILED
    return report, M8EvaluationExitCode.SUCCESS


def _neutral_suite(
    neutral: SynthesisCorpusReport | None,
    execution: M8CorpusExecutionReport | None,
    evidence_dir: Path,
) -> M8SuiteResult:
    checks = (
        _check("neutral-present", neutral is not None, "neutral corpus report loaded"),
        _check(
            "exact-1000-neutral",
            neutral is not None
            and neutral.requested_count
            == neutral.consumed_count
            == neutral.generated_count
            == neutral.unique_manifest_count
            == neutral.unique_structural_signature_count
            == ENV_012_REQUIRED_COUNT,
            "exact preregistered denominator, manifests, and structural signatures",
        ),
        _check(
            "neutral-coverage-minima",
            neutral is not None and not neutral.coverage_failures,
            "neutral mandatory stratum minima",
        ),
        _check(
            "neutral-artifact-digests",
            neutral is not None and _neutral_artifacts_valid(neutral, evidence_dir),
            "every neutral scene path and canonical digest is current",
        ),
        _check(
            "execution-bound-to-neutral",
            neutral is not None
            and execution is not None
            and execution.neutral_report_digest == neutral.digest,
            "execution report references the exact neutral report digest",
        ),
    )
    return _qualification_suite(M8SuiteName.NEUTRAL_PROPERTY, checks)


def _reference_suite(
    specification: M8CoverageSpecification | None,
    coverage: M8CoverageReport | None,
    execution: M8CorpusExecutionReport | None,
    selection: M8ReviewSelection | None,
    closure: M8VisualReviewClosure | None,
) -> M8SuiteResult:
    execution_render_digests = (
        {
            item.unit_id: item.render.manifest_digest
            for item in execution.results
            if item.render is not None
        }
        if execution is not None
        else {}
    )
    checks = (
        _check(
            "coverage-specification-bound",
            specification is not None
            and coverage is not None
            and coverage.specification_revision == specification.revision
            and coverage.specification_digest == specification.digest,
            "coverage report references the exact preregistered specification",
        ),
        _check("coverage-present", coverage is not None, "coverage report loaded"),
        _check(
            "coverage-closed",
            coverage is not None and coverage.complete,
            "categorical, pair, continuous-bin, terrain, and soiling coverage",
        ),
        _check(
            "coverage-reproduced",
            _coverage_reproduces(specification, coverage),
            "coverage counts and failures reproduce from compiled-scene facts",
        ),
        _check(
            "review-selection-bound",
            coverage is not None
            and selection is not None
            and selection.coverage_report_digest == coverage.digest,
            "review selection references the exact coverage report",
        ),
        _check(
            "review-selection-reproduced",
            _selection_reproduces(specification, coverage, selection),
            "fixed scenes, buckets, extrema, outliers, and fill reproduce exactly",
        ),
        _check(
            "review-sample-size",
            selection is not None and len(selection.selected_unit_ids) >= 100,
            "at least 100 deterministic bucket/extremum/outlier units selected",
        ),
        _check(
            "independent-review-closed",
            selection is not None
            and closure is not None
            and closure.selection_digest == selection.digest
            and set(closure.reviewed_unit_ids) == set(selection.selected_unit_ids)
            and not closure.failed_unit_ids,
            "every selected unit received passing human visual inspection",
        ),
        _check(
            "independent-review-render-digests",
            closure is not None
            and bool(execution_render_digests)
            and closure.render_manifest_digests
            == {
                unit_id: execution_render_digests[unit_id]
                for unit_id in closure.reviewed_unit_ids
                if unit_id in execution_render_digests
            }
            and len(closure.render_manifest_digests) == len(closure.reviewed_unit_ids),
            "review decisions reference the exact evaluated render manifests",
        ),
    )
    return _qualification_suite(M8SuiteName.REFERENCE_CLOSURE, checks)


def _coverage_reproduces(
    specification: M8CoverageSpecification | None,
    coverage: M8CoverageReport | None,
) -> bool:
    if specification is None or coverage is None:
        return False
    try:
        return build_coverage_report(specification, coverage.scenes) == coverage
    except ValueError:
        return False


def _selection_reproduces(
    specification: M8CoverageSpecification | None,
    coverage: M8CoverageReport | None,
    selection: M8ReviewSelection | None,
) -> bool:
    if specification is None or coverage is None or selection is None:
        return False
    try:
        return select_visual_review_sample(specification, coverage) == selection
    except ValueError:
        return False


def _genesis_suite(
    neutral: SynthesisCorpusReport | None,
    execution: M8CorpusExecutionReport | None,
    evidence_dir: Path,
) -> M8SuiteResult:
    neutral_ids = (
        tuple(item.unit_id for item in neutral.results) if neutral is not None else ()
    )
    checks = (
        _check("execution-present", execution is not None, "execution report loaded"),
        _check(
            "exact-1000-runtime-renders",
            execution is not None and execution.complete,
            "all 1,000 units built, reset, stepped, rendered, and met budgets",
        ),
        _check(
            "execution-denominator-order",
            execution is not None
            and neutral is not None
            and execution.requested_unit_ids == neutral_ids,
            "runtime results preserve the exact neutral unit order",
        ),
        _check(
            "scene-digest-parity",
            execution is not None
            and neutral is not None
            and len(execution.results) == len(neutral.results)
            and all(
                result.source_scene_digest == source.manifest_digest
                for result, source in zip(
                    execution.results, neutral.results, strict=True
                )
            ),
            "source, runtime, and render identities remain digest-bound",
        ),
        _check(
            "execution-artifact-digests",
            execution is not None
            and _execution_artifacts_valid(execution, evidence_dir),
            "render, overview, and registration artifact bytes match the report",
        ),
    )
    return _qualification_suite(M8SuiteName.GENESIS_POLICY_QUALIFICATION, checks)


def _business_suite(
    neutral: SynthesisCorpusReport | None,
    coverage: M8CoverageReport | None,
    catalog: PopulationCatalog | None,
    population_audit: M8PopulationAudit | None,
) -> M8SuiteResult:
    synthesis_ids = (
        {item.unit_id for item in neutral.results} if neutral is not None else set()
    )
    reserved_ids = (
        {
            entry.entry_id
            for reservation in catalog.reservations
            for entry in reservation.entries
        }
        if catalog is not None
        else set()
    )
    synthesis_fingerprints = (
        {
            (item.structural_signature.revision, item.structural_signature.digest)
            for item in neutral.results
            if item.structural_signature is not None
        }
        if neutral is not None
        else set()
    )
    reserved_fingerprints = (
        {
            (
                entry.structural_fingerprint_revision,
                entry.structural_fingerprint,
            )
            for reservation in catalog.reservations
            for entry in reservation.entries
        }
        if catalog is not None
        else set()
    )
    checks = (
        _check(
            "task-oracles-complete",
            coverage is not None
            and len(coverage.scenes) == ENV_012_REQUIRED_COUNT
            and len({item.task_oracle_digest for item in coverage.scenes})
            == ENV_012_REQUIRED_COUNT,
            "every scene has immutable complete evaluator truth",
        ),
        _check(
            "population-catalog-present",
            catalog is not None,
            "sealed population catalog loaded",
        ),
        _check(
            "population-reservations-qualified",
            population_audit is not None and population_audit.complete,
            "validation/future/challenge size, strata, soiling, and sealing gates",
        ),
        _check(
            "synthesis-population-disjoint",
            bool(synthesis_ids)
            and not synthesis_ids.intersection(reserved_ids)
            and not synthesis_fingerprints.intersection(reserved_fingerprints),
            "ENV-012 and ENV-011 IDs and structural fingerprints are disjoint",
        ),
    )
    return _qualification_suite(M8SuiteName.BUSINESS_JOB, checks)


def _check(check_id: str, passed: bool, detail: str) -> M8SuiteCheck:
    return M8SuiteCheck(check_id=check_id, passed=passed, detail=detail)


def _neutral_artifacts_valid(
    neutral: SynthesisCorpusReport, evidence_dir: Path
) -> bool:
    for result in neutral.results:
        if result.manifest_relative_path is None or result.manifest_digest is None:
            return False
        path = _contained_path(evidence_dir, result.manifest_relative_path)
        if path is None or not path.is_file():
            return False
        try:
            scene = ResidentialSceneSpec.model_validate_json(
                path.read_text(encoding="utf-8")
            )
        except (OSError, UnicodeError, ValueError):
            return False
        if scene_manifest_digest(scene) != result.manifest_digest:
            return False
    return True


def _execution_artifacts_valid(
    execution: M8CorpusExecutionReport, evidence_dir: Path
) -> bool:
    for result in execution.results:
        if result.runtime is None or result.render is None:
            return False
        unit_root = evidence_dir / "units" / f"{result.ordinal:04d}"
        artifacts = (
            (
                result.runtime.registration_manifest_relative_path,
                result.runtime.registration_manifest_digest,
            ),
            (result.render.manifest_relative_path, result.render.manifest_digest),
            (result.render.overview_relative_path, result.render.overview_digest),
        )
        for relative_path, digest in artifacts:
            path = _contained_path(unit_root, relative_path)
            if (
                path is None
                or not path.is_file()
                or sha256(path.read_bytes()).hexdigest() != digest
            ):
                return False
    return True


def _contained_path(root: Path, relative_path: str) -> Path | None:
    root = root.resolve()
    candidate = (root / relative_path).resolve()
    return candidate if candidate.is_relative_to(root) else None


def _qualification_suite(
    suite: M8SuiteName, checks: tuple[M8SuiteCheck, ...]
) -> M8SuiteResult:
    return M8SuiteResult(
        qualification_suite=suite,
        checks=checks,
        status=(
            PolicyQualificationStatus.PASS
            if all(item.passed for item in checks)
            else PolicyQualificationStatus.FAIL
        ),
    )


def _as(value: BaseModel | None, model_type: type[_ModelT]) -> _ModelT | None:
    return value if isinstance(value, model_type) else None


def _write_artifacts(
    output_dir: Path,
    report: M8EvaluationReport,
    population_audit: M8PopulationAudit | None,
    execution: M8CorpusExecutionReport | None,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "summary.json": report.model_dump_json(indent=2) + "\n",
        "coverage-matrix.json": dumps(
            {
                result.qualification_suite.value: {
                    check.check_id: check.passed for check in result.checks
                }
                for result in report.suite_results
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        "cost-report.json": dumps(
            {
                "suite_count": len(report.suite_results),
                "execution_aggregate": (
                    execution.aggregate_performance.model_dump(mode="json")
                    if execution is not None
                    else None
                ),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        "revisions.json": dumps(
            {"evaluation_revision": _EVALUATION_REVISION}, indent=2, sort_keys=True
        )
        + "\n",
        "population-audit.json": (
            population_audit.model_dump_json(indent=2) + "\n"
            if population_audit is not None
            else "null\n"
        ),
    }
    for result in report.suite_results:
        artifacts[f"suite-results/{result.qualification_suite.value}.json"] = (
            result.model_dump_json(indent=2) + "\n"
        )
    for relative_path, contents in artifacts.items():
        target = output_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")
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
            policy_qualification_input_digest=report.policy_qualification_input_digest,
            artifacts=entries,
        ).model_dump_json(indent=2)
        + "\n",
        encoding="utf-8",
    )
