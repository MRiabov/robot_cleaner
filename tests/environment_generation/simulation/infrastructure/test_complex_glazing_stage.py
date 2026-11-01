"""O4 OpenUSD export coverage for complex glazing."""

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.complex_glazing import (
    export_o4_complex_glazing_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_o4_stage_contains_selected_complex_glazing_branch(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(101, "dublin-reference-13")
    sidecar = export_o4_complex_glazing_openusd_stage(
        specification, tmp_path / "projected"
    )

    validate_fixture_openusd_stage(
        tmp_path / "projected" / "o4-complex-glazing.usda", sidecar
    )
    ids = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.window.gable.front.pane.triangle",
        "house.bow-bay.pane.front",
        "house.corner-oriel.corner.pane",
        "house.dormer.pane",
        "house.clerestory.pane",
    } <= ids
    conservatory = ResidentialSceneGenerator().generate(
        101, "tralee-multi-glazed-bungalow"
    )
    conservatory_sidecar = export_o4_complex_glazing_openusd_stage(
        conservatory, tmp_path / "conservatory"
    )
    conservatory_ids = {entry.semantic_id for entry in conservatory_sidecar.entries}
    assert {
        "house.conservatory.rear.pane.1",
        "house.conservatory.roof.pane.1",
    } <= conservatory_ids


def test_o4_stage_exports_open_leaves_moving_frames_and_hardware(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(801, "dublin-operable-windows")
    sidecar = export_o4_complex_glazing_openusd_stage(
        specification, tmp_path / "operable"
    )
    ids = {entry.semantic_id for entry in sidecar.entries}

    for run_state in specification.operable_window_states:
        assert run_state.pane_id in ids
        assert set(run_state.hardware_ids) <= ids
        assert {
            f"{run_state.pane_id}.sash-frame.west",
            f"{run_state.pane_id}.sash-frame.east",
            f"{run_state.pane_id}.sash-frame.bottom",
            f"{run_state.pane_id}.sash-frame.top",
        } <= ids
