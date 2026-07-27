"""The elastic settling threshold the mast controller reads must exist.

`_confirm_terminal_axes` gates arrival on the compliant head having stopped, using
the beam's `residual_speed_m_s`. The general tier drives the workflow through fakes
and never executes that method, so reading the field from the wrong level is
invisible to the whole suite -- it cost two GPU renders to an AttributeError. This
pins the attribute path without needing Genesis.
"""

from robot_cleaner.simulation.robot.elastic_mast import RuntimeElasticMastParameters


def test_residual_speed_lives_on_the_beam_not_the_runtime_parameters() -> None:
    parameters = RuntimeElasticMastParameters()

    assert parameters.beam.residual_speed_m_s > 0.0
    # The mast controller must reach through `.beam`; asserting the negative keeps
    # a future move of the field from silently breaking the settling gate.
    assert not hasattr(parameters, "residual_speed_m_s")


def test_the_settling_threshold_is_tighter_than_the_joint_residual_speeds() -> None:
    """Otherwise requiring it would be a no-op.

    The joints settle at 0.02-0.03 rad/s while the head is still moving; the point
    of the elastic gate is to be the binding constraint at long extension.
    """
    from robot_cleaner.simulation.genesis.robot.manipulation.motion import (
        ArticulationParameters,
    )

    articulation = ArticulationParameters()
    head_threshold_m_s = RuntimeElasticMastParameters().beam.residual_speed_m_s

    assert head_threshold_m_s <= articulation.elevation.residual_speed
    assert head_threshold_m_s <= articulation.extension.residual_speed
