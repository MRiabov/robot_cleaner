# Agent Task: Offload ordinary CI to Lightning Studio

Status: Implemented; PR CI in progress
Owner: Maksym Riabov
Branch: `feature/lightning-ci-runners`
Base: `origin/main`

## Outcome

Up to three repository-scoped GitHub Actions listeners in the persistent
Lightning CPU Studio accept static-quality and simulator-neutral general-test
jobs alongside the OVH ordinary runner. Genesis integration remains restricted
to the dedicated OVH Genesis runner. Five simultaneously active pull-request
workflows therefore have four ordinary scheduling lanes instead of one when
Genesis-affecting changes reserve the OVH runner roles.

## Source Requirements

- Product requirement: Not applicable; CI scheduling does not change product behavior.
- Implementation milestone: Repository-wide verification requirements.
- Owning architecture: [Software quality standards](../../software/quality-standards.md).
- Related infrastructure: [OVH self-hosted runners](ci-ovh-self-hosted-runners.md).

## Dependencies

- One persistent x86_64 Lightning CPU Studio with SSH and lifecycle coordinates
  configured as described by the [development runner guide](../lightning-studio.md).
- Repository-administrator authority to create a short-lived GitHub Actions
  registration token.
- The existing OVH runner carrying `robot-ci-genesis` remains online.

## In Scope

- Reproducible installation of one to three GitHub Actions listeners in the Studio.
- Automatic listener restart through Lightning's persistent `on_start.sh` hook.
- Ordinary-only GitHub labels and separate Actions work directories.
- One xdist worker per Lightning general-test job.
- Canonical quality, CI, and Lightning-runner documentation.
- Live registration and a concurrent ordinary-job scheduling demonstration.

## Out Of Scope

- Genesis integration, rendering, or qualification on Lightning.
- Replacing the OVH host or its authoritative daily Genesis backstop.
- Organization-wide runners or use by another repository.
- Perfect CPU arbitration between manually dispatched development renders and
  GitHub Actions jobs; avoid launching both three-wide pools simultaneously.

## Contracts And Invariants

- Lightning listener names are `lightning-ci-1` through `lightning-ci-3`.
- Every listener carries `robot-ci`, `robot-ci-ordinary`, and
  `robot-ci-lightning`. None carries `robot-ci-genesis`.
- The listener count defaults to three and rejects a value above three.
- Each listener owns a distinct installation and `_work` directory. A
  process-held `flock` prevents duplicate listeners for the same registration.
- Each listener owns a persistent `uv` cache and project environment beneath
  its Actions tool directory. Lightning jobs do not upload or restore dependency
  archives through GitHub's cache service. Concurrent listeners must never
  mutate one shared package archive cache or project environment.
- The initial GitHub runner archive is selected by an explicit version and
  SHA-256. GitHub's normal runner self-update behavior remains enabled.
- The short-lived registration token enters through standard input and is
  cleared after registration. GitHub's generated repository-runner credentials
  persist inside the Studio and extend the Studio's trust boundary to this
  private repository.
- The managed on-start block preserves unrelated Studio startup commands and
  starts every configured listener after a Studio restart.
- General tests receive `PYTEST_XDIST_AUTO_NUM_WORKERS=1` when `RUNNER_NAME`
  identifies a Lightning listener. OVH ordinary jobs retain two workers.
- Genesis retains the `robot-ci-genesis` label and cannot select Lightning.
- If every Lightning listener is offline, GitHub queues ordinary jobs for the
  remaining OVH runner rather than weakening or skipping a required gate.

## Acceptance Scenarios

### Scenario: queued ordinary jobs use cloud overflow

- Given: The three Lightning listeners and the OVH ordinary listener are online.
- When: At least four workflows expose quality or general jobs concurrently.
- Then: GitHub assigns ordinary jobs across all four listeners without waiting
  for the OVH Genesis listener.

### Scenario: Genesis remains on its canonical host

- Given: A change selects Genesis integration.
- When: GitHub evaluates the Genesis job labels.
- Then: Only the OVH listener carrying `robot-ci-genesis` can accept the job.

### Scenario: Studio restart recovers listeners

- Given: Lightning stops or restarts the Studio.
- When: Lightning executes the persistent on-start hook.
- Then: Each configured listener is started once and returns online without a
  new registration token.

### Scenario: unsafe capacity or archive input fails closed

