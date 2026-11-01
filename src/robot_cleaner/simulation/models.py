"""Simulator-neutral identifiers, faults, policy observations, and episode replay results."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.hardware_definition.brush import BrushCapabilityMode
from robot_cleaner.simulation.hardware_definition.elastic_mast import (
    ElasticMastFaultCode,
)


class ActuatorId(StrEnum):
    """Stable semantic actuator identifiers used outside simulator adapters."""

    CHASSIS_LINEAR = "chassis.linear"
    CHASSIS_ANGULAR = "chassis.angular"
    MAST_YAW = "mast.yaw"
    MAST_ELEVATION = "mast.elevation"
    MAST_EXTENSION = "mast.extension"
    STABILIZER_LEFT = "stabilizer.left"
    STABILIZER_RIGHT = "stabilizer.right"
    CAMERA_ELEVATED_EXTENSION = "camera.elevated.extension"


class SensorId(StrEnum):
    """Stable semantic sensor identifiers exposed by simulation."""

    CHASSIS_POSE = "chassis.pose"
    CHASSIS_VELOCITY = "chassis.velocity"
    JOINT_POSITIONS = "joints.position"
    STABILIZER_LEFT_CONTACT = "stabilizer.left.contact"
    STABILIZER_RIGHT_CONTACT = "stabilizer.right.contact"
    WHEEL_FRONT_LEFT_CONTACT = "wheel.front_left.contact"
    WHEEL_REAR_LEFT_CONTACT = "wheel.rear_left.contact"
    WHEEL_FRONT_RIGHT_CONTACT = "wheel.front_right.contact"
    WHEEL_REAR_RIGHT_CONTACT = "wheel.rear_right.contact"
    CHASSIS_CONTACT = "chassis.contact"
    CAMERA_FRONT_FRAME = "camera.front.frame"
    CAMERA_REAR_FRAME = "camera.rear.frame"
    CAMERA_ELEVATED_FRAME = "camera.elevated.frame"
    CAMERA_CLEANING_HEAD_FRAME = "camera.cleaning_head.frame"


class SimulationFaultCode(StrEnum):
    """Stable faults mapped from backend-specific failures."""

    JOINT_LIMIT = "JOINT_LIMIT"
    ACTUATOR_LIMIT = "ACTUATOR_LIMIT"
    MECHANISM_CONTRACT = "MECHANISM_CONTRACT"
    ELASTIC_MAST_EXCESSIVE_DEFLECTION = "ELASTIC_MAST_EXCESSIVE_DEFLECTION"
    ELASTIC_MAST_INVALID_MECHANICS = "ELASTIC_MAST_INVALID_MECHANICS"
    ELASTIC_MAST_NON_RECOVERY = "ELASTIC_MAST_NON_RECOVERY"


class SimulationFault(BaseModel):
    """Typed simulation fault without simulator exception leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: SimulationFaultCode
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    semantic_id: ActuatorId | None = None
    detail: str


class SimulationRuntimeStateSnapshot(BaseModel):
    """A repeatable simulator-neutral snapshot of the primitive robot."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    sequence_id: Annotated[int, Field(ge=0)]
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    chassis_position_m: tuple[float, float, float]
    chassis_quaternion_wxyz: tuple[float, float, float, float]
    chassis_velocity: tuple[float, float, float, float, float, float]
    joint_positions: dict[ActuatorId, float]
    joint_limits: dict[ActuatorId, tuple[float, float]]
    contacts: dict[SensorId, bool]
    water_enabled: bool
    brush_capability_mode: BrushCapabilityMode = BrushCapabilityMode.VISUAL_ONLY
    brush_revision: str | None = None
    brush_compression_m: float | None = None
    elastic_mast_revision: str | None = None
    elastic_mast_deflection_m: tuple[float, float, float] | None = None
    elastic_mast_deflection_magnitude_m: float | None = None
    elastic_mast_maximum_curvature_rad_m: float | None = None
    elastic_mast_head_speed_m_s: float | None = None
    elastic_mast_measurement_valid: bool = False
    elastic_mast_faults: tuple[ElasticMastFaultCode, ...] = ()


class EpisodeReplayResult(BaseModel):
    """Compact repeatable result from the fixed-seed smoke scenario."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    steps: Annotated[int, Field(gt=0)]
    final_runtime_snapshot: SimulationRuntimeStateSnapshot
    faults: tuple[SimulationFault, ...]
