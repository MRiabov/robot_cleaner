"""Headless Genesis materialization checks for M8 neutral scene specifications."""

from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from robot_cleaner.cli import app
from robot_cleaner.domain.procedural_environment import BoxGeometry
from robot_cleaner.simulation.environment.site.residential import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.genesis.environment.procedural import (
    GenesisProceduralScene,
    composite_review_panorama,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.xdist_group(name="genesis"),
]


@pytest.mark.genesis_case("procedural-scene")
def test_generated_scene_materializes_with_stable_semantic_ids_and_steps() -> None:
    specification = ResidentialSceneGenerator().generate(303, "tralee-reference-09")
    scene = GenesisProceduralScene(specification)
    try:
        scene.step()
        assert scene.collision_enabled is False
        assert scene.terrain_entity is not None
        assert tuple(scene.semantic_entities) == tuple(
            item.semantic_id for item in specification.objects
        )
        expected_entity_count = 1 + sum(
            not isinstance(item.geometry, BoxGeometry) for item in specification.objects
        )
        assert (
            len({id(entity) for entity in scene.semantic_entities.values()})
            == expected_entity_count
        )
        solver_kinds = {
            type(getattr(entity, "solver")).__name__
            for entity in (scene.terrain_entity, *scene.semantic_entities.values())
        }
        assert solver_kinds == {"KinematicSolver"}
        assert "source_reference:tralee-09" in specification.generation_decisions
    finally:
        scene.close()


@pytest.mark.genesis_case("procedural-render")
def test_cli_writes_a_real_genesis_residential_review_render(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app,
        [
            "--logs-dir",
            str(tmp_path / "logs"),
            "residential-environment-demo",
            "--seed",
            "202",
            "--profile",
            "rear-family-clutter",
            "--output-dir",
            str(tmp_path / "artifacts"),
        ],
    )
    assert result.exit_code == 0, result.output
    assert (tmp_path / "artifacts" / "residential-scene-manifest.json").is_file()
    assert (tmp_path / "artifacts" / "residential-scene-overview.png").is_file()


def test_review_panorama_replaces_only_flat_rasterizer_background() -> None:
    background = np.array((184, 209, 235), dtype=np.uint8)
    rendered = np.array([[background, (40, 50, 60)]], dtype=np.uint8)

    composited = composite_review_panorama(rendered)

    assert not np.array_equal(composited[0, 0], background)
    assert np.array_equal(composited[0, 1], rendered[0, 1])
