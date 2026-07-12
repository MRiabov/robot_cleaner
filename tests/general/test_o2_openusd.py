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
