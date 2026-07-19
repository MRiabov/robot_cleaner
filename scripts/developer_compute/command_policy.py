"""Shell-free allowlist shared by local, GitHub, and Salad dispatchers."""

from __future__ import annotations

from collections.abc import Sequence

LOCAL_JUST_RECIPES = frozenset({"check", "lint", "file-size"})
REMOTE_JUST_RECIPES = frozenset(
    {
        "ci",
        "ci-quality",
        "test",
        "test-general",
        "test-genesis",
        "test-genesis-qualification",
        "test-rendering",
    }
)
BROAD_PYTEST_TARGETS = frozenset(
    {"tests", "tests/general", "tests/genesis", "tests/rendering"}
)


def validate_validation_command(command: Sequence[str]) -> tuple[str, ...]:
    """Allow known validation recipes and shell-free focused pytest commands."""
    checked = tuple(command)
    if not checked:
        raise ValueError("provide a validation command")
    if checked[0] == "just":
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
    raise ValueError(
        "validation requires an allowlisted Just recipe or focused uv pytest command"
    )
