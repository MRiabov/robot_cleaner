"""O6 backyard stage integration coverage."""

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.backyard_access import (
    O6_TERRAIN_BOUND_SURFACE_IDS,
    export_o6_backyard_access_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_o6_stage_keeps_backyard_objects_in_access_and_house_context(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o6_backyard_access_stage(specification, tmp_path)

    validate_fixture_stage(tmp_path / "o6-backyard-access.usda", sidecar)
    identifiers = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "house.main",
        "rear.extension",
        "access.side-gate",
        "boundary.west.rear-wall",
        "garden.deck",
        "garden.rear-ground",
        "garden.water-exclusion",
        "rear.shed",
        "rear.greenhouse",
        "rear.utility",
    } <= identifiers
    assert not {"tree.front.trunk", "vehicle.customer", "clutter.1"} & identifiers
    assert "garden.rear-ground" in O6_TERRAIN_BOUND_SURFACE_IDS
