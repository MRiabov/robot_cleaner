"""O2 structural-house OpenUSD export coverage."""

from pathlib import Path

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.openusd.o2 import export_o2_house_structural_stage
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o2_structural_stage_contains_actual_grounded_house_shell(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o2_house_structural_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o2-house-structural.usda", sidecar)
    semantic_ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.main",
        "house.roof.west",
        "house.roof.east",
        "house.gable.front",
        "house.gutter.front",
        "house.downpipe.front.west",
        "house.chimney.main",
        "house.foundation.plinth",
        "site.road",
    } <= semantic_ids


def test_o2_fixed_settlement_forms_change_compiled_structural_geometry(
    tmp_path: Path,
) -> None:
    profiles = (
        "dublin-raised-basement-terrace",
        "dublin-mixed-lawn-drive-row",
        "tralee-multi-glazed-bungalow",
        "tralee-mature-tree-gravel",
    )
    stages = []
    for index, profile_id in enumerate(profiles):
        stage = export_o2_house_structural_stage(
            ResidentialSceneGenerator().generate(202 + index, profile_id),
            tmp_path / profile_id,
        )
        stages.append(
            {entry.semantic_id: entry.geometry_digest for entry in stage.entries}
        )

    assert len({tuple(sorted(stage.items())) for stage in stages}) == len(profiles)
    assert all("house.roof.west" in stage for stage in stages)
