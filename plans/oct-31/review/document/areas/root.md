# Root and product audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 8 mechanical findings and 7 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Root documentation audit

Scope note: `docs/prd.md` holds 114 requirement ids (MOB, ARM, CLN, OPR, REM,
AUT, PWR, PHY, LOG, COM, ENV, ROB). There are no `PID-*` or `XXX-*` ids in the
tree. The PRD has 28 open questions and 4 resolved ones; no document states a
count, so no count is contradicted. `rumdl check` resolves every relative link
and heading anchor in the six root documents, and `check_docs_structure.py`
exits 0, so the findings below are content and bookkeeping, not broken links.

### ROOT-1 · The product measure has two job-completion definitions and undefined pane classes

Class: OPEN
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

Class: OPEN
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

### ROOT-3 · Development context claims counted job attempts are built; the ledgers say they have no producer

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

### ROOT-4 · The pyrefly gate is documented as running in CI and does not exist anywhere

Class: OPEN
Where: docs/docs-conventions.md:655 (also docs/development-principles.md:211-218,
docs/general-architecture/stack.md:77,82, docs/general-architecture/verification.md:47,49)
Claim: "`pyrefly check`, last in the CI `quality` job | every annotated call
fits its annotation; the legacy Genesis adapter and the OpenUSD exporter are
exempt by name"
Problem: pyrefly is not a dependency in any group, not configured in
`pyproject.toml`, not a pre-commit hook, and has no step in `.github/workflows/ci.yml`.
The only place that says how it arrives is the unlanded code-restructure plan
PR 13, and `development-context` says no move has started. Three canonical
documents tell a reader that type compatibility is enforced when running the
documented command fails with "command not found".
Evidence: `pyproject.toml` `dependency-groups` (checks, dev, developer-compute)
and `[tool]` tables contain no pyrefly; `.pre-commit-config.yaml` has no hook;
`ci.yml` lines 47-70 have no pyrefly step; `plans/oct-29/code-restructure.plan.md:352`
is "PR 13 - Add `pyrefly` and enforce it as the last check".
Fix: options. (a) Land PR 13: pin pyrefly, add `[tool.pyrefly]`, add the CI step
last. (b) Until then, mark the row and the three present-tense claims as not yet
enforced. Recommended now: (b), because a check table is a claim a reader acts
on. Replace the row with
"| `pyrefly check`, last in the CI `quality` job, when code-restructure PR 13 lands | every annotated call fits its annotation; the legacy Genesis adapter and the OpenUSD exporter are exempt by name |",
and change "Pyrefly checks the compatibility" in stack.md to the future tense.
Confidence: high

### ROOT-5 · The build order still lists the landed docs cutover as a track that must run before step 1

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

### ROOT-6 · The plan freezes an EASY suite, reruns it per tier, and violates the one-run rule

Class: OPEN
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

### ROOT-7 · The plan says every verified step has a verification entry point; the tree has no scripts/verification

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

### ROOT-10 · Six P0/P1 requirements are referenced by no document, test, or ledger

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

### ROOT-12 · The benchmark sentence reports the drive maximum as a brush-contact rate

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

### ROOT-15 · The mandatory local gate runs the complete general tier, which the instructions forbid locally

Class: OPEN
Where: AGENTS.md:33-35 (also docs/development-principles.md:82-83)
Claim: "`uv run --locked pre-commit run --all-files` must pass. Run at most a
hundred focused simulator-neutral tests locally. CI owns the complete tiers."
Problem: The pre-commit `pytest` hook runs `uv run --locked --extra render pytest tests/general`
with `always_run: true`; `tests/general` holds 362 test functions (more with
parametrisation). The mandatory gate therefore runs the complete general tier on
every commit, while the instruction says not to run the complete tier on a
developer laptop and that CI owns it. An assistant cannot satisfy both rules.
Evidence: `.pre-commit-config.yaml` hook `pytest`;
`rg -c '^def test_|^    def test_' tests/general` sums to 362; development-principles:82-83
("The complete general tier and the full CI run in GitHub Actions. Do not run
them on a developer laptop during ordinary work.").
Fix: options. (a) Narrow the hook to changed files or a marked subset, so the
local gate stays under the hundred-test budget. (b) Keep the hook and correct
the instructions: "the mandatory pre-commit gate runs the general tier; add no
more than a hundred focused tests beyond it, and CI owns the environment-generation
tier and the full run." Recommend (b) if the general tier is meant to be the
local safety net; choose (a) if commit latency is the priority. The owner should
decide, because the gate is the merge rule.
Confidence: high
