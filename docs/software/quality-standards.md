# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must be strongly typed, with strict static checking required in pre-commit and CI.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat typing, formatting, linting, file-size, and test gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Documentation-only changes may skip these Python gates; workflow, dependency, configuration, source, test, and asset changes must run them.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.
