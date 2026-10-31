# Repository Agent Instructions

Branch, worktree, commit, and pull-request rules come from the
`pr-driven-workflow` skill. This file says what this repository builds, what to
read, how to verify, and what needs the owner.

## What we are building

A robot drives up to a house, lifts a mast with a brush, and washes the windows.
We are building the software that decides which window to do next and then
drives, reaches, and cleans it, with a person only watching.

It works if it finishes the job by itself in simulation. The first version has
to finish three jobs in ten from the easy set: front windows, flat ground. The
second has to finish six in ten ordinary jobs. The final one finishes nine in
ten of a mixed set (the three levels are P0, P1 and P2). The highest one reached
is the result.

There is no physical robot yet. A simulated number is not a claim about the real
world.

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
