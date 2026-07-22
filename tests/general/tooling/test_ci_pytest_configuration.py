"""Static requirements for observable CI pytest duration reporting."""

from pathlib import Path


def test_ci_pytest_recipes_report_every_phase_over_one_minute() -> None:
    justfile = Path("Justfile").read_text(encoding="utf-8")

    for recipe_name in (
        "ci-general-affected",
        "ci-general-full",
        "ci-general",
        "ci-environment-generation",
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
