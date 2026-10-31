# Repository Agent Instructions

The objective, the delivery position, and the architecture are canonical
documents. This file is only the entry rules: what to read, how to start, how to
verify, and what an agent must not decide alone.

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

## Work in a worktree

- Keep the primary checkout on `main`. Fetch `origin` and create a feature
  worktree with `scripts/create_worktree.sh <branch> [base]`.
- Work, test, commit, push, and open the PR from that worktree. Never implement
  production-bound changes in the primary checkout or an integration branch.
- One feature branch and worktree per coherent changeset.

## Verify before committing

- `just check` must pass.
- Run at most a hundred focused simulator-neutral tests locally. CI owns the
  complete tiers; do not run them on a developer laptop.
- A change to scene build, entity creation, solver participation, or a step-time
  budget reports its measurement with the change.

## Do not decide these alone

Stop and ask the owner when the work would:

- change a product requirement or an acceptance criterion;
- cross the P0/P2 boundary;
- weaken a deterministic safety invariant;
- add a major framework, service, model provider, or deployment boundary;
- choose between alternatives the architecture leaves to a decision gate;
- need secrets, external authority, physical hardware, or production data.

## Commit and report

- One commit per completed batch, with a concise message that says why.
- Never commit `.env` files, credentials, virtual environments, caches,
  generated output, model weights, or runtime state.
- Use the pull request template: requirements, validation run, artifacts, and
  deferred work.
