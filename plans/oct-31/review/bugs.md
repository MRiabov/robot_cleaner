# Bugs: mechanical fixes

Every entry has a mechanical fix: a stale path, a wrong name, a count that
does not match the tree, or a document that contradicts the code it names.
Each carries the verbatim text and its replacement. Nothing here changes a
requirement, a measurement, or a safety rule.

Status (2026-10-31): all open. None is applied. This list is the working
queue; the full evidence for each entry is in the owning area audit, linked
from the `Area` column.

## Index

| Id | Area | Where | Finding |
| --- | --- | --- | --- |
| ROOT-3 | [Root and product](document/areas/root.md) | docs/development-context.md:21 | Development context claims counted job attempts are built; the ledgers say they have no producer |
| ROOT-5 | [Root and product](document/areas/root.md) | docs/development-plan.md:147-152 | The build order still lists the landed docs cutover as a track that must run before step 1 |
| ROOT-7 | [Root and product](document/areas/root.md) | docs/development-plan.md:120-124; docs/docs-conventions.md:321-322 | The plan says every verified step has a verification entry point; the tree has no scripts/verification |
| ROOT-8 | [Root and product](document/areas/root.md) | docs/development-plan.md:29-32 | The plan calls P2 software-only while the PRD and the plan's own rows make it physical product work |
| ROOT-9 | [Root and product](document/areas/root.md) | docs/prd.md:15-18, 22-25; docs/development-plan.md:20-21; AGENTS.md:13-15 | The P0 rate is copied into three documents and two copies drop qualifiers |
| ROOT-12 | [Root and product](document/areas/root.md) | docs/development-context.md:63-64 | The benchmark sentence reports the drive maximum as a brush-contact rate |
| ROOT-13 | [Root and product](document/areas/root.md) | docs/development-plan.md:99 | The frozen EASY suite is defined in panes where the tier is defined in target windows |
| ROOT-14 | [Root and product](document/areas/root.md) | docs/development-plan.md:200-204 | The plan's Open questions section contains a settled decision, not a question |
| GA-6 | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/data-models.md:59 | The data-model index omits five published control-loop models that its owner document defines |
| GA-7 | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/todo.md:9 | The general-architecture ledger keeps a row whose file was deleted two commits before the map landed |
| GA-10 | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/file-trees.md:133 | `file-trees.md` omits five existing documents and directories, including a research subtree three canonical documents link to |
| GA-11 | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/general-architecture/record-readers.md:20 | `record-readers.md` says three stores and three paths; the code enforces four roots, and the "training pair" is not stored |
| GA-14 | [General architecture and infrastructure](document/areas/general-architecture.md) | docs/infrastructure/assets.md:61 | `assets.md` omits the `fetch-o8-catalog` subcommand |
| GLOS-5 | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:1658 | "Step index" names a field that does not exist |
| GLOS-6 | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:673 | "Terrain height map" points at a digest, not the height field |
| GLOS-7 | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:794 | "Frontage grade" mixes an angle with a height difference and a request with a realisation |
| GLOS-10 | [Glossary and vocabulary](document/areas/glossary.md) | docs/glossary.md:846 | `leaf_width_m` is a local variable, so "Opening panel" points at no name |
| SIM-2 | [Simulation core](document/epics/simulation.md) | docs/simulation/ADR.md:66 (also ADR.md:131-132, ADR.md:176-177, | The headline benchmark range mixes a drive number into a brush-contact claim |
| SIM-3 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/io-contracts.md:66-67 | The authoritative spawn invariant forbids what the step, the code, and two tests allow |
| SIM-4 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/02-loading.md:149-154 | The loading stage's `## Fail` codes do not match the validator's codes |
| SIM-5 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/testing/02-loading.md:69-77 | The loading test mirror asserts a case and codes that its module never produces |
| SIM-6 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/02-loading.md:176-179 | The loading stage states the Genesis substep count as the P0 step |
| SIM-7 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/01-assembly.md:10 (also :116) | Assembly says it writes five files and its table lists four |
| SIM-8 | [Simulation core](document/epics/simulation.md) | docs/simulation/steps/io-contracts.md:27-37 | The authoritative sub-step table omits the step output and misassigns stored data |
| SIM-10 | [Simulation core](document/epics/simulation.md) | docs/simulation/ADR.md:60-62 and docs/simulation/todo.md:10 | Genesis is deleted on four different conditions, and the owner's answer is missing from two of them |
| SIM-15 | [Simulation core](document/epics/simulation.md) | docs/simulation/backend-mujoco.md:8-10 | "`mujoco` is not a locked dependency" is false as written |
| SCN-1 | [Scene](document/epics/scene.md) | docs/simulation/scene/README.md:12 | The scene has four artifacts in one document and three in every authority |
| SCN-2 | [Scene](document/epics/scene.md) | docs/simulation/scene/features/glazing/requirements.md:28 | The privacy-glazing requirement falls out of the requirements table |
| SCN-4 | [Scene](document/epics/scene.md) | docs/simulation/scene/features/house-structure/data-models.md:62 | `AggregateCompilationReason` is documented with a refusal code that does not exist |
| SCN-5 | [Scene](document/epics/scene.md) | docs/simulation/scene/features/street-base/data-models.md:13 | Street-base's semantic-id table omits the driveway crossing and a kerb variant |
| SCN-8 | [Scene](document/epics/scene.md) | docs/simulation/scene/features/terrain/data-models.md:59 | The terrain profile invariant cites a field the model does not have |
| SCN-9 | [Scene](document/epics/scene.md) | docs/simulation/scene/README.md:42 | The scene's “requirements it proves” list omits two requirements the run proves |
| SCN-13 | [Scene](document/epics/scene.md) | docs/simulation/scene/features/street-base/requirements.md:22 | Street-base's ownership requirement is anchored to the corpus-split requirement |
| SCX-5 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/backyard/file-trees.md:32`, | Every scene feature file-tree names a test home with no tier segment |
| SCX-9 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/backyard/README.md:32` | Backyard README claims to consume two models its own documents produce |
| SCX-11 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/imported-assets/requirements.md:61` | Imported-assets requirements render the last row as a table header |
| SCX-12 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/imported-assets/requirements.md:33` | The collision enum is spelled three ways, and the requirement uses a name that does not exist |
| SCX-13 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/front-garden/data-models.md:20-21` | The region-tree table mixes two data models and omits the connection model |
| SCX-14 | [Scene](document/epics/scene.md) | `docs/simulation/scene/features/vegetation/data-models.md:23-25` | `tree_assembly_lifts` is described as a data contract it is not |
| POL-3 | [Policy epic](document/epics/policy.md) | docs/policy/features/cleaning/testing.md:9 | Cleaning integration tests are described as using the real stability evaluator and a fixed-seed scene |
| POL-4 | [Policy epic](document/epics/policy.md) | docs/policy/features/navigation/verification.md:24 (also testing.md:8-10) | Navigation verification cites a manual smoke that disclaims route execution |
| POL-5 | [Policy epic](document/epics/policy.md) | docs/policy/features/window-order/testing.md:16 (also :35, :59) | Window-order testing.md misdescribes the fixture, the replay test, and a window outcome |
| POL-6 | [Policy epic](document/epics/policy.md) | docs/policy/architecture.md:227 (also docs/glossary.md:1008; docs/policy/todo.md:7) | ADR 02 replaced the task with a capability, but the request and todo still say task |
| POL-7 | [Policy epic](document/epics/policy.md) | docs/policy/features/cleaning/README.md:12 | Cleaning says it starts after MAST_OPERATION; the workflow starts in STABILIZING and enters it |
| POL-10 | [Policy epic](document/epics/policy.md) | docs/policy/features/navigation/README.md:49 (also file-trees.md:38) | Navigation says window order supplies approach poses; it does not |
| POL-15 | [Policy epic](document/epics/policy.md) | docs/policy/features/navigation/file-trees.md:43 (also cleaning/file-trees.md:50) | File-trees generated filenames do not match the CLI |
| RT-1 | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/stability/requirements.md:18 | The stability refusal threshold is 20 N·m too high |
| RT-2 | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/stability/README.md:36 | The stability review artifacts are claimed at a path nothing writes to |
| RT-6 | [Runtime epic](document/epics/runtime.md) | docs/runtime/safety-review.md:76 | The safety-review reader instructions name a refusal as a machine stop and are numbered 1, 2, 3, 4, 4 |
| RT-7 | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/command-authorization/contract.md:8 | `CommandResultStatus` is consumed across epics but is not published |
| RT-8 | [Runtime epic](document/epics/runtime.md) | docs/runtime/features/stability/requirements.md:17 | Requirement 5 requires a pose freshness no data model can express |
| RT-13 | [Runtime epic](document/epics/runtime.md) | docs/runtime/todo.md:7 | Two runtime ledger rows misstate the code they ask the owner to change |
| EVAL-7 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/job-records/data-models.md:86-88` | The non-completed-invocation invariant contradicts the `UNSUPPORTED` path |
| EVAL-8 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/job-records/README.md:64`, `file-trees.md:40`, | `ProviderKind` is attributed to the policy epic, but evaluation owns it |
| EVAL-9 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/README.md:14` | The policy qualification report link contains a space and never parses |
| EVAL-10 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/policy-qualification/data-models.md:42-51` | "Manifest reservation" is one table for three models and omits `PopulationEntry` |
| EVAL-12 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/job-records/file-trees.md:19-20` | The planned code and test paths contradict the move map and the tree rule |
| EVAL-13 | [Evaluation epic](document/epics/evaluation.md) | `docs/evaluation/features/job-records/data-models.md:26-32` | The episode-trace table puts `RawTraceRecord` fields on `RawTrace` |
| HDL-7 | [Hardware](document/areas/hardware.md) | `docs/hardware/mechanism.md:212`, `docs/hardware/ADR.md:205` | The face-travel angle is 50°, not 73° |
| HDL-8 | [Hardware](document/areas/hardware.md) | `docs/hardware/todo.md:7` | The todo conflates the joint coordinate with the angle above ground |
| HDL-9 | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/data-models.md:23`, `docs/simulation/hardware-defi... | The visual-only row denies inertia the URDF actually has |
| HDL-10 | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/requirements.md:26`, `docs/simulation/hardware-def... | The brush budget is required and tested but never declared |
| HDL-11 | [Hardware](document/areas/hardware.md) | `docs/simulation/hardware-definition/testing.md:7` | "Three checks run today" is two |
| REF-5 | [Reference, paper, and shared](document/areas/reference.md) | docs/shared/README.md:24 | The published-vs-produced table names models that do not exist |
| REF-8 | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/realistic-rendering-pipeline-requirements.md:45 | The rendering checklist restates an out-of-date asset budget |
| REF-9 | [Reference, paper, and shared](document/areas/reference.md) | docs/paper/window-cleaner-paper.tex:179 | The manuscript states the target with the wrong unit and a banned term |
| REF-10 | [Reference, paper, and shared](document/areas/reference.md) | docs/simulation/scene/reference/procedural-environments/README.md:39 | A decision is cited without a link or number |
| REF-11 | [Reference, paper, and shared](document/areas/reference.md) | docs/development-context.md:91 | The grade range is attributed to research that disclaims grades |
| REF-12 | [Reference, paper, and shared](document/areas/reference.md) | docs/shared/geometry/primitives/README.md:16 | The primitive table is incomplete against the geometry module |
| X-1 | [Cross-cutting](document/areas/cross-cutting.md) | docs/simulation/ADR.md:213-215; docs/simulation/scene/ADR.md:48-50 | Two ADRs carry `## Open questions` with the body `None.` |

---

## Root and product

### ROOT-3 · Development context claims counted job attempts are built; the ledgers say they have no producer

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-context.md:21
Claim: "Evaluation | Built as contracts: job record, episode trace, the three
readers, policy qualification and challenge sets, counted job attempts"
Problem: The evaluation ledgers record the opposite for the counted attempt:
the `counted` field is missing from `JobEvaluation`, nothing writes a row for an
attempt that produced no result, and the job tier/complications that the
acceptance ladder needs do not exist. `JobTier`, `JobComplication`, and
`tier_rates` appear in no source or test file, and `counted`/`attempt_id` appear
in no source file. "Built as contracts" therefore overstates the delivered
state and hides the two rows that block the ladder.
Evidence: `docs/evaluation/features/job-records/todo.md:9` ("Add the required
`counted` field"); `docs/evaluation/features/policy-qualification/todo.md:9-10`
("the counted job attempts have no producer"; job tier/complications missing);
`rg 'JobTier|JobComplication' src tests` and `rg 'counted|attempt_id' src`
return nothing.
Fix:
Old:
`| Evaluation | Built as contracts: job record, episode trace, the three readers, policy qualification and challenge sets, counted job attempts |`
New:
```text
| Evaluation | Partly built as contracts: the job record and episode trace shapes, the three readers, and the policy qualification and challenge sets. The `counted` field, the job tier and complications, the counted-attempt producer, and the report arithmetic are open in the evaluation ledgers |
```
Confidence: high

### ROOT-5 · The build order still lists the landed docs cutover as a track that must run before step 1

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-plan.md:147-152
Claim: "Two tracks run before step 1, and neither is a step. - The docs
cutover's last PR: the structure and link tests, the three banned-pattern
tests, and the `AGENTS.md` cleanup."
Problem: `development-context` says the cutover has landed and that the tree,
links, size limits, and feature document sets are gated in pre-commit and CI;
the gates it names are in `.pre-commit-config.yaml` and `ci.yml`. The plan
therefore tells the owner that a finished track is still ahead of the build
order, and its count of two tracks is stale: only the code restructure remains.
Evidence: development-context:29-34; pre-commit hooks `docs-structure`, `glossary`,
`dont-say`; `ci.yml` steps 47-70; `plans/oct-29/docs-cutover.plan.md:10-15`
(PRs 1-4 merged, PR 5 adds the gates, which the tree now has).
Fix:
Old:
```text
Two tracks run before step 1, and neither is a step.

- The docs cutover's last PR: the structure and link tests, the three
  banned-pattern tests, and the `AGENTS.md` cleanup. It closes the document set
  the code restructure reads.
```
New:
```text
One track runs before step 1, and it is not a step. The docs cutover has
landed; the code restructure is what remains.
```
Confidence: high

### ROOT-7 · The plan says every verified step has a verification entry point; the tree has no scripts/verification

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-plan.md:120-124; docs/docs-conventions.md:321-322
Claim: "Each of those steps carries a case table in its `verification.md` and an
entry point in `scripts/verification/<epic>/.../<feature>/`" / "A script with no
document, or a document naming a script that does not exist, fails the docs
check."
Problem: `scripts/verification/` does not exist. The feature `verification.md`
files say the entry point is at that path "when that tree exists" or "when it
does", so they do not claim it exists; the plan does. The conventions also
promise a bijection check, but no script under `scripts/development/` reads
`scripts/verification/`, and the cutover plan explicitly deferred the check
because "the verification tree does not exist yet, so the check has no subject".
Evidence: `ls scripts/verification` -> no such directory; `ls scripts` has no
`verification`; `rg 'verification|scripts' scripts/development/checks/docs/check_docs_structure.py`
finds only the `verification.md` heading set; `plans/oct-29/docs-cutover.plan.md`
(Out of scope, PR 5).
Fix:
Old (plan):
```text
- Each of those steps carries a case table in its `verification.md` and an
  entry
  point in `scripts/verification/<epic>/.../<feature>/`, so the review is
  repeatable instead of a session someone happened to run
```
New:
```text
- Each of those steps carries a case table in its `verification.md`. The entry
  point under `scripts/verification/<epic>/.../<feature>/` lands with the
  verification tree, and the feature's `verification.md` names it then, so the
  review is repeatable instead of a session someone happened to run
```
Old (conventions):
```text
`scripts/verification/`. A script with no document, or a document naming a
script that does not exist, fails the docs check.
```
New:
```text
`scripts/verification/`. When the verification tree exists, a script with no
document, or a document naming a script that does not exist, fails the docs
check; until then the pairing is a review rule.
```
Confidence: high

### ROOT-8 · The plan calls P2 software-only while the PRD and the plan's own rows make it physical product work

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-plan.md:29-32
Claim: "P0 and P1 are software only, and P2 is the same policy measured on the
mixed set."
Problem: The PRD defines P2 as the 90% mixed bar **and** "the physical product
work that follows it: hardware, firmware, edge deployment, applications ...".
The plan's own rows 20-22 are P2 bench prototype, mobile prototype, and field
trial. So P2 is software-only in the plan's prose and physical work in its
table, and a reader cannot tell whether steps 20-22 are in the P2 tier or after
it.
Evidence: prd.md:22-25; development-plan.md:106-108; development-principles:136-144
(the P0/P2 line puts physical firmware and packaging on the P2 side).
Fix:
Old:
```text
P0 and P1 are software only, and P2 is the same policy measured on the mixed
set. They validate the policy, the runtime, the safety and stability limits, the
simulation, and business-relevant job execution in simulation. They claim no
physical readiness and no real cleaning quality.
```
New:
```text
P0 and P1 are software only. The P2 gate is the same policy measured on the
mixed set, and the physical product work that follows it is steps 20 to 22.
These tiers validate the policy, the runtime, the safety and stability limits,
the simulation, and business-relevant job execution in simulation. They claim no
physical readiness and no real cleaning quality.
```
Confidence: high

### ROOT-9 · The P0 rate is copied into three documents and two copies drop qualifiers

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/prd.md:15-18, 22-25; docs/development-plan.md:20-21; AGENTS.md:13-15
Claim: "at least `80 %` of the required panes in `70 %` of them" (PRD summary
and plan) versus the ladder's "required, reachable, in-scope panes".
Problem: The P0 measure exists three times. Both summaries drop "reachable,
in-scope", so a pane that cannot be reached counts against the 80% under the
summary and not under the authoritative ladder (prd.md:313-320, AUT-011:223).
The P2 summary also drops "overall and in every mandatory job condition quota"
and "frozen, never-tuned", which the ladder and AUT-009 require. AGENTS.md keeps
only the 30% half and omits the pane-coverage alternative entirely. The copies
are therefore not equivalent statements of the measure.
Evidence: prd ladder lines 313-320; AUT-009/011 rows 221-223; prd P2 bullet
22-25; plan 20-21; AGENTS 13-15.
Fix: make the summaries match the ladder, or replace them with links. Three
exact edits:
Old (prd.md, P0):
```text
- **P0**: the simple baseline, judged on `EASY` jobs — a front-only job with
  three or four target windows, no rear targets, no route-blocking complication,
  and level or gently sloped ground — at a target of `30 %` full-job success, or
  at least `80 %` of the required panes in `70 %` of them.
```
New:
```text
- **P0**: the simple baseline, judged on `EASY` jobs — a front-only job with
  three or four target windows, no rear targets, no route-blocking complication,
  and level or gently sloped ground — at a target of `30 %` full-job success, or
  at least `80 %` of the required, reachable, in-scope panes in `70 %` of them.
```
Old (prd.md, P2):
```text
- **P2**: the whole mixed policy qualification dataset at a target of `90 %`
  full-job success, and the physical product work that follows it: hardware,
  firmware, edge deployment, applications for the field technician and the
  remote supervisor, commercial features, and transfer engineering.
```
New:
```text
- **P2**: the whole mixed, frozen, never-tuned policy qualification dataset at
  a target of `90 %` full-job success overall and in every mandatory job
  condition quota, and the physical product work that follows it: hardware,
  firmware, edge deployment, applications for the field technician and the
  remote supervisor, commercial features, and transfer engineering.
```
Old (development-plan.md, P0):
```text
- **P0**, the simple baseline: at least `30 %` of `EASY` jobs complete, or at
  least `80 %` of the required panes in `70 %` of them.
```
New:
```text
- **P0**, the simple baseline: at least `30 %` of `EASY` jobs complete, or at
  least `80 %` of the required, reachable, in-scope panes in `70 %` of them.
```
Then add the ladder's pane alternative to AGENTS.md:13-15, which states only the
30% half of P0.
Confidence: high

### ROOT-12 · The benchmark sentence reports the drive maximum as a brush-contact rate

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-context.md:63-64
Claim: "MuJoCo ... steps at `4.5` to `15` times real time with the brush in
contact, in about `129 MB`"
Problem: In the experiment's seed-801 table the brush-in-contact (Clean) column
is 4.5x, 7.6x, and 11.9x; 15.2x is the Drive column at the 5 ms timestep. The
sentence takes the largest drive number and attributes it to contact, so the
quoted performance envelope is wrong in the one document that says what is
measured.
Evidence: `docs/simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md`
("A real scene with brush contact: seed 801", table rows 2 ms/3.3 ms/5 ms).
Fix:
Old:
```text
- MuJoCo compiles a representative scene in `4.4` to `7.4 ms` and steps at `4.5`
  to `15` times real time with the brush in contact, in about `129 MB`, against
  Genesis at `98.7` to `220.6 s` to build and below real time.
```
New:
```text
- MuJoCo compiles a representative scene in `4.4` to `7.4 ms`, steps at `4.5`
  to `11.9` times real time with the brush in contact, and drives at `6.2` to
  `15.2` times real time on the same scene, in about `129 MB`, against Genesis at
  `98.7` to `220.6 s` to build and below real time.
```
Confidence: high

### ROOT-13 · The frozen EASY suite is defined in panes where the tier is defined in target windows

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-plan.md:99
Claim: "The frozen EASY policy qualification suite ... front elevation, three
or four panes, level ground, approach"
Problem: The EASY tier is three or four **target windows** on one elevation
(prd.md:15-18 and AUT-011:223; glossary job tier). A window can hold several
panes, and the glossary says a window counts once for the tier and once per pane
in job completion. "Three or four panes" therefore describes a different, much
smaller suite than the frozen tier, and the plan is the document that fixes the
suite for the measurement.
Evidence: glossary job tier (EASY definition and the window/pane counting
sentence); prd AUT-011; the plan row.
Fix:
Old:
```text
| 13 | The frozen EASY policy qualification suite (`evaluation/features/policy-qualification/README.md`): front elevation, three or four panes, level ground, approach | Frozen manifests and a determinism test | P0 | simulation, evaluation |
```
New:
```text
| 13 | The frozen EASY policy qualification suite (`evaluation/features/policy-qualification/README.md`): front elevation, three or four target windows, level ground, approach | Frozen manifests and a determinism test | P0 | simulation, evaluation |
```
Confidence: high

### ROOT-14 · The plan's Open questions section contains a settled decision, not a question

*Area: [Root and product](document/areas/root.md)*

Class: BUG
Where: docs/development-plan.md:200-204
Claim: "The scene keeps generated families rather than an anchor-to-frame
arrangement. That decision is revisited if scene-integrity findings stay high"
Problem: The section is for questions the owner has not settled. This line
states the decision that already holds, adds a revisit trigger, and duplicates
`simulation/scene/ADR.md` entry 01. It is not a question, and it gives the plan
a second home for a decision the scene ADR owns.
Evidence: `docs/simulation/scene/ADR.md:01` ("Scenes are built from generated
families and imported assets"); docs-conventions:461-480 (open questions are
questions and never a plan or a decision restated).
Fix: delete the section. If the revisit trigger is real, add one sentence to
scene ADR 01 in the same change; a decision's revisit condition belongs with the
decision.
Old:
```text
## Open questions

- The scene keeps generated families rather than an anchor-to-frame arrangement.
  That decision is revisited if scene-integrity findings stay high
  (scene ADR 01 (`simulation/scene/ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets`)).
```
New: (delete the block; the document ends with its "What this document does not
own" section)
Confidence: high

---

## General architecture and infrastructure

### GA-6 · The data-model index omits five published control-loop models that its owner document defines

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: BUG
Where: docs/general-architecture/data-models.md:59
Claim:
> | `PolicyObservation`, `ChannelState`, `ObservationChannelReason` | what the policy sees, including what it cannot | runtime (`../runtime/features/control-loop/data-models.md`) |

Problem: `docs/runtime/features/control-loop/contract.md` publishes
`ObservationIdentity`, `CameraCalibration`, `ObservationChannel`,
`SensorChannelCapture`, `MeasuredRobotState`, and `SensorCaptureStatus` to "the
policy epic and the evaluation epic". The owner document
`docs/runtime/features/control-loop/data-models.md` defines all six (lines 33-64,
and `SensorCaptureStatus` under `## Enums`). The index lists only
`PolicyObservation`, `ChannelState`, and `ObservationChannelReason`, so a consumer
looking up who owns the channel identity or the measured robot state finds
nothing. The conventions require the index to list every published data model
with its owner (`docs-conventions.md:161-163`).

Evidence: read `control-loop/contract.md:1-20`,
`control-loop/data-models.md:1-100`, `data-models.md:44-61`.

Fix: insert one row after line 59:

```markdown
| `PolicyObservation`, `ChannelState`, `ObservationChannelReason` | what the policy sees, including what it cannot | runtime (`../runtime/features/control-loop/data-models.md`) |
| `ObservationIdentity`, `CameraCalibration`, `ObservationChannel`, `SensorChannelCapture`, `MeasuredRobotState`, `SensorCaptureStatus` | the channel identity, calibration, measured values, and capture outcome | runtime (`../runtime/features/control-loop/data-models.md`) |
```
Confidence: high

### GA-7 · The general-architecture ledger keeps a row whose file was deleted two commits before the map landed

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: BUG
Where: docs/general-architecture/todo.md:9
Claim:
> | The held-back refactor document | Delete `plans/oct-29/python-package-hierarchy-refactor.md` once the module inventory it carries has been used to write the move map. | The package restructure |

Problem: the file does not exist. Git shows commit `3da96871` ("plans: delete the
package-hierarchy inventory the map consumed") removed it, and the map it fed now
has 266 code rows (209 decided, 57 proposed). The condition in the row is
satisfied and the file is already gone, so the row is a completed action that the
conventions say to delete (`docs-conventions.md:633-639`).

Evidence: `ls plans/oct-29/` (no such file); `git log --all --
plans/oct-29/python-package-hierarchy-refactor.md` (deletion commit); parsed
`scripts/development/checks/folder_structure/move-map.json` (266 rows).

Fix: delete line 9.
Confidence: high

### GA-10 · `file-trees.md` omits five existing documents and directories, including a research subtree three canonical documents link to

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: BUG
Where: docs/general-architecture/file-trees.md:133
Claim:
> `verification.md`, and `ci-cd.md`. `infrastructure/` holds `README.md`,
> `ADR.md`, `compute.md`, `assets.md`, and `rendering.md`. `hardware/` holds
> `images/`, and `research/base-internal-mass-layout/`. `reference/` holds
> `README.md`, `ADR.md`, and `procedural-environments/`. `todo/` holds
> `README.md` and `ADR.md`; the feature actions live beside their features.

Problem: four existing files and one directory are missing from the one map the
conventions say names every directory and the documents it holds:
`docs/infrastructure/todo.md`, `docs/hardware/todo.md`,
`docs/todo/implementation-naming.md` (indexed by `todo/README.md:40`), and
`docs/hardware/research/mast-reach-limits/` (linked from `prd.md:526`,
`hardware/README.md:55`, `hardware/stability.md:256`, `hardware/mechanism.md:74`,
and `hardware/ADR.md:121`). The general-architecture list already includes
`todo.md`, so the omission is inconsistent rather than a rule. The epic document
tables (`:96-104`) also omit each epic's `todo.md`.

Evidence: `find docs -name todo.md`; `ls docs/hardware/research` (two
subtrees); `rg mast-reach-limits docs`; read `file-trees.md:131-140` and
`todo/README.md:20-40`.

Fix: exact edits.
- Replace lines 133-138 with:
  `\`verification.md\`, and \`ci-cd.md\`. \`infrastructure/\` holds \`README.md\`,`
  `\`ADR.md\`, \`compute.md\`, \`assets.md\`, \`rendering.md\`, and \`todo.md\`. \`hardware/\``
  `holds \`README.md\`, \`ADR.md\`, \`architecture.md\`, \`mechanism.md\`, \`stability.md\`,`
  `\`images/\`, \`research/base-internal-mass-layout/\`, and`
  `\`research/mast-reach-limits/\`. \`reference/\` holds \`README.md\`, \`ADR.md\`, and`
  `\`procedural-environments/\`. \`todo/\` holds \`README.md\`, \`ADR.md\`, and`
  `\`implementation-naming.md\`; the feature actions live beside their features.`
- After line 110 ("describes how they fit together and links to them."), add:
  "Each epic's open work is its `todo.md`, indexed by
  the todo index (`../todo/README.md`)."
Confidence: high

### GA-11 · `record-readers.md` says three stores and three paths; the code enforces four roots, and the "training pair" is not stored

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: BUG
Where: docs/general-architecture/record-readers.md:20
Claim:
> **Three readers, three stores.** The separation is physical: three types, three
> paths, and three serializers.

Problem: `episode_storage.py` requires four distinct roots
(`EpisodeStorageLayout.require_distinct_roots`: `policy_root`, `training_root`,
`evaluator_root`, `trace_root`) and `SeparatedEpisodeStores` constructs four
stores: `PolicyObservationStore`, `TrainingTruthStore`, `EvaluatorTruthStore`,
and `RawTraceStore`. `tests/general/simulation/test_separated_episode_storage.py:94`
asserts that two roots that resolve to the same path are refused with
`ROOTS_NOT_PHYSICALLY_SEPARATE`. A reader implementing "three paths" would fail
that test. Separately, line 5 lists "the training pair" as a stored result, but
the pair is the authorized join (`AuthorizedTrainingPair`, constructed by
`AuthorizedTrainingReader.read`); the stored record is `TrainingTruthRecord`, and
the evaluator's is `EvaluatorTruthRecord`.

Evidence: read `src/robot_cleaner/simulation/evaluation/episode_storage.py:27-49`,
`:95-210`, `:318-326`; read `evaluation/evidence/truth.py:23-90`; read
`test_separated_episode_storage.py:80-100`.

Fix: two edits.
- Replace lines 5-6:
  old:
  `record, the policy observation record, the training pair, and the evaluator`
  `record. The reader owns the type, its storage, and its serializer, because an`
  new:
  `record, the policy observation record, the training truth record, and the`
  `evaluator truth record. The reader owns the type, its storage, and its`
  `serializer, because an`
- Replace lines 20-21:
  old:
  `**Three readers, three stores.** The separation is physical: three types, three`
  `paths, and three serializers. It is not one type with a field that`
  new:
  `**Three readers, four stores.** The separation is physical: three reader`
  `types, three reader paths, three serializers, and the append-only episode`
  `trace in its own fourth root. It is not one type with a field that`
Confidence: high

### GA-14 · `assets.md` omits the `fetch-o8-catalog` subcommand

*Area: [General architecture and infrastructure](document/areas/general-architecture.md)*

Class: BUG
Where: docs/infrastructure/assets.md:61
Claim:
> | `fetch` | fetch and hash-check a lock into the shared ignored cache |
> | `fetch <lock> <directory>` | fetch a lock into an explicit ignored directory |

Problem: `scripts/assets/asset_store.py:107-112` defines a fifth subcommand,
`fetch-o8-catalog`, with `manifest`, optional `output_root`, and `--profile`.
The page says "Every subcommand runs as ... `asset_store.py <subcommand>`" and
then lists four, so a reader cannot discover the O8 materialization path through
this page. The `--help` output confirms the five parsers:
`publish-tree`, `publish-o8-catalog`, `verify`, `fetch`, `fetch-o8-catalog`.

Evidence: read `scripts/assets/asset_store.py:78-230`; ran
`asset_store.py --help`.

Fix: insert a row after line 64:
old:
`| \`fetch <lock> <directory>\` | fetch a lock into an explicit ignored directory |`
new:
`| \`fetch <lock> <directory>\` | fetch a lock into an explicit ignored directory |`
`| \`fetch-o8-catalog\` | materialize the imported catalog with portable paths at an explicit profile |`
Confidence: high

---

## Glossary and vocabulary

### GLOS-5 · "Step index" names a field that does not exist

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: BUG
Where: docs/glossary.md:1658
Claim: "`In code:` the `step_index` field on step-scoped records, and
`sequence_id`."
Problem: no record carries `step_index`. Every occurrence in `src/` is a local
loop variable in the Genesis adapter. The current carrier of the monotonic
counter is `sequence_id` on `RawTraceRecord` and on `ObservationJoinKey`. As
written the entry sends a reader to a field they will never find.
Evidence: `rg -n "step_index" src/robot_cleaner` returns nine hits, all
`for step_index in range(...)` in
simulation/genesis/{environment/review/spawn_qualification.py,
robot/manipulation/motion.py, robot/locomotion/motion.py}. `sequence_id` is the
step counter at src/robot_cleaner/evaluation/evidence/trace.py:30 and
:evaluation/evidence/truth.py:19, and the job-records data model already calls it
"monotonic step index" (docs/evaluation/features/job-records/data-models.md:31).
Fix:
old:
```
`In code:` the `step_index` field on step-scoped records, and `sequence_id`.
```
new:
```
`In code:` the `sequence_id` field on `RawTraceRecord` and on
`ObservationJoinKey`.
```
Confidence: high

---

### GLOS-6 · "Terrain height map" points at a digest, not the height field

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: BUG
Where: docs/glossary.md:673
Claim: "The single scene-wide height field the whole job site rests on. ...
`In code:` `terrain_heightmap_digest`."
Problem: a digest is the identity of the map, not the map. The field the
definition describes is `HeightFieldTerrain`, with origin, sample spacing,
vertical scale, and `height_samples`; the glossary sends the reader to a 64-hex
string instead.
Evidence: src/robot_cleaner/scene/model/residential/environment.py:131
(`class HeightFieldTerrain`, `height_at_m`); the digest appears only as a
manifest/evidence identity
(src/robot_cleaner/simulation/genesis/environment/loading.py:126,
src/robot_cleaner/evaluation/evidence/environment_qualification.py:94). The
terrain data model names the map `HeightFieldTerrain` and says "the digest of
this data model is the manifest's terrain identity"
(docs/simulation/scene/features/terrain/data-models.md:18-20).
Fix:
old: `` `In code:` `terrain_heightmap_digest`. ``
new:
```
`In code:` `HeightFieldTerrain`; its identity in the manifest is
`terrain_heightmap_digest`.
```
Confidence: high

---

### GLOS-7 · "Frontage grade" mixes an angle with a height difference and a request with a realisation

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: BUG
Where: docs/glossary.md:794
Claim: "The height difference between the road datum and the house pad across
the frontage. Positive grade means the house sits above the road. ...
In code: `frontage_grade_deg`."
Problem: two errors in four lines. (1) A grade is an angle; the definition gives
it in metres, while the field is in degrees and the realised rise is a different
field in metres. (2) `frontage_grade_deg` is the *requested* band: the terrain
model caps the realised rise at `1.5 m` and records it as
`frontage_target_rise_m`, and its invariant says "the requested grade and the
realised macro grade are separate fields and neither is derived from the other".
So the definition describes the realised quantity and points at the requested
one. The `In code:` line also lacks backticks, which is why GLOS-3 never checked
it.
Evidence: src/robot_cleaner/scene/model/residential/environment.py:184-190
(comment: "Requested signed terrain-severity band ... the resulting signed macro
grade separately from this request"); field `frontage_grade_deg` at :188 and
`frontage_target_rise_m` at :190;
docs/simulation/scene/features/terrain/data-models.md:45-47, :59;
docs/simulation/scene/features/terrain/requirements.md:17 (`-30` to `+30`
degrees requested, realised difference never above `1.5 m`).
Fix:
old:
```
#### Frontage grade

The height difference between the road datum and the house pad across the
frontage. Positive grade means the house sits above the road. It decides
approach, access, and stability, and it is the job site relationship Irish
houses vary most.

In code: `frontage_grade_deg`.
```
new:
```
#### Frontage grade

The slope of the frontage between the road datum and the house pad, requested as
an angle in degrees and realised as a rise in metres, capped at `1.5 m`.
Positive grade means the house sits above the road. It decides approach, access,
and stability, and it is the job site relationship Irish houses vary most.

`In code:` `frontage_grade_deg` is the request and `frontage_target_rise_m` is
the realised rise.
```
Confidence: high

---

### GLOS-10 · `leaf_width_m` is a local variable, so "Opening panel" points at no name

*Area: [Glossary and vocabulary](document/areas/glossary.md)*

Class: BUG
Where: docs/glossary.md:846
Claim: "`In code:` `open_leaf`, `closed_leaf`, `leaf_width_m`."
Problem: `open_leaf` and `closed_leaf` are real fields (on the three
`*MotionGeometry` dataclasses), but `leaf_width_m` is computed inside three
different functions and stored nowhere. A reader looking for the opening panel's
width finds no field. (This is also the evidence for GLOS-3: the check passes
because the string exists.)
Evidence: rg shows `leaf_width_m` only as a local at
simulation/environment/residential/generation/site/extensions.py:503,
.../site/frontage_layout.py:461, and
.../architecture/openings.py:712. The declared fields are at
src/robot_cleaner/scene/geometry/operable_windows.py:61-82.
Fix:
old: "`In code:` `open_leaf`, `closed_leaf`, `leaf_width_m`."
new: "`In code:` `open_leaf` and `closed_leaf` on the motion-geometry records;
the leaf width is derived from the opening."
Confidence: high

---

---

## Simulation core

### SIM-2 · The headline benchmark range mixes a drive number into a brush-contact claim

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/ADR.md:66 (also ADR.md:131-132, ADR.md:176-177,
docs/simulation/backend-mujoco.md:57, :94)
Claim: "MuJoCo compiled the same scenes in 4.4-7.4 ms and stepped at 4.5-15x
real time with the brush in contact"
Problem: The recorded output has no 15x brush-contact measurement. Clean (brush
on glass) runs 4.5x at 2 ms, 7.6x at 3.3 ms, 11.9x at 5 ms; 15.2x is the
*drive* rate at 5 ms, and 19.9x driving is in the synthetic sweep. ADR 09 makes
it worse by attributing the range to the five-`2 ms`-substep design, where the
measured clean rate is 4.5x. The numbers are copied into three decisions and two
sections of the backend document instead of being linked, which is the failure
the experiments README forbids.
Evidence:
`experiments/2026-10-29-mujoco-cpu-benchmark.md:166-171` (seed 801: clean 4.5 /
7.6 / 11.9, drive 6.2 / 10.5 / 15.2); `:184-190` (synthetic); `:127-130`.
`docs/development-context.md:63-65` repeats the same range (outside this area,
fix with the same edit).
Fix:
`ADR.md:66` old "stepped at 4.5-15x real time with the brush in contact, in about 129 MB"
→ "stepped at 4.5 to 11.9x real time with the brush in contact and 6.2 to 15.2x driving, in about 129 MB"
`ADR.md:131-132` old "compiles them in `7.4 ms` while stepping `4.5` to `15`\ntimes real time with the brush in contact"
→ "compiles them in `7.4 ms` while stepping `4.5` to `11.9`\ntimes real time with the brush in contact and `6.2` to `15.2` times real time\ndriving"
`ADR.md:176-177` old "and measured `4.5` to `15` times\nreal time with the brush in contact."
→ "and measured `4.5` to `11.9` times\nreal time with the brush in contact across its `2`, `3.3`, and `5 ms`\ntimesteps."
`backend-mujoco.md:57-58` old "benchmark measured 4.5 to 15 times real time with the brush in contact at 2,\n3.3, and 5 ms steps"
→ "benchmark measured 4.5 to 11.9 times real time with the brush in contact,\nand 6.2 to 15.2 driving, at 2, 3.3, and 5 ms steps"
`backend-mujoco.md:94-95` old "stepped at 4.5 to 15 times real time with the brush\nin contact, in about 129 MB"
→ "stepped at 4.5 to 11.9 times real time with the brush\nin contact and 6.2 to 15.2 driving, in about 129 MB"
Confidence: high

---

### SIM-3 · The authoritative spawn invariant forbids what the step, the code, and two tests allow

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/io-contracts.md:66-67
Claim: "**The spawn is read, never chosen.** Loading uses the manifest's default
spawn candidate and fails on any other id; it never searches for a workable
pose."
Problem: `io-contracts.md` is declared authoritative, and on this point it is
the outlier. The loading Step document accepts "an optional requested spawn
candidate id", the end-to-end table says the step validates "the requested
spawn", `RegisteredEnvironmentFactory.validate` resolves
`request.requested_spawn_candidate_id or registered.default_spawn_candidate_id`,
and a test asserts that an unqualified requested id is refused while a
qualified non-default id would be accepted. As written, the invariant says a
request for any non-default id must fail, which is neither the design nor the
code.
Evidence: `steps/02-loading.md:34-36,108-113`; `steps/00-end-to-end.md:42`;
`src/robot_cleaner/simulation/environment/factory.py:463-473`;
`tests/general/simulation/test_environment_factory.py:487-508`.
Fix: old →
"- **The spawn is read, never chosen.** Loading uses the requested spawn
  candidate when the request names one and the manifest's default otherwise,
  fails on any id the manifest does not list as qualified, and never searches
  for a workable pose."
Confidence: high

---

### SIM-4 · The loading stage's `## Fail` codes do not match the validator's codes

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/02-loading.md:149-154
Claim: "An unreadable registration, or one that does not name the requested
manifest, raises `NEUTRAL_MANIFEST_MISMATCH`. A spawn id that the manifest's
access plan does not list raises `LOAD_SPAWN_NOT_ADMITTED`"
Problem: Three defects in the failure contract. (1) A registration that does not
name the requested manifest raises `NEUTRAL_MANIFEST_NOT_REGISTERED`, not
`NEUTRAL_MANIFEST_MISMATCH` (which fires for an unreadable registration or an
invalid neutral manifest). (2) An unqualified spawn on the validation path
raises `UNKNOWN_OR_INCOMPATIBLE_SPAWN`; `LOAD_SPAWN_NOT_ADMITTED` is the loader's
second name for the same refusal, which makes one concept two codes — the
homonym the docs conventions forbid. (3) The section omits codes that fire on
this path: `SIDECAR_MISMATCH`, `SPAWN_SOURCE_MISMATCH`, `ASSET_CLOSURE_MISMATCH`
(until ADR 10 lands), and the loader's `LOAD_SENSOR_RIG_REVISION_MISMATCH` and
`LOAD_ROBOT_ENTITY_KIND_MISMATCH`.
Evidence: `factory.py:131-140,443-473`; `residential/source.py:108-118,124-133`;
`genesis/environment/loading.py:205,209,211,443-454`;
`tests/environment_generation/test_residential_environment_source.py:88-136`;
`tests/general/simulation/test_environment_factory.py:487-508` (the only spawn
test asserts `UNKNOWN_OR_INCOMPATIBLE_SPAWN`).
Fix:
`02-loading.md:149-150` old "An unreadable registration, or one that does not name the requested\n  manifest, raises `NEUTRAL_MANIFEST_MISMATCH`."
→ "An unreadable or invalid registration or neutral manifest raises
  `NEUTRAL_MANIFEST_MISMATCH`; a missing, changed, or unregistered neutral
  manifest raises `NEUTRAL_MANIFEST_NOT_REGISTERED`."
`02-loading.md:151-154` old "A spawn id that the manifest's access plan does not list raises\n  `LOAD_SPAWN_NOT_ADMITTED`; a listed spawn whose recorded frame the builder\n  cannot resolve raises `LOAD_SPAWN_SOURCE_MISMATCH`. Both are refused before\n  the scene is created."
→ "A spawn id that the manifest's access plan does not list raises
  `UNKNOWN_OR_INCOMPATIBLE_SPAWN`; a serialized registration whose spawn list
  the manifest does not derive raises `SPAWN_SOURCE_MISMATCH`; a listed spawn
  whose recorded frame the builder cannot resolve raises
  `LOAD_SPAWN_SOURCE_MISMATCH`. All three are refused before the scene is
  created."
Add after the sidecar sentence: "A sidecar artifact or schema that differs from
  the registration raises `SIDECAR_MISMATCH`."
Confidence: medium (the surviving spawn code is a naming decision; ADR 08's
"one call" implies the validator's name, so `LOAD_SPAWN_NOT_ADMITTED` should be
deleted in the same change the `steps/todo.md` row already tracks)

---

### SIM-5 · The loading test mirror asserts a case and codes that its module never produces

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/testing/02-loading.md:69-77
Claim: "the unlisted spawn, the revision disagreement, and the changed bytes
each fail with `LOAD_SPAWN_NOT_ADMITTED`, `UNSUPPORTED_REVISIONS`, or
`NEUTRAL_MANIFEST_MISMATCH` before any loader runs."
Problem: The named module raises none of those for those cases. It has no
"request a spawn id the access plan does not list" case; what it tests is a
spawn id *added to the serialized registration*, refused with
`SPAWN_SOURCE_MISMATCH`. Changed neutral-manifest bytes are refused with
`NEUTRAL_MANIFEST_NOT_REGISTERED`. And `LOAD_SPAWN_NOT_ADMITTED` is a loader
code, so it cannot fire "before any loader runs", which is what the same
sentence claims. The doc describes the intended failure shape, not the test that
exists, so a reader cannot find the case.
Evidence:
`tests/environment_generation/test_residential_environment_source.py:53,88-101,104-122,125-136`;
`genesis/environment/loading.py:444`.
Fix:
Exercise old "Validate the exact scene artifacts, then request a spawn id the manifest's\naccess plan does not list, change the revision set, and change a file's bytes."
→ "Validate the exact scene artifacts, then add a spawn id the manifest does not
derive, change the revision set, and change a file's bytes."
Verify old block (lines 74-77) →
"`tests/environment_generation/test_residential_environment_source.py` — the
exact scene artifacts are accepted; the added spawn id fails with
`SPAWN_SOURCE_MISMATCH`; the revision disagreement fails with
`UNSUPPORTED_REVISIONS`; and changed manifest bytes fail with
`NEUTRAL_MANIFEST_NOT_REGISTERED`, each before any loader runs."
Confidence: high

---

### SIM-6 · The loading stage states the Genesis substep count as the P0 step

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/02-loading.md:176-179
Claim: "In the residential scene the step is `0.01 s` with three solver substeps
and the reset settles for `1.5 s`."
Problem: Three solver substeps is the frozen Genesis scene
(`RESIDENTIAL_SOLVER_SUBSTEPS = 3`). The P0 backend this step hands over to takes
five `2 ms` substeps under the same tick, per ADR 09 and `timing.md`. As written,
the loading stage tells a MuJoCo reader that its scene steps three times, and it
is the only place in the area that contradicts the ADR.
Evidence: `genesis/environment/residential_physics.py:4-6`;
`ADR.md:168-172`; `simulation-loop/timing.md:16-20`;
`genesis/environment/loading.py:178,285,292`.
Fix: old →
"Binding a load result to the runtime gives an `EnvironmentSession`, which
resets, observes, steps, and executes actuator commands. Every backend runs the
`0.01 s` control tick of timing (`../simulation-loop/timing.md`): the P0 backend
takes five `2 ms` substeps inside it, and the frozen Genesis scene takes three
`3.33 ms` substeps and settles for `1.5 s` after reset."
Confidence: high

---

### SIM-7 · Assembly says it writes five files and its table lists four

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/01-assembly.md:10 (also :116)
Claim: "writes the five files that every later step reads" / "The five stored
scene artifacts above"
Problem: The `## Persist` table has four rows (manifest, stage, sidecar,
registration) and the `01c`/`01d` sub-step rows agree with four. The count came
from the era when `asset-closure.json` was written, which ADR 10 has decided
away. A reader counting the table, or counting the decided scene (three files
plus a registration), gets four either way; "five" is a leftover that hides
whether the closure file is expected.
Evidence: `01-assembly.md:77-82` (four rows);
`steps/io-contracts.md:27-30`; `ADR.md:190-211`;
`simulation/openusd/residential_source.py:29-33,56` (the writer still emits
`asset-closure.json`, tracked for deletion by
`docs/simulation/scene/features/imported-assets/todo.md:8`).
Fix:
line 10 old "ground, and writes the five files that every later step reads."
→ "ground, and writes the scene artifacts and the registration that every later
step reads."
line 116 old "The five stored scene artifacts above, the `EnvironmentArtifactBundle`, the"
→ "The stored scene artifacts and registration above, the `EnvironmentArtifactBundle`, the"
Confidence: high

---

### SIM-8 · The authoritative sub-step table omits the step output and misassigns stored data

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/steps/io-contracts.md:27-37
Claim: "| 01a generate | seed, ... | `ResidentialSceneSpec` | `residential-scene.json` |"
and the table ends at "| 02g bind and report | the whole assembly |
`ResidentialLoadResult` | `load-report.json` |"
Problem: Three defects in the file that is declared authoritative.
(1) The step contract says step 02 outputs `EnvironmentSession`, but no sub-step
produces it; `bind_loaded_residential_runtime` does, and it is named in
`02-loading.md` `## Do` step 4.
(2) `01a generate` cannot persist `residential-scene.json`:
`ResidentialSceneGenerator.generate` writes nothing and returns a model;
`write_development_residential_source` writes the manifest and the registration
in the 01d sub-step, which lists only `environment-registration.json`.
(3) 02a and 02b list `EnvironmentFactoryRejection` in the `Output` column, but a
rejection is an outcome that ends the step, not a data model crossing an edge,
and the table's own preamble says it holds the models that cross the edges.
Evidence: `02-loading.md:126-128`;
`genesis/environment/loading.py:276-299`;
`generation/site/generation.py:138-175` (no write);
`openusd/residential_source.py:34-85`;
`factory.py:152-159,477-485`.
Fix: replace the three affected rows and append the missing one —
"| 01a generate | seed, `ResidentialGenerationProfile`, frontage grade |
`ResidentialSceneSpec` | none; the specification is returned in memory |
| 01d write the scene artifacts | `ResidentialSceneSpec`, scene artifacts, and
revisions | `EnvironmentArtifactBundle`, `EnvironmentRevisionBundle` |
`residential-scene.json`, `environment-registration.json` |
| 02a hash the files | `EnvironmentArtifactBundle` | none; a rejection ends the
step | none |
| 02b check the sidecar | resolved-stage inventory, sidecar | none; a rejection
ends the step | none |
| 02g load and report | the whole assembly | `ResidentialLoadResult` |
`load-report.json` from the load invocation |
| 02h bind the session | `ResidentialLoadResult` | `EnvironmentSession` | none |"
Confidence: high

---

### SIM-10 · Genesis is deleted on four different conditions, and the owner's answer is missing from two of them

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/ADR.md:60-62 and docs/simulation/todo.md:10
Claim: "Genesis is frozen and removed once the cleaning and navigation reruns
pass" / "once the motion-backed reruns pass"
Problem: Four statements, three different conditions. ADR 03 and the todo say
reruns only; `backend-mujoco.md` and the ADR's own resolved question say the
scene loading stage, the policy observation binding, *and* the reruns. The
resolved question records that answer as the owner's on 2026-10-31, so ADR 03
and the ledger row are the stale pair — and ADR 03 then says "the simulation
todo holds those steps", which it does not. A reader planning removal from the
ledger would delete Genesis before the loading stage runs on MuJoCo.
Evidence: `ADR.md:60-62`; `ADR.md:236-243`; `backend-mujoco.md:101-103`;
`todo.md:10`; `steps/00-end-to-end.md` gains nothing from the earlier condition.
Fix:
`ADR.md:60-62` old "Genesis is frozen and removed once\nthe cleaning and navigation reruns pass; the simulation todo (`todo.md`) holds\nthose steps."
→ "Genesis is frozen and removed once the cleaning and navigation reruns pass,\nthe scene loading stage and the policy observation binding are re-proven on\nMuJoCo, and the removal steps in the simulation todo (`todo.md`) are closed\n(amended 2026-10-31)."
`todo.md:10` old "Delete the Genesis adapter, its invocations, its dependencies, and its scripts once the motion-backed reruns pass."
→ "Delete the Genesis adapter, its invocations, its dependencies, and its scripts once the motion-backed reruns, the scene loading stage, and the policy observation binding pass on MuJoCo."
Confidence: high

---

### SIM-15 · "`mujoco` is not a locked dependency" is false as written

*Area: [Simulation core](document/epics/simulation.md)*

Class: BUG
Where: docs/simulation/backend-mujoco.md:8-10
Claim: "`src/robot_cleaner/simulation/mujoco/` is absent, `mujoco` is not a
locked dependency, and every scene still runs on the frozen Genesis adapter."
Problem: `uv.lock` locks `mujoco 3.10.0` as a transitive of `genesis-world` in
the `sim` extra, so a reader who greps the lock finds MuJoCo installed and
reasonably concludes the backend is present. The intended meaning is that no
*mujoco pin is declared by this project*; the todo adds `mujoco==3.17.0`, which
will move the locked 3.10.0 that Genesis currently resolves against. Stating
that is more useful than a claim the lock contradicts.
Evidence: `uv.lock:1307` (`name = "mujoco"`, `version = "3.10.0"`) and
`uv.lock:683` (`genesis-world` depends on `mujoco`); `pyproject.toml:31-33`
(`sim = ["genesis-world==1.2.2"]`); no `mujoco` in `[project.dependencies]`.
Fix: old "absent, `mujoco` is not a locked dependency, and every scene still runs on the"
→ "absent, `mujoco` is not a declared project dependency (the lock holds it only
as a `genesis-world` transitive, at `3.10.0`), and every scene still runs on the"
Confidence: high

---

## Scene

### SCN-1 · The scene has four artifacts in one document and three in every authority

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/README.md:12
Claim: “The assembled scene is one [scene manifest] plus four [scene artifacts]”
Problem: The manifest is one of the artifacts, and the count is three. The
glossary defines scene artifacts as “the manifest, OpenUSD stage, and OpenUSD
stage sidecar”; `docs/simulation/ADR.md` entry 10 decides “a scene is a manifest,
an OpenUSD stage, and an OpenUSD stage sidecar. There is no asset closure”; the
same scene architecture says “The three scene
artifacts are the manifest, the OpenUSD stage, and the OpenUSD stage sidecar”.
The README sentence counts four, and architecture.md:97 repeats the mistake in a
heading (“the manifest and the three scene artifacts” = four things). A reader
cannot tell whether the asset closure (still present as
`EnvironmentArtifactBundle.asset_closure`) is in or out.
Evidence: `docs/glossary.md:602-612`; `docs/simulation/ADR.md:191-214`;
`docs/simulation/scene/architecture.md:97-103`;
`src/robot_cleaner/simulation/environment/factory.py:54-71` (bundle still names
`asset_closure`);
`docs/simulation/scene/features/imported-assets/todo.md:8` (deletion is open
work). A fourth count exists one level out: `docs/simulation/steps/01-assembly.md:116`
says “The five stored scene artifacts above” over a table of four files.
Fix:
- README, exact:
  old:
  ```
  The assembled scene is one scene manifest (`../../glossary.md#scene-manifest`)
  plus four scene artifacts (`../../glossary.md#scene-artifacts`), and the content
  they describe:
  ```
  new:
  ```
  The assembled scene is three scene artifacts (`../../glossary.md#scene-artifacts`)
  — one scene manifest (`../../glossary.md#scene-manifest`), one OpenUSD stage, and
  its sidecar — and the content they describe:
  ```
- architecture.md:97 `### The manifest and the three scene artifacts` → `### The manifest and its two derived scene artifacts`.
Confidence: high

### SCN-2 · The privacy-glazing requirement falls out of the requirements table

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/features/glazing/requirements.md:28
Claim: “| Privacy glazing on a bathroom or door pane changes appearance only: the pane / stays `GLASS`, … / specification. | `ENV-006` |”
Problem: The row is wrapped over three lines, preceded by a blank line, so it is
no longer part of the requirements table. With a GFM renderer it becomes a
paragraph beginning with `|`; the requirement is invisible as a table row, and
`rumdl check` (which passes) does not catch it. This is the only requirement row
that carries `ENV-006` in this file, so an acceptance check that greps the table
misses privacy glazing entirely.
Evidence: `sed -n 22,32p … | cat -A` (blank line at 27, row spanning 28-30);
`uv run --locked rumdl check docs/simulation/scene` → “No issues found”.
Fix: delete the blank line and join the row:
old:
```
| An unsupported or unsafe combination is refused with a stable reason; it is never simplified to a rectangle. | `ENV-008` |

| Privacy glazing on a bathroom or door pane changes appearance only: the pane
stays `GLASS`, keeps its cleanability, and keeps its place in the job
specification. | `ENV-006` |
```
new:
```
| An unsupported or unsafe combination is refused with a stable reason; it is never simplified to a rectangle. | `ENV-008` |
| Privacy glazing on a bathroom or door pane changes appearance only: the pane stays `GLASS`, keeps its cleanability, and keeps its place in the job specification. | `ENV-006` |
```
Confidence: high

### SCN-4 · `AggregateCompilationReason` is documented with a refusal code that does not exist

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/features/house-structure/data-models.md:62
Claim: “`AggregateCompilationReason` — the stable refusals: a duplicate id, a missing root, a missing parent, a cycle, several owners, an over-large assembly, and an unreachable member.”
Problem: There is no unreachable-member code. The enum is
`DUPLICATE_IDENTIFIER`, `MISSING_ROOT`, `MISSING_PARENT`, `MULTIPLE_OWNERS`,
`CYCLE`, `INVALID_CROSS_AGGREGATE_REFERENCE`, `INVALID_WINDOW_REFERENCE`,
`WINDOW_GRAPH_TOO_LARGE`, `INVALID_ASSET_REFERENCE`, `UNSTABLE_ORDERING`. An
unreachable member is refused *as* `CYCLE` with the remaining ids; “an
over-large assembly” is only `WINDOW_GRAPH_TOO_LARGE`, which bounds the window
graph (32 members / 96 links), not a house assembly. Four real codes are missing,
so a reader cannot map a refusal message back to the document, and a test that
expects an “unreachable” code fails.
Evidence: `src/robot_cleaner/scene/model/residential/aggregates.py:22-34`,
`:394-421` (`AggregateCompilationReason.CYCLE` for members no root reached),
`:286` (`WINDOW_GRAPH_TOO_LARGE`).
Fix:
old:
```
`AggregateCompilationReason` — the stable refusals: a duplicate id, a missing
root, a missing parent, a cycle, several owners, an over-large assembly, and an
unreachable member.
```
new:
```
`AggregateCompilationReason` — `DUPLICATE_IDENTIFIER`, `MISSING_ROOT`,
`MISSING_PARENT`, `MULTIPLE_OWNERS`, `CYCLE` (also used for a member no root
reaches), `INVALID_CROSS_AGGREGATE_REFERENCE`, `INVALID_WINDOW_REFERENCE`,
`WINDOW_GRAPH_TOO_LARGE`, `INVALID_ASSET_REFERENCE`, and `UNSTABLE_ORDERING`.
```
Confidence: high

### SCN-5 · Street-base's semantic-id table omits the driveway crossing and a kerb variant

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/features/street-base/data-models.md:13
Claim: “| `site.kerb`, `site.kerb.east` | `FOOTPATH` | … | box member |” (and no row for `site.driveway.crossing` or `terrain.driveway`)
Problem: The table is the stable-id contract, but the compiler emits more ids
than it lists. With a driveway and an even seed the kerb is emitted as
`site.kerb`, `site.kerb.east.west`, and `site.kerb.east.east`; `site.kerb.east`
is not emitted at all in that branch. The driveway is `terrain.driveway`
(customer, `DRIVEWAY`, `STATIC_COLLIDABLE`) plus `site.driveway.crossing`
(public), and the crossing is the member this feature's own requirement and its
E2E test name. An exporter or review that aliases the table's ids misses the
crossing, and a reader learns a kerb id that a generated scene may not contain.
Evidence: `…/generation/site/generation.py:256-300` (kerb segment suffixes),
`:416-455` (both driveway ids, different `owner`);
`tests/environment_generation/test_street_base_stage.py:24-41` (export asserts
`terrain.driveway`; no-drive variant asserts `site.driveway.crossing` absent).
Fix:
old:
```
| `site.kerb`, `site.kerb.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | box member |
| `site.verge`, `site.verge.east` | `LAWN` | `STATIC_COLLIDABLE` | grass box region |
| `site.footpath`, `site.footpath.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | paving box region |
| `site.drain.frontage` | `DRAIN` | `STATIC_COLLIDABLE` | box member in the kerb line |
| `terrain.entrance-path` | `PATH` | `STATIC_COLLIDABLE` | entrance path region |
```
new:
```
| `site.kerb`, `site.kerb.east`, or `site.kerb.east.west` and `site.kerb.east.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | kerb segments split around the crossing and the drain |
| `site.verge`, `site.verge.east` | `LAWN` | `STATIC_COLLIDABLE` | grass box region |
| `site.footpath`, `site.footpath.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | paving box region |
| `site.drain.frontage` | `DRAIN` | `STATIC_COLLIDABLE` | box member in the kerb line |
| `site.driveway.crossing` | `DRIVEWAY` | `STATIC_COLLIDABLE` | public crossing over kerb, verge, and footpath |
| `terrain.driveway` | `DRIVEWAY` | `STATIC_COLLIDABLE` | customer drive region on the height map |
| `terrain.entrance-path` | `PATH` | `STATIC_COLLIDABLE` | entrance path region |
```
Confidence: high

### SCN-8 · The terrain profile invariant cites a field the model does not have

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/features/terrain/data-models.md:59
Claim: “the requested grade and the realised macro grade are separate fields and neither is derived from the other.”
Problem: `ResidentialTerrainProfile` has `frontage_grade_deg` (requested) and
`frontage_target_rise_m` (the realised **rise**, metres); it has no realised
grade field. The realised macro grade is computed later, in review evidence
(`signed_macro_grade_deg` in `simulation/openusd/terrain_evidence.py`), not in
the profile. The invariant therefore names a field a consumer cannot read, and
contradicts terrain/requirements.md:22, which asks the manifest to carry the
realised macro and local grade as separate fields.
Evidence: `src/robot_cleaner/scene/model/residential/environment.py:167-200`
(field list); `src/robot_cleaner/simulation/openusd/terrain_evidence.py:75,419`.
Fix:
old:
```
grade and the realised macro grade are separate fields and neither is derived
from the other.
```
new:
```
grade and the realised rise (`frontage_target_rise_m`) are separate fields and
neither is derived from the other; the realised macro and local grade are
measured in review evidence, not stored on the profile.
```
Confidence: high

### SCN-9 · The scene's “requirements it proves” list omits two requirements the run proves

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/README.md:42
Claim: “The requirements it proves are `ENV-010` for the review, `ENV-013` for the ground, and `ENV-012` for breadth.”
Problem: The same table states that the backend group checks every unit “meets its
budget” (ENV-009) and that the business group checks the reservation is qualified
and the 1,000 scenes are disjoint from every other split (ENV-011). The
implemented suite names those checks explicitly
(`synthesis-population-disjoint` “ENV-012 and ENV-011 IDs and structural
fingerprints are disjoint”; `exact-1000-runtime-renders` “… met budgets”). An
owner reading the closure sentence concludes ENV-009/ENV-011 are not part of the
epic's close.
Evidence: `src/robot_cleaner/orchestration/qualification/procedural_environment.py:353-356`
(budgets), `:441-454` (disjointness);
`src/robot_cleaner/evaluation/evidence/environment_qualification.py:348`
(`minimum_review_count = 100`).
Fix:
old:
```
The requirements it proves are
`ENV-010` for the review, `ENV-013` for the ground, and `ENV-012` for breadth.
```
new:
```
The requirements it proves are `ENV-009` for the budgets, `ENV-010` for the
review, `ENV-011` for the disjoint reserved splits, `ENV-012` for breadth, and
`ENV-013` for the ground.
```
Confidence: high

### SCN-13 · Street-base's ownership requirement is anchored to the corpus-split requirement

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: docs/simulation/scene/features/street-base/requirements.md:22
Claim: “| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-011` |”
Problem: ENV-011 is the reserved development/validation/qualification/challenge
sets, their 100-manifest minimums, and their 20-per-quota counts. It says nothing
about member ownership or the work region. The claim is a job-specification
boundary (work region, protected objects) and is covered by ENV-001; the lot/
public split is geometry, ENV-013. A reader checking ENV-011 for this requirement
finds no acceptance that can fail on ownership.
Evidence: `docs/prd.md:283` (ENV-011 text), `:273` (ENV-001 text).
Fix:
old: ``| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-011` |``
new: ``| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-001`, `ENV-013` |``
Confidence: high (mis-anchor), medium (that ENV-001 is the intended single anchor)

### SCX-5 · Every scene feature file-tree names a test home with no tier segment

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/backyard/file-trees.md:32`,
`front-garden/file-trees.md:41`, `interior-dressing/file-trees.md:29`,
`vegetation/file-trees.md:34`, `imported-assets/file-trees.md:49`, and
`docs/simulation/scene/todo.md:7`
Claim: "`tests/simulation/scene/features/backyard/` — planned home for the
feature-local tests".
Problem: `tests/<tier>/...` makes the tier the first segment.
`check_package_layout.py` defines `TEST_TIERS = ("general",
"environment_generation", "qualification")`, so `tests/simulation/` is not a
test path at all, and the mirrored home cannot be created as written. The same
defect is repeated by the five sibling scene features and by the scene ledger
row that is supposed to execute the move.
Evidence: `scripts/development/checks/folder_structure/check_package_layout.py:40-44`;
`docs/general-architecture/testing.md:16-27`; no `tests/simulation` directory
exists; the current tests are under `tests/environment_generation/`, the tier
that builds a complete scene.
Fix (one edit per file, path only):
old: `` `tests/simulation/scene/features/backyard/` ``
new: `` `tests/environment_generation/simulation/scene/features/backyard/` ``
and the same substitution for `front-garden`, `interior-dressing`, `vegetation`,
`imported-assets`, plus `tests/simulation/scene/features/<feature>/` in
`docs/simulation/scene/todo.md:7`. The five out-of-scope siblings
(`terrain`, `street-base`, `house-structure`, `openings`, `glazing`) carry the
same string and should move in the same change.
Confidence: high

---

### SCX-9 · Backyard README claims to consume two models its own documents produce

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/backyard/README.md:32`
Claim: "| `ResidentialAccessRoute`, `AccessRouteMode` | front garden (`../front-garden/README.md`) |"
Problem: `backyard/data-models.md:21-39` declares `ResidentialAccessRoute` as a
model the backyard produces, and `backyard/file-trees.md:8` claims
`scene/model/residential/access.py` as owned. The front-garden README neither
publishes nor consumes either name; its only mention of `access.py` is a
`## Shared` line in `file-trees.md`. A reader cannot tell who must update the
route contract, and the "one producer" pairing rule is broken.
Evidence: the three backyard documents above; `front-garden/README.md:29-35`
and `front-garden/file-trees.md:33-34`.
Fix (delete the consumed row, keep the region tree):
old:
```
| `ResidentialAccessRoute`, `AccessRouteMode` | front garden (`../front-garden/README.md`) |
| `ResidentialRegionTree` | front garden (`../front-garden/data-models.md`) |
```
new:
```
| `ResidentialRegionTree` | front garden (`../front-garden/data-models.md`) |
```
If the owner instead intends front-garden to publish the route model, the
backyard `## Models` entry and the `access.py` ownership line move to
front-garden; the README must not stay as it is either way.
Confidence: high

---

### SCX-11 · Imported-assets requirements render the last row as a table header

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/imported-assets/requirements.md:61`
Claim: `| --- | --- |` after the `ENV-008` lock row, immediately before
`## Acceptance`.
Problem: The delimiter row closes the requirements table and starts a second
table whose header becomes the previous row. The last requirement renders as a
header with no body, and the table shape no longer matches the "Requirement |
Anchored in" contract the rest of the file uses.
Evidence: the raw lines 60-61 (`cat -A` shows the trailing row and the
delimiter).
Fix:
old:
```
| A prepared file is fetched only through the Git-tracked lock manifest, by content-addressed key, so a scene cannot resolve an asset at another revision. | `ENV-008` |
| --- | --- |
```
new:
```
| A prepared file is fetched only through the Git-tracked lock manifest, by content-addressed key, so a scene cannot resolve an asset at another revision. | `ENV-008` |
```
Confidence: high

---

### SCX-12 · The collision enum is spelled three ways, and the requirement uses a name that does not exist

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/imported-assets/requirements.md:33`
Claim: "Each catalogue entry declares its collision as `runtime_mesh`, `proxy`,
or `none`."
Problem: The enum is `CollisionRepresentation` with values `runtime_mesh`,
`bounded_proxy`, `none` (`data-models.md:74`, `assets.py:33-36`). A reader who
writes `proxy` gets a value the producer rejects. The prose sentence also calls
the middle value "A separate proxy", which is the concept but not the value.
Evidence: `src/robot_cleaner/simulation/openusd/assets.py:33-36`;
`data-models.md:74`.
Fix:
old: "declares its collision as `runtime_mesh`, `proxy`, or"
new: "declares its collision as `runtime_mesh`, `bounded_proxy`, or"
Confidence: high

---

### SCX-13 · The region-tree table mixes two data models and omits the connection model

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/front-garden/data-models.md:20-21`
Claim: "| `connections` | — | deliberate access or blockage entries |" and
"| `capability_manifest` | — | which pairs of uses may not overlap |"
Problem: Both rows sit in a table under "`ResidentialRegionTree` and
`ResidentialRegion`" (line 5), so they read as `ResidentialRegion` fields.
They are fields of `ResidentialRegionTree`; `ResidentialRegion` has neither. The
producer classes `DeliberateRegionConnection` and `RegionCapabilityManifest` are
never named, although the invariant "a required connection names two regions and
two anchors" depends on them. A consumer derived from this table builds the
wrong model.
Evidence: `regions.py:73-99` (`ResidentialRegion` fields end at `anchor_ids`),
`regions.py:101-115` (`DeliberateRegionConnection`), `regions.py:118-131`
(`ResidentialRegionTree.connections`, `.capability_manifest`).
Fix:
old:
```
| `contents`, `anchor_ids` | — | the members and joins the region owns |
| `connections` | — | deliberate access or blockage entries |
| `capability_manifest` | — | which pairs of uses may not overlap |
```
new:
```
| `contents`, `anchor_ids` | — | the members and joins the region owns |

`ResidentialRegionTree` also carries `connections`, a tuple of
`DeliberateRegionConnection` (source and target region, source and target
anchor, traversal, blockage, required), and `capability_manifest`, a
`RegionCapabilityManifest` naming the forbidden pairs of `RegionUse`.
```
Confidence: high

---

### SCX-14 · `tree_assembly_lifts` is described as a data contract it is not

*Area: [Scene](document/epics/scene.md)*

Class: BUG
Where: `docs/simulation/scene/features/vegetation/data-models.md:23-25`
Claim: "`tree_assembly_lifts` carries the declared root and branch envelopes
that raised the assembly, so a route change can name the reason."
Problem: `tree_assembly_lifts` is a function returning one support translation
(`dict[str, float]`) per trunk; it declares no envelopes and carries no reason.
The declared root and branch envelopes are `TREE_ROOT` and `TREE_BRANCH` scene
objects, and `route_obstacles.py` is what turns them into route obstacles. As
written the data model points an implementer at a helper that cannot supply the
route reason.
Evidence: `vegetation.py:206-218` (returns
`{semantic_id.removesuffix(".trunk"): support_height - min_z}`),
`vegetation.py:255-285` (root/branch objects), `route_obstacles.py:40`,
`route_obstacles.py:69`.
Fix:
old: "`tree_assembly_lifts` carries the declared root and branch envelopes that
raised the assembly, so a route change can name the reason."
new: "`tree_assembly_lifts` returns the one support translation per tree, so
the members keep their offsets. The declared root and branch envelopes are the
assembly's `TREE_ROOT` and `TREE_BRANCH` members, and a route change names the
member that raised it."
Confidence: high

---

---

## Policy epic

### POL-3 · Cleaning integration tests are described as using the real stability evaluator and a fixed-seed scene

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/cleaning/testing.md:9
Claim: "These run `PaneCleaningWorkflow` against the real runtime controller, the real
stability evaluator, and a fixed-seed scene, in
`tests/general/orchestration/test_pane_cleaning_workflow.py`."
Problem: the named test builds `FakeEnvironment`, `FakeSimulationClock`,
`FakeCleaningSafetyGate`, and a literal `PaneTarget`; it does use the real
`RuntimeController`, but it never constructs the real stability evaluator and
never uses a seed. The document therefore presents a fake-gated workflow test as
a stability/mechanism proof. `verification.md:26` correctly says the cleaning pass
was never delivered, so the two documents disagree about what the test proves.
Evidence: opened `tests/general/orchestration/test_pane_cleaning_workflow.py:1-72`;
`policy/cleaning/safety.py:71-102`; no `StabilityEvaluator` import in the test.
Fix: replace the claim with the test's real composition:
```text
These run `PaneCleaningWorkflow` against the real runtime controller, a fake
environment and clock, a fake cleaning safety gate, and the fixed test pane, in
`tests/general/orchestration/test_pane_cleaning_workflow.py`. The real stability
evaluator and a fixed-seed scene are not exercised here; the end-to-end pass
below is where they belong.
```
Confidence: high

### POL-4 · Navigation verification cites a manual smoke that disclaims route execution

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/navigation/verification.md:24 (also testing.md:8-10)
Claim: "`scripts/robot/control_final_scene.py` drives by hand in the integrated scene,
which reaches the job site edge and the stop."
Problem: the script's own `claim_boundary` says "Manual interaction, route
execution, cleaning contact, policy behavior, M8 acceptance and M9 acceptance are
not evaluated." It runs a straight/curved manual smoke and a measured stop; it has
no site-edge check. `testing.md:8-10` also says the integration tests run against
a "fixed-seed job site", but the four tests use a literal `site()` and a
`FakeEnvironment`; the first test asserts the workflow sets localization to the
target on command acknowledgement (`authorization.py:312-317`). The only measured
motion test is the planned E2E.
Evidence: opened `scripts/robot/control_final_scene.py:172-231`;
`tests/general/orchestration/test_site_navigation.py:45-114`;
`policy/navigation/authorization.py:274-318`; ran the navigation tests (5 passed).
Fix: replace the verification claim:
```text
`scripts/robot/control_final_scene.py` drives by hand in the integrated scene
and proves bounded manual drive and a measured stop. It does not test the job
site edge, an autonomous route, or a policy decision; its own claim boundary
excludes route execution. There is no entry point for an autonomous route,
because the route was never delivered.
```
and replace the testing.md setup:
```text
These run `SiteNavigationWorkflow` and `DeterministicNavigationGate` against a
fixed test site, a fake environment, the real runtime controller, and the real
event sink, in `tests/general/orchestration/test_site_navigation.py`. The route
is a straight command-acknowledged segment; measured chassis motion is the
planned end-to-end test below.
```
Confidence: high

### POL-5 · Window-order testing.md misdescribes the fixture, the replay test, and a window outcome

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/window-order/testing.md:16 (also :35, :59)
Claim: "A job with four panes across two windows, one pane marked unreachable, distinct
priorities, and distinct travel and mast-reposition costs. A real `EventLog`."
Problem: `test_job_workflow.py::job()` has four panes across **three** windows
(`window.a`, `window.b`, `window.c`); priorities are `2,2,1,9` and travel costs
are `3,1,1,0`, so neither is distinct. The test is valuable precisely because it
exercises the tie-breakers, which the document says it does not. The replay test
does not write or read a JSONL file: it replays
`tuple(workflow.event_log.events)` in memory and writes only `job-summary.json`.
The refused-pane Verify is not only unasserted, it is wrong: with `pane.a` still
`PENDING` in `window.a`, invariant 5 returns `PENDING` for the window, not
`SKIPPED`. The test asserts neither the window status nor the intervention count.
Evidence: opened `tests/general/orchestration/test_job_workflow.py:19-75,97-116,174-189`;
ran the test file; ran a direct `JobWorkflow` reproduction that printed
`window.a PENDING skipped 2 interventions 2` after skipping `pane.b`.
Fix: three exact replacements:
```text
old: A job with four panes across two windows, one pane marked unreachable, distinct
     priorities, and distinct travel and mast-reposition costs. A real `EventLog`.
new: A job with four panes across three windows, one pane marked unreachable, a
     repeated priority and a repeated travel cost so the tie-breakers are exercised.
     A real `EventLog`.
```
```text
old: A finished job whose event stream has been written to a JSONL file.
new: A finished job whose events are held in the real `EventLog`; this test does
     not write or read the JSONL stream.
```
and in the same test's Exercise, replace "Read the events back and rebuild the
workflow from them." with "Rebuild the workflow from
`tuple(workflow.event_log.events)`."
For the refused-pane Verify, replace "The window that contains the refused pane
reports `SKIPPED` rather than `COMPLETE`, and the intervention count includes it."
with "The window remains `PENDING` while another pane in it is still pending; the
summary counts the refused pane as skipped." Then add the missing window-status
and intervention assertions to the test if the acceptance is meant to cover them.
Confidence: high

### POL-6 · ADR 02 replaced the task with a capability, but the request and todo still say task

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/architecture.md:227 (also docs/glossary.md:1008; docs/policy/todo.md:7)
Claim: "each it cannot, the typed task, and the forms its answer may take."
Problem: ADR 02 (2026-10-31) decided that a `PredictionRequest` names one
capability and superseded the five task types. Architecture line 227 still says
"the typed task", eight lines before line 235 says "A request names one
capability". The glossary still says "the typed task". The policy todo row
validates the superseded ADR 01 and "task variants" instead of ADR 02 and
capabilities, and the second todo row carries a dangling `(review POL-1)` that no
document defines. The decision is therefore not applied in the documents that
define the contract, and one ledger row points at an entry that no longer holds.
Evidence: opened `ADR.md:6-61`, `architecture.md:222-246`, `glossary.md:1005-1010`,
`todo.md:7`; `rg` found "the typed task" in both architecture and glossary.
Fix:
```text
old (architecture): each it cannot, the typed task, and the forms its answer may take.
new (architecture): each it cannot, the capability, and the forms its answer may take.
```
```text
old (glossary): may use and the reason for each it cannot, the typed task, and the forms its
     answer may take.
new (glossary): may use and the reason for each it cannot, the capability, and the forms its
     answer may take.
```
```text
old (todo): | Prediction request probes | Validate policy ADR 01 (`ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task`) against real model-backed origins: input history length, input media, task variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a task needs unrelated optional fields. | The prediction request contract |
new (todo): | Prediction request probes | Validate policy ADR 02 (`ADR.md#02-a-request-names-a-capability-not-a-task`) against real model-backed origins: input history length, input media, capability variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a capability needs unrelated optional fields. | The prediction request contract |
```
Also delete `(review POL-1)` from the second todo row; no `POL-1` is defined
anywhere in the repository.
Confidence: high

### POL-7 · Cleaning says it starts after MAST_OPERATION; the workflow starts in STABILIZING and enters it

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/cleaning/README.md:12
Claim: "Once the runtime accepts a pane target and enters `MAST_OPERATION`, this feature
owns the motion."
Problem: `PaneCleaningWorkflow.start` requires `WorkflowState.ASSISTED` and
`PhysicalMode.STABILIZING`; `advance()` then calls `_enter_mast_operation`, which
runs the safety check and transitions the runtime to `MAST_OPERATION`. The feature
does not start after `MAST_OPERATION`; it is the code that enters it. A caller
following the README would set the wrong precondition and the workflow would
refuse to start.
Evidence: opened `orchestration/jobs/pane_cleaning.py:93-107,215-221` and
`tests/general/orchestration/test_pane_cleaning_workflow.py:36-52`.
Fix:
```text
old:
Once the runtime accepts a pane target and enters `MAST_OPERATION`, this feature
owns the motion. It generates every mast reference, chooses the safe
interruption point, and decides when the pass is done.

new:
The feature starts from `ASSISTED` with physical mode `STABILIZING`, passes the
stability check, takes the runtime into `MAST_OPERATION`, and from then owns the
motion. It generates every mast reference, chooses the safe interruption point,
and decides when the pass is done.
```
Confidence: high

### POL-10 · Navigation says window order supplies approach poses; it does not

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/navigation/README.md:49 (also file-trees.md:38)
Claim: "The window approach poses that window order supplies for the panes it selects."
Problem: `CleaningJob` and `JobPane` have no approach pose; window-order's
data-models and file-trees list no `WindowApproachPose`. The two-window scenario
defines a hardcoded `_approach_poses()` dictionary, and the navigation workflow
takes a `WindowApproachPose` argument. No code path produces an approach pose
from window order. The document sends a consumer to a field that does not exist.
Evidence: `contracts/jobs/job.py:21-53`; `contracts/jobs/navigation.py:57-65`;
`orchestration/scenarios/site_navigation.py:428-436`; window-order data-models.
Fix:
```text
old (README):
- The window approach poses that window order supplies for the panes it selects.

new (README):
- The window approach poses that the caller maps from the scene's pane surface
  and job specification; window order selects the panes and supplies their ids,
  not the poses.
```
```text
old (file-trees):
- The window approach poses that window order supplies, and the job order it
  drives against.

new (file-trees):
- The window approach poses that the caller maps from the scene's pane surface,
  and the job order window order supplies.
```
Confidence: high

### POL-15 · File-trees generated filenames do not match the CLI

*Area: [Policy epic](document/epics/policy.md)*

Class: BUG
Where: docs/policy/features/navigation/file-trees.md:43 (also cleaning/file-trees.md:50)
Claim: "`navigation-events.jsonl` ... `job-events.jsonl` and `job-summary.json`."
Problem: `site-navigation-demo` writes `site-navigation-events.jsonl`,
`site-navigation-job-events.jsonl`, and `site-navigation-summary.json`
(`cli/main.py:1028-1045`). The cleaning file-trees says `<scenario>.events.jsonl`,
but the invocations write `single-pane-events.jsonl` and
`genesis-single-pane-events.jsonl`, plus `single-pane-events.motion.json` /
`genesis-single-pane-events.motion.json` when motion evidence exists
(`cli/main.py:1014-1025`). A reader looking for the named files will not find
them, and the motion artifact is undocumented.
Evidence: opened `orchestration/cli/main.py:1014-1045`.
Fix:
```text
old (navigation):
- `navigation-events.jsonl` — the JSONL navigation event stream written by the
  `site-navigation-demo` invocation, by default under the configured output
  directory.
- `job-events.jsonl` and `job-summary.json` — the job record files the same
  scenario writes beside it.

new (navigation):
- `site-navigation-events.jsonl` — the JSONL navigation event stream written by
  the `site-navigation-demo` invocation, by default under the configured output
  directory.
- `site-navigation-job-events.jsonl` and `site-navigation-summary.json` — the
  job event stream and job summary the same scenario writes beside it.
- `site-navigation-motion.json` — the measured motion record, when the
  environment provides one.
```
```text
old (cleaning):
- `<scenario>.events.jsonl` — the JSONL event stream written by the
  `single-pane-demo` and `genesis-single-pane-demo` invocations, by default
  under the configured log directory.

new (cleaning):
- `single-pane-events.jsonl` and `genesis-single-pane-events.jsonl` — the JSONL
  event streams written by the `single-pane-demo` and `genesis-single-pane-demo`
  invocations, by default under the configured log directory.
- `single-pane-events.motion.json` and `genesis-single-pane-events.motion.json` —
  the measured motion record written beside the stream when the scenario provides
  one.
```
Confidence: high

---

## Runtime epic

### RT-1 · The stability refusal threshold is 20 N·m too high

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/features/stability/requirements.md:18
Claim: "| 6 | A missing support load, a load below its minimum, wind
uncertainty above 10 N, slope above 0.12 rad, or a margin below 20 N·m is
refused with the matching `StabilityReason`. | MOB-007 |"
Problem: requirement 4 defines "the margin" as the smallest signed edge moment
*minus the configured minimum*, and `minimum_margin_nm` is that 20 N·m. The
refusal condition in code is therefore `margin < 0`, not `margin < 20`. As
written, requirement 6 refuses the checked-in safe scenario: `nominal-safe`
reports `stability_margin_nm = 12.62` and is stable. Acceptance line 33-34 has
the same off-by-one-minimum error ("the signed margin exceeds 20 N·m").
Evidence: read `src/robot_cleaner/runtime/safety/stability.py:31-45` (`margin_nm
< minimum_margin_nm`; field is `margin_nm - minimum_margin_nm`) and
`config/stability/p0-feasibility-v1.json` (`minimum_margin_nm = 20.0`). Ran the
evaluator over `config/stability/p0-review-scenarios-v1.json`: `nominal-safe`
margin `12.62`, `stable_now=True`; `unsafe-wind` margin `-667.37`,
`NEGATIVE_MARGIN`. `tests/general/runtime/test_stability_review_artifacts.py`
asserts `nominal-safe` `safe_to_clean == True`.
Fix:
```text
old (line 18):
| 6 | A missing support load, a load below its minimum, wind uncertainty above 10 N, slope above 0.12 rad, or a margin below 20 N·m is refused with the matching `StabilityReason`. | MOB-007 |

new (line 18):
| 6 | A missing support load, a load below its minimum, wind uncertainty above 10 N, slope above 0.12 rad, or the margin below zero is refused with the matching `StabilityReason`. | MOB-007 |

old (lines 33-34):
- Given every support has a measured load above its minimum, slope and wind are
  within their limits, and the signed margin exceeds 20 N·m.

new (lines 33-34):
- Given every support has a measured load above its minimum, slope and wind are
  within their limits, and the margin is positive.
```
Confidence: high

### RT-2 · The stability review artifacts are claimed at a path nothing writes to

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/features/stability/README.md:36
Claim: "- The review figures and the summary rows under
  `docs/evaluations/milestone-4-stability/`."
Problem: `docs/evaluations/` does not exist in the tree and is not tracked.
`scripts/robot/render_stability_review.py` defaults `--output-dir` to
`artifacts/stability-review`, and `tests/general/runtime/test_stability_review_artifacts.py`
writes to `tmp_path`, so no review figure has ever been checked in at the named
path. `file-trees.md:45-47` repeats the claim. `verification.md:22-25` then calls
the script "the frozen Genesis reference" and defers to a
`scripts/verification/runtime/features/stability/` tree that does not exist;
the script imports only `runtime.safety.review`, `runtime.safety.stability`, and
`typer`, so it is already simulator-neutral and has no Genesis reference to be
frozen from. The `## Verdict` section also names no output directory and no home
for the owner's verdict, which the closed-section contract requires.
Evidence: `ls docs/evaluations` fails; `git ls-files docs/evaluations` is empty;
`ls scripts/verification` fails; read the script's `main()` (`output_dir`
default `artifacts/stability-review`) and its imports.
Fix:
```text
old (README.md:36-37):
- The review figures and the summary rows under
  `docs/evaluations/milestone-4-stability/`.

new (README.md:36-37):
- The review figures and the summary rows the review script writes under
  `artifacts/stability-review/`.

old (file-trees.md:45-47):
- `docs/evaluations/milestone-4-stability/` holds the review: three
  scenario images, the margin-versus-extension plot, and the CSV and JSON
  summaries, regenerated by `scripts/robot/render_stability_review.py`.

new (file-trees.md:45-48):
- `artifacts/stability-review/` holds the review: three scenario images, the
  margin-versus-extension plot, and the CSV and JSON summaries, written by
  `scripts/robot/render_stability_review.py`, whose `--output-dir` names
  another location.

old (verification.md:22-25):
`scripts/robot/render_stability_review.py` writes the fixed-seed stability
review outputs, with the pose set at each wind and slope case. It is the
frozen Genesis reference; the backend-neutral entry point lives at
`scripts/verification/runtime/features/stability/` when that tree exists.

new (verification.md:22-26):
`scripts/robot/render_stability_review.py` writes the fixed-seed stability
review outputs to `artifacts/stability-review/` by default, with the pose set at
each wind and slope case. It is simulator-neutral: it reads the checked-in
parameter set and scenario manifest and needs no backend. The owner's verdict
is kept with that output, accepted or a correction that names the case.
```
Confidence: high

### RT-6 · The safety-review reader instructions name a refusal as a machine stop and are numbered 1, 2, 3, 4, 4

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/safety-review.md:76
Claim: "1. Find the first event that stopped the machine:
`runtime.command_rejected`, `runtime.safety_input_loss`, ..."
Problem: `runtime.command_rejected` does not stop the machine; the same document
says at lines 47-49 that a refusal "leaves the machine where it was". A reader
following step 1 on an event stream that contains a refusal and a later watchdog
timeout will treat the refusal as the stop and miss the real one. The numbered
list also repeats `4.` twice, so the stability step is unreachable by number.
Evidence: read `docs/runtime/safety-review.md:74-95`; code emits
`runtime.command_rejected` with only `command_sequence_id` and `reason` and
does not halt (`src/robot_cleaner/runtime/control/controller.py:442-459`).
Fix:
```text
old (lines 76-78):
1. Find the first event that stopped the machine: `runtime.command_rejected`,
   `runtime.safety_input_loss`, `runtime.watchdog_timeout`, `runtime.fault`, or
   `cleaning.fault`. Later events are consequences.

new (lines 76-79):
1. Find the first event that explains why the machine stopped or why an actuator
   command was refused: `runtime.command_rejected`,
   `runtime.safety_input_loss`, `runtime.watchdog_timeout`, `runtime.fault`, or
   `cleaning.fault`. Later events are consequences.

old (line 88):
4. 4. Compare the reason with the actuator command. `STALE_COMMAND` points at

new (line 88):
4. Compare the reason with the actuator command. `STALE_COMMAND` points at

old (line 92):
4. For a stability refusal, take the first reason code in `detail` and

new (line 92):
5. For a stability refusal, take the first reason code in `detail` and
```
Confidence: high

### RT-7 · `CommandResultStatus` is consumed across epics but is not published

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/features/command-authorization/contract.md:8
Claim: "| `CommandResult`, `ActuatorCommandResult` | `contracts/control/results.py`
| the command-line scenarios and the evaluation epic |"
Problem: every consumer compares `result.status`, and the enum has a third
value-bearing name, but `CommandResultStatus` appears in no document (`rg
CommandResultStatus docs` is empty). The command-authorization data model also
merges the two result models into one field table, so the reader cannot tell
which table row belongs to which model and the applied-velocity bounds
(`-1.0..1.0`, `-1.5..1.5`) that the model enforces are omitted; the same doc then
claims "every value is bounded by its data model".
Evidence: read `src/robot_cleaner/contracts/control/results.py:9-40`;
`src/robot_cleaner/orchestration/jobs/pane_cleaning.py` imports and compares
`CommandResultStatus`; `rg -n "CommandResultStatus" docs` returns nothing.
Fix:
```text
old (line 8):
| `CommandResult`, `ActuatorCommandResult` | `contracts/control/results.py` | the command-line scenarios and the evaluation epic (`../../../evaluation/README.md`) |

new (line 8):
| `CommandResult`, `ActuatorCommandResult`, `CommandResultStatus` | `contracts/control/results.py` | the command-line scenarios and the evaluation epic (`../../../evaluation/README.md`) |
```
Recommended follow-up (separate edit): split `data-models.md:53-65` into one
table per result model and give the applied-velocity bounds.
Confidence: high

### RT-8 · Requirement 5 requires a pose freshness no data model can express

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/features/stability/requirements.md:17
Claim: "| 5 | The support loads, the wind profile, and the pose are current
within 0.5 s of simulation time; a stale or future-dated one is refused. | — |"
Problem: the pose is the proposed target (`extension_m`, `yaw_rad`,
`elevation_rad` in `StabilityInput`), not a measurement, and the data model gives
it no observation timestamp. `StabilityEvaluator._input_rejections` checks only
`support_observed_at_s` and `wind.observed_at_s`; `evaluated_at_s` is the
evaluation time. No code path can refuse a stale pose, and no test could prove
one. The requirement makes the feature look incomplete when the data model is
right and the wording is wrong.
Evidence: read
`src/robot_cleaner/runtime/safety/stability.py:60-90` and
`src/robot_cleaner/contracts/control/stability.py:123-138`.
Fix:
```text
old (line 17):
| 5 | The support loads, the wind profile, and the pose are current within 0.5 s of simulation time; a stale or future-dated one is refused. | — |

new (line 17):
| 5 | The support loads and the wind profile are current within 0.5 s of simulation time; a stale or future-dated one is refused. | — |
```
Confidence: high

### RT-13 · Two runtime ledger rows misstate the code they ask the owner to change

*Area: [Runtime epic](document/epics/runtime.md)*

Class: BUG
Where: docs/runtime/todo.md:7
Claim: "Publish a narrow runtime interface for the event log and the controller,
so `orchestration/jobs/sequencing.py`, `orchestration/jobs/pane_cleaning.py`, and
`policy/navigation/authorization.py` stop importing runtime internals."
Problem (a): `policy/navigation/authorization.py` imports only
`contracts/control/*` and `contracts/jobs/navigation`; it imports no runtime
module, so one third of the row's scope is stale.
Problem (b) at line 8: the fault-latch row says a fault raised from `PAUSED`,
`DISABLED`, or `BOOTING` "raises `ValueError`, logs nothing". In fact
`raise_fault` halts motion, emits `runtime.state_transition_rejected`, then
raises `ValueError` out of the controller; what it does not emit is
`runtime.fault` and it never locks out. An owner acting on "logs nothing" would
look for a silent path and not find it.
Evidence: `rg -n "robot_cleaner.runtime"` over the three named files returns
`sequencing.py:14` and `pane_cleaning.py:33` only; read
`controller.py:68-87` and `245-260`; ran `raise_fault` from `PAUSED` and
`DISABLED` and observed the `runtime.state_transition_rejected` event before the
exception.
Fix:
```text
old (line 7):
so `orchestration/jobs/sequencing.py`, `orchestration/jobs/pane_cleaning.py`, and `policy/navigation/authorization.py` stop importing runtime internals.

new (line 7):
so `orchestration/jobs/sequencing.py` and `orchestration/jobs/pane_cleaning.py` stop importing runtime internals.

old (line 8):
A fault raised from `PAUSED`, `DISABLED`, or `BOOTING` raises `ValueError`, logs nothing, and leaves the workflow resumable,

new (line 8):
A fault raised from `PAUSED`, `DISABLED`, or `BOOTING` halts motion, logs `runtime.state_transition_rejected` and no `runtime.fault`, raises `ValueError` to its caller, and leaves the workflow resumable,
```
Confidence: high

---

## Evaluation epic

### EVAL-7 · The non-completed-invocation invariant contradicts the `UNSUPPORTED` path

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/job-records/data-models.md:86-88`

Claim:

```text
- **An unreached question stays unevaluated.** A non-completed invocation forces
  capability, policy effect, and authorization to `NOT_EVALUATED`, and `PASS` or
  `FAIL` then requires a completed one.
```

Problem: code (`policy_evidence.py:529-544`) requires
`CapabilityOutcome.UNSUPPORTED` when the invocation is
`InvocationStatus.UNSUPPORTED`, and forces only policy effect and authorization
to `NOT_EVALUATED`. The invariant as written would reject a valid unsupported
result and hides the enum pair `CapabilityOutcome.UNSUPPORTED` /
`InvocationStatus.UNSUPPORTED`.

Evidence: `policy_evidence.py:519-544`; the enums at `:57-66`, `:88-95`.

Fix old → new:

```text
- **An unreached question stays unevaluated.** A non-completed invocation forces
  capability, policy effect, and authorization to `NOT_EVALUATED`, and `PASS` or
  `FAIL` then requires a completed one.
```

```text
- **An unreached question stays unevaluated.** A failed, timed-out, or not-run
  invocation forces capability, policy effect, and authorization to
  `NOT_EVALUATED`; an unsupported invocation forces capability to `UNSUPPORTED`
  and the other two to `NOT_EVALUATED`. `PASS` or `FAIL` requires a completed
  invocation.
```

Confidence: high

---

### EVAL-8 · `ProviderKind` is attributed to the policy epic, but evaluation owns it

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/job-records/README.md:64`, `file-trees.md:40`,
`docs/general-architecture/data-models.md:75`

Claim:

```text
| `ProviderKind`, the prediction origin | policy (`../../../policy/architecture.md`) |
```

Problem: `ProviderKind` and `ProviderFailureReason` are defined in
`src/robot_cleaner/evaluation/evidence/policy_evidence.py:24,68`. The policy
package defines neither, and `glossary.md:556` already says
``In code: `ProviderKind`, `evaluation/evidence/policy_evidence.py` ``. The
Consumes and Shared tables declare a cross-epic import that does not exist and
hide the real producer; the general index repeats the wrong owner.

Evidence: `rg -n "class ProviderKind|class ProviderFailureReason"
src/robot_cleaner`; `glossary.md:556`; `policy_evidence.py:24,68`.

Fix old → new:

1. `README.md:64` — delete the row:
   ```text
   | `ProviderKind`, the prediction origin | policy (`../../../policy/architecture.md`) |
   ```
2. `file-trees.md:40` — delete the row:
   ```text
   | `ProviderKind`, `ProviderFailureReason` | policy (`../../../policy/architecture.md`) |
   ```
3. `general-architecture/data-models.md:75` — move the row to the Evaluation
   table:
   ```text
   | `ProviderKind` | what produced one prediction | policy (`../policy/architecture.md`) |
   ```
   ```text
   | `ProviderKind` | what produced one prediction | job records (`../evaluation/features/job-records/data-models.md`) |
   ```

Confidence: high

---

### EVAL-9 · The policy qualification report link contains a space and never parses

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/policy-qualification/README.md:14`

Claim:

```text
| Policy qualification report (`data-models.md#policy qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

Problem: a bare Markdown link destination cannot contain a space. `markdown-it`
parses the row as literal text, not a link (`link_open` is absent), so the
report row is the only row in the table with no target. `rumdl` passes, so the
docs gates do not catch it.

Evidence: parsed the file with `markdown_it.MarkdownIt()`; the inline token
contains the raw text and no `link_open`.

Fix old → new:

```text
| Policy qualification report (`data-models.md#policy qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

```text
| Policy qualification report (`data-models.md#policy-qualification-report`) | the observed rate, its interval, every quota, the failure categories, and the intervention rate |
```

Confidence: high

---

### EVAL-10 · "Manifest reservation" is one table for three models and omits `PopulationEntry`

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/policy-qualification/data-models.md:42-51`

Claim:

```text

### EVAL-12 · The planned code and test paths contradict the move map and the tree rule

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/job-records/file-trees.md:19-20`

Claim:

```text
| `src/robot_cleaner/evaluation/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/evaluation/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

Problem: the landed move map puts the modules at
`src/robot_cleaner/evaluation/features/job_records/`
(`move-map.json:2467`, `:3196`, `:3299`) and the tests at
`tests/general/evaluation/features/job_records/` (`:16764`, `:16795`). The
documented paths omit `features/`, and `tests/evaluation/...` has no tier
segment, which the conventions require (`tests/<tier>/<epic>/.../features/<feature>/`).
The existing review batch (`plans/oct-31/review/bugs.md`, BUG-5) fixes only the
test line and proposes `tests/general/evaluation/job_records/`, which still
omits `features/`; the source line is not covered there. Separately, the
top-level file-trees (`general-architecture/file-trees.md:54`) puts the job
record store in `evaluation/` infrastructure, while this feature's todo says
move it to the feature path; that destination is still undecided.

Evidence: `move-map.json` rows above; `docs-conventions.md` test-tree rule;
`general-architecture/file-trees.md:54`; `todo.md:9`.

Fix old → new:

```text
| `src/robot_cleaner/evaluation/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/evaluation/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

```text
| `src/robot_cleaner/evaluation/features/job_records/` | the stored results above, from `evaluation/evidence/` |
| `tests/general/evaluation/features/job_records/` | the tests above, plus `test_job_record_counted.py` for the required `counted` field that the current job record does not yet carry |
```

Confidence: high

---

### EVAL-13 · The episode-trace table puts `RawTraceRecord` fields on `RawTrace`

*Area: [Evaluation epic](document/epics/evaluation.md)*

Class: BUG
Where: `docs/evaluation/features/job-records/data-models.md:26-32`

Claim:

```text
| `identity` | scene id, sensor id, sensor frame, frame, runtime mapping revision, and the inventory digests that bind the trace to one scene |
| `sequence_id`, `simulation_time_s` | monotonic step index and simulation time, never wall-clock time |
```

Problem: `RawTrace` (`evidence/trace.py:54-85`) has only `trace_id` and
`records`. `identity`, `sequence_id`, `simulation_time_s`, and the five
reference fields belong to `RawTraceRecord` (`trace.py:24-52`). The table
therefore documents a flat model that does not exist. The identity row also
omits `environment_configuration_digest`, `stage_inventory_digest`,
`sidecar_inventory_digest`, `runtime_mapping_digest`, and `sensor_rig_revision`,
which `TraceIdentity` (`trace.py:9-21`) requires.

Evidence: `trace.py:9-85`.

Fix old → new (replace the body table):

```text
| `trace_id`, `records` | the episode, and its ordered `RawTraceRecord` entries |
| `identity` | scene id, sensor id, sensor frame, frame, runtime mapping revision, and the inventory digests that bind the trace to one scene |
| `sequence_id`, `simulation_time_s` | monotonic step index and simulation time, never wall-clock time |
| `observation_reference`, `command_reference`, `command_result_reference`, `faults_reference`, `dynamic_events_reference` | content references to what happened at that step |
```

```text
| Data model | Field | Holds |
| --- | --- | --- |
| `RawTrace` | `trace_id`, `records` | the episode, and its ordered `RawTraceRecord` entries |
| `TraceIdentity` | `environment_configuration_digest`, `stage_inventory_digest`, `sidecar_inventory_digest`, `runtime_mapping_revision`, `runtime_mapping_digest`, `sensor_rig_revision`, `scene_id`, `sensor_id`, `sensor_frame_id`, `frame_id` | the scene, sensor, frame, runtime mapping, and inventory digests that bind the trace to one scene |
| `RawTraceRecord` | `identity`, `sequence_id`, `simulation_time_s` | the trace identity, the monotonic sequence, and simulation time, never wall-clock time |
| `RawTraceRecord` | `observation_reference`, `command_reference`, `command_result_reference`, `faults_reference`, `dynamic_events_reference` | content references to what happened at that step |
```

Confidence: high

---

---

## Hardware

### HDL-7 · The face-travel angle is 50°, not 73°

*Area: [Hardware](document/areas/hardware.md)*

Class: BUG
Where: `docs/hardware/mechanism.md:212`, `docs/hardware/ADR.md:205`
Claim: "The face also has to stay on the glass across the band, which is `73°` of face travel: at `30°` the face is `60°` from the glass and at `80°` it is `10°`."
Problem: the two reported endpoints differ by 50°, not 73°. The reach study's own open question says "the band needs `50°` of face travel" (`mast-reach-limits/README.md:269`), and its "Head Has To Stay Flat" section gives 60° at the bottom and 10° at the top. ADR 07's open question repeats the 73.
Evidence: read both files and the study. Simple arithmetic: 60 − 10 = 50.
Fix:
- `docs/hardware/mechanism.md:212`: "which is `73°` of face travel" → "which is `50°` of face travel".
- `docs/hardware/ADR.md:205`: "The face swings `73` degrees across the band" → "The face swings `50` degrees across the band".
Confidence: high

### HDL-8 · The todo conflates the joint coordinate with the angle above ground

*Area: [Hardware](document/areas/hardware.md)*

Class: BUG
Where: `docs/hardware/todo.md:7`
Claim: "Re-limit the joint travel to `30` to `80` degrees above the ground and rerun the robot geometry and motion review"
Problem: the joint coordinate is forward tilt from vertical (ADR 05), so the 30–80° band above ground is a joint travel of 10–60° of tilt (`0.18`–`1.04 rad`, as `data-models.md:60` says). As written, the action would set the joint to 30–80° of tilt, which is 10–60° above ground — the opposite mapping, and it would put the mast below the band at the low end. The same row already says "rename the elevation field to tilt", so the row is internally inconsistent.
Evidence: read ADR 05, `data-models.md:17,60`, and the todo row.
Fix:
- old: "Re-limit the joint travel to `30` to `80` degrees above the ground and rerun the robot geometry and motion review"
- new: "Re-limit the joint travel to `10` to `60` degrees of tilt from vertical (the `30` to `80` degree band above the ground) and rerun the robot geometry and motion review"
Confidence: high

### HDL-9 · The visual-only row denies inertia the URDF actually has

*Area: [Hardware](document/areas/hardware.md)*

Class: BUG
Where: `docs/simulation/hardware-definition/data-models.md:23`, `docs/simulation/hardware-definition/data-models.md:141`
Claim: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision, no inertial claim |"
Problem: the URDF gives `elevation_actuator_body` a mass of `0.4 kg` and `elevation_actuator_rod` `0.15 kg`, each with an inertia tensor (`p0_robot.urdf:141-157`). They are visual-only for collision, but not for inertia. The invariant "Every link that propels, supports, contacts, or constrains the robot carries non-empty collision geometry, a finite mass, and a positive-definite inertia" also has no category for the ten `mast_elastic_*` frame links, which carry `0.001 kg` each but no collision and are not in the visual-only list. A reader checking the invariant against the URDF finds both exceptions.
Evidence: read the URDF links and inertias, `data-models.md:23,141-143`, and the URDF's elastic links.
Fix:
- `data-models.md:23` old: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision, no inertial claim |"
- new: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision; the actuator body and rod carry a provisional mass so the assembly mass is complete |"
- Add after the invariant at `data-models.md:141-143`: "The ten `mast_elastic_*` links are passive joint frames: they carry a nominal frame mass and no collision, because the telescoping sections carry the contact geometry."
Confidence: high

### HDL-10 · The brush budget is required and tested but never declared

*Area: [Hardware](document/areas/hardware.md)*

Class: BUG
Where: `docs/simulation/hardware-definition/requirements.md:26`, `docs/simulation/hardware-definition/testing.md:176`, `docs/simulation/hardware-definition/data-models.md:88`
Claim: "with measurable compression and recovery inside a declared particle, step-time, and memory budget" — and "the paired benchmark stays inside the declared median step time and added memory budget against `visual_only`."
Problem: the `BrushParameters` data model lists particle size/count and solver iterations, but no step-time or memory budget. The numbers exist only in `src/robot_cleaner/simulation/genesis/robot/cleaning/benchmark.py:39-40` (`maximum_soft_step_time_s = 0.030`, `maximum_added_peak_rss_mib = 128.0`). The requirement and test point at a declaration that is missing from the canonical document, so the acceptance has no documented threshold.
Evidence: read `requirements.md`, `testing.md`, the `BrushParameters` table, and `benchmark.py`.
Fix:
- `data-models.md:88` old: "`revision` names the set that a run keeps, and `BrushCapabilityMode` states whether the run carried compliant contact at all."
- new: "`revision` names the set that a run keeps, and `BrushCapabilityMode` states whether the run carried compliant contact at all. The paired benchmark budgets are `maximum_soft_step_time_s` `0.030 s` and `maximum_added_peak_rss_mib` `128`."
Confidence: high

### HDL-11 · "Three checks run today" is two

*Area: [Hardware](document/areas/hardware.md)*

Class: BUG
Where: `docs/simulation/hardware-definition/testing.md:7`
Claim: "Three of these checks are simulator-neutral and run today."
Problem: the three Integration checks are the description check (explicitly "Planned at `tests/general/simulation/test_robot_description.py`" and absent), the elastic-mast contract test (exists), and the manual-control test (exists). I ran the two existing files: `tests/general/simulation/test_elastic_mast_contract.py` and `tests/general/simulation/test_drive_genesis_robot.py` — 25 tests pass. No test reads `p0_robot.urdf`; `rg "p0_robot|urdf" tests` finds only an unrelated single-pane fixture. So two, not three, run today.
Evidence: `ls tests/general/simulation`, `rg -l "p0_robot|urdf" tests`, `uv run --locked pytest -q` on the two files.
Fix:
- old: "Three of these checks are simulator-neutral and run today."
- new: "Two of these checks are simulator-neutral and run today; the description check is planned."
Confidence: high

---

## Reference, paper, and shared

### REF-5 · The published-vs-produced table names models that do not exist

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/shared/README.md:24
Claim:
"| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code sets |"
Problem: `Metres`, `Seconds`, `Radians`, `Seed`, and `StepIndex` exist nowhere:
not in `src/`, not in the glossary, not in the data-model index. The glossary
defines a unit *suffix* (`_m`, `_s`, `_deg`, `_rad`), the `simulation_seed`
field, and the `step_index` field. `ActuatorCommand` is also not a model; the
published commands are `DriveVelocityCommand`, `MastPositionCommand`,
`MastVelocityCommand`, and `WaterSetCommand` (`SemanticCommand` is the base).
The identical table is duplicated in `docs-conventions.md:146-147`, where it
already differs ("the four fault-code enums" against "the fault-code sets"), so
the two copies are guaranteed to drift.
Evidence: `rg "Metres|Seconds|Radians" docs` returns only these two tables;
`docs/glossary.md:1624-1663`; `src/robot_cleaner/contracts/control/commands.py`;
`docs/general-architecture/data-models.md:54-56`.
Fix:
old →
"| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code sets |"
new →
"| the unit suffixes (`_m`, `_s`, `_deg`, `_rad`) | `DriveVelocityCommand`, `MastPositionCommand`, `MastVelocityCommand`, `WaterSetCommand`, `PolicyObservation`, `CommandResult` |
| the `simulation_seed` and `step_index` fields | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code enums |"
Apply the same correction at `docs-conventions.md:146-147`, or (preferred)
delete that copy and link to `shared/README.md`, because one fact has one home.
Confidence: high

### REF-8 · The rendering checklist restates an out-of-date asset budget

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/simulation/scene/reference/procedural-environments/realistic-rendering-pipeline-requirements.md:45
Claim: "The scene optimizes for a small coherent investor-review portfolio rather
than a large asset count: `15-30` mesh families, `16-24` residential material
families, and three scene-lighting families…"
Problem: The owning requirement says "13-30 mesh families". The reference is
background and must not own a number that the imported-assets requirement owns;
the two copies already disagree by two families.
Evidence:
`docs/simulation/scene/features/imported-assets/requirements.md:29-31`.
Fix:
old → "`15-30` mesh families"
new → "`13-30` mesh families"
Better: delete the duplicated counts here and link to
`simulation/scene/features/imported-assets/requirements.md`, so the budget has
one home.
Confidence: high

### REF-9 · The manuscript states the target with the wrong unit and a banned term

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/paper/window-cleaner-paper.tex:179
Claim: "jobs, with at least 20 eligible jobs in each mandatory operating-domain
stratum.
The overall observed success rate and every mandatory stratum must meet the"
Problem: `AUT-009` requires "at least 20 eligible attempts in every mandatory
job condition quota". The manuscript substitutes *jobs* for *attempts* and
*stratum* for *job condition quota*; the glossary's Don't say table explicitly
maps "stratum / strata" to "job condition quota". The `.tex` file is not scanned
by `check_dont_say.py`, so the violation passes CI.
Evidence: `docs/prd.md:221`; `docs/glossary.md:1831`;
`scripts/development/checks/docs/check_dont_say.py` (Markdown only).
Fix:
old → "jobs, with at least 20 eligible jobs in each mandatory operating-domain stratum."
new → "jobs, with at least 20 eligible attempts in every mandatory job condition quota."
old → "The overall observed success rate and every mandatory stratum must meet the"
new → "The overall observed success rate and every mandatory job condition quota must meet the"
Confidence: high

### REF-10 · A decision is cited without a link or number

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/simulation/scene/reference/procedural-environments/README.md:39
Claim: "The scene content decisions that these sets inform are in
scene ADR 01
and the imported-asset decision."
Problem: "the imported-asset decision" is neither linked nor numbered, although
two imported-assets decisions exist. `docs-conventions.md` requires a decision
to be cited as `<owner> ADR NN` and linked to `path/ADR.md#NN`; as written the
reader cannot tell whether it means ADR 01 or 02, and `rumdl` cannot check it.
Evidence: `docs/simulation/scene/features/imported-assets/ADR.md` has entries 01
and 02; `docs/docs-conventions.md:441,563-565`.
Fix:
old → "and the imported-asset decision."
new → "and imported-assets ADR 01 (`../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2`)."
Confidence: high

### REF-11 · The grade range is attributed to research that disclaims grades

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/development-context.md:91
Claim: "`near level` to `30` degrees within `1.5 m` of elevation | A scene range
derived from the typology research, not a survey"
Problem: All four typology sets state that slopes and grades cannot be recovered
from their images. The `30`-degree/`1.5 m` range is a design cap owned by
`ENV-013`, not a finding of the reference set, and no derivation record exists.
As written, the row claims a provenance the reference explicitly refuses.
Evidence:
`docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:18-20`
("Dimensions, slopes, clearances … cannot be recovered reliably");
`tralee-residential-frontages/README.md:21-22`;
`dublin-residential-streets/README.md:22-23`;
`docs/prd.md` ENV-013.
Fix:
old → "A scene range derived from the typology research, not a survey"
new → "A design cap chosen to cover the declared `30`-degree capability; the typology sets state that grades cannot be recovered from their images"
Confidence: high

### REF-12 · The primitive table is incomplete against the geometry module

*Area: [Reference, paper, and shared](document/areas/reference.md)*

Class: BUG
Where: docs/shared/geometry/primitives/README.md:16
Claim: "| `OrientedBox` | a local box placed by a transform | `size_x_m`,
`size_y_m`, `size_z_m`, and `transform` as `Transform3D` |"
Problem: The table claims to list "The primitives" but omits `ExtrudedPolygon`,
which lives beside `OrientedBox` in the same module and is used by house and
vegetation geometry. It also omits the `geometry_type` discriminator both
`OrientedBox` and `ExtrudedPolygon` carry, so a reader cannot construct either
model from the table. `ElevationBand` is defined in the same module as well, but
it is duplicated in the region tree; that ownership question belongs with REF-6.
Evidence: `src/robot_cleaner/scene/model/geometry.py:212-240` (both models and
their `geometry_type` fields), `:195-210` (`ElevationBand`).
Fix:
old →
"| `OrientedBox` | a local box placed by a transform | `size_x_m`, `size_y_m`, `size_z_m`, and `transform` as `Transform3D` |
| `Transform3D` | an intrinsic XYZ local-to-parent rotation and translation | `translation` as `Vec3`, `roll_deg`, `pitch_deg`, `yaw_deg` |"
new →
"| `OrientedBox` | a local box placed by a transform | `geometry_type`, `size_x_m`, `size_y_m`, `size_z_m`, and `transform` as `Transform3D` |
| `ExtrudedPolygon` | a simple polygon extruded symmetrically along local Z | `geometry_type`, `vertices_xy_m`, `height_m`, and `transform` as `Transform3D` |
| `Transform3D` | an intrinsic XYZ local-to-parent rotation and translation | `translation` as `Vec3`, `roll_deg`, `pitch_deg`, `yaw_deg` |"
Confidence: high

---

## Cross-cutting

### X-1 · Two ADRs carry `## Open questions` with the body `None.`

*Area: [Cross-cutting](document/areas/cross-cutting.md)*

Class: BUG
Where: docs/simulation/ADR.md:213-215; docs/simulation/scene/ADR.md:48-50
Claim:
```text
## Open questions

None.
```
Problem: the conventions say the section lists questions and that a document
with none does not need a placeholder; `None.` is a status sentence inside a
section that is supposed to be a list. It also means the two files have an empty
section in the checker's view, which hides the difference between "asked and
answered" and "never asked".
Evidence: read both files; `check_docs_structure.py` does not treat `None.` as a
defect because it only checks the heading set.
Fix:
- Delete lines 213-215 from `docs/simulation/ADR.md`.
- Delete lines 48-50 from `docs/simulation/scene/ADR.md`.
Confidence: high

