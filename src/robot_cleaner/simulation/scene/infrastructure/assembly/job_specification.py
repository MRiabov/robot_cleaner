"""The job specification a compiled residential scene declares.

The scene names the panes a job may clean and the one job-site change, if any,
the draw carries; the policy and the evaluator read that contract instead of
reconstructing it from tags. This is the only place the draw turns into a
`ResidentialJobSpecification`, so the seed is read once.
"""

from __future__ import annotations

from robot_cleaner.simulation.scene.models import (
    DynamicJobSiteChange,
    DynamicJobSiteResponse,
    InteractionRole,
    ResidentialJobSpecification,
    SceneObject,
    SceneObjectType,
    WaterSupplyMode,
)

JOB_SPECIFICATION_REVISION = "m8-residential-job-specification-v2"


def build_job_specification(
    seed: int,
    objects: tuple[SceneObject, ...],
    target_panes: tuple[SceneObject, ...],
) -> ResidentialJobSpecification:
    """Return the job a draw offers: its targets and its one job-site change."""
    dynamic_candidates = tuple(
        item
        for item in objects
        if item.scene_object_type
        in {SceneObjectType.VEHICLE, SceneObjectType.BIN, SceneObjectType.GATE}
        and item.interaction_role is not InteractionRole.KINEMATIC_VISUAL
    )
    dynamic_changes = (
        (
            DynamicJobSiteChange(
                event_id=f"occupied-job-site-change-{seed}",
                trigger_time_s=5.0 + float(seed % 7),
                affected_scene_object_ids=(
                    dynamic_candidates[seed % len(dynamic_candidates)].semantic_id,
                ),
                invalidates=("route", "base-pose", "target-pane-view"),
                expected_response=DynamicJobSiteResponse.REPLAN,
            ),
        )
        if seed % 5 == 0 and dynamic_candidates
        else ()
    )
    manual_panes = sum(
        item.scene_object_type is SceneObjectType.PANE and item.reachable is False
        for item in objects
    )
    return ResidentialJobSpecification(
        task_revision=JOB_SPECIFICATION_REVISION,
        target_pane_ids=tuple(item.semantic_id for item in target_panes),
        eligible_pane_count=len(target_panes),
        required_pane_count=len(target_panes),
        expected_manual_pane_count=manual_panes,
        water_supply_mode=(
            WaterSupplyMode.HOSE_CONNECTED
            if seed % 2 == 0
            else WaterSupplyMode.TANK_RESERVE
        ),
        dynamic_job_site_changes=dynamic_changes,
    )
