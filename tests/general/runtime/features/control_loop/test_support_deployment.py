"""The mast-entry support sequence runs at the declared outrigger rate."""

from __future__ import annotations

import pytest

from robot_cleaner.runtime.features.control_loop.models.manual import (
    OUTRIGGER_DEPLOY_MPS,
    OUTRIGGER_DEPLOY_TARGET_M,
    POSE_SETTLE_S,
    SupportDeployment,
)

TICK_S = 0.01


def test_the_outriggers_reach_their_target_over_many_ticks() -> None:
    deployment = SupportDeployment.planned(tick_s=TICK_S)

    assert deployment.outrigger_ticks == pytest.approx(
        OUTRIGGER_DEPLOY_TARGET_M / OUTRIGGER_DEPLOY_MPS / TICK_S
    )
    assert deployment.stabilizer_m(0) == 0.0
    halfway = deployment.stabilizer_m(deployment.outrigger_ticks // 2)
    assert halfway == pytest.approx(OUTRIGGER_DEPLOY_TARGET_M / 2)
    assert deployment.stabilizer_m(deployment.outrigger_ticks) == pytest.approx(
        OUTRIGGER_DEPLOY_TARGET_M
    )


def test_the_sequence_holds_the_deployed_pose_for_the_settle_window() -> None:
    deployment = SupportDeployment.planned(tick_s=TICK_S)
    previous = deployment.stabilizer_m(0)
    for elapsed in range(1, deployment.total_ticks + 1):
        target = deployment.stabilizer_m(elapsed)
        assert 0.0 <= target <= OUTRIGGER_DEPLOY_TARGET_M
        assert target >= previous
        assert target - previous <= OUTRIGGER_DEPLOY_MPS * TICK_S + 1.0e-9
        previous = target

    assert deployment.settle_ticks == pytest.approx(POSE_SETTLE_S / TICK_S)
    assert deployment.complete(deployment.total_ticks)
    assert not deployment.complete(deployment.total_ticks - 1)
