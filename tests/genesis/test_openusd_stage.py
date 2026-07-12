"""Genesis loading evidence for generated OpenUSD fixture stages."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.genesis.openusd import (
    materialize_usd_boxes,
    materialize_usd_fixture,
)
from robot_cleaner.simulation.openusd.stage import export_fixture_stage


def test_genesis_materializes_generated_openusd_fixture(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)

    with pytest.raises(
        ValueError, match="USD_MIXED_ROLE_STAGE_REQUIRES_ROLE_AWARE_LOADER"
    ):
        materialize_usd_fixture(tmp_path / "p1-fixture.usda", sidecar)


def test_role_aware_loader_materializes_usd_meshes_from_sidecar_prim_paths(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)

    mapping = materialize_usd_boxes(tmp_path / "p1-fixture.usda", sidecar)

    assert mapping == {
        entry.semantic_id: entry.geometry_prim_path for entry in sidecar.entries
    }
