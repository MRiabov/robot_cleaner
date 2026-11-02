"""The stability parameter audit's models.

Only the shapes live here. The comparison with the packaging study is in
`derive.py`.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class SettingScope(StrEnum):
    """Whether the study answers the setting or the tree declares it."""

    PHYSICAL = "physical"
    DECLARED = "declared"


class Setting(BaseModel):
    """One parameter, the study's counterpart, and where the value came from."""

    model_config = ConfigDict(frozen=True)

    scope: SettingScope
    name: Annotated[str, Field(min_length=1)]
    declared: Annotated[str, Field(min_length=1)]
    study: Annotated[str, Field(min_length=1)]
    origin: Annotated[str, Field(min_length=1)]


class StabilityResults(BaseModel):
    """The values another derivation may read without recomputing them."""

    model_config = ConfigDict(frozen=True)

    derived_at: date
    parameter_revision: str
    study_revision: str
    settings: tuple[Setting, ...]
