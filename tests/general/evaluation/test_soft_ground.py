from robot_cleaner.evaluation.evidence.soft_ground import (
    SoftGroundDecision,
    SoftGroundMeasurement,
    SoftGroundMode,
    SoftGroundRepeat,
    compare_soft_ground,
)


def _repeat(index: int, *, pbd: bool, safe: bool = True) -> SoftGroundRepeat:
    return SoftGroundRepeat(
        repeat_index=index,
        reset_duration_s=0.1,
        median_step_duration_s=0.02 if pbd else 0.01,
        p95_step_duration_s=0.03 if pbd else 0.02,
        chassis_position_m=(0.0, 0.0, 0.15),
        slope_roll_rad=0.0,
        slope_pitch_rad=0.0,
        support_loads_n={"front_left": 50.0, "front_right": 50.0},
        wheel_contacts=(True, True, True, True),
        chassis_contact=False,
        maximum_pbd_sinkage_m=0.01 if pbd else 0.0,
        safe_to_move=safe,
        safe_to_clean=safe,
        stability_reasons=() if safe else ("INSUFFICIENT_SUPPORT_LOAD",),
        state_digest=("b" if pbd else "a") * 64,
    )


def _measurement(mode: SoftGroundMode, *, safe: bool = True) -> SoftGroundMeasurement:
    pbd = mode is SoftGroundMode.LOCALIZED_PBD
    return SoftGroundMeasurement(
        mode=mode,
        genesis_version="1.2.2",
        runner_identity="runner",
        seed=812,
        time_step_s=0.01,
        solver_substeps=5,
        settle_steps=200,
        repetition_count=2,
        patch_size_m=(1.4, 1.2, 0.12),
        pbd_particle_size_m=0.04,
        terrain_runtime_kind="RigidEntity",
        pbd_particle_count=240 if pbd else 0,
        pbd_anchored_particle_count=40 if pbd else 0,
        scene_build_duration_s=2.0 if pbd else 1.0,
        peak_rss_mib=1500.0 if pbd else 1000.0,
        repeats=tuple(_repeat(index, pbd=pbd, safe=safe) for index in range(2)),
    )


def test_soft_ground_adopts_only_when_authorization_changes_within_cost() -> None:
    comparison = compare_soft_ground(
        _measurement(SoftGroundMode.RIGID_TERRAIN, safe=True),
        _measurement(SoftGroundMode.LOCALIZED_PBD, safe=False),
    )

    assert comparison.gate_complete
    assert comparison.pbd_coupling_observed
    assert comparison.stability_authorization_changed
    assert comparison.decision is SoftGroundDecision.ADOPT_LOCALIZED_PBD


def test_soft_ground_retains_rigid_when_authorization_is_unchanged() -> None:
    comparison = compare_soft_ground(
        _measurement(SoftGroundMode.RIGID_TERRAIN),
        _measurement(SoftGroundMode.LOCALIZED_PBD),
    )

    assert comparison.gate_complete
    assert comparison.decision is SoftGroundDecision.RETAIN_RIGID_TERRAIN
    assert comparison.reasons == ("STABILITY_AUTHORIZATION_UNCHANGED",)


def test_soft_ground_is_inconclusive_for_different_runners() -> None:
    candidate = _measurement(SoftGroundMode.LOCALIZED_PBD).model_copy(
        update={"runner_identity": "different-runner"}
    )

    comparison = compare_soft_ground(
        _measurement(SoftGroundMode.RIGID_TERRAIN), candidate
    )

    assert not comparison.gate_complete
    assert comparison.decision is SoftGroundDecision.INCONCLUSIVE
    assert "CONFIGURATION_MISMATCH" in comparison.reasons
