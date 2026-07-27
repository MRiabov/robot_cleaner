"""Bounded semantic commands sent to a simulator-neutral environment."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

WATER_DENSITY_KG_M3 = 1000.0
"""Density of water used to size the nozzle reaction thrust."""


class CommandAuthority(StrEnum):
    """Actor proposing a bounded command."""

    LOCAL = "LOCAL"
    REMOTE = "REMOTE"
    AUTONOMY = "AUTONOMY"


class SemanticCommand(BaseModel):
    """Metadata shared by every runtime-authorized semantic command."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(gt=0)]
    issued_at_s: Annotated[float, Field(ge=0.0)]
    authority: CommandAuthority = CommandAuthority.LOCAL


class DriveVelocityCommand(SemanticCommand):
    """A bounded chassis velocity request, including an explicit stop at zero."""

    linear_velocity_mps: Annotated[float, Field(ge=-1.0, le=1.0)]
    angular_velocity_radps: Annotated[float, Field(ge=-1.5, le=1.5)]


class MastPositionCommand(SemanticCommand):
    """Bounded mast pose request, valid only in mast-operation mode."""

    yaw_rad: Annotated[float, Field(ge=-3.14, le=3.14)]
    elevation_rad: Annotated[float, Field(ge=0.0, le=1.57)]
    extension_m: Annotated[float, Field(ge=0.0, le=6.0)]
    # Whether the caller needs the compliant head to have stopped moving, not just
    # the joints, before this command reports completion. A long boom lags its own
    # joints: every axis can be inside tolerance while the head still travels at
    # 15.7 mm/s, and a free-space move that reports arrival there hands the caller a
    # transient it then measures as hundreds of millimetres of tracking error.
    #
    # False for contact motion, and that is not an optimisation. While the brush is
    # loaded against glass the head never goes quiet, so requiring stillness makes
    # every contact command burn its settle budget -- measured, it took the ground
    # floor from 37/37 to 1/37 with CONTACT_LOSS.
    require_settled_head: bool = False


class MastVelocityCommand(SemanticCommand):
    """Bounded manual mast velocity request, including an explicit hold at zero."""

    yaw_velocity_radps: Annotated[float, Field(ge=-0.30, le=0.30)]
    elevation_velocity_radps: Annotated[float, Field(ge=-0.20, le=0.20)]
    extension_velocity_mps: Annotated[float, Field(ge=-0.60, le=0.60)]


class WaterSetCommand(SemanticCommand):
    """Explicit water-flow request, valid only during mast operation.

    Flow rate and nozzle area are carried because they size the nozzle reaction
    thrust `F = rho * Q^2 / A`, which the simulator applies while water flows.
    `enabled` alone cannot yield a magnitude. Both terms are ignored when
    `enabled` is false.
    """

    enabled: bool
    flow_rate_l_min: Annotated[float, Field(ge=0.0, le=6.0)] = 3.0
    nozzle_area_mm2: Annotated[float, Field(gt=0.0, le=50.0)] = 7.07

    @property
    def reaction_thrust_n(self) -> float:
        """Return the nozzle reaction magnitude in newtons, zero when disabled.

        `rho * Q^2 / A` with water density `1000 kg/m^3`, litres per minute
        converted to `m^3/s` and square millimetres to `m^2`.
        """
        if not self.enabled:
            return 0.0
        volumetric_flow_m3_s = self.flow_rate_l_min / 60_000.0
        return (
            WATER_DENSITY_KG_M3
            * volumetric_flow_m3_s**2
            / (self.nozzle_area_mm2 * 1e-6)
        )
