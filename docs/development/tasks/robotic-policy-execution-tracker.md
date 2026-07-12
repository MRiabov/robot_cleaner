# Robotic Policy Execution Tracker

Status: Proposed; 0 of 32 batches accepted
Owner: Maksym Riabov
Scope owner: [Robotic policy architecture](../../software/robot-policy/architecture.md)
Milestone owner: [Software implementation plan](../../software/implementation-plan.md)
Architecture PR: [#40](https://github.com/MRiabov/robot_cleaner/pull/40)

## Purpose

This is the PR-sized execution ledger beneath policy Milestones 9 through 20.
The implementation plan defines the capability outcome and acceptance gate for
each milestone. This tracker divides each milestone into coherent mergeable
batches, records their dependencies, and prevents any policy-relevant paper
component from disappearing between the architecture and final evaluation.

An implementation agent should load one batch, its owning milestone, its direct
dependencies, and the relevant architecture section. It should not attempt an
entire milestone or the whole policy program in one PR.

## Execution Rules

1. Start with the first unchecked batch whose dependencies are accepted.
2. Use one feature worktree and PR per batch. A batch marked `L` may use two
   explicitly linked dependent PRs but remains unchecked until both merge.
3. Copy the batch deliverable and acceptance evidence into the PR description.
4. Mark a batch complete only after implementation, tests, artifacts, canonical
   documentation, and required checks are merged to `main`.
5. Oracle, deterministic, replay, stub, model, and hybrid results remain
   distinct. One provider kind never satisfies another provider's evidence.
6. Record capability quality and its downstream target, route, authorization,
   job, and safety effects. A standalone model metric is not sufficient when the
   error changes policy behaviour.
7. Every stochastic artifact records fixed seeds plus software, scenario,
   parameter, provider, model, prompt, and policy revisions.
8. Model output never weakens deterministic runtime authority.
9. `UNSUPPORTED`, `NOT_RUN`, failed, and approved deferred outcomes remain
   visible; absence never means pass.
10. Stop at the action-representation, world-representation, provider,
    threshold, and P0/P1 scope decision gates defined by the owning milestones.

Status notation:

- `[x]`: merged and accepted for the stated batch scope.
- `[ ]`: incomplete, partial, or unmerged.
- `BLOCKED(decision)`: evidence is ready but an owner decision is required.

Complexity notation:

- `S`: narrow PR.
- `M`: normal PR.
- `L`: one large or two dependent PRs under one acceptance gate.

## Current Baseline

- M1-M7 are merged foundations.
- M8 remains in progress and supplies the qualified rendering, geometry,
  dynamics, task truth, dynamic events, immutable business suite, and M20
  metric denominators used downstream.
- `feature/p0-model-integration` at audited revision `963f619` contains reusable
  provider, subprocess, pane-proposal, gating, and evaluation work. It is
  unmerged and does not satisfy any batch until audited against M9 contracts.
- M9-M11 and oracle-fixture parts of M10 can proceed before `M8-FINAL`.
  Model qualification against environment truth and integrated M19-M20
  acceptance depend on the corresponding M8 completion batches.

## Delivery Summary

| Milestone | Capability | Batches | Completion batch |
| --- | --- | ---: | --- |
| M9 | Policy contracts and qualification foundation | 3 | `PROP-1` |
| M10 | Oracle closed-loop reference policy | 4 | `REF-1` |
| M11 | Shadow comparison and controlled activation | 2 | `ACT-1` |
| M12 | Model-backed 2D perception | 3 | `P2D-2` |
| M13 | 3D grounding and persistent identity | 2 | `ASSOC-1` |
| M14 | Reconstruction, localization, and dynamic world model | 3 | `DYN-1` |
| M15 | Terrain and support estimation | 2 | `TERR-2` |
| M16 | Completion, wind/contact, hose, and water estimation | 3 | `HOSE-1` |
| M17 | Slow VLM/omnimodal reasoning policy | 2 | `SLOW-2` |
| M18 | Fast embodied VLA policy | 3 | `FAST-3` |
| M19 | Integrated model-backed robotic policy | 2 | `INT-2` |
| M20 | End-to-end evaluation and paper evidence | 3 | `PAPER-1` |

## Dependency Graph

```mermaid
flowchart TD
    A["PR #40 architecture"] --> QH["QH-1 qualification contracts"]
    QH --> KRN["KRN-1 evidence and revisions"]
    KRN --> PROP["PROP-1 proposal boundary"]
    KRN --> BEL["BEL-1 world belief"]
    BEL --> ID["ID-1 identity and invalidation"]
    PROP --> LOOP["LOOP-1 policy loop"]
    ID --> LOOP
    LOOP --> REF["REF-1 oracle reference policy"]
    REF --> SHD["SHD-1 shadow comparison"]
    SHD --> ACT["ACT-1 controlled activation"]
    ACT --> DATA["DATA-1 perception dataset"]
    DATA --> P2D["P2D model providers"]
    P2D --> GND["GND-1 3D grounding"]
    GND --> ASSOC["ASSOC-1 model identity"]
    GND --> MAP["MAP-1 representation decision"]
    ASSOC --> MAP2["MAP-2 online world model"]
    MAP --> MAP2
    MAP2 --> DYN["DYN-1 dynamic update"]
    P2D --> TERR["TERR-1/2 terrain support"]
    GND --> TERR
    ACT --> EST["M16 estimators"]
    ACT --> SLOW["M17 slow policy"]
    REF --> FAST["M18 fast policy"]
    ACT --> FAST
    DYN --> INT["M19 integrated policy"]
    TERR --> INT
    EST --> INT
    SLOW --> INT
    FAST --> INT
    M8["M8-FINAL"] --> INT
    INT --> EVAL["M20 protocol and runs"]
    EVAL --> PAPER["PAPER-1 claim audit"]
```

## M9 Batches: Policy Contracts And Qualification Foundation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `QH-1` | M | PR #40 | Versioned capability manifest, provider kinds, result schema, required-evidence references, and one qualification command. | Removing a mandatory paper capability fails qualification; oracle cannot satisfy model evidence; byte-stable fixture report; non-zero failure exit; `just check`. |
| [ ] | `KRN-1` | M | `QH-1` | Observation, belief, job, mission, policy, and proposal revisions; simulation-time validity; frames; provenance; confidence/uncertainty; evidence references. | Stale/future/frame-incompatible fixtures fail closed; derived fields trace to source revisions; deterministic serialization/replay; `just check`. |
| [ ] | `PROP-1` | L | `KRN-1` | Discriminated semantic-goal, spatial-goal, trajectory, and bounded-action-chunk envelope; provider protocol; audit/migration of unmerged M9 work. | Every family round-trips and rejects invalid fields; no open-ended actuation; secrets/raw images excluded from records; one proposal protocol; `just check`. |

## M10 Batches: Oracle Closed-Loop Reference Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `BEL-1` | L | `KRN-1` | Immutable revisioned world belief with field-level oracle/deterministic/model ownership and oracle/replay adapters. | Equivalent inputs reproduce belief digest; conflicts become ambiguity/rejection rather than last-writer-wins; Genesis imports remain outside policy; `just check`. |
| [ ] | `ID-1` | L | `BEL-1` | Evidence dependency graph, targeted invalidation, and create/match/merge/split/retire/ambiguous identity transitions bound safely to job IDs. | Moved-obstacle and multi-view fixtures preserve unrelated completion; duplicates/identity switches cannot silently alter denominators; replay/property tests; `just check`. |
| [ ] | `LOOP-1` | L | `ID-1`, `PROP-1` | Policy history, update order, interrupt arbitration, progress/outcome feedback, bounded recovery, and append-only replay events. | All interrupt classes obey priority; fixed streams reconstruct identical policy-visible state; no model memory is authoritative; generated tests; `just check`. |
| [ ] | `REF-1` | L | `LOOP-1`, M1-M7 | Deterministic oracle reference policy for normal multi-window work plus dynamic obstruction, occlusion, contact, stability, resource, provider, and recovery failures. | Fixed normal job completes; dynamic cases invalidate stale evidence and terminate safely without unbounded retries; fake/Genesis-neutral contract tests; artifacts; `just check`. |

## M11 Batches: Shadow Comparison And Controlled Activation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `SHD-1` | M | `QH-1`, `REF-1` | Oracle/candidate comparison for belief fields, identities, slow context, and fast proposals with capability, downstream-decision, authorization, and job-effect deltas. | Shadow output cannot affect action; harmless representation differences remain distinct from changed decisions; byte-stable comparison fixtures; `just check`. |
| [ ] | `ACT-1` | M | `SHD-1`, `BEL-1` | Versioned field/responsibility activation configuration, evidence expiry, operating-slice limits, and explicit provider-loss outcomes. | One field switches independently; stale/missing qualification blocks activation; model-backed run never silently falls back to oracle; `just check`. |

## M12 Batches: Model-Backed 2D Perception

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DATA-1` | L | `ACT-1`, relevant M8 rendering truth | Deterministic train/development/held-out scene/frame manifests, calibration, boxes/masks/keypoints, visibility/occlusion, degraded-view truth, and export schema. | Split-leakage tests; missing versus occluded truth; reproducible export; stratified visual sample review; `just check`. |
| [ ] | `P2D-1` | L | `DATA-1` | Measured window, pane, frame, open/obstructed-state, and decorative-obstacle 2D provider with confidence/no-result semantics. | Predeclared held-out thresholds; partial/reflective/occluded/look-alike/water-spray slices; false/duplicate target effects; model artifacts; `just check`. |
| [ ] | `P2D-2` | L | `DATA-1` | Measured terrain/surface, person/car/animal, door, step/drop, hose/cable, debris, and protected-object evidence for the declared slice. | False-safe and protected-object false-negative results separated from aggregate accuracy; downstream route/stabilizer effects; no direct 3D/safety authority; `just check`. |

## M13 Batches: 3D Grounding And Persistent Identity

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `GND-1` | L | `P2D-1`, `BEL-1`, M8 geometry truth | Calibrated 2D-to-site/robot-frame points, poses, extents, surfaces, and conservative occupied regions with uncertainty and provenance. | Held-out spatial/uncertainty metrics; frame/calibration mismatch failure; no false precision; downstream authorization tests; `just check`. |
| [ ] | `ASSOC-1` | L | `GND-1`, `ID-1` | Model-backed multi-view/temporal association for windows, panes, obstacles, and persistent task objects. | Missed/duplicate/identity-switch/merge/split/reappearance metrics; job-effect trace; occlusion/multi-camera fixtures; `just check`. |

## M14 Batches: Reconstruction, Localization, And Dynamic World Model

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `MAP-1` | L | `GND-1`, `SHD-1` | Equivalent benchmark of credible occupancy/SDF/point-cloud/mesh/radiance/hybrid candidates and a representation decision record. | Policy-query accuracy, uncertainty, update/query cost, memory, runtime, unsupported cases, and migration cost; visual quality cannot decide alone; `just check`. |
| [ ] | `MAP-2` | L | `MAP-1`, `ASSOC-1` | Initialization, incremental reconstruction, localization/relocalization, drift/map consistency, and uncertainty-bearing policy queries. | Held-out localization/geometry/query/runtime thresholds; inconsistent/unlocalized state blocks motion; toleranced deterministic replay; `just check`. |
| [ ] | `DYN-1` | L | `MAP-2`, `ID-1`, M8 `DYN-2` | Online updates for supported doors/gates, vehicles/bins, people, vegetation, clutter, visibility, and occupied-site changes with targeted invalidation. | Update latency and false-negative results; stale routes/base/visibility become unusable; unrelated job evidence persists; dynamic policy suite; `just check`. |

## M15 Batches: Terrain And Support Estimation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `TERR-1` | L | `P2D-2`, `GND-1`, M8 terrain truth | Fused terrain class, geometry, slope/cross-slope, roughness, traction/soft-risk, traversability, and separate stabilizer-support evidence. | Hard/soft/uneven/sloped/mixed/step/unequal-support held-out slices; uncertainty/freshness results; `just check`. |
| [ ] | `TERR-2` | M | `TERR-1`, `MAP-2`, existing M4/M7 | Deterministic integration with route, base-placement, boundary, stabilizer, and stability gates plus terrain-stratified policy report. | False-safe route/support outcomes reported separately; uncertain model cannot override rejection; fixed policy scenarios; `just check`. |

## M16 Batches: Task And Disturbance Estimators

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `COMP-1` | L | `P2D-1`, `GND-1`, `ACT-1`, M8 pane truth | Geometric reference plus visual/reconstructed/hybrid completion provider returning coverage, gaps, outcome proposal, confidence, and provenance. | Completion error, false completion/second pass, occlusion/decorative/contact slices, downstream job effect; no direct job mutation or real-cleaning claim; `just check`. |
| [ ] | `WIND-1` | L | `ACT-1`, existing M4, relevant M8 scenarios | Measured sensor-fusion/learned wind-load-contact estimate or explicit evidence-backed unsupported result with required future sensor. | Mean/gust/ramp/step/reversal/under-read/delay/stale/contact-loss slices; false-safe and latency metrics; conservative fallback; `just check`. |
| [ ] | `HOSE-1` | L | `ACT-1`, M8 `SITE-5` and dynamic truth | Hose anchor/connectivity, length/slack/reach, route interaction, drag/tension/snag, water source/level/flow, and policy effects. | Connected versus tank-reserve reachability; snag/drag consequence; reproducible exhaustion denominator/recovery; `just check`. |

## M17 Batches: Slow VLM/Omnimodal Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `SLOW-1` | M | `LOOP-1`, `ACT-1` | Structured slow-context/mission-constraint contract and deterministic instruction, prioritization, exception, and recovery baseline. | Assumption invalidation; deterministic precedence/expiry; ambiguous/unsafe instruction clarification; replay fixtures; `just check`. |
| [ ] | `SLOW-2` | L | `SLOW-1`, `SHD-1` | Versioned VLM/omnimodal provider using selected visual/belief/robot/job/history/instruction context with shadow and activation evidence. | Held-out instruction/planning/ambiguity/scene-change/latency/failure thresholds; no free-form motion authority or required chain of thought; artifacts; `just check`. |

## M18 Batches: Fast Embodied VLA Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `FAST-1` | L | `PROP-1`, `REF-1`, `SHD-1` | Equivalent action-representation/timing benchmark and decision record per navigation, alignment, and cleaning responsibility. | Same tasks/safety authority; fidelity, latency, observability, compatibility, cost, unsupported cases, horizon/cadence/termination decision; `just check`. |
| [ ] | `FAST-2` | L | `FAST-1`, `MAP-2`, `TERR-2` | Selected VLA/learned/hybrid navigation and local-obstacle-response policy with history, slow context, authorization, and fallback. | Held-out route/narrow-access/obstacle/boundary/terrain/dynamic/latency results; unsafe reject versus false-safe accept; watchdog failure path; `just check`. |
| [ ] | `FAST-3` | L | `FAST-1`, `GND-1`, `COMP-1` | Model-backed/hybrid visual alignment, mast/contact movement, and cleaning proposals in the selected representation. | Held-out target/coverage/contact/frame/visibility/force/latency/action-limit results; bounded termination; all deterministic invariants preserved; `just check`. |

## M19 Batches: Integrated Model-Backed Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `INT-1` | L | M12-M16 required capabilities, `M8-FINAL` | Model-derived-belief/deterministic-reference-policy variant with explicit ownership and oracle shadow only. | No undeclared oracle decision input; provider failure is autonomous-incomplete; capability/downstream errors reconcile with jobs; fixed business subset; `just check`. |
| [ ] | `INT-2` | L | `INT-1`, `SLOW-2`, `FAST-2`, `FAST-3` | Independently switchable deterministic, slow-only, fast-only, and combined variants with dynamic/failure/instruction cases. | Exact ownership per variant; comparable ablations; combined variant completes declared subset without routine decisions; safety/failure/intervention metrics separated; `just check`. |

## M20 Batches: Evaluation And Paper Evidence

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `EVAL-1` | M | `INT-2`, `M8-FINAL` | Frozen formulas, denominators, strata, held-out seeds, run counts, intervals, taxonomy, variants, ablations, and owner-approved thresholds. | Approval precedes final held-out inspection; manual fallback/oracle/safe rejection semantics tested; every paper metric has machine-readable field and denominator; `just check`. |
| [ ] | `EVAL-2` | L | `EVAL-1` | Execute frozen variants; store per-run results, aggregates, intervals, slices, latency distributions, report, and reproducibility bundle. | No final-set tuning/filtering; rerunnable aggregation; failures remain visible; oracle/model results separate; qualification command and `just ci`. |
| [ ] | `PAPER-1` | M | `EVAL-2` | Claim-by-claim manuscript audit and update mapping each statement to result, limitation, proposed design, or future work. | Every capability row closes explicitly; failed thresholds narrow claims; no unsupported physical/cleaning/sim-to-real claim; paper builds and repository checks pass. |

## Paper-Capability Closure Matrix

| Paper component | Contract/reference | Model implementation | Final closure |
| --- | --- | --- | --- |
| Vision/audio-capable large-model reasoning | `SLOW-1` | `SLOW-2` | `INT-2`, `EVAL-2`, `PAPER-1` |
| Embodied language/VLA policy | `PROP-1`, `FAST-1` | `FAST-2`, `FAST-3` | `INT-2`, `EVAL-2`, `PAPER-1` |
| Fast and slow planning | `LOOP-1`, `SLOW-1`, `FAST-1` | `SLOW-2`, `FAST-2`, `FAST-3` | `INT-2`, `EVAL-2` |
| 2D detection helpers | `DATA-1` | `P2D-1`, `P2D-2` | `INT-1`, `EVAL-2` |
| 3D detection and grounding | `BEL-1`, `GND-1` | `GND-1` | `INT-1`, `EVAL-2` |
| Progressive reconstruction and SLAM | `MAP-1` | `MAP-2` | `INT-1`, `EVAL-2` |
| Persistent window counting/no duplicates | `ID-1` | `ASSOC-1` | `INT-1`, `EVAL-2` |
| Dynamic environment update | `REF-1`, M8 `DYN-2` | `DYN-1` | `INT-2`, `EVAL-2` |
| Terrain tracking and decisions | M8 truth, `TERR-1` | `P2D-2`, `GND-1`, `TERR-1` | `TERR-2`, `INT-1`, `EVAL-2` |
| Deterministic job tracking | Existing M6, `ID-1`, `REF-1` | Models stay proposal-only | `INT-1`, `EVAL-2` |
| Deterministic cleaning coverage | Existing M5, `REF-1` | Optional `FAST-3` motion | `INT-2`, `EVAL-2` |
| Cleaning completion | Existing geometric reference | `COMP-1` | `INT-2`, `EVAL-2` |
| Interpretable stability | Existing M4, `PROP-1` | `WIND-1` estimates inputs only | `INT-2`, `EVAL-2` |
| Wind estimation | M4/scenario truth | `WIND-1` | `INT-2`, `EVAL-2` |
| Hose and detached water | M8 `SITE-5`, `REF-1` | `HOSE-1` | `INT-2`, `EVAL-2` |
| Optional natural-language instructions | `SLOW-1` | `SLOW-2` | `INT-2`, `EVAL-2` |
| Paper metrics and claims | `QH-1` | All capability batches | `EVAL-1`, `EVAL-2`, `PAPER-1` |

No row may be removed because the oracle reference policy succeeds. Moving a
model-backed capability to P1 requires the M20 P0/P1 scope decision and a
matching paper/implementation-plan update.

## Immediate Execution Horizon

Only the first four batches need active planning now:

1. Merge architecture PR #40.
2. Implement `QH-1`.
3. Implement `KRN-1`.
4. Implement `PROP-1`, including the audit of the unmerged M9 provider work.

After those contracts merge, `BEL-1` and provider-specific work can proceed
without creating incompatible state or proposal boundaries.
