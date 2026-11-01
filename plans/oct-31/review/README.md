# Documentation and feature audit, 2026-10-31

Status (2026-10-31): open. This is a review batch, not a change. Nothing under
`docs/` or `src/` was edited; every fix below is a proposal with the exact text
to replace. The audit base is commit `b3bb8d85`; the tree moved once during the
audit (the "evaluation harness" rename) and the area reports were re-read
against the new commit.

Status (2026-11-01): re-read against `6ca74ee9`. Eight of the 90 open questions
are closed by work that landed after the audit base (`GA-1`, `GA-3`, `GA-12`,
`SIM-1`, `SIM-9`, `SIM-11`, `EVAL-1`, `HDL-14`), eight record partial progress
(`HDL-12`, `REF-4`, `REF-6`, `X-2`, `SCN-6`, `SCN-10`, `SCX-8`, `SIM-13`), and
two are tracked in issues rather than awaiting a decision here (`ROOT-2` in
#299, `HDL-5` in #297/#300 with implementation sequenced in #298). Two are
decided and need implementation work (`ROOT-1`, `RT-3`), and eight qualification
questions are deferred until a policy solves one EASY case (`ROOT-6`, `X-3`,
`EVAL-2`, `EVAL-4`, `EVAL-6`, `EVAL-11`, `EVAL-15`, `POL-8`). The remaining 61
are ordered for decision at the top of
[open-questions.md](open-questions.md#priority-for-the-owner-2026-11-01).
The area reports remain the 2026-10-31 snapshot; the live status of every entry
is in `open-questions.md`. The 70 mechanical bugs in [bugs.md](bugs.md) were not
re-audited in this pass.

Scope: all 229 canonical documents under `docs/`, the 19 feature document sets,
the router, the glossary, the todo ledgers, and the claims those documents make
about code, tests, scripts, config, and data.

## Three audits and a code critique in this directory

The project is a master's thesis, not a product company. The reviews are ordered
by that scope:

1. **The thesis audit** — what the thesis argument and evidence need: research
   questions, related work, a claim-evidence matrix, an experiment matrix,
   statistics, oracle leakage, validity threats, a chapter map, and a fallback
   shape. Start at [thesis-audit.md](thesis/thesis-audit.md), then
   [thesis-gaps.md](thesis/thesis-gaps.md) and
   [thesis-plan.md](thesis/thesis-plan.md).
   [thesis-p2-split.md](thesis/thesis-p2-split.md) reclassifies the product
   gaps.
2. **The architecture audit** — 97 gaps about what a *product* would need:
   cloud, fleet, identity, safety case, hardware lifecycle. Most are P2 by
   design. Start at [architecture-audit.md](architecture/architecture-audit.md),
   [architecture-gaps.md](architecture/architecture-gaps.md), and
   [architecture-decisions.md](architecture/architecture-decisions.md); read it
   as future work, not as the thesis backlog.
3. **The document audit** — 160 findings about what a document claims versus
   what the tree contains: 70 mechanical bugs and 90 decisions, plus a
   per-feature readiness table in
   [feature-inventory.md](document/epics/feature-inventory.md).
4. **The code critique** — 22 software findings about the seams the MuJoCo
   migration must cross: the two backend ports, the factory path, the neutral
   loop, the scene specification, the fake cleaning and navigation scenarios,
   the Genesis-only qualification corpus, and the import-boundary gap. Start at
   [code-audit.md](code/code-audit.md). It is read-only and is the input to
   [the MuJoCo plan](../mujoco-migration.plan.md).

If the question is "what is missing for the thesis?", read the thesis audit.
If it is "what would a product need?", read the architecture audit. If it is
"which sentence is wrong?", read the document audit.

## Result

**160 findings: 70 mechanical bugs and 90 decisions for the owner.** The
architecture audit adds **97 gaps: 38 critical, 51 high, 8 medium**, and 20
decisions that close most of them. The thesis audit adds **30 gaps** that
change a thesis claim or chapter, and three viable thesis shapes. The code
critique adds **22 software findings: 8 blockers and 14 high**, separate from
the document and product gaps.

| Area | Bugs | Open | Report |
| --- | --- | --- | --- |
| Root and product | 8 | 5 | [root.md](document/areas/root.md) |
| General architecture and infrastructure | 5 | 10 | [general-architecture.md](document/areas/general-architecture.md) |
| Glossary and vocabulary | 4 | 11 | [glossary.md](document/areas/glossary.md) |
| Simulation core | 9 | 6 | [simulation.md](document/epics/simulation.md) |
| Scene (core and ten content features) | 13 | 14 | [scene.md](document/epics/scene.md) |
| Policy epic | 7 | 8 | [policy.md](document/epics/policy.md) |
| Runtime epic | 6 | 8 | [runtime.md](document/epics/runtime.md) |
| Evaluation epic | 6 | 8 | [evaluation.md](document/epics/evaluation.md) |
| Hardware | 5 | 9 | [hardware.md](document/areas/hardware.md) |
| Reference, paper, shared | 6 | 8 | [reference.md](document/areas/reference.md) |
| Cross-cutting | 1 | 3 | [cross-cutting.md](document/areas/cross-cutting.md) |

The two working files are:

- [Bugs](bugs.md): every mechanical fix, with the verbatim text and its
  replacement, ordered by area.
- [Open questions](open-questions.md): every decision, with the options and the
  default I would take.

The per-feature completeness view — requirement rows against acceptance
scenarios, test headings against requirement ids, ledger rows, and optional
documents — is in [feature-inventory.md](document/epics/feature-inventory.md).
That file is the short answer to "which feature is not ready to accept".

## Read this first

If you read nothing else, these are the findings that change what the project
may claim:

1. **A checked-in qualification test fails.** The result file the test reads was
   deleted by the docs cutover, no CI job runs `tests/qualification`, and the
   storage document still points at it.
   `pytest tests/qualification/environment/test_environment_checked_in_evidence.py`
   fails with `FileNotFoundError`
   ([EVAL-1](document/epics/evaluation.md#eval-1--the-checked-in-per-scene-result-is-gone-and-its-test-fails)).
2. **The reach study places the tank at the wrong centre of mass.** The
   published snippet keeps the tank at `X=0` while the packaging study puts it
   at `X=+185 mm`; the full-stroke angle moves from about 60° to 65°, and the
   same numbers are repeated in ADR 08, the mechanism, and stability
   ([HDL-2](document/areas/hardware.md#hdl-2--the-reach-study-is-computed-with-the-tank-in-the-wrong-place)).
3. **Elevation still means two angles.** The stability contract reads
   `elevation_rad` as above-ground while ADR 05 says every field carries tilt,
   and `pane_cleaning.py:349` compares the two frames
   ([HDL-1](document/areas/hardware.md#hdl-1--the-elevation-field-still-means-two-different-angles)).
4. **The plan measures the product in a way the one-run rule forbids.** It
   freezes an EASY suite at step 13, gates P0 at 14, then reports P1/P2 from the
   same suite at 17-18
   ([ROOT-6](document/areas/root.md#root-6--the-plan-freezes-an-easy-suite-reruns-it-per-tier-and-violates-the-one-run-rule)).
5. **`development-context.md` claims counted job attempts are built** while both
   evaluation ledgers say the field and the producer do not exist
   ([ROOT-3](document/areas/root.md#root-3--development-context-claims-counted-job-attempts-are-built-the-ledgers-say-they-have-no-producer)).
6. **The data-adequacy audit is a hand-written declaration, not a sample scan,**
   and the experiment record turns an empty catalogue into a finding about the
   scene work
   ([POL-2](document/epics/policy.md#pol-2--the-audit-rule-says-it-builds-samples-but-the-checked-in-audit-trusts-a-declaration)).
7. **The pyrefly gate does not exist** in `pyproject.toml`, pre-commit, or CI,
   although four documents describe it as running
   ([GA-1](document/areas/general-architecture.md#ga-1--the-pyrefly-gate-is-described-as-running-and-is-absent-from-the-build-unpinned-and-failing)).
8. **A P0 requirement is outside the requirements table.** The privacy-glazing
   row in `glazing/requirements.md` is wrapped after a blank line, so it renders
   as a paragraph and disappears from the table
   ([SCN-2](document/epics/scene.md#scn-2--the-privacy-glazing-requirement-falls-out-of-the-requirements-table)).

## How the audit was run

Eleven parallel read-only audits by area: root and product, glossary, general
architecture and infrastructure, simulation core, hardware and hardware
definition, scene core, scene content, policy, runtime, evaluation, and
reference/paper. Each was told to distinguish a specification that is not built
(not a bug) from a document that claims delivery the tree contradicts, and to
give exact old/new text for every mechanical finding. I then deduplicated across
areas, re-checked the severe claims against the tree, and merged the two scene
reports into one. Five findings appear in more than one area report; they are
listed once in the buckets (ROOT-4 and ROOT-15 duplicate GA-1 and GA-3, EVAL-3
duplicates ROOT-3, and two scene-content findings duplicate GA-9 and SCN-6), so
the area reports carry a few more entries than their bucket count. Line numbers
were captured while `b3bb8d85` landed; where a quote and a line number disagree,
the quote is the identifier.

**The tree moved under the audit.** The typology reference moved under the
scene epic in `79a3eb59`, after the audit base. The findings here are re-pointed
to `docs/simulation/scene/reference/`; the content of each finding is unchanged.

The local doc gates all pass (`check_docs_structure`, `check_glossary`,
`check_dont_say`, `check_todo_ledgers`, `rumdl`), so none of these findings is a
lint failure. Several are things the gates structurally cannot see: a table
broken by a blank line, a link destination with a space, a promise of a check
that was never written.

## What was checked, and what passed

| Check | Result |
| --- | --- |
| Documentation structure, closed headings, line caps, router reachability | passes |
| Glossary `In code:` references resolve to a real file and symbol | 0 unresolved by the checker; 4 pointer defects the substring check cannot see |
| Don't-say table over tracked Markdown | passes; plurals and third-person verbs escape it ([GLOS-2](document/areas/glossary.md#glos-2--the-ban-list-matches-one-surface-form-so-banned-plurals-and-verbs-pass)) |
| Todo ledgers: indexed, three cells per row, no central actions | passes; one row is already done ([GA-7](document/areas/general-architecture.md#ga-7--the-general-architecture-ledger-keeps-a-row-whose-file-was-deleted-two-commits-before-the-map-landed)) |
| Relative links and ADR anchors | resolve; one destination with a space does not parse ([EVAL-9](document/epics/evaluation.md#eval-9--the-policy-qualification-report-link-contains-a-space-and-never-parses)) |
| Feature six-document sets | complete in all 19 features |
| Requirement ids cited by an owning document | 54 of 115 are never cited outside `prd.md`; 6 are P0/P1 ([ROOT-10](document/areas/root.md#root-10--six-p0p1-requirements-are-referenced-by-no-document-test-or-ledger)) |
| Test headings naming a requirement id | 16 of 91 ([X-4](document/areas/cross-cutting.md#x-4--the-test-contract-names-a-requirement-id-in-16-of-91-headings)) |
| Checked-in qualification evidence | one test fails ([EVAL-1](document/epics/evaluation.md#eval-1--the-checked-in-per-scene-result-is-gone-and-its-test-fails)) |

## Order of work

1. Apply [the bugs](bugs.md). They are mechanical and independent; the only
   ordering constraint is that `SCX-5` touches ten scene `file-trees.md` files
   and the scene ledger in one substitution.
2. Answer [the open questions](open-questions.md) in listed order. `ROOT-1`,
   `ROOT-6`, and `X-3` decide what the product measure and the job record mean;
   the rest of the list is downstream of those three.
3. Regenerate [the feature inventory](document/epics/feature-inventory.md) after
   the fixes and use it as the acceptance checklist per feature.
