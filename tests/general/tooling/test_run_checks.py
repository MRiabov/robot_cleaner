"""Unit tests for the parallel check runner; the checks themselves are the gate."""

from __future__ import annotations

import importlib.util
import time

import pytest

from scripts.development.checks.run_checks import (
    CHECKS,
    REPOSITORY_ROOT,
    Check,
    UnknownCheckError,
    report,
    run_checks,
    select_checks,
    skipped_checks,
)


def _target(check: Check) -> str:
    """Return the script path or module name *check* runs."""
    return check.argv[1] if check.argv[0] == "-m" else check.argv[0]


def _script_check(check_id: str, body: str) -> Check:
    """Return a check that runs *body* with this interpreter."""
    return Check(id=check_id, name=check_id, argv=("-c", body))


def test_every_declared_check_points_at_something_that_exists() -> None:
    for check in CHECKS:
        target = _target(check)
        if check.argv[0] == "-m":
            assert importlib.util.find_spec(target) is not None, check.id
        else:
            assert (REPOSITORY_ROOT / target).is_file(), check.id


def test_check_ids_are_unique() -> None:
    ids = [check.id for check in CHECKS]

    assert len(ids) == len(set(ids))


def test_checks_run_at_once_rather_than_one_after_another() -> None:
    checks = tuple(
        _script_check(f"sleep{index}", "import time; time.sleep(0.3)")
        for index in range(4)
    )

    started = time.perf_counter()
    results = run_checks(checks)
    elapsed = time.perf_counter() - started

    assert [result.returncode for result in results] == [0, 0, 0, 0]
    assert elapsed < 1.0, f"four 0.3s checks took {elapsed:.1f}s; they ran one by one"


def test_results_keep_the_order_the_checks_were_given() -> None:
    checks = (
        _script_check("slow", "import time; time.sleep(0.2)"),
        _script_check("fast", "pass"),
    )

    results = run_checks(checks)

    assert [result.check.id for result in results] == ["slow", "fast"]


def test_a_failing_check_is_reported_and_does_not_stop_the_others(
    capsys: pytest.CaptureFixture[str],
) -> None:
    checks = (
        _script_check("passes", "print('fine')"),
        _script_check("fails", "import sys; print('boom'); sys.exit(1)"),
    )

    status = report(run_checks(checks), elapsed_seconds=0.0)
    output = capsys.readouterr().out

    assert status == 1
    assert "passes ... Passed" in output
    assert "fails ... Failed" in output
    assert "boom" in output
    assert "1 of 2 checks passed" in output


def test_a_passing_run_reports_success(capsys: pytest.CaptureFixture[str]) -> None:
    checks = (_script_check("passes", "pass"),)

    status = report(run_checks(checks), elapsed_seconds=0.0)
    output = capsys.readouterr().out

    assert status == 0
    assert "1 of 1 checks passed" in output


def test_a_failure_prints_the_command_that_reproduces_it(
    capsys: pytest.CaptureFixture[str],
) -> None:
    checks = (_script_check("fails", "import sys; sys.exit(1)"),)

    report(run_checks(checks), elapsed_seconds=0.0)
    output = capsys.readouterr().out

    assert "re-run: uv run --locked python -c 'import sys; sys.exit(1)'" in output


def test_selection_keeps_only_the_named_checks() -> None:
    assert [check.id for check in select_checks(["glossary"], set())] == ["glossary"]
    assert [check.id for check in select_checks([], set())] == [
        check.id for check in CHECKS
    ]


def test_skips_remove_a_check_and_an_unknown_name_is_an_error() -> None:
    kept = select_checks([], {"glossary"})

    assert "glossary" not in {check.id for check in kept}
    with pytest.raises(UnknownCheckError):
        select_checks(["no-such-check"], set())


def test_the_pre_commit_skip_variable_still_names_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SKIP", "glossary, dont-say")

    assert skipped_checks() == {"glossary", "dont-say"}
