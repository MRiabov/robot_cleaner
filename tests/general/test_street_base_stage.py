"""O1 street/base OpenUSD export evidence."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

from pxr import Usd

from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage
from robot_cleaner.simulation.openusd.street_base import export_o1_street_base_stage


def test_o1_street_base_uses_common_usd_roots_and_keeps_terrain_native(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)
    stage_path = tmp_path / "o1-street-base.usda"

    validate_fixture_stage(stage_path, sidecar)
    assert "terrain.site.heightfield" not in {
        entry.semantic_id for entry in sidecar.entries
    }
    assert {
        "site.road",
        "site.kerb",
        "site.footpath",
        "terrain.driveway",
        "site.drain.frontage",
        "house.foundation.plinth",
    } <= {entry.semantic_id for entry in sidecar.entries}
    stage = Usd.Stage.Open(str(stage_path))
    assert stage
    assert all(
        stage.GetPrimAtPath(entry.geometry_prim_path).IsValid()
        for entry in sidecar.entries
    )
