"""Milestone 4 deterministic stability and wind-safety acceptance tests."""

from collections.abc import Callable
from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from robot_cleaner.runtime.features.stability.evaluator import (
    StabilityEvaluator,
    sample_wind,
)
from robot_cleaner.runtime.features.stability.models import (
    MastMassApproximation,
    MastMassCase,
    MastSectionMass,
    Point3D,
    StabilityInput,
    StabilityParameters,
    StabilityReason,
    SupportLoad,
    SupportPoint,
    WindProfile,
    WindProfileType,
)
from robot_cleaner.simulation.hardware_definition.mass_components import (
    ComponentShape,
    MassComponent,
)


def _mast(mass_kg: float) -> MastMassApproximation:
    """One section per case: these tests set the stroke, not the sequencing."""
    return MastMassApproximation(
        mass_kg=mass_kg,
        sections=(MastSectionMass(stroke_m=5.0, mass_kg=mass_kg),),
    )


def parameters() -> StabilityParameters:
    """A symmetric, hand-calculable support configuration for policy tests."""
    return StabilityParameters(
        revision="test-stability-v1",
        components=(
            MassComponent(
                id="chassis",
                body="chassis",
                mass_kg=10.0,
                center_m=(0.0, 0.0, 0.5),
                shape=ComponentShape.POINT,
                size_m=(0.0, 0.0, 0.0),
            ),
        ),
        chassis_height_m=0.155,
        tank_capacity_kg=0.0,
        tank_com_m=Point3D(x_m=0.0, y_m=0.0, z_m=0.2),
        mast_base_m=Point3D(x_m=0.0, y_m=0.0, z_m=0.5),
        mast_retracted_length_m=0.0,
        mast_cases={
            MastMassCase.LIGHT: _mast(1.5),
            MastMassCase.DESIGN: _mast(4.5),
        },
        cleaning_head_mass_kg=0.5,
        support_points=(
            SupportPoint(support_id="rear_left", x_m=-1.0, y_m=1.0),
            SupportPoint(support_id="rear_right", x_m=-1.0, y_m=-1.0),
            SupportPoint(support_id="front_left", x_m=1.0, y_m=1.0),
            SupportPoint(support_id="front_right", x_m=1.0, y_m=-1.0),
        ),
        minimum_tipping_acceleration_g=0.10,
        minimum_support_load_n=10.0,
        maximum_extension_m=6.0,
        maximum_yaw_rad=pi / 2,
        maximum_elevation_rad=pi / 2,
    )


def stability_input(
    *,
    wind: WindProfile | None = None,
    now_s: float = 1.0,
) -> StabilityInput:
    """Build one current, fully loaded deterministic observation."""
    return StabilityInput(
        evaluated_at_s=now_s,
        mast_case=MastMassCase.LIGHT,
        extension_m=0.0,
        yaw_rad=0.0,
        elevation_rad=0.0,
        tank_fill_fraction=0.0,
        tilt_observed_at_s=now_s,
        support_observed_at_s=now_s,
        support_loads=tuple(
            SupportLoad(support_id=name, load_n=100.0)
            for name in ("rear_left", "rear_right", "front_left", "front_right")
        ),
        wind=wind
        or WindProfile(
            wind_profile_type=WindProfileType.MEAN,
            observed_at_s=now_s,
            started_at_s=0.0,
            mean_force_n=0.0,
        ),
    )


def test_hand_calculated_symmetric_fixture_matches_signed_edge_margin() -> None:
    """12 kg at the centre of a 2 m square yields 1.5267 g per edge."""
    result = StabilityEvaluator(parameters()).evaluate(stability_input())

    assert result.stable_now
    assert result.stability_margin_g == pytest.approx(1.4267, rel=1.0e-4)
    assert result.limiting_support_edge is not None
    assert result.reasons == ()
    assert len(result.support_edge_accelerations) == 4
    for edge in result.support_edge_accelerations:
        assert edge.available_acceleration_g == pytest.approx(1.5267, rel=1.0e-4)
        assert edge.required_acceleration_g == pytest.approx(0.10)
        assert edge.margin_g == pytest.approx(result.stability_margin_g)


