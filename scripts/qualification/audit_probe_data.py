"""Audit exact M10 probe inputs against accepted DQA-9 source identities."""

from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from robot_cleaner.evaluation.infrastructure.corpus.data_adequacy import (
    DataSourceCatalog,
)
from robot_cleaner.evaluation.infrastructure.corpus.probe_adequacy import (
    M10ProbeProgram,
    audit_m10_probe_data,
)


def main(arguments: list[str] | None = None) -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--program", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--acceptance",
        action="store_true",
        help="allow complete accepted evidence to pass instead of fixture-only mode",
    )
    options = parser.parse_args(arguments)
    source_catalog = DataSourceCatalog.model_validate_json(
        options.sources.read_text(encoding="utf-8")
    )
    program = M10ProbeProgram.model_validate_json(
        options.program.read_text(encoding="utf-8")
    )
    report = audit_m10_probe_data(
        f"dqa-10:{program.program_revision}:{program.digest}",
        source_catalog,
        program,
        acceptance_mode=options.acceptance,
    )
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_bytes(report.canonical_bytes + b"\n")
    print(f"passes={str(report.passes).lower()} digest={report.digest}")
    return 0 if report.passes else 1


if __name__ == "__main__":
    raise SystemExit(main())
