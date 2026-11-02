# The development plan

The build order: what is built next, and the check that closes each step. [The
product requirements](prd.md) say what the product must do; this document says
in what order the work gets built. The two are different axes: the numbered
steps below are **build order**, while the epics and features under
`simulation/`, `policy/`, `runtime/`, and `evaluation/` are **system
structure**. Both are needed, and a step that closes no part of the system is a
step to delete.

Software tests live in a feature's `testing.md` and its manual acceptance in its
`manual-verification.md`. This document names the owning document and which
check closes each step; it never restates the check.

## The outcome

The software-only policy is accepted on a three-tier ladder, and the highest
tier reached is the result:

- **P0**, the simple baseline: at least `30 %` of `EASY` jobs complete, or at
  least `80 %` of the required panes in `70 %` of them.
- **P1**: at least `60 %` of `STANDARD` jobs.
- **P2**, the product goal: at least `90 %` successful autonomous
  [job completion](glossary.md#job-completion) by the combined model-backed
  policy on the whole mixed, frozen, never-tuned policy qualification suite,
  under passive human supervision, with no routine driving, target selection,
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
7. **Write the episode trace from the first runnable job.** Every attempt
   leaves an episode trace and a job record, so a failure can be replayed and
   attributed.
8. **The tiers keep their scope.** Firmware, board packaging, applications for
   people, platform services, and transfer engineering are P2.
9. **Data adequacy is a repeated check.** If policy observations, labels,
   calibration, scene diversity, trajectories, or the job specification cannot
   carry the claim about to be made, downstream work stops, the earliest owning
   source is repaired, and what depended on it is invalidated and regenerated.
10. **Model-backed work carries measured responsibility.** Such a step names
    what the weights observe and own, what software does around it, and which
    job outcome changes. A prediction that only endorses a fixed answer does not
    count.
11. **Progress is measured against a real baseline.** Model-backed work must
    improve an outcome the product cares about, at acceptable latency and cost.
    At job level the comparison is a recorded human expert. An oracle-truth
    bound is used only where a capability can be isolated and its inputs
    supplied.
12. **Reliability work continues to closure.** Every failed attempt is
    attributed to its earliest owner — scene, data, perception, estimated map,
    estimator, reasoning, action, policy, runtime, safety, or evaluation — and
    repaired there. The policy qualification run is the only step that cannot be
    retried.

## The build order

Each row is one step in build order. The link names the document that owns the
step: a feature's `README.md`, or an architecture document where the step is a
capability rather than a feature. The owner column names the epic that delivers
it. A feature's software tests are in its `testing.md` and its manual acceptance
in its `manual-verification.md`; the "Verified by" column says which one, or
which measurement, closes the step. A step whose development is on the
integrated policy has no acceptance of its own; its only acceptance is that
policy at step 14.

| # | What it delivers | Verified by | Priority | Owner |
| --- | --- | --- | --- | --- |
| 1 | [Contracts and stored results](policy/architecture.md): the actuator command, policy observation, job specification, episode trace, and job record | Tests | P0 | policy |
| 2 | [The basic scene set](simulation/scene/README.md): flat ground and a simple house front with basic windows | The scene validator and one load | P0 | simulation |
| 3 | [The simulation loop](simulation/simulation-loop/README.md): scene to policy observation, episode trace, and job record | One recorded episode end to end | P0 | simulation |
| 4 | [Robot runtime and actuator command lifecycle](runtime/features/command-authorization/README.md) | The drive script and the owner watching | P0 | runtime |
| 5 | [Safety enforcement and supervision](runtime/features/command-authorization/README.md) | Scripted edge cases and the owner watching | P0 | runtime |
| 6 | [The articulated robot and its motion](simulation/hardware-definition/README.md) | The drive script and the owner watching | P0 | simulation |
| 7 | [Stability and wind safety](runtime/features/stability/README.md) | Scripted wind and slope cases and the owner watching | P0 | runtime |
| 8 | [Autonomous pane cleaning](policy/features/cleaning/README.md) | A recorded pass over each face of a multi-face window and its frame from that face's working position, signed off by the owner | P0 | policy |
| 9 | [Multi-window job execution](policy/features/window-order/README.md) | A recording the owner reviews | P0 | policy |
| 10 | [Navigation inside the job site edge](policy/features/navigation/README.md) | A recording the owner reviews | P0 | policy |
| 11 | [The baseline comparison](policy/experiments/README.md): the rule-based reference on one side, a recorded human expert on the other | The recordings | P0 | evaluation |
| 12 | [Real-model probes](policy/experiments/README.md): latency, input, and output limits against the contracts | Measurement | P0 | policy |
| 13 | [The frozen EASY policy qualification suite](evaluation/features/policy-qualification/README.md): front elevation, three or four panes, level ground, approach | Frozen manifests and a determinism test | P0 | simulation, evaluation |
| 14 | [The two policy roles](policy/architecture.md): the target decision and the execution, measured at the P0 gate | The rate on the frozen policy qualification suite | P0 | policy |
| 15 | [P1 scene breadth](simulation/scene/README.md): rear elevation, backyard, up to three complications | Review and the rate | P1 | simulation |
| 16 | [P1 perception and estimation](policy/perception.md): the levers from 2D to terrain | The data audit and the rate | P1 | policy |
| 17 | [The P1 gate](evaluation/features/policy-qualification/README.md): 60% of `STANDARD` | The rate on the frozen policy qualification suite | P1 | evaluation |
| 18 | [Reliability loop and the policy qualification run](evaluation/features/policy-qualification/README.md): 90% of the mixed policy qualification suite | The rate on the frozen policy qualification suite | P2 | evaluation |
| 19 | Narrow-passage mobility, uncertain ground, contact anomalies, and job-completion estimation | The owner driving, and the rate | P1 | policy, runtime |
| 20 | A bench prototype and transfer calibration | A bench measurement | P2 | hardware |
| 21 | A supervised mobile prototype on a real job site | A supervisor | P2 | hardware |
| 22 | An autonomous field trial and a commercial pilot | A field trial | P2 | hardware |

### Reading the table

- Steps 1 to 3 are the foundation, and nothing above them is verified without
  them. Runtime and policy cannot be tested until a scene exists and a run can
  be recorded; before that, a green test only exercises a fake.
- Steps 4 to 10 are the machine, and a person driving the robot verifies them. A
  test can show that a joint moved; it cannot show that a job was done, so these
  steps are handed over with a recording, not with a passing test selection.
  The owner's drive sessions are on the critical path, and every one is kept,
  because the same recording is the human-expert baseline of step 11.
- Each of those steps carries a case table in its `manual-verification.md` and
  an entry point in `scripts/manual-verification/<epic>/.../<feature>/`, so the
  review is repeatable instead of a session someone happened to run
  ([visual acceptance](general-architecture/verification/manual-verification.md#visual-acceptance)).
- Step 11 has no oracle truth. A planning bound that knows the best job at a
  job site is intractable, so the comparison is a recorded human expert on one
  side and the rule-based reference on the other. An oracle-truth bound is still
  used per capability, where a capability can be isolated and its inputs
  supplied.
- Steps 12 to 14 are the measurement: the probes, the frozen `EASY` policy
  qualification suite, and the two required roles. Step 13 freezes the policy
  qualification suite before step 14 runs, and the same policy qualification
  suite reports every tier: P0 on `EASY`, P1 on `STANDARD`, P2 on the mixed set.
- Steps 15 to 17 are the P1 breadth and levers, and step 18 is the P2 gate. A
  lever that does not raise the rate is a rejected candidate, not a failed gate;
  the required capabilities stay the target decision and the execution.
- P0 may use fixed-rule or scene-declared inputs for the perception, map,
  terrain, and reasoning responsibilities that become model-backed predictions
  at P1, but a counted attempt never receives an answer to a question the policy
  must answer.
- Steps 8 to 10 are not delivered until they are recorded. Their software tests
  are planned and their manual acceptance has never been run, and a planned test
  is a promise, not a result.

### Before step 1

Two tracks run before step 1, and neither is a step.

- The docs cutover's last PR: the structure and link tests, the three
  banned-pattern tests, and the `AGENTS.md` cleanup. It closes the document set
  the code restructure reads.
- The code restructure, PRs 6-13: 266 modules move into the epic and feature
  tree, so a change reads one feature directory instead of the package, and
  Pyrefly lands as the last check. It runs before step 1 because steps 1 to 4
  would otherwise write code in the package tree it replaces.

### Rules that hold for every step

- **A scene that cannot be qualified cannot carry a policy result.** Steps 2 and
  13 supply the job specification, the counted job attempts, and the scene
  conditions every later measurement is reported against.
- **The mounted cleaning motion stays software.** A model-backed policy proposal
  may choose a target, detect an anomaly, or judge pane completion; it never
  streams the mast or cleaning-head motion
  ([cleaning ADR 01](policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)).
- **A model-backed step names its whole work package:** the business hypothesis,
  the responsibility it owns, the weights and licence, the data and splits, the
  adaptation method, the inference compute and latency, the actual fixed
  baseline, the human-expert comparison, an oracle-truth bound where a
  capability can be isolated, the ablations, and the effect on the job.
- **A result below the bar is kept.** It becomes regression data, repair returns
  to the earliest owner, and the next attempt uses a fresh, preregistered policy
  qualification suite. Nothing is rerun, dropped, relabelled, or replaced to
  improve a rate.
- **No step narrows its own operating slice after a failure.** Moving a
  capability to P1 changes this document and [the product requirements](prd.md)
  before its data is inspected.
- **Each change keeps the repository passing**
  [the stack](general-architecture/stack.md),
  [testing](general-architecture/testing.md), and
  [the checks](general-architecture/verification/docs-and-code-quality-checks.md)
  rules, with fixed seeds and parameters that reproduce a stochastic result.

## Settled questions

- The simulator backend is MuJoCo and the legacy backend is removed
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
