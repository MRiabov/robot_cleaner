# Robotic Policy Execution Tracker

Status: Proposed; 0 of 56 initial ledger items accepted (55 delivery batches and
1 iterative convergence gate) Owner: Maksym Riabov Scope owner:
[Robotic policy architecture](../../software/robot-policy/architecture.md)
Milestone owner:
[Software implementation plan](../../software/implementation-plan.md)
Architecture PR: [#40](https://github.com/MRiabov/robot_cleaner/pull/40)

## Purpose

This is the execution ledger beneath policy/data Milestones 9 through 22.
The implementation plan defines the capability outcome and acceptance gate for
each milestone. This tracker divides each milestone into coherent mergeable
batches, records their dependencies, and prevents any policy-relevant paper
component from disappearing between the architecture and final evaluation.

An implementation agent should load one delivery batch, its owning milestone,
its direct dependencies, and the relevant architecture section. It should not
attempt an entire milestone or the whole policy program in one PR.

## Execution Rules

1. Start with the first unchecked batch whose dependencies are accepted.
2. Use one feature worktree and PR per batch. A batch marked `L` may use two
   explicitly linked dependent PRs but remains unchecked until both merge.
3. Copy the batch deliverable and acceptance evidence into the PR description.
4. Mark a batch complete only after implementation, tests, artifacts, canonical
   documentation, and required checks are merged to `main`.
5. Oracle, deterministic, replay, stub, model, and hybrid results remain
   distinct. One prediction origin never satisfies another origin's evidence.
6. Record capability quality and its downstream target, route, authorization,
   job, and safety effects. A standalone model metric is not sufficient when the
   error changes policy behaviour.
7. Every stochastic artifact records fixed seeds plus software, scenario,
   parameter, prediction origin, model, prompt, and policy revisions.
8. Model output never weakens deterministic runtime authority.
9. `UNSUPPORTED`, `NOT_RUN`, failed, and approved deferred outcomes remain
   visible; absence never means pass.
10. Stop at the action-representation, world-representation, prediction-origin,
    and threshold decision gates defined by the owning milestones. The minimum
    model-backed operating slice frozen by `MLP-10` may change only through an
    explicit product, paper, and implementation-plan revision before affected
    downstream qualification; late failure is not a scope decision gate.
11. Run the owning milestone's `DQA-*` batch against the exact latest data
    revision before downstream qualification. A previously accepted data gate is
    reopened when model error analysis exposes a new systematic data defect.
12. When a data gate fails, fix the earliest owning source and regenerate
    dependent data, model, checkpoint, and evaluation artifacts. Do not patch
    the consumer or filter the failing examples merely to preserve forward
    progress.
13. A combined-policy result below the 90% readiness or qualification gate must
    create named reliability remediation; producing a report does not close the
    policy program.
14. Every completion-eligible job-manifest/candidate pair contributes exactly
    one externally initiated attempt. Do not rerun only failures, discard
    timeouts or missing results, or convert intervention and safe-incomplete
    outcomes into success.
15. Final qualification data is sealed. A failed qualification suite becomes
    regression data, work routes back to M21 and the earliest owning milestone,
    and the next candidate uses a fresh preregistered suite.
16. Treat each ledger item according to its declared role. Foundation, data,
    decision, comparison, and qualification work enables or proves capability;
    it is not itself model-backed autonomy. Only a row classified as a model or
    integrated capability may claim that responsibility, and only when the
    model materially owns the evaluated output and changes downstream policy or
    business behaviour.
17. The deterministic reference policy is an executable specification, oracle
    upper bound, regression baseline, and trajectory source. Once `REF-1` meets
    its gate, do not extend it to substitute for an incomplete model capability;
    later deterministic changes require an attributed deterministic owner from
    an ablation or failure-remediation cycle.
18. Genesis robot-execution evidence requires accepted `M3-R1/R6`. The complete
    articulated model must be accepted before its represented wheels,
    stabilizers, mast, and compliant brush can supply motion/contact evidence.
    A placeholder assembly, rigid or visual-only brush, accepted command,
    fake-localization update, free-base write, hidden drive body, or direct mast
    endpoint assignment cannot qualify a cleaning, trajectory, integrated-
    policy, or autonomous-completion episode. Navigation-only evidence may use
    the recorded `visual_only` brush mode but cannot be relabelled as cleaning.

Status notation:

- `[x]`: merged and accepted for the stated batch scope.
- `[-]`: work in progress with significant implementation evidence, but not yet
  accepted for the stated batch scope.
- `[ ]`: not started or lacking significant implementation evidence.
- `BLOCKED(decision)`: evidence is ready but an owner decision is required.
- `REOPENED(data:<DQA-ID>)`: previously accepted evidence is invalid for the
  current consumer because a later data gate found a source defect.
- `REOPENED(reliability:<failure-cluster>)`: a later integrated or qualification
  run has routed a repeatable capability failure back to this batch.

Complexity notation:

- `S`: narrow PR.
- `M`: normal PR.
- `L`: one large or two dependent PRs under one acceptance gate.
- `G`: an iterative convergence gate, not a PR. It creates named remediation
  batches until its acceptance condition is satisfied.

## Current Baseline

- M1-M2, M4, and M6 are merged deterministic foundations.
- M3 is reopened under
  [`M3-R1`](./p0-genesis-robot-mobility.md). Its reset/step, adapter, semantic
  identifiers, and headless CI boundary remain usable. Its current box chassis,
  fixed visual-only wheels, invisible support proxies, direct free-base drive,
  and direct mast endpoints do not constitute an accepted robot or motion path.
- M5's cleaning policy and M7's site-boundary/navigation contracts remain
  useful deterministic references. Their final Genesis acceptance is suspended
  until `M3-R1` and the respective single-pane/two-window reruns pass.
- M8 remains in progress and supplies the qualified rendering, geometry,
  dynamics, task truth, dynamic events, immutable business suite, and M21-M22
  metric denominators used downstream.
- M9 owns the policy-ready environment factory, calibrated observation/truth
  separation, raw episode recording/replay, and population catalog derived from
  the common source requirements in all later DQA gates.
- The timestamped [M9 execution boundary recorded at 2026-07-14
  06:54 IST](./m9-execution-boundary-2026-07-14.md) defines which fixture-backed
  M9 implementation may proceed immediately while M8 and `M3-R1` remain open.
  It authorizes parallel implementation, not early acceptance, and does not
  replace the batch dependencies or evidence below.
- `feature/p0-model-integration` at audited revision `963f619` contains reusable
  prediction-origin, subprocess, pane-proposal, gating, and evaluation work. It
  is unmerged and does not satisfy any batch until audited against M10
  contracts.
- M9-M12 contracts and oracle-fixture parts of M11 can proceed before
  `M8-FINAL`; M9 acceptance and environment-derived model data require the
  corresponding accepted M8 sources. Motion-dependent `LOAD-1`, traces,
  reference-policy jobs, trajectory data, and later integrated evidence also
  require accepted `M3-R1`.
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
its owning tracker and add a named remediation batch such as `<owner>-R1`. Do
not rewrite history or silently extend the downstream PR. The remediation PR
fixes the source and updates its regression coverage; only then are derived
artifacts regenerated and the failed `DQA-*` batch rerun. Remediation batches
are appended to the initial ledger as they are discovered.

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

Adequate data does not imply an adequate policy. `EVAL-2`, `REL-GATE`, and
`PQUAL-2` classify every failed autonomous attempt using the complete event and
prediction-origin ownership record. Primary and contributing ownership may route
to:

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
regenerates dependent artifacts, and returns to M21. `REL-GATE` remains
incomplete until the combined model-backed candidate achieves at least 90%
observed autonomous completion overall and in every mandatory stratum on frozen
development and validation reports, with zero executed critical safety failures.

If `PQUAL-2` fails, the immutable result is retained and reported. That suite is
never used again as unseen qualification evidence: it becomes a regression
suite, remediation routes through M21, and `PQUAL-1`/`DQA-22` freeze a new
never-inspected suite. This cycle repeats until the M22 acceptance gate passes.

## Ledger-Item Roles

The role is part of acceptance. Completing an enabling or evidentiary item does
not mean that the robot acquired another autonomous capability.

| Role | Ledger items | What acceptance means |
| --- | --- | --- |
| Simulation/data foundation | `ENVF-1`, `LOAD-1`, `OBS-1`, `TRUTH-1`, `TRACE-1`, `POP-1`, `DATA-1`, `TRAJ-1` | Reproducible sources or datasets exist for later capability work; no model or autonomy claim is closed. |
| Policy/evidence foundation | `EVID-1`, `KRN-1`, `PROP-1`, `BEL-1`, `ID-1`, `LOOP-1`, `OWN-1` | Typed policy state, evidence, ownership, and execution semantics exist; no learned capability is implied. |
| Reopenable data gate | `DQA-9`, `DQA-10`, `DQA-11`, `DQA-12`, `DQA-13`, `DQA-14`, `DQA-15`, `DQA-16`, `DQA-17`, `DQA-18`, `DQA-19`, `DQA-20`, `DQA-21`, `DQA-22` | The exact current consumer data is adequate. Later error analysis may reopen the gate and invalidate dependent evidence. |
| Real-model risk investigation | `MLP-10` | Real weights and model providers expose feasibility, data, I/O, latency, and ownership constraints; probe success does not close the later capability. |
| Deterministic reference/baseline | `REF-1`, `SLOW-1` | An executable specification, upper bound, or actual deterministic comparator exists; it cannot satisfy the corresponding model-backed claim. |
| Technical decision | `MAP-1`, `FAST-1` | Equivalent evidence supports a consequential representation choice; the decision itself is not autonomous capability. |
| Prediction-origin impact evaluation | `COMPARE-1` | Candidate model effects can be attributed without controlling the robot; this is diagnostic evidence, not a business outcome. |
| Model-backed capability | `P2D-1`, `P2D-2`, `GND-1`, `ASSOC-1`, `MAP-2`, `DYN-1`, `TERR-1`, `COMP-1`, `WIND-1`, `HOSE-1`, `SLOW-2`, `FAST-2`, `FAST-3` | A documented model materially owns the evaluated output and its downstream policy/business effects are measured. |
| Deterministic capability integration | `TERR-2` | Model evidence changes robot behaviour while deterministic runtime authority remains final. |
| Integrated capability/ablation | `INT-1`, `INT-2` | Active prediction-origin ownership is explicit; `INT-1` isolates model-belief effects, while `INT-2` is the combined paper-faithful policy. |
| Evaluation/protocol | `EVAL-1`, `EVAL-2` | Business success semantics and comparative results are reproducible; evaluation does not itself improve the policy. |
| Iterative reliability gate | `REL-GATE` | Named remediation batches have converged to the readiness threshold; this is not a one-PR implementation batch. |
| Qualification/evidence closure | `PQUAL-1`, `PQUAL-2`, `PAPER-1` | The frozen candidate and suite prove—or fail to prove—the product target and manuscript claims without tuning in place. |

## Delivery Summary

| Milestone | Capability | Ledger items | Completion item |
| --- | --- | ---: | --- |
| M9 | Policy-ready simulation and data handoff | 6 | `DQA-9` |
| M10 | Policy contracts and evidence foundation | 5 | `PROP-1` |
| M11 | Oracle closed-loop reference policy | 5 | `REF-1` |
| M12 | First realistic evaluations | 3 | `OWN-1` |
| M13 | Model-backed 2D perception | 4 | `P2D-2` |
| M14 | 3D grounding and persistent identity | 3 | `ASSOC-1` |
| M15 | Reconstruction, localization, and dynamic world model | 4 | `DYN-1` |
| M16 | Terrain and support estimation | 3 | `TERR-2` |
| M17 | Completion, wind/contact, hose, and water estimation | 4 | `HOSE-1` |
| M18 | Slow VLM/omnimodal reasoning policy | 3 | `SLOW-2` |
| M19 | Fast embodied action and cleaning supervision | 5 | `FAST-3` |
| M20 | Integrated model-backed robotic policy | 3 | `INT-2` |
| M21 | Integrated reliability evaluation and improvement | 4 | `REL-GATE` |
| M22 | 90% autonomous completion qualification and paper evidence | 4 | `PAPER-1` |

## Dependency Graph

```mermaid
flowchart TD
    M3R["M3-R1 articulated robot and motion"] --> LOAD
    M3R --> REF
    M8SRC["M8 worlds and truth"] --> ENVF["ENVF-1 artifact admission"]
    ENVF --> LOAD["LOAD-1 USD/Genesis materialization"]
    LOAD --> OBS["OBS-1 calibrated observations"]
    OBS --> SEP["TRUTH-1 separated truth views"]
    SEP --> TRACE["TRACE-1 raw episode replay"]
    TRACE --> POP["POP-1 population catalog"]
    POP --> DQ9["DQA-9 common source audit"]
    A["PR #40 architecture"] --> EVID["EVID-1 prediction and evidence contracts"]
    DQ9 --> EVID
    EVID --> DQ10["DQA-10 model-program source audit"]
    DQ10 --> MLP["MLP-10 early real-model probes"]
    MLP --> KRN["KRN-1 evidence and revisions"]
    KRN --> PROP["PROP-1 proposal boundary"]
    KRN --> BEL["BEL-1 world belief"]
    BEL --> ID["ID-1 identity and invalidation"]
    PROP --> LOOP["LOOP-1 policy loop"]
    ID --> LOOP
    LOOP --> REF["REF-1 oracle reference policy"]
    REF --> COMPARE["COMPARE-1 prediction-origin impact evaluation"]
    COMPARE --> OWN["OWN-1 model responsibility assignment"]
    OWN --> DATA["DATA-1 perception dataset"]
    DATA --> P2D["P2D model prediction origins"]
    P2D --> GND["GND-1 3D grounding"]
    GND --> ASSOC["ASSOC-1 model identity"]
    GND --> MAP["MAP-1 representation decision"]
    ASSOC --> MAP2["MAP-2 online world model"]
    MAP --> MAP2
    MAP2 --> DYN["DYN-1 dynamic update"]
    P2D --> TERR["TERR-1/2 terrain support"]
    GND --> TERR
    OWN --> EST["M17 estimators"]
    OWN --> SLOW["M18 slow policy"]
    REF --> FAST["FAST-1 action decision"]
    OWN --> FAST
    FAST --> TRAJ["TRAJ-1 embodied sequences"]
    TRAJ --> FASTPOL["FAST-2/3 model policies"]
    DYN --> INT["M20 integrated policy"]
    TERR --> INT
    EST --> INT
    SLOW --> INT
    FASTPOL --> INT
    M8["M8-FINAL"] --> INT
    INT --> EVAL["M21 development/validation evaluation"]
    EVAL --> REL["REL-GATE remediation convergence to >=90%"]
    REL --> QUAL["M22 sealed qualification"]
    QUAL --> PAPER["PAPER-1 claim audit"]
    DQFAIL["Any DQA failure"] --> SOURCE["Earliest owning source batch"]
    SOURCE --> REGEN["Fix source, regenerate, invalidate dependents"]
    REGEN --> DQFAIL
```

## M9 Batches: Policy-Ready Simulation And Data Handoff

The [M9 implementation tracker](./m9-implementation-tracker.md) owns M9's
detailed current state, evidence ledger, blockers, execution order, and
acceptance checklist. The summary rows here retain the cross-milestone
dependency route and must remain consistent with that authoritative M9 view.

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [-] | `ENVF-1` | M | Stable M3 adapter contracts, M8 manifest/export contracts | Immutable request and admission for neutral-manifest, OpenUSD-stage, canonical stage-inventory, sidecar, asset-closure and resolver-context artifacts; exporter/loader and complete revision bundle; requested spawn ID; separate request and environment-configuration digests; and neutral lifecycle ownership. It accepts artifact references, not scene/task truth, and exposes only policy-safe identity. | Exact hashes and canonical inventory/sidecar/closure/resolver metadata are registered and verified before backend initialization; equivalent configurations retain one configuration digest despite distinct request IDs; missing/stale/mismatched artifacts, schemas, revisions, or requested spawn IDs fail structurally; no policy Genesis/`pxr` import or full request leakage; `just check`. This contract batch may proceed while `M3-R1` is open but supplies no motion evidence. |
| [-] | `LOAD-1` | L | `ENVF-1`, `M3-R1`, M8 P2, qualified M8 spawn source | Verify the admitted bundle before Genesis initialization; load the precompiled stage without re-export/repair; assemble the one native scene-wide terrain height map, stage, URDF robot and role-specific primitives; materialize `KINEMATIC_VISUAL` content before scene build through `gs.materials.Kinematic()` as actual kinematic-solver-owned `KinematicEntity` objects rather than fixed/collision-disabled rigid entities; instantiate the resolved qualified spawn and initial state; and produce the semantic-root/prim/runtime mapping. | Every current compatible M8 bundle resets at the requested/default qualified spawn with the recorded complete initial state and mapping; exactly one height-map digest and native `Terrain` locator agree with M8 `ENV-013`; mapping, role, runtime entity/solver type, asset, support, clearance, revision and spawn disagreement fail; visual-only context adds zero rigid-solver entities/geometries; no fallback relocation or silent re-export; bounded drive/mast smoke uses the accepted M3 controller and measured Genesis state rather than fake/direct state mutation; `just check`. |
| [-] | `OBS-1` | L | `LOAD-1` | Versioned sensor rig with synchronized RGB/depth/semantic/normal channels where supported, calibration, site/robot frames, simulation timestamps, policy-visible localization and measured robot state, missingness, and semantic identity. Every frame carries the environment-configuration, stage-inventory, sidecar, runtime-mapping and sensor-rig revisions. Sensor world poses derive from the instantiated robot transform and versioned extrinsics. | Cross-view calibration/ID/time/transform fixtures; initial localization is explicitly distinct from exact simulator pose; missing/occluded/unsupported/stale states remain distinct; Genesis observations match manifests; `just check`. |
| [-] | `TRUTH-1` | M | `OBS-1`, M8 task truth | Physically separate policy-visible observations and localization, training-only paired simulator pose/truth, and evaluator-only spawn qualification/task oracle/outcomes. | Serialization/configuration mutations prove zero exact-spawn or oracle leakage; training/evaluator joins require explicit stable frame/scene/time IDs; `just check`. |
| [-] | `TRACE-1` | L | `TRUTH-1` | Append-only raw episode record aligning observations, bounded commands/results, faults, revisions, dynamic events, and separately held evaluator truth, plus deterministic replay. | Fixed episodes reproduce trace/outcome digests; temporal/frame/action misalignment and unobservable failures fail; no model-ready transformation is hidden here; `just check`. |
| [-] | `POP-1` | M | `TRACE-1`, M8 populations | Catalog for synthesis, development, validation, future-qualification, and challenge reservations with provenance, hashes, duplicate/near-duplicate checks, and throughput. | Population overlap/leakage and near duplicates fail; sealed outcomes remain inaccessible; representative consumer executes/replays mandatory strata; budgets and `just check` pass. |
| [-] | `DQA-9` | L | `POP-1` | Audit common source requirements derived from DQA-10 through DQA-22: provenance, frames/calibration/time, identity, label/visibility truth, continuity, terrain/dynamics, observation/action alignment, leakage, failure observability, diversity, and downstream derivability. | Every common requirement maps to an M8/M9 artifact and mutation test; inadequacy routes to its source; later dataset builders derive inputs without changing M8/M9 or reading hidden truth; consumer-specific adequacy remains with its DQA gate; `just check`. |

### Fixture Foundation Evidence — 2026-07-14

The dated [M9 execution boundary](m9-execution-boundary-2026-07-14.md)
authorized fixture-backed implementation without accepting M9. The following
foundations are merged, so their status cells above are marked work in progress
rather than accepted:

| Batch | Merged PR | Fixture-only delivered boundary | Mandatory closure rerun |
| --- | --- | --- | --- |
| `ENVF-1` | [#63](https://github.com/MRiabov/robot_cleaner/pull/63), [#68](https://github.com/MRiabov/robot_cleaner/pull/68), and follow-up [#135](https://github.com/MRiabov/robot_cleaner/pull/135) | Immutable request/lifecycle foundation plus structural P2 sidecar and P4 asset-closure admission, canonical digest recomputation, exact closure-member verification, and pre-builder structured rejection | Register and admit every exact accepted M8 bundle and its accepted qualified/default spawn source |
| `LOAD-1` | [#94](https://github.com/MRiabov/robot_cleaner/pull/94) and follow-up [#136](https://github.com/MRiabov/robot_cleaner/pull/136) | P2-stage inventory/exporter checks; exact semantic/runtime entity sets, root-prim/runtime-locator/name bindings, role-specific Genesis entity families, and post-build cleanup on disagreement | Accepted M8 qualified spawns, M3-R1 measured motion, and complete M8 sources |
| `OBS-1` | [#95](https://github.com/MRiabov/robot_cleaner/pull/95) | Policy-visible channel/calibration/frame/time/revision schemas and no simulator-pose serialization; the later active residential batch adds a complete four-role development capture and physically separated simulator truth | Rear-camera mount remediation, measured observation emission, failure-state evidence, and every accepted M8 scene |
| `TRUTH-1` | [#96](https://github.com/MRiabov/robot_cleaner/pull/96) | Separate policy, training, and evaluator records with explicit join keys | Accepted M8 task truth, qualified spawns, and full scene identities |
| `TRACE-1` | [#97](https://github.com/MRiabov/robot_cleaner/pull/97) | Append-only raw records, canonical digests, replay, and alignment rejection | Representative measured Genesis episodes after M3-R1 and accepted M8 dynamics/truth |
| `POP-1` | [#98](https://github.com/MRiabov/robot_cleaner/pull/98) | Controlled catalog/reservation, split isolation, duplicate checks, sealed outcomes | M8 corpus, `ENV-011` reservation sizes/strata, and measured throughput |
| `DQA-9` | [#99](https://github.com/MRiabov/robot_cleaner/pull/99) and follow-up [#137](https://github.com/MRiabov/robot_cleaner/pull/137) | Fixture audit schemas plus executable DQA-10-through-DQA-22 source requirements, exact unit/stratum accounting, maturity and acceptance-evidence boundaries, deterministic gap reporting, and registration of the real residential generator as `IMPLEMENTED_UNACCEPTED` supply | Exact accepted M8/M9 sources, real reservations/traces, and motion-backed evidence; every mapped source must reach accepted maturity before DQA-9 can close |

`ENVF-1` remains real-source integration-incomplete after the fixture admission
follow-up in [#135](https://github.com/MRiabov/robot_cleaner/pull/135). The
tracker must not mark any M9 batch accepted until its row's full real-source
evidence passes.

The active
[O1--O6 residential-source integration batch](m9-envf1-residential-source.md)
publishes a development-grade M8 bundle through the final `ENVF-1` interface. It
remains `[-]`: development admission against an unaccepted upstream source does
not close the every-accepted-scene or `M8-FINAL` evidence requirements.

The dependent
[residential materialization batch](m9-load1-residential-materialization.md)
implements `LOAD-1A`: exact O1--O6 stage/terrain/robot assembly, initial-state
application, and runtime mapping. Static batching preserves 425 semantic
bindings while reducing the environment from 425 unique rigid entities to one
static collision aggregate plus the native terrain. Static semantic roots map to
that shared entity; Genesis link and geometry identities are deliberately not
part of the runtime contract. Cache-available runs measured 51.35--75.19
seconds; the separately measured 205.08-second isolated-cache benchmark is not
governed by the ordinary 180-second warm atlas deadline. `LOAD-1` remains `[-]`
pending accepted upstream sources and controller-backed `LOAD-1B` evidence.

Those rigid counts and timings belong to the pre-PR-164 development source. A
current full rigid rerun reaches reset with the shared static aggregate; final
every-source counts and timings remain open.

The dependent
[admitted residential visual preview](m9-residential-visual-preview.md) provides
a reproducible `FAST_VISUAL_ONLY` review path over that same verified
registration. The inspected seed-0 camera-v2 artifact contains five canonical
views, 496 semantic bindings over 494 environment `KinematicEntity` objects, one
kinematic robot, zero rigid entities, and no collision. It is useful M9
development evidence for admitted geometry, composition, spawn placement, and
camera framing only; it does not evaluate reset stability, contact, motion,
observations, or policy behavior, so `LOAD-1` remains `[-]`.

The active [controller-backed residential smoke](m9-load1b-controller-smoke.md)
transfers the built assembly into the accepted M3 runtime without a second
backend initialization, scene, or build. It also aligns the loader with O5's
16³ terrain SDF and explicit rigid integrator/collision options. The current
exact seed-0 full O1--O6 rerun retains 514 independently validated static
member geometries rather than collapsing them to one scene-scale geometry. It
consumes the corrected M8 property-relative spawn and complete `0.26 rad`
travel state without an M9 overwrite. Terrain-only, O5-neighbourhood and full
514-member resets all pass the unchanged `0.02 m/s` planar and `0.05 rad/s`
angular gates. The bounded controller run then passes with `0.035326 m` drive
displacement, `0.000977 m/s` stopped speed, the requested mast yaw/elevation/
extension targets and no faults. `LOAD-1` remains `[-]` pending independently
accepted upstream sources and the every-source rerun; this development result
does not accept M8 or M9.

The dependent [residential observation binding](m9-obs1-residential-binding.md)
starts `OBS-1` real-source integration. It carries the admitted environment,
stage, sidecar, runtime-mapping and sensor-rig identities into a policy-safe
record, maps measured velocity/joints/contacts, drops exact Genesis pose, and
fails mixed-time available channels. It now also binds a complete four-role
development rig to instantiated M3 links, captures synchronized RGB/depth and
separately stored semantic/normal truth, normalizes transient Genesis semantic
IDs, and records calibrated optical extrinsics. Visual review passes the front,
elevated, and cleaning-head views but finds the rear view terrain-only, routing
the physical mount defect back to M3. `OBS-1` remains `[-]`: rear-camera
remediation, measured observation emission, failure-state evidence, and
every-accepted-scene coverage are still open.

The dependent [residential truth binding](m9-truth1-residential-binding.md)
starts `TRUTH-1` real-source integration. Policy records derive only from the
policy observation, while an independent evaluator path verifies the exact
registered source, environment/scene join, resolved spawn, task reference, and
canonical denominator. `TRUTH-1` remains `[-]`: training-only robot-mounted
sensor transforms/labels, richer accepted outcome artifacts, physical-store
evidence, and every-accepted-scene coverage remain open.

The dependent [residential trace binding](m9-trace1-residential-binding.md)
starts `TRACE-1` real-source integration. Raw records inherit the complete OBS
source/mapping/sensor identity, require aligned command/result references, and
reject unobservable records or an identity change inside an episode. `TRACE-1`
remains `[-]`: representative motion-qualified Genesis episodes, physical
writers/readers, dynamic-event failure traces, and every-accepted-scene replay
remain open.

## M10 Batches: Policy Contracts And Evidence Foundation

The [M10 implementation guide](./m10-implementation-tracker.md) explains these
batches in experiment-oriented language and records the current development
boundary. This table remains authoritative for batch status, dependencies, and
the checklist that connects implementation results to paper claims.

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [-] | `EVID-1` | M | PR #40, `DQA-9` | Schemas that record what produced an output, whether inference ran, whether the output was correct, whether it changed policy behaviour, whether safety accepted it, and whether the job finished. This batch uses the existing paper-claim checklist rather than creating another one. | The [implementation task](./m10-evid1-experiment-records.md), [fixed record](../../../tests/fixtures/m10/evid1-model-boundary-rejection.json), and [contract tests](../../../tests/general/evaluation/test_policy_evidence.py) preserve the true prediction origin and independently record invocation, capability, policy, authorization, and job results. Missing, unsupported, timed-out, failed, and unevaluated states remain visible; oracle evidence cannot satisfy a model-backed responsibility; canonical serialization is repeatable; `just check` passes. Acceptance remains blocked on `DQA-9` and independent review. |
| [-] | `DQA-10` | M | `EVID-1`, `DQA-9` | An executable audit of the exact observations, labels, frames, timestamps, identities, traces, and existing proposal examples that will be used by the four M10 model probes. | The [implementation task](./m10-dqa10-input-audit.md), [current-source report](../../../tests/fixtures/m10/dqa10-current-audit-report.json), and [tests](../../../tests/general/evaluation/test_probe_data_adequacy.py) audit exact sample roles, source revisions/digests/maturity, data views, joins, frames/units/calibration, timing, action/result alignment, and conditions. The current report fails with 14 missing accepted-source mappings routed to `M9-OBS-1`, `M9-TRUTH-1`, `M9-TRACE-1`, and `M9-POP-1`, plus 10 uncovered MLP-10 conditions. Older pane-only fixtures are audited and excluded. Passing evidence remains blocked on DQA-9 source remediation, complete exact samples, and independent acceptance; `just check` passes. |
| [ ] | `MLP-10` | L | `DQA-10` | Four small experiments using real models: image-space perception, learned 3D/reconstruction, slow VLM/omnimodal reasoning, and fast embodied mobility/local-obstacle action plus mounted-cleaning target/supervision evidence. The experiments determine model input, output, history, latency, compute, and data requirements before interfaces are frozen. | Every experiment runs real weights or a hosted model response and records the model/weights/license, inputs, outputs, data, latency, failures, baseline, and concrete interface conclusions. The project then freezes the navigation and alignment/cleaning tasks and conditions that later models must genuinely own. Mounted-cleaning probes cannot emit physical cleaning trajectories. A failed probe is useful investigation evidence, not a capability pass. `just check` passes. |
| [ ] | `KRN-1` | M | `MLP-10` | Immutable identifiers for the exact observation, world estimate, job state, mission instructions, and policy history used to produce each proposal, plus simulation-time expiry and targeted invalidation rules. | Tests reject stale, future-dated, expired, missing, and wrong-frame state. Every derived value points back to the state versions that produced it, and replaying the same accepted input stream recreates the same policy-visible state. `just check` passes. |
| [ ] | `PROP-1` | L | `KRN-1` | One prediction API with a common request/invocation envelope and four bounded outputs: semantic subgoals, spatial goals, trajectories, and short action chunks. Audit and selectively migrate the older pane-selection prediction work. | Requests identify exact source-state revisions, task-specific inputs, prediction-origin configuration, and output limits; all four response forms serialize and validate through the same API; invalid mixtures, unbounded motion, and mounted-cleaning mast trajectories/action chunks are rejected; raw images and credentials stay out of persistent records; and no competing pane-only prediction protocol remains. `just check` passes. |

## M11 Batches: Oracle Closed-Loop Reference Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-11` | M | `PROP-1`, M1-M8 fixture sources | Audit reference-loop scene diversity, identities, task denominators, frames/timing, dynamic/fault events, and runtime/job plumbing. | Multiple environment/failure strata represented; one fixed M8 scene cannot pass; failed evidence routes to its M1-M10/M8 owner and is regenerated; `just check`. |
| [ ] | `BEL-1` | L | `DQA-11`, `KRN-1` | Immutable revisioned world belief with field-level oracle/deterministic/model ownership and oracle/replay adapters. | Equivalent inputs reproduce belief digest; conflicts become ambiguity/rejection rather than last-writer-wins; Genesis imports remain outside policy; `just check`. |
| [ ] | `ID-1` | L | `BEL-1` | Evidence dependency graph, targeted invalidation, and create/match/merge/split/retire/ambiguous identity transitions bound safely to job IDs. | Moved-obstacle and multi-view fixtures preserve unrelated completion; duplicates/identity switches cannot silently alter denominators; replay/property tests; `just check`. |
| [ ] | `LOOP-1` | L | `ID-1`, `PROP-1` | Policy history, update order, interrupt arbitration, progress/outcome feedback, bounded recovery, and append-only replay events. | All interrupt classes obey priority; fixed streams reconstruct identical policy-visible state; no model memory is authoritative; generated tests; `just check`. |
| [ ] | `REF-1` | L | `LOOP-1`, M1-M2, M4-M6 contracts, M7 contracts, accepted `M3-R1` | Deterministic oracle reference policy for normal multi-window work plus dynamic obstruction, occlusion, contact, stability, resource, prediction-origin, and recovery failures. It is an executable specification, upper bound, regression baseline, and trajectory source—not model-backed autonomy. | Fixed normal job completes through measured Genesis chassis/mast motion; dynamic cases invalidate stale evidence and terminate safely without unbounded retries; fake/Genesis-neutral contract tests remain supplementary; artifacts; acceptance cannot close a model-capability row; `just check`. |

## M12 Batches: First Realistic Evaluations

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-12` | M | `REF-1`, `DQA-10` | Audit paired oracle/candidate observations, revision alignment, missingness, comparison strata, and absence of oracle leakage in candidate inputs. | Pairing/plumbing defects fail before comparison; affected M10-M11/origin data is repaired and regenerated; no oracle fill-in; `just check`. |
| [ ] | `COMPARE-1` | M | `EVID-1`, `DQA-12` | Paired prediction-origin impact evaluation for belief fields, identities, slow context, and fast proposals with capability, downstream-decision, authorization, and job-effect deltas. Candidate output is comparison-only and cannot control execution in this batch. | Candidate output cannot affect action; harmless representation differences remain distinct from changed decisions; each pair shares observation/state revisions and contains no oracle leakage; byte-stable comparison fixtures; `just check`. |
| [ ] | `OWN-1` | M | `COMPARE-1`, `BEL-1` | Versioned configuration that assigns actual prediction-origin ownership by field and policy responsibility, with evidence expiry, frozen operating-slice limits, and explicit origin-loss outcomes. | One responsibility switches independently; stale/missing qualification blocks ownership; active model failure never silently falls back to oracle; records prove which model materially owned each evaluated output; `just check`. |

## M13 Batches: Model-Backed 2D Perception

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DATA-1` | L | `OWN-1`, `DQA-9`, relevant M8 rendering truth | Deterministic train/development/held-out scene/frame manifests, calibration, boxes/masks/keypoints, visibility/occlusion, degraded-view truth, and export schema. | Split-leakage tests; missing versus occluded truth; reproducible export; stratified visual sample review; `just check`. |
| [ ] | `DQA-13` | L | `DATA-1` | Audit frame provenance, calibration, labels, visibility/negative truth, diversity/balance, scene/seed leakage, degraded conditions, and downstream-decision coverage. | Failures route to M8 rendering/generation/assets or `DATA-1`; source is fixed and all exports invalidated/regenerated; model work cannot filter bad examples; `just check`. |
| [ ] | `P2D-1` | L | `DQA-13` | Measured window, pane, frame, open/obstructed-state, and decorative-obstacle 2D prediction origin with confidence/no-result semantics. | Predeclared held-out thresholds; partial/reflective/occluded/look-alike/water-spray slices; false/duplicate target effects; post-model error analysis can reopen `DQA-13`; model artifacts; `just check`. |
| [ ] | `P2D-2` | L | `DQA-13` | Measured terrain/surface, person/car/animal, door, step/drop, hose/cable, debris, and protected-object evidence for the declared slice, delivered as one multi-task prediction origin or explicitly linked origin sub-batches according to `MLP-10` evidence. | Every selected origin has its own model work package and slice metrics; false-safe and protected-object false-negative results are separated from aggregate accuracy; downstream route/stabilizer effects; error clusters can reopen `DQA-13`; no direct 3D/safety authority; `just check`. |

## M14 Batches: 3D Grounding And Persistent Identity

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-14` | L | `P2D-1`, `BEL-1`, M8 geometry truth | Audit multi-view calibration/transforms/timestamps, spatial truth, identity continuity, occlusion/reappearance, association labels, and viewpoint diversity. | Failures route to M8, M10-M11, M13, or spatial export owners; derived grounding/identity artifacts are regenerated; `just check`. |
| [ ] | `GND-1` | L | `DQA-14` | At least one genuine model-backed 3D path that materially produces site/robot-frame points, poses, extents, surfaces, or conservative occupied regions with uncertainty and provenance, compared with deterministic calibration/projection as a separate baseline. | Model/weight/license and data/checkpoint record; held-out spatial/uncertainty metrics; frame/calibration mismatch failure; no false precision; downstream authorization tests; an oracle or geometric-only path cannot close the batch; error analysis can reopen `DQA-14`; `just check`. |
| [ ] | `ASSOC-1` | L | `GND-1`, `ID-1` | Model-backed multi-view/temporal association for windows, panes, obstacles, and persistent task objects. | Missed/duplicate/identity-switch/merge/split/reappearance metrics; job-effect trace; occlusion/multi-camera fixtures; `just check`. |

## M15 Batches: Reconstruction, Localization, And Dynamic World Model

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-15` | L | `GND-1`, `ASSOC-1`, M8 dynamic/spatial truth | Audit camera trajectories, temporal continuity, localization/relocalization loops, spatial/dynamic truth, changed-object events, and policy-query coverage. | Failures route to M8, M11, or M13-M14 sources and invalidate map benchmarks/results; repeated static views cannot pass as dynamic diversity; `just check`. |
| [ ] | `MAP-1` | L | `DQA-15`, `COMPARE-1` | Equivalent benchmark of credible occupancy/SDF/point-cloud/mesh/radiance/hybrid candidates, including at least one learned candidate and one geometric/classical baseline, plus a representation decision record. | Policy-query accuracy, uncertainty, update/query cost, memory, runtime, unsupported cases, material learned responsibility, and migration cost; visual quality cannot decide alone; `just check`. |
| [ ] | `MAP-2` | L | `MAP-1`, `ASSOC-1` | Implement the selected model-backed or hybrid path for initialization, incremental reconstruction, localization/relocalization, drift/map consistency, and uncertainty-bearing policy queries; record exactly which geometry/localization outputs the model materially owns. | Model work-package evidence plus held-out localization/geometry/query/runtime thresholds; inconsistent/unlocalized state blocks motion; oracle geometry and replay remain baseline-only; toleranced deterministic replay; unsupported mandatory model ownership blocks or explicitly re-scopes the milestone before qualification; `just check`. |
| [ ] | `DYN-1` | L | `MAP-2`, `ID-1`, M8 `O9` | Online model-evidence-driven detection/tracking/reconstruction updates for supported doors/gates, vehicles/bins, people, vegetation, clutter, visibility, and occupied-site changes with an explicit learned-versus-deterministic fusion ownership map and targeted invalidation. | Policy-visible change detection never reads scripted change events or evaluator truth; update latency and false-negative results; stale routes/base/visibility become unusable; unrelated job evidence persists; dynamic policy suite; `just check`. |

## M16 Batches: Terrain And Support Estimation

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-16` | L | `P2D-2`, `GND-1`, `MAP-2`, M8 terrain truth | Audit terrain families, material/geometry truth, route/support footprints, mixed transitions, unequal support, uncertainty cases, and class/decision balance. | Missing terrain/support strata route to M8 or M13-M15 owners; affected model/policy evidence is invalidated and regenerated; `just check`. |
| [ ] | `TERR-1` | L | `DQA-16` | Fused terrain class, geometry, slope/cross-slope, roughness, traction/soft-risk, traversability, and separate stabilizer-support evidence. | Hard/soft/uneven/sloped/mixed/step/unequal-support held-out slices; uncertainty/freshness results; error clusters can reopen `DQA-16`; `just check`. |
| [ ] | `TERR-2` | M | `TERR-1`, `MAP-2`, existing M4/M7 | Deterministic integration with route, base-placement, boundary, stabilizer, and stability gates plus terrain-stratified policy report. | False-safe route/support outcomes reported separately; uncertain model cannot override rejection; fixed policy scenarios; `just check`. |

## M17 Batches: Task And Disturbance Estimators

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-17` | L | `OWN-1`, M4-M6, relevant M8/M9 truth and observations | Separately audit completion sequences, including clean controls, multiple abnormal-soiling severities, localized adhered contamination, visibility variation and pane-local truth; wind/load/contact time series; and hose/water transitions for temporal alignment, failures, denominators, diversity, and policy effects. | Each sub-dataset passes independently; soiling appearance must be policy-visible while severity/box/treatment labels remain separated truth; failures route to M4-M9 or collection/export owner and invalidate dependent estimators; one adequate sub-dataset cannot mask another; `just check`. |
| [ ] | `COMP-1` | L | `P2D-1`, `GND-1`, `DQA-17` | Geometric reference plus visual/reconstructed/hybrid completion prediction origin returning coverage, gaps, abnormal-soiling evidence, complete/review or one axis-aligned pane-local-box additional-cleaning proposal covering at most 25% of cleanable area with `repeat_count` one or two, optional `extra_scrub_required` intent for localized adhered contamination such as bird droppings, confidence, and provenance. | Completion error, false/missed additional-cleaning or extra-scrub requests, box/area/repeat error, occlusion/decorative/contact/soiling slices, two-pass/resource-budget and downstream job effects; error analysis can reopen `DQA-17`; no direct job mutation, motion authority, scrub-parameter authority, or real-cleaning claim; `just check`. |
| [ ] | `WIND-1` | L | `DQA-17`, existing M4 | Measured sensor-fusion/learned wind-load-contact estimate or explicit evidence-backed unsupported result with required future sensor. | Mean/gust/ramp/step/reversal/under-read/delay/stale/contact-loss slices; false-safe and latency metrics; error analysis can reopen `DQA-17`; unsupported mandatory capability blocks the milestone or requires prior explicit plan/paper re-scope; `just check`. |
| [ ] | `HOSE-1` | L | `DQA-17`, M8 `O6`/`O8` plus task-oracle truth | Explicitly separate configured/observed hose and water state from model- or estimator-owned anchor/connectivity, length/slack/reach, route interaction, drag/tension/snag, source/level/flow, and policy effects for the frozen slice. | Model work-package and ownership evidence for every inferred field; policy inputs never read evaluator-only truth; connected versus tank-reserve reachability; snag/drag consequence; reproducible exhaustion denominator/recovery; error analysis can reopen `DQA-17`; `just check`. |

## M18 Batches: Slow VLM/Omnimodal Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `SLOW-1` | M | `LOOP-1`, `OWN-1` | Structured slow-context/mission-constraint contract and deterministic instruction, prioritization, exception, and recovery baseline. | Assumption invalidation; deterministic precedence/expiry; ambiguous/unsafe instruction clarification; replay fixtures; the baseline cannot close `SLOW-2`; `just check`. |
| [ ] | `DQA-18` | L | `SLOW-1`, relevant M8/M11 episodes | Audit instruction/scene/job episodes, ambiguity/counterexamples, priority conflicts, recoveries, context revisions, outcome labels, diversity, and split leakage. | Failures route to M8, M11, or slow-context collection owner; hard instructions cannot be filtered; artifacts regenerate before VLM qualification; `just check`. |
| [ ] | `SLOW-2` | L | `DQA-18`, `COMPARE-1`, `OWN-1` | Versioned VLM/omnimodal prediction origin using selected visual/belief/robot/job/history/instruction context with paired prediction-origin impact and active-ownership evidence. | The model materially owns instruction interpretation, prioritization, exception, or recovery decisions; held-out instruction/planning/ambiguity/scene-change/latency/failure thresholds; error analysis can reopen `DQA-18`; no free-form motion authority or required chain of thought; artifacts; `just check`. |

## M19 Batches: Fast Embodied Action And Cleaning Supervision

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `FAST-1` | L | `PROP-1`, `REF-1`, `COMPARE-1` | Equivalent real-model-informed action-representation/timing benchmark for navigation/local-obstacle response and target/evidence representation benchmark for mounted-cleaning supervision, plus a decision record. | Same tasks/safety authority; fidelity, latency, observability, compatibility, cost, unsupported cases, horizon/cadence/termination decision; mounted-cleaning mast trajectories/action chunks are excluded under [cleaning ADR 01](../../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion); `just check`. |
| [ ] | `TRAJ-1` | L | `FAST-1`, M8/M11/M13-M17 sources | Generate and version model-ready navigation/local-obstacle actions plus alignment-target, deterministic cleaning/contact execution, interruption, recovery, abnormal-soiling box/repeat requests, completion, negative, and unsafe sequences with observation/action history, splits, labels, and provenance. | Reproducible manifests; action/evidence/frame/time validation; deterministic cleaning actions and scrub parameters are supervision context/labels rather than model action targets; box area, single-active-request, and cumulative two-pass semantics represented; no held-out leakage; actual sequence diversity rather than repeated one-scene rollout; training-ready sample inspection; `just check`. |
| [ ] | `DQA-19` | L | `TRAJ-1` | Audit embodied sequences for observation/action alignment, history, action semantics/rates/limits, demonstrations, negative/unsafe actions, contact/recovery transitions, diversity, and held-out leakage. | Failures route to the earliest scenario, belief, estimator, or trajectory collector; checkpoints/evaluations invalidate after regeneration; no deterministic hard-code substitutes for missing trajectories in the selected model-owned mobility responsibility; `just check`. |
| [ ] | `FAST-2` | L | `DQA-19`, `MAP-2`, `TERR-2` | Selected VLA/learned/hybrid navigation and local-obstacle-response policy with complete model work-package record, history, slow context, authorization, and fallback. | Model materially owns the evaluated action rather than endorsing a deterministic action; held-out route/narrow-access/obstacle/boundary/terrain/dynamic/latency results; unsafe reject versus false-safe accept; model errors can reopen `DQA-19`; watchdog failure path; `just check`. |
| [ ] | `FAST-3` | L | `DQA-19`, `GND-1`, `COMP-1` | Model-backed/hybrid pane-pose and alignment-target refinement plus obstruction, accident, visibility, contact, completion, stop, reobserve, skip, review, and one at-most-25% pane-local-box additional-cleaning request with `repeat_count` one or two and optional `extra_scrub_required` intent, for the deterministic mounted-cleaning executor, with complete model work-package records. | The model materially owns evaluated target or supervision evidence and can change the deterministic start/stop/reobserve/skip/review/additional-cleaning outcome, requested box, repeat count, and bounded treatment intent; it never emits mounted-cleaning mast trajectories/action chunks or scrub parameters; held-out target/anomaly/soiling-class/box/area/repeat/coverage/contact/frame/visibility/force/latency, two-pass/resource-budget, and downstream executor results; model errors can reopen `DQA-19`; bounded termination; all deterministic invariants preserved; `just check`. |

## M20 Batches: Integrated Model-Backed Policy

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `DQA-20` | L | M13-M19 required capabilities, `M8-FINAL` | Audit integrated business scenes for mutually compatible revisions, complete active prediction-origin inputs, cross-capability combinations, failures, denominators, and operating-slice coverage. | Missing/incompatible data routes to earliest M8-M19 owner; no oracle fill or silent downgrade; dependent integrated artifacts regenerate; `just check`. |
| [ ] | `INT-1` | L | `DQA-20` | Model-derived-belief/deterministic-reference-policy variant with explicit ownership and oracle shadow only. | No undeclared oracle decision input; prediction-origin failure is autonomous-incomplete; capability/downstream errors reconcile with jobs; fixed business subset; integration failures can reopen `DQA-20`; `just check`. |
| [ ] | `INT-2` | L | `INT-1`, `SLOW-2`, `FAST-2`, `FAST-3` | Independently switchable deterministic, slow-only, fast-only, and combined variants with dynamic/failure/instruction cases on the minimum operating slice frozen by `MLP-10`. | Exact ownership per variant; comparable ablations; combined variant completes the preregistered subset without routine decisions; the subset cannot shrink after observing failures; safety/failure/intervention metrics separated; `just check`. |

## M21 Batches: Integrated Reliability Evaluation And Improvement

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `EVAL-1` | M | `INT-2`, `M8-FINAL`, `EVID-1` | Autonomous-attempt/success contract; paper metric formulas; completion/challenge eligibility; mandatory strata and quotas; disjoint train/dev/validation/future-qualification reservations; variants, intervals, taxonomy, missing-result treatment, and the single executable evaluation/qualification entry point later bound to a frozen candidate and suite by `PQUAL-1`. | Manual help, oracle input, safe rejection, timeout, crash, prediction-origin loss, false completion, resource overrun, and terminal-state semantics are tested; every paper metric has a machine-readable field/denominator; missing/failed/unsupported evidence returns non-zero; future qualification remains sealed; `just check`. |
| [ ] | `DQA-21` | L | `EVAL-1` | Audit exact development/validation data for task eligibility, strata, abnormal-soiling severity/treatment coverage where selected, clean controls, duplicates/leakage, labels/truth, denominators, revisions, failure observability, and statistical adequacy. | At least 100 unique validation jobs and 20 eligible attempts per mandatory stratum; soiling slices are fixed before execution and cannot be filtered after failures; defects route to earliest owner and invalidate dependents; no oracle fill or future-qualification access; `just check`. |
| [ ] | `EVAL-2` | L | `DQA-21` | Execute frozen oracle/reference, belief-only, slow-only, fast-only, and combined variants on development/validation suites; produce per-attempt records, aggregates, intervals, abnormal-soiling/reclean slices, latency/resources, and evidence-backed failure ledger. | Exactly one attempt per manifest/candidate; false/missed reclean, box/area/repeat/treatment-intent and budget-exhaustion effects reconcile to active ownership and task truth; oracle/model results remain separate; discovered data defects reopen `DQA-21`; rerunnable aggregation and `just ci`. |
| [ ] | `REL-GATE` | G | `EVAL-2` | Iterative convergence gate: every repeatable failure cluster creates a named `<owner>-R<n>` delivery batch at the earliest source, followed by data/checkpoint/evidence regeneration and full regression until the combined candidate is qualification-ready. This row is not implemented by one PR. | At least 90% observed success overall and in every mandatory stratum on current development and validation reports; zero executed critical safety failures across completion/challenge runs; no unresolved repeated/critical cluster, oracle rescue, human rescue, seed filtering, or qualification leakage; every generated remediation batch is accepted; `just ci`. |

## M22 Batches: 90% Autonomous Completion Qualification And Paper Evidence

| Status | ID | Complexity | Depends on | Deliver | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| [ ] | `PQUAL-1` | M | `REL-GATE`, `M8-FINAL`, `EVAL-1` | Bind the executable qualification entry point to a preregistered immutable candidate/protocol and a fresh sealed suite with at least 100 unique completion-eligible jobs, 20 eligible attempts per mandatory stratum, and a separate challenge suite. | Software/policy/prediction-origin/model/prompt/threshold/simulator/generator/asset/task/aggregation revisions frozen before outcomes; no prior-suite overlap; one-attempt rule encoded; no placeholder or unimplemented capability can enter the candidate; `just check`. |
| [ ] | `DQA-22` | L | `PQUAL-1` | Pre-result audit of suite provenance, eligibility, quotas, truth/denominators, revision compatibility, leakage, statistical adequacy, complete attempt observability and any preregistered abnormal-soiling severity/treatment slices. | Audit runs without exposing policy outcomes; any defect invalidates freeze and routes to earliest M8-M21 owner; no soiling-case or other manifest removal/relabeling; `just check`. |
| [ ] | `PQUAL-2` | L | `DQA-22` | Execute the sealed candidate once per completion/challenge manifest and publish immutable per-attempt records, raw rates, 95% intervals, strata, paper metrics, ablations, failures, latency/resources, and reproducibility bundle. | Combined policy achieves >=90% overall and per mandatory stratum; zero critical safety failures; all timeouts/crashes/missing/prediction-origin/intervention/safe-incomplete outcomes retained; failure routes back to M21 with this suite converted to regression and a fresh future suite required; qualification command and `just ci`. |
| [ ] | `PAPER-1` | M | `PQUAL-2` | Claim-by-claim manuscript audit and update mapping every statement to qualification result, baseline/ablation, limitation, proposed design, or future work. | Every capability row closes explicitly; observed rate and confidence interval worded accurately; all paper metrics reported; no unsupported physical/cleaning/sim-to-real claim; paper builds and repository checks pass. |

## Paper-Capability Closure Matrix

| Paper component | Contract/reference | Model implementation | Final closure |
| --- | --- | --- | --- |
| Vision/audio-capable large-model reasoning | `SLOW-1` | `SLOW-2` | `INT-2`, `PQUAL-2`, `PAPER-1` |
| Embodied language/VLA policy | `PROP-1`, `FAST-1` | `FAST-2`, `FAST-3` | `INT-2`, `PQUAL-2`, `PAPER-1` |
| Fast and slow planning | `LOOP-1`, `SLOW-1`, `FAST-1` | `SLOW-2`, `FAST-2`, `FAST-3` | `INT-2`, `PQUAL-2` |
| 2D detection helpers | `DATA-1` | `P2D-1`, `P2D-2` | `INT-1`, `PQUAL-2` |
| 3D detection and grounding | `BEL-1`, deterministic projection baseline | `GND-1` | `INT-1`, `PQUAL-2` |
| Progressive reconstruction and SLAM | `MAP-1` | `MAP-2` | `INT-1`, `PQUAL-2` |
| Persistent window counting/no duplicates | `ID-1` | `ASSOC-1` | `INT-1`, `PQUAL-2` |
| Dynamic environment update | `REF-1`, M8 `O9` | `DYN-1` | `INT-2`, `PQUAL-2` |
| Terrain tracking and decisions | M8 truth, deterministic terrain queries | `P2D-2`, `GND-1`, `TERR-1` | `TERR-2`, `INT-1`, `PQUAL-2` |
| Deterministic job tracking | Existing M6, `ID-1`, `REF-1` | Models stay proposal-only | `INT-1`, `PQUAL-2` |
| Deterministic mounted-cleaning execution | Existing M5, `REF-1`, [cleaning ADR 01](../../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion) | `FAST-3` target/supervision evidence only | `INT-2`, `PQUAL-2` |
| Cleaning completion | Existing geometric reference | `COMP-1` | `INT-2`, `PQUAL-2` |
| Interpretable stability | Existing M4, `PROP-1` | `WIND-1` estimates inputs only | `INT-2`, `PQUAL-2` |
| Wind estimation | M4/scenario truth | `WIND-1` | `INT-2`, `PQUAL-2` |
| Hose and detached water | M8 `O6`/`O8` plus evaluator truth, `REF-1` | `HOSE-1` | `INT-2`, `PQUAL-2` |
| Optional natural-language instructions | `SLOW-1` | `SLOW-2` | `INT-2`, `PQUAL-2` |
| Paper metrics and claims | `EVID-1` and this closure matrix | All capability batches | `EVAL-1`, `PQUAL-1`, `PQUAL-2`, `PAPER-1` |

No row may be removed because the oracle reference policy succeeds. The minimum
model-backed responsibility map and operating slice are frozen by `MLP-10`
before downstream qualification. Moving a capability to P1 requires an explicit
earlier paper/implementation-plan revision; it cannot be decided after final
results to turn a failed model-backed claim into success.

## Immediate Execution Horizon

The initial execution horizon is:

1. Accept `M3-R1/R1` through `R6` in order: complete articulated robot, direct
   wheel motion, direct stabilizer/mast motion, bounded compliant-brush contact,
   runtime binding, and M5/M7 Genesis reruns. Contract-only work below may
   proceed in parallel, but no motion/contact-dependent acceptance may bypass
   these mechanism-first gates.
2. Merge architecture PR #40.
3. Implement M9 `ENVF-1` artifact admission, then `LOAD-1` only when `M3-R1`, M8
   P2 and qualified spawn sources exist; implement `OBS-1` and `TRUTH-1` against
   that materialized boundary.
4. Implement `TRACE-1` and `POP-1`, then accept them against `M8-FINAL` sources.
5. Run `DQA-9` and repair every common source failure in M8 or M9.
6. Implement M10 `EVID-1` and `DQA-10` against the accepted M9 handoff. Do not
   create a second paper checklist or placeholder qualification runner.
7. Implement `MLP-10` real-model probes and freeze minimum model ownership.
8. Implement `KRN-1` only after probe findings are recorded.
9. Implement `PROP-1`, including the audit of the unmerged M10 prediction work.

After those contracts merge, `BEL-1` and origin-specific work can proceed
without creating incompatible state or proposal boundaries.
