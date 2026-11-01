# Open questions: decisions for the owner

Every entry needs a decision or the owner's attention: two documents that
cannot both be true, a requirement with no acceptance, a check that cannot
fail, or a measurement that cannot be reproduced. The options and my
recommendation are in the entry; the recommendation is a default, not a
decision.

Status (2026-11-01): 61 of the 90 entries are open. Nine are closed — `GA-2`
was already fixed when the audit was written, and eight were closed by work
that landed after the audit base (`GA-1`, `GA-3`, `GA-12`, `SIM-1`, `SIM-9`,
`SIM-11`, `EVAL-1`, `HDL-14`). Eight more record progress without closing
(`HDL-12`, `REF-4`, `REF-6`, `X-2`, `SCN-6`, `SCN-10`, `SCX-8`, `SIM-13`). Two
are tracked in GitHub issues rather than awaiting a decision here (`ROOT-2` in
#299 and `HDL-5` in #297/#300, with implementation sequenced in #298). One is
decided and needs implementation work, not another answer (`ROOT-1`, `RT-3`).
Eight are
deferred by owner direction until a policy solves one EASY case (`ROOT-6`,
`X-3`, `EVAL-2`, `EVAL-4`, `EVAL-6`, `EVAL-11`, `EVAL-15`, `POL-8`). A
closed entry keeps its
original Claim, Problem, and Fix as the audit record and states what actually
landed under `Resolution`; a partial entry keeps its options and adds a
`Progress` note naming what remains. No fix proposed in this batch has been
applied to a canonical document; every resolution below is independent work.

The audit base is `b3bb8d85` (2026-10-31 17:59). The resolutions landed between
that commit and `6ca74ee9`, not all of them on 2026-11-01; each states its own
commit and date.

## Index

| Id | Status | Area | Where | Finding |
| --- | --- | --- | --- |
| ROOT-1 | decided | [Root and product](document/areas/root.md) | docs/glossary.md:315-317; docs/prd.md:307-311 (also 327-330) | The product measure has two job-completion definitions and undefined pane classes |
| ROOT-2 | tracked | [Root and product](document/areas/root.md) | docs/prd.md:13, 22-25, 109-131; examples at 139, 147, 171, 231, 254 | The MVP's must-do list and the priority column disagree, and no tier accepts the MVP |
| ROOT-6 | deferred | [Root and product](document/areas/root.md) | docs/development-plan.md:99, 130-133, 103-104 | The plan freezes an EASY suite, reruns it per tier, and violates the one-run rule |
| ROOT-10 | open | [Root and product](document/areas/root.md) | docs/prd.md:167-168, 216-217, 223-224 | Six P0/P1 requirements are referenced by no document, test, or ledger |
| ROOT-11 | open | [Root and product](document/areas/root.md) | docs/development-plan.md:104-105 | A P1 capability is sequenced after the P2 gate |
| GA-1 | closed | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/verification.md:47 | The `pyrefly` gate is described as running and is absent from the build, unpinned, and failing |
| GA-2 | closed | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/ci-cd.md:50 | The directory fan-out check is a script in the `quality` job |
| GA-3 | closed | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/infrastructure/compute.md:24 | The mandated local gate runs the complete general tier, which `compute.md` forbids |
| GA-4 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/testing.md:18 | `testing.md` names a "policy qualification" tier that is neither a directory nor a CI job |
| GA-5 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/infrastructure/ADR.md:27 | The infrastructure ADR still decides Salad self-hosted runners while the docs and CI run on GitHub-hosted machines |
| GA-8 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/todo/README.md:18 | `todo/README.md` points at decisions that `todo/ADR.md` does not contain |
| GA-9 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/infrastructure/assets.md:44 | `assets.md` claims three R2 locks; two are tracked and the vegetation prepare step writes no lock |
| GA-12 | closed | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/development-context.md:32 | Eight move-map test rows are blocked on an owner decision the map does not declare, and `development-context.md` says nothing is blocked |
| GA-13 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/data-models.md:74 | Eighteen index rows link to owner documents that never name the data model |
| GA-15 | open | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/file-trees.md:55 | `file-trees.md` puts `shared/` in the closed epic table and then says it is not an epic |
| GLOS-1 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:164, docs/glossary.md:220, docs/glossary.md:864 | Window, opening, and glazing are three names for one assembly |
| GLOS-2 | open | [Glossary and vocabulary](document/areas/glossary.md) | scripts/development/checks/docs/check_dont_say.py:172, scripts/development/checks/docs/check_dont_say... | The ban list matches one surface form, so banned plurals and verbs pass |
| GLOS-3 | open | [Glossary and vocabulary](document/areas/glossary.md) | scripts/development/checks/docs/check_glossary.py:99 | The `In code:` check is a substring search over all of `src/` |
| GLOS-4 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:1591 | The job record is said to carry "whether it counts", which the owning data model forbids |
| GLOS-8 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:47, docs/glossary.md:429 | The Enums section claims a home it does not have |
| GLOS-9 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:1859, docs/glossary.md:1840, docs/glossary.md:1874 | The Don't-say escapes name words the glossary never defines, one of them explicitly "not a term yet" |
| GLOS-11 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:1551 | Coined names used across the docs and inside glossary definitions have no entry |
| GLOS-12 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:813, docs/glossary.md:819 | "Elevation" carries three senses, and only two of them are named |
| GLOS-13 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:464 | One enum is both "Window status" and the pane status |
| GLOS-14 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:1468 | "Episode trace" is called hash-chained, which its data model cannot express |
| GLOS-15 | open | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:591 | "Scene manifest" points at a file reference, not the typed request it defines |
| SIM-1 | closed | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/io-contracts.md:46-49 | The ground-authority invariant names a declaration no data model has |
| SIM-9 | closed | [Simulation core](document/epics/simulation.md) | docs/simulation/ADR.md:102-113 | ADR 06 is neither implemented nor tracked, and ADR 07 has since made its premise false |
| SIM-11 | closed | [Simulation core](document/epics/simulation.md) | docs/simulation/backend-mujoco.md:133-134 (and docs/simulation/todo.md:10) | Genesis removal deletes the canonical URDF the MuJoCo backend loads |
| SIM-12 | open | [Simulation core](document/epics/simulation.md) | docs/simulation/simulation-loop/README.md:73-78 | The epic's published entry point has no name |
| SIM-13 | partial | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/testing/02-loading.md:8-11 (also :114, :139, :173) | The planned loading test path mirrors nothing, and the tier it names is unsettled |
| SIM-14 | open | [Simulation core](document/epics/simulation.md) | docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md:198 (also | The benchmark record carries later measurements and cannot be rerun for three of its tables |
| SCN-3 | open | [Scene](document/epics/scene.md) | docs/simulation/scene/features/terrain/requirements.md:16 (also docs/prd.md:285, docs/r... | ENV-013's default frontage is specified as one mechanism and built as another, and no ledger records it |
| SCN-6 | partial | [Scene](document/epics/scene.md) | docs/simulation/scene/features/house-structure/file-trees.md:9 and docs/simulation/scen... | Five modules are named as owned by two to five features at once |
| SCN-7 | open | [Scene](document/epics/scene.md) | docs/simulation/scene/features/terrain/data-models.md:62-65 | Two classes named `ElevationBand`; the documented invariant holds for only one |
| SCN-10 | partial | [Scene](document/epics/scene.md) | docs/simulation/scene/features/terrain/testing.md:11-35 | The terrain E2E cannot be run as written |
| SCN-11 | open | [Scene](document/epics/scene.md) | docs/simulation/scene/features/street-base/testing.md:21-23 | The street-base E2E claims more than the named test asserts |
| SCN-12 | open | [Scene](document/epics/scene.md) | docs/simulation/scene/features/street-base/data-models.md:30 | `StreetContextVariant` has no declared producer and sits under `## Models` |
| SCN-14 | open | [Scene](document/epics/scene.md) | docs/simulation/scene/README.md:61 | An 8.4 GiB memory measurement with no experiment record |
| SCX-2 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/front-garden/requirements.md:18` | Front-garden edge-height requirement contradicts the palette and its own test |
| SCX-3 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/vegetation/requirements.md:22` | Vegetation requires 1.8 m of passage width that the scene intentionally does not have |
| SCX-4 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/front-garden/requirements.md:18` (example) | Acceptance covers 21 scenarios for 67 requirements; named requirements have none |
| SCX-6 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/backyard/testing.md:37` and | Most `testing.md` sections are manual render reviews, not the CI tests the file is defined to hold |
| SCX-7 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/backyard/data-models.md:59` and `:61` | Backyard data-models names four semantic ids the generator never emits |
| SCX-8 | partial | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/imported-assets/testing.md:21-25` | Imported-assets E2E setup runs a script the infrastructure docs delete |
| SCX-15 | open | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/imported-assets/requirements.md:47` | Imported-assets requires an author field that no model or catalogue entry holds |
| POL-1 | open | [Policy epic](document/epics/policy.md) | docs/policy/experiments/2026-10-30-model-input-audit.md:85 (also :58, :91; docs/policy/... | The input-audit record presents an empty catalogue as a supply measurement |
| POL-2 | open | [Policy epic](document/epics/policy.md) | docs/policy/data.md:132 (also :150; scripts/qualification/audit_probe_data.py:26-36) | The audit rule says it builds samples, but the checked-in audit trusts a declaration |
| POL-8 | deferred | [Policy epic](document/epics/policy.md) | docs/policy/README.md:60 | Policy README's tier table omits the P0 partial-credit and P2 per-quota bars |
| POL-9 | open | [Policy epic](document/epics/policy.md) | docs/policy/features/window-order/README.md:6 (also requirements.md:5 and architecture.... | Window order calls its `JobSummary` a "job record", which is a different model owned by evaluation |
| POL-11 | open | [Policy epic](document/epics/policy.md) | docs/policy/features/cleaning/requirements.md:15 | Cleaning requirements claim pane-edge finding and list P2 behaviours with no acceptance |
| POL-12 | open | [Policy epic](document/epics/policy.md) | docs/policy/features/navigation/requirements.md:17-18 | Navigation lists obstacle avoidance and manual transit but has no acceptance for either |
| POL-13 | open | [Policy epic](document/epics/policy.md) | docs/policy/ADR.md:128 | ADR resolved question is marked "not owner-verified" but sits in Resolved questions |
| POL-14 | open | [Policy epic](document/epics/policy.md) | docs/policy/perception.md:235 | Perception calls the driving row "oracle-backed route and pose"; the route is a deterministic straight segment |
| RT-3 | decided | [Runtime epic](document/epics/runtime.md) | docs/runtime/architecture.md:129 | The permitted transitions are claimed but never published, and resume cannot name `CLEANING` or `ASSISTED` |
| RT-4 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/command-authorization/requirements.md:23 | A refused local actuator command still halts motion, contradicting requirement 10 |
| RT-5 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/command-authorization/data-models.md:73 | The nine workflow states have no definition anywhere |
| RT-9 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/architecture.md:136-137 | Two documents state different safety-input freshness rules |
| RT-10 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/control-loop/ADR.md:35 | The keepalive rule has no home, and its ADR open question cites a document that never mentions it |
| RT-11 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/safety-review.md:28 | Cleaning-fault documentation misstates both `detail` and the state it leaves |
| RT-12 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/command-authorization/testing.md:58 | The emergency-stop test named as "every actuator path" covers three of four command types |
| RT-14 | open | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/control-loop/ADR.md:15 | The loop-cost measurement has no dated record, and the decision copies numbers that disagree with it |
| EVAL-1 | closed | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/storage.md:20` | The checked-in per-scene result is gone and its test fails |
| EVAL-2 | deferred | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/requirements.md:24` | The reproducibility requirement names a rebuild CLI no code path or ledger row supports |
| EVAL-4 | deferred | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/data-models.md:60-71` | The report cannot publish the P0 partial-credit measure or ENV-007 inputs |
| EVAL-5 | open | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/architecture.md:37-39` (also `storage.md:7-8`, | Four documents name three different writers of the job record and trace |
| EVAL-6 | deferred | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/job-records/data-models.md:16` and `:20` | The job record's counting fields are contradictory and `attempt_id` is untracked |
| EVAL-11 | deferred | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/testing.md:23` | The sealed-split test proves a default flag, not a computed separator |
| EVAL-14 | open | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/ADR.md:27-28` | An ADR open question is already answered by the store separation and its tests |
| EVAL-15 | deferred | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/requirements.md:5-8` | The feature's "Outcome" makes the result binary at P2 and the quota rule cites the wrong requirement |
| HDL-1 | open | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/ADR.md:102`, `src/robot_cleaner/contracts/control/... | The elevation field still means two different angles |
| HDL-2 | open | [Hardware](document/areas/hardware.md) | `docs/hardware/research/mast-reach-limits/README.md:90`, `docs/hardware/research/mast-r... | The reach study is computed with the tank in the wrong place |
| HDL-3 | open | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/data-models.md:17`, `docs/simulation/hardware-defi... | "Pivot height" is three different heights |
| HDL-4 | open | [Hardware](document/areas/hardware.md) | `config/stability/p0-feasibility-v1.json:14`, `docs/hardware/research/mast-reach-limits... | The support polygon has three incompatible versions |
| HDL-5 | tracked | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/data-models.md:85`, `docs/simulation/hardware-defi... | The brush contact and manual entry poses are outside the declared band |
| HDL-6 | open | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/ADR.md:51`, `docs/simulation/hardware-definition/a... | ADR 03 still describes the 26-segment beam, not the five-station model |
| HDL-12 | partial | [Hardware](document/areas/hardware.md) | `docs/hardware/ADR.md:159`, `docs/simulation/hardware-definition/file-trees.md:22`, `do... | The acceptance entry points have three different homes |
| HDL-13 | open | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/requirements.md:29`, `docs/simulation/hardware-def... | Two requirement rows have no acceptance, and the stopping bounds are untested |
| HDL-14 | closed | [Hardware](document/areas/hardware.md) | `docs/development-context.md:22`, `docs/hardware/ADR.md:164` | development-context still describes the old placeholder robot |
| REF-1 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:40 | The reference checklists are unowned acceptance criteria |
| REF-2 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:530 | Zero/minimal setback is claimed but cannot be generated |
| REF-3 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/window-configuration-requirements.md:212 | The window-family list contradicts the glazing scope |
| REF-4 | partial | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/terrain-and-stability-requirements.md:17 | Genesis is described as the official simulator backend |
| REF-6 | partial | [Reference, paper, and shared](document/areas/reference.md) | docs/shared/README.md:3 | `shared/` has no code, and the code it describes has behaviour |
| REF-7 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/paper/README.md:3 | The paper is presented as preserved but has been edited and contradicts current decisions |
| REF-13 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:500 | Reference checklists record delivery progress and reuse `[x]` for two meanings |
| REF-14 | open | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/backyard-requirements.md:41 | The reference vocabulary uses "stabilizer" for the glossary's "outrigger" |
| X-2 | partial | [Cross-cutting](document/areas/cross-cutting.md) | docs/hardware/ADR.md:46-72; docs/hardware/research/mast-reach-limits/README.md:74-87; d... | The same open question is asked in two or three homes |
| X-3 | deferred | [Cross-cutting](document/areas/cross-cutting.md) | plans/oct-31/review/glossary.md (GLOS-4) and plans/oct-31/review/evaluation.md (EVAL-6) | The two area audits disagree on whether the job record carries `counted` |
| X-4 | open | [Cross-cutting](document/areas/cross-cutting.md) | every `docs/**/testing.md` (worst: the seven files with no id at all: | The test contract names a requirement id in 16 of 91 headings |

## Priority for the owner (2026-11-01)

Ordered by what the answer unblocks. The first block is settled: one rule is
confirmed while the qualification measure waits for a first solved case. The
next blocks decide what the build and the thesis may claim. The last block is
document truth that no other decision depends on: take the stated default
unless you disagree, and it can be applied in one pass.

Every line is a decision, not a summary. "Default" is my proposal.

### 1. Settled on 2026-11-01

- **ROOT-1 — confirmed.** Required, reachable, in-scope panes must be cleaned;
  a pane the job specification declared manual or skipped before the attempt
  counts as complete; a skip during the run is recorded and leaves a required
  pane unfinished. The specification work that follows is in the entry: define
  the classes, add per-pane `required`/`in_scope`, and let the job record carry
  or reference the pane outcome map so the skip reason survives.
- **ROOT-6 — deferred.** Moot until a policy solves one EASY case; whether it
  can is not guaranteed.
- **X-3 — deferred.** Counting eligibility follows the first solved case.

The qualification-measurement questions are parked for the same reason and are
not being asked: `EVAL-2`, `EVAL-4`, `EVAL-6`, `EVAL-11`, `EVAL-15`, `POL-8`.
Only `EVAL-15`'s wrong source citation is a mechanical fix that can land now.

With the measure parked, the active goal is one EASY case end to end. The
questions below are ordered by what blocks that.

### 2. Product and plan consistency

- **ROOT-10** — The six P0/P1 ids that no document owns. Default: give
  `AUT-004`/`AUT-005` to cleaning, `AUT-011`/`AUT-012` to policy qualification,
  `ARM-007`/`ARM-008` to cleaning or stability, and add a check that reports any
  prd id with no owning document.
- **ROOT-11** — Row 19 is P1 but follows the P2 gate. Default (a): move it
  before row 17 and renumber the gates. Alternative (b): relabel it P2.

Tracked, not asked: **ROOT-2** is issue #299, which states the tier rule and
its acceptance; it closes when that issue lands.

### 3. Safety and physics the current build claims

- **HDL-1** — `elevation_rad` is tilt in the ADR and above-ground in the
  stability contract. Default: rename to `tilt_rad`, flip `_mast_direction`,
  convert the config limit, and add a Mast elevation glossary entry.
- **HDL-2** — The reach study keeps the tank at `X=0`. Default: add
  `tank_com_m = (0.185, 0, 0.0675)`, regenerate the tables, and update ADR 08,
  mechanism, and stability. Alternative: relabel the study as the `X=0` machine.
- **HDL-3** — "Pivot height" is three heights. Default: define `mast_base_m` as
  the elevation pivot `(-0.27, 0, 0.47)` and regenerate the reach study.
- **HDL-4** — Three support polygons. Default: use the URDF contact points
  (front `(0.492, ±0.322)` at the support target, rear `(-0.21, ±0.275)`).
  Alternative: declare the config points deliberately optimistic scenario
  geometry and say so in `stability.md`.
- **HDL-6** — ADR 03 still describes the 26-segment beam. Default: write a dated
  supersession for the five-station fixed topology and the condensed compliance,
  and reconcile the 1.45/0.20 against 1.5/0.25 section geometry.
- **HDL-13** — Two requirement rows have no acceptance, and the stopping bounds
  are untested. Default: move the two contract rows to invariants, add a halt
  test, and add roll/pitch and settled-height checks to the wheel E2E.
- **RT-4** — A refused local command still halts motion. Default: keep the
  fail-safe code and amend requirement 10 (and step 2) with the local-halt
  exception. The alternative lets a stale local stop leave remote motion
  running.
- **RT-9** — Two freshness rules. Default: state the implemented 0.5 s bound in
  `runtime/architecture.md` and cite the control-loop requirement.
- **RT-11** — Cleaning fault `detail` strings and pause-versus-lockout.
  Default: document the six `detail` values, state that a cleaning fault pauses
  for intervention, and confirm that pause is the intended state.

Decided, not asked: **HDL-5** — the owner ruled out a stowed pose and any entry
or setup exception (issue #297, ADR 11 in #300). The stroke ends are the 30-80°
band; the sub-band values are wrong and are fixed by #298 PRs 1 and 3.
**RT-3** — a pause keeps the partial clean and resumes into `CLEANING`; the
partial progress is held in memory for the run and carried into the job summary
and job record at pause. P0 and P1 do not persist it across a process restart,
and no database is planned.

### 4. What the thesis may present as evidence

- **POL-1** — Keep the empty-catalogue audit record and rewrite its conclusion,
  or delete it. Default: keep it, restate that it only proves no source was
  entered, and record the replacement audit in the policy ledger.
- **POL-2** — `data.md` says the audit builds its samples; it audits a
  declaration. Default: reword to a declaration preflight now, add or remove
  `SOURCE_UNVERIFIABLE`, and build the sample scan before the first probe claim.
- **EVAL-5** — Four documents name three different writers of the job record and
  trace. Default: trace entries by the loop, trace written by the handoff, job
  record written by the evaluator, repeated in all five places.
- **EVAL-14** — An ADR open question is already answered by the store
  separation. Default: move it to `Resolved questions` with the answer and date.
- **REF-7** — The paper is presented as preserved but has been edited. Default:
  add the provenance paragraph and fix the `AUT-010` misattribution.
- **X-4** — One test heading in six names a requirement id. Default: add the id
  to each heading and enforce it with a docs check.

### 5. Document truth, batch application

These are independent of everything above. The default is the audit's
recommendation and can be applied without a decision unless the line says
otherwise.

- General architecture: **GA-4** define the on-demand `qualification` selection
  and the underscore path rule; **GA-5** add ADR 05 for GitHub-hosted runners and
  supersede 02; **GA-8** write the four ledger decisions as ADR entries (or
  delete the file and the pointer); **GA-9** say two locks and describe the
  vegetation catalogue as prepared from its source manifest; **GA-13** name each
  model in its owner heading, and settle `ProviderKind`'s producer; **GA-15**
  move `shared/` out of the Epics table.
- Glossary: **GLOS-1** Window is the assembly, Opening the aperture, Glazing the
  glass and carrier; **GLOS-2** list inflections per row or widen the pattern;
  **GLOS-3** resolve the symbol in the named module, and make a space an error;
  **GLOS-4** delete `counted` from the job record (follows X-3); **GLOS-8**
  record the narrowing rule for the Enums section; **GLOS-9** settle
  `job site topology` and fix the undefined escapes; **GLOS-11** coin
  `cleaning base`, `stay region`, `no-go region`, `spawn candidate`;
  **GLOS-12** add Side elevation and Mast elevation; **GLOS-13** rename the
  heading to Pane status and add the Window status roll-up; **GLOS-14** say
  content-addressed, not hash-chained (or add `previous_digest`);
  **GLOS-15** define the manifest as the recorded document and separate it from
  the factory request.
- Simulation: **SIM-12** name the epic's entry point; **SIM-13** mirror the
  loading test path; **SIM-14** split the 2026-10-31 measurements into their own
  record and add the commands.
- Scene: **SCN-3** amend ENV-013 and requirement 16 to the degree sampler (plus a
  distribution test) or restore `sigma`/quintic; **SCN-6** give `topology.py`,
  `terrain.py`, and `scene/models.py` one owner each; **SCN-7** keep one
  `ElevationBand`; **SCN-10** replace the terrain E2E exercise or drop the
  height-map-digest claims; **SCN-11** add verge and anchor-join assertions;
  **SCN-12** declare `StreetContextVariant` in house-structure or move it to
  street-base; **SCN-14** record the 8.4 GiB measurement or drop the figure;
  **SCX-2** restate the edge heights as the five palette styles; **SCX-3** make
  the passage rule relative; **SCX-4** add one acceptance per owner-visible row;
  **SCX-6** move manual render reviews to `manual-verification.md`;
  **SCX-7** align the four backyard semantic ids; **SCX-8** drop the "accepted
  13-family" claim and fix the named test path; **SCX-15** add `author` to the
  mesh catalogue or drop it from the requirement.
- Policy: **POL-9** call the policy model a job summary; **POL-11** rewrite
  ARM-010 to the part cleaning owns and add acceptance for `CLN-006`/`CLN-007`;
  **POL-12** remove `MOB-016`/`AUT-008` or add their acceptance; **POL-13** the
  owner verifies or demotes the policy ADR answer; **POL-14** fix the
  perception row to the deterministic straight segment.
- Runtime: **RT-5** define the nine workflow states in the glossary; **RT-10**
  add the keepalive rule as a numbered requirement; **RT-12** add the
  mast-velocity e-stop assertion; **RT-14** write the dated loop-cost record and
  correct 44 to 48.15 ms.
- Evaluation: **EVAL-6** follows X-3; **EVAL-11** implement `VER-7` or narrow the
  test and the `#### Verify` text.
- Hardware: **HDL-12** mark the four `scripts/robot/*` Exercise commands
  `Planned`.
- Reference: **REF-1** move the obligations into the owning requirements or strip
  the obligation language; **REF-2** add a setback band or delete the zero/minimal
  claim; **REF-3** prune the window-family list or add a P2 requirement;
  **REF-4** point the normative terrain items at the MuJoCo backend;
  **REF-6** amend the "no behaviour" rule and record the duplicate primitives;
  **REF-13** clear the implementation `[x]` marks; **REF-14** add
  `stabilizer → outrigger` and a protected-scene-object entry.
- Cross-cutting: **X-2** replace the reach study's answered questions with links
  to ADR 12/13, reconcile `50°` against `73°`, and give the extension question
  one home.

---

## Root and product

### ROOT-1 · The product measure has two job-completion definitions and undefined pane classes

*Area: [Root and product](document/areas/root.md)*

Class: DECIDED
Decision (owner, 2026-11-01): confirmed. A required, reachable, in-scope pane
must be cleaned; a window the job specification declared manual or skipped
before the attempt counts as complete. A skip is a normal outcome that keeps the
rest of the job going, but a required pane skipped during the run leaves the job
unsolved. The model must record that it decided to skip and why.

Two specification details remain; they are work, not decisions. First, none of
the three pane classes is a glossary term or a per-pane field: the generator
sets `eligible_pane_count = required_pane_count = len(target_pane_ids)` and
derives `expected_manual_pane_count` from `reachable is False`, so no pane is
"eligible but not required" and there is no `in_scope` field at all. Second, a
skip is recorded with a stable reason (`UNREACHABLE`,
`NAVIGATION_GATE_REJECTED`, ...) in the job event log and as a `SKIPPED` status
and count in `job-summary.json`, but the reason is not in the summary and
`JobEvaluation` carries no per-pane map, so `policy/architecture.md`'s "stay
distinct all the way into the job record" is not true of the record model.
Default: add the glossary terms and per-pane `required`/`in_scope` fields, and
have the job record publish the pane outcome map with its reason, or reference
the summary, so a skip survives the handoff.
Where: docs/glossary.md:315-317; docs/prd.md:307-311 (also 327-330)
Claim: "every window on the list is cleaned, skipped, or manually cleaned, and
the job record says which" / "A job counts as solved only when every required,
reachable, in-scope pane is completed".
Problem: Under the glossary a skipped window still completes the job; under the
PRD a required, reachable pane that is skipped is not completed. The PRD's
qualifiers `required`, `reachable`, `in-scope`, and `eligible` are used as the
denominator of the one number the product is judged by, but none is a glossary
term; ENV-004 delegates the definition to the job specification and no data
model names the classes. A run can therefore be scored under two different
denominators without either document being violated.
Evidence: opened both sections; `rg 'required pane|eligible pane|manual pane|in-scope' docs/glossary.md`
returns only "the windows in scope" in the job definition, not a term entry.
The policy-qualification data models define `counted job attempt` but not the
pane classes.
Fix: define `required pane`, `eligible pane`, `manual pane`, and `in-scope` in
the glossary, and reconcile the two completion rules. Recommended: a required,
reachable, in-scope pane must be cleaned; a window the job specification
declared skipped or manual before the attempt counts as complete. Then make
glossary job completion say that and let the PRD link to it. The alternative
(any skip completes the job, as the glossary reads today) makes skipping a
legitimate route to a pass; reject it.
Confidence: high

### ROOT-2 · The MVP's must-do list and the priority column disagree, and no tier accepts the MVP

*Area: [Root and product](document/areas/root.md)*

Class: TRACKED
Tracked (2026-11-01): the owner filed issue #299, "The PRD priority tiers mark
basic capabilities as P2", with the rule "a requirement sits at the tier whose
acceptance job first needs it" and five acceptance bullets. That rule replaces
the two options below: re-tier every table against the rule, pair each
capability's product row with the simulated row that represents it, and reword
`ARM-011` as behaviour. No answer is needed here; the entry closes when #299
lands.
Where: docs/prd.md:13, 22-25, 109-131; examples at 139, 147, 171, 231, 254
Claim: "A P2 requirement is still mandatory before a physical field trial." /
"What the MVP must do ... Run for about 4 hours on a charge ... Log what
happened".
Problem: Most of the MVP's must-do list is labelled P2: ground operation and
no building attachment (MOB-001), technician/emergency stop (MOB-004,
OPR-003), mast-parked drive and outrigger interlocks (MOB-009, ARM-011), four
hour runtime (PWR-002), and job logging (LOG-002). The P0 acceptance rung tests
the rate and its "remaining rules", none of which mention runtime, transport, or
logging. So the software-only first iteration can report P0 while the document's
own MVP is unmet. The labels also contradict delivered work: `development-context`
records the interlock and e-stop behaviour as built and proven, and the plan
delivers "Robot runtime" and "Safety enforcement and supervision" as P0 steps 4
and 5, while the PRD calls the same behaviour P2.
Evidence: requirement table priorities; MVP bullets; development-context:17-18
and 45-48; development-plan:90-91; command-authorization requirements rows 2
and 6-7 cite AUT-002 and P2 ids MOB-009/ARM-011.
Fix: options. (a) Split each safety/MVP requirement into a P0 software contract
(the runtime refuses the command in simulation) and a P2 physical product
requirement, and add the software-observable MVP items (ground operation,
logging, local supervision) to the P0 remaining rules. (b) Declare the MVP to be
the P2 product and delete the "first iteration is software-only" claim.
Recommend (a): it keeps the P0 measurement honest and preserves the delivered
safety layer in the tier that actually uses it.
Confidence: high

### ROOT-6 · The plan freezes an EASY suite, reruns it per tier, and violates the one-run rule

*Area: [Root and product](document/areas/root.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): moot until a policy solves one EASY case, and
whether that is achievable is not guaranteed. No suite is frozen and no tier is
gated before then, so the step 13/14/17/18 design can wait.

For the record, the one-run rule this entry turns on
(`docs/development-principles.md`, "Evaluation integrity") says a qualification
suite is chosen and frozen before any result is seen; once it has produced a
result it is regression data and can never be used as a qualification suite
again, and the next attempt needs a new preregistered held-out suite. A failed
attempt is counted, never rerun, dropped, relabelled, or replaced.
Where: docs/development-plan.md:99, 130-133, 103-104
Claim: "The frozen EASY policy qualification suite" / "Step 13 freezes the
policy qualification suite before step 14 runs, and the same policy
qualification suite reports every tier: P0 on EASY, P1 on STANDARD, P2 on the
mixed set."
Problem: The evaluation feature defines one **mixed** suite, run once, whose
single run reports the P0 and P1 rates on its subsets, and the one-run rule
makes a suite that has produced a result regression data. The plan freezes at
step 13, gates P0 at 14, then builds P1 breadth and perception at 15-16, and
gates P1 and P2 at 17-18 on "the frozen policy qualification suite". If it is
the same suite, steps 17-18 rerun it, which the rule forbids; if step 14 runs it,
the P1/P2 capabilities do not exist yet, so its P1/P2 rates are meaningless. An
EASY-only suite also cannot report a STANDARD rate at all.
Evidence: `docs/evaluation/features/policy-qualification/requirements.md:5-7`
("One frozen mixed policy qualification suite, run once ... The same run reports
the P0 and P1 rates on their subsets"); glossary job tier ("The policy
qualification suite is mixed: it holds every tier"); development-principles:270-273
(one-run rule).
Fix: options. (a) Make steps 13/14 a **development** checkpoint on a reserved
development set, freeze the mixed qualification suite at step 18, and report P0,
P1, and P2 from that one run; steps 17/18 become one gate. (b) Freeze the mixed
suite at 13 and move steps 15-17 before it, so one run reports all tiers; the
P0 checkpoint at 14 then disappears as a separate gate. (c) Keep separate EASY
and STANDARD suites; this contradicts the mixed-suite definition and the
"highest tier reached is the result" rule. Recommend (a): it keeps an early P0
signal without turning a development run into a qualification result.
Confidence: high

### ROOT-10 · Six P0/P1 requirements are referenced by no document, test, or ledger

*Area: [Root and product](document/areas/root.md)*

Class: OPEN
Where: docs/prd.md:167-168, 216-217, 223-224
Claim: "AUT-004 | P0 | The robot shall align the cleaning head to a chosen pane
using camera, depth, force, estimated map, or fiducial feedback" / "AUT-005 |
P0 | ... execute autonomous pane cleaning once the target passes the safety and
stability checks".
Problem: AUT-004, AUT-005, AUT-011, AUT-012, ARM-007, and ARM-008 are the six
P0/P1 ids that appear nowhere outside `prd.md`: no feature `requirements.md`
owns them, no `testing.md` test names them, and no ledger records them as open.
The cleaning feature claims CLN-005 and ARM-010 instead and never cites the two
P0 autonomy requirements; policy qualification reports the tier rates without
citing AUT-011/012. In total 46 of the 114 ids have no reference outside the PRD;
most are P2 with no owning document yet, but these six are the P0/P1 subset that
the build order is working on.
Evidence: scanned every tracked `.md`, `.py`, `.json`, `.yml`, `.toml` outside
`docs/prd.md` for each id (`AUT-004`, etc.) and found zero matches;
`docs/policy/features/cleaning/requirements.md` and
`docs/evaluation/features/policy-qualification/requirements.md` were opened.
Fix: add AUT-004 and AUT-005 to the cleaning requirements (alignment and
execution), AUT-011 and AUT-012 to the policy-qualification requirements and to
the E2E headings that prove the tier rates, and ARM-007/ARM-008 to the cleaning
or stability requirements. Then add a review step or a small check that reports
any prd id with no owning document, so the two lists cannot drift again.
Confidence: high

### ROOT-11 · A P1 capability is sequenced after the P2 gate

*Area: [Root and product](document/areas/root.md)*

Class: OPEN
Where: docs/development-plan.md:104-105
Claim: "18 | ... 90% of the mixed policy qualification suite | ... | P2 |
evaluation" / "19 | Narrow-passage mobility, uncertain ground, contact
anomalies, and job-completion estimation | ... | P1 | policy, runtime"
Problem: Row 19 is P1 but follows the P2 gate. The plan's own note says steps
15-17 are the P1 breadth and step 18 is the P2 gate, and the PRD says the
delivery order follows priority. Narrow-passage mobility is MOB-011/012 (P1),
and the P1 gate at step 17 measures STANDARD jobs, which include the access
cases row 19 supplies; so the gate is measured before a P1 capability it needs,
then the P2 gate is passed before P1 work is finished.
Evidence: prd.md:9-10 ("the delivery order follows it"), MOB-011/012 (P1);
plan lines 134-136 ("Steps 15 to 17 are the P1 breadth ... step 18 is the P2
gate").
Fix: options. (a) Move row 19 before row 17 and renumber the P1/P2 gates, so P1
breadth precedes the P1 gate. (b) Relabel row 19 P2 and fold it into the
reliability loop at row 18. Recommend (a), because narrow-passage mobility is a
P1 requirement, not a P2 reliability improvement.
Confidence: high

---

## General architecture and infrastructure

### GA-1 · The `pyrefly` gate is described as running and is absent from the build, unpinned, and failing

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: RESOLVED
Resolution (2026-11-01): the gate exists and passes. `pyrefly==1.4.0` is
pinned in `[dependency-groups].dev`, `[tool.pyrefly]` sets `preset = "strict"`
with the named sub-configs, `.pre-commit-config.yaml` runs `pyrefly check` last,
and the CI `quality` job ends with the same step.
`verification/docs-and-code-quality-checks.md`, `ci-cd.md` (step 8), and
`stack.md` now describe the live gate, and
`tests/general/tooling/test_pyrefly_gate.py` proves a mismatched call fails.
`uv run --locked --no-sync pyrefly check` reports 0 diagnostics. Landed in
`83e1ef7f` (2026-10-31), refined by `6025c859` and `c01cf9de`.
Where: docs/general-architecture/verification.md:47
Claim:
> | `pyrefly check` | every annotated call fits its annotation, at the `strict` preset |

Problem: Four canonical documents present pyrefly as a live gate:
`verification.md:47` and `:49` ("runs last in the quality job"),
`stack.md:77` and `:83-84` ("pinned to an exact version"), `docs-conventions.md:655`,
and `ADR 03` ("as the last step of the quality check"). Nothing implements it.
`pyproject.toml` has no pyrefly in `dependencies`, `[project.optional-dependencies]`,
`[dependency-groups].checks` (ruff, rumdl), or `[dependency-groups].dev`; there is
no `[tool.pyrefly]` block; `uv.lock` has no pyrefly entry; `.pre-commit-config.yaml`
has no hook; `ci.yml` has no step. The command is therefore not reproducible and
cannot pass: `pyrefly check` at the repository root exits 1 with "Pattern ... is
matched by `project-excludes` or ignore file" (it checks zero files), and
`pyrefly check src/robot_cleaner` reports 361 errors under its default config, not
`strict`. `ci-cd.md:12-23` enumerates the `quality` job's steps and omits pyrefly,
so the docs disagree with each other as well as with the workflow.

Evidence: read `pyproject.toml` (1-109), `uv.lock` (no match), `.pre-commit-config.yaml`
(1-91), `.github/workflows/ci.yml` (1-119); ran `rg -n pyrefly` over everything
outside `docs/` and `plans/` (zero hits); ran `pyrefly --version` (0.61.0),
`pyrefly check` (exit 1), and `pyrefly check src/robot_cleaner` (361 errors).

Fix: options.
- (a) Land the decision: pin pyrefly exactly in `dev`, add `[tool.pyrefly]` with
  the `strict` preset and the two named exemptions, fix or allowlist the 361
  findings, add one `pyrefly check` step last in `quality`, and add step 8 to
  `ci-cd.md`.
- (b) Record the gap: add a row to `docs/general-architecture/todo.md` ("The
  pyrefly gate | Land the check ADR 03 decided, or amend it | the type-compatibility
  claim"), state in `development-context.md` that it is decided but not running,
  and change `stack.md:84` from "runs last" to "is the last check once landed".
- (c) Revert `ADR 03` and delete the claims.

Recommendation: (b) now, then (a) as the tracked delivery. `docs-conventions.md:569-571`
already puts delivery progress in `development-context.md` and open work in the
owning `todo.md`; keeping present-tense claims in three rule documents while the
gate is absent is the defect. Do not silently delete `ADR 03`: it is a decision,
not a status.
Confidence: high

### GA-2 · The directory fan-out check is a script in the `quality` job

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: FIXED
Where: docs/general-architecture/ci-cd.md:50
Claim:
> pre-commit hook and a CI step. They are not pytest tests under `tests/`.

Problem (at the audit base): the directory fan-out rule was enforced only by
`tests/general/tooling/test_directory_fanout.py`. A Markdown-only pull request
skipped the test tier (`ci.yml:36`), so it could add an eleventh entry to a
governed directory and pass; `docs-conventions.md` listed the test as the check
while `ci-cd.md` said repository checks are never pytest tests.

Resolution: the rule is
`scripts/development/checks/folder_structure/check_directory_fanout.py`, a
standard-library-only script with no `pydantic` import. A pre-commit hook and a
`quality` step in `ci.yml` run it, so every pull request is checked, including
one that changes only Markdown. The script holds the `GRANDFATHERED` table;
`tests/general/tooling/folder_structure/test_check_directory_fanout.py` pins the
limit, counting, and record rules without reading the repository, and
`docs-conventions.md` names the script in its size table and check table.
Confidence: high

### GA-3 · The mandated local gate runs the complete general tier, which `compute.md` forbids

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: RESOLVED
Resolution (2026-11-01): the commit hook no longer runs a test tier.
`.pre-commit-config.yaml` has one `repository-checks` hook that runs
`run_checks.py`, whose module docstring says pytest is deliberately absent, and
the old `pytest tests/general` hook is gone.
`verification/docs-and-code-quality-checks.md` says the local gate does not run a
pytest tier, so `compute.md`'s ban is now satisfied. Landed in `3b490cd0`
(2026-10-31).
Where: docs/infrastructure/compute.md:24
Claim:
> - Do not run the complete general or environment-generation tier locally. Push
>   the branch and let CI run it.

Problem: the pre-commit hook at `.pre-commit-config.yaml:86-91` runs
`uv run --locked --extra render pytest tests/general` with `always_run: true` and
`pass_filenames: false`, i.e. the whole general tier, on every commit.
`verification.md:16` and `:44` and the repository `AGENTS.md` make
`uv run --locked pre-commit run --all-files` the required local gate. The tier
holds 362 test functions (more with parametrisation), far over the stated
"at most a hundred focused node ids by hand" (`compute.md:22-23`). A developer
cannot follow both documents: passing the required gate runs the tier the same
page says not to run locally.

Evidence: read `.pre-commit-config.yaml:86-91`, `docs/general-architecture/verification.md:9-17`,
`:44`, `docs/infrastructure/compute.md:19-27`; counted `^def test_` across
`tests/general` (362).

Fix: options.
- (a) Remove the `pytest` hook from `.pre-commit-config.yaml`. CI owns the tiers,
  which is what `compute.md` and `AGENTS.md` already say; the commit gate keeps
  the static checks.
- (b) Keep the hook and rewrite `compute.md:24` and `AGENTS.md` to say the commit
  gate does run the complete general tier, accepting a multi-minute commit.
- (c) Replace the hook with a bounded smoke selection (a marker or a named
  subset) and document that selection in `testing.md`.

Recommendation: (a) if the static checks are the commit-time gate; (c) if the
owner wants a local behavioural signal before pushing. (b) contradicts the
hundred-node budget in the same documents and is the weakest option.
Confidence: high

### GA-4 · `testing.md` names a "policy qualification" tier that is neither a directory nor a CI job

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/general-architecture/testing.md:18
Claim:
> | policy qualification | evaluation runs that produce a counted result, run on demand | set by the run |

Problem: the real tiers are `general`, `environment_generation`, and
`qualification` (`check_package_layout.py:40`, `tests/README.md`). The third
directory, `tests/qualification`, holds
`environment/test_environment_checked_in_evidence.py`, which checks that
checked-in derived results still match the current generators and configuration;
it is not an evaluation run that produces a counted result. `tests/README.md`
says it is "not part of the always-on pull-request gate", and `ci.yml` has no
`qualification` matrix entry, yet `testing.md:11-12` says "A tier is a separate
CI job". The table's tier names also do not match their directory segments
(`environment-generation` vs `environment_generation`). Finally the budget is not
the one the tier runs under: `pyproject.toml:103` sets `timeout = 300`, the CI
command passes `--timeout=30`, and the pre-commit hook passes no timeout at all.

Evidence: read `testing.md:9-27`, `tests/README.md`, `ci.yml:83-88`,
`check_package_layout.py:40-44`, `pyproject.toml:100-106`; `ls tests/`.

Fix: exact edits.
- Replace lines 11-12 with:

```markdown
Every test belongs to exactly one tier. A tier is a separate test selection
with its own budget, so a change routes to the smallest tier that can fail
because of it. `general` and `environment-generation` are CI jobs;
`qualification` runs on demand and is outside the pull-request gate.
```

- Replace line 18 with:

```markdown
| qualification | checked-in derived qualification results whose input digest must match the current generators and configuration; run on demand | set by the run |
```

- Replace lines 24-26 with:

```markdown
the first segment of its path: `tests/<tier>/...`, where the directory name
uses underscores (`environment_generation` for the environment-generation
tier). Below that tier the path mirrors `src/robot_cleaner/`, which
the conventions (`../docs-conventions.md#epics-and-features`) require. A
directory move never changes a test's tier.
```

- In the definition of "phase" (lines 69-73), say which invocation supplies the
  30-second limit, or state that the local pre-commit hook runs at the
  `pyproject.toml` default of 300 seconds.

Confidence: high

### GA-5 · The infrastructure ADR still decides Salad self-hosted runners while the docs and CI run on GitHub-hosted machines

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/infrastructure/ADR.md:27
Claim:
> **Decided:** GitHub Actions is the only scheduler; persistent Salad instances
> register as repository runners in two blue-green slots of two core and two burst
> runners, at most six replicas.

Problem: `ADR 02` is only "superseded in part" by `04`, and that supersession
covers R2 transport, not the runner fleet. `ci-cd.md:3` says "GitHub Actions on
GitHub-hosted `ubuntu-latest` machines. There is no runner pool", `compute.md:3-4`
repeats "There is no runner pool, no dispatch program", and `ci.yml:18` is
`runs-on: ubuntu-latest`. No tracked file outside `docs/` mentions Salad. The
conventions require a superseded entry to gain its supersession date in place
(`docs-conventions.md:446-449`), so the ADR currently states a decision that the
rest of the documentation contradicts.

Evidence: read `docs/infrastructure/ADR.md:1-71`, `compute.md:1-17`,
`ci-cd.md:1-10`, `ci.yml:12-30`; `rg -i salad` outside `docs/` returned nothing.

Fix: options.
- (a) Add `### 05. CI runs on GitHub-hosted runners` (decided: no runner fleet,
  no OVH administration token, GitHub owns scheduling and cleanup) and append to
  `02`: `Superseded 2026-10-31 by 05 (`#05-ci-runs-on-github-hosted-runners`).`
- (b) Extend the existing `02` supersession note to cover the runner fleet as
  well as R2.

Recommendation: (a). It records the new rule and leaves `02`'s history readable,
which is what the conventions require. `02`'s "temporary regression" (the
administration token) is also gone, so the new entry should say so explicitly.
Confidence: high

### GA-8 · `todo/README.md` points at decisions that `todo/ADR.md` does not contain

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/todo/README.md:18
Claim:
> The decisions behind this convention are in ADR.md (`ADR.md`).

Problem: `docs/todo/ADR.md` is five lines: an H1 and an intro sentence. It has no
`### NN.` entry, so it records no decision. The structure check only requires the
file to exist (`check_docs_structure.py:225-242`), so it cannot catch the empty
content. A reader following the pointer learns nothing, and the ledger rules
(one table; a done row is deleted; the narrowest owner; debt with no owner gets a
document here) live only in prose in `README.md` and `docs-conventions.md`.

Evidence: read `docs/todo/ADR.md` (5 lines, no `###`); read
`docs/todo/README.md:1-40`; read `check_docs_structure.py:225-242`.

Fix: options.
- (a) Write the ledger decisions as entries, for example: "A ledger is one table
  and a done row is deleted", "an action lives with its narrowest owner", "the
  central directory indexes and holds no actions", "debt with no owner gets its
  own document here". Each needs `**Decided:**`, `**Why:**`, `**Rejected:**`, and
  a date.
- (b) Delete `docs/todo/ADR.md` and the sentence, and remove `todo` from
  `DECIDING_AREAS` in `check_docs_structure.py:46`.

Recommendation: (a). The rules are already settled; recording them gives the
convention one home and makes the pointer true. (b) would also require changing
the area set, which is a tree decision.
Confidence: high

### GA-9 · `assets.md` claims three R2 locks; two are tracked and the vegetation prepare step writes no lock

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/infrastructure/assets.md:44
Claim:
> Three locks exist: the imported catalog, the residential texture derivatives,
> and the vegetation catalog.

Problem: `config/assets/locks/` holds two lock manifests:
`m8-o8-development-v1.json` (the imported catalog, 84 objects) and
`m8-residential-textures-development-v1.json`. There is no vegetation lock.
`scripts/assets/prepare_vegetation_catalog.py` writes a catalog JSON to
`artifacts/milestone-8/o7-imported-vegetation-catalog/`, not an R2 lock, and
`config/procedural-environments/m8-o7-imported-vegetation-v2.json` is a source
manifest (`schema_version`, `catalog_revision`, `source_resolution`, `assets`),
not a lock (no `store`, `logical_root`, or `objects`). The page says a lock is a
tracked file with bytes and SHA-256 per blob, so the vegetation family has no
lock in the sense the page defines.

Evidence: `ls config/assets/locks/`; parsed both lock files (keys
`schema_version`, `store`, `logical_root`, `objects`); parsed the vegetation
manifest (different schema); read `prepare_vegetation_catalog.py`.

Fix: options.
- (a) If the vegetation family is meant to be shared through the store, publish
  its lock (a build action) so three locks exist.
- (b) If it is fetched at prepare time from its CC0 sources, change the sentence
  to "Two locks exist: the imported catalog and the residential texture
  derivatives", and say the vegetation catalog is prepared from its source
  manifest rather than stored.

Recommendation: (b) unless the owner wants the vegetation blobs shared across
worktrees; in that case (a) and the lock is the deliverable. Either way the
inventory sentence must match what is tracked.
Confidence: high

### GA-12 · Eight move-map test rows are blocked on an owner decision the map does not declare, and `development-context.md` says nothing is blocked

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: RESOLVED
Resolution (2026-11-01): the move map is retired, so the eight blocked rows and
the undeclared owner decision no longer exist. `move-map.json`, `move_map.py`,
and its test are deleted, `development-context.md` records that every row ended
as a `keep`, and the check lists no longer name the map. Landed in `37604c1c`.
Resolved by retirement, not by deciding the eight candidates.
Where: docs/development-context.md:32
Claim:
> map landed: 209 of 266 rows are decided, 57 are proposed for the owner's review,
> none is blocked, and no move has started.

Problem: the `tests` section of
`scripts/development/checks/folder_structure/move-map.json` has 100 rows, of which 80
are proposed, 12 decided, and 8 `blocked`. Each blocked row names a
`blocked_by` (`evaluation-feature-name`, `policy-feature-name`,
`runtime-feature-name`, `shared-names-root`) that is absent from
`owner_decisions`, which is `[]`. The map's own convention says "blocked: an
owner decision below is open, and candidates hold each option"
(`move-map.json:9`), and `move_map.py:695-697` would flag an unknown decision,
but `move_map.py check` validates only `rows`, not `tests`, so it reports
"0 violations". The blockers also look stale: the candidates ask
`evaluation/features/job_records` vs `evidence`,
`runtime/features/command_authorization` vs `authority`, and
`policy/features/window_order` vs `job_sequencing`, while the canonical tree
already fixes `job-records`, `command-authorization`, and `window-order`
(`file-trees.md:52-54`). A reader of `development-context.md` is told the map has
nothing blocked and will not ask about the eight rows.

Evidence: parsed `move-map.json` (`rows`: 266, 209/57; `tests`: 100,
12/80/8; `owner_decisions`: []); read `move_map.py:690-720`; ran
`move_map.py check` ("266 rows, 266 modules, 0 violations"); read
`file-trees.md:49-55`.

Fix: options.
- (a) Resolve the eight candidates to the names the docs already fix, set the
  destinations, and change the status to decided. Then extend `move_map.py check`
  to validate the `tests` section so a dangling `blocked_by` cannot recur.
- (b) Keep them blocked, add the four decisions to `owner_decisions`, and mention
  the eight blocked test rows in `development-context.md`.

Recommendation: (a) plus the validator extension. The docs, not the map, name the
features; the map is supposed to follow the docs. If the owner has not actually
settled `shared-names-root`, (b) is the honest record for that one row.
Confidence: high

### GA-13 · Eighteen index rows link to owner documents that never name the data model

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/general-architecture/data-models.md:74
Claim:
> | `PredictionRequest` | the question the policy asks an origin | policy (`../policy/architecture.md`) |
> | `ProviderKind` | what produced one prediction | policy (`../policy/architecture.md`) |

Problem: the index's promise is "The index answers 'who owns this name'. The
owning document holds the fields", but 18 names are absent from the document the
row links to: `EventName`, `RuntimeFault`, `CleaningFault`
(`runtime/architecture.md`); `PredictionRequest`, `ProviderKind`
(`policy/architecture.md` names neither); `ArtifactReference`
(`simulation/steps/io-contracts.md`); `UsdStageSidecar`
(`simulation/architecture.md`); `InteractionRole`
(`simulation/scene/architecture.md`); `JobEvaluation`, `ExperimentResultRecord`,
`ExperimentProvenance`, `CapabilityAssessment`, `PolicyDecisionEffect`,
`AuthorizationEvaluation` (`job-records/data-models.md` uses prose headings such
as "Job record"); and `QualificationResult`, `QualificationSummary`,
`PopulationCatalog`, `PopulationReservation`
(`policy-qualification/data-models.md` defines "Policy qualification result" and
"Manifest reservation" under other names). For `PredictionRequest` the only
canonical definition is `policy/ADR.md`; for `ProviderKind` the glossary's
`In code:` points at `evaluation/evidence/policy_evidence.py`, so the index's
owner (policy) and the code's producer disagree.

Evidence: parsed every row of `data-models.md` with a script, resolved each
relative link, and grepped for the model name; read
`job-records/contract.md`, `control-loop/contract.md`, `policy/ADR.md:1-50`,
`glossary.md:550-560`, `:975-990`.

Fix: options.
- (a) Name each model in its owner document's `###` heading and field table, and
  repoint `PredictionRequest` to `policy/ADR.md` until the feature document
  exists. This follows "the narrowest owner" and the naming rule
  (`docs-conventions.md:508-545`).
- (b) Leave the owner documents as prose and change the index to link the
  section anchors (`job-records/data-models.md#job-record`, etc.). This weakens
  the "one name" rule but keeps the index navigable.
- (c) Decide `ProviderKind`'s producer first (policy or evaluation) before
  repointing its row.

Recommendation: (a), with (c) as a prerequisite for `ProviderKind`. A row that
links to a document that never says the name is not an index.
Confidence: medium

### GA-15 · `file-trees.md` puts `shared/` in the closed epic table and then says it is not an epic

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: OPEN
Where: docs/general-architecture/file-trees.md:55
Claim:
> | `shared/` | geometry primitives, units, seeds, step index | none | none |

Problem: the table is headed `### Epics` and the surrounding text says "The list
of epics is closed. Adding, removing, or nesting an epic is an entry in the
general architecture decisions" (`:69-70`). Five lines later the same document
says "`shared/` is not an epic and has no `infrastructure/`" (`:67`).
`check_docs_structure.py:41` puts `shared` in `EPICS`, but `_epic_readmes`
excludes it from the `## Closes when` requirement, so the gate also treats it as
neither. A reader cannot tell whether `shared/` is subject to the epic rules,
including the ADR entry for changing the list.

Evidence: read `file-trees.md:47-70`; read
`check_docs_structure.py:27-46`, `:166-180`; read `docs/shared/README.md` ("no
exit condition") and `docs/shared/geometry/README.md` ("a directory with a
`README.md`, not a feature").

Fix: options.
- (a) Keep the rule and move `shared/` out of the Epics table, adding after the
  table: "`shared/` is the shared root, not an epic: it has no exit condition, no
  `infrastructure/`, and no `ADR.md`."
- (b) Declare `shared/` an epic in its own right and give it `## Closes when` and
  `## Read next`; this conflicts with "nothing here has an exit condition".

Recommendation: (a). It matches `shared/README.md`, the import table in
`docs-conventions.md:121-129`, and the check's exemption; the table can say
"`shared/` (the shared root, not an epic)" or drop the row and keep the
paragraph.
Confidence: medium

---

## Glossary and vocabulary

### GLOS-1 · Window, opening, and glazing are three names for one assembly

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:164, docs/glossary.md:220, docs/glossary.md:864
Claim:
- Window: "One opening in a house with its frame, glass, and operating parts.
  ... Distinct from: ... opening (the hole in the wall)."
- Glazing: "The glass and the assemblies that carry it: pane topology,
  subdivision, glazing type, projection, opening panels ..."
- Opening: "The aperture in the shell and the assembly that fills it: the hole,
  the frame, the sill, the lintel, the reveal, and the opening panel."
Problem: the same physical unit is defined three times, and the word "opening"
means three different scopes inside one file. Window says an opening is "the
hole in the wall"; Glazing says it is "the aperture and its frame"; the Opening
entry says it is the aperture *and* the whole filling assembly (frame, sill,
lintel, panel). A reader cannot tell whether a frame, a sill, or an opening
panel belongs to the window, to the opening, or to the glazing. This is both a
synonym defect (three words, one concept) and a homonym defect (one word, three
concepts), which the file's own rule calls a defect.
Evidence: docs/glossary.md:164-172, 220-225, 864-868 read verbatim. The code
does not resolve it: `SceneObjectKind` has `WINDOW_FRAME`, `WINDOW_SILL`,
`PANE`, `BAY`, `PORCH`, `DOOR` but no `WINDOW` and no `OPENING`
(src/robot_cleaner/scene/model/residential/environment.py:51-95), while the
openings data model speaks of "an opening's members and panes"
(docs/simulation/scene/features/openings/data-models.md:86) - the opening *is*
the assembly there.
Fix options:
1. **Window = the assembly (Domain), Opening = the aperture (structural hole and
   its reveal), Glazing = the glass-and-carrier system.** Then strip "the frame,
   the sill, ... the opening panel" from the Opening definition and fix the two
   `Distinct from` lines to say "the aperture the window sits in".
2. Keep Opening as the assembly and demote Window to a synonym of it (not
   recommended: "window" is the trade word and the unit a job counts, so the
   Domain entry must be the assembly).
Recommendation: option 1. It keeps the trade word on the thing a cleaner
counts, and it leaves "glazing" as the material/subdivision concept its feature
already models. Then add one sentence to each entry that names the boundary
member ("the frame belongs to the window, not to the opening").
Confidence: high

---

### GLOS-2 · The ban list matches one surface form, so banned plurals and verbs pass

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: scripts/development/checks/docs/check_dont_say.py:172, scripts/development/checks/docs/check_dont_say_ref.md:128
Claim: "The word is also a verb ... a verb that shares its spelling is that word
on the page. The alignment pass either sharpens the row or the sentence takes
another verb. `Record every call.` fails."
Problem: `_prose_pattern` requires a non-word character after the phrase, so
only the exact singular/imperative form can match. Plurals ("stages",
"objects", "sites") and third-person verbs ("records", "commands") are
invisible. The reference file shows "Record every call." failing but never shows
"It records every call.", which passes. Governed prose already relies on that
gap: "the two scene stages a scene passes through" and "telescopic stages inside
the mast" both contain a bare banned term, and both pass, as does every "it
records ..." sentence.
Evidence: ran the checker's own `scan_text` on both forms:
`"stages a scene passes through" -> []` while `"the stage a scene passes
through" -> ['stage']`; `"The simulation loop records each step." -> []` while
`"Record each step." -> ['record']`. Real misses: docs/simulation/architecture.md:4-5
and :73 ("two scene stages"), docs/hardware/mechanism.md:22 and :157
("telescopic stages", a third sense of stage the glossary does not define),
docs/glossary.md:655 ("records each step"), docs/evaluation/architecture.md:61.
Fix options:
1. Add the inflected forms to the rows that matter (`stage / stages`,
   `object / objects`, `record / records`, `site / sites`). The rule already
   allows this - the `surface` row lists `surfaced` and `surfacing` - and it
   keeps "inflections are listed, not guessed" true.
2. Widen `_prose_pattern` to accept a trailing `s`/`es`, and rewrite the ref
   section to say every listed form and its plural are banned.
Recommendation: option 1 for `stage`, `object`, `record`, `site`, and `command`,
because option 2 makes "a command" and "commands" both banned but also makes
"records" (the storage noun in "stored records") banned, which the row list
would then have to carve out by hand. Whichever is chosen, add the
"It records every call." example to the ref so the gap is either closed or
recorded.
Confidence: high

---

### GLOS-3 · The `In code:` check is a substring search over all of `src/`

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: scripts/development/checks/docs/check_glossary.py:99
Claim: "Every `In code:` reference names something the source carries today."
Problem: the check strips a dotted prefix, drops `()`, and then searches for the
bare word anywhere in the concatenated source, and it silently skips any
backticked reference containing a space. So a loop counter satisfies a claimed
field, and a reference it cannot parse is not a failure. Four of the defects
below (GLOS-5, GLOS-6, GLOS-10, and the unbackticked pointer in GLOS-7) survive
because of this. It also cannot check the claim that matters: that the named
symbol means what the entry says.
Evidence: `check_glossary.py:107` (`if " " in reference: continue`) and
`:116-117` (`removesuffix("()").split(".")[-1]` then `re.search`). Concretely:
`step_index` matches only local loop variables
(simulation/genesis/robot/locomotion/motion.py:388); `leaf_width_m` matches only
local variables (simulation/environment/residential/generation/site/extensions.py:503);
the reference `simulation_seed: int` is skipped by the space guard;
`docs/glossary.md:801` has no backticks at all, so it is not an `In code:` line.
Fix options:
1. Require a declaration: in the file(s) the cell names, match `class <Symbol>`,
   `def <symbol>`, or `^\s+<field>\s*:`; fail when the cell names no file.
2. Keep the word search but make a space in a backticked reference an error, and
   add a `leftover_*` list for the cells that legitimately name no symbol ("no
   single type").
Recommendation: option 1. Most cells already name a module; resolving the symbol
in that module turns these four defects into failures and makes the check mean
what its docstring says.
Confidence: high

---

### GLOS-4 · The job record is said to carry "whether it counts", which the owning data model forbids

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:1591
Claim: "One durable row per job attempt (`#job-attempt`): how it ended, why, and
whether it counts towards a success rate. It is the accounting row, not the
trace: it says whether the attempt counted ..."
Problem: two canonical documents say the opposite, and the code agrees with
them. The job-records data model lists the field but its own invariant says "No
stored result decides eligibility ... a job stored result cannot add, remove, or
relabel one"; the policy-qualification data model says its counted-job-attempt
is "the only definition of the counted job attempts". The `JobEvaluation` type
has no `counted` field. So seven documents assert a fact that the owner's own
single-home rule assigns elsewhere.
Evidence: src/robot_cleaner/evaluation/evidence/policy_evidence.py:454-461
(`outcome`, `job_id`, `terminal_event`, `reason_codes` only);
docs/evaluation/features/job-records/data-models.md:20 (field) and :101-103
(invariant); docs/evaluation/features/policy-qualification/data-models.md:9-11.
Same claim at docs/evaluation/architecture.md:97,
docs/evaluation/features/job-records/README.md:11,
docs/evaluation/features/job-records/contract.md:11,
docs/general-architecture/data-models.md:91, docs/policy/data.md:44.
Fix options:
1. **Eligibility stays with the counted job attempt.** Delete `counted` from the
   job-record field table and rewrite the prose that says the row answers it.
2. Give the job record a `counted` answer and delete the invariant.
Recommendation: option 1, which is what the code, the invariant, and the
policy-qualification document already implement. Glossary replacement:
"How it ended and why. It is the accounting row, not the trace: it points at the
trace that shows what happened, and whether the attempt counts is decided by the
counted job attempt, not by this row." Then drop the `counted` row at
docs/evaluation/features/job-records/data-models.md:20.
Confidence: high

---

### GLOS-8 · The Enums section claims a home it does not have

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:47, docs/glossary.md:429
Claim: "**Enums** are the closed value sets. They live together under Enums,
each with the module that owns it." / "Each set below is closed and owned by one
module."
Problem: the code has 104 `StrEnum`/`Enum` classes. This section lists nine sets.
Fifty-four are named in some `data-models.md`, and 19 of the 20
`data-models.md` files have their own `## Enums` section - which the structure
rule requires
(docs/docs-conventions.md:353). So the claim "they live together under Enums" is
false, and the reader cannot tell which enums this file owns. The selection is
also inconsistent: `CommandRejectionReason` and `StabilityReason` are here, but
`NavigationRejectionReason` is not; `ProviderFailureReason` is here, but
`InvocationStatus` is not; `EventName` is cited in an entry but not listed.
Evidence: counted from `rg "class \w+\((StrEnum|Enum|IntEnum)\)" src/robot_cleaner`
(104 classes, 54 named in a `data-models.md`, 16 named in the glossary); the
nine headings are docs/glossary.md:432, 449, 464, 478, 491, 511, 531, 545, 558.
Concrete omissions that a reader will meet: `NavigationRejectionReason`,
`JobOutcome`, `AuthorizationOutcome`, `PaneCleanability`, `SceneObjectKind`,
`WaterSupplyMode`, all documented in feature data models.
Fix options:
1. **Narrow the rule**: "the sets below are the ones whose values a reader has to
   interpret in domain language; every other closed set is owned by the
   producing feature's `data-models.md`." Add the rule for what qualifies
   (reason codes, run state, origins - i.e. values that replace a sentence).
2. Move all 104 sets here. Rejected: it breaks one fact, one home, and would
   double every enum against the producer's data model.
Recommendation: option 1, and then add `NavigationRejectionReason` (a third
rejection-reason set beside the two already listed) so the stated rule is
applied evenly.
Confidence: high

---

### GLOS-9 · The Don't-say escapes name words the glossary never defines, one of them explicitly "not a term yet"

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:1859, docs/glossary.md:1840, docs/glossary.md:1874
Claim: "| layout | job site topology, scene arrangement, or the named structure |"
and "## Proposed additions — Names still under decision. Nothing here is a term
yet ... - **job site topology** — ..."
Problem: the table's escape hatch is supposed to be the file's own qualified
terms ("The qualified forms are the Domain and Internal terms of this file, so
the file already contains the escape", docs/docs-conventions.md:36-38; the same
rule is restated at glossary:119-121). Several escapes are not terms at all, and
the sharpest is `job site topology`: the table requires it as the replacement for
a banned word while the same file says it is not a term yet. The others are
undefined in the file: `run state`, `mounting surface`, `road surface`,
`world frame`, `instruction grounding`, `artifact reference`,
`model-backed prediction`, `scene arrangement`.
Evidence: docs/glossary.md:1877-1879 (Proposed additions). The term is already
used as if settled in docs/simulation/scene/architecture.md:16 and :44, and the
code carries `ResidentialSiteTopology`. `run state` is used in governed prose in
two different senses: docs/policy/architecture.md:195 (the runtime's state at the
start of an inference chunk) and
docs/evaluation/features/policy-qualification/todo.md:8 (the status of a
qualification run: published/void/aborted). `mounting surface` exists only inside
another entry's `Distinct from` clause (:1113); `road surface` appears nowhere
else in the file.
Fix options:
1. Settle `job site topology` now: move it out of Proposed additions into
   Internal, with the definition already drafted there, and delete the Proposed
   additions section's only row.
2. Keep it undecided and change the `layout` row to an existing term
   ("job site arrangement" is not one either; "the named structure" alone would
   work).
Then, for the rest: add entries for `run state` (or drop it from the `state`
row and say "workflow state, channel state, or the physical mode"), `mounting
surface`, `world frame`, and `model-backed prediction`; or delete them from the
Say cells. Do not leave a banned-word replacement that a reader cannot look up.
Recommendation: option 1 for `job site topology` (it is already load-bearing in
three documents and in code), and replace `run state` with "the physical mode,
the workflow state, or the qualification run status" so the two current uses are
told apart.
Confidence: high

---

### GLOS-11 · Coined names used across the docs and inside glossary definitions have no entry

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:1551
Claim: "A named condition of the property that makes a job harder by
constraining a route, a cleaning base, or a pass."
Problem: `cleaning base`, `stay region`, `no-go region`, and `spawn candidate`
are load-bearing coined names: they appear in requirements, data models, step
contracts, and in the glossary's own definitions, yet none is in the glossary.
The glossary is supposed to be the only place such a name is coined, and a
reader who follows a link into it finds nothing. `Spawn admission` is defined
("one candidate robot spawn pose") without the `spawn candidate` it admits.
Evidence: `cleaning base` in the Job-complication definition (:1551, :1557) and
in docs/simulation/scene/features/interior-dressing/requirements.md:21, :43;
`stay region` / `no-go region` in
docs/policy/features/navigation/requirements.md:29-30, :69 and
docs/policy/architecture.md:135-138; `spawn candidate` in
docs/simulation/steps/io-contracts.md:33 and docs/simulation/steps/02-loading.md.
None appears as a heading in `docs/glossary.md`.
Fix options:
1. Add four short entries under Internal/Policy (stay region, no-go region,
   cleaning base) and one under Internal/Scene and simulation (spawn candidate),
   with `In code:` absent until the names land.
2. Declare them private to the navigation feature and reword the glossary's
   Job-complication definition to avoid `cleaning base` ("a route or a cleaning
   position").
Recommendation: option 1 for `stay region`, `no-go region`, and `cleaning base`
(they are used in acceptance prose a cleaner-adjacent reader meets) and option 1
for `spawn candidate` (it is a step input the reader must be able to look up).
Confidence: high

---

### GLOS-12 · "Elevation" carries three senses, and only two of them are named

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:813, docs/glossary.md:819
Claim: "Front elevation — The face of the house that meets the street ...
Distinct from: ... mast elevation (the angle of the mast above horizontal)."
Problem: `elevation` means (1) a building face, (2) the mast angle, (3) a height
in metres. The file coins only "front elevation" and "rear elevation", while the
openings data model uses a third face ("the front, rear, or side elevation") and
the terrain and development documents use it for height ("`1.5 m` of
elevation", `frontage_elevation_cap_m`). "mast elevation" appears only inside a
`Distinct from` clause, never as a term, though it is an actuator id and a
command field.
Evidence: docs/simulation/scene/features/openings/data-models.md:13
(`facade_id` = "the front, rear, or side elevation"); the Don't-say row permits
only "front elevation, or rear elevation" (:1831); docs/hardware/mechanism.md:22
calls the same axis "Elevation" and "mast pitch" in one row;
`ActuatorId.MAST_ELEVATION` and `MastPositionCommand.elevation_rad`
(src/robot_cleaner/simulation/environment/contracts.py:12,
contracts/control/commands.py:34); `frontage_elevation_cap_m`
(scene/model/residential/environment.py:193); "`30` degrees within `1.5 m` of
elevation" (docs/development-context.md:91).
Fix options:
1. Add entries: **Side elevation** (the third face), **Mast elevation** (the
   angle; or decide that "mast pitch" is the term and `MAST_ELEVATION` is a
   rename), and use "rise" or "height" for the metres sense in prose.
2. Broaden the `facade` Say cell to "front, rear, or side elevation" and leave
   the other senses as ordinary English.
Recommendation: option 1. The third face is already in a data model, and the
mast axis is a control degree of freedom, so neither is ordinary English.
Confidence: medium

---

### GLOS-13 · One enum is both "Window status" and the pane status

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:464
Claim: "### Window status — The status of one window inside a job, as a person
reads it on a checklist. ... `In code:` `PaneJobStatus`, `contracts/jobs/job.py`."
Problem: the same type is the pane's status as well as the window's, and the
glossary coins only the window one. The job summary stores
`pane_statuses: dict[str, PaneJobStatus]` and
`window_statuses: dict[str, PaneJobStatus]`, and the window status is *derived*
from the pane statuses by a six-step rule. So there are two concepts with one
name in code and one term in the glossary, and the entry's heading says "window"
while its `In code:` note says `Pane...`.
Evidence: src/robot_cleaner/contracts/jobs/job.py:87-88;
src/robot_cleaner/orchestration/jobs/sequencing.py:23;
docs/policy/features/window-order/data-models.md:49-50 and the derivation
invariant at :87-94. Enum values themselves match (verified member by member).
Fix options:
1. Rename the heading to **Pane status** (the value the code stores), and add a
   **Window status** entry describing the derived roll-up, linking to the
   derivation rule instead of repeating it.
2. Keep the heading and add a "Pane status" entry, accepting that two headings
   list the same seven values.
Recommendation: option 1. It matches the type name, gives the derived concept
its own word, and keeps the values in one place (the `Distinct from` line of the
new Window status entry points at Pane status).
Confidence: high

---

### GLOS-14 · "Episode trace" is called hash-chained, which its data model cannot express

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:1468
Claim: "The append-only trace of one episode, kept as locked hash-chained entries
and replayable to the same digests."
Problem: `RawTraceRecord` has `identity`, `sequence_id`, `simulation_time_s`, and
five content references. Nothing links one entry to the hash of the previous
one; `RawTrace.digest` is one sha256 over the whole trace. So "hash-chained" is
either a claim about a property nobody can check (content references are hashes,
but nothing chains them) or an unimplemented design. Four other documents repeat
the claim, and no `todo.md` row owns it.
Evidence: src/robot_cleaner/evaluation/evidence/trace.py:24-36 (`RawTraceRecord`
fields) and :77-85 (`digest` over the whole model);
docs/evaluation/features/job-records/requirements.md:17;
docs/evaluation/features/job-records/README.md:12;
docs/evaluation/architecture.md:94; the owning data model says only
"append-only ... replayable to the same digests"
(docs/evaluation/features/job-records/data-models.md:24-25).
Fix options:
1. Drop "hash-chained" here and in the four other places, and say "append-only,
   content-addressed, and replayable to the same digest" - which the data model
   supports today.
2. Add `previous_digest` to `RawTraceRecord` in the job-records data model, add
   the invariant, and leave the prose alone.
Recommendation: option 1 unless tamper evidence is a requirement; if it is,
option 2 plus a row in docs/evaluation/todo.md (or the job-records todo), so the
claim and the shape move together.
Confidence: medium

---

### GLOS-15 · "Scene manifest" points at a file reference, not the typed request it defines

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: OPEN
Where: docs/glossary.md:591
Claim: "The typed request that selects one scene and everything needed to
reproduce it: seed, profile, generator revision, asset catalogue revision,
terrain, simulator backend revision, sensor rig, robot revision, and job
revision. ... `In code:` `EnvironmentArtifactBundle.neutral_manifest`."
Problem: `neutral_manifest` is an `ArtifactReference` - an id, a location, and a
sha256 - so the pointer proves that a file is named, not that the typed request
exists. The described fields (seed, profile, revisions) live on
`EnvironmentFactoryRequest` + `EnvironmentRevisionBundle`, which the loading
stage's `io-contracts` names as its input. A reader following the note finds
three strings, not a manifest.
Evidence: src/robot_cleaner/simulation/environment/factory.py:38-45
(`ArtifactReference`), :59 (`neutral_manifest: ArtifactReference`), :77-88
(`EnvironmentRevisionBundle` with the eight revisions the entry lists), :92-104
(`EnvironmentFactoryRequest` with `simulation_seed`, `artifacts`, `revisions`);
docs/simulation/steps/io-contracts.md:12 names `EnvironmentFactoryRequest` as the
loading-stage input.
Fix options:
1. Define the manifest as the recorded document (which is what step 01 writes)
   and keep the pointer, adding that it is addressed as an `ArtifactReference`.
2. Define it as the typed request and point at `EnvironmentFactoryRequest`, with
   a `Distinct from` line that separates it from the manifest file.
Recommendation: option 1. The field list in the entry describes the file's
content, the file is what travels with the OpenUSD stage, and the request is a
different term (the loading stage's input).
Confidence: medium

---

## Simulation core

### SIM-1 · The ground-authority invariant names a declaration no data model has

*Area: [Simulation core](document/epics/simulation.md)*

Class: RESOLVED
Resolution (2026-11-01): the declaration exists and is the only authority.
`SceneObject.terrain_region: bool` is the field, the terrain data model declares
it the single authority, and `assembly/terrain_membership.py` derives the set;
the old `O1`/`O5`/`O6` id constants and the Genesis loader that consumed them
are gone. Landed in `89190d28`. Residual: `features/terrain/todo.md` and
`simulation/todo.md` still describe the pre-change mechanism.
Where: docs/simulation/steps/io-contracts.md:46-49
Claim: "The scene object declares its terrain-region membership, and the
exporter, the physics builder, the loader, and the validator read that
declaration, so no two builders can alias a different set."
Problem: There is no terrain-region field on `SceneObject` or
`ResidentialSceneSpec`, and no data model in this area document one. Membership
is expressed only by milestone-scoped hardcoded id sets in the OpenUSD exporter,
which the loader imports. So the invariant's promise — one declaration that four
readers share — has no home, and two builders already alias different sets: the
Genesis loader aliases `O6_TERRAIN_BOUND_SURFACE_IDS`, the benchmark builder
aliases nothing, which is the "lips" failure in the benchmark and the reason
`docs/simulation/todo.md:12` says "build it from the terrain-region
declaration". That todo action cannot be executed until the declaration is
coined.
Evidence: `SceneObject` fields (`src/robot_cleaner/scene/model/residential/environment.py:504-521`)
have no region field; `rg terrain_region src/` returns nothing;
`O5_TERRAIN_BOUND_SURFACE_IDS` and `O6_TERRAIN_BOUND_SURFACE_IDS` are frozensets
in `simulation/openusd/{front_garden_access,backyard_access}.py`;
`simulation/genesis/environment/loading.py:195,319,494` intersect the hardcoded
`O6_` set; `scripts/benchmarks/mujoco/residential_scene.py:72-99` maps every
object to a body.
Fix (options):
(a) coin the field — e.g. `SceneObject.terrain_region: TerrainRegionId | None`,
publish it in the scene feature's `data-models.md`, and delete the milestone
frozensets; then the todo row and the benchmark builder become implementable;
(b) restate the invariant as "the generator's terrain-region id set is published
by the specification" and name that model, if the owner does not want a
per-object field.
Recommendation: (a). The invariant is the epic's core ground claim and the
benchmark already shows two builders disagreeing, which is exactly what it says
cannot happen.
Confidence: high

---

### SIM-9 · ADR 06 is neither implemented nor tracked, and ADR 07 has since made its premise false

*Area: [Simulation core](document/epics/simulation.md)*

Class: RESOLVED
Resolution (2026-11-01): the decision is implemented and its premise is gone.
The sidecar fields are `entity_name`/`entity_locator`, validated against
`backend.entity:{semantic_id}`, with no aliases, and the Genesis loader that
consumed the locator is deleted. Landed in `a02b0af1` and `e799fbad`.
Where: docs/simulation/ADR.md:102-113
Claim: "the sidecar fields `genesis_entity_name` and `genesis_locator` become
`entity_name` and `entity_locator`, without aliases."
Problem: The decision is not implemented and no ledger row owns it. The sidecar
model still declares `genesis_entity_name` and `genesis_locator`, and still
validates that the locator equals `genesis.entity:<semantic id>`. Meanwhile
ADR 06's **Why** — "the sidecar describes the rendering scene, not the
simulator" — was overtaken by ADR 07 and by the loader, which uses
`entry.genesis_locator` as the runtime locator. So the field now *is* a
simulator locator, and the rename may be the wrong decision rather than
unfinished work. Every other unimplemented decision in this area (03, 08, 10)
has an owning todo row; 06 has none.
Evidence: `simulation/evaluation/artifact_contracts.py:32-61` (fields and
validator); `genesis/geometry/loading.py:128`;
`genesis/environment/loading.py:543`; `genesis/geometry/parity.py:95-96,400-417`;
`rg -n "entity_name" docs --glob '*todo*'` returns nothing.
Fix (options):
(a) keep the decision: rename the two fields through the sidecar model, exporter,
parity, loader, and tests, and add a row to `docs/simulation/steps/todo.md`
naming those files;
(b) supersede ADR 06 in place (date added, no deletion) on the ground that ADR 07
made the sidecar the load-time semantic mapping, so a simulator-named locator is
honest, and add no rename work.
Recommendation: (b) first, because it is free and it removes a decision that no
longer matches the design; choose (a) only if the owner still wants the sidecar
free of backend names before a second backend exists.
Confidence: high (that it is unimplemented and untracked); medium (on which
resolution the owner wants)

---

### SIM-11 · Genesis removal deletes the canonical URDF the MuJoCo backend loads

*Area: [Simulation core](document/epics/simulation.md)*

Class: RESOLVED
Resolution (2026-11-01): the canonical URDF is no longer under the Genesis
package. It lives at `simulation/hardware_definition/p0_robot.urdf`, is the only
URDF in the tree, is loaded by the MuJoCo backend, and the Genesis package is
deleted. Moved in `d2c3ec1f` (2026-10-31) and completed by `e799fbad`.
Where: docs/simulation/backend-mujoco.md:133-134 (and docs/simulation/todo.md:10)
Claim: "**Genesis removal.** Delete the adapter, its tests, its dependency, and
the scripts that only serve it."
Problem: The canonical robot description is
`src/robot_cleaner/simulation/genesis/assets/p0_robot.urdf` — inside the package
this step deletes. The MuJoCo backend loads exactly that file (ADR 03), the
benchmark hardcodes that path, and `hardware-definition/file-trees.md` owns the
file at that path. Nothing in the migration order or the ledger says the asset
directory is preserved or moved before step 6, so the removal step, taken
literally, leaves the P0 backend with no robot. The only row that mentions the
path is a naming rename blocked on the (unfinished) rename map, not a removal
precondition.
Evidence: `find` shows the single `p0_robot.urdf` there;
`backend-mujoco.md:16-24`; `ADR.md:49-53`;
`scripts/benchmarks/mujoco/synthetic_scene.py:20`;
`docs/simulation/hardware-definition/file-trees.md:7`;
`docs/todo/implementation-naming.md:18`.
Fix (options):
(a) add a row "The robot description" to `docs/simulation/todo.md` that moves
`p0_robot.urdf` (and any shared assets) to a backend-neutral path such as
`src/robot_cleaner/simulation/robot/description/` and updates the backend,
benchmark, hardware `file-trees.md`, and the rename map — with `Blocks: Genesis
removal`;
(b) delete only `simulation/genesis/{environment,runtime,geometry}` and keep
`genesis/assets/` — cheapest, but leaves a Genesis-named package in the tree
after Genesis is gone.
Recommendation: (a), and make it a `Blocks` cell on the Genesis-removal row so
the order cannot be run in the wrong sequence.
Confidence: high

---

### SIM-12 · The epic's published entry point has no name

*Area: [Simulation core](document/epics/simulation.md)*

Class: OPEN
Where: docs/simulation/simulation-loop/README.md:73-78
Claim: "One entry point, published by the simulation epic and called by
[the evaluation harness] once per manifest. A demo or a verification script
calls the same entry point; it does not copy the loop."
Problem: The section names neither a function nor a module, and neither does the
ledger row that builds it. The evaluation architecture defers to the same
unnamed thing ("it calls the simulation loop once per manifest with the frozen
candidate"), so the one published function of the epic — the one another epic
imports — cannot be written against, indexed in a `contract.md`, or counted by
the import rule. The docs conventions require a feature's published functions to
be named in its own documents before the code exists.
Evidence: `simulation-loop/README.md:73-78`; `docs/simulation/todo.md:14`
(no identifier); `docs/evaluation/architecture.md:88-93`.
Fix (options):
(a) coin it now: name one function and one module, e.g.
`run_episode(request: EpisodeRequest) -> EpisodeRecord` in
`src/robot_cleaner/simulation/simulation_loop.py`, add both to the glossary's
entry-point list, and use the name in this section, the todo row, and the
evaluation architecture;
(b) leave the name to the implementation — rejected by the conventions, and it
leaves `EpisodeRequest`/`EpisodeRecord` (also unnamed) to be invented at the
same time.
Recommendation: (a); the loop is the epic's only cross-epic entry point, so its
signature is exactly the thing another epic needs first.
Confidence: high

---

### SIM-13 · The planned loading test path mirrors nothing, and the tier it names is unsettled

*Area: [Simulation core](document/epics/simulation.md)*

Class: OPEN
Progress (2026-11-01): the tier is settled — `testing.md` now has a `mujoco`
tier, and `02-loading.md` says the load is exercised by the MuJoCo tier and the
environment-generation factory tests (commit `e799fbad`). Remaining: the four
planned paths still point at the flat tier root
`tests/environment_generation/test_residential_load.py` instead of the mirrored
source path.
Where: docs/simulation/steps/testing/02-loading.md:8-11 (also :114, :139, :173)
Claim: "the test module is planned and will live at
`tests/environment_generation/test_residential_load.py`, because it builds a
real scene and therefore belongs to the environment-generation tier."
Problem: The tier is argued for; the path is not. Below the tier segment the
path must mirror `src/robot_cleaner/`, so a test of the loading stage belongs
under `.../simulation/...`, not at the tier root. The named path also predates
the decision the todo takes elsewhere — "add a `tests/mujoco/` tier" — which
would move this test again. Four Planned references use the flat path, so the
test cannot be created without first deciding where it goes.
Evidence: `docs/docs-conventions.md:79-90` ("Below it the path is the source path
with `src/robot_cleaner/` dropped"); `docs/general-architecture/testing.md:24-27`;
`docs/simulation/todo.md:7` ("a `tests/mujoco/` tier").
Fix (options):
(a) keep the environment-generation tier and enumerate the mirrored path, e.g.
`tests/environment_generation/simulation/environment/test_residential_load.py`
(the module under test is `simulation/.../environment/loading.py`);
(b) add the MuJoCo tier to `docs/general-architecture/testing.md` first, then
write the path under it, e.g. `tests/mujoco/simulation/environment/test_loading.py`.
Recommendation: (b) if the MuJoCo tier is still intended, because writing the
test at (a) and moving it one batch later is the cost the mirror rule exists to
avoid; otherwise (a) and drop `tests/mujoco/` from the todo row.
Confidence: medium

---

### SIM-14 · The benchmark record carries later measurements and cannot be rerun for three of its tables

*Area: [Simulation core](document/epics/simulation.md)*

Class: OPEN
Where: docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md:198 (also
:229-232, :99-123, :319-325)
Claim: "Re-run on 2026-10-31 to answer whether the real scene's ground was a set
of boxes rather than the terrain" / "Every invocation prints its report as JSON
to standard output."
Problem: Two problems with reproducibility, which is this record's whole job.
(1) The file is named for 2026-10-29, but it contains measurements taken on
2026-10-31 and a re-inspection that changed a conclusion. The date in the name
is what fixes the hardware and package revision, so a later measurement inside it
inherits the wrong one.
(2) Three result tables have no runnable command: the "4 processes in parallel"
row (no launcher is shown), the heavy synthetic row (the commands pass no
`--prims/--meshes/--mesh-verts`), and the whole "What the ground costs" ablation
(`residential_scene.py` has no flag to remove ground slabs, resample the height
field, or swap in a plane, so it cannot be reproduced from this record at all).
(3) The Records section says the JSON reports were not committed, so the numbers
cannot be re-derived from stored output either.
Evidence: benchmark `## Commands` (`synthetic_scene.py` flags at
`scripts/benchmarks/mujoco/synthetic_scene.py:455-473`;
`residential_scene.py:231-245` has `--profile/--seed/--pane/--elevation/--press/
--timestep/--seconds/--json/--video`, no ablation flag); `rg "slab|resample"
scripts/benchmarks/mujoco/residential_scene.py` returns nothing.
Fix (options):
(a) split the 2026-10-31 work into
`experiments/2026-10-31-mujoco-ground-cost.md` (new record, its own hardware and
revision block), leaving the 2026-10-29 record to its own run;
(b) rename this file to 2026-10-31 and re-date the Genesis baseline — rejected,
because the contact numbers were not re-run;
and in either case add the missing commands and commit the JSON reports under
`artifacts/` (or state the exact ad-hoc edits the ablations used, so the table
can be rebuilt).
Recommendation: (a) plus committed reports; a measured table with no command and
no stored output is a claim, not an experiment.
Confidence: high

---

---

## Scene

### SCN-3 · ENV-013's default frontage is specified as one mechanism and built as another, and no ledger records it

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: docs/simulation/scene/features/terrain/requirements.md:16 (also docs/prd.md:285, docs/simulation/scene/reference/procedural-environments/terrain-and-stability-requirements.md:100-106)
Claim: “the offset sampled from a zero-centred truncated normal of `sigma = 0.5 m` bounded to `[-1.5 m, +1.5 m]`, and the two datums blended by the quintic smoothstep `s(t) = 6t^5 - 15t^4 + 10t^3`”
Problem: The built generator has no `signed_house_offset` sample at all. It
samples a **grade in degrees** from `gauss(0.0, 10.0)` clamped to ±30° and
quantised to `0.1°`, derives the rise as `tan(grade) × run`, then caps the
absolute rise at `1.5 m`; the only datum blend is a **cubic** smoothstep
`t²(3−2t)` over a `1.5 m` band. They are not the same function, and ENV-013 is
P0. No acceptance in terrain/testing.md
tests the distribution (the E2E asks for one scene at 3°, the rest check the
cap and support). Nothing in `docs/simulation/scene/todo.md` or
`docs/simulation/scene/features/terrain/todo.md` records the divergence, so an
owner reading the requirement believes a mechanism exists that does not.
Evidence: `…/generation/site/terrain.py:88-104` (`sample_frontage_grade_deg`,
`gauss(0.0, 10.0)`), `:186-210` (`tan(grade) × run`, `copysign(min(...), 1.5)`);
`src/robot_cleaner/simulation/genesis/environment/terrain/residential.py:362-366`
(`transition²·(3−2·transition)`); `rg 'quintic|signed_house_offset|sigma' src/`
returns nothing.
Fix (options):
- **A (recommended):** amend ENV-013 and terrain requirement 16 to the built
  mechanism — a seeded grade from `gauss(0, 10°)` bounded to ±30°, rise
  `tan(grade)·run` capped at `1.5 m`, cubic smoothstep across the `1.5 m`
  blending band — and add a `scene ADR` entry, because the 1,000 preregistered
  manifests and the frozen corpus encode today's sampler.
- **B:** change `sample_frontage_grade_deg` to sample a metre offset
  (`sigma 0.5`, bounds ±1.5) and swap the blend for the quintic, then regenerate
  the corpus and re-baseline the digests.
Either way, add the terrain acceptance that proves the chosen distribution
(mean/variance and support over N seeds), so ENV-013's clause has a test.
Confidence: high (facts), medium (which option the owner wants)

### SCN-6 · Five modules are named as owned by two to five features at once

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Progress (2026-11-01): two of the five overlaps are gone. `features.py` was
split into `house_structure/projected_entries.py` and
`glazing/projected_glazing.py`, and the monolithic `environment.py` was split
per feature (commits `b53f22ea`, `d2c3ec1f`). Remaining multi-owner modules:
`infrastructure/topology.py` (house-structure and street-base),
`features/terrain/terrain.py` (terrain and street-base), and
`simulation/scene/models.py` (house-structure and interior-dressing); several
`infrastructure/*` modules are `## Shared` everywhere and owned nowhere.
Where: docs/simulation/scene/features/house-structure/file-trees.md:9 and docs/simulation/scene/features/glazing/file-trees.md:9 (both `architecture/features.py`)
Claim: “`…/generation/architecture/features.py` — projected entries, bays, conservatory, and dormer geometry.” / “`…/generation/architecture/features.py` — bays, corner windows, dormers, clerestories, and conservatory glazing.”
Problem: `file-trees.md` answers “if I change this file, whose document must I
update”. Five modules have more than one owner across the ten scene features:
`scene/model/residential/environment.py` (terrain, house-structure, glazing,
interior-dressing, vegetation), `topology.py` (house-structure, street-base),
`architecture/features.py` (house-structure, glazing), `site/terrain.py`
(terrain, street-base), `site/side_gates.py` (backyard, front-garden). The
descriptions also overlap (`features.py` is “projected entries, bays,
conservatory, dormer” in one and “bays, corner windows, dormers, clerestories,
conservatory glazing” in the other), so the split is not even stated. This is the
“one fact, one home” rule: two owners means neither owns the change.
Evidence: scripted parse of every `## Owned` block under
`docs/simulation/scene/features/*/file-trees.md` (it returns exactly these five
modules and no others); `wc -l src/robot_cleaner/scene/model/residential/environment.py`
= 841 lines.
Fix (options):
- **A (recommended):** one `## Owned` entry per module — `features.py` → glazing
  (bays/dormers/clerestories), house-structure lists it under `## Shared` and
  names the functions it calls; `terrain.py` → terrain, street-base lists it
  under `## Shared`; `topology.py` → house-structure, street-base keeps its
  width fields under `## Consumes`; `side_gates.py` → front-garden. Split
  `environment.py` by family (`terrain.py`, `structure.py`, `glazing.py`,
  `interior.py`, `vegetation.py`) so each feature owns one module, or declare
  house-structure the sole owner and let the rest consume it through
  `scene/model/residential/__init__.py`.
- **B:** keep the current files and add an explicit “jointly owned, changes land
  in X's file-trees” line; rejected by the conventions' one-owner rule but
  honest if the restructure is deferred.
Confidence: high (overlap), medium (preferred split)

### SCN-7 · Two classes named `ElevationBand`; the documented invariant holds for only one

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: docs/simulation/scene/features/terrain/data-models.md:62-65
Claim: “`ElevationBand` — An inclusive vertical extent in metres (`minimum_z_m`, `maximum_z_m`) used by terrain and region placement. A reversed band is refused.”
Problem: There are two models under one name. `scene/model/geometry.py:195`
validates order and raises `REVERSED_ELEVATION_BAND`; the one a region actually
carries, `scene/model/residential/regions.py:58`, has no order validator (it has
`overlaps`), and `garden.py` uses it for every `ResidentialRegion`. So
`minimum_z_m=1.0, maximum_z_m=0.0` is refused in geometry tests and accepted on
the garden path, while the terrain document, the terrain file-trees and
house-structure/testing.md (“reverse an elevation band … refuses the scene”)
assert the opposite. The doc names only the validating copy.
Evidence: `src/robot_cleaner/scene/model/geometry.py:195-211`;
`src/robot_cleaner/scene/model/residential/regions.py:58-70`;
`src/robot_cleaner/simulation/environment/residential/generation/site/garden.py:19,125`;
`tests/general/scene/test_residential_region_tree.py:12,41` (imports the
regions copy); `tests/environment_generation/test_scene_geometry_kernel.py:272`
(expects the geometry copy to refuse).
Fix (options):
- **A (recommended):** delete the `regions.py` class and import
  `ElevationBand` from `scene/model/geometry.py`; then the invariant is true on
  every path and the file-trees entry stays correct.
- **B:** add the same validator to `regions.py`; keeps two shapes under one name,
  which the conventions call a defect even when both validate.
- **C:** document both copies and state which one each consumer uses; truthful
  but leaves the one-name-two-shapes trap.
Confidence: high

### SCN-10 · The terrain E2E cannot be run as written

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Progress (2026-11-01): `4bb025da` added the central integration test
(`test_graded_height_map_carries_the_house_pad_and_never_buries_it`), and
`e799fbad` made the file admit that the deleted render entry point has no
replacement. Remaining: the `Verify` step still claims the corpus manifest holds
a height-map digest that no field carries, and no test counts one ground entity
per scene.
Where: docs/simulation/scene/features/terrain/testing.md:11-35
Claim: “The manifest is written by `scripts/environment/generate_neutral_corpus.py` … Then count the ground entities the backend created and read the realised road and house-pad heights back from the loaded scene.”
Problem: The setup artifact is unused and the verify step has no entry point.
`render_final_scene.py` builds its own spec through
`materialize_o1_runtime_specification(seed, profile, grade)` and returns only
the render path; it counts no entities and returns no datum. Nothing in `tests/`
asserts exactly one ground entity or the realised datums (ENV-013's central
claim), and the test list names no file. The same section's Setup asserts the
manifest “carries the digest of its `HeightFieldTerrain`”, but no model has a
height-map digest field: `ResidentialSceneSpec`, `EnvironmentArtifactBundle`,
and `SynthesisCorpusReport` carry only whole-scene digests.
Evidence: `scripts/qualification/render_final_scene.py:40-60` (returns a path via
`print(result)`); `src/robot_cleaner/simulation/genesis/environment/review/final_scene.py:75-114`;
`rg 'ground' tests -g '*.py'` (no ground-entity count);
`src/robot_cleaner/evaluation/data/synthesis_corpus.py:115` (`manifest_digest`
only); `development-context.md:53` claims “one height map and one ground entity
per scene” as proven.
Fix (options):
- **A (recommended):** replace the Exercise with a factory-load test under
  `tests/simulation/environment/` that loads the generated stage, asserts one
  terrain entity, and compares `house.foundation.plinth` / `site.road` heights
  with `frontage_road_surface_height_m` / `frontage_house_pad_datum_y_m`; drop
  the unused corpus setup and the height-map-digest sentence.
- **B:** mark the test Planned and add the missing acceptance as a scene todo
  row, so the epic close does not cite an untested clause.
Confidence: high

### SCN-11 · The street-base E2E claims more than the named test asserts

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: docs/simulation/scene/features/street-base/testing.md:21-23
Claim: “The exported OpenUSD stage contains the road, footpath, kerb, verge, entrance path, and foundation with their stable semantic ids, and the entrance path meets the footpath at the recorded anchor.”
Problem: The named test asserts `site.road`, `site.kerb`, `site.footpath`,
`terrain.driveway`, `site.drain.frontage`, `house.foundation.plinth` and that
every sidecar prim resolves; it never asserts `site.verge`, and it never reads
the anchor join. So the test proves the export contains members, not that the
entrance path meets the footpath — the claim the E2E is named after. The
`ENV-002` anchor is also loose: the test proves access continuity, not the
two-window/four-pane nominal job ENV-002 defines.
Evidence: `tests/environment_generation/test_street_base_stage.py:16-41`.
Fix (options):
- **A (recommended):** add the missing assertions (verge id in the sidecar; the
  entrance-path and footpath anchors resolve to one connection in
  `compiled joins`) so the test matches the claim, and re-anchor the E2E to
  `ENV-013`/`ENV-001` with ENV-002 named only where the pane counts are checked.
- **B:** narrow the Verify text to what the test asserts and record the anchor
  join as a separate Planned test.
Confidence: high

### SCN-12 · `StreetContextVariant` has no declared producer and sits under `## Models`

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: docs/simulation/scene/features/street-base/data-models.md:30
Claim: “### `StreetContextVariant` — The reviewed street arrangement used by the neighbourhood context: `DUBLIN_CLOSE`, …”
Problem: This is a `StrEnum`, so it belongs under `## Enums`, and its producer is
not street-base: it is declared in `scene/model/residential/topology.py`, a file
that street-base's *and* house-structure's file-trees both claim. house-structure
owns `ResidentialSiteTopology` from the same module but never declares
`StreetContextVariant`, and street-base's README `## Consumes` table does not
list it either. The result is a consumed model with two would-be producers and no
producer document, against “a data model has one producer”.
Evidence: `src/robot_cleaner/scene/model/residential/topology.py:22-32`;
`docs/simulation/scene/features/house-structure/data-models.md:5-20` (no
`StreetContextVariant`); `…/street-base/README.md:25-31` (Consumes table);
`…/generation/site/context_property.py:17` (consumer).
Fix (options):
- **A (recommended):** declare `StreetContextVariant` in
  house-structure/data-models.md (producer, under `## Enums`), and in
  street-base move the entry from `## Models` to `## Consumes` with a link to
  house-structure. Pick one owner for `topology.py` (SCN-6).
- **B:** move the enum into a street-base module and list it under `## Enums`;
  then street-base owns it and house-structure consumes it.
Confidence: high

### SCN-14 · An 8.4 GiB memory measurement with no experiment record

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: docs/simulation/scene/README.md:61
Claim: “The run peaks at `8,790,368 KiB`, so the policy qualification runner is sized for `10 GiB`, which is separate from the ordinary CI budget.”
Problem: The number is a measurement, and no experiment record, artifact path, or
report field carries it. `rg 8790368` finds only this line; the checked-in budget
is `maximum_peak_rss_kib: 10485760` (`config/procedural-environments/m8-final-performance-budget-v1.json:7`),
so the sizing decision is checkable but not the “peaks at” claim. The conventions
put a measurement in a dated `experiments/` record and let the decision link to
it; a raw number in the close-when section will silently rot on the next run.
Evidence: repo-wide `rg 8790368` (one hit, this line); `docs/simulation/experiments/`
holds only the MuJoCo benchmark; `docs/evaluation/experiments/` is empty except
its README.
Fix (options):
- **A (recommended):** add
  `docs/simulation/scene/experiments/<YYYY-MM-DD>-m8-qualification-memory.md`
  with the command, corpus revision, machine, peak RSS, and the artifact paths,
  then replace the sentence with the budget and a link to that record.
- **B:** delete the peak figure and state only the checked-in `10 GiB` budget,
  which is what the runner actually enforces.
Confidence: high (no source), medium (A vs B)

---

## Content features


Scope: `docs/simulation/scene/features/{backyard,front-garden,interior-dressing,vegetation,imported-assets}/`.
Cross-checked against `src/robot_cleaner/simulation/environment/residential/`,
`src/robot_cleaner/scene/`, `config/procedural-environments/`, `config/assets/`,
`tests/environment_generation/`, `scripts/assets/`, `docs/prd.md` ENV-001..013,
`docs/infrastructure/assets.md`, and `docs/development-context.md`.

---

### SCX-2 · Front-garden edge-height requirement contradicts the palette and its own test

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/front-garden/requirements.md:18`
Claim: "Job site edge heights stay inside their family range: `0.85` to `1.20 m`
for a low wall, `1.10` to `1.65 m` for a mixed timber fence, `1.25` to `1.80 m`
for a hedge, and `1.45` to `1.90 m` for side masonry."
Problem: Three of the four ranges name families the pipeline does not have, and
the low-wall range is contradicted by the code and by the feature's own test.
`FrontagePalette` has five styles with `boundary_height_range_m`: Dublin iron
terrace `(0.36, 0.52)`, Irish low wall `(0.55, 0.90)`, Tralee rendered drive
`(0.62, 0.84)`, Tralee timber garden `(0.55, 0.76)`, Dublin high wall
`(1.45, 1.80)`; only "side masonry" matches (it is hard-coded `1.45`–`1.90`).
There is no timber-fence range and no hedge range in the frontage compiler —
hedges are built by the vegetation feature. The requirement cannot be verified
against any artifact.
Evidence: `frontage_layout.py:60-104`, `frontage_layout.py:178-179`;
`tests/environment_generation/test_front_garden_access.py:178-198` asserts
front-wall `0.55`–`0.90` and side walls `1.45`–`1.90`.
Fix options:
1. Restate the requirement as the five `FrontageStyle` ranges (one row per
   style) and delete the fence/hedge rows; no code change.
2. Keep the four typology families as the requirement and extend
   `FrontagePalette`/`FrontageStyle` to express them, then update the test.
Recommendation: option 1 for the low-wall and side rows; if the owner wants
fence and hedge families, add them to the palette (option 2) because
`FrontagePalette` is the only place compatible axes are declared today. Either
way, fix the `0.85`–`1.20` low wall, which no created geometry satisfies.
Confidence: high

---

### SCX-3 · Vegetation requires 1.8 m of passage width that the scene intentionally does not have

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/vegetation/requirements.md:22`
Claim: "A side passage keeps at least `1.8 m` of clear width beside every hedge
proxy, including beside a passage protrusion."
Problem: The generator creates side passages from the measured house-to-lot
clearance with a floor of `0.08 m`, deliberately caps one seeded variant at
`1.25 m`, and records narrow or blocked passages as valid outcomes
(`REVERSE_ONLY`, `NO_TURNAROUND`). `development-context.md` treats `0.8 m` side
access as a hypothesis. No reachable hedge can leave `1.8 m` in those scenes, so
the requirement contradicts both delivered geometry and the backyard and
front-garden acceptance that *require* narrow passages.
Evidence: `backyard.py:188-208` (`max(measured_clearance_m, 0.08)`,
`min(natural_width_m, 1.25)`), `access_plan.py:635-638`
(`passage_width_m < 1.05`, `< 1.55`), `test_front_garden_access.py:163`
(asserts a `1.25 m` passage), `development-context.md:83`.
Fix options:
1. Reword to a relative rule: the hedge proxy leaves the recorded passage
   clearance (or `1.8 m` where the passage is that wide), and a hedge never
   reduces the clearance selected for the route.
2. Keep `1.8 m` and make it a profile constraint that excludes narrow-passage
   scenes from carrying neighbour-edge hedges; requires a new profile axis.
Recommendation: option 1. A fixed `1.8 m` cannot coexist with the narrow-access
quota in ENV-005/ENV-011.
Confidence: high

---

### SCX-4 · Acceptance covers 21 scenarios for 67 requirements; named requirements have none

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/front-garden/requirements.md:18` (example)
Claim: "Job site edge heights stay inside their family range…" and 66 other
requirement rows.
Problem: Across the five features there are 67 `ENV`-anchored requirement rows
and 21 `###` acceptance scenarios (backyard 13/5, front-garden 16/4,
interior-dressing 12/4, vegetation 12/4, imported-assets 14/4). Several
owner-visible rows have no acceptance at all, for example:
front-garden edge heights (line 18), ironwork termination (line 24), dynamic
plants/planters (line 27); backyard tap/hose-source anchor (line 22) and rear
lot edge (line 23); vegetation hedge cap (line 21) and root-area exclusions
(line 23); interior-dressing bathroom privacy (line 24) and seed
reproducibility (line 22); imported-assets material-catalogue coverage (line 54)
and review-derivative sizes (line 56). A requirement with no acceptance cannot
be reviewed or closed.
Evidence: counted table rows and `###` headings in each `requirements.md`;
acceptance headings listed above have no matching scenario.
Fix options:
1. Add one acceptance scenario per uncovered row (46 rows), naming the test or
   verification in `testing.md`.
2. Split each `requirements.md` into outcome rows (each with acceptance) and
   construction detail moved to `data-models.md` invariants.
Recommendation: option 2 for construction detail such as rails, tiling, and
derivative sizes; option 1 for the owner-visible rows listed above. The
conventions already say acceptance is concrete scenarios, so a 67/21 ratio is
not a "small gap".
Confidence: high

---

### SCX-6 · Most `testing.md` sections are manual render reviews, not the CI tests the file is defined to hold

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/backyard/testing.md:37` and
`interior-dressing/testing.md:40` (examples; 15 of 20 sections across the five)
Claim: "### Rear work leaves the job when the route cannot exist" / "### Every
interior member is kinematic and collision-free" — sections with no named test,
module, or script.
Problem: `testing.md` is defined as "software tests that run in CI" with `###`
one test. Five sections name a test module or command; the other fifteen are
prose procedures that say "read the render", "read the runtime entity types", or
name nothing runnable. Two of them ("Rear work leaves the job", interior
"Every interior member is kinematic") have no implementation at all, and no
`Planned` marker, so the file implies a test that does not exist. Meanwhile
executable tests for the same acceptance exist and are not named
(`test_backyard_access.py` has nine tests, `test_interior_background.py` has
seven), so the contract is both over- and under-stated.
Evidence: 20 `###` headings across the five files; only six name a path.
`backyard/testing.md:37-54` has no test or code path; no generator or test
filters rear windows out of `required_pane_ids` (`generation.py:1159-1185`).
Fix options:
1. Add `verification.md` to the scene features, move the render-and-read cases
   there, and make `testing.md` name only the existing
   `tests/environment_generation/...` modules. This requires retracting the
   blanket sentence in `docs/simulation/scene/todo.md:7` ("A scene feature has
   no `verification.md`").
2. Keep the cases in `testing.md` and name each one's test module, marking the
   unbuilt ones `Planned`.
Recommendation: option 1 plus naming the existing modules. Option 2 leaves
manual review inside a machine-checked file, which the conventions forbid.
Confidence: high

---

### SCX-7 · Backyard data-models names four semantic ids the generator never emits

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/backyard/data-models.md:59` and `:61`
Claim: "`rear.shed`, `rear.greenhouse`, `garden.pergola`" and
"`garden.clothesline`, `garden.storage`, `garden.compost`".
Problem: `backyard.py` emits `rear.pergola`, `rear.clothesline`,
`rear.storage-box`, and `rear.compost-bin`. A manifest, query, or review colour
rule written from the data model will not match the created object. The
mismatch also silently degrades the review: the O6 colour map tests for exactly
the four documented `garden.*` ids, so those branches are dead and pergola,
clothesline, storage, and compost render with the default material colour. The
data model is the declared source of truth for these ids, so the direction has
to be chosen once instead of patched on one side.
Evidence: `rg -o` over `backyard.py` returns `rear.pergola.post.*`,
`rear.clothesline.post.*`, `rear.storage-box`, `rear.compost-bin`;
`review/backyard_access.py:337-349` colour-maps `garden.pergola`,
`garden.storage`, `garden.compost`, `garden.clothesline`, none of which reach
it.
Fix options:
1. Rename the four generator ids to the documented `garden.*` names, update
   tests, manifests, and the review colour map; keeps `data-models.md`
   authoritative but changes produced semantic ids and invalidates earlier O6
   reviews.
2. Change `data-models.md` to the shipped ids and fix the dead branches in
   `review/backyard_access.py:337-349`:
   old: `` | `rear.shed`, `rear.greenhouse`, `garden.pergola` | … ``
   new: `` | `rear.shed`, `rear.greenhouse`, `rear.pergola` | … ``
   old: `` | `garden.clothesline`, `garden.storage`, `garden.compost` | … ``
   new: `` | `rear.clothesline`, `rear.storage-box`, `rear.compost-bin` | … ``
Recommendation: option 2. The generator ids are what the scene, manifests, and
existing review evidence already use; renaming them buys nothing a doc fix does
not, and the review colour map must change either way.
Confidence: high

---

### SCX-8 · Imported-assets E2E setup runs a script the infrastructure docs delete

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Progress (2026-11-01): the deleted script is out of the setup. `testing.md` now
composes the stage through the imported-asset catalog test and says the legacy
distributed renderer was deleted with its backend (commit `e799fbad`).
Remaining: the Setup still calls the 13-family selection "accepted" with no
acceptance record, and the named test path predates the restructure.
Where: `docs/simulation/scene/features/imported-assets/testing.md:21-25`
Claim: "`python scripts/assets/render_distributed_asset_catalog.py
<asset-manifest> --output-dir artifacts/milestone-8/o8-imported-development`".
Problem: `docs/infrastructure/assets.md:85-89` says the two
`render_distributed_*` scripts "are not part of this contract and are recorded
for removal", and `docs/infrastructure/todo.md` has an open action to delete
them. The E2E test's setup therefore depends on a script the repository has
already decided to remove, and the `<asset-manifest>` placeholder means the
command is not runnable as written. The same test's Setup calls the fixture set
"accepted", which conflicts with `development-context.md:24`.
Evidence: `docs/infrastructure/assets.md:85-89`,
`docs/infrastructure/todo.md:7`, CLI command `render-m8-o8-imported-development`
exists at `orchestration/cli/main.py:925` and takes `--asset-root`.
Fix options:
1. Replace the setup with
   `uv run --locked --extra sim --extra render robot-cleaner
   render-m8-o8-imported-development --asset-root <fetched-lock-dir>
   --output-dir artifacts/milestone-8/o8-imported-development` and name the lock
   file instead of a bare `<asset-manifest>` placeholder.
2. Keep the script and withdraw the deletion action.
Recommendation: option 1. It matches the assets doc ("a scene render exercises
a published family") and removes the last runnable reference before the delete
lands.
Confidence: high

---

### SCX-15 · Imported-assets requires an author field that no model or catalogue entry holds

*Area: [Scene](document/epics/scene.md)*

Class: OPEN
Where: `docs/simulation/scene/features/imported-assets/requirements.md:47`
Claim: "the entry names its author, page, revision, licence, and source hash."
Problem: The checked-in catalogue entries for the twelve Poly Haven families
hold only `polyhaven_id`, `gltf_md5`, and per-file `include_md5`; they name no
author, page, revision, or licence. The one BlendKit entry has `author_name`,
`license_slug`, and `source_sha256`. None of the data models
(`RuntimeAssetRequest`, `PreparedRuntimeAsset`, `O8CatalogAsset`,
`O8ImportedAssetSource`) has an author field, and the data-models "catalog
entry" (lines 31-38) omits provenance entirely. The lock manifest holds
licence, URI, revision, and hash, but not author. The requirement therefore
names a field with no home, and 12 of 13 accepted families cannot satisfy it.
Evidence: `config/procedural-environments/m8-o8-polyhaven-catalog-v1.json`
(all 12 assets), `m8-o8-blenderkit-catalog-v1.json`,
`config/assets/locks/m8-o8-development-v1.json` provenance blocks,
`ordinary_asset_catalog.py:113-124`.
Fix options:
1. Add `author` to `O8AssetSpec`/`O8CatalogAsset` and to the two catalogue
   files, and list it in `data-models.md`; the Poly Haven pages name their
   authors.
2. Drop "author" from the requirement and state that the lock carries licence,
   page, revision, and hash, which is what CC0 requires.
Recommendation: option 2. Poly Haven is CC0 with no attribution obligation, and
the lock already carries the auditable provenance; adding an author field only
for twelve textures recreates a second provenance store.
Confidence: high

---

## Policy epic

### POL-1 · The input-audit record presents an empty catalogue as a supply measurement

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/experiments/2026-10-30-model-input-audit.md:85 (also :58, :91; docs/policy/experiments/README.md:21)
Claim: "This experiment record measures the supply, not a model-backed capability. It
shows that the current scene and policy-observation work cannot yet carry a
probe claim, and it says which source has to change."
Problem: the source catalogue is `{"catalog_revision": "...", "sources": []}` and
the probe programme's four datasets all have `"samples": []`. The 24 findings are
therefore produced by an empty declaration, not by inspecting any source. The
record's conclusion that the current scene and policy-observation work cannot
carry a probe claim is unsupported: the audit never opened any of that work.
`docs/policy/data.md:190-192` says the audit "fails on an empty sample set", which
is accurate, but the experiment record turns that into a finding about the work.
The numbers and digest reproduce exactly, so the defect is the interpretation, not
the reproducibility.
Evidence: read `tests/fixtures/m10/dqa10-current-source-catalog.json` (60 bytes,
`sources: []`), `dqa10-current-probe-program.json` (all four samples empty), and
`dqa10-current-audit-report.json`; ran the documented invocation and reproduced
`passes=false digest=e6028b...` and a byte-identical report; inspected
`scripts/qualification/audit_probe_data.py:26-36`, which reads the two fixtures.
Fix options: (A) keep the record as a placeholder and rewrite the conclusion:
"The checked-in catalogue is empty, so the 24 findings only confirm that no source
has been entered for audit. This run says nothing about the scene or
policy-observation work; the replacement audit is owned by policy todo (`../todo.md`)."
Also change `experiments/README.md:21` to "Run against an empty catalogue; not a
supply measurement." (B) delete the record until the sample-building audit exists
and leave only the TODO. Recommendation: A; it preserves the reproduction while
stating the limit honestly.
Confidence: high

### POL-2 · The audit rule says it builds samples, but the checked-in audit trusts a declaration

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/data.md:132 (also :150; scripts/qualification/audit_probe_data.py:26-36)
Claim: "The audit builds the set it judges; it does not read a declaration of it."
and "A field a producer can set to the passing value is not a measurement: the
audit computes the condition from the stored files and does not read a boolean
that defaults to `true`."
Problem: both `audit_probe_data.py` and `audit_downstream_data_supply.py` validate
a `DataSourceCatalog` JSON and audit that declaration. `probe_adequacy.py` trusts
`maturity`, `acceptance_evidence_reference`, `repeatable_generation`, and
`view_isolation_verified`; it never opens the declared evidence. The test
`test_complete_accepted_portfolio_passes_and_serializes_deterministically` builds
sources with `evidence://accepted/...` references that do not exist and the audit
passes. So the audit can pass on a hand-written catalogue, exactly what
`data.md` forbids. `SOURCE_UNVERIFIABLE`, named at `data.md:145-146`, is not in
`DataAdequacyFailureCode` or `ProbeAuditFailureCode`; no code path emits it.
Evidence: read `evaluation/data/data_adequacy.py:16-25`,
`evaluation/data/probe_adequacy.py:74-91,412,470`, and both qualification
scripts; ran `uv run --locked pytest -q tests/general/evaluation/test_probe_data_adequacy.py`
(17 passed), including the accepted-portfolio test.
Fix options: (A) implement the seed/grid sample-building scan and the
`SOURCE_UNVERIFIABLE` check before any probe claim (this is the policy todo row).
(B) reword `data.md` now to describe the current check as a declaration preflight,
mark the sample-building audit as planned, and either add `SOURCE_UNVERIFIABLE` to
the failure enums or remove it from the doc. Recommendation: B immediately and A
before the first real probe; a declaration must not be reported as an audit.
Confidence: high

### POL-8 · Policy README's tier table omits the P0 partial-credit and P2 per-quota bars

*Area: [Policy epic](document/epics/policy.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): the tier table is the qualification bar; park it
with the measure until a policy solves one EASY case.
Where: docs/policy/README.md:60
Claim: "The tier rate is the acceptance; the composition is the cheapest hypothesis that
can reach it." The table gives P0 as `30 %` of `EASY` jobs and P2 as `90 %` of the
mixed suite.
Problem: `prd.md`'s ladder makes P0 "30% complete **or** 80% of the required,
reachable, in-scope panes complete in 70% of jobs", P2 "90% overall **and in every
mandatory job condition quota**", and attaches the every-tier rules: safety, no
false completion, terminal pose, one recorded attempt. "The tier rate is the
acceptance" is false, and the table omits the alternative and the quota rule. A
reader of the policy docs alone would measure the wrong thing at P0 and P2.
Evidence: `docs/prd.md:304-350`, `AUT-009` at :221, `AUT-011` at :223;
`docs/evaluation/features/policy-qualification/requirements.md:20`.
Fix options: (A) delete the "tier rate is the acceptance" sentence and the rate
column; link to `../prd.md#the-software-only-policy-acceptance-ladder` and keep the
table as a cost composition. (B) restate the bars: P0 add "or 80% of required,
reachable, in-scope panes in 70% of jobs"; P2 add "overall and in every mandatory
job condition quota"; add "the every-tier rules in [the ladder] also apply."
Recommendation: A, because `docs/prd.md` owns acceptance and the policy README
should not fork it; if the table stays, B.
Confidence: high

### POL-9 · Window order calls its `JobSummary` a "job record", which is a different model owned by evaluation

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/features/window-order/README.md:6 (also requirements.md:5 and architecture.md:281)
Claim: "...and the job record a finished job leaves."
Problem: the feature produces `JobSummary` (`data-models.md:44`,
`job-summary.json`), while the glossary defines "job record" as `JobEvaluation`,
one durable row per attempt, owned by evaluation (`glossary.md:1593-1604`).
`JobSummary` has no attempt accounting, no faults, and no runtime; `LOG-002`'s
"job record holds ... faults, runtime" is not met by it. Calling both "job record"
is a homonym and leaves the policy feedback loop's write target ambiguous.
Evidence: `contracts/jobs/job.py:81-96`; `orchestration/jobs/sequencing.py:88-128`;
`evaluation/evidence/policy_evidence.py:454` (`JobEvaluation`); glossary.
Fix options: (A) rename in policy docs: README "job summary", requirements
"terminal job summary", architecture "through the job summary owned by window
order"; reserve "job record" for `JobEvaluation`. (B) decide `JobSummary` is the
job record and change the glossary/evaluation naming. Recommendation: A; the
generated file is already `job-summary.json` and the glossary already assigns
`JobEvaluation`.
Confidence: high

### POL-11 · Cleaning requirements claim pane-edge finding and list P2 behaviours with no acceptance

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/features/cleaning/requirements.md:15
Claim: "[ARM-010] The robot finds the pane edges and generates the mounted cleaning
motion inside the validated operating domain."
Problem: the same document's Out of scope says "Pane detection and target
selection. Perception and the oracle-backed reference own them" (lines 96-97).
The cleaning feature receives a `PaneTarget` from `PaneTargetProvider`; it does not
find pane edges. The ARM-010 row therefore contradicts the feature boundary. In
addition, CLN-006 (rinse/scrub/extra-dirty), CLN-007 (water estimate and warning),
and CLN-001/002 (vehicle/tank supply) have no acceptance case and no test; the
data model has no cleaning-mode field and `JobSummary` only sums water over
completed panes, not a per-job shortfall warning.
Evidence: opened cleaning requirements, data-models, `pane_cleaning.py` (no mode
field), and `job.py` summary.
Fix options: (A) rewrite ARM-010 to the part cleaning owns: "The robot generates
the mounted cleaning motion inside the validated operating domain; it consumes
pane geometry from the target provider and does not find the edges." Add
acceptance cases for CLN-006/007 (mode selection and water-shortfall warning), or
move those P2 requirements to a planned P1/P2 feature. Recommendation: A; a
requirement must not contradict its own out-of-scope section.
Confidence: high

### POL-12 · Navigation lists obstacle avoidance and manual transit but has no acceptance for either

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/features/navigation/requirements.md:17-18
Claim: "MOB-016 ... local manual transit ... rebuilt and validated work region before
autonomy resumes." / "[AUT-008] The robot navigates between windows and avoids
obstacles under supervision."
Problem: the acceptance section covers frames, no-go regions, confidence and
staleness, the stop buffer, and fault stops. It has no scenario for a dynamic
obstacle or for manual transit and work-region rebuild. The feature's geometry is
static `stay_region`/`no_go_regions`; there is no obstacle data model or
manual-transit runtime event. MOB-016 is P1 while the feature is on the P0
navigation step, and the README says local manual transit is outside this feature.
The requirements table therefore promises behaviour the feature neither owns nor
tests.
Evidence: navigation requirements 14-19 and acceptance 40-87;
`contracts/jobs/navigation.py` has only polygons; `authorization.py` has no
dynamic-obstacle path.
Fix options: (A) remove MOB-016 and AUT-008 rows, keep the P0 feature scoped to
the static job site edge, and add a dynamic-obstacle requirement only when
perception supplies one. (B) keep them and add acceptance cases plus a dynamic
obstacle data model and a manual-transit event. Recommendation: A for MOB-016
(P1, not this feature); for AUT-008, add a static-obstacle no-go acceptance now
and a dynamic-obstacle case when the estimated map exists.
Confidence: high

### POL-13 · ADR resolved question is marked "not owner-verified" but sits in Resolved questions

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/ADR.md:128
Claim: "*Answered (assistant default, 2026-10-31, not owner-verified):* a request names
a capability from perception (`perception.md#what-each-responsibility-must-report`)..."
Problem: `docs-conventions.md:493-496` says only an owner or study answer moves a
question to `## Resolved questions`; an assistant default stays in
`## Open questions` with that marker until the owner confirms. Here the marker is
present but the line is in `## Resolved questions`, and ADR 02 is treated as a
binding decision across the policy docs. A reader cannot tell whether ADR 02 is
owner-approved or an assistant proposal.
Evidence: opened `ADR.md:105-132` and `docs-conventions.md:461-506`; `rg` for
"assistant default" shows only this line in the policy docs.
Fix options: (A) move the line back to `## Open questions` until the owner
confirms; then move it with "(owner, <date>)". (B) if the owner did approve ADR 02,
change the marker to "(owner, 2026-10-31)" and keep it resolved. Recommendation: B
if the owner confirms; otherwise A. This is an owner answer, not a documentation
choice.
Confidence: high

### POL-14 · Perception calls the driving row "oracle-backed route and pose"; the route is a deterministic straight segment

*Area: [Policy epic](document/epics/policy.md)*

Class: OPEN
Where: docs/policy/perception.md:235
Claim: "| Driving and approach | Oracle-backed route and pose | Local navigation, obstacle
response, approach, and mast clearance | Required | ... |"
Problem: `SiteNavigationWorkflow.navigate_to` builds
`Trajectory2D(points=(localization.position, target.position))`; the route is a
deterministic straight segment, not an oracle-backed route. The oracle-backed
inputs are the `SiteGeometry` (stay/no-go) and the scenario's approach pose.
Calling the route oracle-backed overstates the current baseline and hides that a
model-backed execution predictor must replace the deterministic segment.
Evidence: `authorization.py:222-236`; `scenarios/site_navigation.py:428-436`;
`DeterministicOracleSiteGeometryProvider` at `authorization.py:87-95`.
Fix options: (A) change the cell to "Deterministic straight-line route;
oracle-backed site geometry" and keep the model-backed column. (B) leave it and
add a note that the route is a fixed rule. Recommendation: A; it matches the code
and the fixed-rule baseline language in architecture.
Confidence: high

---

## Runtime epic

### RT-3 · The permitted transitions are claimed but never published, and resume cannot name `CLEANING` or `ASSISTED`

*Area: [Runtime epic](document/epics/runtime.md)*

Class: DECIDED
Decision (owner, 2026-11-01): a pause records partial cleaning progress, and a
resume returns to the workflow state it paused in — `CLEANING` for a cleaning
pass, not `READY_TO_CLEAN`. A pane too large for one stop keeps its partial
progress (an approximate coverage ratio is enough; it is not a quality claim),
and the next pass continues from it. The progress is held in memory for P0 and
P1; the job summary and job record carry it, and there is no database.

What remains is implementation, not a decision: publish the permitted
transitions with `PAUSED -> CLEANING`; replace the compensation in
`pane_cleaning.resume` (paused `ASSISTED` restarts through `MANUAL`, everything
else through `READY_TO_CLEAN`); and record the partial progress at the pause.
Today `completed_passes` and the pane coverage are held in memory and emitted
only in the final `CLEANING_RESULT` event after retraction, so a pause loses
them from the record. Keep them in memory for the run and carry them into the
job summary at the pause and the job record when the attempt is evaluated; they
are not a resume source across a process restart, and no database is planned.
The canonical decision is in `docs/policy/features/cleaning/data-models.md`
(`PausedPaneProgress`), `docs/runtime/architecture.md` (pause), and
`docs/evaluation/features/job-records/storage.md`.
Where: docs/runtime/architecture.md:129
Claim: "Resume requires `PAUSED` and names where to go."
Problem: no document lists the permitted workflow or physical-mode transitions,
although `command-authorization/README.md:40-41` says this feature owns them.
The code permits only `PAUSED → {MANUAL, READY_TO_CLEAN, E_STOP}`; a resume into
`CLEANING` or `ASSISTED` raises `ValueError`. The cleaning workflow silently
compensates by mapping a paused `ASSISTED` to `MANUAL` and everything else to
`READY_TO_CLEAN` (`src/robot_cleaner/orchestration/jobs/pane_cleaning.py:143-152`),
which is a behaviour no runtime document states. The same gap hides the ledgered
fault-entry defect (`RT-1`): the only workflow transitions into `FAULT` are from
`MANUAL`, `ASSISTED`, `READY_TO_CLEAN`, and `CLEANING`, and no document says so. The prior review's "fault from every state" claim has been removed from
the docs, so nothing here still asserts it; the failure-behaviour row
"| A fault is raised | ..." at `architecture.md:108` is unqualified, and
`docs/runtime/todo.md:8` owns that.
Evidence: read `src/robot_cleaner/runtime/control/state_machine.py:5-46`; ran a
controller paused from `CLEANING`: `resume(CLEANING)` and `resume(ASSISTED)`
raise "invalid workflow transition: PAUSED -> ...", `resume(MANUAL)` and
`resume(READY_TO_CLEAN)` succeed.
Options:
1. Publish the two transition tables in
   `command-authorization/data-models.md` (it is the data-model home and the
   README already claims ownership), and make `architecture.md` say that resume
   may name only `MANUAL` or `READY_TO_CLEAN`.
2. Leave the table in code and narrow the architecture sentence to the two
   accepted targets.
Recommendation: option 1, plus an owner confirmation that a paused cleaning pass
resuming to `READY_TO_CLEAN` is intended. If it is not, the missing
`PAUSED → CLEANING` edge is a code change and needs a ledger row, not a doc
edit.
Confidence: high

### RT-4 · A refused local actuator command still halts motion, contradicting requirement 10

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/features/command-authorization/requirements.md:23
Claim: "| 10 | A refusal leaves the machine's current motion unchanged and
never reaches the adapter. | AUT-010 |"
Problem: `RuntimeController.execute_*` calls `_apply_local_precedence` before the
safety gate. A `LOCAL` command issued while `REMOTE` holds the source halts
persistent actuation and takes the source *even when the command is then
refused*. A stale local stop therefore returns `STALE_COMMAND` while stopping a
moving remote chassis, which is the one thing requirement 10 forbids. The
architecture's failure table documents a halt on a lost/stale *safety input* but
not this path, and no runtime ledger row names it. Per the docs conventions, a
disagreement between the requirement and the code is a finding in the owning
ledger.
Evidence: ran a controller with remote enabled and an accepted remote drive
(`drive_active=True`), advanced the clock, submitted a stale local stop:
result `STALE_COMMAND`, `drive_active=False`, `active_authority=LOCAL`; the event
stream shows `runtime.operator_intervention {action: local_override}` before
`runtime.command_rejected`.
Options:
1. Keep the code (halting is fail-safe and command-authorization ADR 01 says a
   local request takes the source) and amend requirement 10 with that exception.
2. Move the local-precedence halt after the check, so a refused command changes
   nothing; this lets a stale local stop leave remote motion running.
Recommendation: option 1. Suggested replacement for line 23:
```text
| 10 | A refusal leaves the machine's current motion unchanged and never reaches the adapter, except that a `LOCAL` request halts persistent actuation and takes the control source before the check. | AUT-010 |
```
Add a sentence to `architecture.md` step 2 that the halt-and-take-source happens
on the request, not on acceptance. No code change.
Confidence: high

### RT-5 · The nine workflow states have no definition anywhere

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/features/command-authorization/data-models.md:73
Claim: "`FAULT`, and `E_STOP`, and the
glossary (`../../../glossary.md#workflow-state`) owns what each one means."
Problem: the glossary's `### Workflow state` entry (lines 432-446) only lists the
nine names; it defines none of them. No other document defines `ASSISTED`,
`READY_TO_CLEAN`, `PAUSED`, `FAULT`, or `CLEANING` — a repository grep for
`ASSISTED` outside `docs/runtime/` returns only that glossary bullet. Physical
modes are defined (in this data model and in `docs/hardware/stability.md`);
workflow states are not. The safety review's reader instructions and the state
machine are unusable without those meanings.
Evidence: read `docs/glossary.md:432-446`; `rg -n "ASSISTED" docs --glob
'!docs/runtime/**'` returns one hit, the glossary bullet.
Options:
1. Add one line per state to the glossary entry (the only place a name is
   coined) and keep the link from the runtime data model.
2. Define the states in `command-authorization/data-models.md` and change the
   glossary to point there.
Recommendation: option 1. It keeps one home for the vocabulary and makes the
data-model's existing sentence true. This is a glossary-owner change and should
not be improvised in the runtime area.
Confidence: high

### RT-9 · Two documents state different safety-input freshness rules

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/architecture.md:136-137
Claim: "The safety input
expires on the first missed mechanism step."
Problem: `control-loop/requirements.md:16` requires a `0.5 s` bound, and the
code uses `maximum_observation_age_s = 0.5`. The architecture states the target
of ledger row `RT-3` as present behaviour, so the two canonical documents
disagree and a reader cannot tell which rule is in force. The ledger row exists,
but it does not name the contradiction.
Evidence: read `architecture.md:134-138`,
`control-loop/requirements.md:16`, and
`controller.py:480-484` (`_safety_inputs_are_current`).
Options:
1. Change the architecture sentence to the implemented `0.5 s` bound, cite the
   control-loop requirement, and let `RT-3` change both when it lands.
2. Land `RT-3` first and leave the architecture as the target.
Recommendation: option 1 now. A canonical document should not describe an open
ledger row as current behaviour.
Confidence: high

### RT-10 · The keepalive rule has no home, and its ADR open question cites a document that never mentions it

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/features/control-loop/ADR.md:35
Claim: "the keepalive is refreshed only by an
  accepted actuator command
  (command authorization (`../command-authorization/requirements.md`))"
Problem: `command-authorization/requirements.md` contains no statement about a
keepalive, its bound, or what refreshes it. No runtime document does:
`architecture.md` mentions "an expired keepalive" only in the halt list and the
failure table, and `data-models.md:106` mentions it only inside the
`WATCHDOG_EXPIRED` row. The rule is load-bearing in code: a drive or
mast-velocity acceptance refreshes the timestamp only while motion is active, a
zero target or any halt clears it, and `check_watchdog` compares it against
`maximum_command_age_s` (0.5 s). The ADR's open question ("does the mechanism
loop refresh the keepalive...") cannot be answered while the current rule is
unwritten.
Evidence: read `controller.py:268-294`, `318-321`, `353-361`, `497-501`;
`rg -n keepalive docs/runtime docs/glossary.md` shows no rule statement; the
cited requirements file has no keepalive line.
Options:
1. Add the rule as a numbered requirement in `control-loop/requirements.md`
   (that README already owns "the freshness bounds a cross-rate value
   carries"), then cite it from the ADR and the architecture.
2. Put it in `architecture.md` failure behaviour.
Recommendation: option 1: "A persistent target stays valid for `0.5 s` after
the last accepted actuator command; only an accepted drive or mast-velocity
command refreshes it, and a zero target or any halt clears it." Then the ADR
question is about a rule the reader can see.
Confidence: high

### RT-11 · Cleaning-fault documentation misstates both `detail` and the state it leaves

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/safety-review.md:28
Claim: "| `cleaning.fault` | `fault_code`, `detail` | a cleaning pass stopped;
`SAFETY_GATE_REJECTED` carries the stability reason in `detail` |"
Problem: `pane_cleaning._unsafe_reason` returns the first stability reason only
when the assessment is unstable; when the assessment is stable but the target
exceeds a reported limit it returns `SAFETY_EXTENSION_LIMIT`, `SAFETY_YAW_LIMIT`,
or `SAFETY_ELEVATION_LIMIT`, and `SAFE_TO_CLEAN_DENIED` is the empty-reasons
fallback. None of those four strings exists in any document or enum. Separately,
`architecture.md:119-125` puts the cleaning fault inside the paragraph that says
a fault "forces `FAULT_LOCKOUT`" and needs a reset from `FAULT`; the code emits
the event and pauses for intervention, leaving the workflow `PAUSED` with no
lockout. A safety reviewer reading the architecture will look for a lockout that
never happened.
Evidence: read
`src/robot_cleaner/orchestration/jobs/pane_cleaning.py:316-351`, `383-389`,
`402-407`; `rg -n "SAFETY_EXTENSION_LIMIT|SAFE_TO_CLEAN_DENIED" docs` is empty.
Options:
1. Define a documented detail enum in the cleaning data models with all six
   values, state that a cleaning fault pauses for intervention rather than
   locking out, and add a cleaning-ledger row for the emitting code.
2. Narrow the runtime documents to "a free-text refusing reason" and drop the
   "stability reason" claim.
Recommendation: option 1. The owner also has to confirm the pause rather than
lockout; if lockout is the intent, the cleaning code moves and this document
stays.
Confidence: high on the mismatch; medium on which side should change

### RT-12 · The emergency-stop test named as "every actuator path" covers three of four command types

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/features/command-authorization/testing.md:58
Claim: "### AUT-002: the emergency stop preempts every actuator path and
workflow state"
Problem: the named test asserts `E_STOP_ACTIVE` for drive, mast position, and
water only; `MastVelocityCommand` is never submitted under e-stop. The acceptance
scenario in `requirements.md:75-80` says "any of the four actuator command types
... each returns `E_STOP_ACTIVE`". The behaviour exists in code (the mast
velocity path goes through the same common check), but the doc's evidence does
not prove what the heading claims.
Evidence: read
`tests/general/simulation/test_safety_authority.py:137-174`; no
`MastVelocityCommand` in the test body.
Options:
1. Add one `execute_mast_velocity` assertion with `E_STOP_ACTIVE` to the test
   (recommended; behaviour already exists).
2. Narrow the heading and the acceptance scenario to the three tested types.
Recommendation: option 1.
Confidence: high

### RT-14 · The loop-cost measurement has no dated record, and the decision copies numbers that disagree with it

*Area: [Runtime epic](document/epics/runtime.md)*

Class: OPEN
Where: docs/runtime/features/control-loop/ADR.md:15
Claim: "**Why:** the measured cost is the mechanism-state transfer, about 44 ms
of the 48 ms per simulated second, not the reconciliation."
Problem: every other experiments directory holds dated records
(`docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md`,
`docs/policy/experiments/2026-10-30-*.md`); `docs/runtime/experiments/` holds
only `README.md` with the measurement inline. The conventions require
`experiments/<YYYY-MM-DD>-<label>.md` and say a decision links to the record and
never copies its numbers. The copied numbers also do not match the only record:
the README says the transfer cost `48.15 ms` and the reconciliation `1.30 ms`,
not "about 44 ms of the 48 ms".
Evidence: `ls docs/runtime/experiments` (README only); read
`docs/runtime/experiments/README.md:26-30` and ADR lines 15-19.
Options:
1. Move the measurement into
   `docs/runtime/experiments/2026-10-30-runtime-loop-cadence.md`, leave the
   README as an index, and replace the ADR numbers with a link to the record.
2. Keep the README as the record, cite it from the ADR, and correct 44 to 48.15.
Recommendation: option 1. It restores the pattern the other epics use and lets
the ADR's "why" survive a re-measurement.
Confidence: high

## Cross-cutting note

Not reported as a finding, per the brief's rule that specified-but-unbuilt is
not a defect: `runtime ADR 02` and `architecture.md:30-32` assert an adapter-side
measured check of the parked assembly, and neither `FakeEnvironment` nor
`GenesisEnvironment` implements one (grep for `mobility_safe`, `parked`,
`outrigger` in both adapters returns nothing). The ADR's open question ("what
does the adapter check add") is therefore premised on an unbuilt check; if the
check is not planned, the open question should be withdrawn.

---

## Evaluation epic

### EVAL-1 · The checked-in per-scene result is gone and its test fails

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: RESOLVED
Resolution (2026-11-01): the result is checked in and the test passes. The
per-scene result is
`config/procedural-environments/qualification/m8-qh-1-qualification-result.json`,
the path `storage.md` names, and
`tests/qualification/.../test_environment_checked_in_evidence.py` reads it and
compares the regenerated JSON; it passes locally (`1 passed in 3.54s`). Landed
in `a16402e0` (2026-10-31), digest regenerated by `a02b0af1`. `ci-cd.md` and
`plan_tiers.py` now record that `tests/qualification` runs on demand, so the
absence of a CI job is a decision rather than the original accident.
Where: `docs/evaluation/features/policy-qualification/storage.md:20`
(also `file-trees.md:47`, `testing.md:47`)

Claim:

```text
| checked-in corpus result | the capability manifest and result under `config/procedural-environments/`, checked by `tests/qualification/environment/test_environment_checked_in_evidence.py` |
```

Problem: the result half of the claim is false. `config/procedural-environments/`
holds `m8-capability-manifest-v1.json` but no qualification result. The named
test reads `docs/evaluations/milestone-8/qh-1-qualification-result.json`; that
file was deleted by `d20759cc` ("delete the journals") and no copy remains.
The test fails with `FileNotFoundError`, and no CI job runs
`tests/qualification` (`ci.yml` runs only `tests/general` and
`tests/environment_generation`), so the break is invisible. `storage.md:20` and
`file-trees.md:47` put the result under `config/`; the test puts it under
`docs/evaluations/`; the file is in neither. The 734-byte result is recoverable
from `d20759cc^`.

Evidence: `uv run --locked pytest
tests/qualification/environment/test_environment_checked_in_evidence.py` → 1
failed, `FileNotFoundError`; `find . -name qh-1-qualification-result.json` →
nothing; `git show d20759cc^:docs/evaluations/milestone-8/qh-1-qualification-result.json`
→ the record; `ci.yml:87-88` matrix.

Fix options:
1. **Recommended:** restore the record at
   `config/procedural-environments/qh-1-qualification-result.json` (the path
   `storage.md` and `file-trees.md` already name), point the test at it, and
   list it under `## Generated`; run the test.
2. Delete the storage claim, mark the integration test Planned, and accept that
   `ENV-008` has no checked-in per-scene regression proof.

Confidence: high

---

### EVAL-2 · The reproducibility requirement names a rebuild CLI no code path or ledger row supports

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): a qualification-measurement question; it waits
until a policy solves one EASY case. The rebuild requirement is reworded or a
CLI is built when the first result exists.
Where: `docs/evaluation/features/policy-qualification/requirements.md:24`
(also `testing.md:51`)

Claim:

```text
A reader CLI invocation performs the rebuild; the report data model does not recompute its own arithmetic, and a stored result that no longer rebuilds fails the regression test.
```

Problem: no rebuild CLI exists. The only CLI in this area is
`robot-cleaner evaluate-procedural-environments`
(`orchestration/cli/main.py:489`), which evaluates the M8 corpus into an
`M8EvaluationReport`; it cannot rebuild a `QualificationResult`. No production
code calls `qualify_scene` — the only callers are the two tests. The test calls
the function directly, not a CLI. The second clause is also false:
`QualificationResult.validate_summary` recomputes the counts in the model
(`evidence/procedural_qualification.py:228-242`). The recomputation is tracked
as `VER-4` in the policy-qualification todo; the missing CLI is tracked in no
ledger row.

Evidence: `rg -n "qualify_scene|QualificationResult\(" src scripts tests`; CLI
`main.py:489-508`; `procedural_qualification.py:228-242`; `todo.md:10`.

Fix options:
1. **Recommended:** implement the independent invocation
   (`robot-cleaner rebuild-qualification-result` over the stored inputs), add a
   ledger row for it, and make `testing.md` name it.
2. Change the requirement and test to name `qualify_scene` as the independent
   rebuild, and add a ledger row for the CLI if it is still wanted later.

Confidence: high

---

### EVAL-4 · The report cannot publish the P0 partial-credit measure or ENV-007 inputs

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): a qualification-measurement question; it waits
until a policy solves one EASY case. The report fields describe the first
counted run.
Where: `docs/evaluation/features/policy-qualification/data-models.md:60-71`

Claim:

```text
| `observed_rate`, `interval_low`, `interval_high` | the job completion rate and its 95% interval, as ratios |
```

Problem: the P0 tier is not only a completion rate. `prd.md:313-315` accepts P0
at `30 %` of `EASY` jobs **or** at least `80 %` of required panes in `70 %` of
them, and `prd.md:310-311` says the partial-credit pane-coverage measure is
reported beside the rate. `ENV-007` (`prd.md:279`) requires unfinished panes,
protected-property contact, terrain adaptability, autonomous travel share,
water exhaustion, action latency, and simulated job time. `QualificationReport`
has no field for any of these, and `JobEvaluation` has only outcome, job id,
terminal event, and reason codes, so no stored record carries them either. A
reader cannot report the P0 alternative or verify `ENV-007` from the published
result.

Evidence: `prd.md:279`, `:310-320`; report table above; `JobEvaluation`
(`policy_evidence.py:454-462`).

Fix options:
1. **Recommended:** add measured fields to `QualificationReport` (for example
   `pane_coverage_rate`, `jobs_at_pane_coverage_target`,
   `unfinished_panes`, `water_exhausted_attempts`, `action_latency_ms`,
   `simulated_job_time_s`, `autonomous_travel_share`), add a requirement row,
   and add an integration test over stored attempts.
2. Keep the report to the completion rate and state explicitly that the P0
   alternative and the `ENV-007` inputs are rebuilt from `attempt_records` by a
   named reader; name that reader in `requirements.md` and `testing.md`.

Recommendation: option 1; the P0 alternative is part of the product measure, not
a reporting convenience.

Confidence: high

---

### EVAL-5 · Four documents name three different writers of the job record and trace

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: OPEN
Where: `docs/evaluation/architecture.md:37-39` (also `storage.md:7-8`,
`glossary.md:656-657`, `simulation-loop/README.md:11-14`)

Claim:

```text
The job record is written by the evaluator. The simulation handoff already
writes the episode trace this way, and
job records ADR 02 (`features/job-records/ADR.md`) owns the decision.
```

Problem: the writer changes with the document. Architecture says the job record
is written by the evaluator and the trace by the simulation handoff.
`job-records/storage.md:7-8` says the job record writer is "the attempt's
evaluator" and the trace writer is "the runtime path ... through the trace
store". The glossary says the simulation loop "then writes the episode trace and
the job record" (`glossary.md:656-657`), and the loop README says the loop
"produces" both (`simulation-loop/README.md:11-14`). Architecture step 3 also
says the policy qualification runner "records the returned episode trace and job
record" (`architecture.md:91-95`). The storage pairing rule needs one named
writer per stored result, and the ownership argument (the measured side must not
write its own accounting row) depends on which actor that is.

Evidence: the four quotes; `job-records/ADR.md:28-29` (simulation handoff writes
the trace); `job-records/storage.md:7-8`.

Fix options: settle one actor per record and repeat it everywhere.
**Recommended:** the simulation loop produces the trace entries and the attempt
outcome; the simulation handoff writes the trace to the trace store; the policy
qualification runner (the evaluator) writes the job record from the returned
outcome and trace reference. Then update `storage.md`, architecture step 3,
`glossary.md:656-657`, and `simulation-loop/README.md:11-14` in one change.

Confidence: high

---

### EVAL-6 · The job record's counting fields are contradictory and `attempt_id` is untracked

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): follows `X-3`; counting eligibility waits until a
policy solves one EASY case.
Where: `docs/evaluation/features/job-records/data-models.md:16` and `:20`

Claim:

```text
| `attempt_id`, `job_id` | the attempt and the job it executed; the job id is absent when no job was evaluated |
```

```text
| `counted` | whether the attempt joins the counted job attempts, fixed from the job specification before the run |
```

Problem: `JobEvaluation` (`policy_evidence.py:454-462`) has `outcome`,
`job_id`, `terminal_event`, and `reason_codes`; it has neither `attempt_id` nor
`counted`. The file-trees Planned note (`file-trees.md:20`) and the todo
(`todo.md:7`) track only `counted`; `attempt_id` is tracked nowhere. The
concurrent glossary audit (`plans/oct-31/review/glossary.md`, GLOS-4) recommends
deleting `counted` because the invariant "No stored result decides eligibility"
reserves eligibility to the counted job attempt, while this feature's
`requirements.md:15` and `todo.md:7` require the job record to carry it. The
owner has two incompatible instructions and no ledger row for the attempt key.

Evidence: `rg -n "attempt_id|counted" src tests`; `policy_evidence.py:454-462`;
`file-trees.md:20`; `todo.md:7`; `requirements.md:15`;
`plans/oct-31/review/glossary.md` GLOS-4.

Fix options:
1. **Recommended:** keep the flag on the job record as a snapshot of the pre-run
   job-specification decision, add `attempt_id` and `counted` together, add
   `test_job_record_counted.py` for both, and change the todo item to "the
   attempt id and counted flag"; state that the counted attempt remains the only
   definition of eligibility and the job record cannot relabel it.
2. Follow GLOS-4: delete `counted` and `attempt_id` from the job-record table,
   let `CountedJobAttempt` own both, and rewrite `requirements.md:15` and
   `todo.md:7`. This changes a stated job-records requirement, so it needs the
   owner's confirmation.

Recommendation: option 1, because the requirement and ledger already commit to
the flag and the row is per attempt; option 2 if the owner prefers a single home
for eligibility.

Confidence: medium

---

### EVAL-11 · The sealed-split test proves a default flag, not a computed separator

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): a run-integrity question; it waits until a policy
solves one EASY case.
Where: `docs/evaluation/features/policy-qualification/testing.md:23`

Claim:

```text
The separator is computed from the reservation set: no result exists for a
reservation before its run, no unit appears in two views, and no unit is counted
eligible except by the job specification. The catalog digest covers every
reservation.
```

Problem: `test_catalog_preserves_sealed_split_reservations`
(`tests/general/evaluation/test_population_catalog.py:32-45`) constructs two
reservations and asserts `all(reservation.outcomes_sealed ...)`. Both flags
default `True` (`population.py:88-89`), and `reserve_populations.py:128-135`
never sets them. `audit_population_catalog` only reads the flags
(`corpus_analysis.py:494-497`), so it cannot fail for a selection that actually
saw outcomes. The same feature's `todo.md:13` says exactly this: the writer
never sets them and the fix is to delete them and add root-walk checks. The
testing contract therefore claims a machine proof that does not exist and that
the ledger says does not exist; it is the sealed-run state gap the prior review
found.

Evidence: the test and code above; `todo.md:13`; `rg outcomes_sealed`.

Fix options:
1. **Recommended:** implement `VER-7` and replace the test with one that fails
   when a reservation is created after a result exists (the check needs a
   result store, not a default flag).
2. Until then, mark this test Planned and rewrite `#### Verify` to assert only
   what the two named tests prove (duplicates, near-duplicates, and split
   overlap).

Confidence: high

---

### EVAL-14 · An ADR open question is already answered by the store separation and its tests

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: OPEN
Where: `docs/evaluation/ADR.md:27-28`

Claim:

```text
- 01 (`#01-training-truth-stores-the-sensor-pose-in-the-job-site-frame`) puts the
  sensor pose in the training pair. Is the separation from the policy enforced
  by the reader's type alone, or also by the store each reader may open?
```

Problem: the code answers "also by the store". `EpisodeStorageLayout`
(`simulation/evaluation/episode_storage.py:27-48`) refuses shared roots; the
three store classes are type-specific; `AuthorizedTrainingReader` joins only
identical complete keys. The tests
`test_layout_rejects_shared_physical_roots`,
`test_each_view_writes_only_to_its_own_content_addressed_root`, and
`test_authorized_readers_join_only_identical_complete_keys`
(`tests/general/simulation/test_separated_episode_storage.py:93-165`) prove it.
The question is answered by the study but remains in `## Open questions`;
`docs-conventions.md` says an answered question moves to `## Resolved questions`
with the answer and the date.

Evidence: the code and tests above; `docs-conventions.md#open-questions` and
`#resolved-questions`.

Fix options:
1. **Recommended:** move the question to `## Resolved questions` with
   `(study, 2026-10-31)`, answer "also by the store: three type-specific stores,
   four distinct roots, and an authorized join", and link
   02 (`#02-the-evaluator-owns-the-stored-result-format`) and the storage tests.
2. If the owner wants a formal rule rather than a study answer, add a numbered
   ADR entry and link it from the resolved line.

Confidence: medium

---

### EVAL-15 · The feature's "Outcome" makes the result binary at P2 and the quota rule cites the wrong requirement

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): the Outcome rewrite waits until a policy solves one
EASY case. The wrong source citation (the per-quota bar cited as `AUT-009` when
it is in the acceptance ladder) is a mechanical fix and does not need the
decision.
Where: `docs/evaluation/features/policy-qualification/requirements.md:5-8`
(also `:20`)

Claim:

```text
One frozen mixed policy qualification suite, run once against one candidate,
produces a result that either meets the P2 bar and the safety bar or does not,
and that cannot be improved by choosing, dropping, retrying, or relabelling an
attempt. The same run reports the P0 and P1 rates on their subsets.
```

```text
| The bar is per quota | The observed rate must reach at least 90% overall and in every mandatory job condition quota; a strong overall figure does not excuse a weak quota. | `AUT-009` (`../../../prd.md#autonomy`) |
```

Problem: `prd.md:10-13` and the acceptance ladder (`prd.md:304-320`) make the
result the highest tier reached, and a run below P2 a kept PoC result reported
with its interval. The feature Outcome defines the result as binary P2 and does
not say a sub-P2 run is a result. The per-quota `90 %` rule is in the acceptance
ladder (`prd.md:317-320`), not in `AUT-009` (`prd.md:221`), which states the
overall `90 %` and the `20`-attempt quota minimum; the source cell points at the
wrong rule.

Evidence: the PRD lines above; `development-plan.md:17-27`; the requirement
table.

Fix options:
1. **Recommended:** rewrite Outcome to say the run publishes the observed rate
   at P0, P1, and P2 and the highest tier reached is the result; a failing quota
   or safety bar fails P2 but the run is still kept. Change the source cell to
   `AUT-009` (`../../../prd.md#autonomy`) plus
   the acceptance ladder (`../../../prd.md#the-software-only-policy-acceptance-ladder`).
2. Keep the epic Outcome binary and state in one sentence that the product
   result is the highest tier from the same report; then the source cell still
   needs the ladder.

Recommendation: option 1, because the feature owns the report that publishes
the ladder.

Confidence: medium

---

## Hardware

### HDL-1 · The elevation field still means two different angles

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `docs/simulation/hardware-definition/ADR.md:102`, `src/robot_cleaner/contracts/control/stability.py:132`, `src/robot_cleaner/runtime/safety/stability.py:263`, `src/robot_cleaner/orchestration/scenarios/single_pane.py:279`, `src/robot_cleaner/orchestration/jobs/pane_cleaning.py:349`
Claim: "Every runtime, policy, and simulator field that carries elevation carries this value. An angle above the ground is `90° − tilt`, derived once where a decision needs it and never stored."
Problem: the decision says every field carries tilt, but the stability contract's `elevation_rad` is an angle above the ground. `_mast_direction` computes `horizontal = cos(elevation_rad)` and `z = sin(elevation_rad)`, so a small value is a low mast. `SinglePaneStabilityInputProvider` passes `MastTargetPose.elevation_rad` (tilt: `0.08`, `0.4`, `0.2` in the scenarios) straight into `StabilityInput.elevation_rad` (above-ground). `pane_cleaning.py` then compares a tilt (`target_pose.elevation_rad`) with `assessment.maximum_elevation_rad`, which the evaluator computed as an above-ground angle. The comparison is between two frames; a tilt of 0.4 is compared with an above-ground maximum (up to the config's `1.57 rad`), so the elevation-limit branch almost never rejects. `docs/glossary.md:820` adds a fourth wording, "mast elevation (the angle of the mast above horizontal)", and there is no glossary entry for the term. `docs/hardware/todo.md:7` says "rename the elevation field to tilt", which confirms the rename is known but not landed.
Evidence: opened the four code sites above; the URDF uses `mast_elevation` as tilt (`p0_robot.urdf:175`), and `data-models.md:17`/`60` says the joint is forward tilt; `runtime/safety/stability.py:263-269` proves the stability contract uses the above-ground meaning.
Fix (options):
1. (Recommended) Rename `StabilityInput.elevation_rad` to `tilt_rad` and `StabilityAssessment.maximum_elevation_rad` to `maximum_tilt_rad`; make `_mast_direction` use `cos(pi/2 - tilt)` / `sin(pi/2 - tilt)`; convert the config's absolute limit to a tilt minimum/maximum. This makes every field carry the joint coordinate and makes the `pane_cleaning.py` comparison correct.
2. Keep the stability contract in above-ground terms and convert at `SinglePaneStabilityInputProvider` and at the `maximum_elevation_rad` comparison. Add a sentence to `docs/runtime/features/stability/data-models.md` naming the reference, and change ADR 05's "every field" claim to name the exception.
3. Only document the split in ADR 05 and leave the code; not recommended, because the live gate comparison stays wrong.
Also add a `Mast elevation` glossary entry that points at ADR 05, and change `docs/glossary.md:820` to not paraphrase the angle.
Confidence: high

### HDL-2 · The reach study is computed with the tank in the wrong place

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `docs/hardware/research/mast-reach-limits/README.md:90`, `docs/hardware/research/mast-reach-limits/README.md:243`, `config/stability/p0-feasibility-v1.json:8`, `docs/hardware/research/base-internal-mass-layout/README.md:14`
Claim: "The tables come from the shipped evaluator with the packaging study's mass and the proposed clearance:" — and the input row "Tank at full | `10.0 kg` | the packaging study".
Problem: the `Reproduce` snippet copies the study's empty-base `chassis_com_m = (-0.051, 0, 0.089)` and `tank_capacity_kg = 10.0`, but never overrides `tank_com_m`. It therefore keeps the config's tank at `(0, 0, 0.12)`, whereas the packaging study places the tank at `X=+185 mm` and its full-tank base CoM is `+23 mm` (`base-internal-mass-layout/README.md:14,58`; `generated/analysis.json` `base_full`). The snippet's base-only (chassis + tank) full-tank CoM is about `-35 mm`, not the study's `+23 mm`. I ran the published snippet and reproduced the table exactly (30° = 2.46 m stroke, 60° = 5.00 m); moving the tank CoM to the study's `(0.185, 0, 0.0675)` changes 30° to 2.01 m, 40° to 2.46 m, 60° to 4.58 m, and moves full stroke from 60° to 65°. The published conclusions ("full stroke from about 60°", "2.5 m at the bottom") are therefore optimistic, and the same numbers are repeated in `docs/hardware/ADR.md:135-139`, `docs/hardware/mechanism.md:109-113`, and `docs/hardware/stability.md:247-258`. The study also has no `Revision:` line and no checked-in generated output, unlike the packaging study, and `docs/hardware/research/README.md:12-16` does not list it.
Evidence: ran `uv run --locked python` with the snippet from the README; compared `layout-v0.json:56` (`tank_shell` at `[0.185, 0, 0.0675]`), `analysis.json` `base_full.center_of_mass_m[0] = 0.0230`, and the config's `tank_com_m`.
Fix (options):
1. (Recommended) Add `"tank_com_m": Point3D(x_m=0.185, y_m=0.0, z_m=0.0675)` to the snippet, regenerate the stroke and clearance tables, and update ADR 08, mechanism, and stability to the new numbers. Add a `Revision:` line and a `generated/analysis.json` so the table is checkable, and add the study to `research/README.md`.
2. State that the table uses the stability parameter set's tank at `X=0` rather than the packaging study, relabel the input row, and remove the claim that it is the packaging study's machine. This keeps the numbers but invalidates the stated mass source.
Confidence: high

### HDL-3 · "Pivot height" is three different heights

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `docs/simulation/hardware-definition/data-models.md:17`, `docs/simulation/hardware-definition/architecture.md:54`, `docs/hardware/research/mast-reach-limits/README.md:94`, `config/stability/p0-feasibility-v1.json:11`, `src/robot_cleaner/simulation/genesis/robot/cleaning/geometry.py:10`
Claim: "`0.18 m` pivot height" — and the reach study's "Mast pivot height | `0.24 m` | `config/stability/p0-feasibility-v1.json`".
Problem: `0.18 m` is the `mast_elevation` joint's offset from the trunnion link, not a height above ground; the same documents call it a "pivot height" without a frame. The config's `mast_base_m` is `(-0.15, 0, 0.24)`, which matches the yaw base (`0.155 + 0.075 = 0.23` above ground), not the elevation pivot. The actual elevation pivot in the description is `0.155 + 0.075 + 0.060 + 0.180 = 0.47 m` above ground and `x = -0.27 m`, which `cleaning/geometry.py:10` already uses. The reach study's `h0 = 0.24 m` therefore understates every brush height by 0.23 m and understates the lever length; its `asin(0.51/1.5) = 20°` sill derivation uses the same 0.24 m. With the actual 0.47 m, the contracted mast at 30° reaches `0.47 + 1.5·sin 30° = 1.22 m`, not `0.99 m`, so the 0.25 m best-effort strip and the 30° floor argument change. The horizontal `0.525 m` vs `0.645 m` is acknowledged in the study's parenthetical, but the vertical is not.
Evidence: composed the URDF chain (`p0_robot.urdf:111,132,177`), read `cleaning/geometry.py:10`, `config/stability/p0-feasibility-v1.json:11`, and ran the study's own snippet.
Fix (options):
1. (Recommended) Define `mast_base_m` as the elevation pivot and set `(-0.27, 0, 0.47)`; or model the yaw-to-elevation offset explicitly. Add the reference frame to `data-models.md:17` ("`0.18 m` above the trunnion; `0.47 m` above ground") and to `architecture.md:54`, then regenerate the reach study and ADR 07/08.
2. Keep the stability gate at the yaw base but add a separate `elevation_pivot_offset_m` and apply it to the mast direction; document the two points.
3. State that the reach study deliberately uses the yaw base as an idealised pivot and label every height as approximate; this keeps the 0.25 m strip claim false for the described machine.
Confidence: high

### HDL-4 · The support polygon has three incompatible versions

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `config/stability/p0-feasibility-v1.json:14`, `docs/hardware/research/mast-reach-limits/README.md:96`, `src/robot_cleaner/simulation/genesis/assets/p0_robot.urdf:336`
Claim: "Support feet | front `(0.492, ±0.322) m`, rear `(-0.30, ±0.275) m` | `p0_robot.urdf`."
Problem: no version matches the description. The URDF's deployed feet at the `0.285 m` support target are `x = 0.30 + 0.285·cos(0.305)·cos(45°) = 0.492`, `y = 0.13 + 0.192 = 0.322`; the rear wheel contacts are at `x = -0.21`, `y = ±0.275` (wheel joints `-0.21 ±0.275`, radius 0.1). The reach study uses the correct front points but keeps the config's `x = -0.30` rear and the URDF's `y = 0.275`, a hybrid that is in neither source. The shipped config uses front `(0.55, ±0.35)` and rear `(-0.30, ±0.20)`: the front is 5.8 cm farther forward than the real feet, so the gate reports a larger tipping margin than the machine has. The `y = 0.35` front point is also outside the URDF foot (`0.322`). No todo row records this.
Evidence: opened the config, the URDF stabilizer joints and wheel joints, and the study's input table and snippet. The reach study's stroke table uses only the front line and is unaffected by the rear `x`; the stability gate and the study's "checks that the machine is stable at both ends" are affected.
Fix (options):
1. (Recommended) Set the config's support points to the URDF values: front `(0.492, ±0.322)` at the support target, rear `(-0.21, ±0.275)`; add the support target and leg angle to the config so the points are derived, not typed. Change the reach study's rear point to `-0.21` and re-run its stability claim. Add a todo row for the re-run.
2. Keep the config's points as an explicitly optimistic scenario, rename them `scenario_support_points`, and say in `docs/hardware/stability.md` that they are not the described machine's feet. This is acceptable only if the qualification gate does not claim the physical envelope.
Confidence: high

### HDL-5 · The brush contact and manual entry poses are outside the declared band

*Area: [Hardware](document/areas/hardware.md)*

Class: TRACKED
Decided (owner, 2026-11-01; issue #297, ADR 11 in #300): there is no stowed
pose and no entry, return, or setup exception. The elevation actuator's stroke
is the band — 30 to 80 degrees above the ground — so no pose outside it is
reachable or admitted. `0.08` and `0.099 rad` are wrong values, not a second
band. Implementation is sequenced in PR #298: PR 1 corrects the joint stops and
the documents, PR 3 moves the manual home, the IK seeds, the spawn defaults, and
the software envelope to the band. No answer is needed here.
Where: `docs/simulation/hardware-definition/data-models.md:85`, `docs/simulation/hardware-definition/data-models.md:60`, `src/robot_cleaner/contracts/control/manual.py:21`, `docs/hardware/ADR.md:106`
Claim: "`rest_elevation_rad`, `contact_elevation_rad` | `0.08`, `0.099` | mast tilt before and during contact" — while the elevation axis is "`0.18` to `1.04 rad`, the `10` to `60` degrees of tilt".
Problem: `0.08` and `0.099 rad` are `4.6°` and `5.7°` of tilt, i.e. `85.4°` and `84.3°` above the ground. ADR 07 fixes the working band at 30–80° and says "Outside the band the machine refuses the pose". The brush acceptance scenario therefore runs above the top of the band, and its "approaching a fixed pane along the pane normal" is about 5° off normal. `MAST_ENTRY_ELEVATION_RAD = 0.08` in `contracts/control/manual.py` is the same pose: the manual entry pose is also outside the band. The mobility hold `0.26 rad` (75°) is inside, so only the entry and brush poses are affected. With the proposed lower bound `0.18`, both `0.08` and `0.099` are below the limit and the brush parameter validator would need a new range.
Evidence: read `brush.py:44-45`, `manual.py:21`, `data-models.md:60,85`, `requirements.md:83-86`, and ADR 07. The URDF's current limit `0..0.61` admits both poses; the documented future limit `0.18..1.04` does not.
Fix (options):
1. (Recommended) Separate a named stowed pose from the working band: keep `MAST_ENTRY_ELEVATION_RAD` as a stowed pose and state that it is outside the band; move `BrushParameters.rest_elevation_rad`/`contact_elevation_rad` into the band (e.g. `0.18`–`0.20` tilt) and re-baseline the brush test and `cleaning/geometry.py`.
2. Extend the band top to about 85°, which contradicts ADR 07's contact and wind argument and needs a new decision.
3. Keep the poses and document the brush test as a near-vertical fixture that is not a working pose; the acceptance wording "pane normal" must then change.
Confidence: high

### HDL-6 · ADR 03 still describes the 26-segment beam, not the five-station model

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `docs/simulation/hardware-definition/ADR.md:51`, `docs/simulation/hardware-definition/architecture.md:66`, `docs/simulation/hardware-definition/data-models.md:19`, `src/robot_cleaner/simulation/robot/elastic_mast.py:254`
Claim: "Nominal 0.25 m collision-bearing segments carry two orthogonal hinges each (6 contracted, 16 at intermediate reach, 26 at full reach), with stiffness `EI/h` and damping `2ζ√(k·J)`."
Problem: the architecture, data model, URDF, and code all use five fixed station pairs and a fixed topology (`bend_station_count = 5`, `mast_elastic_y_0..4`/`x_0..4`). The 26 is the stepped-beam reference's `segment_count`, not the simulated topology. The code's hinge stiffness is not `EI/h`: `runtime_condensed_stiffnesses_nm_rad` allocates the analytical tip compliance equally over five stations. ADR 03's only supersession note is for MuJoCo, not for this change, so the decision record and architecture disagree. The same stale model appears in the extension geometry: `architecture.md:55` says 1.45 m sections with 0.20 m overlap, while `ElasticMastParameters` says 1.5 m tubes with 0.25 m overlap; the test only checks `1.5 + 5 = 6.5`.
Evidence: read `elastic_mast.py:90` (`segment_count = 26`), `:254` (`bend_station_count = 5`), `:300-320` (condensed compliance), the URDF's ten elastic links, and `test_elastic_mast_contract.py`.
Fix (options):
1. (Recommended) Add a superseding entry (or amend 03 with a dated supersession) that records the fixed five-station topology, the condensed compliance, and that the 26 one-quarter-metre segments remain only the independent static reference. Update `architecture.md:70` from "Stiffness is `EI/h`" to the condensation rule. Reconcile the 1.45/0.20 stage geometry with the 1.5/0.25 reference section, or say the reference is an idealised section.
2. Keep the 26-segment rule and change the code back to it; rejected in practice because the fixed topology was chosen to keep the contracted mast finite.
Confidence: high

### HDL-12 · The acceptance entry points have three different homes

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Progress (2026-11-01): the acceptance-entry-point split landed in `c01cf9de`.
`simulation/hardware-definition/verification.md` and every `scripts/verification/`
reference are gone; manual acceptance is `manual-verification.md` over
`scripts/manual-verification/<epic>/.../<feature>/` (the tree exists), and
`file-trees.md` now says the backend-neutral entry points do not exist yet.
Remaining: `testing.md` still prints four `scripts/robot/*` commands as the
runnable Exercise, unmarked.
Where: `docs/hardware/ADR.md:159`, `docs/simulation/hardware-definition/file-trees.md:22`, `docs/simulation/hardware-definition/verification.md:24`, `docs/docs-conventions.md:544`
Claim: ADR 09: "the acceptance entry points will be backend-neutral: `scripts/robot/evaluate_wheel_motion.py`, ... and `render_robot.py`." — verification.md: "they live at `scripts/verification/simulation/hardware-definition/` when that tree exists."
Problem: ADR 09, `testing.md`, and `file-trees.md` put the backend-neutral entry points under `scripts/robot/`; `verification.md` puts the manual cases under `scripts/verification/simulation/hardware-definition/`; the docs conventions put a verification entry point at `scripts/verification/<epic>/.../<feature>/` and require it to name the `verification.md` back. None of the new scripts exists; `scripts/verification/` does not exist at all. `testing.md`'s `#### Exercise` commands (`scripts/robot/evaluate_wheel_motion.py`, etc.) name files that do not exist and are not marked Planned, although `file-trees.md:19` calls them planned and ADR 09 says "None of them exists yet."
Evidence: listed `scripts/` (no `scripts/verification`), `ls scripts/robot` (only the Genesis `*_genesis_*` scripts), read ADR 09, testing.md, verification.md, file-trees.md, and the conventions.
Fix (options):
1. (Recommended) Keep the *software* E2E entry points under `scripts/robot/` and mark every missing one `Planned` in `testing.md`; put the *manual* verification cases under `scripts/verification/simulation/hardware-definition/` and have `verification.md` name those scripts, so the conventions' pairing rule holds.
2. Declare `scripts/robot/` the single home for both, and record that exception in an ADR; update the conventions.
3. Keep `verification.md` as "no entry point exists" and delete the `scripts/verification/...` sentence until a script exists.
Confidence: high

### HDL-13 · Two requirement rows have no acceptance, and the stopping bounds are untested

*Area: [Hardware](document/areas/hardware.md)*

Class: OPEN
Where: `docs/simulation/hardware-definition/requirements.md:29`, `docs/simulation/hardware-definition/requirements.md:57`, `docs/simulation/hardware-definition/testing.md:108`
Claim: "The published interface is stable semantic identifiers for actuators, sensors, links, joints, and cameras. A backend index, tensor, or class never crosses it." — and "One versioned parameter set governs the wheel drive, the articulation controllers, the brush, and the elastic mast."
Problem: neither row has an acceptance scenario, and neither is named by a `testing.md` test. The "halt" row (line 31) is only partly covered: the articulation test mentions stop/timeout/out-of-limit, but there is no test for pause, fault, or emergency stop holding the wheels at zero and the axes at the measured pose. Separately, the "Stopping" acceptance requires roll/pitch within `10` degrees and settled body height within `0.03 m`; the wheel E2E's Verify lists displacement, drift, heading, reverse, curves, stop speed/distance, contacts, and repeatability, but not the attitude or height bounds.
Evidence: read the requirements rows and acceptance sections, `testing.md`'s wheel test, and `verification.md`'s Cases table.
Fix (options):
1. (Recommended) Move the semantic-identifier and single-parameter-set rows to `data-models.md`'s invariants (they are invariants, not behaviours) and add a halt test for pause/fault/e-stop; add the roll, pitch, and body-height checks to the wheel E2E.
2. Keep them as requirements and add an acceptance scenario and a named test for each.
Confidence: high

### HDL-14 · development-context still describes the old placeholder robot

*Area: [Hardware](document/areas/hardware.md)*

Class: RESOLVED
Resolution (2026-11-01): `development-context.md` now describes the current
machine, not the placeholder: four collidable wheels, the rear pair driven
through axle velocity actuators, the front pair on passive swivels, with the
mast, outriggers, brush, and cameras built and the articulation, brush, and
passive-bending cases unaccepted. Gap 1 was rewritten to match. Landed in
`c191a980`.
Where: `docs/development-context.md:22`, `docs/hardware/ADR.md:164`
Claim: "The simulator robot is still a partial placeholder: wheels are visual only, the support bodies are invisible, the base is moved by direct velocity writes, and the mast is set by assigning its end joints."
Problem: the URDF now gives the wheels collision cylinders and inertias (`p0_robot.urdf:34-100`), the outrigger legs and feet collision (`:331-364`), and the adapter drives through wheel targets (`adapter.py:489` `execute_drive`, `mechanisms.set_drive_target`/`prepare_step`), not a free-base velocity write; the runtime scene loads the full URDF with collision (`scene.py:136-144`). ADR 09 (2026-10-31) says "the description is complete, with 36 links, four continuous wheel joints, mast yaw and elevation, four extensions, both outriggers, and four camera frames". The parenthetical is stale, and the "Not proven" headline should stay only for the missing mechanism acceptance.
Evidence: opened the URDF wheels/outriggers, `adapter.py`, `mechanisms.py`, `scene.py`, and ADR 09.
Fix (options):
1. (Recommended) Rewrite the line to: "**Not proven.** The articulated description exists, with collision wheels, outriggers, and a controlled mast, but no mechanism acceptance has run; no motion result counts yet."
2. If the placeholder still exists in a specific atlas or preview mode, name that mode and path in the sentence instead of describing the whole simulator robot.
Confidence: medium

## Notes not raised as findings

- `config/stability/p0-review-scenarios-v1.json` still carries the `20 N` nominal and `340 N` unsafe cases; this is already a `docs/hardware/todo.md` row, so it is bookkeeping, not a new defect.
- `config/stability/p0-feasibility-v1.json` still has `maximum_extension_m = 6.0` and `maximum_elevation_rad = 1.57`; the hardware todo covers the extension maximum and the elevation bound, so I did not duplicate it.
- The planned test paths in `testing.md` (`tests/environment_generation/test_robot_motion.py` and the flat `tests/general/simulation/test_robot_description.py`) do not mirror the feature tree required by `docs-conventions.md:79-90`; this is worth fixing when the planned tests land, but it is a smaller issue than the entry-point split in HDL-12.
- The reach study's rear support point is also `-0.30` in its snippet; that is covered by HDL-4.

---

## Reference, paper, and shared

### REF-1 · The reference checklists are unowned acceptance criteria

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:40
Claim: "`[ ]` under either implementation or policy/evaluation is a scene
obligation. Check it only when the neutral scene grammar/materializer supports
the scene and repeatable tests plus review records prove the required behavior."
Problem: The document opens "This is background: a research checklist, not a
requirement", then defines scene obligations proved by tests and review — which
is acceptance. The same shape appears in all four engineering checklists:
`## Required ...`, checklist items phrased as `must`, and a `## Definition Of
Done` in backyard, window, terrain, and rendering. The two frontage and two
street image sets also carry `## Required ... Consequences` sections. No obligation in these files
carries an `ENV-*` anchor or is cited by a product or feature requirement. The
reference ADR open question assumes the checklists "restate conditions that the
scene features also require"; for street furniture/topology, rendering profiles,
window operating styles, and setback topology that premise is false. The area
index also defines `reference/` as external typology, yet
`backyard-requirements.md` is owner-declared internal scope with no photographs.
Evidence: read all four checklists; `rg` for their filenames outside
`docs/simulation/scene/reference/` returns only fan-out test rows; `street-base/requirements.md`,
`glazing/requirements.md`, and `backyard/requirements.md` do not carry the
corresponding obligations; `docs/simulation/scene/reference/ADR.md:26-29`.
Fix: Options: (a) keep the observation catalog here, move each obligation into
`prd.md` or the owning feature's `requirements.md` with an `ENV-*` anchor, delete
the `Definition Of Done` sections, and rewrite the ADR question to name the
destination documents (recommended); (b) keep the checklists but remove
"obligation", "required", and "Definition Of Done" and state plainly that nothing
here is checked; (c) delete the four checklists and keep only the image sets and
their observations. Do not leave a background document that tells a reader a
review can pass or fail on it.
Confidence: high

### REF-2 · Zero/minimal setback is claimed but cannot be generated

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:530
Claim: "Setback topology: zero/minimal, shallow hardstanding, shallow garden,
driveway, and frontage divided between several uses."
Problem: Every sampled topology chooses `front_setback_m` from exactly
`6.8`, `7.2`, `7.6`, or `8.0 m`, including the profile named
`dublin-zero-setback-bay` and the `minimal-setback` reference profile. The
checked-in coverage axis likewise exposes only `6.8` to `8.0 m` in four `0.4 m`
bins. The glossary says "Zero and shallow setbacks produce the terraced street",
and Dublin reference 13 says there is "effectively no private chassis-sized front
garden"; a 6.8 m garden is neither. No product or feature requirement states a
setback range, so nothing arbitrates the contradiction.
Evidence: `src/robot_cleaner/scene/model/residential/topology.py:115`;
`config/procedural-environments/m8-final-coverage-v1.json:113-120`;
`src/robot_cleaner/simulation/environment/residential/generation/frontages.py:213`;
`docs/glossary.md:805-810`; `docs/prd.md` ENV-005 has no setback requirement.
Fix: Options: (a) add a setback axis to ENV-005 or
`simulation/scene/features/house-structure/requirements.md` and sample a
zero/minimal band (for example `0` to `1 m`) for the zero-setback profile
(recommended); (b) rename `dublin-zero-setback-bay` and the `minimal-setback`
reference tag, and delete "zero/minimal" from the reference and glossary; (c)
record the missing band as a scene todo. The current state names a scene the
generator cannot produce.
Confidence: high

### REF-3 · The window-family list contradicts the glazing scope

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/window-configuration-requirements.md:212
Claim: "The policy qualification suite is not capped at ten. It must collectively
cover at least the following families, with multiple dimensional and condition
variants:"
Problem: The list requires horizontal sliding, tilt-and-turn, top-hung awning,
bottom-hung hopper, pivot, louvre, and rooflight families.
`simulation/scene/features/glazing/requirements.md` puts
"Tilt-and-turn, bottom-hung hopper, pivot, louvre, rooflight, and folding
systems" explicitly out of scope, and `openings/requirements.md` covers
rectangular windows only. `ENV-011` names no window-family quota. The "must" has
no owner and the owning feature says the opposite.
Evidence: `docs/simulation/scene/features/glazing/requirements.md:68-69`;
`docs/simulation/scene/features/openings/requirements.md:59-65`;
`docs/prd.md` ENV-011 (job-condition quotas, no window families).
Fix: Options: (a) prune the reference list to the families the requirements
actually cover and record the rest as a P2 question in
`simulation/scene/features/glazing/ADR.md` (recommended); (b) add a P2
requirement and quota for the additional families; (c) move the coverage list
to an experiment plan. A background document cannot hold a "must" that the
owning requirement excludes.
Confidence: high

### REF-4 · Genesis is described as the official simulator backend

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Progress (2026-11-01): the minimum bar is met.
`terrain-and-stability-requirements.md` now calls Genesis "the legacy simulator
backend" (commit `e799fbad`). Remaining: the normative items still say the scene
"must use these simulator backend terrain facilities" and materialise one native
`gs.morphs.Terrain`, and the rendering checklist still calls the guide
"official", while MuJoCo is the only backend.
Where: docs/simulation/scene/reference/procedural-environments/terrain-and-stability-requirements.md:17
Claim: "The official simulator backend
[terrain simulation and generation guide](https://genesis-world.readthedocs.io/…)
documents `gs.morphs.Terrain` as height-field geometry…"
Problem: The simulator backend is MuJoCo; Genesis is the frozen reference until
the migration lands (`docs/glossary.md:637-641`, `simulation ADR 03`). The
checklist requires `gs.morphs.Terrain`, `material`/`solver` pairs, and a pinned
`genesis-world==1.2.2`, none of which is the P0 backend. The rendering checklist
repeats the same claim ("geometry (`morph`), physical behavior (`material`), and
rendered appearance (`surface`)"), which is Genesis vocabulary, not MuJoCo. The
owning terrain requirement is backend-neutral and the MuJoCo mapping is a native
`hfield`.
Evidence: `docs/simulation/ADR.md:47`; `docs/simulation/backend-mujoco.md:40`;
`docs/simulation/scene/features/terrain/requirements.md:14-22`;
`docs/simulation/scene/reference/procedural-environments/realistic-rendering-pipeline-requirements.md:22-28`.
Fix: Options: (a) rewrite the Genesis API paragraphs as historical and make the
normative items point at `terrain/requirements.md` and `backend-mujoco.md`
(recommended, because the checklist currently reads as the backend contract);
(b) minimal change: replace "The official simulator backend" with "Genesis, the
frozen reference backend", add a note that MuJoCo's native `hfield` is P0, and
remove "must use these facilities"; (c) delete the API paragraphs and keep only
the backend-neutral checklist. At minimum no reference document may call Genesis
"the official simulator backend".
Confidence: high

### REF-6 · `shared/` has no code, and the code it describes has behaviour

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Progress (2026-11-01): `src/robot_cleaner/shared/geometry/primitives/` now
exists with `Point2D`, `Polygon2D`, `Vec3`, `Transform3D`, `Bounds3D`, and
`OrientedBox` (commit `b53f22ea`), and the navigation-side duplicate is gone.
Remaining: `docs/shared/README.md` still says "nothing here has behaviour" while
the module defines `apply`, `rotation_matrix`, `compose`, and `inverse_apply`;
`Point2D`/`Point3D` and `ElevationBand` are still duplicated in runtime and
scene; and the move-map debt row that recorded it was retired with the map.
Where: docs/shared/README.md:3
Claim: "The names every epic uses and no epic owns. Nothing here has behaviour,
and nothing here has an exit condition."
Problem: There is no `src/robot_cleaner/shared/` package. The primitives live in
`src/robot_cleaner/scene/model/geometry.py` and
`src/robot_cleaner/contracts/` under scene and runtime ownership. They are not
plain data: `Transform3D` carries `apply`, `apply_vector`, `apply_normal`,
`rotation_matrix`, and `compose`; `Polygon2D` validates area and
self-intersection; `ElevationBand` validates order and exposes `overlaps`. The
same concepts are defined more than once: `Point2D` in
`contracts/jobs/navigation.py` and again in `contracts/control/stability.py`
(which adds `Point3D`), and `ElevationBand` in both `scene/model/geometry.py`
and `scene/model/residential/regions.py`. The move map admits the duplication and
declines to fix it, and no todo or ADR records the debt.
Evidence: `find src/robot_cleaner -maxdepth 1` (no `shared`);
`src/robot_cleaner/scene/model/geometry.py:43-95,195-240`;
`src/robot_cleaner/contracts/jobs/navigation.py:9-40`;
`src/robot_cleaner/contracts/control/stability.py:39-50`;
`src/robot_cleaner/scene/model/residential/regions.py:58-70`;
`scripts/development/checks/folder_structure/move-map.json:74`.
Fix: Options: (a) add `shared/geometry/` to the move map and let the in-flight
restructure create the package, merging the duplicate `Point2D`, `Point3D`,
and `ElevationBand` in the same move (recommended; it fits the
existing 209/266-row plan); (b) declare the scene the owner of geometry
primitives and rewrite `shared/README.md`, the data-model index, and the
cross-epic table (contradicts the current admission test); (c) keep the documents
and add a `todo.md` row for the move. Whichever is chosen, amend the "no
behaviour" rule to allow pure shape validation and coordinate arithmetic, or move
those methods out; the current rule cannot be true of the code that exists.
Confidence: high

### REF-7 · The paper is presented as preserved but has been edited and contradicts current decisions

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/paper/README.md:3
Claim: "This directory preserves the supplied IEEE conference-paper source for
the WindowCleaner project. It owns the research framing and claims…"
Problem: The manuscript is not preserved. Commit `e937fbae` added a 24-line
policy-acceptance paragraph to `window-cleaner-paper.tex:176-199` plus a metric
bullet (the 90 % target now restated from `AUT-009`). The manuscript still says
"We construct the system using Genesis embodied simulator" (`:148`) and the
abstract says "We evaluate the system in simulation" (`:32`), while the
repository's P0 backend is MuJoCo and no model-backed evaluation exists. The README reconciles neither. It
also says the target is "mirrored by `AUT-009`/`AUT-010`", but `AUT-010` is the
zero-safety-failure requirement, not the 90 % target.
Evidence: `git show e937fbae -- docs/paper/window-cleaner-paper.tex`;
`docs/simulation/ADR.md:47`; `docs/development-context.md:22-27,41-59`.
Fix: Options: (a) add a "Provenance and canonical status" paragraph saying the
paper is a repository-edited snapshot, list the injected target paragraph, and
state that `simulation ADR 03` and the PRD override its Genesis/evaluation
statements (recommended); (b) revert the injected paragraph and declare the file
untouched; (c) make the paper canonical and update it after every decision
(rejected: a manuscript is not a specification). Correct `AUT-009`/`AUT-010` to
`AUT-009` in the same change.
Confidence: high

### REF-13 · Reference checklists record delivery progress and reuse `[x]` for two meanings

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:500
Claim: "- [x] Implement one-storey canted bays with three distinct window faces,
physical masonry/frame members, a flat cap and exact 45-degree return walls."
Problem: The document's legend says `[x]` "means the feature is visibly present
in the supplied screenshot"; the implementation checklist uses `[x]` for
"implemented", so the mark has two meanings in one file. A canonical document is
also not allowed to record how far along the work is. The window checklist does
the same with "Implemented opening baseline" at `:48-64`. Delivery state belongs
in `development-context.md`; open work belongs in the owning `todo.md`.
Evidence: `docs/docs-conventions.md:569-571`;
`docs/simulation/scene/reference/procedural-environments/window-configuration-requirements.md:48`;
`docs/development-context.md:24`.
Fix: Options: (a) clear the implementation `[x]` marks, keep the legend for
observations only, and move the delivery note to `development-context.md` or the
scene todo (recommended); (b) keep the marks and add a second legend that says
they are review state — but then the document still records progress, which the
conventions forbid; (c) delete the implementation checklists and leave
observations only.
Confidence: high

### REF-14 · The reference vocabulary uses "stabilizer" for the glossary's "outrigger"

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/backyard-requirements.md:41
Claim: "mast, stabilizers, or cleaning pose will fit in the rear work region."
Problem: The glossary coins the part as *outrigger*, and the PRD uses
"outriggers" throughout; the reference sets use "stabilizer" 28 times and
"outrigger" zero times. The glossary's own Outrigger entry uses
`STABILIZER_LEFT`/`STABILIZER_RIGHT` as code names, which is likely where the
synonym came from. Two words for one part force the reader to guess which is
authoritative, and the reference is supposed to feed the glossary, not fork it.
The same pattern exists for "protected object" (reference) against "protected
scene object" (policy) with no glossary entry.
Evidence: `rg -i stabilizer docs/reference` (28 hits) and `rg -i outrigger
docs/reference` (0); `docs/glossary.md:1360-1367`;
`docs/prd.md:117-171`.
Fix: Options: (a) add `stabilizer → outrigger` to the Don't say table, sweep the
reference and hardware prose, and let the code identifiers move with the
restructuring (recommended; the glossary already chose the word); (b) accept
"stabilizer" as the domain word and rename the glossary entry and PRD; (c) leave
the reference as background and record the synonym, which does not fix the
canonical-document use. While doing (a), add *protected scene object* to the
glossary so the reference's "protected object" has one meaning.
Confidence: high

---

## Cross-cutting

### X-2 · The same open question is asked in two or three homes

*Area: [Cross-cutting](document/areas/cross-cutting.md)*

Class: OPEN
Progress (2026-11-01): two of the three questions are answered in
`docs/hardware/ADR.md` (answered, measured, 2026-11-01): the head does not
articulate, and the `0.15 m` clearance question is retired by ADR 13. Remaining:
`mast-reach-limits/README.md` still asks both questions as open and still
computes with the `0.15 m` criterion, and its `50°` disagrees with the ADR's
`73°`; the extension-architecture question is still repeated in the ADR and the
PRD.
Where: docs/hardware/ADR.md:46-72; docs/hardware/research/mast-reach-limits/README.md:74-87; docs/prd.md:435-499
Claim: "Does the head articulate? The face swings `73` degrees across the band
and a fixed mounting covers about `20` ..." (hardware ADR) and "Does the head
articulate? The band needs `50°` of face travel ..." (reach study).
Problem: three questions are duplicated across the two hardware documents, and
two extension questions are duplicated between `hardware/ADR.md` and `prd.md`:

- head articulation: `hardware/ADR.md` and the reach study;
- `0.15 m` centre-of-mass clearance: `hardware/ADR.md` and the reach study;
- extension architecture (pneumatic, internal cable, manual carbon, hybrid):
  `hardware/ADR.md`, `prd.md` ("Should mast extension be pneumatic…", "What mass
  … trade-offs…", "Which extension architecture…").

The conventions say the open-question section belongs where the answer will
land and that a fact has one home. Duplicated questions drift: the reach study
already gives `50°` of face travel where the ADR says `73°` across the band, and
a reader cannot tell which number the answer must satisfy.
Evidence: the four sections read verbatim; `rg -n "head articulate|0.15 m|pneumatic"`
across `docs/`.
Options:
1. Keep each question where its answer will be recorded (the reach study for
   geometry, the ADR for the design choice), and replace the duplicate with a
   link: "see the reach study's open question".
2. Pick one owner for each and delete the other copy.
Recommendation: option 1. The ADR owns the design decision; the study owns the
geometry that bounds it, so the ADR line should cite the study rather than
restate its numbers.
Confidence: high

### X-3 · The two area audits disagree on whether the job record carries `counted`

*Area: [Cross-cutting](document/areas/cross-cutting.md)*

Class: DEFERRED
Deferred (owner, 2026-11-01): counting eligibility is a qualification question;
it waits until a policy solves one EASY case. `EVAL-6` follows this entry.
Where: plans/oct-31/review/glossary.md (GLOS-4) and plans/oct-31/review/evaluation.md (EVAL-6)
Claim: GLOS-4 — "Delete `counted` from the job-record field table … eligibility
stays with the counted job attempt." EVAL-6 — "keep the flag on the job record as
a snapshot of the pre-run job-specification decision."
Problem: the two reports were produced independently and recommend opposite
changes to the same field. Both are consistent with a different canonical
sentence:

- `docs/evaluation/features/job-records/data-models.md:101-103`: "No stored
  result decides eligibility … a job stored result cannot add, remove, or
  relabel one."
- `docs/evaluation/features/job-records/requirements.md:15` and `todo.md:7`: the
  job record gains a `counted` field, fixed from the job specification before
  the run.

The owner must settle whether that flag is a snapshot on the row or whether the
counted job attempt is the only home. Until then `file-trees.md:20` and
`todo.md:7` describe a field the invariant forbids, and `attempt_id` is tracked
nowhere.
Evidence: both entries, and the two canonical passages they quote.
Options:
1. **Snapshot (EVAL-6):** add `counted` and `attempt_id` together, state that
   the job record cannot relabel the pre-run decision, and test both.
2. **Single home (GLOS-4):** delete `counted` from the job-record table; the
   counted job attempt owns eligibility and points at the job record.
Recommendation: option 1, because the requirement and ledger already commit to
the field and the row is per attempt; if the owner prefers one home for
eligibility, option 2 is cleaner but changes a stated requirement.
Confidence: high that the contradiction exists; the choice is the owner's.

### X-4 · The test contract names a requirement id in 16 of 91 headings

*Area: [Cross-cutting](document/areas/cross-cutting.md)*

Class: OPEN
Where: every `docs/**/testing.md` (worst: the seven files with no id at all:
job-records, policy-qualification, cleaning, navigation, window-order,
control-loop, hardware-definition)
Claim: docs/docs-conventions.md pairing rule 4 — "A `testing.md` test names the
requirement or invariant it proves."
Problem: of the 91 `###` test headings in feature `testing.md` files, 16 name a
requirement id. The rest name a behaviour ("A rectangular pane completes inside
its bounds") or, in the scene features, a manual review with no runnable test at
all. The rule is not enforced by a check, and the scene audit (SCX-4) separately
found 67 requirement rows against 21 acceptance scenarios. The result is that a
reader cannot go from a requirement to the test that proves it, which is the
single traceability property the suite exists to provide.
Evidence: counted `###` headings and `[A-Z]{2,4}-\d{3}` matches across all
`docs/**/testing.md`; the per-file split is in `feature-inventory.md`.
Options:
1. Add the id to each heading and enforce it with a small docs check; a test
   that proves only an invariant names that invariant's entry.
2. Relax the rule to "a test names the behaviour it proves", and add a separate
   requirement-to-test index per feature.
Recommendation: option 1. The ids already exist; the missing link is one token
per heading, and a check makes the next test cheaper to place.
Confidence: high
