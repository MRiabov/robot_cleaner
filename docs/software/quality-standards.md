# Software Quality Standards

Tool and library choices are defined in the [Software Stack](./stack.md).

1. Production Python must use explicit function annotations. Ruff enforces annotation presence and import hygiene in pre-commit and CI; tests remain responsible for executable contract verification.
2. Deterministic software and AI/ML plumbing must have strong test coverage; model quality is validated through capability-specific evals rather than line coverage.
3. Python files should remain under 800 lines; the required pre-commit hook warns at 800-1199 lines and fails at 1200 or more, with narrow exclusions for generated or vendored files.
4. CI must repeat formatting, linting, annotation, and file-size gates for every change that could affect the implementation, so bypassed local hooks cannot merge non-compliant code. Change-triggered CI must run tests affected by the change plus failures recorded by the same affected-test cache and stop each pytest tier after its first failure; a daily run must execute every test tier without that failure cap when `main` has advanced since its last completed daily attempt. Documentation-only changes may skip Python gates.
5. New code should not introduce competing tools for an already selected responsibility without an explicit stack decision.

Repository CI executes on two persistent, repository-scoped Linux x86_64
runners sharing one four-vCPU, 8 GB host. Both runners carry the `robot-ci`
label and may therefore execute two ordinary jobs concurrently. Exactly one
runner also carries `robot-ci-genesis`; both Genesis integration and rendering
jobs require that label, limiting the host to one Genesis-initializing job at a
time. The other runner carries `robot-ci-ordinary`. When Genesis work is
selected, static quality and general tests require the ordinary label so they
cannot occupy the Genesis runner and delay the memory-heavy gate. Without
Genesis work, both runners remain eligible for ordinary jobs. Ordinary jobs
receive two xdist workers. Genesis jobs receive one because
their process-global tests already share a sequential xdist group and another
worker would duplicate Torch and Genesis memory without parallelizing the gate.

The services do not receive independent CPU or memory cgroup ceilings. A lone
job may use all four host vCPUs and the RAM not required by the operating
system; when both services are active, Linux schedules them against the shared
machine. Pytest worker limits still bound duplicate interpreter and dependency
state rather than reserving CPU cores. The dedicated host's 8 GB RAM and
host-level swap form one shared pool, so the serialized Genesis job may use the
memory that the concurrently running ordinary job does not need. The host must
provide Ubuntu 24.04, `git`, `curl`, `jq`, and the headless `libegl1`, `libgl1`,
and `libxrender1` runtimes before accepting jobs; workflow jobs do not have
passwordless `sudo`. Use
`scripts/provision_github_actions_host.sh` to reproduce this host contract.
Registration tokens are short-lived secrets supplied over standard input and
are never stored in repository configuration.

Change-triggered CI targets five minutes with a warm affected-test cache.
`pytest-testmon` records executed-code dependencies separately for the general
and Genesis tiers and always reruns tests that failed in the restored database.
Its state is cached first by pull request or branch and then restored from the
latest default-branch baseline. A missing database runs the complete selected
tier to build one. Dependency, workflow, task-runner, and simulator-asset
changes also force the relevant complete tier because those inputs can alter
execution outside Python coverage tracking. Pull-request and push runs apply
`--maxfail=1` independently to the general and Genesis tiers, including when
one of those broad changes forces a complete tier. Local verification is not
failure-capped.

Change-triggered rendering runs only for rendering-owned tests, the Genesis
rendering implementation, or the render command. Geometry, simulator assets,
robot definitions, non-rendering tests, dependencies, and CI configuration do
not trigger this specialized visual-regression gate; their rendering impact is
covered by the conditional daily full suite.

At 14:00 `Europe/Dublin`, scheduled CI compares the current default-branch SHA
with a completion marker for the last daily attempt. An unchanged SHA consumes
only the short preflight job and skips all quality and test jobs. A changed SHA
runs every general, Genesis, and rendering test without a failure cap while
refreshing affected-test data. Ordinary test failures still mark the attempt
complete; cancellation or timeout does not, so an interrupted unchanged SHA is
retried the next day. A manually dispatched full run always executes and does
not create or consult the daily marker. These full runs are the authoritative
backstop for dynamic imports, external assets, and other dependencies that
execution coverage may not observe. The five-minute target does not apply to a
cold cache, a forced-full change, the daily run, or a large inherited failure
set. Selective CI must never be presented as P0 policy qualification or used to
alter a qualification denominator.
