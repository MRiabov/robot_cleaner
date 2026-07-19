"""Submit development source to the shared GitHub/OVH/Hetzner execution queue."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from robot_cleaner.simulation.asset_store import R2Credentials, make_r2_client
from scripts.asset_store import credential_files
from scripts.developer_compute.contracts import (
    ExecutionProfile,
    JobOrigin,
    RemoteJobRequest,
)
from scripts.developer_compute.object_store import ImmutableObjectStore, StoredObject
from scripts.developer_compute.source_bundle import (
    create_source_bundle,
    extract_source_bundle,
)
from scripts.development_dispatch import validate_validation_command


class RemoteExecutionResult(BaseModel):
    """Small immutable result published even when the requested command fails."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: str = "remote-execution-result-v1"
    request_id: str
    exit_code: int
    started_at: datetime
    finished_at: datetime
    artifacts: tuple[StoredObject, ...] = ()


def execution_profile(command: Sequence[str]) -> ExecutionProfile:
    """Map allowlisted developer commands to explicit worker capabilities."""
    values = tuple(command)
    if values[:2] == ("just", "check"):
        return ExecutionProfile.LOCAL_CHECK
    if len(values) == 2 and values[0] == "just" and values[1].startswith("ml-cpu-"):
        return ExecutionProfile.ML_CPU
    if any("render" in value for value in values):
        return ExecutionProfile.RENDER
    if any("genesis" in value for value in values):
        return ExecutionProfile.GENESIS
    if values[:2] in {("just", "ci"), ("just", "test")}:
        return ExecutionProfile.GENESIS
    return ExecutionProfile.GENERAL_TESTS


def submit_remote_job(
    *,
    root: Path,
    command: Sequence[str],
    source_revision: str,
    source_dirty: bool,
    source_digest: str,
    workflow_ref: str,
    artifact_paths: tuple[str, ...] = (),
) -> tuple[RemoteJobRequest, int, RemoteExecutionResult]:
    """Publish a deterministic overlay, dispatch one workflow, and await completion."""
    _require_remote_revision(root, source_revision)
    request_id = f"dev-{datetime.now(tz=UTC):%y%m%d%H%M%S}-{uuid4().hex[:8]}"
    bundle_key: str | None = None
    bundle_digest: str | None = None
    with tempfile.TemporaryDirectory(prefix="robot-compute-dispatch-") as directory:
        if source_dirty:
            bundle = create_source_bundle(root, Path(directory) / "source.tar.gz")
            credentials = R2Credentials(_env_file=credential_files(root))
            client = make_r2_client(credentials)
            store = ImmutableObjectStore(
                client,
                _r2_bucket(root),
                prefix="developer-compute/v1",
            )
            published = store.publish_file(
                bundle.path,
                namespace="development-bundles",
                media_type="application/gzip",
            )
            bundle_key = published.object_key
            bundle_digest = published.sha256
        request = RemoteJobRequest(
            request_id=request_id,
            origin=JobOrigin.DEVELOPMENT,
            base_revision=source_revision,
            source_dirty=source_dirty,
            source_digest=source_digest,
            bundle_key=bundle_key,
            bundle_sha256=bundle_digest,
            profile=execution_profile(command),
            command=tuple(command),
            timeout_seconds=1800,
            artifact_prefix=f"development-results/{request_id}",
            artifact_paths=artifact_paths,
            created_at=datetime.now(tz=UTC),
        )
        subprocess.run(
            (
                "gh",
                "workflow",
                "run",
                "development-job.yml",
                "--ref",
                workflow_ref,
                "--field",
                f"request_id={request.request_id}",
                "--field",
                f"request={request.model_dump_json()}",
            ),
            cwd=root,
            check=True,
        )
        run_id = _find_workflow_run(root, request_id, workflow_ref)
        watched = subprocess.run(
            ("gh", "run", "watch", str(run_id), "--exit-status", "--interval", "5"),
            cwd=root,
            check=False,
        )
        result_directory = Path(directory) / "result"
        subprocess.run(
            (
                "gh",
                "run",
                "download",
                str(run_id),
                "--name",
                f"development-result-{request_id}",
                "--dir",
                str(result_directory),
            ),
            cwd=root,
            check=True,
        )
        result = RemoteExecutionResult.model_validate_json(
            (result_directory / "result.json").read_text(encoding="utf-8")
        )
        _restore_artifacts(root, result, credentials_file_root=root)
        if watched.returncode != 0 or result.exit_code != 0:
            raise subprocess.CalledProcessError(
                result.exit_code or watched.returncode,
                command,
            )
    return request, run_id, result


