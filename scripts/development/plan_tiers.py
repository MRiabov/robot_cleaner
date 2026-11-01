"""Plan the CI test matrix from the paths a change touches.

Each tier builds a different slice of the product, so a change reaches a tier
only when it touches a path that tier's tests import. The rules below follow
the scene feature's import closure: the generated-scene tier builds complete
scenes, so it runs for the scene, the OpenUSD export, the hardware definition,
and the shared, policy, runtime, evaluation, and window-order modules those
tests import. It does not
run for the MuJoCo backend or a script, because no generated-scene test imports
them.

The plan is conservative in the direction that matters: a path it does not
classify runs every tier. A new top-level directory therefore cannot silently
skip a test that would have caught its change. A path under `docs/`, `plans/`,
or a `*.md` file reaches no tier, because the repository checks in `quality`
already read every document.

The workflow reads two outputs: `matrix`, a JSON array of test-matrix entries
for the tiers this change reaches, and `full`, whether testmon may narrow the
general tier. The module is a CI verb, not a check: it proves no fact about the
repository, so it does not belong in `run_checks.py`.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field


class Tier(StrEnum):
    """One pytest tier, named as its CI check is named."""

    GENERAL = "general"
    GENERATED_SCENE = "environment-generation"
    MUJOCO = "mujoco"


class TierRun(BaseModel):
    """One matrix entry: a tier, where its tests live, and how it runs."""

    tier: Tier
    paths: str = Field(min_length=1, description="the test directory to run")
    workers: str = Field(min_length=1, description="the pytest-xdist worker count")
    testmon: bool = Field(
        description="whether the baseline may narrow this tier to affected tests"
    )


class TierPlan(BaseModel):
    """The matrix the workflow runs, and whether it may narrow the general tier."""

    full: bool = Field(description="true when testmon must not narrow the general tier")
    runs: tuple[TierRun, ...] = Field(
        description="the selected tiers, in dependency order"
    )


def _test_directory(tier: Tier) -> str:
    """Return the test directory whose name follows the tier's check name."""
    return f"tests/{tier.value.replace('-', '_')}"


TIER_RUNS: dict[Tier, TierRun] = {
    Tier.GENERAL: TierRun(
        tier=Tier.GENERAL,
        paths=_test_directory(Tier.GENERAL),
        workers="auto",
        testmon=True,
    ),
    Tier.GENERATED_SCENE: TierRun(
        tier=Tier.GENERATED_SCENE,
        paths=_test_directory(Tier.GENERATED_SCENE),
        workers="4",
        testmon=False,
    ),
    Tier.MUJOCO: TierRun(
        tier=Tier.MUJOCO,
        paths=_test_directory(Tier.MUJOCO),
        workers="1",
        testmon=False,
    ),
}
TIER_ORDER: tuple[Tier, ...] = (
    Tier.GENERAL,
    Tier.GENERATED_SCENE,
    Tier.MUJOCO,
)
ALL_TIERS = frozenset(TIER_ORDER)

DOCUMENT_PREFIXES = ("docs/", "plans/")
SCENE_SOURCE = "src/robot_cleaner/simulation/scene/"
SIMULATION_INFRASTRUCTURE_SOURCE = "src/robot_cleaner/simulation/infrastructure/"
MUJOCO_SOURCE = "src/robot_cleaner/simulation/mujoco/"
# These packages are imported by both a generated scene's tests and the MuJoCo
# backend's, so a change in one reaches both tiers. The hardware definition is
# here through the window plan both tests build a scene for.
BOTH_TIERS_SOURCE = (
    "src/robot_cleaner/simulation/hardware_definition/",
    "src/robot_cleaner/shared/",
    "src/robot_cleaner/policy/",
    "src/robot_cleaner/runtime/",
    "src/robot_cleaner/orchestration/",
)


def _is_document(path: str) -> bool:
    """Return whether *path* is a document the repository checks already read."""
    return path.endswith(".md") or path.startswith(DOCUMENT_PREFIXES)


