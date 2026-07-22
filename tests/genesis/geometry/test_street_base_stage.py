"""Genesis materialization proof for the O1 compiled street/base stage."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)
from robot_cleaner.simulation.genesis.geometry.openusd import materialize_usd_boxes
from robot_cleaner.simulation.openusd.street_base import export_o1_street_base_stage

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("o1-openusd")
def test_o1_compiled_street_base_materializes_with_native_terrain(
    tmp_path: Path,
) -> None:
    specification = materialize_o1_runtime_specification(
        202, "dublin-raised-basement-terrace"
    )
    sidecar = export_o1_street_base_stage(specification, tmp_path)

    mapping = materialize_usd_boxes(tmp_path / "o1-street-base.usda", sidecar)

    assert mapping["site.road"].endswith("/geometry")
    assert mapping["site.drain.frontage"].endswith("/geometry")
    assert "terrain.site.heightfield" not in mapping
