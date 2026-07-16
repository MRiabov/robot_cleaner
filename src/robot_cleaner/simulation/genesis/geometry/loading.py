"""M9 LOAD-1 fixture materialization behind the Genesis adapter boundary.

This deliberately consumes the accepted M8 P2 stage and sidecar as-is.  It
does not select a qualified spawn, write robot state, repair geometry, or make
policy-visible observations; those responsibilities remain blocked or belong to
later M9 batches.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from robot_cleaner.simulation.factory import EnvironmentArtifactBundle
from robot_cleaner.simulation.genesis.geometry.openusd import build_usd_fixture_scene
from robot_cleaner.simulation.openusd.stage import (
    UsdStageSidecar,
    validate_fixture_stage,
)


@dataclass(frozen=True)
class FixtureRuntimeBinding:
    """One stable M8 semantic member mapped to its accepted runtime locator."""

    semantic_id: str
    root_prim_path: str
    geometry_prim_path: str
    interaction_role: str
    runtime_locator: str


@dataclass(frozen=True)
class FixtureLoadResult:
    """Inspectable LOAD-1 fixture result; the caller owns scene destruction."""

    scene: object
    bindings: tuple[FixtureRuntimeBinding, ...]


def load_registered_fixture_bundle(
    artifacts: EnvironmentArtifactBundle,
) -> FixtureLoadResult:
    """Validate and materialize one immutable P2/P4 fixture bundle.

    The caller must have completed ENVF-1 registry admission first.  This
    boundary repeats only stage/sidecar compatibility checks needed before
    Genesis initialization, then delegates all role-aware assembly to the
    accepted P2 loader without re-exporting or changing the stage.
    """
    stage_path = Path(artifacts.openusd_stage.location)
    sidecar_path = Path(artifacts.sidecar.location)
    sidecar = UsdStageSidecar.model_validate_json(
        sidecar_path.read_text(encoding="utf-8")
    )
    if sidecar.stage_inventory_digest != artifacts.canonical_stage_inventory_digest:
        raise ValueError("LOAD_STAGE_INVENTORY_MISMATCH")
    if sidecar.export_revision != artifacts.openusd_exporter_revision:
        raise ValueError("LOAD_EXPORTER_REVISION_MISMATCH")
    validate_fixture_stage(stage_path, sidecar)
    entities: dict[str, object] = {}
    scene, mapping = build_usd_fixture_scene(
        stage_path,
        sidecar,
        runtime_entities=entities,  # type: ignore[arg-type]
    )
    bindings = tuple(
        FixtureRuntimeBinding(
            semantic_id=entry.semantic_id,
            root_prim_path=entry.prim_path,
            geometry_prim_path=mapping[entry.semantic_id],
            interaction_role=entry.interaction_role.value,
            runtime_locator=entry.genesis_locator,
        )
        for entry in sidecar.entries
    )
    if len({item.semantic_id for item in bindings}) != len(bindings):
        scene.destroy()  # type: ignore[attr-defined]
        raise RuntimeError("LOAD_RUNTIME_MAPPING_COLLISION")
    return FixtureLoadResult(scene=scene, bindings=bindings)
