# Cross-cutting findings

Findings that belong to no single area: two documents that duplicate an open
question, a rule the whole tree applies inconsistently, and two area audits that
reach opposite conclusions. Read-only audit at commit `b3bb8d85`.

### X-1 · Two ADRs carry `## Open questions` with the body `None.`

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

### X-2 · The same open question is asked in two or three homes

Class: OPEN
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

Class: OPEN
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
