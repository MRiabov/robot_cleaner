"""ENV-012 neutral synthesis population and structural identity tests."""

from collections import Counter
from os import environ
from pathlib import Path
from subprocess import run
from sys import executable

import pytest

from robot_cleaner.evaluation.data.data_adequacy import DataSourceMaturity
from robot_cleaner.evaluation.data.population import PopulationSplit
from robot_cleaner.evaluation.data.synthesis_corpus import (
    ENV_012_STRATUM_MINIMA,
    HORIZONTAL_QUANTIZATION_M,
    SynthesisPlan,
    SynthesisPlanEntry,
    SynthesisSceneStatus,
    scene_manifest_digest,
    structural_diversity_signature,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential.generation.site import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.environment.residential.generation.site.terrain import (
    sample_frontage_offset_m,
)
from robot_cleaner.simulation.environment.residential.synthesis import (
    derive_synthesis_strata,
    generate_synthesis_corpus,
)
from robot_cleaner.simulation.evaluation.data_supply import (
    synthesis_corpus_source_manifest,
    synthesis_spatial_truth_source_manifest,
    synthesis_terrain_truth_source_manifest,
)


def _plan(count: int = 2) -> SynthesisPlan:
    profiles = (
        "tralee-multi-glazed-bungalow",
        "dublin-raised-basement-terrace",
    )
    return SynthesisPlan(
        schema_version=1,
        plan_revision="test-synthesis-plan-v1",
        split=PopulationSplit.SYNTHESIS,
        entries=tuple(
            SynthesisPlanEntry(
                ordinal=index,
                seed=100 + index,
                profile_id=profiles[index % len(profiles)],
            )
            for index in range(count)
        ),
    )


def test_neutral_corpus_writes_every_pinned_scene_and_exact_source_units(
    tmp_path: Path,
) -> None:
    report = generate_synthesis_corpus(_plan(), tmp_path, count=2)

    assert report.neutral_stage_complete
    assert report.consumed_count == report.generated_count == 2
    assert report.unique_manifest_count == 2
    assert report.unique_structural_signature_count == 2
    assert tuple(result.ordinal for result in report.results) == (0, 1)
    assert all(
        (tmp_path / str(result.manifest_relative_path)).is_file()
        for result in report.results
    )
    source = synthesis_corpus_source_manifest(report)
    assert source.maturity is DataSourceMaturity.IMPLEMENTED_UNACCEPTED
    assert source.unit_ids == frozenset(result.unit_id for result in report.results)
    assert source.evidence_digest == report.digest
    spatial = synthesis_spatial_truth_source_manifest(report)
    terrain = synthesis_terrain_truth_source_manifest(report)
    assert spatial.source_id == "m8.spatial-truth-generator"
    assert terrain.source_id == "m8.terrain-truth-generator"
    assert spatial.unit_ids == terrain.unit_ids == source.unit_ids
    assert spatial.evidence_digest == terrain.evidence_digest == report.digest


def test_generation_failure_is_retained_without_retry_or_replacement(
    tmp_path: Path,
) -> None:
    calls: list[tuple[int, str]] = []
    generator = ResidentialSceneGenerator()

    def generate(seed: int, profile_id: str) -> ResidentialSceneSpec:
        calls.append((seed, profile_id))
        if seed == 101:
            raise RuntimeError("deliberate generation failure")
        return generator.generate(seed, profile_id)

    report = generate_synthesis_corpus(
        _plan(3), tmp_path, count=3, generate_scene=generate
    )

    assert calls == [(entry.seed, entry.profile_id) for entry in _plan(3).entries]
    assert tuple(result.status for result in report.results) == (
        SynthesisSceneStatus.GENERATED,
        SynthesisSceneStatus.FAILED,
        SynthesisSceneStatus.GENERATED,
    )
    assert report.results[1].failure_reason == (
        "RuntimeError:deliberate generation failure"
    )
    assert not report.neutral_stage_complete


def test_structural_signature_excludes_identity_order_and_subthreshold_change() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    first = scene.objects[0]
    geometry = first.geometry
    quantized_x = (
        round(geometry.center_x_m / HORIZONTAL_QUANTIZATION_M)
        * HORIZONTAL_QUANTIZATION_M
    )
    changed_geometry = geometry.model_copy(update={"center_x_m": quantized_x})
    changed_objects = (
        first.model_copy(update={"geometry": changed_geometry}),
    ) + tuple(reversed(scene.objects[1:]))
    changed = scene.model_copy(
        update={
            "seed": scene.seed + 1,
            "profile_id": "identity-only-change",
            "objects": changed_objects,
        }
    )

    assert scene_manifest_digest(scene) != scene_manifest_digest(changed)
    assert structural_diversity_signature(scene) == structural_diversity_signature(
        changed
    )


def test_structural_signature_rejects_unresolved_approach_assembly() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    invalid_pose = scene.approach_poses[0].model_copy(
        update={"window_id": "house.window.missing"}
    )
    invalid = scene.model_copy(
        update={"approach_poses": (invalid_pose, *scene.approach_poses[1:])}
    )

    with pytest.raises(
        ValueError,
        match="STRUCTURAL_SIGNATURE_APPROACH_WINDOW_UNRESOLVED:house.window.missing",
    ):
        structural_diversity_signature(invalid)


def test_scene_manifest_round_trip_preserves_exact_geometry_types_and_digest() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    restored = ResidentialSceneSpec.model_validate_json(scene.model_dump_json(indent=2))

    assert tuple(type(item.geometry) for item in restored.objects) == tuple(
        type(item.geometry) for item in scene.objects
    )
    assert scene_manifest_digest(restored) == scene_manifest_digest(scene)


def test_plan_rejects_duplicate_seed_or_noncontiguous_ordinal() -> None:
    base = _plan()
    for entries, reason in (
        (
            (
                base.entries[0],
                base.entries[1].model_copy(update={"seed": base.entries[0].seed}),
            ),
            "SYNTHESIS_PLAN_SEED_DUPLICATE",
        ),
        (
            (base.entries[0], base.entries[1].model_copy(update={"ordinal": 2})),
            "SYNTHESIS_PLAN_ORDINAL_INVALID",
        ),
    ):
        with pytest.raises(ValueError, match=reason):
            SynthesisPlan(
                schema_version=1,
                plan_revision="invalid-plan",
                split=PopulationSplit.SYNTHESIS,
                entries=entries,
            )


def test_checked_in_plan_preregisters_exactly_one_thousand_unique_seeds() -> None:
    plan = SynthesisPlan.model_validate_json(
        Path("config/procedural-environments/m8-synthesis-plan-v2.json").read_text(
            encoding="utf-8"
        )
    )

    assert len(plan.entries) == 1_000
    assert len({entry.seed for entry in plan.entries}) == 1_000
    assert tuple(entry.ordinal for entry in plan.entries) == tuple(range(1_000))
    profile_counts = Counter(entry.profile_id for entry in plan.entries)
    assert profile_counts["dublin-raised-basement-terrace"] >= 200
    assert profile_counts["tralee-wide-gated-semi"] >= 200
    assert profile_counts["tralee-multi-glazed-bungalow"] >= 200
    assert profile_counts["tralee-mature-tree-gravel"] >= 200
    assert ENV_012_STRATUM_MINIMA["solvable-dynamic-site-change"] == 100
    conditioned = tuple(
        entry.frontage_grade_deg
        for entry in plan.entries
        if entry.frontage_grade_deg is not None
    )
    assert len(conditioned) == 600
    assert sum(grade >= 27.0 for grade in conditioned) >= 20
    assert sum(1.0 <= grade <= 5.0 for grade in conditioned) >= 100
    assert sum(5.0 < grade <= 15.0 for grade in conditioned) >= 100
    assert sum(15.0 < grade <= 30.0 for grade in conditioned) >= 100


def test_ordinary_frontage_offsets_use_the_recorded_prd_distribution() -> None:
    offsets = tuple(sample_frontage_offset_m(seed) for seed in range(2_048))

    assert all(-1.5 <= offset_m <= 1.5 for offset_m in offsets)
    assert any(offset_m < 0.0 for offset_m in offsets)
    assert any(offset_m > 0.0 for offset_m in offsets)
    assert sum(abs(offset_m) <= 0.5 for offset_m in offsets) > sum(
        abs(offset_m) >= 1.0 for offset_m in offsets
    )
    assert offsets == tuple(sample_frontage_offset_m(seed) for seed in range(2_048))


def test_negative_grade_does_not_satisfy_positive_coverage() -> None:
    scene = ResidentialSceneGenerator().generate(
        202,
        "dublin-raised-basement-terrace",
        frontage_grade_deg=-12.0,
    )

    strata = derive_synthesis_strata(scene)

    assert not any(item.startswith("positive-grade-") for item in strata)
    assert "raised-or-terraced-frontage" in strata


def test_generated_task_truth_supplies_both_water_modes_and_replayable_change() -> None:
    generator = ResidentialSceneGenerator()
    dynamic = generator.generate(100_004, "dublin-raised-basement-terrace")
    alternate_water = generator.generate(100_005, "dublin-raised-basement-terrace")

    assert dynamic.task_truth.water_supply_mode != (
        alternate_water.task_truth.water_supply_mode
    )
    assert dynamic.task_truth.dynamic_site_changes
    event = dynamic.task_truth.dynamic_site_changes[0]
    affected = next(
        item
        for item in dynamic.objects
        if item.semantic_id == event.affected_object_ids[0]
    )
    invalidated_route = next(
        route
        for route in dynamic.access_plan.routes
        if route.route_id == event.invalidated_route_ids[0]
    )
    assert affected.interaction_role.value == "DYNAMIC_RIGID"
    assert invalidated_route.executable
    assert event.mutation_kind.value == "TRANSLATE"
    assert event.expected_response.value == "REPLAN"
    assert dynamic.task_truth.required_pane_count == len(
        dynamic.task_truth.target_pane_ids
    )


def test_source_catalog_is_byte_stable_across_python_hash_seeds(tmp_path: Path) -> None:
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(_plan().model_dump_json(), encoding="utf-8")
    outputs = (tmp_path / "first", tmp_path / "second")
    for hash_seed, output in zip(("1", "2"), outputs, strict=True):
        result = run(
            (
                executable,
                "scripts/environment/generate_neutral_corpus.py",
                "--plan",
                str(plan_path),
                "--count",
                "2",
                "--output-dir",
                str(output),
            ),
            check=False,
            capture_output=True,
            env={**environ, "PYTHONHASHSEED": hash_seed},
            text=True,
        )
        assert result.returncode == 0, result.stderr

    assert (outputs[0] / "neutral-corpus-report.json").read_bytes() == (
        outputs[1] / "neutral-corpus-report.json"
    ).read_bytes()
    assert (outputs[0] / "data-source-catalog.json").read_bytes() == (
        outputs[1] / "data-source-catalog.json"
    ).read_bytes()
