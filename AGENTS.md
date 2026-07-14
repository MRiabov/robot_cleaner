# Repository Agent Instructions

## Mission

The current repository objective is the P0 software-only robotics-policy milestone defined in the [software implementation plan](docs/software/implementation-plan.md). The required outcome is at least 90% successful autonomous job completion by the combined paper-faithful model-backed policy on the frozen held-out Genesis qualification suite, under passive human supervision and without routine human driving, target selection, alignment confirmation, exception approval, or per-pane completion confirmation.

P0 validates runtime behavior, deterministic safety and stability, simulation integration, autonomous policy, and business-relevant job execution. It does not claim physical readiness or real-world cleaning quality.

## Current Delivery Position

- Milestones 1–2, M4, and M6 have deterministic runtime/policy foundations.
  M3 is reopened under [`M3-R1`](docs/development/tasks/p0-genesis-robot-mobility.md):
  its adapter and mast endpoints exist, but its robot remains a partial
  placeholder with fixed visual-only wheels, invisible support proxies, direct
  free-base velocity writes, and direct mast endpoint assignment. M3 must first
  model the complete articulated robot, then make its represented wheels and
  working assemblies move in Genesis, prove the low-resolution compliant brush
  contact, and only then bind those mechanisms to runtime.
  M5's deterministic cleaning policy and M7's boundary/navigation contracts
  remain useful references, but their final Genesis acceptance is suspended
  until `M3-R1` and their motion-backed reruns pass. None of these is evidence
  that a model-backed policy has met the P0 autonomy gate.
- Milestone 8 is in recovery. Its [delivery tracker](docs/development/tasks/m8-implementation-tracker.md)
  is authoritative: no 3D object batch is accepted, and earlier schematic
  review outputs must not be reused as completed Genesis-scene evidence.
- Milestones 9–22 are the dependency-ordered route from the M8/M9 data handoff
  through model-backed capabilities, integrated reliability remediation, and
  the sealed 90% qualification. Their current execution state belongs in the
  [robotic policy execution tracker](docs/development/tasks/robotic-policy-execution-tracker.md).

Do not describe deterministic/oracle demos, prototype M8 artifacts, passing
unit tests, or schema-valid stubs as model-backed policy qualification. The P0
gate remains unmet until the frozen-suite result satisfies the documented
denominator and safety requirements.

## Canonical Documents

Read the documents that own the area being changed before editing:

- [Product requirements](docs/product/prd.md) own product behavior, priorities, and acceptance criteria.
- [Software implementation plan](docs/software/implementation-plan.md) owns delivery order, milestone scope, and tactical acceptance gates.
- [Robotic policy architecture](docs/software/robot-policy/architecture.md) owns closed-loop policy state, hierarchy, action proposals, feedback, replanning, and paper-capability traceability.
- [Robot runtime architecture](docs/software/robot-runtime/architecture.md) owns runtime state, command authority, safety integration, and hardware-facing contracts.
- [Simulation architecture](docs/software/simulation/architecture.md) owns Genesis integration, simulation timing, scenarios, dynamics, and transfer boundaries.
- [AI/ML architecture](docs/software/ai-ml/architecture.md) owns model proposals, perception, reconstruction, reasoning, and evaluation.
- [Hardware architecture](docs/hardware/architecture.md) owns physical geometry, mass, stability inputs, and hardware constraints.
- [MVP software stack](docs/software/stack.md) owns language and tool choices.
- [Software quality standards](docs/software/quality-standards.md) own repository-wide verification expectations.
- [M8 environment delivery tracker](docs/development/tasks/m8-implementation-tracker.md) owns M8's recovery state, delivery order, and 3D acceptance evidence.
- [M3 Genesis robot model and motion remediation](docs/development/tasks/p0-genesis-robot-mobility.md) owns the complete articulated model, wheel/mast movement and compliant-brush gates, and downstream M5/M7 reacceptance.
- [Robotic policy execution tracker](docs/development/tasks/robotic-policy-execution-tracker.md) owns the M9–M22 delivery batches, data-adequacy gates, remediation routing, and policy-qualification execution state.

Put a decision in the narrowest document that owns it. Link to other documents instead of duplicating their content.

## Before Starting Work

1. Read this file and the documents owning the requested change.
2. Inspect `git status`, the current branch, existing worktrees, and repository-local instructions.
3. Keep the primary checkout on `main`.
4. Fetch `origin` and create a feature worktree from the intended remote base. Prefer:

   ```bash
   scripts/create_worktree.sh <branch> [base]
   ```

5. Work, test, commit, push, and open the PR from the feature worktree.
6. Confirm the task has an observable outcome, explicit scope, acceptance scenarios, and known dependencies. Use [the task template](docs/development/task-template.md) for substantial work.

Never implement production-bound changes directly in the primary checkout or an integration branch.

## Required Architecture Boundaries

