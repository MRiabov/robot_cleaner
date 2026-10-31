# Repository Agent Instructions

Branch, worktree, commit, and pull-request rules come from the
`pr-driven-workflow` skill. This file says what this repository builds, what to
read, how to verify, and what needs the owner.

## What we are building

A four-wheeled robot cleans house windows with a mast-mounted brush. The
deliverable is a model-backed policy that decides and executes the job, measured
on a frozen held-out simulated suite. The tiers are cumulative: P0 completes at
least 30% of `EASY` jobs, P1 at least 60% of `STANDARD`, and P2 at least 90% of
the mixed suite, with no routine driving, target selection, alignment
confirmation, exception approval, or per-pane completion confirmation. The
highest tier reached is the result.

The work is software-only. A simulated rate is not a claim of physical
readiness or real-world cleaning quality.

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

## Verify before committing

- `just check` must pass.
- Run at most a hundred focused simulator-neutral tests locally. CI owns the
  complete tiers.
- A change to scene build, entity creation, solver participation, or a step-time
  budget reports its measurement with the change.

## Ask before deciding

Stop and ask the owner when the work would change:

- a product requirement or an acceptance criterion;
- the P0/P2 boundary;
- a deterministic safety invariant;
- an alternative the architecture leaves to a decision gate.
