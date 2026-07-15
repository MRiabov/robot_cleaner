# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces annotation presence and import hygiene in pre-commit and CI; tests remain responsible for executable contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat formatting, linting, annotation, file-size, and test gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Documentation-only changes may skip these Python gates; workflow, dependency, configuration, source, test, and asset changes must run them.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.

Repository CI executes on two persistent, repository-scoped Linux x86_64
runners sharing one four-vCPU, 8 GB host. Both runners carry the `robot-ci`
label and are constrained to two vCPUs, 3.5 GB resident memory, and 2 GB swap.
CI sets `PYTEST_XDIST_AUTO_NUM_WORKERS=2` so automatic worker discovery respects
that allocation. The host must provide Ubuntu 24.04, `git`, `curl`, `jq`, and
the headless `libegl1`, `libgl1`, and `libxrender1` runtimes before accepting
jobs; workflow jobs do not have passwordless `sudo`. Use
`scripts/provision_github_actions_host.sh` to reproduce this host contract.
Registration tokens are short-lived secrets supplied over standard input and
are never stored in repository configuration.
