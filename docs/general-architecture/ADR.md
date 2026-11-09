# General architecture decisions

Numbered decisions that span epics and so belong to no single epic. The entry
format is in [the docs conventions](../docs-conventions.md#decisions).

### 01. Ruff is the only Python quality tool

**Decided:** Ruff formats and lints all Python, with rules `E4`, `E7`, `E9`,
`F`, `I`, and `ANN`; there is no separate type checker. `ANN401` is ignored only
in the simulator backend adapter, whose simulator API is dynamically typed.

**Why:** one fast tool runs in hooks and CI, and both a missing annotation and a
wrong import order still fail the same check. Ruff checks that an annotation
exists; it does not check that the annotation is right.

**Rejected:** Ruff plus strict basedpyright, which keeps static compatibility
checking at the cost of a second tool and its Node runtime. The lost checking
is accepted: a call with a wrong annotation now fails at run time, in the
tests. Selecting a type checker later amends this entry.

Amended 2026-10-30 by [03](#03-pyrefly-checks-type-compatibility): Pyrefly
checks type compatibility, and Ruff remains the only formatter and linter.

2026-07-14

### 02. Python packages are named by responsibility

**Decided:** packages are named for what they own: `contracts`, `scene`,
`evaluation`, `policy`, `runtime`, `simulation`, `orchestration`. Package roots
hold no implementation, imports name the module and not its package, milestone
codes never appear in a module name, and static tests enforce the dependency
direction.

**Why:** ownership and allowed imports become visible in the import path, and
policy and runtime cannot depend on simulated construction.

**Rejected:** broad flat packages; an `application` package for end-to-end
flows.

Superseded 2026-10-30 by the epic and feature tree in [the docs
conventions](../docs-conventions.md#epics-and-features): the layer packages
dissolve into the epics that produce their data models, and `shared/` holds
only what has no producer.

2026-07-20

### 03. Pyrefly checks type compatibility

**Decided:** Pyrefly checks type compatibility across `src/`, `tests/`, and
`scripts/` at its `strict` preset, as the last step of the quality check. It is
pinned to an exact version, because its diagnostics move between releases. The
legacy Genesis adapter and the OpenUSD exporter are exempt by name, because
those libraries publish no type information.

**Why:** Ruff checks that an annotation exists, never that the value fits it.
Pyrefly is the stricter candidate and the only one past 1.0: `strict` adds
implicit `Any`, uninitialized attributes, unused ignores, and `open-unpacking`,
and the first run found names used before assignment that the alternative
misses. It costs about 20 seconds, which the quality job absorbs.

**Rejected:** ty, which is faster and arrives by the same `uv` path as Ruff, but
is a 0.0.x preview with no preset above its defaults; basedpyright, which brings
a Node runtime; leaving type compatibility to the tests, the gap
[01](#01-ruff-is-the-only-python-quality-tool) accepted while the tree moved.

2026-10-30

### 04. A check has to be able to fail

**Decided:** a verification step is admitted only when it can fail on a defect
the step it guards can produce, and only when it checks a fact the step does not
already hold. A generated file's identity is one digest, computed once when the
file is written, and checked at each handover: to another process, another
machine, another run, or another time. Inside one process the typed data model
is the identity, and re-deriving the same value from the same inputs is a copy
of the producer, not a check. Reproducibility — another reader rebuilding a
result from the stored data — is an independent CLI invocation over that data,
not a validator inside the producer. A validator that remains to catch a
hand-edited file is named serialization consistency and is not counted as
proof.

**Why:** a duplicate derivation reads the same bytes again and returns the same
answer, so it can only fire on a partial hand edit while reading as assurance
that is not there. The claim rests on the digest chain from the accepted scene
to the executed attempt to the published number, and on checks at the edges of
that chain.

**Rejected:** keeping the duplicate passes "for safety", which is how a check
that cannot fail displaces the one that can; recomputing a summary inside a
constructor as a proof of reproducibility; re-verifying every file in a corpus
on every evaluation instead of once over the directory that holds the stored
results.

2026-10-31

### 05. Owner acceptance is manual verification

**Decided:** the acceptance a person performs by running a scenario is called
manual verification. Its case table is the feature's `manual-verification.md`,
its entry points are under `scripts/manual-verification/<epic>/.../<feature>/`,
and each case row carries a `Status` of `Not run`, `Accepted`, or `Correction`
that only the owner writes.

**Why:** "verification" named a check that returns pass or fail, the owner's
acceptance of a behaviour, and the list of automated checks, so one word named
three things and the acceptance document read as a test. Naming the act after
the person who performs it removes the homonym and leaves the case table as the
page the owner reads.

**Rejected:** keeping `verification.md` and qualifying it in prose, which leaves
the reader to disambiguate; folding the case table into the feature's
`testing.md`, which would put a human's verdict in the document CI runs.

2026-11-01

### 06. A manual verification script keeps its output beside itself

**Decided:** a manual verification entry point writes its output to an
`artifacts/` directory beside the script, at
`scripts/manual-verification/<epic>/.../<feature>/artifacts/<name>/`, which Git
ignores. There is no repository-wide output tree.

**Why:** the output of a case is read again by the same script as an incremental
cache and by the owner when re-reading a case, so it belongs to the script that
produced it rather than to a second tree that mirrors the feature paths. A
reader that opens the feature's script directory sees the case, its parameters,
and what it recorded.

**Rejected:** a global `artifacts/verification/` mirror of the feature paths,
which duplicates the suffix, moves what the run produced away from its owner,
and needs a second directory to be cleaned and explained.

2026-11-01

### 07. A banned word matches every segment of a name

**Decided:** a Don't-say term matches a word segment anywhere in a name, string,
or comment. Identifiers are split at camelCase, snake_case, kebab-case, and dot
boundaries, and each segment is judged on its own. A qualified compound passes
only when its segments form a permitted phrase the glossary names — `model
provider`, `artifact reference`, `policy qualification` — never because a word
is attached to the banned one. The move-map rows that kept a finding as
"compound: the glossary bans a word as a whole name, never inside a longer
compound" are void and are re-decided under this rule. The `M8*` group is
separate milestone-coded debt, already listed in the naming ledger, and is
renamed in the same pass rather than through this ratchet.

**Why:** the whole-name exception left the code ratchet standing after a
glossary sweep that was meant to remove it. A name can always gain a prefix, so
an exception
for the word inside a longer name is not a rule; the glossary already carries
the permitted phrases that make a qualified compound legible, and those, not the
compound, are the escape. [The naming ledger](../todo/implementation-naming.md)
records the rows to re-decide and the ratchet to lower.

**Rejected:** exempting a word inside a longer identifier, which is what the
previous rule said and what the move map applied 550 times; and renaming every
compound blindly, which would rename permitted phrases such as `model provider`
and `artifact reference`.

**Amended 2026-11-01, by the naming sweep:** two rules the sweep needed are now
part of this decision. A permitted phrase is split the way the text it covers
is, so `OpenUSD stage` covers `openusd_stage` and its own capitalisation; the
phrase list and the scanner agree on one key per phrase rather than two
spellings of the first word. And a symbol, attribute, keyword argument, or
string literal that another package or a protocol declares is not the
repository's vocabulary: `model_config`, `model_dump`, or the `User-Agent`
header is listed once in
`scripts/development/checks/docs/dont_say_code_externals.json` with the source
that owns it, and the scan skips it. That list only shrinks, so it is the
line between our words and a library's, not a second ratchet. Without both,
the sweep would have had to rename `pydantic`'s API and would have reported
`OpenUSD stage` as a violation; with them the code ratchet fell from 3,077
findings to the 28 path segments the ledger names.

2026-11-01

### 08. The composition root package and the console script are deleted

**Decided:** there is no `src/robot_cleaner/orchestration/` package and no
`robot-cleaner` console script. The code that composes a job attempt belongs to
the feature whose workflow it is: `policy/features/cleaning` takes the
single-pane workflow and the mounted cleaning executor;
`policy/features/navigation` takes the two-window route; and
`policy/features/window-order` keeps the job sequencing. A fixed seed and a job
definition are parameters of the case that runs them, not a module of their own.
The entry point that constructs a backend — the fakes, MuJoCo, or the frozen
Genesis reference — is a script; a feature receives the simulator backend
through its port and never imports another epic's `infrastructure/`. An
operation a person performs is a script under `scripts/<area>/...`, and an
acceptance a person performs is the feature's
`scripts/manual-verification/<epic>/.../<feature>/` entry point
([05](#05-owner-acceptance-is-manual-verification)). The fixed-seed demo
commands are deleted; the evaluator invocation goes with them. The policy
qualification runner that replaces it is planned at
`scripts/evaluation/run_policy_qualification.py`, takes the policy qualification
suite as its input, and is not built until the MuJoCo executor exists
([policy qualification testing](../evaluation/features/policy-qualification/testing.md)).
An entry point that only renders, reviews, or prepares a Genesis scene is not
ported: it is deleted with Genesis at MJ-5.

**Why:** a demo is a fixed-seed run with a recorded seed, which is what a
manual-verification case already is, minus the case table and the verdict. Two
entry points for one action leave one of them unmaintained, and the demo's
output under `logs/` is neither acceptance nor stored data. The package also
named no producer: the glossary treats `orchestration` as a Don't-say word, the
docs give composition two homes (a feature's workflow or the evaluation
harness), and the folder had already absorbed code no epic owned —
`orchestration/windows/` landed there on 2026-11-01 because the whole-window
executor had no other path. Keeping the package would need a second entry-point
rule in the tree, the glossary, and this ADR for an interface nobody owns.

**Rejected:** a documented top-level `cli/` and `scenarios/` composition root,
the option the move-map review held open (MM-1 and MM-2). It is a rule change
for a duplicate interface, and `scenarios/` is a fixture glued to a runner,
which the tree splits anyway.

Applied 2026-11-01 by PR 289: `single_pane.py` and the whole-window path
(`window/models.py`, `window/planning.py`, `window/cleaning.py`) moved under
`policy/features/cleaning/`, `site_navigation.py` moved under
`policy/features/navigation/`, and the package, the console script, and the
fixed-seed commands are gone. The two case modules take the simulator backend
and the clock as parameters, so the feature imports no other epic's
`infrastructure/`.

2026-11-01

### 09. Numerical work runs on NumPy arrays

**Decided:** a numerical quantity with more than one element is held and
computed as a `numpy` array, and an operation over its elements is one array
expression, not a Python loop. Poses, points, samples, candidate positions,
scene objects, and image pixels cross into a contiguous array once at the edge
of the work, and the functions that consume them take and return arrays. Python
keeps control flow, the interface, and arithmetic on one value; it does not walk
a collection doing the arithmetic element by element. Pydantic remains the
published interface type ([the stack](stack.md#typed-interfaces)); the caller
converts to the array before the work starts.

**Why:** a scalar loop is not an unoptimized version of the same code; it fixes
the shape of every function that carries the values. The working-position search
measured `49.2 s` for one window, `12,245` mast pose solves, and returned the
identical `WorkingPosition` in `0.35 s` once the search became one batch of
array operations (`efb6343d`, seed `801`). A loop that long also holds the
simulation for its duration. The array form is what a later analytic Jacobian, a
`scipy` routine, or a GPU port consumes, so leaving that step for later no
longer costs a rewrite.

**Rejected:** scalar Python first and vectorizing only the measured hot spot,
which is the path that produced the `49.2 s` search and a second pass over every
caller; iterating over the elements of an array inside a function that already
holds it, which reads as array code and runs as Python.

2026-11-03

## Open questions

- [08](#08-the-composition-root-package-and-the-console-script-are-deleted)
  deletes the Genesis render and review commands with Genesis. Does any of them
  need a script before MJ-5, and which document would own it?
- [03](#03-pyrefly-checks-type-compatibility) exempts the Genesis adapter and
  the OpenUSD exporter. When Genesis is removed, does the exemption shrink to
  the exporter only, and is that enforced by the check or by review?
