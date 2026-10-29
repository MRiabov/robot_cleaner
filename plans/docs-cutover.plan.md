# Docs cutover plan

Status (2026-10-29): nothing written yet. `docs/` is 113 files and 29,382 lines
- 49 development-task journals with 37 distinct status strings, 20 separate
decision files, and canonical architecture documents that still describe
Genesis as the backend in 113/61/35 places. The ADR format is one file per
decision with a context section, considered options, and a follow-up work plan.

Context and decisions:
- The working reference tree is `~/Work/job/RunAudit/runaudit/docs/`, whose
  `develop` branch carries the current convention.
- [Decision 0018](../docs/simulation/ADR.md) - the simulator decision, whose
  implementation backlog moves out of the ADR and into a plan.

## PR 1 - The skeleton and the conventions

Goal: the tree exists, empty, with the rules written down.

In scope:
- `docs/README.md` as a router: reading order plus a canonical-references table.
- `docs/docs-conventions.md`: the layout, the per-area file set, the nesting
  test, the ADR entry format, the line caps.
- `docs/development-principles.md` and `docs/glossary.md`.
- The area directories with their `README.md` and `ADR.md`, initialised empty
  the way the reference does it, plus `.gitkeep`-free placeholders that state
  what the area owns.
- Move the existing research corpora to `docs/reference/` unchanged.

Out of scope:
- Moving any canonical content. This PR adds structure and removes nothing.

Acceptance:
- The tree matches the layout in the conventions document.
- A structure check script passes over it.
- No existing file is edited or deleted, so the diff is additive only.

## PR 2 - Relocate the decisions

Goal: `docs/decisions/` is gone and every decision has exactly one home.

In scope:
- Each of the 20 `docs/decisions/NNNN-*.md` files becomes a numbered entry in
  the `ADR.md` of the area that owns it. Decisions that cross areas go to
  `general-architecture/ADR.md`.
- Entries are rewritten to the five-to-fifteen-line shape: bold decision, one
  paragraph, `Why:`, `Rejected:`, date.
- Superseded decisions keep their old text and gain the supersession date
  in place. Nothing is deleted for being superseded.
- The implementation backlog inside ADR 0018 moves to
  `plans/mujoco-migration.plan.md`; its benchmark table moves to
  `docs/simulation/evidence.md`; its open choices move to the PR that must
  settle them.
- Delete `docs/decisions/`.

Acceptance:
- `rg -N '^\+?Status:' docs/**/ADR.md` shows no per-decision status lines.
- Every former decision number resolves to exactly one entry, recorded in the
  PR description as a mapping table.
- No `ADR.md` exceeds 200 lines.

## PR 3 - Move the canonical content and delete the journals

Goal: the specification lives in `docs/`, and the journals are gone.

In scope:
- Fill `simulation/`, `infrastructure/`, `general-architecture/`, `ml/` from
  the existing `docs/software/`, `docs/hardware/`, `docs/product/`, and
  `docs/evaluation/` content, one fact one home.
- Delete `docs/development/tasks/` entirely. Anything in it that still matters
  is either a plan in `plans/` or an entry in `docs/todo/README.md`.
- `docs/todo/` becomes a one-table ledger, `Item | Owner action | Blocks`,
  with entries of twenty to a hundred lines. An entry is deleted when done.
- Delete `docs/software/`, `docs/product/`, `docs/hardware/`,
  `docs/evaluation/`, `docs/research/` after their content is re-homed.
- Write `docs/general-architecture/ci-cd.md` from what PR 1 of the developer
  loop actually built, not from what was once intended.

Out of scope:
- Rewriting the engineering claims. This PR moves prose; it does not re-prove
  anything. A claim that is now false is deleted, not softened.

Acceptance:
- `docs/` contains no file over 1,200 lines and warns over 800.
- No document references a milestone number, a task document, or a JSON
  evidence blob as its acceptance.
- Every internal link resolves.

## PR 4 - The gates, and AGENTS.md

Goal: the documentation cannot silently drift again.

In scope:
- A `docs-check` script enforcing the per-area file set, the presence of
  `README.md` and `ADR.md`, link resolution, and the line caps.
- Markdown lint and format, with `plans/` excluded.
- `AGENTS.md` cut to under 100 lines: the entry rules, the doc router, the
  verification command, and the worktree rule. Everything else moves into the
  document that owns it.
- Wire `docs-check` into `./run check`.

Acceptance:
- A broken link, a missing `README.md`, and an over-long file each fail
  `./run check`.
- `AGENTS.md` is under 100 lines.

## Order and handoff

PR 1 → PR 2 → PR 3 → PR 4. PR 1 is additive and safe on its own; PR 3 is the
destructive one and must not start until PR 2 has given every decision a home,
because PR 3 deletes the directory those decisions came from.

Do not translate the journals. A task document that matters is a plan in
`plans/` or an owner action in `docs/todo/`. Everything else is deleted, and git
keeps it.
