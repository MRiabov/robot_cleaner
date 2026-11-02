"""The packaging study's input and result models.

Only the shapes live here. The arithmetic that fills them is in `derive.py`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class Component(BaseModel):
    """One point mass in the packaging study."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    id: Annotated[str, Field(min_length=1)]
    mass_kg: Annotated[float, Field(gt=0.0)]
    center_m: tuple[float, float, float]


class Tank(BaseModel):
    """The onboard reserve tank's usable water."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    usable_capacity_l: Annotated[float, Field(gt=0.0)]
    water_density_kg_per_l: Annotated[float, Field(gt=0.0)]


class MastCase(BaseModel):
    """One mast length the packaging study describes."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    mass_kg: Annotated[float, Field(gt=0.0)]
    length_m: Annotated[float, Field(gt=0.0)]
    base_m: tuple[float, float, float]


class MastCases(BaseModel):
    """The mast mass and the two lengths the study names."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    travel: MastCase
    cleaning: MastCase
    head_mass_kg: Annotated[float, Field(gt=0.0)]


class MassStudy(BaseModel):
    """The packaging study's inputs; the fields the derivations read."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    revision: Annotated[str, Field(min_length=1)]
    components: tuple[Component, ...]
    tank: Tank
    mast_cases: MastCases


class MassResults(BaseModel):
    """The values another derivation may read without recomputing them."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    revision: str
    base_mass_kg: float
    base_center_m: tuple[float, float, float]
    tank_mass_kg: float
    tank_center_m: tuple[float, float, float]
    mast_mass_kg: float
    head_mass_kg: float
    travel_length_m: float
    cleaning_length_m: float
    mast_base_m: tuple[float, float, float]
