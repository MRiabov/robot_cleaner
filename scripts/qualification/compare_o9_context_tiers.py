"""Compare fresh-process tiered and all-rigid O9 benchmark records."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.evidence.context_tiering import (
    M8ContextTierMeasurement,
    compare_context_tiers,
)


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--tiered", type=Path, required=True)
    parser.add_argument("--all-rigid", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    tiered = M8ContextTierMeasurement.model_validate_json(
        arguments.tiered.read_text(encoding="utf-8")
    )
    all_rigid = M8ContextTierMeasurement.model_validate_json(
        arguments.all_rigid.read_text(encoding="utf-8")
    )
    comparison = compare_context_tiers(tiered, all_rigid)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        comparison.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    print(arguments.output)
    return 0 if comparison.accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
