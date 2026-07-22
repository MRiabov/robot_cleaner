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
    assert manifest.physics_revision == "m8-o5-residential-rigid-v1"
    assert manifest.solver_substeps == 3
    assert manifest.spawn_scene_seed == 0
    assert manifest.spawn_sampler_revision == "m8-o5-frontage-spawn-v4"
    assert manifest.spawn_sampling_seed == 4133136969219323816
    assert max(manifest.initial_wheel_support_gaps_m) <= 0.0025
    for observation in manifest.observations:
        assert observation.minimum_final_wheels_supported == 4
        assert sum(observation.wheels_observed_in_final_contact) >= 3
        assert (tmp_path / observation.frame_path).is_file()
