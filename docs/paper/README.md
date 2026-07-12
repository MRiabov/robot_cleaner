# WindowCleaner paper

This directory preserves the supplied IEEE conference-paper source for the
WindowCleaner project. It is a research/design manuscript, not a statement of
the repository's current P0 implementation scope. The canonical product and
implementation commitments remain in the documents linked from
[`../README.md`](../README.md).

## Contents

- `window-cleaner-paper.tex`: the manuscript source.
- `IEEEtran.cls`: the IEEE conference document class required by the source.
- `figures/`: the four figures referenced by the manuscript.

Generated LaTeX artifacts (PDFs, logs, auxiliary files, and SyncTeX data) are
intentionally excluded from version control.

## Build

From this directory, compile the paper with a LaTeX distribution that provides
`pdflatex`:

```bash
pdflatex window-cleaner-paper.tex
pdflatex window-cleaner-paper.tex
```

Running it twice resolves references. The resulting PDF is a local build
artifact and must not be committed.
