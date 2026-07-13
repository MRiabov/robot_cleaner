"""O4 OpenUSD export coverage for complex glazing."""

from pathlib import Path

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.openusd.o4 import export_o4_complex_glazing_stage
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o4_stage_contains_complex_bay_and_conservatory_glazing(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        101, "tralee-multi-glazed-bungalow"
    )
    sidecar = export_o4_complex_glazing_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o4-complex-glazing.usda", sidecar)
    ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.conservatory.rear.pane.1",
        "house.conservatory.rear.mullion.1",
        "house.window.gable.front.pane.triangle",
        "house.bow-bay.pane.front",
        "house.corner-oriel.corner.pane",
        "house.dormer.pane",
        "house.clerestory.pane",
        "house.conservatory.roof.pane.1",
    } <= ids