- Given: Provisioning requests four listeners or supplies a mismatched archive hash.
- When: The provisioner validates or downloads the runner archive.
- Then: It exits before registering or starting the invalid configuration.

## Model And Data Work

Not applicable.

## Required Verification

```bash
bash -n scripts/provision_lightning_github_runners.sh
uv run --locked pytest -q \
  tests/general/test_lightning_ci_runner_contract.py \
  tests/general/test_lightning_studio.py
just check
```

Additional verification:

- Confirm `lightning-ci-1`, `lightning-ci-2`, and `lightning-ci-3` are online in
  the GitHub repository runner API with ordinary labels and no Genesis label.
- Confirm at least two ordinary jobs execute concurrently on distinct Lightning
  listener names.
- Confirm the existing `robot-ci-2` remains the only Genesis-capable listener.

## Demonstration Or Evaluation Artifacts

Live provisioning on 2026-07-18 registered `lightning-ci-1`,
`lightning-ci-2`, and `lightning-ci-3` with the required ordinary labels and no
Genesis label. The repository runner API reported all three online; the
existing `robot-ci-2` remained the only listener with `robot-ci-genesis`.

The first scheduling demonstration exposed three jobs at the same instant and
GitHub assigned all three Lightning listeners at `2026-07-18T11:12:33Z`:

| Run | Job | Runner | Completion |
| --- | --- | --- | --- |
| [main run 29642122434](https://github.com/MRiabov/robot_cleaner/actions/runs/29642122434) | Python static quality | `lightning-ci-1` | `11:15:56Z` |
| [main run 29642122434](https://github.com/MRiabov/robot_cleaner/actions/runs/29642122434) | General affected tests | `lightning-ci-2` | `11:16:02Z` |
| [PR run 29642131788](https://github.com/MRiabov/robot_cleaner/actions/runs/29642131788) | Python static quality | `lightning-ci-3` | `11:15:56Z` |

Those first jobs all failed during dependency preparation because the three
listeners inherited uv's user-global `~/.cache/uv` and concurrently extracted
Torch into the same cache. The accepted remediation does not move that cache
through GitHub. It gives every listener a persistent `UV_CACHE_DIR` and
`UV_PROJECT_ENVIRONMENT` beneath its own Actions tool directory and disables
setup-uv's GitHub dependency cache on Lightning.

All three final edge-local environments were prepared concurrently with
`uv sync --locked --all-groups --no-install-project`:

| Runner | Warm duration | uv cache | Project environment |
| --- | ---: | ---: | ---: |
| `lightning-ci-1` | 42 s | 3.6 GB | 3.6 GB |
| `lightning-ci-2` | 44 s | 3.6 GB | 3.6 GB |
| `lightning-ci-3` | 43 s | 3.6 GB | 3.6 GB |

The post-remediation [PR run
29642664842](https://github.com/MRiabov/robot_cleaner/actions/runs/29642664842)
proved warm reuse. Static quality passed on `lightning-ci-3` in six seconds.
The general tier on `lightning-ci-1` resolved 139 packages in 1 ms and checked
136 packages in 2 ms without a dependency download. Its first attempt passed
348 tests before one residential composition sweep exceeded the fixed
30-second function timeout while another Studio listener was busy. An isolated
rerun passed all 774 tests in 20 minutes 13 seconds.

The result accepts runner correctness, independent edge caches, recovery, and
three-way scheduling. It also records a capacity limitation: a forced-full
general tier on one of three listeners sharing four Studio vCPUs misses the
15-minute warm-full target even without weakening the 30-minute hard bound.
Ordinary affected-test overflow remains the intended fast-feedback workload;
a larger Studio is required before claiming three-wide forced-full throughput.
No generated simulation artifact is required.

## Documentation Impact

- Update [software quality standards](../../software/quality-standards.md) with
  the multi-provider ordinary-CI topology.
- Update the [Lightning Studio guide](../lightning-studio.md) with provisioning,
  recovery, trust, and failure semantics.
- Link this overflow contract from the OVH runner task.

## Open Decisions And Escalation Points

- If three simultaneous ordinary jobs increase makespan or memory pressure over
  two listeners, retain the implementation but provision two listeners until a
  larger CPU Studio is selected.
- Moving Genesis to Lightning requires separate environment-parity evidence and
  an explicit canonical-runner decision; this task does not authorize it.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are not applicable to this tooling.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and reviewer focus.
