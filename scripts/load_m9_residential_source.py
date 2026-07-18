#!/usr/bin/env python3
"""Materialize one admitted M9 residential development source in Genesis."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from robot_cleaner.simulation.artifact_contracts import canonical_json_sha256
from robot_cleaner.simulation.genesis.environment.loading import (
    load_registered_residential_bundle,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import (
    release_genesis_runtime,
)
from robot_cleaner.simulation.residential_source import (
    load_residential_registration_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    arguments = parser.parse_args()
    source = load_residential_registration_manifest(arguments.registration)
    spawn_id = source.registration.default_spawn_candidate_id
    started = perf_counter()
    result = load_registered_residential_bundle(arguments.registration, spawn_id)
    build_duration_s = perf_counter() - started
    try:
        binding_kind_counts = Counter(
            item.runtime_entity_kind for item in result.bindings
        )
        runtime_entities = {
            (item.runtime_entity_name, item.runtime_entity_kind)
            for item in result.bindings
        }
        runtime_kind_counts = Counter(kind for _, kind in runtime_entities)
        runtime_mapping_digest = canonical_json_sha256(
            [asdict(item) for item in result.bindings]
        )
        terrain_alias_count = sum(
            item.runtime_geometry_locator == result.terrain_entity_name
            for item in result.bindings
        )
        report = {
            "report_revision": "m9-load1-residential-development-v1",
            "claim_boundary": "ASSEMBLY_AND_INITIAL_RESET_STATE_ONLY",
            "registration": str(arguments.registration.resolve()),
            "registration_sha256": sha256(
                arguments.registration.read_bytes()
            ).hexdigest(),
            "artifact_bundle_digest": source.registration.artifacts.digest,
            "stage_inventory_digest": (
                source.registration.artifacts.canonical_stage_inventory_digest
            ),
            "runtime_mapping_digest": runtime_mapping_digest,
            "spawn_candidate_id": result.spawn_candidate_id,
            "initial_state_digest": result.initial_state_digest,
            "terrain_heightmap_digest": result.terrain_heightmap_digest,
            "terrain_entity_name": result.terrain_entity_name,
            "terrain_entity_count": 1,
            "terrain_alias_count": terrain_alias_count,
            "robot_entity_name": result.robot_entity_name,
            "robot_entity_kind": result.robot_entity_kind,
            "robot_entity_count": 1,
            "semantic_binding_count": len(result.bindings),
            "semantic_binding_kind_counts": dict(sorted(binding_kind_counts.items())),
            "static_aggregate_geometry_count": sum(
                "::geom::" in item.runtime_geometry_locator for item in result.bindings
            ),
            "unique_runtime_entity_count": len(runtime_entities),
            "runtime_entity_kind_counts": dict(sorted(runtime_kind_counts.items())),
            "build_duration_s": build_duration_s,
            "not_evaluated": [
                "settled support or contact",
                "route execution",
                "chassis or mast motion",
                "sensor observations",
                "policy behavior",
                "M8 or M9 acceptance",
            ],
        }
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        arguments.report.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(arguments.report)
    finally:
        result.scene.destroy()  # type: ignore[attr-defined]
        release_genesis_runtime()


if __name__ == "__main__":
    main()