- Policy and runtime code must not import Genesis APIs. Genesis implements simulator-neutral environment contracts.
- Genesis owns reset, stepping, and simulation time. Policy and scenario behavior must not depend on wall-clock progression.
- AI/ML components produce bounded proposals. Deterministic runtime safety decides whether a proposal is current, authorized, stable, collision-free, and executable.
- Low-confidence, stale, missing, or safety-relevant uncertain inputs fail closed.
- Workflow state and physical motion mode are separate dimensions.
- Chassis driving and mast operation are mutually exclusive in v1.
- Semantic boundary inference and deterministic boundary enforcement are separate responsibilities. Model or prompt compliance alone never authorizes motion.
- Runtime contracts use stable semantic identifiers rather than simulator-specific indexes.
- Stochastic tests and scenarios use fixed seeds and record their parameters.
- Structured events, faults, and rejection reason codes are preferred over behavior encoded only in formatted log messages.
- The P0 autonomous-success denominator includes every completion-eligible frozen
  qualification attempt, including timeouts, model/provider failures, safe
  autonomous-incomplete outcomes, and missing results. Never rerun, drop,
  relabel, or replace a failed attempt to improve the rate.
- A result below the 90% gate routes through a named reliability-remediation
  batch to the earliest data, model, policy, integration, runtime, scenario, or
  evaluation owner. Do not tune on the sealed qualification suite; a failed
  qualification suite becomes regression data and the next attempt uses a new
  preregistered held-out suite.

## P0 And P2 Boundary

P0 may implement Python contracts, simulated state, deterministic authorization, fakes, Genesis adapters, model-worker interfaces, policy behavior, and evaluation artifacts.

Do not pull these P2 concerns into P0 without an approved scope or architecture change:

- Physical firmware or motor-controller implementations.
- Raspberry Pi packaging or board-specific integration.
- UART, USB serial, or CAN production transports.
- Native operator applications or production remote-supervisor applications.
- Fleet services, accounts, billing, databases, or subscription infrastructure.
- Hardware-in-the-loop, physical calibration, or formal sim-to-real validation.
- Production CAD-to-dynamics automation.
- Detailed fluid, dirt, streak, or real cleaning-quality simulation.

P0 still models the contracts and failure semantics needed to represent later physical behavior.

## Implementation Standards

- Use Python 3.12 or later and the tools already selected in `pyproject.toml`.
- Keep production Python explicitly annotated and passing the configured Ruff checks.
- Use Pydantic at external, file, configuration, model, simulator, or hardware boundaries. Prefer lighter typed structures for trusted internal high-rate data.
- Keep source files under the repository size thresholds.
- Do not add a competing formatter, linter, type checker, package manager, task runner, validation library, or test runner without a documented stack decision.
- Do not pre-create speculative modules. Add a module when its owning behavior is implemented.
- Prefer deterministic unit tests for logic, integration tests for delivered behavior, and scenario evaluations for policy/model quality.
- Name tests after observable requirements or safety invariants.
- Keep changes within the task scope; do not combine opportunistic refactors with feature work.
- Stubs may validate serialization, process, timeout, and failure plumbing only;
  they do not satisfy model-backed perception, reconstruction, reasoning,
  action, or autonomy work.
- Every ML task must name the business hypothesis, material model
  responsibility, model/weight/license provenance, data and splits,
  training/adaptation/checkpoint method, inference compute/latency, actual
  deterministic baseline, oracle upper bound, ablations, and downstream policy
  effects.
- When model or policy work reveals inadequate scenes, labels, calibration,
  temporal alignment, trajectories, task truth, or data plumbing, stop the
  downstream work and repair the earliest owning source. Do not filter failures,
  inject oracle truth, hard-code examples, or silently narrow scope to keep the
  current milestone moving.

## Verification

Before committing a completed batch, run:

```bash
just check
```

Use `just ci` to reproduce the complete CI setup and check sequence. Add narrower recipes only when the relevant test category exists.

Every implementation PR must include:

- Tests for successful behavior and meaningful failure paths.
- The exact validation commands run.
- Documentation updates when behavior, contracts, architecture, configuration, or operating assumptions change.
- Reproducible seeds and parameter or model revisions for stochastic scenario results.
- An executable demonstration or evaluation artifact when the milestone requires one.

## Documentation And Decisions

Update canonical documentation when shipped behavior changes it. Use a decision record based on [the decision template](docs/decisions/template.md) when a consequential choice affects contracts, coordinate frames, formats, numerical conventions, dependencies, or multiple later milestones.

Do not create a decision record for ordinary local implementation choices.

Stop and request direction when required work would:

- Change a product requirement or milestone acceptance criterion.
- Cross the documented P0/P2 boundary.
- Weaken a deterministic safety invariant.
- Introduce a new major framework, service, model provider, or deployment boundary.
- Select between consequential alternatives for which the architecture deliberately defines a decision gate.
- Require secrets, external authority, physical hardware, or production data not already supplied.

## Git And Pull Requests

- Use one feature branch and worktree per coherent changeset.
- Start from `origin/main` unless a task explicitly identifies a dependent feature branch.
- Keep dependent PRs visibly linked and state their merge order.
- Commit completed batches with concise messages matching repository history.
- Never commit `.env` files, credentials, virtual environments, dependency trees, caches, generated simulation output, model weights, or runtime state.
- Use the pull request template and identify requirements, validation, artifacts, deferred work, and reviewer focus.
- A task is not complete merely because code was generated; required checks and acceptance behavior must pass.
