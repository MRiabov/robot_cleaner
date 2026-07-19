"""Immutable R2 cache compatibility and trusted-promotion policy."""

from __future__ import annotations

from scripts.developer_compute.contracts import CacheManifest, JobOrigin

CACHE_NAMESPACES = frozenset(
    {
        "dependencies",
        "compiled-code",
        "genesis",
        "quadrants",
        "numba",
        "scene-materialization",
        "test-selection",
        "model-data",
        "results",
    }
)


def cache_compatible(
    required: CacheManifest, candidate: CacheManifest
) -> tuple[bool, str]:
    """Require exact build, CPU, source, and format identities before reuse."""
    if required.namespace != candidate.namespace:
        return False, "CACHE_NAMESPACE_MISMATCH"
    fields = (
        "image_digest",
        "operating_system",
        "architecture",
        "python_revision",
        "lock_digest",
        "compiler_revision",
        "genesis_revision",
        "quadrants_revision",
        "numba_revision",
        "cpu_features",
        "source_digest",
        "scene_format_digest",
    )
    for field in fields:
        if getattr(required, field) != getattr(candidate, field):
            return False, f"CACHE_{field.upper()}_MISMATCH"
    return True, "CACHE_COMPATIBLE"


def authorize_cache_promotion(
    *,
    namespace: str,
    origin: JobOrigin,
    job_succeeded: bool,
    cache_builder: bool,
    authoritative_full_main: bool,
) -> tuple[bool, str]:
    """Keep PR/development jobs read-only and baseline publication authoritative."""
    if namespace not in CACHE_NAMESPACES:
        return False, "CACHE_NAMESPACE_UNKNOWN"
    if not job_succeeded:
        return False, "CACHE_PRODUCER_FAILED"
    if origin in {JobOrigin.DEVELOPMENT, JobOrigin.PULL_REQUEST}:
        return False, "CACHE_UNTRUSTED_ORIGIN_READ_ONLY"
    if namespace == "test-selection" and not authoritative_full_main:
        return False, "CACHE_TEST_BASELINE_REQUIRES_FULL_MAIN"
    if (
        namespace
        in {
            "dependencies",
            "compiled-code",
            "genesis",
            "quadrants",
            "numba",
        }
        and not cache_builder
    ):
        return False, "CACHE_PROMOTION_REQUIRES_BUILDER"
    return True, "CACHE_PROMOTION_AUTHORIZED"
