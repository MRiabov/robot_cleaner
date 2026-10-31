# Docs conventions

How `docs/` is structured and written. This is the meta-document: every other
document follows it, and the scripts under `scripts/development/` enforce the
parts that can be checked. Read it before adding or editing a document.

The rule behind every other rule is **one fact, one home**. A fact written twice
will disagree with itself; a fact written once can be found. A document that is
complete but needs a follow-up question has failed.

## Two readers

- **The repository owner** reads a document without pausing to ask what a term
  means. That is the readability bar.
- **The implementing assistant** reads the same documents to build and change
  the code, and writes and updates them.

One standard serves both: precise prose in the project's ubiquitous language
([glossary](glossary.md)). Every load-bearing term is defined there. A term that
is not in the glossary is either an ordinary English word doing ordinary work,
or a name that has not been coined yet.

## Words

The [glossary](glossary.md) is the only place a product name is coined. A new
name is added there before it appears in a product requirements document, a
design, or code.

One concept, one word; one word, one concept. A synonym is a second name for the
same thing, and the reader has to guess which is authoritative. A homonym is one
name for two things, and the reader has to guess which is meant. Both are
defects.

The `## Don't say` table is the enforced half. Every entry bans the bare term,
and a qualifier is the escape: `surface` is banned, `pane surface` is a
defined term. The table is data, not a schema. It only grows; removing a row is
a recorded decision. It binds documents and code — identifiers, docstrings,
inline code, and paths.

The table is read by `scripts/development/docs/check_dont_say.py`; its pass/fail
examples are
[check_dont_say_ref.md](../scripts/development/docs/check_dont_say_ref.md). The
scan covers document prose and runs in pre-commit and the CI `quality` job.
Identifiers, docstrings, inline code, and paths join it with the code move.

There is exactly one `glossary.md` in the repository. A second copy is a fork,
not a glossary.

A definition taken from an external source keeps its source. The typology
research in `reference/` is one such source: background, not a requirement.

## The tree

