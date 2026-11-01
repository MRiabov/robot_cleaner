"""Acceptance coverage for M8 CMP-2 named anchors and interface evidence."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from robot_cleaner.shared.geometry.primitives.primitives import Vec3
from robot_cleaner.simulation.scene.infrastructure.anchors import (
    AnchorConnection,
    AnchorConnectionType,
    AnchorValidationError,
    AnchorValidationReason,
    DoorThresholdAnchor,
    ElevationOpeningAnchor,
    ExtensionAttachmentAnchor,
    FoundationAnchor,
    GateAnchor,
    PathAnchor,
    ResidentialAnchor,
    StepAnchor,
    TerrainSupportAnchor,
    validate_anchor_interfaces,
)


def _point(x_m: float, y_m: float, z_m: float) -> Vec3:
    return Vec3(x_m=x_m, y_m=y_m, z_m=z_m)


def _anchors() -> tuple[ResidentialAnchor, ...]:
    up = _point(0.0, 0.0, 1.0)
    outward = _point(0.0, -1.0, 0.0)
    inward = _point(0.0, 1.0, 0.0)
    return (
        FoundationAnchor(
            anchor_id="house.foundation",
            owner_id="house.a",
            position=_point(0.0, 0.0, 0.0),
            outward_normal=up,
            footprint=(
                _point(-1.0, -1.0, 0.0),
                _point(1.0, -1.0, 0.0),
                _point(0.0, 1.0, 0.0),
            ),
            datum_z_m=0.0,
        ),
        TerrainSupportAnchor(
            anchor_id="terrain.support",
            owner_id="terrain.a",
            position=_point(0.0, 0.0, 0.0),
            outward_normal=up,
        ),
        ElevationOpeningAnchor(
            anchor_id="house.door.opening",
            owner_id="house.a",
            position=_point(0.0, 1.0, 1.0),
            outward_normal=outward,
            width_m=0.9,
            height_m=2.1,
        ),
        DoorThresholdAnchor(
            anchor_id="house.door",
            owner_id="house.a",
            position=_point(0.0, 1.0, 0.0),
            outward_normal=outward,
        ),
        StepAnchor(
            anchor_id="entry.step.door",
            owner_id="entry.a",
            position=_point(0.0, 1.0, 0.0),
            outward_normal=inward,
        ),
        StepAnchor(
            anchor_id="entry.step.path",
            owner_id="entry.a",
            position=_point(0.0, 2.0, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="entry.path.step",
            owner_id="entry.a",
            position=_point(0.0, 2.0, 0.0),
            outward_normal=inward,
        ),
        GateAnchor(
            anchor_id="entry.gate",
            owner_id="job_site_edge.a",
            position=_point(0.0, 3.0, 0.0),
            outward_normal=outward,
        ),
        PathAnchor(
            anchor_id="entry.path.gate",
            owner_id="entry.a",
            position=_point(0.0, 3.0, 0.0),
            outward_normal=inward,
        ),
        ExtensionAttachmentAnchor(
            anchor_id="extension.attach",
            owner_id="extension.a",
            position=_point(2.0, 0.0, 0.0),
            outward_normal=_point(1.0, 0.0, 0.0),
        ),
        ExtensionAttachmentAnchor(
            anchor_id="house.attach",
            owner_id="house.a",
            position=_point(2.0, 0.0, 0.0),
            outward_normal=_point(-1.0, 0.0, 0.0),
        ),
    )


def _connections() -> tuple[AnchorConnection, ...]:
    return (
        AnchorConnection(
            connection_id="foundation-terrain",
            anchor_connection_type=AnchorConnectionType.FOUNDATION_TERRAIN,
            source_anchor_id="house.foundation",
            target_anchor_id="terrain.support",
            source_owner_id="house.a",
            target_owner_id="terrain.a",
        ),
        AnchorConnection(
            connection_id="door-step",
            anchor_connection_type=AnchorConnectionType.DOOR_STEP,
            source_anchor_id="house.door",
            target_anchor_id="entry.step.door",
            source_owner_id="house.a",
            target_owner_id="entry.a",
        ),
        AnchorConnection(
            connection_id="step-path",
            anchor_connection_type=AnchorConnectionType.STEP_PATH,
            source_anchor_id="entry.step.path",
            target_anchor_id="entry.path.step",
            source_owner_id="entry.a",
            target_owner_id="entry.a",
        ),
        AnchorConnection(
            connection_id="gate-path",
            anchor_connection_type=AnchorConnectionType.GATE_PATH,
            source_anchor_id="entry.gate",
            target_anchor_id="entry.path.gate",
            source_owner_id="job_site_edge.a",
            target_owner_id="entry.a",
        ),
        AnchorConnection(
            connection_id="extension-house",
            anchor_connection_type=AnchorConnectionType.EXTENSION_HOUSE,
            source_anchor_id="extension.attach",
            target_anchor_id="house.attach",
            source_owner_id="extension.a",
            target_owner_id="house.a",
        ),
    )


def test_fixed_fixture_proves_foundation_door_step_path_gate_and_extension_connections() -> (
    None
):
    report = validate_anchor_interfaces(_anchors(), _connections())

    assert [item.connection_id for item in report.anchor_connection_results] == [
        item.connection_id for item in _connections()
    ]
    assert all(
        item.horizontal_gap_m == 0.0 for item in report.anchor_connection_results
    )
    assert report.anchor_connection_results[0].normal_dot_product == 1.0
    assert all(
        item.normal_dot_product == -1.0 for item in report.anchor_connection_results[1:]
    )


def _replace_anchor(
    anchor_id: str, replacement: ResidentialAnchor
) -> tuple[ResidentialAnchor, ...]:
    return tuple(
        replacement if anchor.anchor_id == anchor_id else anchor
        for anchor in _anchors()
    )


def _gap() -> tuple[ResidentialAnchor, ...]:
    return _replace_anchor(
        "entry.step.door",
        StepAnchor(
            anchor_id="entry.step.door",
            owner_id="entry.a",
            position=_point(0.0, 0.8, 0.0),
            outward_normal=_point(0.0, 1.0, 0.0),
        ),
    )


def _overlap() -> tuple[ResidentialAnchor, ...]:
    return _replace_anchor(
        "entry.step.door",
        StepAnchor(
            anchor_id="entry.step.door",
            owner_id="entry.a",
            position=_point(0.0, 1.2, 0.0),
            outward_normal=_point(0.0, 1.0, 0.0),
        ),
    )


def _reversed_normal() -> tuple[ResidentialAnchor, ...]:
    return _replace_anchor(
        "entry.step.door",
        StepAnchor(
            anchor_id="entry.step.door",
            owner_id="entry.a",
            position=_point(0.0, 1.0, 0.0),
            outward_normal=_point(0.0, -1.0, 0.0),
        ),
    )


def _wrong_owner() -> tuple[AnchorConnection, ...]:
    first, *remaining = _connections()
    return (first.model_copy(update={"source_owner_id": "wrong.owner"}), *remaining)


Mutation = Callable[[], tuple[ResidentialAnchor, ...]]


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        (_gap, AnchorValidationReason.GAP),
        (_overlap, AnchorValidationReason.OVERLAP),
        (_reversed_normal, AnchorValidationReason.REVERSED_NORMAL),
    ],
)
def test_gap_overlap_and_reversed_normal_fail_with_named_reasons(
    mutation: Mutation, reason: AnchorValidationReason
) -> None:
    with pytest.raises(AnchorValidationError) as raised:
        validate_anchor_interfaces(mutation(), _connections())
    assert raised.value.reason is reason


def test_elevation_missing_anchor_and_wrong_owner_fail_with_named_reasons() -> None:
    elevated = _replace_anchor(
        "entry.step.door",
        StepAnchor(
            anchor_id="entry.step.door",
            owner_id="entry.a",
            position=_point(0.0, 1.0, 0.2),
            outward_normal=_point(0.0, 1.0, 0.0),
        ),
    )
    missing = _connections()[0].model_copy(
        update={"target_anchor_id": "missing.anchor"}
    )

    with pytest.raises(AnchorValidationError, match="ELEVATION_MISMATCH"):
        validate_anchor_interfaces(elevated, _connections())
    with pytest.raises(AnchorValidationError, match="MISSING_ANCHOR"):
        validate_anchor_interfaces(_anchors(), (missing,))
    with pytest.raises(AnchorValidationError, match="WRONG_OWNER"):
        validate_anchor_interfaces(_anchors(), _wrong_owner())


def test_anchor_contract_exposes_no_public_solid_modelling_api() -> None:
    source = (
        open("src/robot_cleaner/simulation/scene/infrastructure/anchors.py")
        .read()
        .lower()
    )

    assert "import genesis" not in source
    assert "brep" not in source
    assert "csg" not in source
