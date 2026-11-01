#!/usr/bin/env python3
"""Measure one explicit static-collider subset at the M9 reset gate."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from math import hypot
from pathlib import Path

from robot_cleaner.simulation.genesis.environment.loading import (
    bind_loaded_residential_reset_ablation,
    load_registered_residential_reset_ablation,
)
from robot_cleaner.simulation.genesis.environment.review.spawn_qualification import (
    reset_neighborhood_objects,
)
from robot_cleaner.simulation.genesis.runtime.lifecycle import release_genesis_runtime
from robot_cleaner.simulation.infrastructure.openusd.openusd_stage import (
    UsdSidecar,
)
from robot_cleaner.simulation.infrastructure.openusd.street_base import (
    O1_NATIVE_TERRAIN_REGION_IDS,
)
from robot_cleaner.simulation.scene.infrastructure.registration_source import (
    load_residential_registration_manifest,
)
from robot_cleaner.simulation.scene.infrastructure.scene_artifacts_contracts import (
    canonical_json_sha256,
)
from robot_cleaner.simulation.scene.models import InteractionRole, ResidentialSceneSpec

_MAXIMUM_PLANAR_SPEED_M_S = 0.02
_MAXIMUM_ANGULAR_SPEED_RAD_S = 0.05


@dataclass(frozen=True)
class ResetAblationSelection:
    """One repeatable prefix comparison against the O5 neighborhood."""

    mode: str
    policy_qualification_neighborhood_ids: tuple[str, ...]
    missing_neighborhood_ids: tuple[str, ...]
    additional_ids: tuple[str, ...]
    selected_ids: tuple[str, ...]
    additional_prefix_count: int


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument(
        "--mode",
        choices=("terrain", "neighborhood", "prefix", "full"),
        required=True,
    )
    parser.add_argument("--additional-prefix-count", type=int)
    arguments = parser.parse_args()
    source = load_residential_registration_manifest(arguments.registration)
    artifacts = source.registration.artifacts
    specification = ResidentialSceneSpec.model_validate_json(
        Path(artifacts.neutral_manifest.location).read_text(encoding="utf-8")
    )
    sidecar = UsdSidecar.model_validate_json(
        Path(artifacts.sidecar.location).read_text(encoding="utf-8")
    )
    candidate = next(
        item
        for item in specification.access_plan.spawn_candidates
        if item.candidate_id == source.registration.default_spawn_candidate_id
    )
    terrain_ids = O1_NATIVE_TERRAIN_REGION_IDS.intersection(
        entry.semantic_id for entry in sidecar.entries
    )
    static_ids = tuple(
        entry.semantic_id
        for entry in sidecar.entries
        if entry.interaction_role is InteractionRole.STATIC_COLLIDABLE
        and entry.semantic_id not in terrain_ids
    )
    neighborhood_scene_object_ids = tuple(
        item.semantic_id
        for item in reset_neighborhood_objects(specification, candidate)
    )
    selection = select_reset_ablation_members(
        static_ids,
        neighborhood_scene_object_ids,
        mode=arguments.mode,
        additional_prefix_count=arguments.additional_prefix_count,
    )
    loaded = load_registered_residential_reset_ablation(
        arguments.registration,
        candidate.candidate_id,
        selected_static_collidable_ids=frozenset(selection.selected_ids),
    )
    simulator_backend = bind_loaded_residential_reset_ablation(loaded)
    try:
        runtime_snapshot = simulator_backend.reset(loaded.seed)
        planar_speed_m_s = hypot(*runtime_snapshot.chassis_velocity[:2])
        angular_speed_rad_s = hypot(*runtime_snapshot.chassis_velocity[3:])
        stationary_pass = (
            planar_speed_m_s <= _MAXIMUM_PLANAR_SPEED_M_S
            and angular_speed_rad_s <= _MAXIMUM_ANGULAR_SPEED_RAD_S
        )
        report = {
            "report_revision": "m9-load1-reset-ablation-v1",
            "outcome": "OBSERVED",
            "claim_limits": "DIAGNOSTIC_PARTIAL_COLLIDER_RESET_ONLY",
            "mode": selection.mode,
            "scene_artifacts_digest": artifacts.digest,
            "spawn_candidate_id": candidate.candidate_id,
            "policy_qualification_neighborhood_ids": (
                selection.policy_qualification_neighborhood_ids
            ),
            "policy_qualification_neighborhood_count": len(
                selection.policy_qualification_neighborhood_ids
            ),
            "missing_neighborhood_ids": selection.missing_neighborhood_ids,
            "missing_neighborhood_count": len(selection.missing_neighborhood_ids),
            "additional_static_collidable_count": len(selection.additional_ids),
            "additional_prefix_count": selection.additional_prefix_count,
            "additional_prefix_terminal_id": (
                selection.additional_ids[selection.additional_prefix_count - 1]
                if selection.additional_prefix_count
                else None
            ),
            "selected_static_collidable_ids": selection.selected_ids,
            "selected_static_collidable_digest": canonical_json_sha256(
                selection.selected_ids
            ),
            "selected_static_collidable_count": len(selection.selected_ids),
            "initial_planar_speed_m_s": planar_speed_m_s,
            "initial_angular_speed_rad_s": angular_speed_rad_s,
            "stationary_pass": stationary_pass,
            "reset_thresholds": {
                "maximum_planar_speed_m_s": _MAXIMUM_PLANAR_SPEED_M_S,
                "maximum_angular_speed_rad_s": _MAXIMUM_ANGULAR_SPEED_RAD_S,
                "settle_time_s": 1.5,
            },
            "initial_runtime_snapshot": runtime_snapshot.model_dump(mode="json"),
            "not_evaluated": [
                "excluded static collider behavior",
                "full-scene reset acceptance",
                "drive controller motion",
                "mast controller motion",
                "route execution",
                "cleaning contact",
                "sensor observations",
                "policy behavior",
                "M8 or M9 acceptance",
            ],
        }
        arguments.report.parent.mkdir(parents=True, exist_ok=True)
        arguments.report.write_text(
            json.dumps(report, indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )
        print(arguments.report)
    finally:
        simulator_backend.close()
        release_genesis_runtime()


def select_reset_ablation_members(
    static_ids: tuple[str, ...],
    neighborhood_scene_object_ids: tuple[str, ...],
    *,
    mode: str,
    additional_prefix_count: int | None,
) -> ResetAblationSelection:
    """Select one ordered monotonic prefix without changing source ordering."""
    static_id_set = frozenset(static_ids)
    neighborhood_scene_object_id_set = frozenset(neighborhood_scene_object_ids)
    neighborhood_ids = tuple(
        semantic_id
        for semantic_id in static_ids
        if semantic_id in neighborhood_scene_object_id_set
    )
    if not neighborhood_ids:
        raise ValueError("LOAD_RESET_ABLATION_NEIGHBORHOOD_EMPTY")
    additional_ids = tuple(
        semantic_id
        for semantic_id in static_ids
        if semantic_id not in neighborhood_scene_object_id_set
    )
    if mode == "terrain":
        if additional_prefix_count is not None:
            raise ValueError("LOAD_RESET_ABLATION_PREFIX_UNEXPECTED")
        prefix_count = 0
        included_neighborhood_ids: tuple[str, ...] = ()
    elif mode == "neighborhood":
        if additional_prefix_count is not None:
            raise ValueError("LOAD_RESET_ABLATION_PREFIX_UNEXPECTED")
        prefix_count = 0
        included_neighborhood_ids = neighborhood_ids
    elif mode == "full":
        if additional_prefix_count is not None:
            raise ValueError("LOAD_RESET_ABLATION_PREFIX_UNEXPECTED")
        prefix_count = len(additional_ids)
        included_neighborhood_ids = neighborhood_ids
    elif mode == "prefix":
        if additional_prefix_count is None:
            raise ValueError("LOAD_RESET_ABLATION_PREFIX_REQUIRED")
        if not 0 <= additional_prefix_count <= len(additional_ids):
            raise ValueError("LOAD_RESET_ABLATION_PREFIX_OUT_OF_RANGE")
        prefix_count = additional_prefix_count
        included_neighborhood_ids = neighborhood_ids
    else:
        raise ValueError(f"LOAD_RESET_ABLATION_MODE_UNKNOWN:{mode}")
    selected = frozenset((*included_neighborhood_ids, *additional_ids[:prefix_count]))
    return ResetAblationSelection(
        mode=mode,
        policy_qualification_neighborhood_ids=neighborhood_ids,
        missing_neighborhood_ids=tuple(
            semantic_id
            for semantic_id in neighborhood_scene_object_ids
            if semantic_id not in static_id_set
        ),
        additional_ids=additional_ids,
        selected_ids=tuple(
            semantic_id for semantic_id in static_ids if semantic_id in selected
        ),
        additional_prefix_count=prefix_count,
    )


if __name__ == "__main__":
    main()
