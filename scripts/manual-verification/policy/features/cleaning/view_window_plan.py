#!/usr/bin/env python3
"""Draw one whole-window cleaning plan in the 3D scene.

The plan-only entry point for the cleaning manual-verification case. It is a
preset of the live review instrument (`--preset plan`): the same generated
scene, the same measured mast at the working position, and the same planner the
run uses. Every stroke is a line on its region's face; the next five uncredited
strokes, the reward window, are drawn brighter than the rest
([manual verification](../../../../../../docs/policy/features/cleaning/manual-verification.md)).

The window is the viewer's, so the left button orbits, the right button pans, and
the wheel zooms. The plan is compiled into the machine's visual geom group, so
the viewer's Rendering panel shows and hides it. `C` copies the diagnostics,
`Esc` or `Q` quits. The run writes `window-plan.json` beside the entry point,
and `--headless` writes it without opening a window.

`--without-support` draws the plan with the chassis as spawned, for a machine
that cannot yet enter mast operation. It says so loudly and records
`support_prepared: false`: the view is then a plan review, not the run's plan.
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
    return review_main(["--preset", "plan", *_defaults(sys.argv[1:])])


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
        forwarded.extend(("--artifacts-dir", str(_HERE / "artifacts" / "window-plan")))
    if "--logs-path" not in forwarded:
        forwarded.extend(("--logs-path", "logs/window-plan.jsonl"))
    return forwarded


if __name__ == "__main__":
    raise SystemExit(main())
