# Documentation

Documentation is organized by architectural ownership:

- [Product requirements](./product/prd.md): product behavior, users,
  constraints, stories, and acceptance criteria independent of implementation.
- [Hardware architecture](./hardware/architecture.md): mechanical, electrical,
  water, sensing, power, and physical-stability design.
- [Robotic policy architecture](./software/robot-policy/architecture.md):
  closed-loop policy state, hierarchy, proposal representations, feedback,
  replanning, and paper-capability traceability.
- [Robot runtime](./software/robot-runtime/architecture.md): firmware boundary,
  on-robot execution, state, commands, local control, and safety integration.
- [AI/ML architecture](./software/ai-ml/architecture.md): learned perception,
  action proposal, reconstruction, reasoning, data, and evaluation.
- [Platform architecture](./software/platform/architecture.md): deferred/no-op
  placeholder; no platform implementation is defined yet.
- [Simulation architecture](./software/simulation/architecture.md): Genesis,
  robot dynamics models, scenarios, latency verification, and HIL.
- [Software implementation plan](./software/implementation-plan.md): tactical P0
  milestones, feature dependencies, pull-request boundaries, and acceptance
  gates.
- [MVP software stack](./software/stack.md): language, libraries, tooling, and
  developer-experience choices.
- [Software quality standards](./software/quality-standards.md): repository-wide
  implementation and verification standards.
- [Agent task template](./development/task-template.md): persistent task scope,
  contracts, acceptance scenarios, and completion criteria for coding agents.
- [M9 implementation tracker](./development/tasks/m9-implementation-tracker.md):
  authoritative detailed delivery state, dependency order, blocker routing,
  evidence, and acceptance checklist for the policy-ready simulation and data
  handoff.
- [Robotic policy execution tracker](./development/tasks/robotic-policy-execution-tracker.md):
  56 initial dependency-ordered delivery batches beneath Milestones 9 through
  22, beginning with the policy-ready simulation/data handoff and continuing
  through real-model probes, embodied-trajectory data, iterative reliability
  remediation, a sealed 90% autonomous-completion qualification, and one
  data-adequacy/upstream-remediation gate per milestone.
- [Architecture decision records](./decisions/README.md): process and template
  for consequential implementation decisions.
- [Procedural-environment research](./research/procedural-environments/):
  real-world configuration references and decomposition inputs for generated
  scenarios.
- [Images](./images/): images referenced by documentation.
- [WindowCleaner paper](./paper/README.md): IEEE manuscript source and its
  referenced design figures; research targets are traced into the PRD and
  implementation plan, which remain the executable product/delivery contracts.

Place a decision in the narrowest document that owns it. Link across boundaries
instead of maintaining duplicate definitions.
