# Repository Assistant Instructions

Branch, worktree, commit, and pull-request rules come from the
`pr-driven-workflow` skill. This file says what this repository builds, what to
read, how to verify, and what needs the owner.

## We work docs-first

Every change starts as a document change. Write the change to the specification
in `docs/` first, then stop and wait for the owner's review. Implement only
after that review; implementation that runs ahead of an unreviewed document
change is not a complete change.

## What we are building

A four-wheeled robot cleans house windows with a mast-mounted brush. We are
building the model-backed policy that decides which window to clean and then
drives, reaches, and cleans it, with a person watching rather than driving.

The job completion rate on a frozen policy qualification suite is the measure:
30% of `EASY` jobs, then 60% of `STANDARD`, then 90% of the mixed set. The
highest tier reached is the result. Nothing here is a physical robot, and a
simulated rate is not a claim about physical operation.

## Start here

1. [docs/README.md](docs/README.md) is the router: every canonical document and
   the reading order. Read it, then the one document that owns the area you are
   changing.
2. [Development principles](docs/development-principles.md): how a change is
   specified, reviewed, and verified.
3. [Development context](docs/development-context.md): what is true now, what is
   assumed, and which gaps block the next step.
4. [The build order](docs/development-plan.md#the-build-order): what is built
   next and what closes each step.
5. [The product requirements](docs/prd.md): what the product must do.

## Naming

Naming follows [the glossary rule](docs/glossary.md#the-rule). A newly coined
name is not a term yet: put it under
[Proposed additions](docs/glossary.md#proposed-additions) until the owner
approves it, even when the code already spells it that way.

## Verify before committing

- The gate runs from the `pre-commit` hook: `git commit` checks the staged files
  and refuses the commit on a failure, so the commit is the run. A fresh
  checkout installs the hook once with `uv run --locked pre-commit install`.
- `uv run --locked pre-commit run --all-files` is the whole-tree form, for files
  that changed outside a commit; it is not a second run before one.
- Run at most a hundred focused simulator-neutral tests locally. CI owns the
  complete tiers.
- A change to scene build, entity creation, solver participation, or a step-time
  budget reports its measurement with the change.

## Ask before deciding

Stop and ask the owner when the work would change:

- a product requirement or an acceptance criterion;
- the P0/P2 split;
- a fixed-rule safety invariant;
- an alternative the architecture leaves to a decision gate.
