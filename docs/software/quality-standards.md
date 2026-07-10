# Software Quality Standards

1. Production Python must be strongly typed; run `basedpyright` in strict mode as a required pre-commit and CI check.
2. Deterministic software and AI/ML plumbing must have strong `pytest` coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. Use `uv` for dependency management, locked environments, and command execution.
5. Use `ruff` as the standard formatter and linter, enforced locally and in CI.
6. CI must repeat typing, linting, file-size, and test gates so bypassed local hooks cannot merge non-compliant code.
