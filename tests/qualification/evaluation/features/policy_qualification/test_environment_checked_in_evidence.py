"""Scheduled validation for checked-in M8 qualification evidence."""

from pathlib import Path

from robot_cleaner.evaluation.features.policy_qualification.procedural_policy_qualification import (
    CapabilityManifest,
    PaneCoveragePredicate,
    qualify_scene,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.materials import (
    MountingSurfaceMaterial,
)
from robot_cleaner.simulation.scene.models import SceneObjectType

_REPOSITORY_ROOT = Path(__file__).parents[5]


def test_checked_in_qualification_result_matches_current_inputs() -> None:
    """Detect stale derived evidence outside the ordinary PR feedback path."""
    manifest = CapabilityManifest.model_validate_json(
        (
            _REPOSITORY_ROOT
            / "config"
            / "procedural-environments"
            / "m8-capability-manifest-v1.json"
        ).read_text(encoding="utf-8")
    )
    scene = ResidentialSceneGenerator().generate(0, "dublin-mixed-lawn-drive-row")
    predicate = PaneCoveragePredicate(
        predicate_id="terrain.paving_drive",
        capability_id="terrain.paving_drive",
        required_kinds=(SceneObjectType.DRIVEWAY,),
        required_materials=(MountingSurfaceMaterial.PAVING,),
        required_semantic_ids=("terrain.driveway",),
    )
    checked_in = (
        _REPOSITORY_ROOT
        / "config"
        / "procedural-environments"
        / "qualification"
        / "m8-qh-1-qualification-result.json"
    )
    result = qualify_scene(scene, manifest, (predicate,), "m8-qh-1-v1")

    assert checked_in.read_text(encoding="utf-8") == (
        result.model_dump_json(indent=2) + "\n"
    )
