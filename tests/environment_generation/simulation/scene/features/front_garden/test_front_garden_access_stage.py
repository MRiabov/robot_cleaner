"""O5 front-garden/access stage selection coverage."""

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.front_garden_access import (
    O5_NATIVE_TERRAIN_REGION_IDS,
    export_o5_front_garden_access_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_o5_stage_keeps_front_access_in_its_actual_house_and_street_context(
    tmp_path: Path,
) -> None:
    """A gate or boundary never becomes an isolated box-review stage."""
    specification = ResidentialSceneGenerator().generate(
        3012, "dublin-raised-basement-terrace"
    )

    sidecar = export_o5_front_garden_access_openusd_stage(specification, tmp_path)

    validate_fixture_openusd_stage(tmp_path / "o5-front-garden-access.usda", sidecar)
    identifiers = {entry.semantic_id for entry in sidecar.entries}
    assert {
        "job_site.road",
        "house.main",
        "house.door.front.threshold",
        "terrain.entrance-path",
        "terrain.front-gate-path",
        "access.front-gate",
        "access.side-gate",
        "job_site_edge.front-wall",
        "job_site_edge.west.front-wall",
        "job_site_edge.east.wall",
        "garden.bed",
        "garden.retaining-edge",
    } <= identifiers
    assert (
        not {
            "access.side-passage.protrusion",
            "access.side-passage.split-level-step",
            "rear.shed",
            "tree.front.trunk",
            "vehicle.property-owner",
            "clutter.1",
        }
        & identifiers
    )
    assert {
        "job_site.road",
        "access.side-passage",
        "garden.bed",
        "garden.lawn.front",
        "terrain.entrance-path",
        "terrain.front-gate-path",
    } <= O5_NATIVE_TERRAIN_REGION_IDS.intersection(identifiers)


def test_no_drive_variant_removes_driveway_and_restores_public_surfaces(
    tmp_path: Path,
) -> None:
    """No-drive is physical absence, never a narrow hardstanding with a new tag."""
    specification = ResidentialSceneGenerator().generate(
        4, "dublin-mixed-lawn-drive-row"
    )

    assert specification.topology is not None
    assert specification.topology.drive_variant == "NONE"
    identifiers = {item.semantic_id for item in specification.objects}
    assert "terrain.driveway" not in identifiers
    assert "job_site.driveway.crossing" not in identifiers
    for prefix in ("job_site.kerb", "job_site.footpath", "job-job_site.verge"):
        members = [
            item
            for item in specification.objects
            if item.semantic_id.startswith(prefix)
        ]
        assert members
        assert all(item.geometry.size_x_m > 0.0 for item in members)

    sidecar = export_o5_front_garden_access_openusd_stage(specification, tmp_path)
    assert "terrain.driveway" not in {entry.semantic_id for entry in sidecar.entries}
