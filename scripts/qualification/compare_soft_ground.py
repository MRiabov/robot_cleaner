"""Compare rigid-Terrain and localized-PBD M8 experiment records."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.evidence.soft_ground import (
    SoftGroundMeasurement,
    compare_soft_ground,
)


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--rigid", type=Path, required=True)
    parser.add_argument("--localized-pbd", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    rigid = SoftGroundMeasurement.model_validate_json(
        arguments.rigid.read_text(encoding="utf-8")
    )
    localized_pbd = SoftGroundMeasurement.model_validate_json(
        arguments.localized_pbd.read_text(encoding="utf-8")
    )
    comparison = compare_soft_ground(rigid, localized_pbd)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        comparison.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    print(arguments.output)
    return 0 if comparison.gate_complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