def test_the_front_edge_limits_a_pose_that_reaches_forward() -> None:
    """A forward mast makes the front edge the one the pose is refused on."""
    evaluator = StabilityEvaluator(parameters())
    inputs = stability_input().model_copy(
        update={"extension_m": 5.0, "elevation_rad": 0.0}
    )

    result = evaluator.evaluate(inputs)
    com = evaluator.center_of_mass(inputs)

    front = next(
        edge
        for edge in result.support_edge_accelerations
        if set(edge.support_edge) == {"front_left", "front_right"}
    )
    assert result.limiting_support_edge is not None
    assert set(result.limiting_support_edge) == {"front_left", "front_right"}
    assert front.margin_g == pytest.approx(result.stability_margin_g)
    assert front.available_acceleration_g == pytest.approx(
        (1.0 - com.x_m) / com.z_m, rel=1.0e-6
    )


@pytest.mark.parametrize(
    ("type", "at_s", "expected_force_x_n"),
    [
        (WindProfileType.MEAN, 0.5, 3.0),
        (WindProfileType.RAMP, 0.5, 6.5),
        (WindProfileType.STEP, 0.5, 3.0),
        (WindProfileType.REPEATED, 0.25, 10.0),
        (WindProfileType.DIRECTION_REVERSAL, 1.0, -10.0),
    ],
)
def test_required_wind_profiles_are_deterministic(
    type: WindProfileType, at_s: float, expected_force_x_n: float
) -> None:
    """Mean, ramp, step, repeated, and reversal gusts have reproducible samples."""
    profile = WindProfile(
        wind_profile_type=type,
        observed_at_s=at_s,
        started_at_s=0.0,
        mean_force_n=3.0,
        gust_force_n=7.0,
        ramp_duration_s=1.0,
        period_s=1.0,
    )

    force_x_n, force_y_n = sample_wind(profile, at_s)

    assert force_x_n == pytest.approx(expected_force_x_n)
    assert force_y_n == pytest.approx(0.0)


def _stale_wind(item: StabilityInput) -> StabilityInput:
    return item.model_copy(
        update={"wind": item.wind.model_copy(update={"observed_at_s": 0.0})}
    )


def _stale_support(item: StabilityInput) -> StabilityInput:
    return item.model_copy(update={"support_observed_at_s": 0.0})


def _unloaded_front_support(item: StabilityInput) -> StabilityInput:
    return item.model_copy(
        update={
            "support_loads": tuple(
                SupportLoad(support_id=load.support_id, load_n=0.0)
                if load.support_id == "front_left"
                else load
                for load in item.support_loads
            )
        }
    )


def _unsafe_slope(item: StabilityInput) -> StabilityInput:
    return item.model_copy(update={"tilt_roll_rad": 0.2})


def _stale_tilt(item: StabilityInput) -> StabilityInput:
    return item.model_copy(update={"tilt_observed_at_s": item.evaluated_at_s - 1.0})


def test_stale_or_excessive_tilt_fails_closed() -> None:
    """ROB-007: the measured tilt is the gravity input, current within 0.1 s."""
    evaluator = StabilityEvaluator(parameters())
    baseline = stability_input()

    stale = evaluator.evaluate(
        baseline.model_copy(
            update={"tilt_observed_at_s": baseline.evaluated_at_s - 0.5}
        )
    )
    excessive_pitch = evaluator.evaluate(
        baseline.model_copy(update={"tilt_pitch_rad": 0.2})
    )
    excessive_roll = evaluator.evaluate(
        baseline.model_copy(update={"tilt_roll_rad": 0.2})
    )
    for assessment in (stale, excessive_pitch, excessive_roll):
        assert not assessment.stable_now
        assert not assessment.safe_to_clean
        assert assessment.maximum_extension_m == 0.0
    assert stale.reasons == (StabilityReason.STALE_TILT,)
    assert StabilityReason.UNSAFE_SLOPE in excessive_pitch.reasons
    assert StabilityReason.UNSAFE_SLOPE in excessive_roll.reasons

    full_extension = baseline.model_copy(update={"extension_m": 5.0})
    level = evaluator.evaluate(full_extension)
    tilted = evaluator.evaluate(
        full_extension.model_copy(update={"tilt_pitch_rad": 0.11})
    )
    assert tilted.stable_now
    assert tilted.stability_margin_g != level.stability_margin_g


