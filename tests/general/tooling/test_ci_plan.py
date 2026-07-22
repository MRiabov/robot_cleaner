"""Owned-path routing tests for responsibility CI tiers."""

from scripts.development.compute.ci_plan import plan_changed_paths


def test_environment_owned_paths_select_environment_generation() -> None:
    plan = plan_changed_paths(("src/robot_cleaner/scene/model/residential/site.py",))

    assert plan.code is True
    assert plan.environment_generation is True


def test_ml_only_change_skips_environment_generation() -> None:
    plan = plan_changed_paths(("src/robot_cleaner/ml/perception/model.py",))

    assert plan.code is True
    assert plan.environment_generation is False
    assert plan.robotics is False


def test_robot_path_selects_only_the_robotics_simulation_lane() -> None:
    plan = plan_changed_paths(("tests/genesis/robot/test_runtime_binding.py",))

    assert plan.robotics is True
    assert plan.genesis is False


def test_documentation_only_change_skips_test_compute() -> None:
    plan = plan_changed_paths(("docs/software/quality-standards.md",))

    assert plan.code is False
    assert plan.environment_generation is False
    assert plan.genesis is False
    assert plan.robotics is False


def test_shared_contract_change_selects_environment_generation() -> None:
    plan = plan_changed_paths(("src/robot_cleaner/contracts/jobs/navigation.py",))

    assert plan.environment_generation is True


def test_workflow_change_forces_every_tier() -> None:
    plan = plan_changed_paths((".github/workflows/ci.yml",))

    assert plan.code is True
    assert plan.environment_generation is True
    assert plan.genesis is True
    assert plan.robotics is True
    assert plan.full is True


def test_authoritative_health_forces_every_tier() -> None:
    plan = plan_changed_paths((), authoritative_full=True)

    assert plan.code is True
    assert plan.environment_generation is True
    assert plan.genesis is True
    assert plan.robotics is True
    assert plan.full is True
