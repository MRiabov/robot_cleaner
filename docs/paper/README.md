# WindowCleaner paper

This directory preserves the supplied IEEE conference-paper source for the
WindowCleaner project. It owns the research framing and claims, while the PRD
owns acceptance requirements and the implementation plan owns delivery. The
paper's 90% autonomous-completion target is mirrored by `AUT-009`/`AUT-010`; it
is a required policy qualification target, not a claim that the current
implementation has already achieved that result. Canonical implementation
commitments remain in the documents linked from [`../README.md`](../README.md).

## Contents

- `window-cleaner-paper.tex`: the manuscript source.
- `IEEEtran.cls`: the IEEE conference document class required by the source.
- `figures/`: the four figures referenced by the manuscript.

Generated LaTeX output (PDFs, logs, auxiliary files, and SyncTeX data) is
intentionally excluded from version control.

## Build

From this directory, compile the paper with a LaTeX distribution that provides
`pdflatex`:

```bash
pdflatex window-cleaner-paper.tex
pdflatex window-cleaner-paper.tex
```

Running it twice resolves references. The resulting PDF is a local build
output and must not be committed.
