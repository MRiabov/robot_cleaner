"""Audit a versioned source catalog against DQA-10 through DQA-22 demand."""

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceCatalog,
)
from robot_cleaner.evaluation.infrastructure.corpus.data_supply import (
    audit_downstream_data_supply,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser()
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--acceptance",
        action="store_true",
        help="allow complete accepted evidence to pass instead of fixture-only mode",
    )
    options = parser.parse_args(arguments)
    catalog = DataSourceCatalog.model_validate_json(options.sources.read_text())
    report = audit_downstream_data_supply(
        f"dqa-9-downstream-supply:{catalog.catalog_revision}:{catalog.digest}",
        catalog.sources,
        fixture_only=not options.acceptance,
    )
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return 0 if report.passes else 1


if __name__ == "__main__":
    raise SystemExit(main())