The tree mirrors the application. An [epic](glossary.md#epic) is a lasting
slice of the application that closes when its
[exit condition](glossary.md#exit-condition) holds. A
[feature](glossary.md#feature) is a vertical slice of an epic: its code, tests,
and documents share one path suffix. The shared suffix is the point. A change
starts from one feature path and stops at that path's edge, so a reader — a
person or an implementing assistant — does not reconstruct the package tree
before editing one thing. A [nested epic](glossary.md#nested-epic)
is an epic inside another epic, and follows the same rules. `shared/` is the
exception: it is the names every epic uses, with no exit condition and no
owner. It groups its declarations by name family; a group is a directory with a
`README.md`, not a feature.

```text
docs/
  README.md                  the router: reading order and canonical references
  docs-conventions.md        this file
  development-principles.md  how a reviewed development task is defined
  development-plan.md        the build order, milestones, and their checks
  development-context.md     what is true now: proven, assumed, gaps
  glossary.md                the ubiquitous language
  prd.md                     the product requirements
  general-architecture/      rules that bind every epic
  infrastructure/            shared machinery: compute, assets, rendering
  hardware/                  the physical machine
  reference/                 Dublin and Tralee typology research
  paper/                     the LaTeX paper and its figures
  todo/                      the ledger convention and its index
  simulation/                epic
  policy/                    epic
  runtime/                   epic
  evaluation/                epic
  shared/                    names every epic uses; no behaviour, no owner
    geometry/primitives/     the shapes every epic composes from
```

This is the tree. The structure check fails a top-level entry that is not in it,
and a nested directory has to pass the nesting test above to be a feature.

### Epics

| Epic | What it owns | Its `infrastructure/` | Its features |
| --- | --- | --- | --- |
| `simulation/` | building and running a scene | MuJoCo backend, bindings, assets, rendering, OpenUSD export | `scene/` (nested epic), `hardware-definition/` |
| `policy/` | what to clean and where next | window-order plumbing, plan structures, policy proposal plumbing | `window-order`, `cleaning`, `navigation`; perception and policy proposal when their code exists |
| `runtime/` | whether and how an actuator command runs | controller plumbing, safety evaluation | `control-loop`, `command-authorization`, `stability` |
| `evaluation/` | whether a job attempt counted and succeeded | job record store, corpus tooling | `policy-qualification`, `job-records` |
| `shared/` | geometry primitives, units, seeds, step index | none | none |

`evaluation/` is an epic, not a verb. Policy qualification and job records are
its features. The [counted job attempts](glossary.md#counted-job-attempts) have
exactly one definition, in
`evaluation/features/policy-qualification/data-models.md`, and every other epic
links to it. `general-architecture/record-readers.md` holds only the conventions
that bind every epic; it never holds the number.

An epic's shared machinery lives in its own `infrastructure/`, created when it
has content. The backend adapter, the scene
geometry, and the window-order plumbing have nothing to do with each other, and
none of them may be imported by another epic. `shared/` is not an epic and has
no `infrastructure/`.

The list of epics is closed. Adding, removing, or nesting an epic is an entry in
`general-architecture/ADR.md`.

Each epic's `README.md` states its exit condition under `## Closes when`. The
exit condition is a requirement, so it lives there; whether the epic has closed
is progress, so it lives in `development-context.md`. Closing an epic ends its
delivery, not its code: the directories stay, and later work in it is a change
to one of its features.

Each epic's documents:

| Epic | Documents |
| --- | --- |
| `simulation/` | `README.md`, `ADR.md`, `architecture.md`, `timing.md`, `backend-mujoco.md`, `simulation-loop.md`, `steps/`, `experiments/` |
| `policy/` | `README.md`, `ADR.md`, `architecture.md`, `data.md`, `perception.md`, `experiments/` |
| `runtime/` | `README.md`, `ADR.md`, `architecture.md`, `safety-review.md`, `experiments/` |
| `evaluation/` | `README.md`, `ADR.md`, `architecture.md`, `experiments/` |
| `shared/` | `README.md`, `geometry/primitives/README.md` |

An epic's document set names only the documents that hold something no feature
holds. The capability detail of `policy/` lives in its features (`window-order`,
`cleaning`, `navigation`), and of `runtime/` in `command-authorization`,
`control-loop`, and `stability`; the epic document describes how they fit
together and links to them.

`simulation/scene/` is the only nested epic: it owns the assembled scene, its
own `infrastructure/` (assembly, queries, validation, scene joins), and its
content features. `simulation/scene/features/` holds `terrain`, `street-base`,
`house-structure`, `openings`, `glazing`, `vegetation`, `front-garden`,
`backyard`, `interior-dressing`, and `imported-assets`. A family that fails the
nesting test is a section in `simulation/scene/architecture.md`, not a
directory.

`simulation/hardware-definition/` owns the URDF, the mechanism descriptions, and
the mechanism checks; the URDF is the simulation's description of the hardware,
not the hardware document.

`simulation/steps/` is not an epic. It holds the step documents for the scene
build: assembly and loading. Its code lives in
`simulation/scene/infrastructure/` and `simulation/infrastructure/`.

### Cross-cutting directories

Six directories have no package and must not have one:

| Directory | What it holds |
| --- | --- |
| `general-architecture/` | rules that are true for every feature and name no single feature |
| `infrastructure/` | shared machinery: compute, assets, rendering |
| `hardware/` | the physical machine: chassis, water system, power, stability |
| `reference/` | the Dublin and Tralee typology research; source material, not requirements |
| `paper/` | the manuscript, its LaTeX source, and its figures |
| `todo/` | the ledger convention and the index of feature ledgers |

The list is short on purpose. Adding a directory needs a reason, not a heading.

`general-architecture/` holds `README.md`, `ADR.md`, `data-models.md`,
`record-readers.md`, `stack.md`, `testing.md`, `verification.md`, and
`ci-cd.md`. `infrastructure/` holds `README.md`, `ADR.md`, `compute.md`,
`assets.md`, and `rendering.md`. `hardware/` holds `README.md`, `ADR.md`,
`architecture.md`, `mechanism.md`, `stability.md`, `images/`, and
`research/base-internal-mass-layout/`. `reference/` holds `README.md`, `ADR.md`,
and `procedural-environments/`. `todo/` holds `README.md` and `ADR.md`; the
feature actions live beside their features. `paper/`
holds `README.md`, the LaTeX source, and `figures/`, the directory its LaTeX
source names.

### The product

`prd.md` is the one product requirements document. It states the problem, the
roles, and the observable outcome in domain language. It does not name modules,
data models, or file paths.

## The router

`README.md` is the entry point. It gives a reading order — principles, this
file, the glossary, the product, the plan, then the epic for the work at hand —
and a canonical-references table that maps a topic to the one document that owns
it. It does not repeat the tree; it points into it.

## Epics and features

**Verticality.** When working on feature A, its code, tests, documents, and
verification scripts are all at `.../<epic>/.../feature-a/...`, and nothing
about A lives anywhere else. The same path suffix appears in all four trees:

```text
docs/simulation/scene/features/openings/
src/robot_cleaner/simulation/scene/features/openings/
tests/<tier>/simulation/scene/features/openings/
scripts/verification/simulation/scene/features/openings/
```

**The test tree keeps the tier first.** A test lives at
`tests/<tier>/<epic>/.../features/<feature>/`. The tier is the first segment
because it names the CI job that selects the directory. Below it the path is the
source path with `src/robot_cleaner/` dropped, segment for segment. A test of a
repository check sits in `tests/<tier>/tooling/` under the check's own name,
because `scripts/development/` is not a package. The module
`src/robot_cleaner/policy/features/cleaning/planning.py` is tested at
`tests/general/policy/features/cleaning/test_planning.py`, never at
`tests/general/policy/test_planning.py` and never at
`tests/policy/features/cleaning/test_planning.py`. Which tier a test belongs to
is [Testing](general-architecture/testing.md#tiers)'s rule; this rule fixes
only where inside that tier the file sits.

Run output is not in the tree. An entry point writes to
`artifacts/verification/<epic>/.../<feature>/<name>/`, the same suffix with the
output directory named for the script, and Git ignores it. A curated file that
a document cites is copied into `docs/` with its source and stops being run
output.

A feature's name comes from the domain, not from the work that delivered it.
`openings` is a feature; `o3-window-assembly` is a milestone code and is not a
name.

**A feature is not a layer.** An epic does not get one directory for all data
models, one for all behaviour, and one for all tests. A feature is one complete
slice from its requirements through its code and tests.

**The nesting test.** A directory becomes a feature only when all four hold:

1. it has its own scene-object family or semantic-id prefix, or its own
   published data models and reason codes;
2. it has its own pre-proof: a `scripts/verification/<feature>/` entry point, or
   a named end-to-end test in its `testing.md`;
3. it has at least one numbered decision in its own `ADR.md`;
4. it has enough content that one document set would exceed the line cap.

A family that fails any of these is a section in its parent, not a directory.
Nesting is expensive: a child directory implies its own document set, its own
reading path, and its own checks.

**One feature per concern.** `terrain` and `house-structure` are orthogonal to
`window-order` and to rendering. They never share a directory, and a change to
one never requires editing the other's documents.

### What crosses an epic

| Interface | May cross an epic? | Declaration |
| --- | --- | --- |
| `shared/` | yes | none; it holds no behaviour |
| another epic's published modules (`__init__.py`, `models.py`, a named `contract.py`) | yes | the importing feature lists it in its `README.md` |
| another epic's `infrastructure/` | never | none |
| another feature's modules other than its published models and functions | never | none |
| its own epic's `infrastructure/` | yes | none |

A cross-epic import is the invisible sort of coupling: Pyrefly catches a changed
field at the calling module, and nothing catches a dependency that nobody
declared. Listing the import in the importing feature's `README.md` and indexing
the consumer makes it visible, and keeps the count honest. If an epic publishes
twenty data models, it is publishing internals and the split is wrong.

**`shared/` has an admission test.** A name belongs there only if it would
belong in a generic library that knows nothing about cleaning robots. Geometry
primitives, units, seeds, and a step index pass. Anything with an emitter — a
epic that produces it and is therefore its owner — fails, and is published by
that epic instead.

| In `shared/` | Published by its producer |
| --- | --- |
| [geometry primitives](shared/geometry/primitives/README.md) | `SceneObject`, `ResidentialSceneSpec` |
| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the four fault-code enums |
| dimensionless scalars: confidence, probability, budget | anything named after a pane, a front elevation, or a plinth |

A name needed by three epics is not a reason to move it into `shared/`. It is a
reason for one epic to publish it and three to declare the dependency.

**Data models are owned by their producer and shaped by the consumer's
requirements.** Not by a layer, not by a central registry. The producer is the
code that has to keep the data model true; the consumer states what it needs.

- A feature documents the data models it produces in its own `data-models.md`,
  with fields, units, enums, and the invariants it enforces.
- A feature's `README.md` lists the data models it consumes from other
  features, with a link to the producer.
- `general-architecture/data-models.md` holds only the conventions that bind
  every epic and the index of every published data model with its owner. It
  owns no data model itself.

**The document decides, not the current tree.** This document states
the intended structure once. A disagreement between it and the package tree is
fixed by moving the code, or by amending this document and then moving the code.
It is never fixed by editing a document to describe whatever the tree happens to
be.

## Per-feature structure

A feature directory is created with the same six files, whether or not each one
has content yet. `ADR.md` may carry no numbered decision. `testing.md` may name
no end-to-end test yet. The six are always present. An optional file is
not created until it has content, so an empty file is never a placeholder.

| File | Purpose |
| --- | --- |
| `README.md` | what the feature is, its reading path, and the data models it consumes |
| `requirements.md` | the outcome, required behaviour, acceptance, and out of scope, in domain language |
| `data-models.md` | every data model the feature produces: fields, units, enums, invariants, and which are published |
| `ADR.md` | numbered decisions; may carry none yet |
| `testing.md` | the end-to-end and integration test contract |
| `file-trees.md` | the files the feature owns or will own, in code, tests, and documents |

These files are added only when the feature has that content:

| File | Add when |
| --- | --- |
| `architecture.md` | the logic: entities, flows, and what changes when; add it when the requirements and data models do not make the machinery obvious |
| `contract.md` | the feature publishes data models or functions to another feature |
| `storage.md` | the feature writes stored data |
| `verification.md` | a person accepts the feature by running cases, not only by reading a measured result |
| `behaviour.md` | a person can see the feature, or it moves the machine |
| `steps/` | the feature has a staged flow of stored data |
| `experiments/` | the feature measures something |
| `todo.md` | the feature has an owner action that blocks its behaviour |
| `images/` | a document in the feature uses a figure |

An optional file that would be empty is not created. The `README.md` says which
optional files do not apply, so their absence is a decision rather than an
oversight.

A directory is a **feature** when it has `requirements.md`. A directory that
only groups features is a **container** and needs only `README.md`. A directory
with neither is neither, and is a defect.

### `README.md`

The entry point. It answers three questions in one screen: what this is, what to
read next, and what it takes from elsewhere. It never defines a data model; it
names one and links to its owner.

### `requirements.md`

The outcome in domain language. It states what must be true, not how the code
does it. Acceptance uses concrete scenarios — given, when, then — including at
least one meaningful failure. "It compiles" and "the unit tests pass" are not
acceptance.

### `architecture.md`

The logic: entities, flows, and what changes when. This is where a reader
learns how the feature works without reading the code. It does not repeat the
fields from `data-models.md` or the decisions from `ADR.md`; it links to them.
It is optional: most features explain themselves through their requirements and
data models, and an empty file is never a placeholder.

### `data-models.md`

One entry per data model the feature produces. Each entry names the data model,
its fields with units, its enum values, and the invariants the producer
enforces. This is the source of truth for the data model's shape; code and tests
use the same names.

### `contract.md`

The published side of the feature: the data models and functions another
feature may import, and who consumes each one. It is the declaration the import
table depends on. "Do not publish" is a real section: it names the tempting
things that stay inside, so the next reader does not add a dependency by
accident.

### `storage.md`

The stored data the feature writes: path, format, writer, reader, and
retention. It has one home, and data that no one reads is deleted, not
documented.

### `behaviour.md`

What a person sees, what the machine does, and what happens when it cannot
proceed. It is the observable side of the feature, distinct from
`architecture.md`, which explains the machinery. Motion behaviour belongs here:
which physical mode, which sequence, and what the machine does at a limit.

### `testing.md`

The machine-checked contract for the delivered behaviour. Unit tests live beside
the code they exercise and are not listed here. This file lists end-to-end and
integration tests only, named after the observable requirement or safety
invariant they prove.

An end-to-end test exercises the whole path with only an external paid endpoint
mocked. An integration test exercises the feature against its real stored
records. A test that needs neither is a unit test.

### `file-trees.md`

The feature's files, and the document each one belongs to. With several hundred
modules, this is the only thing that answers "if I change this file, whose
document must I update". It is mandatory in every feature.

### `steps/`

A staged flow of stored data gets a `steps/` directory, described below.

### `experiments/`

One dated experiment record per measurement:
`experiments/<YYYY-MM-DD>-<path-label>.md`. There is no global experiments
directory; a measurement belongs to the epic or feature whose question it
answers. The date is part of the name because the numbers belong to a hardware
and package revision. Each experiment record states the question, hypothesis,
data and splits, configuration, exact commands, hardware, outcomes, failures,
and the paths of the job records, episode traces, and other outputs it produced.
A decision links to the measurement; it never copies the numbers.

## Step documents

An epic or feature with a staged flow of stored data gets a `steps/`
directory. The directory is the contract between the steps; the code is
elsewhere.

The name `steps/` is inherited from the docs cutover; whether to rename it is
[open](#open-questions).

| File | Purpose |
| --- | --- |
| `00-end-to-end.md` | why the sequence exists, the steps table, the flow as a diagram, supporting documents, and **What is not here** |
| `io-contracts.md` | the authoritative typed interfaces between steps |
| `NN-<step>.md` | one step: purpose, trigger, preconditions, work, stored data, failure, output, invariants |
| `NNx-<substep>.md` | a sub-step that owns its own fields and algorithm |
| `testing/` | one mirror per step |

`io-contracts.md` is authoritative. It has one row per step with responsibility,
input data model, and output data model; a sub-step table with input, output,
and stored data; and the invariants that hold across the step edge. A step
document that disagrees with it is wrong. The top level stays one page per step;
depth moves into sub-step documents that own their own data models.

A step document points at `io-contracts.md`; it never copies the table. It names
the function that does the work in the first sentence of `## Do`.

`testing/` and `verification/` mirror the steps one for one, software tests and
manual acceptance respectively. Each mirror names the
`scripts/verification/<epic>/.../<feature>/` entry points that pre-prove it in
isolation, and is their index; when the step is a document, its scripts sit in
the document's own directory, beside their peers rather than in a flat
`scripts/verification/`. A script with no document, or a document naming a
script that does not exist, fails the docs check.

A step stays a file until it earns a directory: it has its own sub-steps, its
own stored data, and enough content that one document would exceed the line
cap.

The language is Python for every sub-step. `## Parallelism` records process
count, CPU or GPU, and fan-out. A non-Python sub-step needs a decision,
not a section in a step document.

## Closed headings

`##` lists are closed. An extra `##` is how an unstructured essay returns. The
structure check (`scripts/development/docs/check_docs_structure.py`) parses the
headings and fails a file whose `##` set is not the one below. `###` and `####`
are open unless a file says otherwise. Every document may also end with
`## Open questions` and `## Resolved questions`, in that order, described under
[open and resolved questions](#open-questions).

**A feature's `README.md`** — `## What this is`, `## Read next`, `## Consumes`,
`## Owns`. A feature is the only directory whose README is closed: an epic's
README carries `## Closes when` and `## Read next`, a container's README carries
`## Read next`, and a cross-cutting area's README is an index of the area, so
its section list follows the area's content, including the research and
reference subtrees under it.

**`requirements.md`** — `## Outcome`, `## Requirements`, `## Acceptance`,
`## Out of scope`.

**`architecture.md`** — `## Context`, `## Flow`, `## Failure behaviour`.

**`data-models.md`** — `## Models`, `## Enums`, `## Invariants`.

**`contract.md`** — `## Published data models`, `## Published functions`,
`## Do not publish`.

**`storage.md`** — `## Records`, `## Paths`, `## Retention`.

**`behaviour.md`** — `## Visible behaviour`, `## Motion behaviour`,
`## Failure behaviour`.

**`testing.md`** — software tests that run in CI. H1 and intro, then only
`## E2E` and/or `## Integration`.
`###` is one test. `####` is closed: **Setup**, **Exercise**, and **Verify** are
required in that order; **Fail**, **Mocked**, and **Teardown** are optional
after Verify, in that relative order, at most one each.

**`verification.md`** — the manual acceptance, run by a person. `## Cases` is
the table of scenarios from the feature's acceptance criteria, one row each;
`## Verdict` names the entry point, the output directory, and where the owner's
verdict is kept. Software tests belong in `testing.md`, not here.

**`file-trees.md`** — `## Owned`, `## Documents`, `## Shared`, `## Generated`.

**`00-end-to-end.md`** — `## Why a sequence`, `## Steps`, `## Flow`,
`## Supporting documents`, `## What is not here`.

**`io-contracts.md`** — `## Step contracts`, `## Sub-step contracts`,
`## Invariants`.

**Step documents** — required: `## Purpose`, `## Trigger`, `## Pre`,
`## Must not`, `## Do`, `## Persist`, `## Fail`, `## Out`, `## Invariants`.
Optional: `## Reads`, `## Loads`, `## Sends`, `## Calls`, `## Parallelism`.

**`ADR.md`** — H1 and intro, then `### NN. <decision>` entries, and optionally
`## Open questions` and `## Resolved questions` at the end, in that order.
Nothing else: an entry that needs a section of its own is a decision that is not
narrow enough.

## Decisions

There is no central decisions directory. A decision is an entry in the `ADR.md`
of the feature or epic that owns it:

1. a feature decision goes in the feature's `ADR.md`;
2. a decision that spans an epic's features goes in the epic's `ADR.md`;
3. a decision that spans epics goes in
   `general-architecture/ADR.md`.

The narrowest owner wins. A decision that applies to one feature is not recorded
at the top because it is important.

Length is not the test. An entry is usually a handful of paragraphs, and one
that runs past about thirty-five lines is more likely to hold two decisions than
one; a ten-line entry can still hold two. The question is always whether the
title names one rule:

```markdown
### 07. A scene build starts from its manifest

**Decided:** one scene build is fully described by its manifest. Seed, profile,
generator revision, asset catalogue revision, terrain, simulator backend
revision, sensor rig, robot revision, and job revision are recorded.

**Why:** the manifest is what makes a scene reproducible after the code changes.

**Rejected:** rebuilding from the seed alone, which made the asset catalogue
revision invisible.

2026-10-29
```

**One entry is one decision.** The title is the decision, the `**Decided:**`
paragraph is the rule, and it bounds the entry. A title that needs "and" is two
entries, and a rule that needs a second rule to make sense is a decision that
has not been found yet. A decision that only one feature acts on belongs to that
feature, not to the epic whose document happens to be open.

`**Why:**` gives the reason and `**Rejected:**` names the alternative that was
considered, so the next reader does not propose it again. The date is the day
the decision was made. The three labels are the parts a reader scans, so they
stay bold and each is its own paragraph.

Numbers are per file and two digits: every `ADR.md` counts its own entries from
`01`, so a number names one entry in one file. Two digits are enough because
that counter never reaches three. A repository-wide sequence, which the first
draft used, needs a central allocator, leaves gaps when an entry is withdrawn,
and would have forced the two former `0010`s to be renumbered. A reference from
outside the file names the ADR's owner and links the entry:
`[simulation ADR 03](simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)`.
Inside the same file the number alone is enough: `[04](#04-the-decision)`. The
link text uses the same two digits, so `[0004]` is a leftover rather than a
variant.

No status line. An entry is not "proposed", "accepted", or "done"; it is the
decision that holds until a later entry supersedes it. A superseded entry keeps
its text and gains the supersession date in place. Nothing is deleted for being
superseded.

**A long `ADR.md` is a placement signal, not a length problem.** A decision log
grows, so the cap is never met by trimming a decision. It is met by putting each
decision in the narrowest owner: a decision that only one feature acts on
belongs in that feature's `ADR.md`, and moving it there is the first answer.
Only when the epic's remaining decisions are still architectural and still too
many does the file split into sub-files by subject. Splitting is the last resort
because numbers are per file: a split renumbers entries that other documents
cite, so it is done once, deliberately, and the citations move in the same
change.

### Open questions

A document may end with `## Open questions`. It and
[the resolved section](#resolved-questions) are the only sections that are not a
statement of what is true: they list what the owner still has to settle, so the
work can be read document by document instead of being reconstructed from a
conversation.

- Each line is a question, and it names what would change when it is answered:
  a decision number, a requirement id, or a document.
- The section belongs where the answer will land. A decision that is not made
  yet goes in the `ADR.md` it will enter; a requirement that is not settled goes
  in the document that owns it. In an `ADR.md`, `## Open questions` comes after
  the last entry.
- It is a list of questions, never a plan, a status, or a placeholder for work
  that has an owner. Work with an owner lives in the owning `todo.md`.
- An answered question moves to `## Resolved questions` in the same document. It
  is never edited in place to read as though it was never open, and its answer
  never lives only here. An open-questions section that never shrinks is a
  decision the owner has not been asked to make.

### Resolved questions

`## Resolved questions` is the second half of the same history: what the
document once asked, what settled it, and where the answer lives now. The two
sections are read as one history.

- A line keeps the question in the words it was asked in, states the answer in
  one sentence, links the entry or requirement that now owns it, and gives the
  date it was answered.
- A line names what settled it: `(owner, <date>)` when the owner decided,
  `(study, <date>)` when a recorded derivation or measurement did, and
  `(assistant default, <date>, not owner-verified)` when an assistant proposed
  it. Only an owner or study answer moves a question to this section; an
  assistant default stays in `## Open questions` with that marker until the
  owner confirms it.
- The answer is not new material. The entry or requirement is the source; the
  line restates it only far enough to be read where the question was asked.
- An open-question list is not numbered. A question is named by its words, so
  moving one leaves the rest where they are; a number would have to be
  renumbered or would point at a different question after the move.
- A document with no resolved question does not have the section. It is a
  history of this document's questions, not a list of decisions in general.
- The section is never edited to remove an answer that was later overturned. A
  later entry or requirement supersedes it, and the line links the superseding
  one the same way.

## Named identifiers

A feature is ill-defined until its data models, enums, reason codes, published
functions, stored data paths, step names, and verification entry points are
named in its own documents, before the code exists.

Every identifier is backticked, glossary-derived, and spelled the same in the
specification, the code, and the tests. Do not paste a Pydantic class body into
a document; name the data model and its fields in a table. Do not say "uses" or
"accepts" where a named verb says what happens.

| Verb | Meaning |
| --- | --- |
| **produces** | this feature creates the data model or stored data |
| **reads** | this feature reads the stored data |
| **persists into** | this feature writes the stored data |
| **publishes** | another feature may import the data model or function |
| **consumes** | this feature imports a published data model or function |
| **calls** | this feature calls a named function it does not own |
| **must not write** | this feature may read the data but never write it |
| **emits** | this feature produces the runtime event or log line |

### Pairing rules

1. A step document names only data models that exist in an `io-contracts.md` or
   a `data-models.md`. A name that exists nowhere is a name to coin first.
2. A data model has one producer. A consumer links to the producer; it never
   copies the fields.
3. Each stored result in `storage.md` names its writer and its reader. A stored
   result with no reader is deleted.
4. A `testing.md` test names the requirement or invariant it proves. A test
   with no named requirement is a unit test, and unit tests live beside the
   code.
5. Code names only documented data models, functions, stored data, and paths. A
   documented but unimplemented name is held in a `leftover_*.py` list that may
   only shrink.
6. A `scripts/verification/<epic>/.../<feature>/` entry point names the
   `verification.md` that names it back, and neither exists without the other.

## Markdown

- One H1, and it is the document's title.
- Wrap prose at 80 columns. Tables, fenced code, headings, and links are not
  wrapped. Do not hand-wrap a table; if a cell is a paragraph, the table is the
  wrong shape. `uv run --locked rumdl fmt .` applies the wrap; the pre-commit
  hook does the same for staged files.
- Never let a wrapped line begin with `#`: a link text like `#2517` at the
  start of a line parses as a heading. Keep such a link on one line.
- A heading that would need wrapping is too long; shorten it.
- Metadata (`Status:`, `Owner:`, ...) is a bullet list. Consecutive plain lines
  are one paragraph and reflow merges them.
- Tables use compact separators: `| --- | --- |`.
- File names are lowercase and hyphenated. Code package directories use
  underscores because they are Python imports. A path uses one convention:
  hyphens under `docs/`, underscores under `src/` and `tests/`.
- Links are relative and resolve. Link to a heading anchor, never a line number.
  Cite code as `path::symbol`, and a decision as `<owner> ADR NN`, linked to
  `path/ADR.md#NN`.
- No HTML, no emoji, and no callout blocks. The document is the message.
- No "TODO" in a canonical document. An open action belongs in the owning
  `todo.md`.
- A canonical document describes what is true or required, not how far along
  the work is. Delivery progress lives in `development-context.md`; open work
  lives in the owning `todo.md`.

### Size

| Limit | Value | Applies to |
| --- | --- | --- |
| warning | 800 lines | every Markdown document |
| hard failure | 1,200 lines | every Markdown document |
| exception | no split | `glossary.md`; one ubiquitous-language file, always |
| folder fan-out | 10 entries | one directory, counting its files and its immediate child directories, excluding a child named `images/`, the workspace root, and the `docs/` root, which the tree below already enumerates |
| feature container | 15 entries | `simulation/scene/features/`: its README and one directory per scene content feature are the scene's own map |
| grandfather | never rises | a folder that is already larger, recorded in `tests/general/tooling/test_directory_fanout.py` with the plan that dissolves it |

A document that exceeds the warning is split by subject, not by section number,
except the two that are exempt. A folder that exceeds its limit is grouped by a
real distinction, not by an alphabet. A grandfathered folder does not grow: an
entry added to it goes into a nested folder first, its recorded size falls when
the folder shrinks, and the folder leaves the list once it reaches the limit.

## Writing

- **Describe the logic and the decision, not the code.** Code changes; the
  reason it was written that way is what a later reader needs.
- **Name the actor and the action.** A sentence names the actor: "the runtime
  rejects a stale actuator command" is a sentence; "a stale actuator command is
  rejected" is a mood.
- **One claim per sentence.** A sentence with "and/or" is two claims that have
  not been separated.
- **Define a term at first use, or link it.** Never both. The glossary owns the
  definition; the document owns the use.
- **A disagreement is a finding.** If a document and the code disagree, write
  it in the owning `todo.md` and fix the earlier owner. If the document states a
  requirement, the code moves. If the document states a measurement, the
  measurement is re-run and the document is corrected. A document is never
  edited to describe whatever the tree happens to be.
- **A test proves only what it asserts.** A passing unit test is not a policy
  qualification result, and a schema-valid stub is not delivered behaviour.
- **Do not translate a journal.** A task document that matters becomes a plan in
  `plans/` or an owner action in the owning `todo.md`. Everything else is
  deleted; git keeps it.

## Images

An image lives beside the document that uses it, in an `images/` directory
inside that document's directory. The manuscript keeps `figures/`, the name its
LaTeX source uses. There is no global image tree. Name the image for what it
shows, and say in the document what it proves. An image with no referrer is
deleted.

A documentation image is a JPEG or WebP sized for the page that shows it: at
most 1200 pixels on the long edge, under 500 KB, encoded once from the original
rather than from an earlier re-encode. PNG and GIF are for line art and
animation. All images under `docs/` together stay under 10 MB. A file that
must keep its exact source bytes belongs in the
[asset store](infrastructure/assets.md), not in `docs/`.

## Plans and the ledger

`plans/<batch>/<path-label>.plan.md` is a route to a change: scope, order,
steps, acceptance, and what is out of scope. A plan is not canonical
documentation and is deleted or archived when the change lands.

An owner action lives in the `todo.md` of the narrowest owner: a feature, an
epic, or a cross-cutting area. Each ledger is one table:
`Item | Owner action | Blocks`. A row is deleted when done, and its durable
outcome is recorded in the document that owns the behaviour. `todo/README.md`
describes the rule and indexes every ledger; it holds no actions. A task with no
narrower owner is a finding in the document that owns the behaviour, not a row
in the central directory.

## The checks

A rule that is not checked is a preference. These checks exist or are added with
the tree; until a check lands, the rule is enforced by review, and the check is
added with the rule rather than after it.

| Check | What it proves |
| --- | --- |
| `uv run --locked python -m scripts.development.docs.check_glossary` | the Don't say table binds the glossary's own descriptions; every in-document link resolves; every `In code:` reference exists |
| `uv run --locked python scripts/development/docs/check_dont_say.py --all-tracked` | no governed Markdown file uses an uncovered term from the Don't say table |
| `uv run --locked python scripts/development/docs/check_todo_ledgers.py` | the central todo README is an index with no actions; every feature ledger is indexed, and every action has three cells |
| `scripts/development/docs/check_docs_structure.py` | the documented area set, each area's `README.md` and `ADR.md`, a feature's six documents and their closed `##` sets, router reachability, and the line caps |
| `tests/general/tooling/test_directory_fanout.py` | no directory exceeds its fan-out limit, and a grandfathered directory never grows |
| `rumdl check .`, in the CI `quality` job | Markdown outside `plans/` passes `rumdl check` at 80 columns, and every relative link and heading anchor resolves |
| `pyrefly check`, last in the CI `quality` job | every annotated call fits its annotation; the legacy Genesis adapter and the OpenUSD exporter are exempt by name |
| `uv run --locked python scripts/development/package_structure/check_import_boundaries.py` | a feature imports only the layers beneath it, internal imports name the module that owns the name, and a simulator API is imported only by its backend, lazily |
| `uv run --locked python -m scripts.development.package_structure.check_package_layout` | architecture roots hold no loose module; no filename encodes a milestone; tests are nested by owner; simulator modules use domain names |
| `uv run --locked python scripts/development/package_structure/check_dependency_extras.py` | the base install pulls no simulator, render, or machine-learning stack, and each heavy dependency lives in its extra |
| `uv run --locked python scripts/development/docs/check_docs_images.py --all-tracked` | a tracked image under `docs/` stays under 500 KB, and all of them together under 10 MB |

A check is a test, a linter, or a script under `scripts/development/` that
pre-commit, CI, or a documented local invocation runs. It is not part of the
product CLI: the CLI is a feature of the product, and a documentation rule is
not. Each check must be able to fail on a real defect; a check that cannot fail
is decoration.

The checks are grouped by subject, and the fan-out limit keeps the grouping
real: `docs/` holds the ones that read `docs/`, and `package_structure/` the
ones that hold the package's module tree, imports, dependencies, file sizes, and
the code move map. A check that reads only its own input stays at the root.

An allowlist (`leftover_*.py`) keeps the check green on the older tree and may
only shrink. A new gap fails immediately. A stale entry fails with "leftover X
is gone; remove it", and an entry for something that does not exist fails too.

## What this document does not own

- The product behaviour and its acceptance: `prd.md`.
- The words: [glossary.md](glossary.md).
- The build order: `development-plan.md`.
- What is true now: `development-context.md`.
- How a reviewed task is defined: `development-principles.md`.

## Open questions

- Is `behaviour.md` part of the feature document set? No feature carries one,
  and the requirements and architecture already describe the motion, so either a
  feature that moves the machine gets one or the optional file is deleted from
  [the per-feature structure](#per-feature-structure).
- Does every feature README have to name each optional file that does not apply?
  The rule says so, and most READMEs name one or two absences and stay silent on
  the rest, so either they list them all or the rule names only the absences a
  reader would question.
- Is `steps/` the right name for a staged flow? The owner's other repositories
  use `pipeline/`; this name arrived with the docs cutover and has not been
  confirmed. A rename would touch this file and every owner's `steps/`
  directory.
