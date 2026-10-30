# Agent Task: Run CI on two self-hosted x86_64 runners

Status: Superseded by Salad native-queue CI; retained as historical evidence
Owner: Maksym Riabov
Branch: `ci/ovh-self-hosted-runners`
Base: `origin/main`

This task no longer describes active repository CI.
[infrastructure ADR 01](../../infrastructure/ADR.md#01-ci-runs-on-the-salad-native-job-queue)
and the [developer-compute architecture](../../software/developer-compute.md)
retire the OVH runner services, labels, and daily workflow. Do not provision or
route new work through this contract.

## Outcome

Two repository-scoped GitHub Actions runners execute at most two CI jobs in
parallel on one Ubuntu 24.04 x86_64 host without consuming GitHub-hosted runner
minutes. The host setup is reproducible without committing registration tokens
or granting workflow jobs root access. Warm-cache change-triggered runs target
five minutes by executing affected tests and recorded failures with a
first-failure cap per pytest tier. At 14:00 Dublin time, daily CI executes every
test tier without that cap when `main` has advanced since its last completed
daily attempt.

Checked-in derived qualification evidence is deliberately excluded from the
ordinary pull-request gate. A separate scheduled and manually dispatchable
`Qualification evidence` workflow verifies that evidence against current inputs
at 15:00 Dublin time, so digest drift remains visible without blocking feature
integration on a generated hash mismatch.

## Source Requirements

- Product requirement: Not applicable; CI execution does not change product
  behavior.
- Implementation milestone: Repository-wide verification requirements.
- Owning architecture:
  [Software quality standards](../../software/quality-standards.md).
- Related decisions:
  [Ruff-only quality gate](../../general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool).

## Dependencies

- One four-vCPU, 8 GB x86_64 VPS running Ubuntu 24.04.
- Repository-administrator authority to register self-hosted runners.

## In Scope

- Reproducible host provisioning and SSH hardening.
- Two resource-constrained, repository-scoped runner services.
- Ordinary CI routing through the `robot-ci` label and memory-heavy simulator
  routing through one `robot-ci-genesis` runner.
- Removal of per-job root package installation from CI.
- Verification that two jobs can execute concurrently.
- Cached execution-dependency selection for general and Genesis tests.
- A scheduled and manually dispatchable authoritative full run.

## Out Of Scope

- Autoscaling or ephemeral VM lifecycle management.
- Organization-wide runners or runners shared with untrusted repositories.
- ARM64 support; the locked OpenUSD runtime requires Linux x86_64 wheels.

Ordinary CI may additionally use the separately owned
[Lightning overflow runners](ci-lightning-overflow-runners.md). That extension
does not change this task's OVH host contract or move Genesis off its dedicated
OVH listener.

## Contracts And Invariants

- CPU and memory are shared at host level. A single active job may use the full
  machine; with two active runners, Linux shares the host rather than leaving
  capacity idle behind per-service ceilings.
- Pytest uses at most two xdist workers for ordinary jobs and one for Genesis
  integration or rendering jobs.
- The runner account has no `sudo` authority.
- Password and keyboard-interactive SSH authentication are disabled after key
  access is established.
- Only jobs carrying `[self-hosted, Linux, X64, robot-ci]` may select the host;
  jobs that initialize Genesis additionally require `robot-ci-genesis`.
- When Genesis work is selected, static quality and general tests additionally
  require `robot-ci-ordinary`, reserving the Genesis-capable runner. When no
  Genesis work is selected, both runners remain eligible for ordinary jobs.
- Registration tokens enter the provisioning script through standard input and
  are not persisted.
- A missing affected-test database or a dependency, workflow, task-runner, or
  simulator-asset change runs the complete relevant tier.
- Testmon's recorded failures are rerun automatically; native `--last-failed`
  is not combined with testmon because that disables affected-test selection.
- Pull-request and push runs stop the general and Genesis tiers independently
  after the first failure. Scheduled and manually dispatched full runs are
  exhaustive.
- General affected-test jobs retain a 15-minute timeout. Changes that force the
  complete general tier receive a 150-minute bound so a valid exhaustive run is
  not terminated at the selective-feedback limit.
- Genesis affected-test jobs retain a 30-minute timeout. Changes that force the
  complete Genesis tier receive a 75-minute bound for the complete scene suite.
- A daily completion marker is keyed by the exact default-branch commit. Test
  failures create the marker after every tier completes, while cancellation or
  timeout does not.
- Change-triggered rendering is limited to rendering-owned tests,
  implementation, and command code. Geometry, assets, robot definitions,
  dependencies, and unrelated CI changes wait for the daily visual backstop.

## Acceptance Scenarios

### Scenario: two CI jobs execute concurrently

- Given: Both runner services are online and idle.
- When: A workflow exposes at least two runnable jobs.
- Then: GitHub assigns one job to each runner and both complete within their
  resource limits.

### Scenario: Genesis work is serialized per host

- Given: Both runner services are online and ordinary work may select either.
- When: Multiple Genesis integration or rendering jobs are ready.
- Then: Only the runner carrying `robot-ci-genesis` accepts them, while the
  ordinary runner remains available and at most one Genesis job runs on the
  host.

### Scenario: provisioning receives invalid or missing authority

- Given: The provisioning script receives no registration token or an invalid
  checksum.
- When: Provisioning starts.
- Then: The script fails closed before configuring a runner service.

### Scenario: a narrow Python change receives fast feedback

- Given: The pull request or branch has a warm affected-test database.
- When: Python implementation or test code changes without changing broad CI,
  dependency, task-runner, or simulator-asset inputs.
- Then: Static checks run, testmon selects affected tests and recorded failures,
  and unaffected tests wait for the daily full run.

### Scenario: daily CI preserves complete coverage

- Given: A selective run may miss a dependency outside executed Python code.
- When: The 14:00 `Europe/Dublin` schedule observes a default-branch SHA that
  has not completed a prior daily attempt, or a full manual dispatch runs.
- Then: Every general, Genesis, and rendering test executes without a failure
  cap and the general and Genesis affected-test databases are refreshed.

### Scenario: unchanged daily CI avoids repeated work

- Given: The current default-branch SHA has a completed daily-attempt marker.
- When: The next 14:00 `Europe/Dublin` schedule starts without a new commit.
- Then: The preflight job completes and all quality and test jobs are skipped.

### Scenario: interrupted daily CI retries

- Given: A scheduled full run is cancelled or one of its tiers times out.
- When: No new commit lands before the next daily schedule.
- Then: No completion marker exists and the complete daily suite is attempted
  again.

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

The
[GitHub Actions execution](https://github.com/MRiabov/robot_cleaner/actions/runs/29393075557)
demonstrates that `robot-ci-1` and `robot-ci-2` accept jobs concurrently. The
Python quality and Genesis CPU jobs began together on separate services, and the
queued Genesis rendering job started as soon as the Python quality slot became
available. The rendering gate passed end to end in 2 minutes 8 seconds.

Both runner cgroups initially peaked at approximately 3.0 GiB during concurrent
execution. They recorded memory-pressure reclamation but zero hard-limit,
out-of-memory, or out-of-memory-kill events.

The Python quality gate remains red because the current repository baseline
fails 42 scene-generation tests. A local run reproduced the same 42 failures
and 235 passes, principally through
`O1_FRONTAGE_GRADE_MISSING_DATUM_OBJECT`; this infrastructure change neither
skips nor weakens those gates.

The first Genesis CPU run reached the inherited 15-minute timeout while
compiling an empty cache and persisted 293 MB of bounded scene-cache data. A
subsequent two-worker run reached the 30-minute timeout because both workers
loaded Genesis and Torch while the suite's named xdist group kept the material
tests sequential. The earlier per-service cgroup accumulated more than 700,000
memory-high events and used approximately 2 GB swap without an OOM kill.
Genesis jobs now use one worker, have the host's single Genesis-capable runner,
share the host's memory pool, and skip scene-cache traversal when GitHub cancels
the job.

The follow-up
[shared-memory execution](https://github.com/MRiabov/robot_cleaner/actions/runs/29396013768)
completed Genesis CPU integration in 19 minutes 21 seconds without sustained
memory pressure or material swap use. It also demonstrated that nine
Genesis-materializing O1 tests were incorrectly owned by the general path and
that the full general tier takes approximately nine minutes. The affected-test
policy keeps those expensive complete tiers in the daily backstop and selects
only dependencies and recorded failures on ordinary changes.

The broad assembly execution on PR `#115` subsequently exceeded both the
original 15-minute general-job bound and interim 30- and 60-minute bounds while
still running without a reported test failure. At 30 minutes the two-worker run
had completed 45% of 316 tests. A matching exhaustive local two-worker run
completed in 107 minutes 9 seconds; its only failure was a variable wall-clock
Hypothesis deadline, not a failed stability invariant. Forced-full general runs
therefore use a 150-minute timeout; ordinary affected-test runs keep the
15-minute bound and five-minute warm-cache target. The same assembly broadened
the forced-full Genesis suite to 47 tests and reached its twenty-first test
after 24 minutes. A matching single-worker local run passed all 47 tests in 52
minutes 18 seconds, so forced-full Genesis runs use a 75-minute bound while
affected runs retain 30 minutes.

## Documentation Impact

The software quality standards record the persistent runner host contract and
the bounded parallelism applied to pytest.

## Open Decisions And Escalation Points

- Revisit ephemeral runners only if untrusted contributors gain workflow-write
  authority.
- Increase host memory only if a serialized, single-worker Genesis run still
  creates sustained host-level memory pressure.
- The five-minute target is steady-state, not a promise for cold caches,
  forced-full changes, daily runs, or the current 42-failure baseline. Fixing
  that baseline is required before failure reruns can consistently meet it.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are not applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
