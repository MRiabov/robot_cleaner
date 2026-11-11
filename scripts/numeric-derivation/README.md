# Numeric derivations

Rerunnable arithmetic behind the numbers in the documents. A number that came
from a calculation, not from a measurement or a manufacturer quote, has a
script here. The script is the answer to "where did this number come from".

## Where a file lives

A feature mirrors the document it backs. The document tree keeps the hyphenated
name; the script tree uses underscores so one feature can import another, the
same way `src/robot_cleaner/` uses underscores against the document's hyphens:

```text
docs/hardware/research/computation/base-internal-mass-layout/README.md
scripts/numeric-derivation/hardware/research/base_internal_mass_arrangement/
```

The code name also follows the study's own title, *Robot Base Internal Mass
Arrangement Study*. The document directory keeps the older `layout` spelling,
which the naming check bans in code.

Each feature directory holds:

| File | What it holds |
| --- | --- |
| `models.py` | the typed fields and the constants the feature owns; no calculation |
| `derive.py` | the entry point: does the calculation and writes `results.json`; silent by default |
| `report.py` | the human-readable tables, imported only when `derive.py --show` runs |
| `results.json` | the cached result, with `derived_at`; committed because it is small and is the value other features read |

Another feature imports `models.py`, or reads `results.json` when it only needs
the values. The cache is what keeps an import from recomputing the whole study.

## Running order

```bash
# 1. derive the packaging study
uv run --locked python scripts/numeric-derivation/hardware/research/base_internal_mass_arrangement/derive.py \
    --mass-study docs/hardware/research/computation/base-internal-mass-layout/layout-v0.json

# 2. read its cache in the studies that depend on it
uv run --locked python scripts/numeric-derivation/hardware/research/mast_reach_limits/derive.py \
    --mass-results scripts/numeric-derivation/hardware/research/base_internal_mass_arrangement/results.json \
    --stability-parameters config/stability/p0-feasibility-v1.json

uv run --locked python scripts/numeric-derivation/runtime/features/stability/derive.py \
    --mass-results scripts/numeric-derivation/hardware/research/base_internal_mass_arrangement/results.json \
    --stability-parameters config/stability/p0-feasibility-v1.json
```

The scripts write their cache and print nothing by default. Add `--show` to
print the table from `report.py`; a coding agent reads `results.json` instead,
so the human-readable text is not part of the default path. Neither behaviour
compare-and-fails: the reader decides whether the document or the input moved.

## Rules

- `models.py` owns the typed fields and constants. `derive.py` owns the
  calculation and imports the models; the models never import the entry point.
- `derive.py` takes the checked-in input paths as arguments and writes
  `results.json` beside itself. The path is never restated in the script.
- The only write is `results.json` beside the `derive.py`. A derivation never
  writes into `src/`, `config/`, or `docs/`; those are read-only inputs. The
  application never reads `results.json`; it is a value another derivation
  reads.
- `report.py` is imported only for `--show`; the default path stays small and
  quiet.
- `results.json` carries `derived_at`. It is a cache: rerun the producer when
  its input changes, then the derivations that read it.
- Import the product module that owns the calculation. Never restate its
  formula: a second implementation is a second answer.
- A simulator import is allowed when the derivation needs the simulator.
- Keep a directory under ten entries; nest by feature when it grows.
- Throwaway probes stay out. A file here is the settled version of one question.
