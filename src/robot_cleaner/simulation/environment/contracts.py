"""Simulator-neutral identifiers, faults, observations, and replay results."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from robot_cleaner.simulation.robot.brush import BrushCapabilityMode
from robot_cleaner.simulation.robot.elastic_mast import ElasticMastFaultCode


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
    CLEANING_HEAD_POSE = "cleaning_head.pose"
    CAMERA_FRONT_FRAME = "camera.front.frame"
    CAMERA_REAR_FRAME = "camera.rear.frame"
    CAMERA_ELEVATED_FRAME = "camera.elevated.frame"
    CAMERA_CLEANING_HEAD_FRAME = "camera.cleaning_head.frame"


class SimulationFaultCode(StrEnum):
    """Stable faults mapped from Genesis-specific failures."""

    JOINT_LIMIT = "JOINT_LIMIT"
    ACTUATOR_LIMIT = "ACTUATOR_LIMIT"
    MODEL_CONTRACT = "MODEL_CONTRACT"
    ELASTIC_MAST_EXCESSIVE_DEFLECTION = "ELASTIC_MAST_EXCESSIVE_DEFLECTION"
    ELASTIC_MAST_INVALID_MECHANICS = "ELASTIC_MAST_INVALID_MECHANICS"
    ELASTIC_MAST_NON_RECOVERY = "ELASTIC_MAST_NON_RECOVERY"


class SimulationFault(BaseModel):
    """Typed simulation fault without Genesis exception leakage."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    code: SimulationFaultCode
    simulation_time_s: Annotated[float, Field(ge=0.0)]
    semantic_id: ActuatorId | None = None
    detail: str


class ToolPoseFaultCode(StrEnum):
    """Simulator-neutral reasons a measured tool pose cannot authorize motion."""

    NON_FINITE = "NON_FINITE"
    INVALID_QUATERNION = "INVALID_QUATERNION"


class MeasuredToolPose(BaseModel):
    """Measured descendant-link pose after articulation and elastic dynamics."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )

    reference_frame: str
    observed_at_s: Annotated[float, Field(ge=0.0)]
    position_m: tuple[float, float, float] | None
    quaternion_wxyz: tuple[float, float, float, float] | None
    linear_velocity_m_s: tuple[float, float, float] | None
    angular_velocity_rad_s: tuple[float, float, float] | None
    position_error_bound_m: Annotated[float, Field(ge=0.0)]
    orientation_error_bound_rad: Annotated[float, Field(ge=0.0)]
    state_valid: bool
    faults: tuple[ToolPoseFaultCode, ...] = ()


class MastGeometryFaultCode(StrEnum):
    """Reasons measured flexible mast geometry cannot authorize motion."""

    NON_FINITE = "NON_FINITE"
    ELASTIC_STATE_INVALID = "ELASTIC_STATE_INVALID"


class MeasuredMastGeometry(BaseModel):
    """Measured world-frame centerline after articulation and elastic dynamics."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )

    reference_frame: str
    observed_at_s: Annotated[float, Field(ge=0.0)]
    centerline_positions_m: tuple[tuple[float, float, float], ...] | None
    position_error_bound_m: Annotated[float, Field(ge=0.0)]
    state_valid: bool
    faults: tuple[MastGeometryFaultCode, ...] = ()


class SimulationObservation(BaseModel):
    """A deterministic simulator-neutral snapshot of the primitive robot."""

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
    measured_cleaning_head_pose: MeasuredToolPose | None = None
    measured_mast_geometry: MeasuredMastGeometry | None = None
    brush_capability_mode: BrushCapabilityMode = BrushCapabilityMode.VISUAL_ONLY
    brush_revision: str | None = None
    brush_compression_m: float | None = None
    elastic_mast_revision: str | None = None
    elastic_mast_deflection_m: tuple[float, float, float] | None = None
    elastic_mast_deflection_magnitude_m: float | None = None
    elastic_mast_maximum_curvature_rad_m: float | None = None
    elastic_mast_head_speed_m_s: float | None = None
    elastic_mast_wind_force_robot_n: tuple[float, float] | None = None
    elastic_mast_wind_force_mast_n: tuple[float, float] | None = None
    elastic_mast_state_valid: bool = False
    elastic_mast_faults: tuple[ElasticMastFaultCode, ...] = ()


class ReplayResult(BaseModel):
    """Compact deterministic result from the fixed-seed smoke scenario."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    seed: Annotated[int, Field(ge=0)]
    steps: Annotated[int, Field(gt=0)]
    final_observation: SimulationObservation
    faults: tuple[SimulationFault, ...]
