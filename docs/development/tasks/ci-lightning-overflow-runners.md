# Agent Task: Offload CI to Lightning Studio

Status: Superseded by Salad native-queue CI; retained as historical evidence
Owner: Maksym Riabov
Branch: `feature/lightning-ci-runners`
Base: `origin/main`

This task no longer describes active repository CI.
[infrastructure ADR 01](../../infrastructure/ADR.md#01-ci-runs-on-the-salad-native-job-queue)
retires the Lightning GitHub Actions listeners and labels. Lightning remains an
explicit manual development fallback only; do not provision new CI listeners.

## Outcome

Up to three repository-scoped GitHub Actions listeners, each on its own
persistent four-vCPU Lightning Studio, accept static-quality, simulator-neutral
general-test, and sequential Genesis/rendering jobs alongside the OVH runners.
Five simultaneously active pull-request workflows therefore use independent
machines instead of contending processes on one OVH host.

## Source Requirements

- Product requirement: Not applicable; CI scheduling does not change product
  behavior.
- Implementation milestone: Repository-wide verification requirements.
- Owning architecture:
  [Software quality standards](../../software/quality-standards.md).
- Related infrastructure:
  [OVH self-hosted runners](ci-ovh-self-hosted-runners.md).

## Dependencies

- One to three persistent x86_64 Lightning CPU Studios with unique SSH and
  lifecycle coordinates configured as described by the [development runner
  guide](../lightning-studio.md).
- Repository-administrator authority to create a short-lived GitHub Actions
  registration token.
- The existing OVH runner carrying `robot-ci-genesis` remains online as a
  backstop.

## In Scope

- Reproducible installation of one GitHub Actions listener per Studio across a
  fleet of one to three independent Studios.
- Automatic listener restart through Lightning's persistent `on_start.sh` hook.
- Ordinary and Genesis GitHub labels with separate Actions work directories.
- Four xdist workers per Lightning general-test job, one per machine vCPU.
- Canonical quality, CI, and Lightning-runner documentation.
- Live registration and a concurrent ordinary-job scheduling demonstration.

## Out Of Scope

- Canonical Genesis qualification on Lightning.
- Replacing the OVH host or its authoritative daily Genesis backstop.
- Organization-wide runners or use by another repository.
- Perfect CPU arbitration between manually dispatched development renders and
  GitHub Actions jobs; avoid launching both three-wide pools simultaneously.

## Contracts And Invariants

- Lightning listener names are `lightning-ci-1` through `lightning-ci-3`.
- Every listener carries `robot-ci`, `robot-ci-ordinary`, `robot-ci-genesis`,
  and `robot-ci-lightning`.
- The fleet contains one to three unique Studio name/SSH pairs and assigns
  exactly one listener to each Studio. Duplicate machine coordinates fail
  closed.
- Each listener owns a distinct installation and `_work` directory. A
  process-held `flock` prevents duplicate listeners for the same registration.
- Each listener owns a persistent `uv` cache, lockfile-keyed project
  environment, Genesis scene cache, and Quadrants compilation cache beneath
  its Actions tool directory. Lightning jobs do not upload or restore these
  edge artifacts through GitHub's cache service. Concurrent listeners must
  never mutate one shared cache or project environment.
- The initial GitHub runner archive is selected by an explicit version and
  SHA-256. GitHub's normal runner self-update behavior remains enabled.
- The short-lived registration token enters through standard input and is
  cleared after registration. GitHub's generated repository-runner credentials
  persist inside each Studio and extend each Studio's trust boundary to this
  private repository.
- Each managed on-start block preserves unrelated Studio startup commands and
  starts that Studio's sole configured listener after a restart.
- Lightning ordinary jobs receive four xdist workers on their independent
  four-vCPU machines. OVH ordinary jobs retain two because their host also owns
  the Genesis service.
- Genesis retains the `robot-ci-genesis` label and may select any Lightning
  listener or the OVH backstop.
- If every Lightning listener is offline, GitHub queues jobs for the matching
  OVH runner rather than weakening or skipping a required gate.

## Acceptance Scenarios

### Scenario: queued ordinary jobs use cloud overflow

- Given: The three Lightning listeners and the OVH ordinary listener are online.
- When: At least four workflows expose quality or general jobs concurrently.
- Then: GitHub assigns ordinary jobs across all four listeners without waiting
  for the OVH Genesis listener.

### Scenario: Genesis consumes an independent Lightning machine

- Given: A change selects Genesis integration.
- When: GitHub evaluates the Genesis job labels.
- Then: Any idle Lightning listener or the OVH backstop carrying
  `robot-ci-genesis` can accept the job.

### Scenario: Studio restart recovers its listener

- Given: Lightning stops or restarts one fleet Studio.
- When: Lightning executes the persistent on-start hook.
- Then: That Studio's sole listener is started once and returns online without a
  new registration token.

### Scenario: unsafe capacity or archive input fails closed

- Given: Provisioning supplies duplicate Studio coordinates, requests more than
  three Studios, or supplies a mismatched archive hash.
- When: The provisioner validates or downloads the runner archive.
- Then: It exits before registering or starting the invalid configuration.

## Model And Data Work

Not applicable.

## Required Verification

```bash
bash -n scripts/provision_lightning_github_runners.sh
uv run --locked pytest -q \
  tests/general/test_lightning_ci_runner_contract.py \
  tests/general/tooling/test_lightning_studio.py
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

This was a rejected topology demonstration, not final acceptance: all three
listeners were mistakenly placed in one four-vCPU Studio. They shared uv's
user-global `~/.cache/uv`, raced while extracting Torch, and later contended for
the same CPU. Runner-local dependency paths fixed the cache race but could not
make the listeners independent machines.

All three final edge-local environments were prepared concurrently with
`uv sync --locked --all-groups --no-install-project`:

| Runner | Warm duration | uv cache | Project environment |
| --- | ---: | ---: | ---: |
| `lightning-ci-1` | 42 s | 3.6 GB | 3.6 GB |
| `lightning-ci-2` | 44 s | 3.6 GB | 3.6 GB |
| `lightning-ci-3` | 43 s | 3.6 GB | 3.6 GB |

The superseded single-Studio [PR run
29642664842](https://github.com/MRiabov/robot_cleaner/actions/runs/29642664842)
proved warm reuse. Static quality passed on `lightning-ci-3` in six seconds.
The general tier on `lightning-ci-1` resolved 139 packages in 1 ms and checked
136 packages in 2 ms without a dependency download. Its first attempt passed
348 tests before one residential composition sweep exceeded the fixed
30-second function timeout while another Studio listener was busy. An isolated
rerun passed all 774 tests in 20 minutes 13 seconds.

That 20-minute result is evidence for rejecting three listeners on one Studio.
On 2026-07-18 the registrations were replaced onto three independent Studios.
The provider host identity, CPU count, process count, and machine-local warm
state were verified directly:

| Runner | Distinct host | vCPUs | Listener processes | Warm state |
| --- | --- | ---: | ---: | --- |
| `lightning-ci-1` | `ip-10-192-11-81` | 4 | 1 | 232 ms reconcile; 3.6 GB cache, 3.7 GB environment |
| `lightning-ci-2` | `ip-10-192-15-254` | 4 | 1 | 18 s initial warm; 3.6 GB cache and environment |
| `lightning-ci-3` | `vm-1784376838392341899` | 4 | 1 | 28 s initial warm; 3.6 GB cache and environment |

The repository runner API reported all three online and idle after migration.
Final acceptance now requires the pushed workflow to repeat concurrent
scheduling with two xdist workers on the independent machines. No generated
simulation artifact is required.

## Documentation Impact

- Update [software quality standards](../../software/quality-standards.md) with
  the multi-provider ordinary-CI topology.
- Update the [Lightning Studio guide](../lightning-studio.md) with provisioning,
  recovery, trust, and failure semantics.
- Link this overflow contract from the OVH runner task.

## Open Decisions And Escalation Points

- If three independent Studios do not improve makespan, compare their measured
  machine allocation and per-job timing before changing pytest concurrency.
- Moving Genesis to Lightning requires separate environment-parity evidence and
  an explicit canonical-runner decision; this task does not authorize it.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are not applicable to this
      tooling.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [x] PR description identifies validation, artifacts, deferred work, and
      reviewer focus.
