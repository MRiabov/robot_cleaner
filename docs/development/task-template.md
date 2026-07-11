# Agent Task: <Outcome>

Status: Proposed
Owner: <name>
Branch: `<type>/<slug>`
Base: `origin/main` or `<dependent branch>`

## Outcome

Describe the observable behavior or repository capability that must exist when the task is complete. Prefer a user-visible, runtime-visible, or test-visible result over an implementation activity.

## Source Requirements

Link the exact product requirements, implementation-plan milestone, architecture sections, safety invariants, and decision records governing this task.

- Product requirement:
- Implementation milestone:
- Owning architecture:
- Related decisions:

## Dependencies

List commits or merged PRs that must exist first. State the required merge order when the task is part of a dependent series.

-

## In Scope

List the behavior, contracts, tests, documentation, and artifacts this task owns.

-

## Out Of Scope

List adjacent behavior the agent must not absorb into this task.

-

## Contracts And Invariants

Define applicable inputs, outputs, state transitions, units, coordinate frames, fault behavior, freshness rules, compatibility constraints, and safety invariants.

-

## Acceptance Scenarios

Write concrete successful and failing cases. Use Given/When/Then when it makes the expected behavior clearer.

### Scenario: <successful outcome>

- Given:
- When:
- Then:

### Scenario: <meaningful failure>

- Given:
- When:
- Then:

## Required Verification

List exact commands and any expected results beyond the universal quality gate.

```bash
just check
```

Additional verification:

-

## Demonstration Or Evaluation Artifacts

Define required CLI output, event stream, scenario manifest, seed, parameter revision, model revision, report, or other review evidence. Write `Not applicable` when the task does not produce an artifact.

## Documentation Impact

Identify canonical documents that must change, or explain why existing documentation remains accurate.

-

## Open Decisions And Escalation Points

List consequential choices the agent must not assume. State what evidence should be collected before requesting a decision.

-

## Completion Checklist

- [ ] Observable outcome is implemented.
- [ ] Success and meaningful failure paths are tested.
- [ ] `just check` passes.
- [ ] Required demonstration or evaluation evidence is reproducible.
- [ ] Structured faults and rejection reasons are used where applicable.
- [ ] Canonical documentation remains accurate.
- [ ] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
