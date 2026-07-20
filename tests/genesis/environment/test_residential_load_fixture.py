"""Fixture-only LOAD-1 admission-to-materialization tests."""

from hashlib import sha256
from pathlib import Path
from typing import Never, cast

import pytest

from robot_cleaner.simulation.environment.factory import (
    ArtifactReference,
    EnvironmentArtifactBundle,
    FilesystemArtifactVerifier,
)
from robot_cleaner.simulation.evaluation.artifact_contracts import (
    ASSET_CLOSURE_SCHEMA_REVISION,
    USD_SIDECAR_SCHEMA_REVISION,
    USD_STAGE_INVENTORY_SCHEMA_REVISION,
    write_asset_closure,
)
from robot_cleaner.simulation.genesis.geometry import loading
from robot_cleaner.simulation.openusd.stage import export_fixture_stage


def _runtime_entity(kind: str, name: str) -> object:
    entity = type(kind, (), {})()
    setattr(entity, "name", name)
    return entity


def _record_fixture_entities(sidecar: object, target: dict[str, object]) -> None:
    entries = getattr(sidecar, "entries")
    target["m8.native.terrain"] = _runtime_entity("RigidEntity", "m8.native.terrain")
    for entry in entries:
        kind = (
            "KinematicEntity"
            if entry.interaction_role.value == "KINEMATIC_VISUAL"
            else "RigidEntity"
        )
        target[entry.semantic_id] = _runtime_entity(kind, entry.semantic_id)


def _reference(path: Path) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=path.name,
        location=str(path),
        sha256=sha256(path.read_bytes()).hexdigest(),
    )


def _artifacts(tmp_path: Path) -> EnvironmentArtifactBundle:
    sidecar = export_fixture_stage(tmp_path)
    manifest = tmp_path / "manifest.json"
    closure = tmp_path / "closure.json"
    manifest.write_text("{}", encoding="utf-8")
    closure_value = write_asset_closure(closure, ())
    return EnvironmentArtifactBundle(
        neutral_manifest=_reference(manifest),
        openusd_stage=_reference(tmp_path / "p1-fixture.usda"),
        canonical_stage_inventory_digest=sidecar.stage_inventory_digest,
        stage_inventory_schema_revision=USD_STAGE_INVENTORY_SCHEMA_REVISION,
        sidecar=_reference(tmp_path / "p1-fixture.sidecar.json"),
        sidecar_schema_revision=USD_SIDECAR_SCHEMA_REVISION,
        asset_closure=_reference(closure),
        asset_closure_schema_revision=ASSET_CLOSURE_SCHEMA_REVISION,
        resolver_context_digest=closure_value.resolver_context_digest,
        openusd_exporter_revision=sidecar.export_revision,
        usd_loader_revision="m8-p2-fixture-loader",
    )


def test_envf_admits_the_exact_p2_export_contract_without_pxr_parsing(
    tmp_path: Path,
) -> None:
    """ENVF validates P2 metadata and closure before LOAD performs USD inspection."""
    artifacts = _artifacts(tmp_path)

    assert FilesystemArtifactVerifier().verify(artifacts) == ()


