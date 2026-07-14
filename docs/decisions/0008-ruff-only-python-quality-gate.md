# 0008: Ruff-Only Python Quality Gate

Status: Accepted
Date: 2026-07-14
Owner: Maksym Riabov
Related requirements: [Software quality standards](../software/quality-standards.md)
Related architecture: [MVP software stack](../software/stack.md), [Software implementation plan](../software/implementation-plan.md)
Related pull requests: TBD

## Context

The repository previously ran Ruff for formatting and linting and basedpyright
in strict mode for static type compatibility. The requested developer workflow
uses Ruff alone. Ruff supplies annotation-presence and import-hygiene rules,
but it is not a Python type checker: it does not verify call compatibility,
generic arguments, narrowing, protocols, or the consistency of annotations
across module boundaries.

Genesis APIs are dynamically typed at the simulator adapter boundary. The
`ANN401` rule is therefore excluded only for modules under
`src/robot_cleaner/simulation/genesis/`; it remains active elsewhere.

## Decision Drivers

- Use one fast Python formatting and linting tool in local hooks and CI.
- Keep explicit function annotations and deterministic import ordering.
- Record the loss of static compatibility analysis rather than overstating the
  coverage Ruff provides.

## Considered Options

### Option 1: Retain Ruff And Strict basedpyright

This keeps broad static compatibility checking while using Ruff for linting.
It retains a second quality tool and does not satisfy the requested Ruff-only
workflow.

### Option 2: Ruff-Only Gate With Annotation And Import Rules

Ruff formats code and enforces correctness/style rules, import ordering, and
function-annotation presence. It removes the separate type-checking runtime,
but cannot detect incompatible annotated values.

## Decision

Select Option 2 for P0. Remove basedpyright from the development dependencies,
pre-commit hooks, Just recipes, and CI dependency chain. Configure Ruff with
its existing `E4`, `E7`, `E9`, and `F` rules plus `I` (imports) and `ANN`
(function annotations). `ANN401` is ignored only in the dynamic Genesis adapter
tree. Tests continue to validate executable behavior and contracts.

## Consequences

### Positive

- Local hooks and CI use Ruff for all Python formatting and lint checks.
- Function annotation regressions and unsorted imports fail the same gate.
- Removing basedpyright also removes its Node runtime dependency from the lock.

### Negative Or Cost

- The gate no longer verifies static type compatibility.
- A bad annotated call, invalid narrowing, protocol mismatch, or incompatible
  generic use may reach tests instead of being rejected statically.

### Follow-Up Work

- Keep new and changed Python behavior covered by deterministic tests.
- If static compatibility failures become material, create a new decision
  record before selecting a type checker.

## Validation And Revisit Trigger

Validate the replacement with `just ci-general` and `just ci`, which exercise
the configured Ruff gate plus the existing file-size and test tiers. Revisit
this decision when a defect that a static type checker would have caught
escapes Ruff and the test suite, or when a P0 milestone explicitly requires
static compatibility analysis.
