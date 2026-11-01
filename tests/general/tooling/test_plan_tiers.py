"""The CI tier plan: which changed paths a test tier has to run for."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.development.plan_tiers import (
    TIER_RUNS,
    TierPlan,
    format_github_outputs,
    plan_all_tiers,
    plan_for_changed_paths,
    read_changed_paths,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def tiers(plan: TierPlan) -> list[str]:
    """Return the selected tier names in matrix order."""
    return [run.tier.value for run in plan.runs]


def test_a_mujoco_and_script_change_does_not_run_environment_generation() -> None:
    # The pull request that showed the waste: its MuJoCo backend and its manual
    # verification script cannot fail an environment-generation test.
    plan = plan_for_changed_paths(
        (
            "docs/policy/features/cleaning/manual-verification.md",
            "docs/simulation/hardware-definition/file-trees.md",
            "scripts/manual-verification/simulation/scene/view_generated_scene.py",
            "src/robot_cleaner/simulation/mujoco/backend.py",
            "src/robot_cleaner/simulation/mujoco/viewer.py",
            "tests/mujoco/simulation/mujoco/test_viewer.py",
        )
    )

    assert tiers(plan) == ["general", "mujoco"]
    assert plan.full is False


def test_a_markdown_only_change_runs_no_tier() -> None:
    plan = plan_for_changed_paths(("docs/general-architecture/ci-cd.md", "README.md"))

    assert plan.runs == ()
    assert plan.full is False


def test_a_scene_change_runs_every_tier() -> None:
    plan = plan_for_changed_paths(
        ("src/robot_cleaner/simulation/scene/features/glazing/models.py",)
    )

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]


def test_the_openusd_stage_runs_environment_generation_but_not_mujoco() -> None:
    plan = plan_for_changed_paths(
        ("src/robot_cleaner/simulation/infrastructure/openusd/openusd_stage.py",)
    )

    assert tiers(plan) == ["general", "environment-generation"]


def test_evaluation_corpus_runs_environment_generation_but_not_mujoco() -> None:
    plan = plan_for_changed_paths(
        ("src/robot_cleaner/evaluation/infrastructure/corpus/synthesis_corpus.py",)
    )

    assert tiers(plan) == ["general", "environment-generation"]


def test_hardware_definition_runs_every_tier() -> None:
    # The window plan that both a generated scene's tests and the MuJoCo tests
    # build a scene for imports the mast kinematics.
    plan = plan_for_changed_paths(
        ("src/robot_cleaner/simulation/hardware_definition/kinematics.py",)
    )

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]


def test_a_script_change_runs_only_general() -> None:
    plan = plan_for_changed_paths(
        ("scripts/development/checks/folder_structure/check_directory_fanout.py",)
    )

    assert tiers(plan) == ["general"]


def test_a_fixture_change_runs_every_tier() -> None:
    plan = plan_for_changed_paths(("tests/fixtures/m10/policy-evidence.json",))

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]
    assert plan.full is True


def test_a_qualification_test_change_runs_no_ci_tier() -> None:
    plan = plan_for_changed_paths(
        ("tests/qualification/evaluation/features/policy_qualification/test_rate.py",)
    )

    assert plan.runs == ()


def test_an_unclassified_path_runs_every_tier() -> None:
    # A new top-level directory or an uncatalogued root file is not a reason to
    # trust that no test tier can fail.
    plan = plan_for_changed_paths(("Justfile",))

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]
    assert plan.full is True


def test_a_dependency_change_runs_every_tier_complete() -> None:
    plan = plan_for_changed_paths(("pyproject.toml", "uv.lock"))

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]
    assert plan.full is True


def test_a_python_only_change_leaves_general_to_testmon() -> None:
    plan = plan_for_changed_paths(
        ("src/robot_cleaner/policy/features/cleaning/models.py",)
    )

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]
    assert plan.full is False


def test_a_push_or_dispatch_runs_every_tier_complete() -> None:
    plan = plan_all_tiers()

    assert tiers(plan) == ["general", "environment-generation", "mujoco"]
    assert plan.full is True


def test_every_matrix_path_is_a_test_directory() -> None:
    for run in TIER_RUNS.values():
        assert (REPOSITORY_ROOT / run.paths).is_dir(), run.paths


def test_the_workflow_outputs_hold_the_matrix_and_the_selection_flag() -> None:
    outputs = dict(
        line.split("=", 1)
        for line in format_github_outputs(plan_all_tiers()).splitlines()
    )

    assert json.loads(outputs["matrix"]) == [
        {
            "tier": "general",
            "paths": "tests/general",
            "workers": "auto",
            "testmon": True,
        },
        {
            "tier": "environment-generation",
            "paths": "tests/environment_generation",
            "workers": "4",
            "testmon": False,
        },
        {
            "tier": "mujoco",
            "paths": "tests/mujoco",
            "workers": "1",
            "testmon": False,
        },
    ]
    assert outputs["full"] == "true"


def test_changed_paths_are_read_one_per_non_blank_line(tmp_path: Path) -> None:
    changed = tmp_path / "changed.txt"
    changed.write_text("\ndocs/README.md\n\nsrc/main.py\n", encoding="utf-8")

    assert read_changed_paths(changed) == ("docs/README.md", "src/main.py")
