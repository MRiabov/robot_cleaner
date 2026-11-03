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
# Mast entry deploys the support legs first and then preloads them with the
# mast's own weight. Both phases run at the declared axis rates so the motion is
# visible over many control ticks instead of landing in one frame.
OUTRIGGER_DEPLOY_TARGET_M = 0.30
OUTRIGGER_DEPLOY_MPS = 0.12
SUPPORT_PRELOAD_ELEVATION_RAD = 0.30
SUPPORT_PRELOAD_EXTENSION_M = 0.80
# The actuator command reaches the preload pose before the mechanism does, so
# the last half second holds the pose and lets the measured telescope catch up.
# Without it, mast operation starts on a setpoint the servo has not arrived at.
MAST_MOVE_SETTLE_S = 0.50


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

    Mobility and mast operation are mutually exclusive, so the held drive keys
    mean the mast axes while the mast owns the machine: `W`/`S` elevation and
    `A`/`D` yaw, with `Space` extending and a control key retracting. The
    telescope pairs its two keys the way it does on most controllers — one up,
    one down — instead of a second two-key vocabulary. `Space` stops everywhere
    except mast operation, and `X` stops there too; the letter keys stay as
    aliases for a terminal that prints its keys.
    """

    yaw_radps: float = 0.0
    elevation_radps: float = 0.0
    extension_mps: float = 0.0

    @classmethod
    def from_pressed(cls, pressed_keys: set[str]) -> MastVelocityTarget:
        """Return full bounded velocities for every unopposed held axis."""
        return cls(
            yaw_radps=_opposed_velocity(
                pressed_keys, ("a", "j"), ("d", "l"), MAXIMUM_MAST_YAW_RADPS
            ),
            elevation_radps=_opposed_velocity(
                pressed_keys, ("w", "i"), ("s", "k"), MAXIMUM_MAST_ELEVATION_RADPS
            ),
            extension_mps=_opposed_velocity(
                pressed_keys,
                (" ", "u"),
                ("control", "o"),
                MAXIMUM_MAST_EXTENSION_MPS,
            ),
        )


@dataclass(frozen=True)
class SupportPreload:
    """The mast pose that loads the outriggers before mast operation."""

    extension_m: float
    elevation_rad: float


@dataclass(frozen=True)
class SupportDeploymentPose:
    """The support target at one tick of the mast-entry sequence."""

    stabilizer_m: float
    preload: SupportPreload | None


@dataclass(frozen=True)
class SupportDeployment:
    """A paced outrigger deployment and mast preload.

    The outriggers reach their support target first, then the mast walks to the
    preload pose. Both phases are counted in control ticks so a caller can step
    and present every one of them, instead of landing the whole sequence between
    two rendered frames.
    """

    outrigger_ticks: int
    preload_ticks: int
    settle_ticks: int
    extension_start_m: float
    elevation_start_rad: float

    @classmethod
    def planned(
        cls, *, tick_s: float, extension_m: float, elevation_rad: float
    ) -> SupportDeployment:
        """Build a sequence whose phases run no faster than the declared rates."""
        extension_start_m = max(0.0, extension_m)
        return cls(
            outrigger_ticks=max(
                1, ceil(OUTRIGGER_DEPLOY_TARGET_M / OUTRIGGER_DEPLOY_MPS / tick_s)
            ),
            preload_ticks=max(
                1,
                ceil(
                    (SUPPORT_PRELOAD_EXTENSION_M - extension_start_m)
                    / MAXIMUM_MAST_EXTENSION_MPS
                    / tick_s
                ),
                ceil(
                    abs(SUPPORT_PRELOAD_ELEVATION_RAD - elevation_rad)
                    / MAXIMUM_MAST_ELEVATION_RADPS
                    / tick_s
                ),
            ),
            settle_ticks=max(1, ceil(MAST_MOVE_SETTLE_S / tick_s)),
            extension_start_m=extension_start_m,
            elevation_start_rad=elevation_rad,
        )

    @property
    def total_ticks(self) -> int:
        return self.outrigger_ticks + self.preload_ticks + self.settle_ticks

    def pose_at(self, elapsed_ticks: int) -> SupportDeploymentPose:
        """Return the support target after `elapsed_ticks` control ticks."""
        if elapsed_ticks <= self.outrigger_ticks:
            return SupportDeploymentPose(
                stabilizer_m=(
                    OUTRIGGER_DEPLOY_TARGET_M * elapsed_ticks / self.outrigger_ticks
                ),
                preload=None,
            )
        fraction = min(
            1.0,
            (elapsed_ticks - self.outrigger_ticks) / self.preload_ticks,
        )
        return SupportDeploymentPose(
            stabilizer_m=OUTRIGGER_DEPLOY_TARGET_M,
            preload=SupportPreload(
                extension_m=self.extension_start_m
                + (SUPPORT_PRELOAD_EXTENSION_M - self.extension_start_m) * fraction,
                elevation_rad=self.elevation_start_rad
                + (SUPPORT_PRELOAD_ELEVATION_RAD - self.elevation_start_rad) * fraction,
            ),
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
                + ceil(MAST_MOVE_SETTLE_S / tick_s)
            ),
            stabilizer_ticks=max(1, ceil(stabilizer_m / OUTRIGGER_DEPLOY_MPS / tick_s)),
            stabilizer_settle_ticks=max(1, ceil(MAST_MOVE_SETTLE_S / tick_s)),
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
