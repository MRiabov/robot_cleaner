# Agent Task: Run CI on two self-hosted x86_64 runners

Status: Implemented; merge blocked by pre-existing scene-generation failures
Owner: Maksym Riabov
Branch: `ci/ovh-self-hosted-runners`
Base: `origin/main`

## Outcome

Two repository-scoped GitHub Actions runners execute at most two CI jobs in
parallel on one Ubuntu 24.04 x86_64 host without consuming GitHub-hosted runner
minutes. The host setup is reproducible without committing registration tokens
or granting workflow jobs root access.

## Source Requirements

- Product requirement: Not applicable; CI execution does not change product behavior.
- Implementation milestone: Repository-wide verification requirements.
- Owning architecture: [Software quality standards](../../software/quality-standards.md).
- Related decisions: [Ruff-only quality gate](../../decisions/0008-ruff-only-python-quality-gate.md).

## Dependencies

- One four-vCPU, 8 GB x86_64 VPS running Ubuntu 24.04.
- Repository-administrator authority to register self-hosted runners.

## In Scope

- Reproducible host provisioning and SSH hardening.
- Two resource-constrained, repository-scoped runner services.
- CI routing through the `robot-ci` label.
- Removal of per-job root package installation from CI.
- Verification that two jobs can execute concurrently.

## Out Of Scope

- Autoscaling or ephemeral VM lifecycle management.
- Organization-wide runners or runners shared with untrusted repositories.
- ARM64 support; the locked OpenUSD runtime requires Linux x86_64 wheels.

## Contracts And Invariants

- Each runner receives at most two vCPUs, 3.5 GB resident memory, and 2 GB swap.
- Pytest uses at most two xdist workers per job.
- The runner account has no `sudo` authority.
- Password and keyboard-interactive SSH authentication are disabled after key access is established.
- Only jobs carrying `[self-hosted, Linux, X64, robot-ci]` may select the host.
- Registration tokens enter the provisioning script through standard input and are not persisted.

## Acceptance Scenarios

### Scenario: two CI jobs execute concurrently

- Given: Both runner services are online and idle.
- When: A workflow exposes at least two runnable jobs.
- Then: GitHub assigns one job to each runner and both complete within their resource limits.

### Scenario: provisioning receives invalid or missing authority

- Given: The provisioning script receives no registration token or an invalid checksum.
- When: Provisioning starts.
- Then: The script fails closed before configuring a runner service.

## Model And Data Work

Not applicable.

## Required Verification

```bash
bash -n scripts/provision_github_actions_host.sh
scripts/provision_github_actions_host.sh --help
just check
```

Additional verification:

- Confirm both runner services are online in GitHub.
- Confirm one workflow uses both runner names concurrently.
- Confirm the runner account cannot use passwordless `sudo`.

## Demonstration Or Evaluation Artifacts

The [GitHub Actions execution](https://github.com/MRiabov/robot_cleaner/actions/runs/29393075557)
demonstrates that `robot-ci-1` and `robot-ci-2` accept jobs concurrently. The
Python quality and Genesis CPU jobs began together on separate services, and
the queued Genesis rendering job started as soon as the Python quality slot
became available. The rendering gate passed end to end in 2 minutes 8 seconds.

Both runner cgroups peaked at approximately 3.0 GiB during concurrent
execution. They recorded memory-pressure reclamation but zero hard-limit,
out-of-memory, or out-of-memory-kill events.

The Python quality gate remains red because the current repository baseline
fails 42 scene-generation tests. A local run reproduced the same 42 failures
and 235 passes, principally through
`O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT`; this infrastructure change neither
skips nor weakens those gates.

The first Genesis CPU run reached the inherited 15-minute timeout while
compiling an empty cache and persisted 293 MB of bounded scene-cache data. The
job timeout is 30 minutes on these two-vCPU runners so a new host can complete
its cold bootstrap without removing the existing execution bound.

## Documentation Impact

The software quality standards record the persistent runner host contract and
the bounded parallelism applied to pytest.

## Open Decisions And Escalation Points

- Revisit ephemeral runners only if untrusted contributors gain workflow-write authority.
- Increase host memory or serialize Genesis jobs if measured peak use exceeds the cgroup allocation.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are not applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and reviewer focus.