def execute_remote_job(root: Path, request: RemoteJobRequest) -> RemoteExecutionResult:
    """Restore one verified overlay and execute its already-validated argv."""
    started = datetime.now(tz=UTC)
    if request.source_dirty:
        credentials = R2Credentials()
        store = ImmutableObjectStore(
            make_r2_client(credentials),
            _r2_bucket(root),
            prefix="developer-compute/v1",
        )
        assert request.bundle_key is not None and request.bundle_sha256 is not None
        item = store.describe(
            object_key=request.bundle_key,
            expected_sha256=request.bundle_sha256,
            media_type="application/gzip",
        )
        with tempfile.TemporaryDirectory(prefix="robot-compute-source-") as directory:
            temporary = Path(directory)
            bundle = store.fetch(item, temporary / "source.tar.gz")
            overlay = temporary / "overlay"
            manifest = extract_source_bundle(bundle, overlay)
            if manifest.base_revision != request.base_revision:
                raise ValueError("REMOTE_JOB_BUNDLE_BASE_MISMATCH")
            subprocess.run(
                ("git", "apply", "--binary", str(overlay / "tracked.patch")),
                cwd=root,
                check=True,
            )
            source_root = overlay / "untracked"
            if source_root.exists():
                for source in sorted(source_root.rglob("*")):
                    if not source.is_file():
                        continue
                    destination = root / source.relative_to(source_root)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
    command = _validate_remote_command(request)
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            check=False,
            timeout=request.timeout_seconds,
        )
        exit_code = completed.returncode
    except subprocess.TimeoutExpired:
        exit_code = 124
    artifacts: list[StoredObject] = []
    if request.artifact_paths:
        credentials = R2Credentials()
        store = ImmutableObjectStore(
            make_r2_client(credentials),
            _r2_bucket(root),
            prefix="developer-compute/v1",
        )
        for relative in request.artifact_paths:
            source = root / relative
            if not source.exists():
                continue
            with tempfile.TemporaryDirectory(
                prefix="robot-compute-artifact-"
            ) as directory:
                archive = Path(directory) / "artifact.tar.gz"
                _archive_artifact(root, relative, archive)
                artifacts.append(
                    store.publish_file(
                        archive,
                        namespace="artifacts",
                        media_type="application/gzip",
                    )
                )
    return RemoteExecutionResult(
        request_id=request.request_id,
        exit_code=exit_code,
        started_at=started,
        finished_at=datetime.now(tz=UTC),
        artifacts=tuple(artifacts),
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--result", type=Path, required=True)
    arguments = parser.parse_args(argv)
    request = RemoteJobRequest.model_validate_json(arguments.request)
    root = Path.cwd().resolve()
    result = execute_remote_job(root, request)
    arguments.result.parent.mkdir(parents=True, exist_ok=True)
    arguments.result.write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    credentials = R2Credentials()
    ImmutableObjectStore(
        make_r2_client(credentials),
        _r2_bucket(root),
        prefix="developer-compute/v1",
    ).publish_file(
        arguments.result,
        namespace="results",
        media_type="application/json",
    )
    return result.exit_code


def _require_remote_revision(root: Path, revision: str) -> None:
    result = subprocess.run(
        ("git", "branch", "--remotes", "--contains", revision),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    if not result.stdout.strip():
        raise ValueError("DEVELOPMENT_DISPATCH_BASE_NOT_PUSHED")


def _find_workflow_run(root: Path, request_id: str, branch: str) -> int:
    for _ in range(15):
        result = subprocess.run(
            (
                "gh",
                "run",
                "list",
                "--workflow",
                "development-job.yml",
                "--branch",
                branch,
                "--limit",
                "20",
                "--json",
                "databaseId,displayTitle",
            ),
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        for item in json.loads(result.stdout):
            if request_id in item["displayTitle"]:
                return int(item["databaseId"])
        time.sleep(2)
    raise RuntimeError("DEVELOPMENT_DISPATCH_RUN_NOT_DISCOVERED")


def _r2_bucket(root: Path) -> str:
    override = os.environ.get("DEVELOPER_COMPUTE_R2_BUCKET")
    if override:
        return override
    config = json.loads(
        (root / "config/assets/r2-development-v1.json").read_text(encoding="utf-8")
    )
    return str(config["bucket"])


def _validate_remote_command(request: RemoteJobRequest) -> tuple[str, ...]:
    if request.profile is not ExecutionProfile.RENDER:
        return validate_validation_command(request.command)
    command = tuple(request.command)
    prefix = ("uv", "tool", "run", "--from", "rust-just==1.56.0", "just")
    if command[: len(prefix)] != prefix or len(command) <= len(prefix):
        raise ValueError("REMOTE_RENDER_COMMAND_INVALID")
    from scripts.render_dispatch import validate_render_recipe

    validate_render_recipe(command[len(prefix)])
    return command


def _archive_artifact(root: Path, relative: str, destination: Path) -> None:
    source = root / relative
    with tarfile.open(destination, "w:gz") as archive:
        archive.add(source, arcname=relative, recursive=True)


def _restore_artifacts(
    root: Path,
    result: RemoteExecutionResult,
    *,
    credentials_file_root: Path,
) -> None:
    if not result.artifacts:
        return
    credentials = R2Credentials(_env_file=credential_files(credentials_file_root))
    store = ImmutableObjectStore(
        make_r2_client(credentials),
        _r2_bucket(root),
        prefix="developer-compute/v1",
    )
    with tempfile.TemporaryDirectory(prefix="robot-compute-results-") as directory:
        temporary = Path(directory)
        for index, item in enumerate(result.artifacts):
            archive = store.fetch(item, temporary / f"artifact-{index}.tar.gz")
            with tarfile.open(archive, "r:gz") as payload:
                for member in payload.getmembers():
                    path = Path(member.name)
                    if (
                        path.is_absolute()
                        or ".." in path.parts
                        or member.issym()
                        or member.islnk()
                    ):
                        raise ValueError("REMOTE_JOB_ARTIFACT_ARCHIVE_INVALID")
                payload.extractall(root, filter="data")


if __name__ == "__main__":
    raise SystemExit(main())
