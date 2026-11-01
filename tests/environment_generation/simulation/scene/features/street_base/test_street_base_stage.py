"""O1 street/base OpenUSD export evidence."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

import pytest
from pxr import Usd

from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    export_o1_street_base_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)


def test_o1_street_base_uses_common_usd_roots_and_keeps_terrain_native(
    tmp_path: Path,
) -> None:
    specification = ResidentialSceneGenerator().generate(202, "tralee-wide-gated-semi")
    sidecar = export_o1_street_base_openusd_stage(specification, tmp_path)
    openusd_stage_path = tmp_path / "o1-street-base.usda"

    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    assert "terrain.job-job_site.heightfield" not in {
        entry.semantic_id for entry in sidecar.entries
    }
    assert {
        "job_site.road",
        "job_site.kerb",
        "job_site.footpath",
        "terrain.driveway",
        "job-job_site.drain.frontage",
        "house.foundation.plinth",
    } <= {entry.semantic_id for entry in sidecar.entries}
    openusd_stage = Usd.Stage.Open(str(openusd_stage_path))
    assert openusd_stage
    assert all(
        openusd_stage.GetPrimAtPath(entry.geometry_prim_path).IsValid()
        for entry in sidecar.entries
    )


def test_o1_street_base_exports_a_no_drive_access_variant(tmp_path: Path) -> None:
    specification = ResidentialSceneGenerator().generate(
        1, "dublin-raised-basement-terrace"
    )

    sidecar = export_o1_street_base_openusd_stage(specification, tmp_path)
    exported_ids = {entry.semantic_id for entry in sidecar.entries}

    assert "job_site.road" in exported_ids
    assert "terrain.entrance-path" in exported_ids
    assert "terrain.driveway" not in exported_ids
    assert "job_site.driveway.crossing" not in exported_ids


@pytest.mark.parametrize("missing_id", ("job_site.road", "terrain.entrance-path"))
def test_o1_street_base_rejects_a_missing_required_access_member(
    tmp_path: Path, missing_id: str
) -> None:
    specification = ResidentialSceneGenerator().generate(
        202, "dublin-raised-basement-terrace"
    )
    invalid = specification.model_copy(
        update={
            "objects": tuple(
                item for item in specification.objects if item.semantic_id != missing_id
            )
        }
    )

    with pytest.raises(ValueError, match="O1_STREET_BASE_MISSING_REQUIRED_GEOMETRY"):
        export_o1_street_base_openusd_stage(invalid, tmp_path)
