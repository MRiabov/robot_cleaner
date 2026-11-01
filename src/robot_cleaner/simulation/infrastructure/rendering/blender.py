"""Blender/Eevee implementation of the renderer-neutral offline lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from json import dumps
from pathlib import Path
from subprocess import CalledProcessError, CompletedProcess, TimeoutExpired, run
from time import perf_counter

from pydantic import ValidationError

from robot_cleaner.simulation.infrastructure.rendering.offline import (
    OfflineRenderRequest,
    OfflineRenderResult,
    PreparedRenderScene,
    RendererCapabilities,
    RenderFailureCode,
    RenderPass,
    RenderSampleFailure,
    RenderScenePackage,
    canonical_digest,
)

BLENDER_BACKEND_ID = "blender-eevee"
BLENDER_WORKER_RESULT_NAME = "worker-result.json"
BLENDER_WORKER_CONFIGURATION_NAME = "worker-configuration.json"
DEFAULT_RENDER_TIMEOUT_S = 7200.0


def blender_worker_path() -> Path:
    """Return the subprocess entry point shipped beside this renderer."""
    return Path(__file__).with_name("blender_worker.py")


class BlenderPrepareError(RuntimeError):
    """Preparation failed before a reusable backend scene existed."""


@dataclass(frozen=True)
class BlenderOfflineRenderer:
    """Stateless host adapter; all ``bpy`` work stays in a Blender subprocess."""

    blender_executable: Path
    cache_dir: Path
    worker_path: Path = field(default_factory=blender_worker_path)
    timeout_s: float = DEFAULT_RENDER_TIMEOUT_S

    @property
    def capabilities(self) -> RendererCapabilities:
        """Return the deliberately bounded initial backend API."""
        return RendererCapabilities(
            backend_id=BLENDER_BACKEND_ID,
            supported_profiles=(
                "development",
                "ci_fast",
                "review",
                "perception_eval",
            ),
            supported_passes=tuple(RenderPass),
            supports_frame_sequences=True,
            supports_content_cache=True,
            supports_persistent_worker=False,
        )

    def prepare(
        self, package: RenderScenePackage, work_dir: Path
    ) -> PreparedRenderScene:
        """Verify, import, optimize, and cache one never-overwritten OpenUSD package."""
        started = perf_counter()
        _verify_package_files(package)
        blender_version = self._blender_version()
        worker_sha256 = _sha256(self.worker_path)
        cache_key = canonical_digest(
            {
                "backend_id": BLENDER_BACKEND_ID,
                "blender_version": blender_version,
                "worker_sha256": worker_sha256,
                "package_digest": package.package_digest,
            }
        )
        cache_path = (self.cache_dir / f"{cache_key}.blend").resolve()
        prepared_data = {
            "prepared_scene_id": cache_key,
            "package_digest": package.package_digest,
            "cache_key": cache_key,
            "cache_path": cache_path,
            "backend_id": BLENDER_BACKEND_ID,
            "backend_version": blender_version,
            "worker_revision": worker_sha256,
        }
        metadata_path = cache_path.with_suffix(".json")
        if cache_path.is_file() and metadata_path.is_file():
            try:
                cached = PreparedRenderScene.model_validate_json(
                    metadata_path.read_text(encoding="utf-8")
                )
            except (OSError, ValidationError):
                cached = None
            if cached is not None and (
                cached.prepared_scene_id == cache_key
                and cached.package_digest == package.package_digest
                and cached.cache_path == cache_path
                and cached.backend_version == blender_version
                and cached.worker_revision == worker_sha256
            ):
                return cached.model_copy(
                    update={
                        "cache_hit": True,
                        "timings_s": {
                            "host_cache_lookup_s": perf_counter() - started,
                        },
                    }
                )

        work_dir = work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        result_path = work_dir / BLENDER_WORKER_RESULT_NAME
        configuration_path = work_dir / BLENDER_WORKER_CONFIGURATION_NAME
        configuration = {
            "mode": "prepare",
            "package": package.model_dump(mode="json"),
            "prepared": {
                **prepared_data,
                "cache_path": str(prepared_data["cache_path"]),
            },
            "result_path": str(result_path),
            "host_invoked_at_s": perf_counter(),
        }
        _write_json(configuration_path, configuration)
        try:
            completed = self._invoke(configuration_path)
        except TimeoutExpired as error:
            raise BlenderPrepareError("BLENDER_PREPARE_TIMEOUT") from error
        except CalledProcessError as error:
            raise BlenderPrepareError(_process_failure("BLENDER_PREPARE_FAILED", error))
        if not result_path.is_file():
            raise BlenderPrepareError(
                _missing_result("BLENDER_PREPARE_RESULT_MISSING", completed)
            )
        try:
            prepared = PreparedRenderScene.model_validate_json(
                result_path.read_text(encoding="utf-8")
            )
        except (OSError, ValidationError) as error:
            raise BlenderPrepareError("BLENDER_PREPARE_RESULT_INVALID") from error
        if (
            prepared.prepared_scene_id != cache_key
            or prepared.package_digest != package.package_digest
            or prepared.backend_version != blender_version
            or prepared.worker_revision != worker_sha256
            or prepared.cache_hit
            or prepared.cache_path != cache_path
            or not cache_path.is_file()
        ):
            raise BlenderPrepareError("BLENDER_PREPARE_RESULT_IDENTITY_MISMATCH")
        _write_json(metadata_path, prepared.model_dump(mode="json"))
        return prepared

    def render(
        self, prepared: PreparedRenderScene, request: OfflineRenderRequest
    ) -> OfflineRenderResult:
        """Render all requested samples or account for every one as failed."""
        if (
            request.prepared_scene_id != prepared.prepared_scene_id
            or request.package_digest != prepared.package_digest
        ):
            raise ValueError("BLENDER_RENDER_PREPARED_SCENE_MISMATCH")
        if not prepared.cache_path.is_file():
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.CACHE_MISSING,
                "prepared Blender cache is missing",
            )
        unsupported = set(request.passes) - set(self.capabilities.supported_passes)
        if unsupported:
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.SAMPLE_UNSUPPORTED,
                "unsupported passes: " + ",".join(sorted(unsupported)),
            )

        request.output_dir.mkdir(parents=True, exist_ok=True)
        worker_dir = request.output_dir / ".blender-worker"
        worker_dir.mkdir(parents=True, exist_ok=True)
        result_path = worker_dir / BLENDER_WORKER_RESULT_NAME
        configuration_path = worker_dir / BLENDER_WORKER_CONFIGURATION_NAME
        configuration = {
            "mode": "render",
            "prepared": prepared.model_dump(mode="json"),
            "request": request.model_dump(mode="json"),
            "result_path": str(result_path.resolve()),
            "host_invoked_at_s": perf_counter(),
        }
        _write_json(configuration_path, configuration)
        started = perf_counter()
        try:
            completed = self._invoke(configuration_path)
        except TimeoutExpired:
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.TIMEOUT,
                "Blender render worker timed out",
                elapsed_s=perf_counter() - started,
            )
        except CalledProcessError as error:
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.BACKEND_EXECUTION_FAILED,
                _process_failure("BLENDER_RENDER_FAILED", error),
                elapsed_s=perf_counter() - started,
            )
        if not result_path.is_file():
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.BACKEND_RESULT_INVALID,
                _missing_result("BLENDER_RENDER_RESULT_MISSING", completed),
                elapsed_s=perf_counter() - started,
            )
        try:
            result = OfflineRenderResult.model_validate_json(
                result_path.read_text(encoding="utf-8")
            )
            _validate_result_identity(prepared, request, result)
            _validate_output_paths(request, result)
        except (OSError, ValueError) as error:
            return _failed_result(
                prepared,
                request,
                RenderFailureCode.BACKEND_RESULT_INVALID,
                f"invalid Blender result: {error}",
                elapsed_s=perf_counter() - started,
            )
        return result

    def release(self, prepared: PreparedRenderScene) -> None:
        """Release transient caches; this backend has no persistent process."""
        if prepared.backend_id != BLENDER_BACKEND_ID:
            raise ValueError("BLENDER_RELEASE_BACKEND_MISMATCH")

    def _blender_version(self) -> str:
        completed = run(
            (str(self.blender_executable), "--version"),
            check=True,
            capture_output=True,
            text=True,
            timeout=min(self.timeout_s, 30.0),
        )
        first_line = completed.stdout.splitlines()
        if not first_line:
            raise BlenderPrepareError("BLENDER_VERSION_MISSING")
        return first_line[0].strip()

    def _invoke(self, configuration_path: Path) -> CompletedProcess[str]:
        return run(
            (
                str(self.blender_executable),
                "--background",
                "--factory-startup",
                "--python",
                str(self.worker_path.resolve()),
                "--",
                "--configuration",
                str(configuration_path.resolve()),
            ),
            check=True,
            capture_output=True,
            text=True,
            timeout=self.timeout_s,
        )


def _verify_package_files(package: RenderScenePackage) -> None:
    artifacts = (
        package.openusd_stage,
        package.sidecar,
        package.lighting.sky_map,
        *(package.source_artifacts),
        *(package.presentation_layers),
        *((package.asset_closure,) if package.asset_closure is not None else ()),
        *(
            scene_artifact
            for material in package.materials
            for scene_artifact in material.textures.values()
        ),
    )
    for scene_artifact in artifacts:
        if not scene_artifact.path.is_file():
            raise BlenderPrepareError(
                f"RENDER_PACKAGE_ARTIFACT_MISSING:{scene_artifact.artifact_reference_id}"
            )
        if _sha256(scene_artifact.path) != scene_artifact.sha256:
            raise BlenderPrepareError(
                f"RENDER_PACKAGE_ARTIFACT_MISMATCH:{scene_artifact.artifact_reference_id}"
            )


def _validate_result_identity(
    prepared: PreparedRenderScene,
    request: OfflineRenderRequest,
    result: OfflineRenderResult,
) -> None:
    if (
        result.request_id != request.request_id
        or result.package_digest != request.package_digest
        or result.prepared_scene_id != prepared.prepared_scene_id
        or result.backend_id != prepared.backend_id
        or result.backend_version != prepared.backend_version
        or result.worker_revision != prepared.worker_revision
        or result.requested_sample_ids
        != tuple(sample.sample_id for sample in request.samples)
        or result.requested_passes != request.passes
    ):
        raise ValueError("BLENDER_RENDER_RESULT_IDENTITY_MISMATCH")
    expected_cameras = {item.camera_id: item.matrix_world for item in request.cameras}
    expected_samples = {item.sample_id: item for item in request.samples}
    for success in result.successes:
        sample = expected_samples[success.sample_id]
        if (
            success.camera_id != sample.camera_id
            or success.frame_id != sample.frame_id
            or max(
                abs(left - right)
                for left, right in zip(
                    success.camera_world_frame_matrix,
                    expected_cameras[sample.camera_id],
                    strict=True,
                )
            )
            > 1e-6
        ):
            raise ValueError("BLENDER_RENDER_CAMERA_IDENTITY_MISMATCH")


def _validate_output_paths(
    request: OfflineRenderRequest, result: OfflineRenderResult
) -> None:
    root = request.output_dir.resolve()
    for success in result.successes:
        for scene_artifact in success.artifacts:
            path = scene_artifact.path.resolve()
            if not path.is_relative_to(root):
                raise ValueError("BLENDER_RENDER_OUTPUT_ESCAPES_REQUEST")
            if not path.is_file() or _sha256(path) != scene_artifact.sha256:
                raise ValueError("BLENDER_RENDER_OUTPUT_MISMATCH")


def _failed_result(
    prepared: PreparedRenderScene,
    request: OfflineRenderRequest,
    code: RenderFailureCode,
    detail: str,
    *,
    elapsed_s: float = 0.0,
) -> OfflineRenderResult:
    return OfflineRenderResult(
        request_id=request.request_id,
        package_digest=request.package_digest,
        prepared_scene_id=prepared.prepared_scene_id,
        backend_id=prepared.backend_id,
        backend_version=prepared.backend_version,
        worker_revision=prepared.worker_revision,
        requested_sample_ids=tuple(item.sample_id for item in request.samples),
        requested_passes=request.passes,
        successes=(),
        failures=tuple(
            RenderSampleFailure(
                sample_id=item.sample_id,
                code=code,
                detail=detail[-8000:] or code.value,
            )
            for item in request.samples
        ),
        timings_s={"host_failure_s": max(0.0, elapsed_s)},
        counts={},
        peak_rss_bytes=0,
    )


def _process_failure(prefix: str, error: CalledProcessError) -> str:
    detail = "\n".join((error.stdout or "", error.stderr or ""))[-7800:]
    return f"{prefix}:{error.returncode}\n{detail}"


def _missing_result(prefix: str, completed: CompletedProcess[str]) -> str:
    detail = "\n".join((completed.stdout, completed.stderr))[-7800:]
    return f"{prefix}\n{detail}"


def _write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        dumps(value, allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
