"""Simulator-neutral key-to-target contracts for local manual control."""

from __future__ import annotations

from dataclasses import dataclass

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
MAST_ENTRY_ELEVATION_RAD = 0.08
MAST_YAW_MIN_RAD = -1.57
MAST_YAW_MAX_RAD = 1.57
MAST_ELEVATION_MIN_RAD = 0.0
# ADR 07: the working band is 30 to 80 degrees above the ground, which is
# 0.18 to 1.047 rad of forward tilt from vertical. The lower joint stop stays
# at the stowed upright pose; the parked and working poses are all inside it.
MAST_ELEVATION_MAX_RAD = 1.047
MAST_EXTENSION_MIN_M = 0.0
MAST_EXTENSION_MAX_M = 5.0
MOBILITY_HOLD_YAW_RAD = 0.0
MOBILITY_HOLD_ELEVATION_RAD = 0.26
MOBILITY_HOLD_EXTENSION_M = 0.0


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
    """Dead-man mast velocity target derived from held viewer keys."""

    yaw_radps: float = 0.0
    elevation_radps: float = 0.0
    extension_mps: float = 0.0

    @classmethod
    def from_pressed(cls, pressed_keys: set[str]) -> MastVelocityTarget:
        """Return full bounded velocities for every unopposed held axis."""
        return cls(
            yaw_radps=_opposed_velocity(pressed_keys, "j", "l", MAXIMUM_MAST_YAW_RADPS),
            elevation_radps=_opposed_velocity(
                pressed_keys, "i", "k", MAXIMUM_MAST_ELEVATION_RADPS
            ),
            extension_mps=_opposed_velocity(
                pressed_keys, "u", "o", MAXIMUM_MAST_EXTENSION_MPS
            ),
        )


def _symmetric_increment(value: float, delta: float, limit: float) -> float:
    return round(max(-limit, min(limit, value + delta)), 10)


def _bounded_increment(value: float, delta: float, lower: float, upper: float) -> float:
    return round(max(lower, min(upper, value + delta)), 10)


def _opposed_velocity(
    pressed_keys: set[str], positive: str, negative: str, magnitude: float
) -> float:
    positive_held = positive in pressed_keys
    negative_held = negative in pressed_keys
    if positive_held == negative_held:
        return 0.0
    return magnitude if positive_held else -magnitude
