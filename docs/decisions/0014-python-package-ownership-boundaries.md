# 0014: Python Package Ownership Boundaries

Status: Accepted Date: 2026-07-20 Owner: Software architecture Related
requirements: `docs/development/tasks/python-package-hierarchy-refactor.md`
Related architecture: `docs/software/robot-runtime/architecture.md`,
`docs/software/robot-policy/architecture.md`,
`docs/software/simulation/architecture.md` Related pull requests: Pending

## Context

The repository accumulated implementation modules in flat `domain`, `policy`,
`runtime`, and `simulation` directories. Those locations mixed immutable value
contracts, a neutral 3D scene description, procedural simulated-environment
construction, policy decisions, runtime authority, and end-to-end workflows.
The ambiguous ownership made dependency direction difficult to see and allowed
simulation to become the accidental owner of concepts needed by a future
real-world deployment.

Simulation is one executor of a policy. A physical deployment is another. Both
need stable control/job contracts and may consume the same neutral scene model,
but only simulation procedurally constructs test environments and materializes
them in Genesis.

## Decision Drivers

- Make responsibility and allowed dependencies visible in import paths.
- Keep shared contracts and neutral scene definitions independent of execution.
- Prevent policy and runtime authority from depending on Genesis or simulated
  construction.
- Preserve all serialized fields, semantic identifiers, deterministic seeds, and
  safety behaviour.
- Make regressions mechanically detectable rather than dependent on review
  convention.

## Considered Options

### Keep broad flat packages

This minimizes immediate import churn but retains ambiguous ownership and makes
future physical execution depend on simulation-shaped concepts.

### Use an `application` package for workflows

This is conventional, but in this repository the name obscures that the layer
coordinates policy, runtime authority, adapters, evidence, and scenarios rather
than representing a user-facing application.

### Use explicit responsibility packages and `orchestration`

This creates a larger atomic migration but communicates both ownership and the
one-way dependency graph directly.

## Decision

Adopt the hierarchy defined by the related refactor task. Shared immutable
interfaces live in `contracts`; simulator-independent 3D definitions, geometry,
and queries live in `scene`; data/evidence records live in `evaluation`; policy
decisions live in `policy`; deterministic command authority and hardware-facing
ports live in `runtime`; procedural construction and simulator adapters live in
`simulation`; complete use cases live in `orchestration`.

`simulation.environment` owns environment construction logic, while `scene`
owns the resulting declarative 3D model. Genesis remains a downstream
materializer. Package roots contain no implementation modules, imports name leaf
modules, and milestone identifiers do not appear in Python filenames. Static
general-tier tests enforce these rules.

## Consequences

### Positive

- A future real-world perception or reconstruction path can produce the neutral
  scene model without importing simulation.
- Policy and runtime dependency violations fail in ordinary general-tier tests.
- File paths remain stable when roadmap milestone ownership changes.
- End-to-end execution is clearly distinguished from policy decisions.

### Negative Or Cost

- The cutover changes many internal imports and checked-in command paths
  atomically.
- Contributors must choose an owning responsibility before adding a module.
- Cross-object construction and validation require explicit transfer objects
  between scene and simulation packages.

### Follow-Up Work

- Keep the package-boundary tests aligned when a new top-level architectural
  layer is deliberately approved.
- Record any future exception as a superseding decision rather than a
  package-level re-export.

## Validation And Revisit Trigger

Validation consists of the static layout/dependency gates, import and CLI smoke
tests, complete general and Genesis tiers, and stale-path searches specified in
the refactor task. Revisit this decision if physical deployment needs a shared
contract that cannot fit in `contracts`, `scene`, or a narrow runtime port
without creating a dependency cycle.
