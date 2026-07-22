"""Shell-free allowlist shared by local, GitHub, and Salad dispatchers."""

from __future__ import annotations

import re
from collections.abc import Sequence

LOCAL_JUST_RECIPES = frozenset(
    {"check", "check-genesis-lifecycle", "lint", "file-size"}
)
REMOTE_JUST_RECIPES = frozenset(
    {
        "ci",
        "ci-quality",
        "salad-ci-quality",
        "salad-ci-general-affected",
        "salad-ci-environment-generation",
        "salad-ci-genesis-affected",
        "salad-ci-genesis-full",
        "salad-ci-forced-failure",
        "test",
        "test-general",
        "test-environment-generation",
        "test-genesis",
        "test-genesis-qualification",
        "test-rendering",
    }
)
BROAD_PYTEST_TARGETS = frozenset(
    {
        "tests",
        "tests/environment_generation",
        "tests/general",
        "tests/genesis",
        "tests/rendering",
    }
)
RENDER_COMMAND_PREFIX = (
    "uv",
    "tool",
    "run",
    "--from",
    "rust-just==1.56.0",
    "just",
)
_RECIPE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def validate_validation_command(command: Sequence[str]) -> tuple[str, ...]:
    """Allow known validation recipes and shell-free focused pytest commands."""
    checked = tuple(command)
    if not checked:
        raise ValueError("provide a validation command")
    if checked[0] == "just":
        if len(checked) >= 2 and checked[1].startswith("render-"):
            if not _RECIPE.fullmatch(checked[1]) or any(
                "\x00" in value for value in checked[2:]
            ):
                raise ValueError("render command is invalid")
            return checked
        if (
            len(checked) == 4
            and checked[1] == "salad-ci-general-shard"
            and all(value.isdigit() for value in checked[2:])
            and 0 <= int(checked[2]) < int(checked[3]) <= 4
        ):
            return checked
        if len(checked) == 2 and (
            checked[1] in (LOCAL_JUST_RECIPES | REMOTE_JUST_RECIPES)
            or checked[1].startswith("ml-cpu-")
        ):
            return checked
        raise ValueError(
            "validation command is not an allowlisted Just check or test recipe"
        )
    if checked[:2] == ("uv", "run") and "pytest" in checked:
        pytest_index = checked.index("pytest")
        if any(
            value not in {"--locked", "--no-sync"} for value in checked[2:pytest_index]
        ):
            raise ValueError("focused pytest validation uses only locked uv run")
        arguments = checked[pytest_index + 1 :]
        broad_target = next(
            (value for value in arguments if value.rstrip("/") in BROAD_PYTEST_TARGETS),
            None,
        )
        if broad_target is not None and broad_target.rstrip("/") == "tests":
            raise ValueError(
                "the cross-tier tests root is ambiguous; select general or Genesis"
            )
        if broad_target is not None:
            return checked
        targets = tuple(
            value
            for value in arguments
            if value.split("::", maxsplit=1)[0].startswith("tests/")
            and value.split("::", maxsplit=1)[0].endswith(".py")
        )
        if not targets:
            raise ValueError(
                "focused pytest validation requires an explicit test file or node"
            )
        return checked
    if checked[: len(RENDER_COMMAND_PREFIX)] == RENDER_COMMAND_PREFIX:
        if len(checked) <= len(RENDER_COMMAND_PREFIX):
            raise ValueError("render command requires a Just recipe")
        recipe = checked[len(RENDER_COMMAND_PREFIX)]
        if not _RECIPE.fullmatch(recipe) or not recipe.startswith("render-"):
            raise ValueError("remote render command requires a render-* recipe")
        if any("\x00" in value for value in checked[len(RENDER_COMMAND_PREFIX) + 1 :]):
            raise ValueError("render arguments cannot contain NUL bytes")
        return checked
    raise ValueError(
        "validation requires an allowlisted Just recipe or focused uv pytest command"
    )
