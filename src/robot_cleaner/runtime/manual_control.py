"""Simulator-neutral key-to-target contracts for local manual control."""

from __future__ import annotations

from dataclasses import dataclass

LINEAR_STEP_MPS = 0.05
ANGULAR_STEP_RADPS = 0.10
MAXIMUM_LINEAR_MPS = 0.20
MAXIMUM_ANGULAR_RADPS = 0.30
YAW_STEP_RAD = 0.10
ELEVATION_STEP_RAD = 0.05
EXTENSION_STEP_M = 0.25
MAST_ENTRY_ELEVATION_RAD = 0.08
MAST_YAW_MIN_RAD = -1.57
MAST_YAW_MAX_RAD = 1.57
MAST_ELEVATION_MIN_RAD = 0.0
MAST_ELEVATION_MAX_RAD = 0.61
MAST_EXTENSION_MIN_M = 0.0
MAST_EXTENSION_MAX_M = 5.0
MOBILITY_HOLD_YAW_RAD = 0.0
MOBILITY_HOLD_ELEVATION_RAD = 0.26
MOBILITY_HOLD_EXTENSION_M = 0.0


@dataclass(frozen=True)
class ManualInputEvent:
    """One simulator-neutral manual key transition from an input surface."""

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
        normalized = key.lower()
        if normalized in {"q", "\x1b"}:
            return DriveTarget(), True
        if key == " " or normalized == "x":
            return DriveTarget(), False
        if normalized == "c":
            return DriveTarget(self.linear_mps, 0.0), False
        if normalized == "w":
            return DriveTarget(
                _symmetric_increment(
                    self.linear_mps, LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS
                ),
                self.angular_radps,
            ), False
        if normalized == "s":
            return DriveTarget(
                _symmetric_increment(
                    self.linear_mps, -LINEAR_STEP_MPS, MAXIMUM_LINEAR_MPS
                ),
                self.angular_radps,
            ), False
        if normalized == "a":
            return DriveTarget(
                self.linear_mps,
                _symmetric_increment(
                    self.angular_radps,
                    ANGULAR_STEP_RADPS,
                    MAXIMUM_ANGULAR_RADPS,
                ),
            ), False
        if normalized == "d":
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
        normalized = key.lower()
        if normalized == "0":
            return MastTarget()
        if normalized == "j":
            return self._replace_yaw(YAW_STEP_RAD)
        if normalized == "l":
            return self._replace_yaw(-YAW_STEP_RAD)
        if normalized == "i":
            return self._replace_elevation(ELEVATION_STEP_RAD)
        if normalized == "k":
            return self._replace_elevation(-ELEVATION_STEP_RAD)
        if normalized == "u":
            return self._replace_extension(EXTENSION_STEP_M)
        if normalized == "o":
            return self._replace_extension(-EXTENSION_STEP_M)
        return self

    def apply_pressed(self, pressed_keys: set[str]) -> MastTarget:
        """Advance every unopposed mast axis whose viewer key is held."""
        updated = self
        for positive, negative in (("j", "l"), ("i", "k"), ("u", "o")):
            if (positive in pressed_keys) == (negative in pressed_keys):
                continue
            updated = updated.apply(positive if positive in pressed_keys else negative)
        return updated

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


def _symmetric_increment(value: float, delta: float, limit: float) -> float:
    return round(max(-limit, min(limit, value + delta)), 10)


def _bounded_increment(value: float, delta: float, lower: float, upper: float) -> float:
    return round(max(lower, min(upper, value + delta)), 10)
