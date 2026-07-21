"""Genesis loading evidence for generated OpenUSD fixture stages."""

from pathlib import Path

import numpy as np
import pytest

from robot_cleaner.simulation.genesis.geometry import parity as geometry_pipeline_parity
from robot_cleaner.simulation.genesis.geometry.openusd import (
    build_usd_fixture_scene,
    materialize_usd_boxes,
    materialize_usd_fixture,
)
from robot_cleaner.simulation.genesis.geometry.parity import (
    P2_AABB_TOLERANCE_M,
    P2_FIXTURE_BUDGET,
    verify_p2_fixture_parity,
)
from robot_cleaner.simulation.openusd.stage import export_fixture_stage

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


def test_genesis_materializes_generated_openusd_fixture(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)

    with pytest.raises(
        ValueError, match="USD_MIXED_ROLE_STAGE_REQUIRES_ROLE_AWARE_LOADER"
    ):
        materialize_usd_fixture(tmp_path / "p1-fixture.usda", sidecar)


def test_role_aware_loader_rejects_unknown_selected_semantic_ids(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)

    with pytest.raises(
        ValueError,
        match="GENESIS_SELECTED_SEMANTIC_IDS_UNKNOWN:fixture.unknown",
    ):
        build_usd_fixture_scene(
            tmp_path / "p1-fixture.usda",
            sidecar,
            selected_semantic_ids=frozenset({"fixture.unknown"}),
        )


def test_role_aware_loader_rejects_unknown_surface_opacity_texture_ids(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)

    with pytest.raises(
        ValueError,
        match="GENESIS_SURFACE_OPACITY_TEXTURE_IDS_UNKNOWN:fixture.unknown",
    ):
        build_usd_fixture_scene(
            tmp_path / "p1-fixture.usda",
            sidecar,
            surface_opacity_textures={
                "fixture.unknown": (np.zeros((4, 4), dtype=np.uint8), 0.5)
            },
        )


@pytest.mark.genesis_case("openusd-role-aware")
def test_role_aware_loader_materializes_usd_meshes_from_sidecar_prim_paths(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)

    mapping = materialize_usd_boxes(tmp_path / "p1-fixture.usda", sidecar)

    assert mapping == {
        entry.semantic_id: entry.geometry_prim_path for entry in sidecar.entries
    }


@pytest.mark.genesis_qualification(
    reason="cold/warm P2 explicitly benchmarks independent scene construction"
)
def test_p2_fixture_parity_observes_native_usd_and_genesis_contracts(
    tmp_path: Path,
) -> None:
    report = verify_p2_fixture_parity(tmp_path)

    assert report.cold.prim_count == report.warm.prim_count == 5
    assert report.cold.entity_count == report.warm.entity_count == 6
    assert report.cold.mesh_count == report.warm.mesh_count == 2
    assert report.cold.material_count == report.warm.material_count == 0
    assert report.cold.rendered_entity_count >= 6
    assert report.warm.rendered_entity_count >= 6
    assert all(
        binding.usd_aabb_max_error_m <= P2_AABB_TOLERANCE_M
        and binding.genesis_aabb_max_error_m <= P2_AABB_TOLERANCE_M
        and binding.genesis_entity_name == binding.semantic_id
        and binding.genesis_locator == f"genesis.entity:{binding.semantic_id}"
        for binding in report.runtime_bindings
    )
    visual_only = next(
        binding
        for binding in report.runtime_bindings
        if binding.interaction_role == "KINEMATIC_VISUAL"
    )
    assert not visual_only.collision_enabled
    assert visual_only.contact_count_after_step == 0
    assert report.native_box_comparison.aabb_max_error_m <= P2_AABB_TOLERANCE_M
    assert (
        report.native_box_comparison.stage_contact_count_after_step
        == report.native_box_comparison.native_contact_count_after_step
    )
    assert (
        report.native_box_comparison.stage_reset_aabb_max_error_m <= P2_AABB_TOLERANCE_M
    )
    assert (
        report.native_box_comparison.native_reset_aabb_max_error_m
        <= P2_AABB_TOLERANCE_M
    )
    assert (
        report.cold.runtime_pass_peak_rss_growth_bytes
        <= P2_FIXTURE_BUDGET.max_runtime_pass_peak_rss_growth_bytes
    )
    constrained_budget = report.budget.model_copy(
        update={"max_stage_bytes": report.cold.stage_bytes - 1}
    )
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            geometry_pipeline_parity, "P2_FIXTURE_BUDGET", constrained_budget
        )
        with pytest.raises(
            RuntimeError,
            match="P2_FIXTURE_PERFORMANCE_BUDGET_EXCEEDED:stage_bytes",
        ):
            geometry_pipeline_parity.validate_p2_fixture_budget(report.cold)
    assert report.native_site_integration.terrain_entity_name == "fixture.terrain"
    assert report.native_site_integration.robot_entity_name == "m8.p2.robot"
    assert report.native_site_integration.robot_within_terrain_xy
    assert report.native_site_integration.stage_geometry_entity_count == 5
    assert (tmp_path / "p2-fixture-parity.json").is_file()
