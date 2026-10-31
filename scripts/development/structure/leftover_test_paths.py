"""Test directories the older tree still holds outside the owner path they test.

The rule is `tests/<tier>/<epic>/.../features/<feature>/`, so the path below the
tier names the package the test exercises. A directory listed here predates the
rule. Remove its entry in the change that moves it: the check fails when an
entry no longer names an existing directory, so the list only shrinks.
"""

from __future__ import annotations

LEFT_OVER_TEST_DIRECTORIES = frozenset(
    {
        # Qualification evidence, not a package under src/; the move map sends
        # this file to tests/qualification/evaluation/features/qualification/.
        "tests/qualification/environment",
    }
)
