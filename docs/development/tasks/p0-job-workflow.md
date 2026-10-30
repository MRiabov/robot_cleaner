# Agent Task: Deterministic Multi-Window Job Workflow

Status: Complete
Owner: Maksym Riabov
Branch: `feature/p0-job-workflow`
Base: `origin/main`

## Outcome

A deterministic job workflow sequences reachable panes across multiple windows,
continues after skips, and writes replayable event and machine-readable summary
artifacts without coupling policy code to Genesis.

## Source Requirements

- Product requirement:
  [AUT-007](../../product/prd.md#116-ai-perception-and-autonomy) and job
  evidence in
  [Story 9](../../product/prd.md#story-9-job-evidence-and-company-reporting).
- Implementation milestone:
  [Milestone 6](../../software/implementation-plan.md#milestone-6-multi-window-job-execution).
- Owning architecture:
  [cleaning workflow](../../software/robot-runtime/architecture.md#13-cleaning-workflow-software).

## Contracts And Invariants

- Stable job, window, and pane identifiers are mandatory and unique within a
  job.
- Only reachable panes are selected; unreachable panes are skipped with a stable
  reason without resetting the job.
- Sequencing is deterministic: priority descending, then travel cost,
  mast-reposition cost, and pane identifier.
- Every pane transition appends a simulation-time structured event; replay
  reconstructs the same pane state.
- The summary records status counts, intervention count, and
  execution/water/battery estimates from completed or manual-cleaned panes.

## Required Verification

```bash
just check
```

## Delivered Evidence

`uv run --locked robot-cleaner job-demo` writes an append-only job event stream
and a JSON summary artifact. The deterministic unit tests cover the sequencing
cost order, skip-and-continue behavior, replay, summaries, invalid job
membership, and the command-line artifact path.
