"""P2 deterministic generated-stage evidence."""
# pyright: reportMissingTypeStubs=false, reportUnknownVariableType=false, reportUnknownMemberType=false, reportUnknownArgumentType=false, reportAttributeAccessIssue=false

from pathlib import Path

import pytest
from pxr import Usd, UsdGeom

from robot_cleaner.scene.model.geometry import (
    OrientedBox,
    Transform3D,
    Vec3,
    world_bounds,
)
from robot_cleaner.scene.model.residential.environment import InteractionRole
from robot_cleaner.simulation.genesis.geometry.fixture import (
    p1_fixture_geometry,
)
from robot_cleaner.simulation.openusd.stage import (
    StageInventory,
    append_geometry_to_stage,
    export_fixture_stage,
    export_geometry_stage,
    measure_fixture_export,
    validate_fixture_stage,
    verify_fixture_export_parity,
)


def test_fixture_export_is_deterministic_and_maps_geometry_to_one_root_prim(
    tmp_path: Path,
) -> None:
    first = export_fixture_stage(tmp_path / "first")
    second = export_fixture_stage(tmp_path / "second")

    assert first == second
    assert [entry.semantic_id for entry in first.entries] == sorted(
        entry.semantic_id for entry in first.entries
    )
    assert len({entry.prim_path for entry in first.entries}) == len(first.entries)
    assert len({entry.geometry_prim_path for entry in first.entries}) == len(
        first.entries
    )
    assert len({entry.genesis_locator for entry in first.entries}) == len(first.entries)
    assert all(
        entry.genesis_entity_name == entry.semantic_id
        and entry.genesis_locator == f"genesis.entity:{entry.semantic_id}"
        and entry.visible
        and entry.collision_enabled
        == (entry.interaction_role is not InteractionRole.KINEMATIC_VISUAL)
        for entry in first.entries
    )
    assert {entry.interaction_role for entry in first.entries} == set(InteractionRole)
    stage = Usd.Stage.Open(str(tmp_path / "first" / "p1-fixture.usda"))
    assert stage
    parent = next(
        entry for entry in first.entries if entry.semantic_id == "fixture.nested-parent"
    )
    assert stage.GetPrimAtPath(parent.prim_path).IsA(UsdGeom.Xform)
    assert stage.GetPrimAtPath(parent.geometry_prim_path).IsA(UsdGeom.Cube)
    assert all(
        stage.GetPrimAtPath(entry.prim_path).IsValid()
        and stage.GetPrimAtPath(entry.geometry_prim_path).GetParent().GetPath()
        == stage.GetPrimAtPath(entry.prim_path).GetPath()
        for entry in first.entries
    )


def test_pxr_import_is_confined_to_openusd_boundary() -> None:
    root = Path(__file__).parents[3] / "src" / "robot_cleaner"
    allowed = {
        *(root / "simulation" / "openusd").rglob("*.py"),
        root / "simulation" / "genesis" / "geometry" / "openusd.py",
        root / "simulation" / "genesis" / "geometry" / "static_aggregate.py",
        root / "simulation" / "genesis" / "geometry" / "usd_meshes.py",
        root / "simulation" / "genesis" / "geometry" / "visual_batch.py",
    }
    offenders = [
        path
        for path in root.rglob("*.py")
        if "from pxr" in path.read_text(encoding="utf-8") and path not in allowed
    ]

    assert offenders == []


def test_sidecar_validator_rejects_stale_and_missing_prim_mappings(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage_path = tmp_path / "p1-fixture.usda"
    stale = sidecar.model_copy(update={"inventory_digest": "0" * 64})
    missing = sidecar.model_copy(update={"entries": sidecar.entries[:-1]})

    with pytest.raises(ValueError, match="USD_SIDECAR_STALE_INVENTORY"):
        validate_fixture_stage(stage_path, stale)
    with pytest.raises(ValueError, match="USD_STAGE_EXTRA_PRIM"):
        validate_fixture_stage(stage_path, missing)


def test_sidecar_validator_rejects_prim_path_collisions(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)
    first, second, *remaining = sidecar.entries
    collided = sidecar.model_copy(
        update={
            "entries": (
                second.model_copy(update={"prim_path": first.prim_path}),
                first,
                *remaining,
            )
        }
    )

    with pytest.raises(ValueError, match="USD_SIDECAR_PATH_COLLISION"):
        validate_fixture_stage(tmp_path / "p1-fixture.usda", collided)


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        (
            {"genesis_locator": "genesis.entity:wrong"},
            "USD_SIDECAR_RUNTIME_LOCATOR_MISMATCH",
        ),
        ({"genesis_entity_name": "wrong"}, "USD_SIDECAR_ENTITY_NAME_MISMATCH"),
        ({"visible": False}, "USD_SIDECAR_INVISIBLE_GEOMETRY"),
        ({"collision_enabled": False}, "USD_SIDECAR_COLLISION_ROLE_MISMATCH"),
        ({"geometry_form": "cube"}, "USD_SIDECAR_GEOMETRY_FORM_MISMATCH"),
    ),
)
def test_sidecar_validator_rejects_runtime_delivery_mutations(
    tmp_path: Path, mutation: dict[str, object], reason: str
) -> None:
    sidecar = export_fixture_stage(tmp_path)
    first, *remaining = sidecar.entries
    mutated = sidecar.model_copy(
        update={"entries": (first.model_copy(update=mutation), *remaining)}
    )

    with pytest.raises(ValueError, match=reason):
        validate_fixture_stage(tmp_path / "p1-fixture.usda", mutated)