def test_a_measured_forward_tilt_makes_the_front_edge_limiting() -> None:
    """The gate's gravity vector is the measured tilt, not a level default."""
    evaluator = StabilityEvaluator(parameters())
    level = evaluator.evaluate(stability_input())
    tilted = evaluator.evaluate(
        stability_input().model_copy(update={"tilt_pitch_rad": 0.05})
    )

    assert tilted.stability_margin_g < level.stability_margin_g
    assert tilted.limiting_support_edge == ("front_right", "front_left")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_stale_wind, StabilityReason.STALE_WIND),
        (_stale_support, StabilityReason.STALE_SUPPORT_LOAD),
        (_unloaded_front_support, StabilityReason.INSUFFICIENT_SUPPORT_LOAD),
        (_unsafe_slope, StabilityReason.UNSAFE_SLOPE),
    ],
)
def test_stale_or_insufficient_safety_inputs_fail_closed(
    change: Callable[[StabilityInput], StabilityInput], reason: StabilityReason
) -> None:
    """Every required fresh support/wind input is a deterministic gate, not advice."""
    source = stability_input()
    updated = change(source)
    result = StabilityEvaluator(parameters()).evaluate(updated)

    assert not result.stable_now
    assert not result.safe_to_clean
    assert reason in result.reasons
    assert result.maximum_extension_m == 0.0


def test_negative_margin_fails_closed_with_zero_operating_limits() -> None:
    """An adverse high lateral force must not be softened into an advisory."""
    result = StabilityEvaluator(parameters()).evaluate(
        stability_input(
            wind=WindProfile(
                wind_profile_type=WindProfileType.MEAN,
                observed_at_s=1.0,
                started_at_s=0.0,
                mean_force_n=300.0,
                direction_rad=pi / 2,
            )
        )
    )

    assert not result.stable_now
    assert not result.safe_to_move
    assert not result.safe_to_clean
    assert StabilityReason.NEGATIVE_MARGIN in result.reasons
    assert (
        result.maximum_extension_m,
        result.maximum_yaw_rad,
        result.maximum_elevation_rad,
    ) == (0.0, 0.0, 0.0)


def test_safe_to_move_requires_the_mobility_extension_envelope() -> None:
    """A stable cleaning pose is intentionally not automatically drive-safe."""
    evaluator = StabilityEvaluator(parameters())

    mobility = evaluator.evaluate(stability_input())
    cleaning_pose = evaluator.evaluate(
        stability_input().model_copy(update={"extension_m": 1.0})
    )

    assert mobility.stable_now and mobility.safe_to_move
    assert cleaning_pose.stable_now and not cleaning_pose.safe_to_move


@settings(deadline=None)
@given(first_force_n=st.floats(0.0, 100.0), extra_force_n=st.floats(0.0, 100.0))
def test_increasing_adverse_lateral_force_cannot_improve_margin(
    first_force_n: float, extra_force_n: float
) -> None:
    """A larger same-direction lateral load never improves the limiting margin."""
    evaluator = StabilityEvaluator(parameters())
    initial = stability_input(
        wind=WindProfile(
            wind_profile_type=WindProfileType.MEAN,
            observed_at_s=1.0,
            started_at_s=0.0,
            mean_force_n=first_force_n,
            direction_rad=pi / 2,
        )
    )
    increased = initial.model_copy(
        update={
            "wind": initial.wind.model_copy(
                update={"mean_force_n": first_force_n + extra_force_n}
            )
        }
    )

    assert (
        evaluator.evaluate(increased).stability_margin_g
        <= evaluator.evaluate(initial).stability_margin_g + 1e-9
    )


