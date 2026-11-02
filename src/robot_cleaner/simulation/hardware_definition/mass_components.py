"""The P0 machine's mass list: one source for the build and the stability gate.

Every component is a point of mass with a shape, placed in the chassis frame.
A component whose `body` is `chassis` becomes a mass-only body fixed to the
chassis at its centre; any other `body` names a mechanism body that carries the
component, and the centre then records where the gate counts it in the
operating stance.

The chassis frame is the URDF's chassis link frame. Its origin sits
`chassis_height_m` above the plane the wheels and pads rest on, which is the
gate's ground frame.

The file is `mass-components.json` in the repository's hardware configuration
directory. An engineer who recomputes better masses or positions edits it and
reruns the derivations; git is the history.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from robot_cleaner.shared.machine_parameters import mass_components_path

CHASSIS_BODY = "chassis"
TANK_SHELL_ID = "tank_shell"
# A `point` component has no extent; a 5 mm sphere keeps its inertia finite.
_POINT_RADIUS_M = 0.005
_MASS_TOLERANCE_KG = 1.0e-6

Vec3 = tuple[float, float, float]
TANK_WATER_BODY = "tank_water"


def component_inertia_kg_m2(
    mass_kg: float, shape: ComponentShape, size_m: Vec3
) -> Vec3:
    """Return the diagonal inertia of a solid of one shape about its centre."""
    size_x, size_y, size_z = size_m
    match shape:
        case ComponentShape.BOX:
            return (
                mass_kg * (size_y**2 + size_z**2) / 12.0,
                mass_kg * (size_x**2 + size_z**2) / 12.0,
                mass_kg * (size_x**2 + size_y**2) / 12.0,
            )
        case ComponentShape.CYLINDER_Y:
            radius = size_x / 2.0
            return (
                mass_kg * (3.0 * radius**2 + size_y**2) / 12.0,
                mass_kg * radius**2 / 2.0,
                mass_kg * (3.0 * radius**2 + size_y**2) / 12.0,
            )
        case ComponentShape.CYLINDER_Z:
            radius = size_x / 2.0
            axial = mass_kg * (3.0 * radius**2 + size_z**2) / 12.0
            return (axial, axial, mass_kg * radius**2 / 2.0)
        case ComponentShape.POINT:
            isotropic = 0.4 * mass_kg * _POINT_RADIUS_M**2
            return (isotropic, isotropic, isotropic)


class ComponentShape(StrEnum):
    """How a component's mass is spread about its centre."""

    BOX = "box"
    CYLINDER_Y = "cylinder_y"
    CYLINDER_Z = "cylinder_z"
    POINT = "point"


class MassComponent(BaseModel):
    """One mass at one place, either rigid to the chassis or riding a body."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    id: Annotated[str, Field(min_length=1)]
    body: Annotated[str, Field(min_length=1)]
    mass_kg: Annotated[float, Field(gt=0.0)]
    center_m: Vec3
    shape: ComponentShape
    size_m: Vec3

    @model_validator(mode="after")
    def validate_shape_size(self) -> "MassComponent":
        if self.shape is ComponentShape.POINT:
            if any(size != 0.0 for size in self.size_m):
                raise ValueError("POINT_COMPONENT_HAS_SIZE")
        elif any(size <= 0.0 for size in self.size_m):
            raise ValueError("SIZED_COMPONENT_NEEDS_A_POSITIVE_SIZE")
        return self

    @property
    def inertia_kg_m2(self) -> Vec3:
        """Return the diagonal inertia about the component's own centre."""
        return component_inertia_kg_m2(self.mass_kg, self.shape, self.size_m)


class MassComponents(BaseModel):
    """The machine's dry base: every component and the mass it must add up to."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    declared_base_mass_kg: Annotated[float, Field(gt=0.0)]
    chassis_height_m: Annotated[float, Field(gt=0.0)]
    tank_capacity_kg: Annotated[float, Field(ge=0.0)]
    components: Annotated[tuple[MassComponent, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_components(self) -> "MassComponents":
        identifiers = [component.id for component in self.components]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("COMPONENT_IDS_MUST_BE_UNIQUE")
        if abs(self.base_mass_kg - self.declared_base_mass_kg) > _MASS_TOLERANCE_KG:
            raise ValueError(
                "COMPONENTS_DO_NOT_ADD_UP: "
                f"{self.base_mass_kg:.3f} kg against a declared "
                f"{self.declared_base_mass_kg:.3f} kg"
            )
        if self.tank_component is None:
            raise ValueError("MASS_COMPONENTS_NEEDS_A_TANK_SHELL")
        return self

    @property
    def base_mass_kg(self) -> float:
        """Return the dry base mass, the sum of the components."""
        return sum(component.mass_kg for component in self.components)

    @property
    def components_by_id(self) -> dict[str, MassComponent]:
        """Return the components keyed by identifier."""
        return {component.id: component for component in self.components}

    @property
    def tank_component(self) -> MassComponent | None:
        """Return the tank that holds the variable water."""
        return next(
            (
                component
                for component in self.components
                if component.id == TANK_SHELL_ID
            ),
            None,
        )

    @property
    def tank_center_m(self) -> Vec3:
        """Return where the water sits, the tank shell's own centre."""
        tank = self.tank_component
        if tank is None:
            raise ValueError("MASS_COMPONENTS_NEEDS_A_TANK_SHELL")
        return tank.center_m

    @property
    def chassis_components(self) -> tuple[MassComponent, ...]:
        """Return the components rigid to the chassis."""
        return tuple(
            component for component in self.components if component.body == CHASSIS_BODY
        )

    @property
    def body_components(self) -> tuple[MassComponent, ...]:
        """Return the components a moving mechanism body carries."""
        return tuple(
            component for component in self.components if component.body != CHASSIS_BODY
        )

    @property
    def chassis_center_m(self) -> Vec3:
        """Return the chassis-rigid mass centre in the chassis frame."""
        components = self.chassis_components
        mass = sum(component.mass_kg for component in components)
        x_m = sum(component.mass_kg * component.center_m[0] for component in components)
        y_m = sum(component.mass_kg * component.center_m[1] for component in components)
        z_m = sum(component.mass_kg * component.center_m[2] for component in components)
        return (x_m / mass, y_m / mass, z_m / mass)

    @property
    def base_center_m(self) -> Vec3:
        """Return the whole base's mass centre in the chassis frame."""
        x_m = sum(
            component.mass_kg * component.center_m[0] for component in self.components
        )
        y_m = sum(
            component.mass_kg * component.center_m[1] for component in self.components
        )
        z_m = sum(
            component.mass_kg * component.center_m[2] for component in self.components
        )
        return (
            x_m / self.base_mass_kg,
            y_m / self.base_mass_kg,
            z_m / self.base_mass_kg,
        )


def load_mass_components(path: Path | None = None) -> MassComponents:
    """Load the machine's components from a checked-in JSON file."""
    source = path or mass_components_path()
    return MassComponents.model_validate_json(source.read_text(encoding="utf-8"))