def test_stage_world_bounds_match_neutral_geometry_within_tolerance(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage = Usd.Stage.Open(str(tmp_path / "p1-fixture.usda"))
    assert stage
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    fixture = p1_fixture_geometry()

    for entry in sidecar.entries:
        neutral = world_bounds(fixture[entry.semantic_id])
        assert neutral is not None
        bounds = cache.ComputeWorldBound(
            stage.GetPrimAtPath(entry.geometry_prim_path)
        ).ComputeAlignedRange()
        minimum, maximum = bounds.GetMin(), bounds.GetMax()
        assert (minimum[0], minimum[1], minimum[2]) == pytest.approx(
            (neutral.minimum.x_m, neutral.minimum.y_m, neutral.minimum.z_m), abs=1e-6
        )
        assert (maximum[0], maximum[1], maximum[2]) == pytest.approx(
            (neutral.maximum.x_m, neutral.maximum.y_m, neutral.maximum.z_m), abs=1e-6
        )


def test_stage_validator_rejects_geometry_inventory_mutation(tmp_path: Path) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage_path = tmp_path / "p1-fixture.usda"
    stage = Usd.Stage.Open(str(stage_path))
    assert stage
    first = stage.GetPrimAtPath(sidecar.entries[0].geometry_prim_path)
    UsdGeom.Xformable(first).AddTranslateOp().Set((1.0, 0.0, 0.0))
    stage.GetRootLayer().Save()

    with pytest.raises(ValueError, match="USD_STAGE_STALE_INVENTORY"):
        validate_fixture_stage(stage_path, sidecar)


def test_stage_validator_rejects_unsupported_geometry_and_native_duplication(
    tmp_path: Path,
) -> None:
    sidecar = export_fixture_stage(tmp_path)
    stage_path = tmp_path / "p1-fixture.usda"
    stage = Usd.Stage.Open(str(stage_path))
    assert stage
    stage.RemovePrim(sidecar.entries[0].geometry_prim_path)
    UsdGeom.Sphere.Define(stage, sidecar.entries[0].geometry_prim_path)
    stage.GetRootLayer().Save()

    with pytest.raises(ValueError, match="USD_UNSUPPORTED_PRIM_TYPE"):
        validate_fixture_stage(stage_path, sidecar)

    duplicate_sidecar = export_fixture_stage(tmp_path / "native-duplication")
    duplicate_stage_path = tmp_path / "native-duplication" / "p1-fixture.usda"
    stage = Usd.Stage.Open(str(duplicate_stage_path))
    assert stage
    UsdGeom.Cube.Define(stage, "/M8/terrain")
    stage.GetRootLayer().Save()

    with pytest.raises(ValueError, match="USD_NATIVE_CONTENT_DUPLICATION"):
        validate_fixture_stage(duplicate_stage_path, duplicate_sidecar)


def test_export_measurement_records_nonzero_stage_and_sidecar_costs(
    tmp_path: Path,
) -> None:
    measurement = measure_fixture_export(tmp_path)

    assert measurement.export_ns > 0
    assert measurement.stage_bytes > 0
    assert measurement.sidecar_bytes > 0
    assert measurement.prim_count == 5


def test_parity_report_records_two_deterministic_stage_exports(tmp_path: Path) -> None:
    report = verify_fixture_export_parity(tmp_path)

    assert report.first.prim_count == report.second.prim_count == 5
    assert report.first.stage_bytes == report.second.stage_bytes
    assert report.inventory_digest
    assert report.stage_inventory_digest
    assert (tmp_path / "p1-fixture.parity.json").is_file()


def _box(cx: float) -> OrientedBox:
    return OrientedBox(
        size_x_m=1.0,
        size_y_m=1.0,
        size_z_m=1.0,
        transform=Transform3D(translation=Vec3(x_m=cx, y_m=0.0, z_m=0.5)),
    )


def test_incremental_inventory_digest_matches_full_readback(tmp_path: Path) -> None:
    """Carrying a StageInventory across composition layers yields the same digest
    as reading the whole stage back at each layer, so the persisted parity value
    is unchanged while each prim is read exactly once."""
    layers = [
        {f"a.{index}": _box(float(index)) for index in range(4)},
        {f"b.{index}": _box(float(index) + 10.0) for index in range(4)},
        {f"c.{index}": _box(float(index) + 20.0) for index in range(4)},
    ]

    def build(use_inventory: bool) -> str:
        roles0 = {k: InteractionRole.STATIC_COLLIDABLE for k in layers[0]}
        inventory = StageInventory() if use_inventory else None
        base_dir = tmp_path / ("carry" if use_inventory else "plain")
        sidecar = export_geometry_stage(
            base_dir, "scene.usda", layers[0], roles0, inventory=inventory
        )
        stage_path = base_dir / "scene.usda"
        for index in (1, 2):
            roles = {k: InteractionRole.STATIC_COLLIDABLE for k in layers[index]}
            sidecar = append_geometry_to_stage(
                stage_path,
                sidecar,
                base_dir / f"scene.{index}.sidecar.json",
                layers[index],
                roles,
                export_revision="test-incremental",
                inventory=inventory,
            )
        return sidecar.stage_inventory_digest

    assert build(use_inventory=True) == build(use_inventory=False)


def test_validate_fixture_stage_still_fails_closed_without_inventory(
    tmp_path: Path,
) -> None:
    """The inventory fast path is internal; a stage loaded from disk is still
    fully re-read, so a tampered stage-inventory digest is rejected."""
    roles = {"only": InteractionRole.STATIC_COLLIDABLE}
    sidecar = export_geometry_stage(tmp_path, "scene.usda", {"only": _box(0.0)}, roles)
    tampered = sidecar.model_copy(update={"stage_inventory_digest": "0" * 64})
    with pytest.raises(ValueError, match="USD_STAGE_STALE_INVENTORY"):
        validate_fixture_stage(tmp_path / "scene.usda", tampered)
