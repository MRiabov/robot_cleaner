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
findings to the 43 path segments the ledger names.

2026-11-01

## Open questions

- [03](#03-pyrefly-checks-type-compatibility) exempts the Genesis adapter and
  the OpenUSD exporter. When Genesis is removed, does the exemption shrink to
  the exporter only, and is that enforced by the check or by review?
