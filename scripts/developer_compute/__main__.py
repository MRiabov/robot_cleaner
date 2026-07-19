"""CLI for the OVH developer-compute controller."""

from __future__ import annotations

import argparse

from scripts.developer_compute.controller import (
    ComputeController,
    ControllerSettings,
    run_controller,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="reconcile once and exit")
    parser.add_argument(
        "--dry-run", action="store_true", help="observe without mutations"
    )
    arguments = parser.parse_args()
    settings = ControllerSettings(dry_run=arguments.dry_run)  # type: ignore[call-arg]
    if arguments.once:
        ComputeController(settings).reconcile_once()
    else:
        run_controller(settings)


if __name__ == "__main__":
    main()
