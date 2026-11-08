# WindowCleaner paper

This directory holds the manuscripts and the material mined for them. It owns
the research framing and claims, while the PRD owns acceptance requirements and
the implementation plan owns delivery. The paper's 90% autonomous-completion
target is mirrored by `AUT-009`/`AUT-010`; it is a required policy qualification
target, not a claim that the current implementation has already achieved that
result. Canonical implementation commitments remain in the documents linked
from [`../README.md`](../README.md).

## Contents

- [paper.md](paper.md): the current preliminary manuscript, in Markdown and
  IEEE conference structure. Its HTML comments hold the source notes mined from
  `docs/`; the prose is written by the author from those notes.
- `window-cleaner-paper.tex`: the earlier manuscript source, kept for reference
  and for its IEEE conference setup.
- `IEEEtran.cls`: the IEEE conference document class required by the source.
- `figures/`: the four figures referenced by the earlier manuscript.

Generated LaTeX output (PDFs, logs, auxiliary files, and SyncTeX data) is
intentionally excluded from version control.

## Build

`paper.md` is the working manuscript and is converted to IEEEtran LaTeX after
the prose is settled. The commands below apply to the earlier `.tex` source
only.

From this directory, compile the paper with a LaTeX distribution that provides
`pdflatex`:

```bash
pdflatex window-cleaner-paper.tex
pdflatex window-cleaner-paper.tex
```

Running it twice resolves references. The resulting PDF is a local build
output and must not be committed.
