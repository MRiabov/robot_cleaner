# Robotic Policy Execution Tracker

Status: Proposed; 0 of 56 batches accepted
Owner: Maksym Riabov
Scope owner: [Robotic policy architecture](../../software/robot-policy/architecture.md)
Milestone owner: [Software implementation plan](../../software/implementation-plan.md)
Architecture PR: [#40](https://github.com/MRiabov/robot_cleaner/pull/40)

## Purpose

This is the PR-sized execution ledger beneath policy/data Milestones 9 through
22.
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
10. Stop at the action-representation, world-representation, provider, and
    threshold decision gates defined by the owning milestones. The minimum
    model-backed operating slice frozen by `MLP-10` may change only through an
    explicit product, paper, and implementation-plan revision before affected
    downstream qualification; late failure is not a scope decision gate.
11. Run the owning milestone's `DQA-*` batch against the exact latest data
    revision before downstream qualification. A previously accepted data gate is
    reopened when model error analysis exposes a new systematic data defect.
12. When a data gate fails, fix the earliest owning source and regenerate
    dependent data, model, checkpoint, and evaluation artifacts. Do not patch the
    consumer or filter the failing examples merely to preserve forward progress.
13. A combined-policy result below the 90% readiness or qualification gate must
    create named reliability remediation; producing a report does not close the
    policy program.
14. Every completion-eligible job-manifest/candidate pair contributes exactly one
    externally initiated attempt. Do not rerun only failures, discard timeouts or
    missing results, or convert intervention and safe-incomplete outcomes into
    success.
15. Final qualification data is sealed. A failed qualification suite becomes
    regression data, work routes back to M21 and the earliest owning milestone,
    and the next candidate uses a fresh preregistered suite.

Status notation:

- `[x]`: merged and accepted for the stated batch scope.
- `[ ]`: incomplete, partial, or unmerged.
- `BLOCKED(decision)`: evidence is ready but an owner decision is required.
- `REOPENED(data:<DQA-ID>)`: previously accepted evidence is invalid for the
  current consumer because a later data gate found a source defect.
- `REOPENED(reliability:<failure-cluster>)`: a later integrated or qualification
  run has routed a repeatable capability failure back to this batch.

Complexity notation:

- `S`: narrow PR.
- `M`: normal PR.
- `L`: one large or two dependent PRs under one acceptance gate.

## Current Baseline

- M1-M7 are merged foundations.
- M8 remains in progress and supplies the qualified rendering, geometry,
  dynamics, task truth, dynamic events, immutable business suite, and M21-M22
  metric denominators used downstream.
- M9 owns the policy-ready environment factory, calibrated observation/truth
  separation, raw episode recording/replay, and population catalog derived from
  the common source requirements in all later DQA gates.
- `feature/p0-model-integration` at audited revision `963f619` contains reusable
  provider, subprocess, pane-proposal, gating, and evaluation work. It is
  unmerged and does not satisfy any batch until audited against M10 contracts.
- M9-M12 contracts and oracle-fixture parts of M11 can proceed before
  `M8-FINAL`; M9 acceptance and environment-derived model data require the
  corresponding accepted M8 sources.
  Model qualification against environment truth and integrated M20-M22
  acceptance depend on the corresponding M8 completion batches.

## Data Adequacy, Remediation, And Back-Routing Policy

Every milestone has a separate `DQA-*` batch. It is an acceptance batch, not a
documentation checkbox. It audits the exact artifact revisions consumed by the
following model, policy, integration, or evaluation work.

`DQA-9` is the common simulation/data-source gate. Every later `DQA-10` through
`DQA-22` depends on its current passing revision in addition to the dependencies
listed in its row. Those later gates remain consumer-specific and may reopen M8
or M9 when model evidence exposes an upstream defect.

Each gate checks, where applicable:

- provenance, generator/export/label revisions, stable identities, and hashes;
- schema, units, frames, timestamps, calibration, and observation/action
  alignment;
- label correctness, ambiguity, missingness, negative examples, and visibility;
- scene, property, terrain, window, obstacle, dynamic, fault, and recovery
  coverage for the declared operating domain;
- class/condition balance and effective sample diversity, not merely row count;
- train/development/held-out leakage, duplicates, near duplicates, and seed or
  immutable-scene overlap;
- temporal continuity and sufficient trajectories for embodied policy work;
- consistency between renders, geometry, dynamics, oracle/task truth, runtime
  events, and metric denominators;
- coverage of downstream choices and failures the consumer is expected to make;
  and
- systematic error clusters discovered by the latest model/policy attempt.

The gate produces `PASS` or a structured failure such as:

- `SOURCE_COVERAGE_INADEQUATE`;
- `LABEL_OR_TRUTH_INVALID`;
- `SCHEMA_OR_PLUMBING_INVALID`;
- `CALIBRATION_OR_FRAME_INVALID`;
- `TEMPORAL_ALIGNMENT_INVALID`;
- `SPLIT_LEAKAGE`;
- `DIVERSITY_INADEQUATE`;
- `TASK_EVIDENCE_INADEQUATE`; or
- `STATISTICAL_POWER_INADEQUATE`.

Every failure identifies the earliest owning milestone/batch and affected
artifact digests. Downstream work stops. The owner fixes and tests the source,
regenerates derived artifacts, invalidates dependent model/checkpoint/evaluation
results, and reruns every invalidated gate. A route can therefore move from M19
back to M8, M11, M13, or another earlier owner rather than inventing a local
consumer workaround.

If the owner batch was already accepted, mark it `REOPENED(data:<DQA-ID>)` in
its owning tracker and add a named remediation batch such as `<owner>-R1`. Do not
rewrite history or silently extend the downstream PR. The remediation PR fixes
the source and updates its regression coverage; only then are derived artifacts
regenerated and the failed `DQA-*` batch rerun. Remediation batches are appended
to the initial 50-batch ledger as they are discovered.

Prohibited workarounds include:

- filtering hard failures or relabeling them out of scope after results exist;
- inserting oracle fields into a model-backed input path;
- hand-editing generated data instead of fixing its source;
- hard-coding seeds, scenes, cameras, panes, routes, labels, or answers;
- treating many views of one deterministic environment as adequate environment
  diversity;
- training on held-out/final scenes or selecting checkpoints on final results;
- selectively retrying failed qualification jobs or replacing missing results;
- silently narrowing the operating domain; and
- recording a plumbing, label, calibration, or coverage defect as ordinary model
  uncertainty without repairing it.

Data adequacy is iterative. A passing pre-training audit can fail after model
error analysis reveals a missing stratum or broken correlation. Reopening the
gate and routing upstream is expected work and does not authorize weakening the
milestone.

## Reliability Remediation And Qualification Back-Routing

Adequate data does not imply an adequate policy. `EVAL-2`, `REL-1`, and
`QUAL-2` classify every failed autonomous attempt using the complete event and
provider-ownership record. Primary and contributing ownership may route to:

- scenario/task truth or qualification protocol;
- data/export/calibration/plumbing;
- 2D perception or 3D grounding;
- reconstruction, localization, association, or dynamic update;
- terrain, completion, wind/contact, hose, or water estimation;
- slow reasoning or fast embodied action;
- deterministic tactical policy or job state;
- runtime, simulator integration, or safety-authority implementation; or
- resource limits, statistics, or unclassified observability gaps.

Each repeatable cluster creates a named `<owner>-R<n>` batch. The batch fixes
the earliest cause, adds regression coverage, reruns its DQA/capability gates,
regenerates dependent artifacts, and returns to M21. `REL-1` remains incomplete
until the combined model-backed candidate achieves at least 90% observed
autonomous completion overall and in every mandatory stratum on frozen
development and validation reports, with zero executed critical safety
failures.

If `QUAL-2` fails, the immutable result is retained and reported. That suite is
never used again as unseen qualification evidence: it becomes a regression
suite, remediation routes through M21, and `QUAL-1`/`DQA-22` freeze a new
never-inspected suite. This cycle repeats until the M22 acceptance gate passes.

## Delivery Summary

| Milestone | Capability | Batches | Completion batch |
| --- | --- | ---: | --- |
| M9 | Policy-ready simulation and data handoff | 6 | `DQA-9` |
| M10 | Policy contracts and qualification foundation | 5 | `PROP-1` |
| M11 | Oracle closed-loop reference policy | 5 | `REF-1` |
| M12 | First realistic evaluations | 3 | `ACT-1` |
| M13 | Model-backed 2D perception | 4 | `P2D-2` |
| M14 | 3D grounding and persistent identity | 3 | `ASSOC-1` |
| M15 | Reconstruction, localization, and dynamic world model | 4 | `DYN-1` |
| M16 | Terrain and support estimation | 3 | `TERR-2` |
| M17 | Completion, wind/contact, hose, and water estimation | 4 | `HOSE-1` |
| M18 | Slow VLM/omnimodal reasoning policy | 3 | `SLOW-2` |
| M19 | Fast embodied VLA policy | 5 | `FAST-3` |
| M20 | Integrated model-backed robotic policy | 3 | `INT-2` |
| M21 | Integrated reliability evaluation and improvement | 4 | `REL-1` |
| M22 | 90% autonomous completion qualification and paper evidence | 4 | `PAPER-1` |

## Dependency Graph

```mermaid
flowchart TD
    M8SRC["M8 worlds and truth"] --> ENVF["ENVF-1 environment factory"]
    ENVF --> OBS["OBS-1 calibrated observations"]
    OBS --> SEP["TRUTH-1 separated truth views"]
    SEP --> TRACE["TRACE-1 raw episode replay"]
    TRACE --> POP["POP-1 population catalog"]
    POP --> DQ9["DQA-9 common source audit"]
    A["PR #40 architecture"] --> QH["QH-1 qualification contracts"]
    DQ9 --> QH
    QH --> DQ10["DQA-10 model-program source audit"]
    DQ10 --> MLP["MLP-10 early real-model probes"]
    MLP --> KRN["KRN-1 evidence and revisions"]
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
    ACT --> EST["M17 estimators"]
    ACT --> SLOW["M18 slow policy"]
    REF --> FAST["FAST-1 action decision"]
    ACT --> FAST
    FAST --> TRAJ["TRAJ-1 embodied sequences"]
    TRAJ --> FASTPOL["FAST-2/3 model policies"]
    DYN --> INT["M20 integrated policy"]
    TERR --> INT
    EST --> INT
    SLOW --> INT
    FASTPOL --> INT
    M8["M8-FINAL"] --> INT
    INT --> EVAL["M21 development/validation evaluation"]
    EVAL --> REL["REL-1 failure remediation to >=90%"]
    REL --> QUAL["M22 sealed qualification"]
    QUAL --> PAPER["PAPER-1 claim audit"]
    DQFAIL["Any DQA failure"] --> SOURCE["Earliest owning source batch"]
    SOURCE --> REGEN["Fix source, regenerate, invalidate dependents"]
    REGEN --> DQFAIL
```

## M9 Batches: Policy-Ready Simulation And Data Handoff

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `ENVF-1` | L | M3, M8 manifests | Immutable environment-factory request naming a qualified M8 spawn ID (or its deterministic default) and neutral reset/observe/bounded-command/step/termination/fault/outcome interface with complete revision bundle. Reset instantiates `T_site_chassis` and the declared initial base/mast/joint/stabilizer/mode state without relocation; reset/trace envelopes record the resolved ID. | Every registered M8 manifest resets at its requested/default spawn; equivalent resets reproduce spawn ID, XYZ/quaternion ground-truth transform and complete initial state; unknown IDs, revision mismatches and invalidated clearance/support fail structurally; no policy Genesis imports or fallback relocation; `just check`. |
| [ ] | `OBS-1` | L | `ENVF-1` | Versioned sensor rig with synchronized RGB/depth/semantic/normal channels where supported, calibration, site/robot frames, simulation timestamps, policy-visible localization and measured robot state, missingness, and semantic identity. Sensor world poses derive from the instantiated robot transform and versioned extrinsics. | Cross-view calibration/ID/time/transform fixtures; initial localization is explicitly distinct from exact simulator pose; missing/occluded/unsupported/stale states remain distinct; Genesis observations match manifests; `just check`. |
| [ ] | `TRUTH-1` | M | `OBS-1`, M8 task truth | Physically separate policy-visible observations and localization, training-only paired simulator pose/truth, and evaluator-only spawn qualification/task oracle/outcomes. | Serialization/configuration mutations prove zero exact-spawn or oracle leakage; training/evaluator joins require explicit stable frame/scene/time IDs; `just check`. |
| [ ] | `TRACE-1` | L | `TRUTH-1` | Append-only raw episode record aligning observations, bounded commands/results, faults, revisions, dynamic events, and separately held evaluator truth, plus deterministic replay. | Fixed episodes reproduce trace/outcome digests; temporal/frame/action misalignment and unobservable failures fail; no model-ready transformation is hidden here; `just check`. |
| [ ] | `POP-1` | M | `TRACE-1`, M8 populations | Catalog for synthesis, development, validation, future-qualification, and challenge reservations with provenance, hashes, duplicate/near-duplicate checks, and throughput. | Population overlap/leakage and near duplicates fail; sealed outcomes remain inaccessible; representative consumer executes/replays mandatory strata; budgets and `just check` pass. |
| [ ] | `DQA-9` | L | `POP-1` | Audit common source requirements derived from DQA-10 through DQA-22: provenance, frames/calibration/time, identity, label/visibility truth, continuity, terrain/dynamics, observation/action alignment, leakage, failure observability, diversity, and downstream derivability. | Every common requirement maps to an M8/M9 artifact and mutation test; inadequacy routes to its source; later dataset builders derive inputs without changing M8/M9 or reading hidden truth; consumer-specific adequacy remains with its DQA gate; `just check`. |

## M10 Batches: Policy Contracts And Qualification Foundation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `QH-1` | M | PR #40 | Versioned capability manifest, provider kinds, result schema, required-evidence references, and one qualification command. | Removing a mandatory paper capability fails qualification; oracle cannot satisfy model evidence; byte-stable fixture report; non-zero failure exit; `just check`. |
| [ ] | `DQA-10` | M | `QH-1`, `DQA-9` | Foundational data-audit/result contract plus audit of existing fixtures, runtime/proposal plumbing, revisions, provenance, and reusable unmerged-M10 examples. | All current sources receive explicit adequacy/failure outcomes; failures name the earliest source owner and invalidated artifacts; no consumer workaround; remediation rerun passes; `just check`. |
| [ ] | `MLP-10` | L | `DQA-10` | Real-model probes for 2D perception, model-backed 3D/reconstruction, slow VLM reasoning, and fast embodied action plus a frozen minimum model-ownership/operating-slice map. | Every probe executes real weights/provider output rather than stub/replay; records model/weight/license, input/output, data needs, latency, failures, and contract conclusions; failure is valid evidence but not capability pass; `just check`. |
| [ ] | `KRN-1` | M | `MLP-10` | Observation, belief, job, mission, policy, and proposal revisions; simulation-time validity; frames; provenance; confidence/uncertainty; evidence references informed by probe results. | Stale/future/frame-incompatible fixtures fail closed; derived fields trace to source revisions; deterministic serialization/replay; `just check`. |
| [ ] | `PROP-1` | L | `KRN-1` | Discriminated semantic-goal, spatial-goal, trajectory, and bounded-action-chunk envelope; provider protocol; audit/migration of unmerged M10 work. | Every family round-trips and rejects invalid fields; no open-ended actuation; secrets/raw images excluded from records; one proposal protocol; `just check`. |

## M11 Batches: Oracle Closed-Loop Reference Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-11` | M | `PROP-1`, M1-M8 fixture sources | Audit reference-loop scene diversity, identities, task denominators, frames/timing, dynamic/fault events, and runtime/job plumbing. | Multiple environment/failure strata represented; one fixed M8 scene cannot pass; failed evidence routes to its M1-M10/M8 owner and is regenerated; `just check`. |
| [ ] | `BEL-1` | L | `DQA-11`, `KRN-1` | Immutable revisioned world belief with field-level oracle/deterministic/model ownership and oracle/replay adapters. | Equivalent inputs reproduce belief digest; conflicts become ambiguity/rejection rather than last-writer-wins; Genesis imports remain outside policy; `just check`. |
| [ ] | `ID-1` | L | `BEL-1` | Evidence dependency graph, targeted invalidation, and create/match/merge/split/retire/ambiguous identity transitions bound safely to job IDs. | Moved-obstacle and multi-view fixtures preserve unrelated completion; duplicates/identity switches cannot silently alter denominators; replay/property tests; `just check`. |
| [ ] | `LOOP-1` | L | `ID-1`, `PROP-1` | Policy history, update order, interrupt arbitration, progress/outcome feedback, bounded recovery, and append-only replay events. | All interrupt classes obey priority; fixed streams reconstruct identical policy-visible state; no model memory is authoritative; generated tests; `just check`. |
| [ ] | `REF-1` | L | `LOOP-1`, M1-M7 | Deterministic oracle reference policy for normal multi-window work plus dynamic obstruction, occlusion, contact, stability, resource, provider, and recovery failures. | Fixed normal job completes; dynamic cases invalidate stale evidence and terminate safely without unbounded retries; fake/Genesis-neutral contract tests; artifacts; `just check`. |

## M12 Batches: First Realistic Evaluations

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-12` | M | `REF-1`, `DQA-10` | Audit paired oracle/candidate observations, revision alignment, missingness, comparison strata, and absence of oracle leakage in candidate inputs. | Pairing/plumbing defects fail before comparison; affected M10-M11/provider data is repaired and regenerated; no oracle fill-in; `just check`. |
| [ ] | `SHD-1` | M | `QH-1`, `DQA-12` | Oracle/candidate comparison for belief fields, identities, slow context, and fast proposals with capability, downstream-decision, authorization, and job-effect deltas. | Shadow output cannot affect action; harmless representation differences remain distinct from changed decisions; byte-stable comparison fixtures; `just check`. |
| [ ] | `ACT-1` | M | `SHD-1`, `BEL-1` | Versioned field/responsibility activation configuration, evidence expiry, operating-slice limits, and explicit provider-loss outcomes. | One field switches independently; stale/missing qualification blocks activation; model-backed run never silently falls back to oracle; `just check`. |

## M13 Batches: Model-Backed 2D Perception

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DATA-1` | L | `ACT-1`, `DQA-9`, relevant M8 rendering truth | Deterministic train/development/held-out scene/frame manifests, calibration, boxes/masks/keypoints, visibility/occlusion, degraded-view truth, and export schema. | Split-leakage tests; missing versus occluded truth; reproducible export; stratified visual sample review; `just check`. |
| [ ] | `DQA-13` | L | `DATA-1` | Audit frame provenance, calibration, labels, visibility/negative truth, diversity/balance, scene/seed leakage, degraded conditions, and downstream-decision coverage. | Failures route to M8 rendering/generation/assets or `DATA-1`; source is fixed and all exports invalidated/regenerated; model work cannot filter bad examples; `just check`. |
| [ ] | `P2D-1` | L | `DQA-13` | Measured window, pane, frame, open/obstructed-state, and decorative-obstacle 2D provider with confidence/no-result semantics. | Predeclared held-out thresholds; partial/reflective/occluded/look-alike/water-spray slices; false/duplicate target effects; post-model error analysis can reopen `DQA-13`; model artifacts; `just check`. |
| [ ] | `P2D-2` | L | `DQA-13` | Measured terrain/surface, person/car/animal, door, step/drop, hose/cable, debris, and protected-object evidence for the declared slice. | False-safe and protected-object false-negative results separated from aggregate accuracy; downstream route/stabilizer effects; error clusters can reopen `DQA-13`; no direct 3D/safety authority; `just check`. |

## M14 Batches: 3D Grounding And Persistent Identity

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-14` | L | `P2D-1`, `BEL-1`, M8 geometry truth | Audit multi-view calibration/transforms/timestamps, spatial truth, identity continuity, occlusion/reappearance, association labels, and viewpoint diversity. | Failures route to M8, M10-M11, M13, or spatial export owners; derived grounding/identity artifacts are regenerated; `just check`. |
| [ ] | `GND-1` | L | `DQA-14` | Calibrated 2D-to-site/robot-frame points, poses, extents, surfaces, and conservative occupied regions with uncertainty and provenance. | Held-out spatial/uncertainty metrics; frame/calibration mismatch failure; no false precision; downstream authorization tests; error analysis can reopen `DQA-14`; `just check`. |
| [ ] | `ASSOC-1` | L | `GND-1`, `ID-1` | Model-backed multi-view/temporal association for windows, panes, obstacles, and persistent task objects. | Missed/duplicate/identity-switch/merge/split/reappearance metrics; job-effect trace; occlusion/multi-camera fixtures; `just check`. |

## M15 Batches: Reconstruction, Localization, And Dynamic World Model

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-15` | L | `GND-1`, `ASSOC-1`, M8 dynamic/spatial truth | Audit camera trajectories, temporal continuity, localization/relocalization loops, spatial/dynamic truth, changed-object events, and policy-query coverage. | Failures route to M8, M11, or M13-M14 sources and invalidate map benchmarks/results; repeated static views cannot pass as dynamic diversity; `just check`. |
| [ ] | `MAP-1` | L | `DQA-15`, `SHD-1` | Equivalent benchmark of credible occupancy/SDF/point-cloud/mesh/radiance/hybrid candidates and a representation decision record. | Policy-query accuracy, uncertainty, update/query cost, memory, runtime, unsupported cases, and migration cost; visual quality cannot decide alone; `just check`. |
| [ ] | `MAP-2` | L | `MAP-1`, `ASSOC-1` | Initialization, incremental reconstruction, localization/relocalization, drift/map consistency, and uncertainty-bearing policy queries. | Held-out localization/geometry/query/runtime thresholds; inconsistent/unlocalized state blocks motion; toleranced deterministic replay; `just check`. |
| [ ] | `DYN-1` | L | `MAP-2`, `ID-1`, M8 `O9` | Online updates for supported doors/gates, vehicles/bins, people, vegetation, clutter, visibility, and occupied-site changes with targeted invalidation. | Update latency and false-negative results; stale routes/base/visibility become unusable; unrelated job evidence persists; dynamic policy suite; `just check`. |

## M16 Batches: Terrain And Support Estimation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-16` | L | `P2D-2`, `GND-1`, `MAP-2`, M8 terrain truth | Audit terrain families, material/geometry truth, route/support footprints, mixed transitions, unequal support, uncertainty cases, and class/decision balance. | Missing terrain/support strata route to M8 or M13-M15 owners; affected model/policy evidence is invalidated and regenerated; `just check`. |
| [ ] | `TERR-1` | L | `DQA-16` | Fused terrain class, geometry, slope/cross-slope, roughness, traction/soft-risk, traversability, and separate stabilizer-support evidence. | Hard/soft/uneven/sloped/mixed/step/unequal-support held-out slices; uncertainty/freshness results; error clusters can reopen `DQA-16`; `just check`. |
| [ ] | `TERR-2` | M | `TERR-1`, `MAP-2`, existing M4/M7 | Deterministic integration with route, base-placement, boundary, stabilizer, and stability gates plus terrain-stratified policy report. | False-safe route/support outcomes reported separately; uncertain model cannot override rejection; fixed policy scenarios; `just check`. |

## M17 Batches: Task And Disturbance Estimators

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-17` | L | `ACT-1`, M4-M6, relevant M8 truth | Separately audit completion sequences, wind/load/contact time series, and hose/water transitions for temporal alignment, failures, denominators, diversity, and policy effects. | Each sub-dataset passes independently; failures route to M4-M8 or collection/export owner and invalidate dependent estimators; one adequate sub-dataset cannot mask another; `just check`. |
| [ ] | `COMP-1` | L | `P2D-1`, `GND-1`, `DQA-17` | Geometric reference plus visual/reconstructed/hybrid completion provider returning coverage, gaps, outcome proposal, confidence, and provenance. | Completion error, false completion/second pass, occlusion/decorative/contact slices, downstream job effect; error analysis can reopen `DQA-17`; no direct job mutation or real-cleaning claim; `just check`. |
| [ ] | `WIND-1` | L | `DQA-17`, existing M4 | Measured sensor-fusion/learned wind-load-contact estimate or explicit evidence-backed unsupported result with required future sensor. | Mean/gust/ramp/step/reversal/under-read/delay/stale/contact-loss slices; false-safe and latency metrics; error analysis can reopen `DQA-17`; unsupported mandatory capability blocks the milestone or requires prior explicit plan/paper re-scope; `just check`. |
| [ ] | `HOSE-1` | L | `DQA-17`, M8 `O6`/`O8` plus task-oracle truth | Hose anchor/connectivity, length/slack/reach, route interaction, drag/tension/snag, water source/level/flow, and policy effects. | Connected versus tank-reserve reachability; snag/drag consequence; reproducible exhaustion denominator/recovery; error analysis can reopen `DQA-17`; `just check`. |

## M18 Batches: Slow VLM/Omnimodal Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `SLOW-1` | M | `LOOP-1`, `ACT-1` | Structured slow-context/mission-constraint contract and deterministic instruction, prioritization, exception, and recovery baseline. | Assumption invalidation; deterministic precedence/expiry; ambiguous/unsafe instruction clarification; replay fixtures; `just check`. |
| [ ] | `DQA-18` | L | `SLOW-1`, relevant M8/M11 episodes | Audit instruction/scene/job episodes, ambiguity/counterexamples, priority conflicts, recoveries, context revisions, outcome labels, diversity, and split leakage. | Failures route to M8, M11, or slow-context collection owner; hard instructions cannot be filtered; artifacts regenerate before VLM qualification; `just check`. |
| [ ] | `SLOW-2` | L | `DQA-18`, `SHD-1` | Versioned VLM/omnimodal provider using selected visual/belief/robot/job/history/instruction context with shadow and activation evidence. | Held-out instruction/planning/ambiguity/scene-change/latency/failure thresholds; error analysis can reopen `DQA-18`; no free-form motion authority or required chain of thought; artifacts; `just check`. |

## M19 Batches: Fast Embodied VLA Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `FAST-1` | L | `PROP-1`, `REF-1`, `SHD-1` | Equivalent action-representation/timing benchmark and decision record per navigation, alignment, and cleaning responsibility. | Same tasks/safety authority; fidelity, latency, observability, compatibility, cost, unsupported cases, horizon/cadence/termination decision; `just check`. |
| [ ] | `TRAJ-1` | L | `FAST-1`, M8/M11/M13-M17 sources | Generate and version model-ready navigation, alignment, cleaning, contact, interruption, recovery, negative, and unsafe-action sequences with observation/action history, splits, labels, and trajectory provenance. | Reproducible trajectory manifests; action/frame/time validation; no held-out leakage; actual sequence diversity rather than repeated one-scene rollout; training-ready sample inspection; `just check`. |
| [ ] | `DQA-19` | L | `TRAJ-1` | Audit embodied sequences for observation/action alignment, history, action semantics/rates/limits, demonstrations, negative/unsafe actions, contact/recovery transitions, diversity, and held-out leakage. | Failures route to the earliest scenario, belief, estimator, or trajectory collector; checkpoints/evaluations invalidate after regeneration; no deterministic hard-code substitutes for missing trajectories; `just check`. |
| [ ] | `FAST-2` | L | `DQA-19`, `MAP-2`, `TERR-2` | Selected VLA/learned/hybrid navigation and local-obstacle-response policy with complete model work-package record, history, slow context, authorization, and fallback. | Model materially owns the evaluated action rather than endorsing a deterministic action; held-out route/narrow-access/obstacle/boundary/terrain/dynamic/latency results; unsafe reject versus false-safe accept; model errors can reopen `DQA-19`; watchdog failure path; `just check`. |
| [ ] | `FAST-3` | L | `DQA-19`, `GND-1`, `COMP-1` | Model-backed/hybrid visual alignment, mast/contact movement, and cleaning proposals plus complete model work-package record in the selected representation. | Model materially owns the evaluated motion proposal; held-out target/coverage/contact/frame/visibility/force/latency/action-limit results; model errors can reopen `DQA-19`; bounded termination; all deterministic invariants preserved; `just check`. |

## M20 Batches: Integrated Model-Backed Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-20` | L | M13-M19 required capabilities, `M8-FINAL` | Audit integrated business scenes for mutually compatible revisions, complete active-provider inputs, cross-capability combinations, failures, denominators, and operating-slice coverage. | Missing/incompatible data routes to earliest M8-M19 owner; no oracle fill or silent downgrade; dependent integrated artifacts regenerate; `just check`. |
| [ ] | `INT-1` | L | `DQA-20` | Model-derived-belief/deterministic-reference-policy variant with explicit ownership and oracle shadow only. | No undeclared oracle decision input; provider failure is autonomous-incomplete; capability/downstream errors reconcile with jobs; fixed business subset; integration failures can reopen `DQA-20`; `just check`. |
| [ ] | `INT-2` | L | `INT-1`, `SLOW-2`, `FAST-2`, `FAST-3` | Independently switchable deterministic, slow-only, fast-only, and combined variants with dynamic/failure/instruction cases. | Exact ownership per variant; comparable ablations; combined variant completes declared subset without routine decisions; safety/failure/intervention metrics separated; `just check`. |

## M21 Batches: Integrated Reliability Evaluation And Improvement

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `EVAL-1` | M | `INT-2`, `M8-FINAL` | Autonomous-attempt/success contract; paper metric formulas; completion/challenge eligibility; mandatory strata and quotas; disjoint train/dev/validation/future-qualification reservations; variants, intervals, taxonomy, and missing-result treatment. | Manual help, oracle input, safe rejection, timeout, crash, provider loss, false completion, resource overrun, and terminal-state semantics are tested; every paper metric has a machine-readable field/denominator; future qualification remains sealed; `just check`. |
| [ ] | `DQA-21` | L | `EVAL-1` | Audit exact development/validation data for task eligibility, strata, coverage, duplicates/leakage, labels/truth, denominators, revisions, failure observability, and statistical adequacy. | At least 100 unique validation jobs and 20 eligible attempts per mandatory stratum; defects route to earliest owner and invalidate dependents; no filtering, oracle fill, or future-qualification access; `just check`. |
| [ ] | `EVAL-2` | L | `DQA-21` | Execute frozen oracle/reference, belief-only, slow-only, fast-only, and combined variants on development/validation suites; produce per-attempt records, aggregates, intervals, slices, latency/resources, and evidence-backed failure ledger. | Exactly one attempt per manifest/candidate; all failures attributed to active ownership and task truth; oracle/model results separate; discovered data defects reopen `DQA-21`; rerunnable aggregation and `just ci`. |
| [ ] | `REL-1` | L | `EVAL-2` | Repeated named source-remediation cycles with regenerated data/checkpoints/evidence and full regression until the frozen combined candidate is ready for qualification. | At least 90% observed success overall and in every mandatory stratum on current development and validation reports; zero executed critical safety failures across completion/challenge runs; no unresolved repeated/critical cluster, oracle rescue, human rescue, seed filtering, or qualification leakage; `just ci`. |

## M22 Batches: 90% Autonomous Completion Qualification And Paper Evidence

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `QUAL-1` | M | `REL-1`, `M8-FINAL` | Preregistered immutable candidate/protocol plus a fresh sealed suite with at least 100 unique completion-eligible jobs, 20 eligible attempts per mandatory stratum, and a separate challenge suite. | Software/policy/provider/model/prompt/threshold/simulator/generator/asset/task/aggregation revisions frozen before outcomes; no prior-suite overlap; one-attempt rule encoded; `just check`. |
| [ ] | `DQA-22` | L | `QUAL-1` | Pre-result audit of suite provenance, eligibility, quotas, truth/denominators, revision compatibility, leakage, statistical adequacy, and complete attempt observability. | Audit runs without exposing policy outcomes; any defect invalidates freeze and routes to earliest M8-M21 owner; no manifest removal/relabeling; `just check`. |
| [ ] | `QUAL-2` | L | `DQA-22` | Execute the sealed candidate once per completion/challenge manifest and publish immutable per-attempt records, raw rates, 95% intervals, strata, paper metrics, ablations, failures, latency/resources, and reproducibility bundle. | Combined policy achieves >=90% overall and per mandatory stratum; zero critical safety failures; all timeouts/crashes/missing/provider/intervention/safe-incomplete outcomes retained; failure routes back to M21 with this suite converted to regression and a fresh future suite required; qualification command and `just ci`. |
| [ ] | `PAPER-1` | M | `QUAL-2` | Claim-by-claim manuscript audit and update mapping every statement to qualification result, baseline/ablation, limitation, proposed design, or future work. | Every capability row closes explicitly; observed rate and confidence interval worded accurately; all paper metrics reported; no unsupported physical/cleaning/sim-to-real claim; paper builds and repository checks pass. |

## Paper-Capability Closure Matrix

| Paper component | Contract/reference | Model implementation | Final closure |
| --- | --- | --- | --- |
| Vision/audio-capable large-model reasoning | `SLOW-1` | `SLOW-2` | `INT-2`, `QUAL-2`, `PAPER-1` |
| Embodied language/VLA policy | `PROP-1`, `FAST-1` | `FAST-2`, `FAST-3` | `INT-2`, `QUAL-2`, `PAPER-1` |
| Fast and slow planning | `LOOP-1`, `SLOW-1`, `FAST-1` | `SLOW-2`, `FAST-2`, `FAST-3` | `INT-2`, `QUAL-2` |
| 2D detection helpers | `DATA-1` | `P2D-1`, `P2D-2` | `INT-1`, `QUAL-2` |
| 3D detection and grounding | `BEL-1`, `GND-1` | `GND-1` | `INT-1`, `QUAL-2` |
| Progressive reconstruction and SLAM | `MAP-1` | `MAP-2` | `INT-1`, `QUAL-2` |
| Persistent window counting/no duplicates | `ID-1` | `ASSOC-1` | `INT-1`, `QUAL-2` |
| Dynamic environment update | `REF-1`, M8 `O9` | `DYN-1` | `INT-2`, `QUAL-2` |
| Terrain tracking and decisions | M8 truth, `TERR-1` | `P2D-2`, `GND-1`, `TERR-1` | `TERR-2`, `INT-1`, `QUAL-2` |
| Deterministic job tracking | Existing M6, `ID-1`, `REF-1` | Models stay proposal-only | `INT-1`, `QUAL-2` |
| Deterministic cleaning coverage | Existing M5, `REF-1` | Optional `FAST-3` motion | `INT-2`, `QUAL-2` |
| Cleaning completion | Existing geometric reference | `COMP-1` | `INT-2`, `QUAL-2` |
| Interpretable stability | Existing M4, `PROP-1` | `WIND-1` estimates inputs only | `INT-2`, `QUAL-2` |
| Wind estimation | M4/scenario truth | `WIND-1` | `INT-2`, `QUAL-2` |
| Hose and detached water | M8 `O6`/`O8` plus task-oracle truth, `REF-1` | `HOSE-1` | `INT-2`, `QUAL-2` |
| Optional natural-language instructions | `SLOW-1` | `SLOW-2` | `INT-2`, `QUAL-2` |
| Paper metrics and claims | `QH-1` | All capability batches | `EVAL-1`, `QUAL-1`, `QUAL-2`, `PAPER-1` |

No row may be removed because the oracle reference policy succeeds. The minimum
model-backed responsibility map and operating slice are frozen by `MLP-10` before
downstream qualification. Moving a capability to P1 requires an explicit earlier
paper/implementation-plan revision; it cannot be decided after final results to
turn a failed model-backed claim into success.

## Immediate Execution Horizon

The initial execution horizon is:

1. Merge architecture PR #40.
2. Implement M9 `ENVF-1`, `OBS-1`, and `TRUTH-1` against available M8 fixtures.
3. Implement `TRACE-1` and `POP-1`, then accept them against `M8-FINAL` sources.
4. Run `DQA-9` and repair every common source failure in M8 or M9.
5. Implement M10 `QH-1` and `DQA-10` against the accepted M9 handoff.
6. Implement `MLP-10` real-model probes and freeze minimum model ownership.
7. Implement `KRN-1` only after probe findings are recorded.
8. Implement `PROP-1`, including the audit of the unmerged M10 provider work.

After those contracts merge, `BEL-1` and provider-specific work can proceed
without creating incompatible state or proposal boundaries.
