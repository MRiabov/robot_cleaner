#!/usr/bin/env python3
"""Plan and execute one whole-window cleaning pass on the MuJoCo robot.

The cleaning run entry point. It is a preset of the live review instrument
(`--preset clean`): the same generated scene and the same working-position,
plan, and executor code the interactive `G` key uses. The cleaning order is
window-wide and top-first: a dedicated top-frame pass, then horizontal pane
coverage bands that cross the whole window, then repeated corner scrubs.

The run is repeatable given the seed, the window, and the standoff. It writes
the plan, the measured pane coverage, and an optional recording. `--viewer`
draws the run's own plan and marks each credited stroke.
"""

from __future__ import annotations

import sys
from pathlib import Path

_MANUAL_VERIFICATION_ROOT = Path(__file__).resolve().parents[3]
if str(_MANUAL_VERIFICATION_ROOT) not in sys.path:
    sys.path.insert(0, str(_MANUAL_VERIFICATION_ROOT))

from review_scene import main as review_main  # noqa: E402

_HERE = Path(__file__).resolve().parent


def main() -> int:
    return review_main(["--preset", "clean", *_defaults(sys.argv[1:])])


def _without_preset(argv: list[str]) -> list[str]:
    """Drop a caller's --preset; this entry point fixes its own."""
    filtered: list[str] = []
    skip = False
    for argument in argv:
        if skip:
            skip = False
        elif argument == "--preset":
            skip = True
        else:
            filtered.append(argument)
    return filtered


def _defaults(argv: list[str]) -> list[str]:
    """Keep this entry point's output and log paths, and pass the rest on."""
    forwarded = _without_preset(argv)
    if "--seed" not in forwarded:
        forwarded.extend(("--seed", "801"))
    if "--profile" not in forwarded:
        forwarded.extend(("--profile", "dublin-operable-windows"))
    if "--artifacts-dir" not in forwarded:
        forwarded.extend(("--artifacts-dir", str(_HERE / "artifacts" / "clean-window")))
    if "--logs-path" not in forwarded:
        forwarded.extend(("--logs-path", "logs/mujoco-clean.jsonl"))
    return forwarded


if __name__ == "__main__":
    raise SystemExit(main())
