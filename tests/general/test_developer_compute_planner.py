from __future__ import annotations

from scripts.developer_compute.contracts import (
    ExecutionProfile,
)
from scripts.developer_compute.contracts import (
    TestSelectionReason as SelectionReason,
)
from scripts.developer_compute.test_planner import (
    KnownFailure,
    KnownFailureLedger,
    build_test_plan,
    duration_balanced_shards,
    update_known_failure_ledger,
)

REVISION = "1" * 40
DIGEST = "2" * 64
NODES = (
    "tests/general/test_alpha.py::test_one",
    "tests/general/test_alpha.py::test_two",
    "tests/general/test_beta.py::test_three",
    "tests/general/test_safety.py::test_stop",
)


def test_affected_plan_includes_changes_dependencies_canaries_and_failures() -> None:
    plan = build_test_plan(
        base_revision=REVISION,
        source_digest=DIGEST,
        profile=ExecutionProfile.GENERAL_TESTS,
        all_nodes=NODES,
        changed_paths=("tests/general/test_alpha.py", "src/robot_cleaner/beta.py"),
        direct_test_dependencies={
            "src/robot_cleaner/beta.py": ("tests/general/test_beta.py::test_three",)
        },
        safety_canaries=("tests/general/test_safety.py::test_stop",),
        known_failures=("tests/general/test_alpha.py::test_two",),
        durations={node_id: index + 1.0 for index, node_id in enumerate(NODES)},
        requested_shards=2,
    )

    assert tuple(node.node_id for node in plan.nodes) == NODES
    selected = {node.node_id: set(node.reasons) for node in plan.nodes}
    assert selected[NODES[0]] == {SelectionReason.CHANGED}
    assert selected[NODES[1]] == {
        SelectionReason.CHANGED,
        SelectionReason.KNOWN_FAILURE,
    }
    assert selected[NODES[2]] == {SelectionReason.DEPENDENCY}
    assert selected[NODES[3]] == {SelectionReason.SAFETY_CANARY}


def test_lockfile_or_lifecycle_change_forces_complete_tier() -> None:
    plan = build_test_plan(
        base_revision=REVISION,
        source_digest=DIGEST,
        profile=ExecutionProfile.GENERAL_TESTS,
        all_nodes=NODES,
        changed_paths=("uv.lock",),
        direct_test_dependencies={},
        safety_canaries=(),
        known_failures=(),
        durations={},
        requested_shards=1,
    )

    assert len(plan.nodes) == len(NODES)
    assert all(node.reasons == (SelectionReason.FULL_TIER,) for node in plan.nodes)


def test_duration_sharding_is_deterministic_and_balances_longest_nodes() -> None:
    durations = {"long": 8.0, "medium": 5.0, "short": 3.0, "tiny": 1.0}

    first = duration_balanced_shards(durations, 2)
    second = duration_balanced_shards(dict(reversed(durations.items())), 2)

    assert first == second
    totals = [0.0, 0.0]
    for node_id, shard in first.items():
        totals[shard] += durations[node_id]
    assert max(totals) - min(totals) <= 1.0


def test_known_failure_requires_two_complete_main_passes_before_removal() -> None:
    ledger = KnownFailureLedger(
        baseline_revision=REVISION,
        failures=(
            KnownFailure(
                node_id=NODES[0],
                first_failure_revision=REVISION,
                latest_failure_revision=REVISION,
            ),
        ),
    )

    incomplete = update_known_failure_ledger(
        ledger,
        main_revision="3" * 40,
        failed_nodes=(),
        completed_successfully=False,
    )
    first_pass = update_known_failure_ledger(
        incomplete,
        main_revision="4" * 40,
        failed_nodes=(),
        completed_successfully=True,
    )
    second_pass = update_known_failure_ledger(
        first_pass,
        main_revision="5" * 40,
        failed_nodes=(),
        completed_successfully=True,
    )

    assert incomplete.failures[0].consecutive_main_passes == 0
    assert first_pass.failures[0].consecutive_main_passes == 1
    assert second_pass.failures == ()
