"""Lazy access to the pinned MuJoCo API.

A base install has no `mujoco` extra, so the package may not import the library
at module scope. Every call goes through :func:`native_mujoco`, which is the only
place the dependency is resolved.
"""

from importlib import import_module
from typing import Any


def native_mujoco() -> Any:
    """Return the pinned MuJoCo module, importing it on first use."""
    return import_module("mujoco")
