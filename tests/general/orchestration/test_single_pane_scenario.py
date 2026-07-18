"""Executable fixed-seed evidence for the initial M5 scenario artifact."""

import xml.etree.ElementTree as element_tree
from pathlib import Path

from typer.testing import CliRunner

from robot_cleaner.contracts.control.events import EventName
from robot_cleaner.orchestration.cli.main import app
from robot_cleaner.orchestration.scenarios.single_pane import (
    run_single_pane_scenario,
    stability_parameter_path,
)


def test_single_pane_scenario_is_replayable_and_records_completion_evidence() -> None:
    """A fixed input produces the same ordered event stream and coverage result."""
    first = run_single_pane_scenario(seed=17)
    second = run_single_pane_scenario(seed=17)

    assert first.manifest == second.manifest
    assert first.result == second.result
    assert first.result.coverage_ratio == 1.0
    assert first.manifest.safety_parameter_revision == "p0-feasibility-v2"
    assert first.manifest.edge_or_rinse_pass_enabled is True
    assert first.result.edge_or_rinse_completed is True
    assert first.events == second.events
    assert first.events[-1].event_name is EventName.CLEANING_RESULT


def test_single_pane_demo_writes_a_jsonl_event_artifact(tmp_path: Path) -> None:
    """The command exposes M5 evidence without depending on a Genesis import."""
    events_path = tmp_path / "single-pane-events.jsonl"

    result = CliRunner().invoke(
        app,
        [
            "--logs-dir",
            str(tmp_path),
            "single-pane-demo",
            "--seed",
            "17",
            "--events-path",
            str(events_path),
        ],
    )

    assert result.exit_code == 0
    assert "coverage" in result.stdout
    assert '"event_name":"cleaning.result"' in events_path.read_text(encoding="utf-8")
    assert (tmp_path / "single-pane-events.manifest.json").is_file()
    assert '"safety_parameter_revision": "p0-feasibility-v2"' in (
        tmp_path / "single-pane-events.manifest.json"
    ).read_text(encoding="utf-8")


def test_genesis_single_pane_asset_preserves_the_oracle_rectangle_dimensions() -> None:
    """The checked-in Genesis asset matches the simulator-neutral target geometry."""
    asset_path = (
        Path(__file__).parents[3]
        / "src/robot_cleaner/simulation/genesis/assets/single_pane.urdf"
    )

    root = element_tree.parse(asset_path).getroot()
    box = root.find("./link/collision/geometry/box")

    assert box is not None
    assert box.attrib["size"] == "0.02 1.2 1.0"
    assert stability_parameter_path().is_file()
