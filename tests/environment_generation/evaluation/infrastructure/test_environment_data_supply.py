"""M8 generator registration at the M9 data-supply boundary."""

from robot_cleaner.evaluation.features.policy_qualification.manifest_reservation import (
    PopulationSplit,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceMaturity,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_supply import (
    audit_downstream_data_supply,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.corpus.data_supply_manifests import (
    residential_scene_source_manifest,
)


def test_residential_generator_registers_measured_unaccepted_supply() -> None:
    generator = ResidentialSceneGenerator()
    scenes = (
        generator.generate(101, "tralee-multi-glazed-bungalow"),
        generator.generate(202, "dublin-raised-basement-terrace"),
    )

    source = residential_scene_source_manifest(scenes, split=PopulationSplit.SYNTHESIS)

    assert source.maturity is DataSourceMaturity.IMPLEMENTED_UNACCEPTED
    assert source.generator_revision == scenes[0].generator_revision
    assert len(source.unit_ids) == 2
    assert set(source.stratum_unit_ids) == set(scenes[0].coverage_tags) | set(
        scenes[1].coverage_tags
    )


def test_unaccepted_residential_supply_cannot_close_a_downstream_gate() -> None:
    scene = ResidentialSceneGenerator().generate(101, "tralee-multi-glazed-bungalow")
    source = residential_scene_source_manifest(
        (scene,), split=PopulationSplit.SYNTHESIS
    )

    report = audit_downstream_data_supply(
        "dqa-9-current-residential-v1", (source,), fixture_only=False
    )
    dqa_16 = next(
        entry
        for entry in report.requirement_coverage
        if entry.consumer_gate.value == "DQA-16"
    )

    assert source.source_id in dqa_16.mapped_source_ids
    assert source.source_id not in dqa_16.eligible_source_ids
    assert not report.passes