def test_reported_yaw_limit_is_symmetric_under_lateral_wind() -> None:
    """The reported absolute yaw envelope preserves margin in both directions."""
    evaluator = StabilityEvaluator(parameters())
    inputs = stability_input(
        wind=WindProfile(
            wind_profile_type=WindProfileType.MEAN,
            observed_at_s=1.0,
            started_at_s=0.0,
            mean_force_n=20.0,
            direction_rad=pi / 2,
        )
    )

    result = evaluator.evaluate(inputs)
    positive = evaluator.evaluate(
        inputs.model_copy(update={"yaw_rad": result.maximum_yaw_rad})
    )
    negative = evaluator.evaluate(
        inputs.model_copy(update={"yaw_rad": -result.maximum_yaw_rad})
    )

    assert positive.stable_now
    assert negative.stable_now


@given(
    extension_m=st.floats(0.0, 6.0),
    yaw_rad=st.floats(-pi / 2, pi / 2),
    elevation_rad=st.floats(0.0, pi / 2),
    tank_fill=st.floats(0.0, 1.0),
    slope_rad=st.floats(-0.1, 0.1),
)
def test_generated_pose_ranges_return_bounded_interpretable_outputs(
    extension_m: float,
    yaw_rad: float,
    elevation_rad: float,
    tank_fill: float,
    slope_rad: float,
) -> None:
    """Generated ranges cover extension, yaw, elevation, tank, and slope."""
    inputs = stability_input().model_copy(
        update={
            "extension_m": extension_m,
            "yaw_rad": yaw_rad,
            "elevation_rad": elevation_rad,
            "tank_fill_fraction": tank_fill,
            "tilt_roll_rad": slope_rad,
        }
    )
    result = StabilityEvaluator(parameters()).evaluate(inputs)

    assert 0.0 <= result.maximum_extension_m <= 6.0
    assert 0.0 <= result.maximum_yaw_rad <= pi / 2
    assert 0.0 <= result.maximum_elevation_rad <= pi / 2


@given(
    front_reach_m=st.floats(0.2, 1.2),
    front_spread_m=st.floats(0.2, 1.0),
    lateral_wind_n=st.floats(0.0, 150.0),
)
def test_generated_support_geometry_and_wind_ranges_are_evaluable(
    front_reach_m: float, front_spread_m: float, lateral_wind_n: float
) -> None:
    """Support geometry and wind range variation always produce a bounded decision."""
    base = parameters()
    varied = base.model_copy(
        update={
            "support_points": (
                SupportPoint(support_id="rear_left", x_m=-1.0, y_m=1.0),
                SupportPoint(support_id="rear_right", x_m=-1.0, y_m=-1.0),
                SupportPoint(
                    support_id="front_left", x_m=front_reach_m, y_m=front_spread_m
                ),
                SupportPoint(
                    support_id="front_right",
                    x_m=front_reach_m,
                    y_m=-front_spread_m,
                ),
            )
        }
    )
    result = StabilityEvaluator(varied).evaluate(
        stability_input(
            wind=WindProfile(
                wind_profile_type=WindProfileType.MEAN,
                observed_at_s=1.0,
                started_at_s=0.0,
                mean_force_n=lateral_wind_n,
                direction_rad=pi / 2,
            )
        )
    )

    assert 0.0 <= result.maximum_extension_m <= varied.maximum_extension_m
    assert result.parameter_revision == varied.revision


def test_the_mast_mass_centre_is_the_first_moment_of_its_sections() -> None:
    """PHY-010: the lightest section extends first, so the mass stays low."""
    mast = MastMassApproximation(
        mass_kg=4.5,
        sections=(
            MastSectionMass(stroke_m=1.25, mass_kg=0.72),
            MastSectionMass(stroke_m=1.25, mass_kg=1.08),
            MastSectionMass(stroke_m=1.25, mass_kg=1.26),
            MastSectionMass(stroke_m=1.25, mass_kg=1.44),
        ),
    )

    # One section out: only the topmost, lightest section has moved.
    assert mast.center_offset_m(1.25, 1.5) == pytest.approx(0.95)
    # 2.8 m out: the top two are at their stops and the third is part-way.
    assert mast.center_offset_m(2.8, 1.5) == pytest.approx(1.654)
    # The sequential centre sits below one point mass at half the length.
    assert mast.center_offset_m(2.8, 1.5) < (1.5 + 2.8) / 2.0
