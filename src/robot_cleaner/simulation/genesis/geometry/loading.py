"""M9 LOAD-1 fixture build behind the Genesis backend edge.

This deliberately consumes the accepted M8 P2 OpenUSD export and sidecar as-is.  It
does not select a qualified spawn, write the robot pose, repair geometry, or make
policy-visible observations; those responsibilities remain refused or belong to
later M9 batches.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
    validate_fixture_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneArtifacts,
)
from robot_cleaner.simulation.scene.models import InteractionRole


@dataclass(frozen=True)
class FixtureRuntimeBinding:
    """One stable M8 semantic member mapped to its accepted runtime locator."""

    semantic_id: str
    root_prim_path: str
    geometry_prim_path: str
    interaction_role: str
    runtime_locator: str
    runtime_entity_name: str
    runtime_entity_type: "FixtureRuntimeEntityType"


class FixtureRuntimeEntityType(StrEnum):
    """Genesis entity families admitted by the role-aware P2 fixture loader."""

    KINEMATIC = "KinematicEntity"
    RIGID = "RigidEntity"


@dataclass(frozen=True)
class FixtureLoadResult:
    """Inspectable LOAD-1 fixture result; the caller owns scene destruction."""

    scene: object
    bindings: tuple[FixtureRuntimeBinding, ...]


def load_registered_fixture_scene_artifacts(
    artifacts: SceneArtifacts,
) -> FixtureLoadResult:
    """Validate and build the kept P2/P4 fixture scene artifacts.

    The caller must have completed ENVF-1 registry admission first.  This
    step repeats only OpenUSD export/sidecar compatibility checks needed before
    Genesis initialization, then delegates all role-aware assembly to the
    accepted P2 loader without re-exporting or changing the OpenUSD export.
    """
    openusd_stage_path = Path(artifacts.openusd_stage.location)
    sidecar_path = Path(artifacts.sidecar.location)
    sidecar = UsdSidecar.model_validate_json(sidecar_path.read_text(encoding="utf-8"))
    if (
        sidecar.openusd_stage_inventory_digest
        != artifacts.canonical_openusd_stage_inventory_digest
    ):
        raise ValueError("LOAD_OPENUSD_STAGE_INVENTORY_MISMATCH")
    if sidecar.export_revision != artifacts.openusd_exporter_revision:
        raise ValueError("LOAD_EXPORTER_REVISION_MISMATCH")
    validate_fixture_openusd_stage(openusd_stage_path, sidecar)
    entities: dict[str, object] = {}
    scene, mapping = build_usd_fixture_scene(
        openusd_stage_path,
        sidecar,
        runtime_entities=entities,  # type: ignore[arg-type]
    )
    try:
        bindings = _validated_runtime_bindings(sidecar, mapping, entities)
    except BaseException:
        scene.destroy()  # type: ignore[attr-defined]
        raise
    return FixtureLoadResult(scene=scene, bindings=bindings)


def _validated_runtime_bindings(
    sidecar: UsdSidecar,
    mapping: dict[str, str],
    entities: dict[str, object],
) -> tuple[FixtureRuntimeBinding, ...]:
    """Refuse with a reason when Genesis runtime results diverge from the P2 sidecar."""
    expected_ids = {entry.semantic_id for entry in sidecar.entries}
    if set(mapping) != expected_ids:
        raise RuntimeError("LOAD_RUNTIME_MAPPING_SET_MISMATCH")
    if set(entities) != {*expected_ids, "m8.native.terrain"}:
        raise RuntimeError("LOAD_RUNTIME_ENTITY_SET_MISMATCH")
    bindings: list[FixtureRuntimeBinding] = []
    for entry in sidecar.entries:
        if mapping[entry.semantic_id] != entry.geometry_prim_path:
            raise RuntimeError(
                f"LOAD_RUNTIME_MAPPING_PATH_MISMATCH:{entry.semantic_id}"
            )
        entity = entities[entry.semantic_id]
        entity_name = getattr(entity, "name", None)
        if not isinstance(entity_name, str) or entity_name != entry.semantic_id:
            raise RuntimeError(f"LOAD_RUNTIME_ENTITY_NAME_MISMATCH:{entry.semantic_id}")
        actual_type = getattr(entity, "genesis_entity_type", type(entity).__name__)
        if not isinstance(actual_type, str):
            raise RuntimeError(
                f"LOAD_RUNTIME_ENTITY_KIND_MISMATCH:{entry.semantic_id}:unknown"
            )
        expected_type = (
            FixtureRuntimeEntityType.KINEMATIC
            if entry.interaction_role is InteractionRole.KINEMATIC_VISUAL
            else FixtureRuntimeEntityType.RIGID
        )
        if actual_type != expected_type.value:
            raise RuntimeError(
                "LOAD_RUNTIME_ENTITY_TYPE_MISMATCH:"
                f"{entry.semantic_id}:{expected_type.value}:{actual_type}"
            )
        bindings.append(
            FixtureRuntimeBinding(
                semantic_id=entry.semantic_id,
                root_prim_path=entry.prim_path,
                geometry_prim_path=entry.geometry_prim_path,
                interaction_role=entry.interaction_role.value,
                runtime_locator=entry.entity_locator,
                runtime_entity_name=entity_name,
                runtime_entity_type=expected_type,
            )
        )
    return tuple(bindings)
