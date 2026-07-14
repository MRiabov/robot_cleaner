"""O5 front-garden/access stage selection coverage."""

from pathlib import Path

from robot_cleaner.policy.procedural_environment import ResidentialSceneGenerator
from robot_cleaner.simulation.openusd.o5 import export_o5_front_garden_access_stage
from robot_cleaner.simulation.openusd.stage import validate_fixture_stage


def test_o5_stage_keeps_front_access_in_its_actual_house_and_street_context(
    tmp_path: Path,
) -> None:
    """A gate or boundary never becomes an isolated box-review stage."""
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o5_front_garden_access_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o5-front-garden-access.usda", sidecar)
    identifiers = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "site.road",
        "house.main",
        "house.door.front.threshold",
        "terrain.driveway",
        "terrain.entrance-path",
        "access.side-gate",
        "boundary.front-wall",
        "boundary.west.front-wall",
        "boundary.east.wall",
        "garden.bed",
        "garden.retaining-edge",
    } <= identifiers
    assert (
        not {
            "rear.shed",
            "tree.front.trunk",
            "vehicle.customer",
            "clutter.1",
        }
        & identifiers
    )
