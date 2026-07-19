"""Convert one pytest JUnit report into a compact main-health tier result."""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path


def failing_nodes(junit_path: Path) -> tuple[str, ...]:
    if not junit_path.exists():
        return ()
    root = ET.parse(junit_path).getroot()
    failed: list[str] = []
    for case in root.iter("testcase"):
        if case.find("failure") is None and case.find("error") is None:
            continue
        failed.append(_node_id(case))
    return tuple(sorted(set(failed)))


def test_durations(junit_path: Path) -> dict[str, float]:
    """Read per-node seconds for the next authoritative sharding baseline."""
    if not junit_path.exists():
        return {}
    root = ET.parse(junit_path).getroot()
    return {
        _node_id(case): float(case.attrib.get("time", "0"))
        for case in root.iter("testcase")
    }


def _node_id(case: ET.Element) -> str:
    classname = case.attrib.get("classname", "")
    name = case.attrib.get("name", "")
    if classname.startswith("tests."):
        return f"{classname.replace('.', '/')}.py::{name}"
    return f"{classname}::{name}" if classname else name


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tier", required=True)
    parser.add_argument("--junit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(
            {
                "schema_version": "tier-result-v1",
                "tier": arguments.tier,
                "junit_present": arguments.junit.exists(),
                "failing_nodes": failing_nodes(arguments.junit),
                "durations_seconds": test_durations(arguments.junit),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
