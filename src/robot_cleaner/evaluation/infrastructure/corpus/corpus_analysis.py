"""Simulator-neutral policy qualification corpus analysis."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import quantiles

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    SeedCatalog,
    SeedSplit,
)
from robot_cleaner.evaluation.features.policy_qualification.scene_policy_qualification import (
    M8CorpusExecutionReport,
    M8OracleTruthAudit,
    M8PaneCoverageReport,
    M8PaneCoverageSpecification,
    M8ReviewSelection,
    M8ReviewVerdict,
    M8SceneAnalysis,
    M8SeedAudit,
    M8VisualReviewClosure,
    M8VisualReviewSubmission,
    canonical_digest,
)
from robot_cleaner.evaluation.infrastructure.corpus.synthesis_corpus import (
    scene_manifest_digest,
)
from robot_cleaner.simulation.scene.features.openings.models import PaneCleanability
from robot_cleaner.simulation.scene.infrastructure.corpus.synthesis import (
    derive_synthesis_job_condition_quotas,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec, SceneObjectType


def audit_oracle_truth(unit_id: str, scene: ResidentialSceneSpec) -> M8OracleTruthAudit:
    """Reject missing truth across scene objects that individual Pydantic data models cannot see."""
    failures: list[str] = []
    access = scene.access_plan
    candidates = {item.candidate_id: item for item in access.spawn_candidates}
    default = candidates.get(access.default_spawn_candidate_id)
    if default is None or not default.qualified:
        failures.append("ORACLE_TRUTH_DEFAULT_SPAWN_UNQUALIFIED")
    elif default.initial_pose.robot_revision != access.robot_revision:
        failures.append("ORACLE_TRUTH_ROBOT_REVISION_MISMATCH")
    elif not all(item.passed for item in default.spawn_admission_check_results):
        failures.append("ORACLE_TRUTH_DEFAULT_SPAWN_PHYSICAL_CHECK_FAILED")
    routes = tuple(
        route
        for route in access.routes
        if route.start_spawn_candidate_id == access.default_spawn_candidate_id
    )
    if not routes:
        failures.append("ORACLE_TRUTH_DEFAULT_SPAWN_ROUTE_MISSING")
    if not any(route.safe_job_completion_pose_included for route in routes):
        failures.append("ORACLE_TRUTH_SAFE_JOB_COMPLETION_ROUTE_MISSING")
    target_panes = set(scene.job_specification.target_pane_ids)
    pane_surfaces = {item.pane_id: item for item in scene.pane_surfaces}
    target_windows = {pane_surfaces[pane_id].window_id for pane_id in target_panes}
    approached_windows = {item.window_id for item in scene.approach_poses}
    routed_windows = {
        window_id for route in routes for window_id in route.approach_window_ids
    }
    if not target_windows & approached_windows:
        failures.append("ORACLE_TRUTH_TARGET_APPROACH_MISSING")
    if not target_windows & routed_windows:
        failures.append("ORACLE_TRUTH_TARGET_ROUTE_MISSING")
    cleanable = {
        item.pane_id
        for item in scene.pane_surfaces
        if item.cleanability is PaneCleanability.CLEANABLE
    }
    manual_count = sum(
        item.scene_object_type is SceneObjectType.PANE and item.reachable is False
        for item in scene.objects
    )
    if target_panes - cleanable:
        failures.append("ORACLE_TRUTH_TARGET_NOT_CLEANABLE")
    if manual_count != scene.job_specification.expected_manual_pane_count:
        failures.append("ORACLE_TRUTH_MANUAL_COUNTED_ATTEMPTS_MISMATCH")
    if not any(item.protected for item in scene.objects):
        failures.append("ORACLE_TRUTH_PROTECTED_SCENE_OBJECTS_MISSING")
    if any(
        not event.expected_response.value
        for event in scene.job_specification.dynamic_job_site_changes
    ):
        failures.append("ORACLE_TRUTH_DYNAMIC_OUTCOME_MISSING")
    frontage_outcomes = tuple(
        item
        for item in scene.generation_decisions
        if item.startswith(
            (
                "frontage_spawn:",
                "frontage_route:",
                "frontage_retreat:",
                "frontage_cleaning_base:",
                "frontage_skip:",
                "frontage_manual:",
            )
        )
    )
    if scene.terrain_profile.frontage_grade_deg != 0.0:
        required_outcomes = (
            "frontage_spawn:",
            "frontage_route:",
            "frontage_retreat:",
            "frontage_cleaning_base:",
        )
        if any(
            not any(item.startswith(prefix) for item in frontage_outcomes)
            for prefix in required_outcomes
        ):
            failures.append("ORACLE_TRUTH_FRONTAGE_OUTCOME_INCOMPLETE")
    if (
        scene.topology is not None
        and scene.topology.settlement_family.value != "BUNGALOW"
    ):
        if len(target_windows) < 2 or len(target_panes) < 4:
            failures.append("ORACLE_TRUTH_NOMINAL_TARGET_COUNTED_ATTEMPTS_TOO_SMALL")
        if len(target_windows & approached_windows) < 2:
            failures.append("ORACLE_TRUTH_NOMINAL_BASE_APPROACHES_TOO_FEW")
        objects_by_id = {item.semantic_id: item for item in scene.objects}
        target_heights = tuple(
            objects_by_id[pane_id].geometry.world_frame_bounds.maximum.z_m
            for pane_id in target_panes
        )
        if max(target_heights) - min(target_heights) < 1.0:
            failures.append("ORACLE_TRUTH_NOMINAL_TARGET_HEIGHT_BANDS_MISSING")
    oracle_truth_fields = {
        "access_plan": access.model_dump(mode="json"),
        "safe_job_completion_pose": scene.safe_job_completion_pose.model_dump(
            mode="json"
        ),
        "approach_poses": [
            item.model_dump(mode="json") for item in scene.approach_poses
        ],
        "job_specification": scene.job_specification.model_dump(mode="json"),
        "pane_surfaces": [item.model_dump(mode="json") for item in scene.pane_surfaces],
        "pane_soiling": [item.model_dump(mode="json") for item in scene.pane_soiling],
        "expected_frontage_outcomes": frontage_outcomes,
        "protected_scene_object_ids": sorted(
            item.semantic_id for item in scene.objects if item.protected
        ),
    }
    return M8OracleTruthAudit(
        unit_id=unit_id,
        scene_digest=scene_manifest_digest(scene),
        oracle_truth_digest=canonical_digest(oracle_truth_fields),
        failures=tuple(sorted(set(failures))),
    )


def analyze_scene(
    unit_id: str,
    scene: ResidentialSceneSpec,
    performance_values: dict[str, float] | None = None,
) -> M8SceneAnalysis:
    """Derive pane coverage only from compiled geometry, relations, and the job specification."""
    audit = audit_oracle_truth(unit_id, scene)
    buckets = {
        f"stratum:{item}" for item in derive_synthesis_job_condition_quotas(scene)
    }
    buckets.add(f"profile:{scene.profile_id}")
    buckets.add(f"water:{scene.job_specification.water_supply_mode.value}")
    topology = scene.topology
    if topology is not None:
        buckets.update(
            {
                f"settlement:{topology.settlement_family.value}",
                f"house-form:{topology.house_form}",
                f"gate:{topology.gate_variant}",
                f"drive:{topology.drive_variant}",
                f"boundary:{topology.job_site_edge_variant}",
            }
        )
    buckets.add(f"terrain-case:{scene.terrain_profile.terrain_case}")
    buckets.add(f"frontage-transition:{scene.terrain_profile.frontage_transition}")
    buckets.update(
        f"object-kind:{item.scene_object_type.value}" for item in scene.objects
    )
    buckets.update(
        f"material:{item.material.value}"
        for item in scene.objects
        if item.material is not None
    )
    buckets.update(
        f"interaction-role:{item.interaction_role.value}" for item in scene.objects
    )
    if scene.pane_soiling:
        buckets.add("soiling:SOILED")
        buckets.update(
            f"soiling-class:{item.soiling_class.value}" for item in scene.pane_soiling
        )
        buckets.update(
            f"soiling-severity:{_severity_band(item.severity)}"
            for item in scene.pane_soiling
        )
        if any(
            item.soiling_class.value == "ADHERED_SPOT" for item in scene.pane_soiling
        ):
            buckets.add("soiling:LOCALIZED_ADHERED")
    else:
        buckets.add("soiling:CLEAN_CONTROL")
    pane_heights = tuple(
        item.geometry.world_frame_bounds.maximum.z_m
        for item in scene.objects
        if item.scene_object_type is SceneObjectType.PANE
    )
    route_clearances = tuple(
        item.minimum_clearance_m for item in scene.access_plan.routes
    )
    continuous_values = {
        "signed-frontage-grade-deg": scene.terrain_profile.frontage_grade_deg,
        "absolute-frontage-grade-deg": abs(scene.terrain_profile.frontage_grade_deg),
        "maximum-pane-height-m": max(pane_heights),
        "minimum-route-clearance-m": min(route_clearances),
        "eligible-pane-count": float(scene.job_specification.eligible_pane_count),
    }
    if topology is not None:
        continuous_values.update(
            {
                "lot-width-m": topology.lot_width_m,
                "lot-depth-m": topology.lot_depth_m,
                "front-setback-m": topology.front_setback_m,
            }
        )
    return M8SceneAnalysis(
        unit_id=unit_id,
        scene_digest=scene_manifest_digest(scene),
        oracle_truth_digest=audit.oracle_truth_digest,
        profile_id=scene.profile_id,
        bucket_ids=tuple(sorted(buckets)),
        continuous_values=continuous_values,
        performance_values=performance_values or {},
    )


def build_pane_coverage_report(
    specification: M8PaneCoverageSpecification,
    scenes: tuple[M8SceneAnalysis, ...],
) -> M8PaneCoverageReport:
    """Evaluate all preregistered minima without inferring requirements post-run."""
    bucket_counts = {
        minimum.bucket_id: sum(
            minimum.bucket_id in scene.bucket_ids for scene in scenes
        )
        for minimum in specification.categorical_minima
    }
    pair_counts = {
        _pair_key(pair.first_bucket_id, pair.second_bucket_id): sum(
            pair.first_bucket_id in scene.bucket_ids
            and pair.second_bucket_id in scene.bucket_ids
            for scene in scenes
        )
        for pair in specification.compatible_pair_minima
    }
    bin_counts: dict[str, int] = {}
    for axis in specification.continuous_axes:
        for interval in axis.bins:
            key = f"{axis.axis_id}:{interval.bin_id}"
            bin_counts[key] = sum(
                axis.axis_id in scene.continuous_values
                and interval.minimum_inclusive
                <= scene.continuous_values[axis.axis_id]
                < interval.maximum_exclusive
                for scene in scenes
            )
    failures = []
    if len(scenes) != 1_000:
        failures.append(f"scene-count:{len(scenes)}<1000")
    failures.extend(
        f"bucket:{item.bucket_id}:{bucket_counts[item.bucket_id]}<{item.minimum_count}"
        for item in specification.categorical_minima
        if bucket_counts[item.bucket_id] < item.minimum_count
    )
    declared_buckets = {item.bucket_id for item in specification.categorical_minima}
    observed_required_buckets = {
        bucket_id
        for scene in scenes
        for bucket_id in scene.bucket_ids
        if any(
            bucket_id.startswith(prefix)
            for prefix in specification.required_bucket_prefixes
        )
    }
    failures.extend(
        f"categorical-undeclared:{bucket_id}"
        for bucket_id in sorted(observed_required_buckets - declared_buckets)
    )
    declared_axes = {item.axis_id for item in specification.continuous_axes}
    observed_axes = {axis_id for scene in scenes for axis_id in scene.continuous_values}
    known_axes = declared_axes | set(specification.monitored_continuous_axis_ids)
    failures.extend(
        f"continuous-axis-undeclared:{axis_id}"
        for axis_id in sorted(observed_axes - known_axes)
    )
    failures.extend(
        f"pair:{_pair_key(item.first_bucket_id, item.second_bucket_id)}:"
        f"{pair_counts[_pair_key(item.first_bucket_id, item.second_bucket_id)]}"
        f"<{item.minimum_count}"
        for item in specification.compatible_pair_minima
        if pair_counts[_pair_key(item.first_bucket_id, item.second_bucket_id)]
        < item.minimum_count
    )
    for axis in specification.continuous_axes:
        for interval in axis.bins:
            key = f"{axis.axis_id}:{interval.bin_id}"
            if bin_counts[key] < interval.minimum_count:
                failures.append(
                    f"continuous-bin:{key}:{bin_counts[key]}<{interval.minimum_count}"
                )
    return M8PaneCoverageReport(
        specification_revision=specification.revision,
        specification_digest=specification.digest,
        scene_count=len(scenes),
        bucket_counts=bucket_counts,
        compatible_pair_counts=pair_counts,
        continuous_bin_counts=bin_counts,
        failures=tuple(sorted(failures)),
        scenes=scenes,
    )


def select_visual_review_sample(
    specification: M8PaneCoverageSpecification,
    report: M8PaneCoverageReport,
) -> M8ReviewSelection:
    """Select bucket representatives, fixed units, extrema, outliers, and fill."""
    scenes_by_id = {item.unit_id: item for item in report.scenes}
    reasons: dict[str, set[str]] = defaultdict(set)
    for minimum in specification.categorical_minima:
        members = sorted(
            item.unit_id
            for item in report.scenes
            if minimum.bucket_id in item.bucket_ids
        )
        for unit_id in members[: specification.minimum_reviews_per_bucket]:
            reasons[unit_id].add(f"coverage:{minimum.bucket_id}")
    for unit_id in specification.fixed_unit_ids:
        if unit_id not in scenes_by_id:
            raise ValueError(f"M8_REVIEW_FIXED_UNIT_MISSING:{unit_id}")
        reasons[unit_id].add("fixed-scene")
    profiles_present = {item.profile_id for item in report.scenes}
    if report.scene_count == 1_000 and (
        missing_profiles := set(specification.fixed_profile_ids) - profiles_present
    ):
        raise ValueError(
            "M8_REVIEW_FIXED_PROFILE_MISSING:" + ",".join(sorted(missing_profiles))
        )
    for profile_id in specification.fixed_profile_ids:
        members = tuple(
            scene for scene in report.scenes if scene.profile_id == profile_id
        )
        if members:
            reasons[members[0].unit_id].add(f"fixed-profile:{profile_id}")
    extrema: set[str] = set()
    value_names = sorted(
        {
            key
            for scene in report.scenes
            for key in (*scene.continuous_values, *scene.performance_values)
        }
    )
    for name in value_names:
        values = [
            (scene.continuous_values | scene.performance_values)[name]
            for scene in report.scenes
            if name in scene.continuous_values or name in scene.performance_values
        ]
        if not values:
            continue
        minimum = min(values)
        maximum = max(values)
        for scene in report.scenes:
            combined = scene.continuous_values | scene.performance_values
            if combined.get(name) in {minimum, maximum}:
                extrema.add(scene.unit_id)
                reasons[scene.unit_id].add(f"extremum:{name}")
    outliers: set[str] = set()
    for name in sorted(
        {key for scene in report.scenes for key in scene.performance_values}
    ):
        members = [scene for scene in report.scenes if name in scene.performance_values]
        values = [scene.performance_values[name] for scene in members]
        if len(values) < 4:
            continue
        lower, _, upper = quantiles(values, n=4, method="inclusive")
        fence = upper + 1.5 * (upper - lower)
        for scene in members:
            if scene.performance_values[name] > fence:
                outliers.add(scene.unit_id)
                reasons[scene.unit_id].add(f"performance-outlier:{name}")
    ranked = sorted(
        report.scenes,
        key=lambda item: sha256(
            f"{specification.revision}:{item.unit_id}".encode()
        ).hexdigest(),
    )
    for scene in ranked:
        if len(reasons) >= specification.minimum_review_count:
            break
        reasons[scene.unit_id].add("repeatable-fill")
    selected = tuple(item.unit_id for item in report.scenes if item.unit_id in reasons)
    return M8ReviewSelection(
        pane_coverage_report_digest=report.digest,
        selected_unit_ids=selected,
        reasons_by_unit_id={
            unit_id: tuple(sorted(reasons[unit_id])) for unit_id in selected
        },
        required_extrema_unit_ids=tuple(sorted(extrema)),
        required_outlier_unit_ids=tuple(sorted(outliers)),
    )


def attach_execution_metrics(
    analysis: M8SceneAnalysis,
    execution: M8CorpusExecutionReport,
) -> M8SceneAnalysis:
    """Bind measured execution values without changing compiled-scene facts."""
    result = next(
        (item for item in execution.results if item.unit_id == analysis.unit_id), None
    )
    if result is None or result.metrics is None:
        return analysis
    metrics = result.metrics
    return analysis.model_copy(
        update={
            "performance_values": {
                "build-s": metrics.build_s,
                "reset-s": metrics.reset_s,
                "step-s": metrics.step_s,
                "render-s": metrics.render_s,
                "peak-rss-kib": float(metrics.peak_rss_kib),
                "mapped-entity-count": float(metrics.mapped_entity_count),
                "triangle-count": float(metrics.triangle_count),
                "texture-bytes": float(metrics.texture_bytes),
            }
        }
    )


def close_visual_review(
    selection: M8ReviewSelection,
    execution: M8CorpusExecutionReport,
    submission: M8VisualReviewSubmission,
) -> M8VisualReviewClosure:
    """Close a human review only over every exact selected render manifest."""
    if submission.selection_digest != selection.digest:
        raise ValueError("M8_REVIEW_SUBMISSION_SELECTION_DIGEST_MISMATCH")
    selected_ids = tuple(sorted(selection.selected_unit_ids))
    decision_ids = tuple(item.unit_id for item in submission.decisions)
    if decision_ids != selected_ids:
        raise ValueError("M8_REVIEW_SUBMISSION_SELECTION_ACCOUNTING_MISMATCH")
    render_digests = {
        item.unit_id: item.render.manifest_digest
        for item in execution.results
        if item.render is not None
    }
    if any(
        render_digests.get(item.unit_id) != item.render_manifest_digest
        for item in submission.decisions
    ):
        raise ValueError("M8_REVIEW_SUBMISSION_RENDER_DIGEST_MISMATCH")
    return M8VisualReviewClosure(
        review_revision=submission.review_revision,
        selection_digest=selection.digest,
        reviewer_id=submission.reviewer_id,
        reviewed_unit_ids=selected_ids,
        failed_unit_ids=tuple(
            item.unit_id
            for item in submission.decisions
            if item.verdict is M8ReviewVerdict.FAIL
        ),
        render_manifest_digests={
            item.unit_id: item.render_manifest_digest for item in submission.decisions
        },
    )


def audit_seed_catalog(
    catalog: SeedCatalog,
    mandatory_job_condition_quotas: tuple[str, ...],
    *,
    scene_artifacts_root: Path | None = None,
) -> M8SeedAudit:
    """Apply ENV-011 size, sealing, truth, and per-job-condition-quota reservation gates."""
    by_split = {reservation.split: reservation for reservation in catalog.reservations}
    failures: list[str] = []
    for split in (
        SeedSplit.DEVELOPMENT,
        SeedSplit.VALIDATION,
        SeedSplit.FUTURE_POLICY_QUALIFICATION,
        SeedSplit.CHALLENGE,
    ):
        if split not in by_split:
            failures.append(f"population:{split.value}:reservation-missing")
    eligible_counts: dict[str, int] = {}
    mandatory_counts: dict[str, int] = {}
    soiling_counts: dict[str, int] = {}
    for split, reservation in sorted(by_split.items(), key=lambda item: item[0].value):
        if not reservation.outcomes_sealed:
            failures.append(f"population:{split.value}:outcomes-unsealed")
        if not reservation.selected_without_prediction_or_policy_outcomes:
            failures.append(f"population:{split.value}:outcome-selected")
        if any(entry.job_specification_digest is None for entry in reservation.entries):
            failures.append(f"population:{split.value}:task-truth-digest-missing")
        if scene_artifacts_root is not None:
            for entry in reservation.entries:
                if (
                    entry.manifest_relative_path is None
                    or entry.scene_manifest_digest is None
                ):
                    failures.append(
                        f"population:{split.value}:{entry.entry_id}:artifact-reference-missing"
                    )
                    continue
                path = scene_artifacts_root / entry.manifest_relative_path
                if not path.is_file():
                    failures.append(
                        f"population:{split.value}:{entry.entry_id}:artifact-missing"
                    )
                    continue
                if (
                    sha256(path.read_bytes()).hexdigest()
                    != entry.artifact_reference_digest
                ):
                    failures.append(
                        f"population:{split.value}:{entry.entry_id}:artifact-digest-stale"
                    )
                    continue
                try:
                    scene = ResidentialSceneSpec.model_validate_json(
                        path.read_text(encoding="utf-8")
                    )
                except ValueError:
                    failures.append(
                        f"population:{split.value}:{entry.entry_id}:artifact-invalid"
                    )
                    continue
                if scene_manifest_digest(scene) != entry.scene_manifest_digest:
                    failures.append(
                        f"population:{split.value}:{entry.entry_id}:scene-digest-stale"
                    )
        eligible = tuple(
            entry
            for entry in reservation.entries
            if entry.job_completion_eligible is True
        )
        eligible_counts[split.value] = len(eligible)
        if split in {
            SeedSplit.VALIDATION,
            SeedSplit.FUTURE_POLICY_QUALIFICATION,
        }:
            if len(eligible) < 100:
                failures.append(
                    f"population:{split.value}:eligible:{len(eligible)}<100"
                )
            for job_condition_quota in mandatory_job_condition_quotas:
                count = sum(
                    job_condition_quota in entry.mandatory_job_condition_quotas
                    for entry in eligible
                )
                key = f"{split.value}:{job_condition_quota}"
                mandatory_counts[key] = count
                if count < 20:
                    failures.append(f"population:{key}:{count}<20")
        abnormal = sum(
            bool(entry.abnormal_soiling_job_condition_quotas)
            for entry in reservation.entries
        )
        clean = sum(
            "soiling:CLEAN_CONTROL" in entry.mandatory_job_condition_quotas
            for entry in reservation.entries
        )
        soiling_counts[f"{split.value}:abnormal"] = abnormal
        soiling_counts[f"{split.value}:clean-control"] = clean
        if split in {
            SeedSplit.VALIDATION,
            SeedSplit.FUTURE_POLICY_QUALIFICATION,
            SeedSplit.CHALLENGE,
        }:
            if abnormal == 0:
                failures.append(f"population:{split.value}:abnormal-soiling-missing")
            if clean == 0:
                failures.append(f"population:{split.value}:clean-control-missing")
    return M8SeedAudit(
        catalog_digest=catalog.digest,
        eligible_counts=eligible_counts,
        mandatory_job_condition_quota_counts=mandatory_counts,
        abnormal_soiling_job_condition_quota_counts=soiling_counts,
        failures=tuple(sorted(set(failures))),
    )


def _severity_band(value: float) -> str:
    if value <= 0.33:
        return "LIGHT"
    if value <= 0.66:
        return "MODERATE"
    return "HEAVY"


def _pair_key(first: str, second: str) -> str:
    return f"{first}+{second}"
