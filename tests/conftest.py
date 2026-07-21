"""Cross-tier fixtures; expensive Genesis state is selected only by markers."""

from __future__ import annotations

from collections.abc import Iterator
from hashlib import sha256
from os import environ
from typing import Any, cast

import pytest

from robot_cleaner.simulation.genesis.runtime.types import GenesisRobotEntityMode

_SELECTED_GENESIS_SLOT_IDS: list[str] = []
_SELECTED_GENESIS_ROBOT_MODE: GenesisRobotEntityMode | None = None


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Record only scene slots requested by cases left in this pytest run."""
    global _SELECTED_GENESIS_ROBOT_MODE
    selected: list[str] = []
    robot_modes: set[GenesisRobotEntityMode] = set()
    for item in items:
        if item.get_closest_marker("genesis_qualification") is not None:
            continue
        marker = item.get_closest_marker("genesis_case")
        if marker is None:
            continue
        slot_ids = tuple(str(argument) for argument in marker.args)
        selected.extend(slot_ids)
        if "robot" not in slot_ids:
            continue
        mode_marker = item.get_closest_marker("genesis_robot_mode")
        if mode_marker is None or len(mode_marker.args) != 1:
            raise RuntimeError(f"GENESIS_ROBOT_ENTITY_MODE_REQUIRED:{item.nodeid}")
        robot_modes.add(GenesisRobotEntityMode(str(mode_marker.args[0])))
    _SELECTED_GENESIS_SLOT_IDS[:] = list(dict.fromkeys(selected))
    _SELECTED_GENESIS_ROBOT_MODE = (
        GenesisRobotEntityMode.RIGID_ARTICULATED
        if GenesisRobotEntityMode.RIGID_ARTICULATED in robot_modes
        else next(iter(robot_modes), None)
    )


@pytest.fixture(scope="session")
def genesis_scene_session(
    tmp_path_factory: pytest.TempPathFactory, pytestconfig: pytest.Config
) -> Iterator[Any]:
    """Prepare selected slots, build the sole scene, and tear it down once."""
    from robot_cleaner.simulation.genesis.runtime.lifecycle import (
        GenesisSceneSession,
        genesis_lifecycle_metrics,
    )
    from tests.genesis.support.scene_catalog import genesis_scene_blueprint

    session = GenesisSceneSession()
    catalog_root = tmp_path_factory.mktemp("genesis-scene-catalog")
    for slot_id in _SELECTED_GENESIS_SLOT_IDS:
        session.register(
            genesis_scene_blueprint(
                slot_id,
                catalog_root,
                robot_mode=_SELECTED_GENESIS_ROBOT_MODE,
            )
        )
    session.freeze_registration()
    session.build_once()
    session.warm_renderer()
    yield session
    session.close()

    if "GENESIS_CI_BUILD_BUDGET" in environ:
        metrics = genesis_lifecycle_metrics()
        assert metrics.initialization_count == 1
        assert metrics.scene_creation_count == 1
        assert metrics.scene_build_count == 1
        assert metrics.scene_teardown_count == 1
        message = (
            "Genesis lifecycle metrics: "
            f"init={metrics.initialization_count} "
            f"scenes={metrics.scene_creation_count} "
            f"build={metrics.scene_build_count} "
            f"teardown={metrics.scene_teardown_count} "
            f"init_s={metrics.initialization_ns / 1_000_000_000:.3f} "
            f"assembly_s={metrics.assembly_ns / 1_000_000_000:.3f} "
            f"build_s={metrics.scene_build_ns / 1_000_000_000:.3f} "
            f"reset_s={metrics.reset_ns / 1_000_000_000:.3f} "
            f"render_s={metrics.render_ns / 1_000_000_000:.3f} "
            f"total_s={metrics.total_ns / 1_000_000_000:.3f}"
        )
        terminal_reporter = pytestconfig.pluginmanager.get_plugin("terminalreporter")
        if terminal_reporter is None:
            print(message)
        else:
            terminal_reporter.write_line(message)


@pytest.fixture(autouse=True)
def genesis_case_lease(
    request: pytest.FixtureRequest,
) -> Iterator[None]:
    """Reset, reseed, and expose only a selected test's registered slots."""
    marker = request.node.get_closest_marker("genesis_case")
    if (
        marker is None
        or request.node.get_closest_marker("genesis_qualification") is not None
    ):
        yield
        return
    from robot_cleaner.simulation.genesis.runtime.lifecycle import GenesisSceneSession

    genesis_scene_session = cast(
        GenesisSceneSession, request.getfixturevalue("genesis_scene_session")
    )
    slot_ids = tuple(str(argument) for argument in marker.args)
    seed = int.from_bytes(
        sha256(request.node.nodeid.encode("utf-8")).digest()[:4], "big"
    )
    with genesis_scene_session.lease(slot_ids, seed=seed):
        yield


@pytest.fixture
def genesis_environment(genesis_case_lease: None) -> Iterator[Any]:
    """Replay the prebuilt robot slot through the normal environment adapter."""
    if _SELECTED_GENESIS_ROBOT_MODE is GenesisRobotEntityMode.KINEMATIC_VISUAL:
        from robot_cleaner.simulation.genesis.runtime.robot_atlas import (
            GenesisRobotPreview,
        )

        preview = GenesisRobotPreview(seed=17, camera_resolution=(360, 480))
        yield preview
        preview.close()
        return
    from robot_cleaner.simulation.genesis.runtime.adapter import GenesisEnvironment

    environment = GenesisEnvironment(seed=17, camera_resolution=(360, 480))
    yield environment
    environment.close()
