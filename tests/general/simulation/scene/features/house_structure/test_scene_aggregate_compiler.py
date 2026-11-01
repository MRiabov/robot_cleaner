"""Acceptance tests for M8 CMP-1 aggregate contracts and compiler protocol."""

from __future__ import annotations

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import (
    Bounds3D,
    OrientedBox,
    Vec3,
)
from robot_cleaner.simulation.scene.features.front_garden.aggregates import (
    GardenAggregateInput,
    GardenRegion,
)
from robot_cleaner.simulation.scene.features.house_structure.aggregates import (
    HouseAggregateInput,
    HouseStructuralMember,
)
from robot_cleaner.simulation.scene.features.imported_assets.aggregates import (
    ImportedAssetTerminal,
)
from robot_cleaner.simulation.scene.features.openings.aggregates import (
    WindowAssemblyInput,
    WindowMember,
    WindowMemberLink,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.aggregates import (
    AggregateCompilationError,
    AggregateCompilationReason,
    CompiledSceneObjectOriginType,
    ResidentialAggregateInput,
    compile_aggregate_scene,
)
from robot_cleaner.simulation.scene.infrastructure.geometry import TriangleMeshReference


def _box() -> OrientedBox:
    return OrientedBox(size_x_m=1.0, size_y_m=1.0, size_z_m=1.0)


def _inputs() -> ResidentialAggregateInput:
    return ResidentialAggregateInput(
        houses=(
            HouseAggregateInput(
                aggregate_id="house.a",
                root_member_id="house.a.root",
                members=(
                    HouseStructuralMember(
                        semantic_id="house.a.root",
                        geometry=_box(),
                        child_ids=("house.a.wall",),
                    ),
                    HouseStructuralMember(semantic_id="house.a.wall", geometry=_box()),
                ),
            ),
        ),
        windows=(
            WindowAssemblyInput(
                aggregate_id="window.a",
                house_aggregate_id="house.a",
                host_member_id="house.a.wall",
                members=(
                    WindowMember(semantic_id="window.a.frame", geometry=_box()),
                    WindowMember(semantic_id="window.a.pane", geometry=_box()),
                ),
                links=(
                    WindowMemberLink(
                        source_member_id="window.a.frame",
                        target_member_id="window.a.pane",
                    ),
                ),
            ),
        ),
        gardens=(
            GardenAggregateInput(
                aggregate_id="garden.a",
                root_region_id="garden.a.root",
                regions=(
                    GardenRegion(semantic_id="garden.a.lawn", geometry=_box()),
                    GardenRegion(
                        semantic_id="garden.a.root",
                        geometry=_box(),
                        child_ids=("garden.a.lawn",),
                    ),
                ),
            ),
        ),
        imported_assets=(
            ImportedAssetTerminal(
                semantic_id="garden.a.bin",
                garden_aggregate_id="garden.a",
                region_id="garden.a.lawn",
                asset_catalog_id="catalog.bin.v1",
                geometry=TriangleMeshReference(
                    mesh_id="catalog.bin.v1",
                    local_bounds=Bounds3D(
                        minimum=Vec3(x_m=-0.5, y_m=-0.5, z_m=0.0),
                        maximum=Vec3(x_m=0.5, y_m=0.5, z_m=1.0),
                    ),
                ),
            ),
        ),
    )


def test_minimal_house_window_garden_and_imported_leaf_compile_with_stable_provenance() -> (
    None
):
    scene = compile_aggregate_scene(_inputs())

    assert [item.semantic_id for item in scene.objects] == sorted(
        item.semantic_id for item in scene.objects
    )
    assert {item.origin.origin_type for item in scene.objects} == set(
        CompiledSceneObjectOriginType
    )
    by_id = {item.semantic_id: item for item in scene.objects}
    assert by_id["window.a.pane"].origin.aggregate_id == "window.a"
    assert by_id["garden.a.bin"].origin.source_id == "garden.a.lawn"
    assert isinstance(by_id["garden.a.bin"].geometry, TriangleMeshReference)


@pytest.mark.parametrize(
    ("inputs", "reason"),
    [
        (
            _inputs().model_copy(
                update={
                    "houses": (
                        HouseAggregateInput(
                            aggregate_id="house.a",
                            root_member_id="house.a.root",
                            members=(
                                HouseStructuralMember(
                                    semantic_id="house.a.root",
                                    geometry=_box(),
                                    child_ids=("house.a.wall",),
                                ),
                                HouseStructuralMember(
                                    semantic_id="house.a.wall",
                                    geometry=_box(),
                                    child_ids=("house.a.root",),
                                ),
                            ),
                        ),
                    )
                }
            ),
            AggregateCompilationReason.CYCLE,
        ),
        (
            _inputs().model_copy(
                update={
                    "houses": (
                        HouseAggregateInput(
                            aggregate_id="house.a",
                            root_member_id="house.a.root",
                            members=(
                                HouseStructuralMember(
                                    semantic_id="house.a.left",
                                    geometry=_box(),
                                    child_ids=("house.a.shared",),
                                ),
                                HouseStructuralMember(
                                    semantic_id="house.a.right",
                                    geometry=_box(),
                                    child_ids=("house.a.shared",),
                                ),
                                HouseStructuralMember(
                                    semantic_id="house.a.root",
                                    geometry=_box(),
                                    child_ids=("house.a.left", "house.a.right"),
                                ),
                                HouseStructuralMember(
                                    semantic_id="house.a.shared", geometry=_box()
                                ),
                            ),
                        ),
                    )
                }
            ),
            AggregateCompilationReason.MULTIPLE_OWNERS,
        ),
        (
            _inputs().model_copy(
                update={
                    "gardens": (
                        GardenAggregateInput(
                            aggregate_id="garden.a",
                            root_region_id="garden.a.root",
                            regions=(
                                GardenRegion(
                                    semantic_id="garden.a.root",
                                    geometry=_box(),
                                    child_ids=("garden.a.missing",),
                                ),
                            ),
                        ),
                    )
                }
            ),
            AggregateCompilationReason.MISSING_PARENT,
        ),
        (
            _inputs().model_copy(
                update={
                    "windows": (
                        WindowAssemblyInput(
                            aggregate_id="window.a",
                            house_aggregate_id="house.a",
                            host_member_id="house.a.absent",
                            members=(
                                WindowMember(
                                    semantic_id="window.a.frame", geometry=_box()
                                ),
                            ),
                        ),
                    )
                }
            ),
            AggregateCompilationReason.INVALID_CROSS_AGGREGATE_REFERENCE,
        ),
        (
            _inputs().model_copy(
                update={
                    "houses": (
                        HouseAggregateInput(
                            aggregate_id="house.a",
                            root_member_id="house.a.root",
                            members=(
                                HouseStructuralMember(
                                    semantic_id="house.a.wall", geometry=_box()
                                ),
                                HouseStructuralMember(
                                    semantic_id="house.a.root",
                                    geometry=_box(),
                                    child_ids=("house.a.wall",),
                                ),
                            ),
                        ),
                    )
                }
            ),
            AggregateCompilationReason.UNSTABLE_ORDERING,
        ),
    ],
)
def test_invalid_topology_and_ordering_fail_with_named_reason(
    inputs: ResidentialAggregateInput, reason: AggregateCompilationReason
) -> None:
    with pytest.raises(AggregateCompilationError) as raised:
        compile_aggregate_scene(inputs)

    assert raised.value.reason is reason


def test_invalid_window_member_reference_and_asset_manifest_fail_with_named_reasons() -> (
    None
):
    invalid_window = _inputs().model_copy(
        update={
            "windows": (
                WindowAssemblyInput(
                    aggregate_id="window.a",
                    house_aggregate_id="house.a",
                    host_member_id="house.a.wall",
                    members=(
                        WindowMember(semantic_id="window.a.frame", geometry=_box()),
                    ),
                    links=(
                        WindowMemberLink(
                            source_member_id="window.a.frame",
                            target_member_id="window.a.missing",
                        ),
                    ),
                ),
            )
        }
    )
    invalid_asset = _inputs().model_copy(
        update={
            "imported_assets": (
                ImportedAssetTerminal(
                    semantic_id="garden.a.bin",
                    garden_aggregate_id="garden.a",
                    region_id="garden.a.lawn",
                    asset_catalog_id="catalog.bin.v1",
                    geometry=TriangleMeshReference(
                        mesh_id="wrong.mesh",
                        local_bounds=Bounds3D(
                            minimum=Vec3(x_m=0.0, y_m=0.0, z_m=0.0),
                            maximum=Vec3(x_m=1.0, y_m=1.0, z_m=1.0),
                        ),
                    ),
                ),
            )
        }
    )

    with pytest.raises(AggregateCompilationError, match="INVALID_WINDOW_REFERENCE"):
        compile_aggregate_scene(invalid_window)
    with pytest.raises(AggregateCompilationError, match="INVALID_ASSET_REFERENCE"):
        compile_aggregate_scene(invalid_asset)


def test_aggregate_contract_has_no_simulator_types_or_custom_bounds() -> None:
    sources = (
        "src/robot_cleaner/simulation/scene/infrastructure/assembly/aggregates.py",
        "src/robot_cleaner/simulation/scene/features/house_structure/aggregates.py",
        "src/robot_cleaner/simulation/scene/features/openings/aggregates.py",
        "src/robot_cleaner/simulation/scene/features/front_garden/aggregates.py",
        "src/robot_cleaner/simulation/scene/features/imported_assets/aggregates.py",
    )
    source = "".join(open(path).read() for path in sources)

    assert "import mujoco" not in source.lower()
    assert "world_frame_bounds" not in source
    assert "Bounds3D" not in source
