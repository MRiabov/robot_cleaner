# The development plan

The build order: what is built next, and the check that closes each step. [The
product requirements](prd.md) say what the product must do; this document says
in what order the work gets built. The two are different axes: the numbered
steps below are **build order**, while the epics and features under
`simulation/`, `policy/`, `runtime/`, and `evaluation/` are **system
structure**. Both are needed, and a step that closes no part of the system is a
step to delete.

Acceptance lives where it is executed: each feature's `testing.md` names its
end-to-end and integration tests. This document names the owning feature and
links to its check; it never restates the check.

## The outcome

The software-only policy is accepted on a three-tier ladder, and the highest
tier reached is the result:

- **P0**, the simple baseline: at least `30 %` of `EASY` jobs complete, or at
  least `80 %` of the required panes in `70 %` of them.
- **P1**: at least `60 %` of `STANDARD` jobs.
- **P2**, the product goal: at least `90 %` successful autonomous
  [job completion](glossary.md#job-completion) by the combined model-backed
  policy on the whole mixed, frozen, never-tuned qualification suite, under
  passive human supervision, with no routine driving, target selection,
  alignment confirmation, exception approval, or per-pane confirmation.

P0 and P1 are software only, and P2 is the same policy measured on the mixed
set. They validate the policy, the runtime, the safety and stability limits, the
simulation, and business-relevant job execution in simulation. They claim no
physical readiness and no real cleaning quality.

## How work proceeds

1. **Each step leaves a working capability.** A step ends with a job that runs
   or a measurement that answers its question, not with unconnected scaffolding.
2. **The policy never imports a simulator.** Policy and runtime depend on typed
   contracts; one adapter per simulator backend implements them.
3. **Authority is fixed before learning.** A model-backed policy proposal is an
   input; the runtime decides whether it may move the robot.
4. **Oracle truth first, then model-backed output.** Prove the mission with the
   job specification, then replace one belief-state field or one policy
   responsibility at a time through
   [prediction origins](glossary.md#prediction-origin) behind the same contract.
5. **Refuse on a doubtful input.** A stale, missing, or uncertain safety input
   stops the action with a reason code; it is never filled from a fallback.
6. **Simulation time, never the wall clock,** decides what happens in a
   scenario.
7. **Record from the first runnable job.** Every attempt leaves an episode trace
   and a job record, so a failure can be replayed and attributed.
8. **The tiers keep their scope.** Firmware, board packaging, applications for
   people, platform services, and transfer engineering are P2.
9. **Data adequacy is a repeated check.** If observations, labels, calibration,
   scene diversity, trajectories, or the job specification cannot carry the
   claim about to be made, downstream work stops, the earliest owning source is
   repaired, and what depended on it is invalidated and regenerated.
10. **Model-backed work carries measured responsibility.** Such a step names
    what the weights observe and own, what software does around it, and which
    job outcome changes. A prediction that only endorses a fixed answer does not
    count.
11. **Progress is measured against a real baseline and an oracle-truth bound.**
    Model-backed work must improve an outcome the product cares about, at
    acceptable latency and cost.
12. **Reliability work continues to closure.** Every failed attempt is
    attributed to its earliest owner — scene, data, perception, estimated map,
    estimator, reasoning, action, policy, runtime, safety, or evaluation — and
    repaired there. The sealed qualification is the only step that cannot be
    retried.

## The build order

Each row is one step in build order. The link names the document that owns
the step: a feature's `README.md`, or an architecture document where the step is
a capability rather than a feature. The owner column names the epic that
delivers it. The acceptance test for a feature step is the `testing.md` beside
its `README.md`, not a second link in this table. A step whose development is on
the integrated policy has no acceptance of its own; its only acceptance is that
policy at step 20.

| # | What it delivers | Priority | Owner |
| --- | --- | --- | --- |
| 1 | [Robot runtime and actuator command lifecycle](runtime/features/command-authorization/README.md) | P0 | runtime |
| 2 | [Safety enforcement and supervision](runtime/features/command-authorization/README.md) | P0 | runtime |
| 3 | [The articulated robot and its motion](simulation/hardware-definition/README.md) | P0 | simulation |
| 4 | [Stability and wind safety](runtime/features/stability/README.md) | P0 | runtime |
| 5 | [Autonomous pane cleaning](policy/features/cleaning/README.md) | P0 | policy |
| 6 | [Multi-window job execution](policy/features/window-order/README.md) | P0 | policy |
| 7 | [Navigation inside the job site edge](policy/features/navigation/README.md) | P0 | policy |
| 8 | [Procedural residential scene generation](simulation/scene/README.md) | P0 | simulation |
| 9 | [Policy-ready simulation and data handoff](simulation/steps/io-contracts.md) | P0 | simulation |
| 10 | [Policy contracts and record types](policy/architecture.md) | P0 | policy |
| 11 | [The oracle reference policy and its closed loop](policy/architecture.md) | P0 | policy |
| 12 | [The first measured prediction comparisons](policy/experiments/README.md) | P0 | policy |
| 13 | [2D perception](policy/perception.md) | P1 | policy |
| 14 | [3D detection and persistent scene identity](policy/perception.md) | P1 | policy |
| 15 | [The estimated map, localization, and belief state](policy/perception.md) | P1 | policy |
| 16 | [Terrain and support estimation](policy/perception.md) | P1 | policy |
| 17 | [Job completion, wind, brush contact, hose, and water estimation](policy/features/cleaning/README.md) | P1 | policy |
| 18 | [Slow reasoning over the job site](policy/architecture.md) | P1 | policy |
| 19 | [Fast embodied action and cleaning supervision](policy/features/navigation/README.md) | P1 | policy |
| 20 | [The integrated model-backed policy](evaluation/features/qualification/README.md) | P0 | policy |
| 21 | [Reliability evaluation and repair](evaluation/features/qualification/README.md) | P2 | evaluation |
| 22 | [The sealed 90% qualification and the paper result](evaluation/features/qualification/README.md) | P2 | evaluation |
| 23 | Narrow-passage mobility, uncertain ground, contact anomalies, and job-completion estimation | P1 | policy, runtime |
| 24 | A bench prototype and transfer calibration | P2 | hardware |
| 25 | A supervised mobile prototype on a real job site | P2 | hardware |
| 26 | An autonomous field trial and a commercial pilot | P2 | hardware |

### Reading the table

- Steps 1 to 9 are the fixed machine: runtime, safety, the robot, the
  scene, and the handoff to the policy. They can be read as one block. The
  priority column is the tier at which a step's stated scope is first required.
  Steps 1 to 12 build the machine, the contracts, and the P0 baseline; steps 13
  to 19 are the P1 levers, with one exception: the target decision and the
  execution are required from P0, and they are the minimal-scope parts of steps
  18 and 19, whose stated scope is the full version. Step 20 is the only
  job-outcome gate and it is measured at every tier — P0 on `EASY`, P1 on
  `STANDARD`, P2 on the mixed suite — so it is listed at P0 and re-measured
  later. Steps 21 and 22 are P2. P0 may use deterministic or scene-declared
  inputs for the perception, map, terrain, and reasoning responsibilities that
  become models at P1, but a counted attempt never receives an answer to a
  question the policy must answer.
- Steps 5 to 7 need the robot of step 3 to move for their acceptance, and none
  of them has passed it. The closed M5 and M7 work left their motion-backed
  tests marked planned, and the code it left is a partial planner and contact
  model, not a working pass. So a new backend is where the measurement is first
  made, not where an existing one is repeated; there is no earlier result to
  keep as history.
- Step 8 is the largest content effort and runs as a sequence of scene-object
  families, each added to one integrated scene. Its order is in
  [the scene architecture](simulation/scene/architecture.md), and its open
  actions are in [the scene todo](simulation/scene/todo.md). P0 uses only the
  front-elevation slice: the front elevation with three or four panes, the front
  ground, and the approach. The backyard, the neighbours, the interior, the
  vegetation, the imported assets, and the complications are `STANDARD` and
  later. The terrain region membership is a known defect inside the P0 slice,
  not a precondition someone else has met.
- Steps 10 to 12 establish the policy contract, the oracle-backed reference
  loop, and the first paired comparisons. A comparison-only output cannot
  control the robot.
- Steps 13 to 19 are research increments on one integrated policy, not seven
  deliverables. Each is checked by a data-adequacy audit of the samples it
  consumes ([policy data](policy/data.md#the-data-adequacy-audit)), and none has
  a job-outcome acceptance of its own: the outcome gate is step 20. The
  required model-backed capabilities are the target decision and the execution;
  the other steps are optional levers, not preconditions for a tier, that may
  raise the completion rate, and a step that does not raise it
  is a rejected candidate rather than a failed gate. Steps 18 and 19 may begin
  after steps 11 and 12, in parallel with the estimator work.
- Step 20 needs the target decision and the execution, and the declared
  operating slice, not every row of
  [the capability list](policy/perception.md#what-each-responsibility-must-report).
- Step 21 is a repeated convergence loop, not one change: freeze a candidate,
  measure it on development and validation sets, attribute every failure, repair
  at the owning epic, and repeat until readiness. Step 22 is the single sealed
  attempt on data no one has tuned against.

### Before step 1

Two tracks run before step 1, and neither is a step.

- The docs cutover's last PR: the structure and link tests, the three
  banned-pattern tests, and the `AGENTS.md` cleanup. It closes the document set
  the code restructure reads.
- The code restructure, PRs 6-13: 266 modules move into the epic and feature
  tree, so a change reads one feature directory instead of the package, and
  Pyrefly lands as the last check. It runs before step 1 because steps 1 to 4
  would otherwise write code in the layout it replaces.

### Rules that hold for every step

- **A scene that cannot be qualified cannot carry a policy result.** Step 8
  supplies the job specification, the counted job attempts, and the scene
  conditions every later measurement is reported against.
- **The mounted cleaning motion stays software.** A model-backed policy proposal
  may choose a target, detect an anomaly, or judge pane completion; it never
  streams the mast or cleaning-head motion
  ([cleaning ADR 01](policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)).
- **A model-backed step names its whole work package:** the business hypothesis,
  the responsibility it owns, the weights and licence, the data and splits, the
  adaptation method, the inference compute and latency, the actual fixed
  baseline, the oracle-truth bound, the ablations, and the effect on the job.
- **A result below the bar is kept.** It becomes regression data, repair returns
  to the earliest owner, and the next attempt uses a fresh, preregistered
  qualification suite. Nothing is rerun, dropped, relabelled, or replaced to
  improve a rate.
- **No step narrows its own operating slice after a failure.** Moving a
  capability to P1 changes this document and [the product requirements](prd.md)
  before its data is inspected.
- **Each change keeps the repository passing**
  [the stack](general-architecture/stack.md),
  [testing](general-architecture/testing.md), and
  [verification](general-architecture/verification.md) rules, with records and
  parameters that reproduce a stochastic result.

## Settled questions

- The simulator backend is MuJoCo, with Genesis frozen until the cleaning and
  navigation reruns pass
  ([simulation ADR 03](simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)).
- OpenUSD stays as the scene interchange format
  ([simulation ADR 04](simulation/ADR.md#04-openusd-stays-as-the-scene-interchange-format)).
- Blender is one optional renderer behind the render contract, not the authority
  ([simulation ADR 01](simulation/ADR.md#01-blender-is-not-the-authoritative-static-renderer)).
- The development asset store stays; its CI transport does not
  ([infrastructure ADR 03](infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store)).
- The type checker is Pyrefly at its strict preset
  ([general-architecture ADR 03](general-architecture/ADR.md#03-pyrefly-checks-type-compatibility)).
- Ruff is the only Python quality tool
  ([general-architecture ADR 01](general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool)).

## Open questions

- The scene keeps generated families rather than an anchor-to-frame arrangement.
  That decision is revisited if scene-integrity findings stay high
  ([scene ADR 01](simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets)).

## What this document does not own

- The product behaviour and its acceptance: [the product requirements](prd.md).
- What is true now, and where the work stands:
  [development context](development-context.md).
- How a reviewed change is defined:
  [development principles](development-principles.md).
- How a document is laid out: [the docs conventions](docs-conventions.md).
- The words: [the glossary](glossary.md).
