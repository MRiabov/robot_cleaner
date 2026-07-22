"""Actual Genesis RGB/depth/semantic/normal corpus capture evidence."""

from pathlib import Path

import numpy as np
import pytest

from robot_cleaner.evaluation.data.population import PopulationSplit
from robot_cleaner.evaluation.data.render_corpus import GenesisCaptureReport
from robot_cleaner.evaluation.data.synthesis_corpus import (
    SynthesisPlan,
    SynthesisPlanEntry,
)
from robot_cleaner.scene.model.residential.environment import ResidentialSceneSpec
from robot_cleaner.simulation.environment.residential.synthesis import (
    generate_synthesis_corpus,
)
from robot_cleaner.simulation.evaluation.data_supply import (
    genesis_render_source_manifest,
)
from robot_cleaner.simulation.genesis.environment.corpus_capture import (
    _normalize_semantic_ids,
    capture_genesis_scene_batch,
)
from robot_cleaner.simulation.genesis.environment.review.street_base import (
    materialize_o1_runtime_specification,
)

pytestmark = [
    pytest.mark.filterwarnings("ignore::DeprecationWarning:torch.jit._script"),
    pytest.mark.genesis,
    pytest.mark.genesis_qualification,
    pytest.mark.xdist_group(name="genesis"),
]


def test_transient_genesis_ids_normalize_to_stable_semantic_classes() -> None:
    first, first_index = _normalize_semantic_ids(
        np.asarray([[0, 1, 2]], dtype=np.int64),
        {10: "PANE", 20: "ROAD"},
        {0: -1, 1: 10, 2: 20},
    )
    second, second_index = _normalize_semantic_ids(
        np.asarray([[0, 9, 4]], dtype=np.int64),
        {10: "PANE", 20: "ROAD"},
        {0: -1, 9: 10, 4: 20},
    )

    np.testing.assert_array_equal(first, second)
    assert first_index == second_index == {0: "PANE", 1: "ROAD"}


def test_real_genesis_capture_writes_aligned_multichannel_frame(
    tmp_path: Path,
) -> None:
    plan = SynthesisPlan(
        schema_version=1,
        plan_revision="capture-test-plan-v1",
        split=PopulationSplit.SYNTHESIS,
        entries=(
            SynthesisPlanEntry(
                ordinal=0,
                seed=100_000,
                profile_id="dublin-raised-basement-terrace",
            ),
        ),
    )
    neutral = generate_synthesis_corpus(
        plan,
        tmp_path / "neutral",
        count=1,
        generate_scene=materialize_o1_runtime_specification,
    )
    scene = _load_scene(tmp_path, neutral.results[0].manifest_relative_path)

    captures = capture_genesis_scene_batch(
        ((neutral.results[0], scene),),
        tmp_path / "capture",
        resolution=(160, 120),
    )

    assert len(captures) == 1
    capture = captures[0]
    assert capture.capture_mode == "FAST_KINEMATIC_VISUAL"
    assert capture.rigid_entity_count == 0
    assert 1 < capture.kinematic_entity_count < len(scene.objects) + 1
    assert capture.rgb.shape == (120, 160, 3)
    assert capture.depth.shape == (120, 160)
    assert capture.semantic.shape == (120, 160)
    assert capture.normal.shape[:2] == (120, 160)
    semantic = np.load(
        tmp_path / "capture" / capture.semantic.relative_path,
        allow_pickle=False,
    )
    assert set(int(value) for value in np.unique(semantic)) - {-1} <= set(
        capture.semantic_index
    )
    assert "PANE" in capture.semantic_index.values()
    assert "PANE" in capture.visible_semantic_labels
    assert set(capture.semantic_index.values()) <= {
        "TERRAIN",
        *(item.kind.value for item in scene.objects),
    }
    assert (tmp_path / "capture" / capture.rgb.relative_path).is_file()
    report = GenesisCaptureReport(
        neutral_report_digest=neutral.digest,
        requested_unit_ids=(neutral.results[0].unit_id,),
        captures=captures,
        failures=(),
    )
    source = genesis_render_source_manifest(report, neutral)
    assert source.source_id == "m8.render-truth-generator"
    assert "window-pane" in source.stratum_unit_ids
    assert source.generator_revision == (
        f"{capture.generator_revision}+{capture.renderer_revision}"
    )


def _load_scene(tmp_path: Path, relative_path: str | None) -> ResidentialSceneSpec:
    if relative_path is None:
        raise AssertionError("generated scene path missing")
    return ResidentialSceneSpec.model_validate_json(
        (tmp_path / "neutral" / relative_path).read_text(encoding="utf-8")
    )
