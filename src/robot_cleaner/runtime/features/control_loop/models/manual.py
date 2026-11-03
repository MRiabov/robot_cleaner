"""Simulator-neutral key-to-target contracts for local manual control."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

LINEAR_STEP_MPS = 0.05
ANGULAR_STEP_RADPS = 0.10
MAXIMUM_LINEAR_MPS = 0.20
MAXIMUM_ANGULAR_RADPS = 0.30
MAXIMUM_MAST_YAW_RADPS = 0.30
MAXIMUM_MAST_ELEVATION_RADPS = 0.20
MAXIMUM_MAST_EXTENSION_MPS = 0.60
YAW_STEP_RAD = 0.10
ELEVATION_STEP_RAD = 0.05
EXTENSION_STEP_M = 0.25
MAST_ENTRY_ELEVATION_RAD = 0.18
MAST_YAW_MIN_RAD = -1.57
MAST_YAW_MAX_RAD = 1.57
# ADR 07: the working elevation band is 30 to 80 degrees above the ground,
# which is 0.18 to 1.047 rad of forward tilt from vertical. Hardware ADR 15
# makes the lower stop structural at 0.18 rad, and the description carries it.
MAST_ELEVATION_MIN_RAD = 0.18
MAST_ELEVATION_MAX_RAD = 1.047
MAST_EXTENSION_MIN_M = 0.0
MAST_EXTENSION_MAX_M = 5.0
MOBILITY_HOLD_YAW_RAD = 0.0
MOBILITY_HOLD_ELEVATION_RAD = 0.26
MOBILITY_HOLD_EXTENSION_M = 0.0
# Mast entry deploys the support legs at the declared axis rate so the motion is
# visible over many control ticks instead of landing in one frame. The pads carry
# the interlock's load through the deployed stance, so entry never moves the mast.
OUTRIGGER_DEPLOY_TARGET_M = 0.30
OUTRIGGER_DEPLOY_MPS = 0.12
# A commanded mechanism pose reaches the actuator before the mechanism does, so
# each sequence holds its final pose for half a second and lets the measured
# joint catch up. Without it, mast operation starts on a setpoint the servo has
# not reached, and the interlock reads a stance the machine has not settled on.
POSE_SETTLE_S = 0.50


@dataclass(frozen=True)
class ManualInputEvent:
    """One simulator-neutral manual key transition from the terminal input."""

    key: str
    pressed: bool


@dataclass(frozen=True)
class DriveTarget:
    """The bounded velocity target adjusted by terminal key presses."""

    linear_mps: float = 0.0
    angular_radps: float = 0.0

    @classmethod
    def from_pressed(cls, pressed_keys: set[str]) -> DriveTarget:
        """Build a dead-man drive target from the keys currently held."""
        forward = "w" in pressed_keys
        reverse = "s" in pressed_keys
        left = "a" in pressed_keys
        right = "d" in pressed_keys
        return cls(
            linear_mps=(
                MAXIMUM_LINEAR_MPS
                if forward and not reverse
                else -MAXIMUM_LINEAR_MPS
                if reverse and not forward
                else 0.0
            ),
            angular_radps=(
                MAXIMUM_ANGULAR_RADPS
                if left and not right
                else -MAXIMUM_ANGULAR_RADPS
                if right and not left
                else 0.0
            ),
        )

    def apply(self, key: str) -> tuple[DriveTarget, bool]:
        """Return the target produced by one key and whether to exit."""
        combined = key.lower()
        if combined in {"q", "\x1b"}:
            return DriveTarget(), True
        if key == " " or combined == "x":
            return DriveTarget(), False
        if combined == "c":
            return DriveTarget(self.linear_mps, 0.0), False
        if combined == "w":
            return DriveTarget(
                _symmetric_increment(
                    self.linear_mps, LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS
                ),
                self.angular_radps,
            ), False
        if combined == "s":
            return DriveTarget(
                _symmetric_increment(
                    self.linear_mps, -LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS
                ),
                self.angular_radps,
            ), False
        if combined == "a":
            return DriveTarget(
                self.linear_mps,
                _symmetric_increment(
                    self.angular_radps,
                    ANGULAR_STEP_RADPS,
                    MAXIMUM_ANGULAR_RADPS,
                ),
            ), False
        if combined == "d":
            return DriveTarget(
                self.linear_mps,
                _symmetric_increment(
                    self.angular_radps,
                    -ANGULAR_STEP_RADPS,
                    MAXIMUM_ANGULAR_RADPS,
                ),
            ), False
        return self, False


@dataclass(frozen=True)
class MastTarget:
    """A bounded semantic mast target adjusted by terminal key presses."""

    yaw_rad: float = 0.0
    elevation_rad: float = MAST_ENTRY_ELEVATION_RAD
    extension_m: float = 0.0

    @classmethod
    def mobility_hold(cls) -> MastTarget:
        """Return the exact pose that authorizes support retraction and driving."""
        return cls(
            yaw_rad=MOBILITY_HOLD_YAW_RAD,
            elevation_rad=MOBILITY_HOLD_ELEVATION_RAD,
            extension_m=MOBILITY_HOLD_EXTENSION_M,
        )

    def apply(self, key: str) -> MastTarget:
        """Return the bounded target produced by one mast-control key."""
        combined = key.lower()
        if combined == "0":
            return MastTarget()
        if combined == "j":
            return self._replace_yaw(YAW_STEP_RAD)
        if combined == "l":
            return self._replace_yaw(-YAW_STEP_RAD)
        if combined == "i":
            return self._replace_elevation(ELEVATION_STEP_RAD)
        if combined == "k":
            return self._replace_elevation(-ELEVATION_STEP_RAD)
        if combined == "u":
            return self._replace_extension(EXTENSION_STEP_M)
        if combined == "o":
            return self._replace_extension(-EXTENSION_STEP_M)
        return self

    def _replace_yaw(self, delta: float) -> MastTarget:
        return MastTarget(
            yaw_rad=_bounded_increment(
                self.yaw_rad, delta, MAST_YAW_MIN_RAD, MAST_YAW_MAX_RAD
            ),
            elevation_rad=self.elevation_rad,
            extension_m=self.extension_m,
        )

    def _replace_elevation(self, delta: float) -> MastTarget:
        return MastTarget(
            yaw_rad=self.yaw_rad,
            elevation_rad=_bounded_increment(
                self.elevation_rad,
                delta,
                MAST_ELEVATION_MIN_RAD,
                MAST_ELEVATION_MAX_RAD,
            ),
            extension_m=self.extension_m,
        )

    def _replace_extension(self, delta: float) -> MastTarget:
        return MastTarget(
            yaw_rad=self.yaw_rad,
            elevation_rad=self.elevation_rad,
            extension_m=_bounded_increment(
                self.extension_m,
                delta,
                MAST_EXTENSION_MIN_M,
                MAST_EXTENSION_MAX_M,
            ),
        )


@dataclass(frozen=True)
class MastVelocityTarget:
    """Dead-man mast velocity target derived from held viewer keys.

    This is the joint vocabulary, kept for looking at one actuator on its own
    and for an adapter that has no forward kinematics: `J`/`L` yaw, `I`/`K`
    elevation, `U`/`O` telescope. The drive keys and `Space`/control are not
    here, because while the mast owns the machine they move the brush through
    space instead: `W`/`S` forward and back, `A`/`D` left and right, `Space` up,
    control down. One key must not mean a joint on one machine and a direction
    on another.
    """

    yaw_radps: float = 0.0
    elevation_radps: float = 0.0
    extension_mps: float = 0.0

    @classmethod
    def from_pressed(cls, pressed_keys: set[str]) -> MastVelocityTarget:
        """Return full bounded velocities for every unopposed held joint key."""
        return cls(
            yaw_radps=_opposed_velocity(
                pressed_keys, ("j",), ("l",), MAXIMUM_MAST_YAW_RADPS
            ),
            elevation_radps=_opposed_velocity(
                pressed_keys, ("i",), ("k",), MAXIMUM_MAST_ELEVATION_RADPS
            ),
            extension_mps=_opposed_velocity(
                pressed_keys, ("u",), ("o",), MAXIMUM_MAST_EXTENSION_MPS
            ),
        )


@dataclass(frozen=True)
class SupportDeployment:
    """A paced outrigger deployment.

    The outriggers reach their support target over the counted control ticks, then
    the sequence holds that pose for the settle window so the interlock reads a
    stance the pads have settled into. The mast is not touched: the pad load is a
    property of the deployed stance, not of a mast pose.
    """

    outrigger_ticks: int
    settle_ticks: int

    @classmethod
    def planned(cls, *, tick_s: float) -> SupportDeployment:
        """Build a sequence whose phases run no faster than the declared rate."""
        return cls(
            outrigger_ticks=max(
                1, ceil(OUTRIGGER_DEPLOY_TARGET_M / OUTRIGGER_DEPLOY_MPS / tick_s)
            ),
            settle_ticks=max(1, ceil(POSE_SETTLE_S / tick_s)),
        )

    @property
    def total_ticks(self) -> int:
        return self.outrigger_ticks + self.settle_ticks

    def stabilizer_m(self, elapsed_ticks: int) -> float:
        """Return the outrigger target after `elapsed_ticks` control ticks."""
        return OUTRIGGER_DEPLOY_TARGET_M * min(
            1.0, elapsed_ticks / self.outrigger_ticks
        )

    def complete(self, elapsed_ticks: int) -> bool:
        return elapsed_ticks >= self.total_ticks


@dataclass(frozen=True)
class MastRetraction:
    """The paced return from mast operation to the mobility configuration.

    The mast walks to its travel pose first, then the outriggers retract. Both
    phases are counted in control ticks so the caller can present them.
    """

    mast_ticks: int
    stabilizer_ticks: int
    stabilizer_settle_ticks: int
    stabilizer_start_m: float

    @classmethod
    def planned(
        cls,
        *,
        tick_s: float,
        extension_m: float,
        elevation_rad: float,
        stabilizer_m: float,
    ) -> MastRetraction:
        return cls(
            mast_ticks=(
                max(
                    1,
                    ceil(
                        max(
                            max(0.0, extension_m) / MAXIMUM_MAST_EXTENSION_MPS,
                            abs(elevation_rad - MOBILITY_HOLD_ELEVATION_RAD)
                            / MAXIMUM_MAST_ELEVATION_RADPS,
                        )
                        / tick_s
                    ),
                )
                + ceil(POSE_SETTLE_S / tick_s)
            ),
            stabilizer_ticks=max(1, ceil(stabilizer_m / OUTRIGGER_DEPLOY_MPS / tick_s)),
            stabilizer_settle_ticks=max(1, ceil(POSE_SETTLE_S / tick_s)),
            stabilizer_start_m=stabilizer_m,
        )

    @property
    def total_ticks(self) -> int:
        return self.mast_ticks + self.stabilizer_ticks + self.stabilizer_settle_ticks


def _symmetric_increment(value: float, delta: float, limit: float) -> float:
    return round(max(-limit, min(limit, value + delta)), 10)


def _bounded_increment(value: float, delta: float, lower: float, upper: float) -> float:
    return round(max(lower, min(upper, value + delta)), 10)


def _opposed_velocity(
    pressed_keys: set[str],
    positive: tuple[str, ...],
    negative: tuple[str, ...],
    magnitude: float,
) -> float:
    positive_held = any(key in pressed_keys for key in positive)
    negative_held = any(key in pressed_keys for key in negative)
    if positive_held == negative_held:
        return 0.0
    return magnitude if positive_held else -magnitude
