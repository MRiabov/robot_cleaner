# Agent Task: Migrate Canonical CI To Salad-Hosted GitHub Runners

Status: In progress
Owner: Maksym Riabov
Branch: `feature/salad-github-runners`
Base: PR #209, then retarget `main` after #209 merges

## Outcome

Canonical PR, `main`, and main-health jobs execute as standard ephemeral GitHub
Actions jobs on Salad without consuming GitHub-hosted minutes. Native Salad
queues remain available for dirty/unpushed development and renders.

## Source Requirements

- Owning architecture: [developer compute](../../software/developer-compute.md)
- Related decisions: [0013](../../decisions/0013-salad-developer-compute.md),
  [0015](../../decisions/0015-salad-hosted-github-actions-runners.md)

## Dependencies

- PR #209 supplies the final native-queue A/B baseline and must merge first.
- Protected `salad` secret `SALAD_GITHUB_RUNNER_ADMIN_TOKEN` must be a
  fine-grained PAT restricted to this repository with Administration write.

## In Scope

- Pinned runner image and one-job ephemeral supervisor.
- Separate fixed Salad runner groups and SQLite lifecycle route.
- Two-runner pilot, A/B canary/activation, 2/0 warm floor, four-runner burst,
  six-instance ceiling, ten-minute retention/downscale, and 25-minute stop.
- Direct Actions quality, general matrix, Genesis, JUnit, and main-health jobs.
- Trusted-source, credential-isolation, cancellation, and loss behavior.

## Out Of Scope

- Replacing native developer/render dispatch.
- Executing fork PR source on self-hosted runners.
- GitHub-independent CI or a second CI product.
- Removing native CI rollback code before multiple direct-runner runs are green.

## Contracts And Invariants

- Only OVH lifecycle jobs can read the PAT from the protected environment.
- Repository jobs never inherit the PAT or any Salad/GHCR credential.
- GitHub owns job state; SQLite stores route state only.
- A candidate route activates only after two real job canaries.
- No group mutation occurs while its label has queued/running work.
- Desired replicas across both runner groups never exceed six.
- Runner binaries never auto-update.

## Acceptance Scenarios

### Scenario: warm concurrent CI

- Given two active warm runners and two unrelated trusted PRs,
- When both workflows reach compute,
- Then GitHub assigns jobs concurrently and no lifecycle contention blocks them.

### Scenario: image rollout under load

- Given old-slot jobs are running,
- When a new runner image is required,
- Then two inactive-slot runners start, canary, and activate without mutating the
  old slot or exceeding six desired instances.

### Scenario: cancellation and loss

- Given an assigned job,
- When GitHub cancels it or an idle runner disappears,
- Then the job has one authoritative conclusion, the container registers a
  clean successor, and no duplicate terminal evidence is created.

## Required Verification

```bash
just check
uv run --locked pytest -q tests/general/tooling/test_salad_actions_runner.py \
  tests/general/tooling/test_salad_actions_control.py \
  tests/general/tooling/test_salad_workflows.py \
  tests/general/tooling/test_salad_main_health.py
```

Live acceptance must record runner labels, group versions/images, capacity,
workflow/job timestamps, cancellation, artifacts, and PAT leak scans.

## Demonstration Or Evaluation Artifacts

- Two-runner `salad-actions-pilot.yml` logs and artifacts.
- One selective PR run, one full four-shard run, one `main` run, and one
  authoritative main-health artifact set.
- A cancellation/re-registration observation and one idle-runner replacement.

## Documentation Impact

- Supersede the canonical-CI portion of ADR 0013 with ADR 0015.
- Update developer-compute architecture, runbook, and quality standards.

## Completion Checklist

- [x] Pinned ephemeral runner image and supervisor implemented.
- [x] Transactional A/B lifecycle controller implemented.
- [x] Canonical workflow and pilot contracts implemented.
- [x] Focused contract tests and `just check` pass locally.
- [ ] Protected PAT provisioned without exposing its value.
- [ ] Live pilot and failure acceptance complete.
- [ ] Multiple PR and `main` runs are green.
- [ ] Native CI-only queue plumbing removed in a follow-up after rollback window.
