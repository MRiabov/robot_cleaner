"""Coordinate one CI tier through Salad's native queue."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

from scripts.development.compute.contracts import JobOrigin
from scripts.development.compute.salad_dispatch import SaladJobSpec, submit_salad_batch


def job_specs(
    tier: str,
    *,
    full: bool,
    shard_count: int,
    force_failure: bool,
) -> tuple[SaladJobSpec, ...]:
    """Build bounded, shell-free commands for one CI tier."""
    if force_failure:
        return (
            SaladJobSpec(
                command=("just", "salad-ci-forced-failure"),
                artifact_paths=("artifacts/ci",),
            ),
        )
    if tier == "quality":
        return (
            SaladJobSpec(
                command=("just", "salad-ci-quality"),
                artifact_paths=("artifacts/ci",),
            ),
        )
    if tier == "general" and full:
        return tuple(
            SaladJobSpec(
                command=(
                    "just",
                    "salad-ci-general-shard",
                    str(index),
                    str(shard_count),
                ),
                artifact_paths=("artifacts/ci",),
                requested_shards=shard_count,
            )
            for index in range(shard_count)
        )
    if tier == "general":
        return (
            SaladJobSpec(
                command=("just", "salad-ci-general-affected"),
                artifact_paths=("artifacts/ci",),
            ),
        )
    if tier == "environment-generation":
        return (
            SaladJobSpec(
                command=("just", "salad-ci-environment-generation"),
                artifact_paths=("artifacts/ci",),
            ),
        )
    if tier == "genesis":
        recipe = "salad-ci-genesis-full" if full else "salad-ci-genesis-affected"
        return (
            SaladJobSpec(
                command=("just", recipe),
                artifact_paths=("artifacts/ci",),
                timeout_seconds=3600,
            ),
        )
    raise ValueError("SALAD_CI_TIER_INVALID")


def run(
    root: Path,
    *,
    tier: str,
    full: bool,
    shard_count: int,
    origin: JobOrigin,
    force_failure: bool = False,
) -> int:
    """Submit all jobs before waiting, preserving fan-out on one coordinator."""
    revision = subprocess.run(
        ("git", "rev-parse", "HEAD"),
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    completed = submit_salad_batch(
        root=root,
        specs=job_specs(
            tier,
            full=full,
            shard_count=shard_count,
            force_failure=force_failure,
        ),
        source_revision=revision,
        source_dirty=False,
        source_digest=None,
        source_ref=os.environ.get("CI_SOURCE_REF"),
        origin=origin,
    )
    summary = [
        {
            "request_id": request.request_id,
            "job_id": job_id,
            "profile": request.profile,
            "status": result.status,
            "exit_code": result.exit_code,
            "failure_code": result.failure_code,
            "instance_id": result.salad_instance_id,
            "machine_id": result.salad_machine_id,
            "cpu_model": result.cpu_model,
            "peak_rss_bytes": result.peak_rss_bytes,
            "timings_seconds": result.timings_seconds,
        }
        for request, job_id, result in completed
    ]
    print(json.dumps(summary, indent=2, default=str))
    return 0 if all(item[2].exit_code == 0 for item in completed) else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "tier", choices=("quality", "general", "environment-generation", "genesis")
    )
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--shard-count", type=int, choices=(1, 2, 3, 4), default=4)
    parser.add_argument("--origin", choices=tuple(JobOrigin), required=True)
    parser.add_argument("--force-failure", action="store_true")
    arguments = parser.parse_args(argv)
    return run(
        Path.cwd().resolve(),
        tier=arguments.tier,
        full=arguments.full,
        shard_count=arguments.shard_count,
        origin=JobOrigin(arguments.origin),
        force_failure=arguments.force_failure,
    )


if __name__ == "__main__":
    raise SystemExit(main())
