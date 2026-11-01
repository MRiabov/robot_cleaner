"""Publish the scene artifacts of one generated residential scene as one closed M9 source."""

from __future__ import annotations

from pathlib import Path

from robot_cleaner.simulation.infrastructure.openusd.backyard_access import (
    export_o6_backyard_access_openusd_stage,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    USD_NATIVE_LOADER_REVISION,
    artifact_reference,
    write_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    ASSET_CLOSURE_SCHEMA_REVISION,
    OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION,
    USD_SIDECAR_SCHEMA_REVISION,
    write_asset_closure,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    SceneArtifacts,
    SceneRevisions,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

RESIDENTIAL_SOURCE_MANIFEST_NAME = "residential-scene.json"
RESIDENTIAL_SOURCE_OPENUSD_STAGE_NAME = "o6-backyard-access.usda"
RESIDENTIAL_SOURCE_SIDECAR_NAME = "o6-backyard-access.sidecar.json"
RESIDENTIAL_SOURCE_CLOSURE_NAME = "asset-closure.json"
RESIDENTIAL_REGISTRATION_NAME = "scene-registration.json"


def write_development_residential_source(
    scene: ResidentialSceneSpec,
    output_dir: Path,
    *,
    renderer_revision: str,
    terrain_revision: str,
    backend_revision: str,
    sensor_rig_revision: str,
) -> Path:
    """Write one O1--O6 development source through the final ENVF-1 contract.

    This publishes scene artifacts and spawn admission only. It does not accept the M8
    source, initialize a simulator, apply robot run state, or expose the job specification.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    neutral_path = output_dir / RESIDENTIAL_SOURCE_MANIFEST_NAME
    neutral_path.write_text(
        scene.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    sidecar = export_o6_backyard_access_openusd_stage(scene, output_dir)
    openusd_stage_path = output_dir / RESIDENTIAL_SOURCE_OPENUSD_STAGE_NAME
    sidecar_path = output_dir / RESIDENTIAL_SOURCE_SIDECAR_NAME
    closure_path = output_dir / RESIDENTIAL_SOURCE_CLOSURE_NAME
    closure = write_asset_closure(closure_path, ())
    artifacts = SceneArtifacts(
        neutral_manifest=artifact_reference(neutral_path, neutral_path.name),
        openusd_stage=artifact_reference(openusd_stage_path, openusd_stage_path.name),
        canonical_openusd_stage_inventory_digest=sidecar.openusd_stage_inventory_digest,
        openusd_stage_inventory_schema_revision=OPENUSD_STAGE_INVENTORY_SCHEMA_REVISION,
        sidecar=artifact_reference(sidecar_path, sidecar_path.name),
        sidecar_schema_revision=USD_SIDECAR_SCHEMA_REVISION,
        asset_closure=artifact_reference(closure_path, closure_path.name),
        asset_closure_schema_revision=ASSET_CLOSURE_SCHEMA_REVISION,
        resolver_context_digest=closure.resolver_context_digest,
        openusd_exporter_revision=sidecar.export_revision,
        usd_loader_revision=USD_NATIVE_LOADER_REVISION,
    )
    revisions = SceneRevisions(
        generator_revision=scene.generator_revision,
        asset_catalog_revision=scene.asset_catalog_revision,
        renderer_revision=renderer_revision,
        terrain_revision=terrain_revision,
        backend_revision=backend_revision,
        sensor_rig_revision=sensor_rig_revision,
        robot_revision=scene.access_plan.robot_revision,
        task_revision=scene.job_specification.task_revision,
    )
    registration_path = output_dir / RESIDENTIAL_REGISTRATION_NAME
    write_residential_registration_manifest(registration_path, artifacts, revisions)
    return registration_path
