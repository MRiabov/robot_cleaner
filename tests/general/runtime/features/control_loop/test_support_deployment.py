"""The mast-entry support sequence runs at the declared axis rates."""

from __future__ import annotations

import pytest

from robot_cleaner.runtime.features.control_loop.models.manual import (
    MAXIMUM_MAST_EXTENSION_MPS,
    OUTRIGGER_DEPLOY_MPS,
    OUTRIGGER_DEPLOY_TARGET_M,
    SUPPORT_PRELOAD_ELEVATION_RAD,
    SUPPORT_PRELOAD_EXTENSION_M,
    SupportDeployment,
)

TICK_S = 0.01


def test_the_outriggers_reach_their_target_before_the_preload_starts() -> None:
    deployment = SupportDeployment.planned(
        tick_s=TICK_S, extension_m=0.0, elevation_rad=0.08
    )

    assert deployment.outrigger_ticks == pytest.approx(
        OUTRIGGER_DEPLOY_TARGET_M / OUTRIGGER_DEPLOY_MPS / TICK_S
    )
    assert deployment.pose_at(0).stabilizer_m == 0.0
    assert deployment.pose_at(0).preload is None
    halfway = deployment.pose_at(deployment.outrigger_ticks // 2)
    assert halfway.stabilizer_m == pytest.approx(OUTRIGGER_DEPLOY_TARGET_M / 2)
    assert halfway.preload is None
    deployed = deployment.pose_at(deployment.outrigger_ticks)
    assert deployed.stabilizer_m == pytest.approx(OUTRIGGER_DEPLOY_TARGET_M)
    assert deployed.preload is None


def test_the_preload_reaches_its_pose_at_the_extension_rate() -> None:
    deployment = SupportDeployment.planned(
        tick_s=TICK_S, extension_m=0.0, elevation_rad=0.08
    )
    previous = deployment.pose_at(0)
    for elapsed in range(1, deployment.total_ticks + 1):
        pose = deployment.pose_at(elapsed)
        assert pose.stabilizer_m <= OUTRIGGER_DEPLOY_TARGET_M
        assert pose.stabilizer_m >= previous.stabilizer_m
        if pose.preload is not None and previous.preload is not None:
            extension_step = pose.preload.extension_m - previous.preload.extension_m
            assert extension_step <= MAXIMUM_MAST_EXTENSION_MPS * TICK_S + 1.0e-9
        previous = pose

    final = deployment.pose_at(deployment.total_ticks)
    assert final.preload is not None
    assert final.preload.extension_m == pytest.approx(SUPPORT_PRELOAD_EXTENSION_M)
    assert final.preload.elevation_rad == pytest.approx(SUPPORT_PRELOAD_ELEVATION_RAD)
    assert deployment.complete(deployment.total_ticks)
    assert not deployment.complete(deployment.total_ticks - 1)
