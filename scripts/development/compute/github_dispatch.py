"""Submit manual work to GitHub's authoritative shared Salad runner queue."""

from __future__ import annotations

import json
import shlex
import subprocess
import tarfile
import tempfile
import time
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Sequence

from robot_cleaner.simulation.assets.store import R2Credentials, make_r2_client
from scripts.assets.asset_store import credential_files
from scripts.development.compute.object_store import ImmutableObjectStore, r2_bucket
from scripts.development.compute.salad_source import create_salad_source_overlay


def dispatch(
    *,
    root: Path,
    request_id: str,
    command: Sequence[str],
    source_revision: str,
    source_dirty: bool,
    source_digest: str,
    artifact_path: str | None = None,
) -> int:
    """Upload only an optional delta, dispatch, wait, and restore one artifact."""
    client = None
    bucket = ""
    with tempfile.TemporaryDirectory(prefix="github-dispatch-") as directory:
        temporary = Path(directory)
        overlay_key = overlay_sha = overlay_url = ""
        if source_dirty:
            credentials = R2Credentials(_env_file=credential_files(root))
            client = make_r2_client(credentials)
            bucket = r2_bucket(root)
            store = ImmutableObjectStore(client, bucket)
            overlay = create_salad_source_overlay(
                root, source_revision, temporary / "source-overlay.tar.gz"
            )
            if overlay.manifest.source_digest != source_digest:
                raise RuntimeError("GITHUB_DISPATCH_SOURCE_CHANGED")
            stored = store.publish_file(
                overlay.path, namespace="salad-overlay", media_type="application/gzip"
            )
            overlay_key, overlay_sha = stored.object_key, stored.sha256
            overlay_url = client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": overlay_key},
                ExpiresIn=7200,
            )
        artifact_key = (
            f"developer-compute/v1/github-artifacts/{request_id}.tar.gz"
            if artifact_path
            else ""
        )
        artifact_url = ""
        if artifact_key:
            if client is None:
                credentials = R2Credentials(_env_file=credential_files(root))
                client = make_r2_client(credentials)
                bucket = r2_bucket(root)
            artifact_url = client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": bucket,
                    "Key": artifact_key,
                    "ContentType": "application/octet-stream",
                },
                ExpiresIn=7200,
            )
        fields = {
            "request_id": request_id,
            "command": shlex.join(command),
            "source_revision": source_revision,
            "overlay_key": overlay_key,
            "overlay_url": overlay_url,
            "overlay_sha256": overlay_sha,
            "artifact_path": artifact_path or "",
            "artifact_key": artifact_key,
            "artifact_url": artifact_url,
        }
        invocation = ["gh", "workflow", "run", "salad-manual.yml", "--ref", "main"]
        for key, value in fields.items():
            invocation.extend(("--field", f"{key}={value}"))
        subprocess.run(invocation, cwd=root, check=True, timeout=60)
        run_id = _find_run(root, request_id)
        result = subprocess.run(
            ("gh", "run", "watch", str(run_id), "--exit-status", "--interval", "5"),
            cwd=root,
            check=False,
            timeout=6000,
        )
        if artifact_path:
            if client is None:
                credentials = R2Credentials(_env_file=credential_files(root))
                client = make_r2_client(credentials)
                bucket = r2_bucket(root)
            subprocess.run(
                (
                    "gh",
                    "run",
                    "download",
                    str(run_id),
                    "--name",
                    f"development-{run_id}",
                    "--dir",
                    str(temporary),
                ),
                cwd=root,
                check=True,
                timeout=300,
            )
            evidence = json.loads(
                (temporary / "remote-artifact.json").read_text(encoding="utf-8")
            )
            archive = temporary / "result.tar.gz"
            client.download_file(bucket, artifact_key, str(archive))
            if (
                archive.stat().st_size != evidence["size_bytes"]
                or _sha(archive) != evidence["sha256"]
            ):
                raise RuntimeError("GITHUB_DISPATCH_ARTIFACT_MISMATCH")
            _extract(archive, root)
        if result.returncode:
            raise subprocess.CalledProcessError(result.returncode, result.args)
        return run_id


def _find_run(root: Path, request_id: str) -> int:
    deadline = time.monotonic() + 60
    title = f"Development {request_id}"
    while time.monotonic() < deadline:
        result = subprocess.run(
            (
                "gh",
                "run",
                "list",
                "--workflow",
                "salad-manual.yml",
                "--event",
                "workflow_dispatch",
                "--limit",
                "30",
                "--json",
                "databaseId,displayTitle",
            ),
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        for run in json.loads(result.stdout):
            if run["displayTitle"] == title:
                return int(run["databaseId"])
        time.sleep(2)
    raise TimeoutError("GITHUB_DISPATCH_RUN_NOT_FOUND")


def _extract(archive: Path, root: Path) -> None:
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream.getmembers():
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or member.issym()
                or member.islnk()
            ):
                raise ValueError("GITHUB_DISPATCH_ARTIFACT_PATH_INVALID")
        stream.extractall(root, filter="data")


def _sha(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
