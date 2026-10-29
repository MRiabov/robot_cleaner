"""The base install stays free of simulator, render, and model dependencies."""

import re
import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).parents[3] / "pyproject.toml"
PACKAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")


def _dependency_names(requirements: list[str]) -> set[str]:
    return {
        match.group(0).lower()
        for requirement in requirements
        if (match := PACKAGE_NAME.match(requirement)) is not None
    }


def _project_dependencies() -> tuple[set[str], dict[str, set[str]]]:
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    return (
        _dependency_names(project["dependencies"]),
        {
            extra: _dependency_names(requirements)
            for extra, requirements in project["optional-dependencies"].items()
        },
    )


def test_base_install_has_no_simulator_render_or_model_stack() -> None:
    """A base install must not pull a simulator, render, or model runtime."""
    base, extras = _project_dependencies()

    assert set(extras) == {"ml", "render", "sim"}
    assert base.isdisjoint(
        {
            "genesis-world",
            "huggingface-hub",
            "openimageio",
            "pymeshlab",
            "rtree",
            "seaborn",
            "torch",
            "usd-core",
        }
    )


def test_heavy_dependencies_live_in_their_owning_extra() -> None:
    """Each heavy capability is fetched only by the extra that owns it."""
    _, extras = _project_dependencies()

    assert "genesis-world" in extras["sim"]
    assert {"huggingface-hub", "torch"} <= extras["ml"]
    assert {"openimageio", "pymeshlab", "rtree", "usd-core"} <= extras["render"]
