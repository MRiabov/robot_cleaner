"""Full-physics O5 default-spawn acceptance coverage."""

from pathlib import Path

import pytest

from robot_cleaner.simulation.genesis.environment.review.spawn_qualification import (
    SpawnQualificationManifest,
    render_o5_rigid_spawn_qualification,
)

pytestmark = [
    pytest.mark.genesis,
    pytest.mark.genesis_qualification(
        reason="O5 qualification builds exact terrain with the articulated robot"
    ),
    pytest.mark.genesis_case("robot"),
    pytest.mark.genesis_robot_mode("rigid"),
    pytest.mark.rendering,
    pytest.mark.xdist_group(name="genesis"),
]


def test_o5_default_spawn_repeats_with_rigid_support_and_no_unintended_contact(
    tmp_path: Path,
) -> None:
    manifest_path = render_o5_rigid_spawn_qualification(
        0,
        "dublin-raised-basement-terrace",
        tmp_path,
    )
    manifest = SpawnQualificationManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )

    assert manifest.rigid_spawn_qualification_pass
    assert manifest.repeated_reset_pass
    assert manifest.support_contact_pass
    assert manifest.unintended_contact_pass
    assert manifest.stability_pass
    assert manifest.stationary_pass
    assert manifest.task_region_pass
    assert manifest.front_route_and_retreat_preflight_pass
    assert len(manifest.observations) == manifest.repetitions == 3
    assert manifest.terrain_entity_count == 1
    assert manifest.robot_entity_count == 1
    assert "vehicle.customer" in manifest.reset_neighborhood_collider_ids
    assert "boundary.west.front-wall" in manifest.reset_neighborhood_collider_ids
    for observation in manifest.observations:
        assert observation.minimum_final_wheels_supported >= 3
        assert all(observation.wheels_observed_in_final_contact)
        assert (tmp_path / observation.frame_path).is_file()