def test_load_binds_each_accepted_sidecar_member_without_reexport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts = _artifacts(tmp_path)
    destroyed = False

    class Scene:
        def destroy(self) -> None:
            nonlocal destroyed
            destroyed = True

    def build(
        stage: Path, sidecar: object, **kwargs: object
    ) -> tuple[Scene, dict[str, str]]:
        assert stage == Path(artifacts.openusd_stage.location)
        entries = getattr(sidecar, "entries")
        _record_fixture_entities(
            sidecar, cast(dict[str, object], kwargs["runtime_entities"])
        )
        return Scene(), {
            entry.semantic_id: entry.geometry_prim_path for entry in entries
        }

    monkeypatch.setattr(loading, "build_usd_fixture_scene", build)
    result = loading.load_registered_fixture_bundle(artifacts)
    sidecar = loading.UsdStageSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    assert [item.semantic_id for item in result.bindings] == [
        entry.semantic_id for entry in sidecar.entries
    ]
    assert [item.runtime_locator for item in result.bindings] == [
        entry.genesis_locator for entry in sidecar.entries
    ]
    assert [item.runtime_entity_name for item in result.bindings] == [
        entry.semantic_id for entry in sidecar.entries
    ]
    assert {item.runtime_entity_kind.value for item in result.bindings} == {
        "KinematicEntity",
        "RigidEntity",
    }
    assert not destroyed


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("mapping-set", "LOAD_RUNTIME_MAPPING_SET_MISMATCH"),
        ("mapping-path", "LOAD_RUNTIME_MAPPING_PATH_MISMATCH"),
        ("entity-set", "LOAD_RUNTIME_ENTITY_SET_MISMATCH"),
        ("entity-name", "LOAD_RUNTIME_ENTITY_NAME_MISMATCH"),
        ("entity-kind", "LOAD_RUNTIME_ENTITY_KIND_MISMATCH"),
    ),
)
def test_load_destroys_scene_after_runtime_mapping_divergence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
    reason: str,
) -> None:
    artifacts = _artifacts(tmp_path)
    destroyed = False

    class Scene:
        def destroy(self) -> None:
            nonlocal destroyed
            destroyed = True

    def build(
        _stage: Path, sidecar: object, **kwargs: object
    ) -> tuple[Scene, dict[str, str]]:
        entries = getattr(sidecar, "entries")
        mapping = {entry.semantic_id: entry.geometry_prim_path for entry in entries}
        entities = cast(dict[str, object], kwargs["runtime_entities"])
        _record_fixture_entities(sidecar, entities)
        first = entries[0]
        if mutation == "mapping-set":
            mapping.pop(first.semantic_id)
        elif mutation == "mapping-path":
            mapping[first.semantic_id] = "/M8/wrong"
        elif mutation == "entity-set":
            entities.pop(first.semantic_id)
        elif mutation == "entity-name":
            entities[first.semantic_id] = _runtime_entity("RigidEntity", "wrong")
        else:
            expected = entities[first.semantic_id]
            wrong_kind = (
                "RigidEntity"
                if type(expected).__name__ == "KinematicEntity"
                else "KinematicEntity"
            )
            entities[first.semantic_id] = _runtime_entity(wrong_kind, first.semantic_id)
        return Scene(), mapping

    monkeypatch.setattr(loading, "build_usd_fixture_scene", build)

    with pytest.raises(RuntimeError, match=reason):
        loading.load_registered_fixture_bundle(artifacts)

    assert destroyed


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    (
        ("canonical_stage_inventory_digest", "0" * 64, "LOAD_STAGE_INVENTORY_MISMATCH"),
        ("openusd_exporter_revision", "wrong", "LOAD_EXPORTER_REVISION_MISMATCH"),
    ),
)
def test_load_rejects_inventory_or_exporter_before_genesis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: str, reason: str
) -> None:
    artifacts = _artifacts(tmp_path).model_copy(update={field: value})

    def builder_must_not_run(*args: object, **kwargs: object) -> Never:
        del args, kwargs
        pytest.fail("Genesis builder called")

    monkeypatch.setattr(
        loading,
        "build_usd_fixture_scene",
        builder_must_not_run,
    )
    with pytest.raises(ValueError, match=reason):
        loading.load_registered_fixture_bundle(artifacts)


@pytest.mark.genesis
@pytest.mark.genesis_qualification(
    reason="LOAD entity-family proof requires an independent role-aware scene"
)
def test_load_observes_actual_genesis_entity_kinds_for_every_p2_sidecar_member(
    tmp_path: Path,
) -> None:
    result = loading.load_registered_fixture_bundle(_artifacts(tmp_path))
    try:
        assert len(result.bindings) == 5
        assert {item.runtime_entity_kind.value for item in result.bindings} == {
            "KinematicEntity",
            "RigidEntity",
        }
        assert all(
            item.runtime_entity_name == item.semantic_id for item in result.bindings
        )
    finally:
        result.scene.destroy()  # type: ignore[attr-defined]
