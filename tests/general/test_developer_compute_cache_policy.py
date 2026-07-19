from __future__ import annotations

from datetime import UTC, datetime

from scripts.developer_compute.cache_policy import (
    authorize_cache_promotion,
    cache_compatible,
)
from scripts.developer_compute.contracts import CacheManifest, JobOrigin


def manifest(**updates: object) -> CacheManifest:
    fields: dict[str, object] = {
        "namespace": "compiled-code",
        "object_key": "developer-compute/v1/compiled-code/sha256/ab/value",
        "sha256": "a" * 64,
        "size_bytes": 42,
        "image_digest": "ubuntu-24.04-snapshot-1",
        "operating_system": "ubuntu-24.04",
        "architecture": "x86_64",
        "python_revision": "3.12.3",
        "lock_digest": "b" * 64,
        "compiler_revision": "gcc-13.3",
        "genesis_revision": "1.2.2",
        "quadrants_revision": "1.0.2",
        "numba_revision": "0.61.2",
        "cpu_features": ("avx", "avx2"),
        "source_digest": "c" * 64,
        "scene_format_digest": "d" * 64,
        "producer_revision": "e" * 40,
        "created_at": datetime.now(tz=UTC),
    }
    fields.update(updates)
    return CacheManifest.model_validate(fields)


def test_native_cache_requires_exact_cpu_and_toolchain_identity() -> None:
    required = manifest()

    assert cache_compatible(required, manifest()) == (True, "CACHE_COMPATIBLE")
    assert cache_compatible(required, manifest(cpu_features=("avx",))) == (
        False,
        "CACHE_CPU_FEATURES_MISMATCH",
    )
    assert cache_compatible(required, manifest(genesis_revision="1.3.0")) == (
        False,
        "CACHE_GENESIS_REVISION_MISMATCH",
    )


def test_pr_and_development_jobs_can_never_promote_shared_cache() -> None:
    for origin in (JobOrigin.DEVELOPMENT, JobOrigin.PULL_REQUEST):
        allowed, reason = authorize_cache_promotion(
            namespace="compiled-code",
            origin=origin,
            job_succeeded=True,
            cache_builder=True,
            authoritative_full_main=False,
        )
        assert allowed is False
        assert reason == "CACHE_UNTRUSTED_ORIGIN_READ_ONLY"


def test_test_selection_baseline_requires_successful_authoritative_full_main() -> None:
    rejected = authorize_cache_promotion(
        namespace="test-selection",
        origin=JobOrigin.MAIN,
        job_succeeded=True,
        cache_builder=False,
        authoritative_full_main=False,
    )
    accepted = authorize_cache_promotion(
        namespace="test-selection",
        origin=JobOrigin.SCHEDULED,
        job_succeeded=True,
        cache_builder=False,
        authoritative_full_main=True,
    )

    assert rejected == (False, "CACHE_TEST_BASELINE_REQUIRES_FULL_MAIN")
    assert accepted == (True, "CACHE_PROMOTION_AUTHORIZED")
