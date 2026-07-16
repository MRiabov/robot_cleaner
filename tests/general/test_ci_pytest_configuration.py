"""Static requirements for observable and bounded CI pytest execution."""

import tomllib
from pathlib import Path


def test_every_pytest_item_has_a_five_minute_deadline() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    options = pyproject["tool"]["pytest"]["ini_options"]

    assert options["timeout"] == 300
    assert options["timeout_func_only"] is False
    assert options["timeout_method"] == "signal"


def test_ci_pytest_recipes_report_every_phase_over_one_minute() -> None:
    justfile = Path("Justfile").read_text(encoding="utf-8")

    for recipe_name in (
        "ci-general-affected",
        "ci-general-full",
        "ci-general",
        "ci-genesis",
        "ci-genesis-affected",
        "ci-genesis-full",
        "ci-rendering",
    ):
        start = justfile.index(f"{recipe_name}:")
        next_recipe = justfile.find("\n\n", start)
        recipe = justfile[start : next_recipe if next_recipe >= 0 else len(justfile)]
        assert "--durations=0" in recipe, recipe_name
        assert "--durations-min=60.0" in recipe, recipe_name