def _tiers_for_test_path(path: str) -> frozenset[Tier]:
    """Return the tiers a change under `tests/` reaches."""
    if path.startswith("tests/general/"):
        return frozenset({Tier.GENERAL})
    if path.startswith(_test_directory(Tier.GENERATED_SCENE)):
        return frozenset({Tier.GENERATED_SCENE})
    if path.startswith(_test_directory(Tier.MUJOCO)):
        return frozenset({Tier.MUJOCO})
    if path.startswith("tests/qualification/"):
        # The policy qualification suite runs on demand; no CI tier owns it.
        return frozenset()
    # Shared fixtures reach every tier, and an unknown test directory is
    # treated like shared machinery.
    return ALL_TIERS


def _tiers_for_source_path(path: str) -> frozenset[Tier]:
    """Return the tiers a change under `src/robot_cleaner/` reaches."""
    if path.startswith(MUJOCO_SOURCE):
        return frozenset({Tier.GENERAL, Tier.MUJOCO})
    if path.startswith(SIMULATION_INFRASTRUCTURE_SOURCE):
        return frozenset({Tier.GENERAL, Tier.GENERATED_SCENE})
    if path.startswith(SCENE_SOURCE) or path.startswith(BOTH_TIERS_SOURCE):
        return ALL_TIERS
    if path.startswith("src/robot_cleaner/evaluation/"):
        return frozenset({Tier.GENERAL, Tier.GENERATED_SCENE})
    if path in {
        "src/robot_cleaner/simulation/models.py",
        "src/robot_cleaner/simulation/__init__.py",
    }:
        return ALL_TIERS
    # A new package: run everything until its tests name what it reaches.
    return ALL_TIERS


def tiers_for_path(path: str) -> frozenset[Tier]:
    """Return the tiers whose tests the change to *path* can fail."""
    if _is_document(path):
        return frozenset()
    if path.startswith("scripts/"):
        # A script imports the package, and only the general tier's tooling
        # tests import a script; no scene or MuJoCo test does.
        return frozenset({Tier.GENERAL})
    if path.startswith("tests/"):
        return _tiers_for_test_path(path)
    if path.startswith("src/"):
        return _tiers_for_source_path(path)
    if path.startswith(("config/", "assets/")):
        return ALL_TIERS
    # A root file, a dependency, the workflow, or a new top-level directory:
    # the plan cannot know what it reaches, so it runs every tier.
    return ALL_TIERS


def plan_for_changed_paths(paths: Sequence[str]) -> TierPlan:
    """Return the tiers that a change touching *paths* must run."""
    reached: set[Tier] = set()
    for path in paths:
        reached |= tiers_for_path(path)
    return TierPlan(
        full=any(not path.endswith((".py", ".md")) for path in paths),
        runs=tuple(TIER_RUNS[tier] for tier in TIER_ORDER if tier in reached),
    )


def plan_all_tiers() -> TierPlan:
    """Return the complete plan every push to main and manual dispatch runs."""
    return TierPlan(full=True, runs=tuple(TIER_RUNS[tier] for tier in TIER_ORDER))


def read_changed_paths(path: Path) -> tuple[str, ...]:
    """Return the newline-separated paths in *path*, ignoring blank lines."""
    return tuple(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )


def format_github_outputs(plan: TierPlan) -> str:
    """Return the `$GITHUB_OUTPUT` lines the workflow reads."""
    matrix = json.dumps(
        [
            {
                "tier": run.tier.value,
                "paths": run.paths,
                "workers": run.workers,
                "testmon": run.testmon,
            }
            for run in plan.runs
        ],
        separators=(",", ":"),
    )
    full = "true" if plan.full else "false"
    return f"matrix={matrix}\nfull={full}\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Print or publish the plan for the paths a workflow run changed."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--changed",
        type=Path,
        help="a file holding one changed repository path per line",
    )
    source.add_argument(
        "--all",
        action="store_true",
        help="run every tier complete, as a push to main does",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        help="a $GITHUB_OUTPUT file to append the workflow outputs to",
    )
    args = parser.parse_args(argv)

    plan = (
        plan_all_tiers()
        if args.all
        else plan_for_changed_paths(read_changed_paths(args.changed))
    )
    outputs = format_github_outputs(plan)
    if args.github_output is None:
        print(outputs, end="")
    else:
        with args.github_output.open("a", encoding="utf-8") as stream:
            stream.write(outputs)
    tiers = ", ".join(run.tier.value for run in plan.runs) or "none"
    print(f"CI plan: tiers={tiers} full={plan.full}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
