"""Execute one allowlisted manual GitHub Actions job without shell evaluation."""

from __future__ import annotations

import argparse
import shlex
import subprocess
from pathlib import Path
from typing import Sequence

from scripts.development.compute.command_policy import validate_validation_command
from scripts.development.compute.salad_source import apply_salad_source_overlay
from scripts.development.lightning_studio import validate_relative_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--command", required=True)
    parser.add_argument("--overlay", type=Path)
    parser.add_argument("--artifact-path")
    arguments = parser.parse_args(argv)
    if arguments.overlay is not None:
        apply_salad_source_overlay(arguments.overlay, Path.cwd())
    command = validate_validation_command(tuple(shlex.split(arguments.command)))
    if arguments.artifact_path:
        validate_relative_path(arguments.artifact_path)
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
