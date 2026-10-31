"""Real residential-source admission for M9 ENVF-1 development."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

import pytest

from robot_cleaner.simulation.infrastructure.openusd.residential_source import (
    write_development_residential_source,
)
from robot_cleaner.simulation.scene.infrastructure.assembly.generation import (
    ResidentialSceneGenerator,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    ResidentialEnvironmentSourceRejected,
    build_residential_registration_manifest,
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_factory import (
    EnvironmentFactoryRejectionCode,
    EnvironmentFactoryRequest,
    RegisteredEnvironmentFactory,
)
from robot_cleaner.simulation.scene.models import ResidentialSceneSpec

_PROFILE_ID = "dublin-raised-basement-terrace"


class BuilderMustNotRun:
    def build(
        self, request: EnvironmentFactoryRequest, resolved_spawn_candidate_id: str
    ) -> NoReturn:
        del request, resolved_spawn_candidate_id
        raise AssertionError("ENVF-1 validation must not initialize LOAD-1")


def _write_source(tmp_path: Path) -> tuple[Path, ResidentialSceneSpec]:
    scene = ResidentialSceneGenerator().generate(2, _PROFILE_ID)
    registration = write_development_residential_source(
        scene,
        tmp_path,
        renderer_revision="m8-o6-runtime-review-v2",
        terrain_revision="m8-o1-genesis-terrain-v10",
        backend_revision="genesis-1.2.2-cpu",
        sensor_rig_revision="m9-sensor-rig-development-v1",
    )
    return registration, scene


def test_o5_o6_source_derives_spawn_registration_and_admits_exact_bundle(
    tmp_path: Path,
) -> None:
    registration_path, scene = _write_source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    qualified_ids = tuple(
        candidate.candidate_id
        for candidate in scene.access_plan.spawn_candidates
        if candidate.qualified
    )

    assert source.registration.qualified_spawn_candidate_ids == qualified_ids
    assert (
        source.registration.default_spawn_candidate_id
        == scene.access_plan.default_spawn_candidate_id
    )
    factory = RegisteredEnvironmentFactory(
        registered_environments=(source.registration,),
        supported_revisions=(source.revisions,),
        adapter_builder=BuilderMustNotRun(),
    )
    request = EnvironmentFactoryRequest(
        request_id="m9-o5-o6-development-001",
        simulation_seed=scene.seed,
        artifacts=source.registration.artifacts,
        revisions=source.revisions,
    )

    validation = factory.validate(request)

    assert validation.accepted
    assert validation.resolved_spawn_candidate_id == qualified_ids[0]
    assert source.claim_boundary == "ARTIFACT_AND_SPAWN_ADMISSION_ONLY"


def test_serialized_spawn_addition_is_rejected_against_neutral_manifest(
    tmp_path: Path,
) -> None:
    registration_path, _ = _write_source(tmp_path)
    payload = json.loads(registration_path.read_text(encoding="utf-8"))
    payload["registration"]["qualified_spawn_candidate_ids"].append("spawn.fabricated")
    registration_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ResidentialEnvironmentSourceRejected) as raised:
        load_residential_registration_manifest(registration_path)

    assert tuple(item.code for item in raised.value.rejections) == (
        EnvironmentFactoryRejectionCode.SPAWN_SOURCE_MISMATCH,
    )


def test_neutral_manifest_revision_disagreement_fails_before_load_builder(
    tmp_path: Path,
) -> None:
    registration_path, _ = _write_source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    incompatible = source.revisions.model_copy(
        update={"robot_revision": "m3-incompatible-robot"}
    )

    with pytest.raises(ResidentialEnvironmentSourceRejected) as raised:
        build_residential_registration_manifest(
            source.registration.artifacts,
            incompatible,
        )

    assert tuple(item.code for item in raised.value.rejections) == (
        EnvironmentFactoryRejectionCode.UNSUPPORTED_REVISIONS,
    )
    assert "robot_revision" in raised.value.rejections[0].detail


def test_changed_neutral_manifest_bytes_invalidate_registration(tmp_path: Path) -> None:
    registration_path, _ = _write_source(tmp_path)
    source = load_residential_registration_manifest(registration_path)
    neutral_path = Path(source.registration.artifacts.neutral_manifest.location)
    neutral_path.write_text("{}", encoding="utf-8")

    with pytest.raises(ResidentialEnvironmentSourceRejected) as raised:
        load_residential_registration_manifest(registration_path)

    assert tuple(item.code for item in raised.value.rejections) == (
        EnvironmentFactoryRejectionCode.NEUTRAL_MANIFEST_NOT_REGISTERED,
    )


def test_registration_loader_imports_without_pxr_or_genesis() -> None:
    result = subprocess.run(
        (
            sys.executable,
            "-c",
            "import sys; import robot_cleaner.simulation.scene.infrastructure.registration_source; "
            "assert 'pxr' not in sys.modules; assert 'genesis' not in sys.modules",
        ),
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(Path("src").resolve())},
    )

    assert result.returncode == 0, result.stderr


def test_preparation_uses_exact_o1_runtime_specification() -> None:
    source = Path("scripts/environment/prepare_residential_source.py").read_text(
        encoding="utf-8"
    )

    assert "materialize_o1_runtime_specification(" in source
    assert "ResidentialSceneGenerator().generate(" not in source
