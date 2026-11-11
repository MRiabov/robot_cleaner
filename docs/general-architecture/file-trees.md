# File trees

Every directory in the repository, the epic or cross-cutting area that owns
it, and the documents each one holds. With several hundred modules, this is the
only thing that answers "if I change this file, whose document must I update".

The rules that decide what an [epic](../glossary.md#epic) and a
[feature](../glossary.md#feature) are, when a directory becomes one, and what a
feature directory holds are in [the docs
conventions](../docs-conventions.md#epics-and-features). This document maps the
result.

This is the tree, and
[the structure check](verification/docs-and-code-quality-checks.md#what-each-check-proves)
fails a top-level entry that is not in it; a nested directory has to pass the
nesting test to be a feature.

## Owned

```text
docs/
  README.md                  the router: reading order and canonical references
  docs-conventions.md        how every document is structured and written
  development-principles.md  how a reviewed development task is defined
  development-plan.md        the build order, milestones, and their checks
  development-context.md     what is true now: proven, assumed, gaps
  glossary.md                the ubiquitous language
  prd.md                     the product requirements
  general-architecture/      rules that bind every epic
  infrastructure/            shared machinery: compute, assets, rendering
  hardware/                  the physical machine
  paper/                     the LaTeX paper and its figures
  todo/                      the ledger convention and its index
  simulation/                epic
  policy/                    epic
  runtime/                   epic
  evaluation/                epic
  shared/                    names every epic uses; no behaviour, no owner
    geometry/primitives/     the shapes every epic composes from
```

The code, test, script, and manual-verification trees carry the same epic and
feature suffix as the document tree;
[verticality](../docs-conventions.md#epics-and-features) is the rule that keeps
them aligned. The numeric-derivation tree holds the arithmetic behind a
document's numbers at the same suffix; [the conventions
rule](../docs-conventions.md#epics-and-features) says what a file there does.

### Epics

| Epic | What it owns | Its `infrastructure/` | Its features |
| --- | --- | --- | --- |
| `simulation/` | building and running a scene | MuJoCo backend, bindings, assets, rendering, OpenUSD export | `scene/` (nested epic), `hardware-definition/` |
| `policy/` | what to clean and where next | window-order plumbing, plan structures, policy proposal plumbing | `window-order`, `cleaning`, `navigation`, `mast-path-planning`; perception and policy proposal when their code exists |
| `runtime/` | whether and how an actuator command runs | telemetry logging | `control-loop`, `command-authorization`, `stability`, `mast-guardrail` |
| `evaluation/` | whether a job attempt counted and succeeded | job record store, corpus tooling | `policy-qualification`, `job-records` |
| `shared/` | geometry primitives, units, seeds, step index | none | none |

`evaluation/` is an epic, not a verb. Policy qualification and job records are
its features. The [counted job attempts](../glossary.md#counted-job-attempts)
have exactly one definition, in
`evaluation/features/policy-qualification/data-models.md`, and every other epic
links to it. `general-architecture/record-readers.md` holds only the conventions
that bind every epic; it never holds the number.

An epic's shared machinery lives in its own `infrastructure/`, created when it
has content. The backend adapter, the scene geometry, and the window-order
plumbing have nothing to do with each other, and none of them may be imported
by another epic. `shared/` is not an epic and has no `infrastructure/`.

The list of epics is closed. Adding, removing, or nesting an epic is an entry
in [the general architecture decisions](ADR.md).

`simulation/scene/` is the only nested epic: it owns the assembled scene, its
own `infrastructure/` (assembly, queries, validation, scene joins), and its
content features. `simulation/scene/features/` holds `terrain`, `street-base`,
`house-structure`, `openings`, `glazing`, `vegetation`, `front-garden`,
`backyard`, `interior-dressing`, and `imported-assets`. A family that fails the
nesting test is a section in `simulation/scene/architecture.md`, not a
directory. `simulation/scene/reference/` holds the Dublin and Tralee typology
research the content answers to; it is background, not a feature, and a
reference set never becomes an acceptance criterion.

`simulation/hardware-definition/` owns the URDF, the mechanism descriptions,
and the mechanism checks; the URDF is the simulation's description of the
hardware, not the hardware document.

`simulation/steps/` is not an epic. It holds the step documents for the scene
build: assembly and loading. Its code lives in
`simulation/scene/infrastructure/` and `simulation/infrastructure/`.

## Documents

Each epic's `README.md` states its exit condition under `## Closes when`. The
exit condition is a requirement, so it lives there; whether the epic has closed
is progress, so it lives in `development-context.md`. Closing an epic ends its
delivery, not its code: the directories stay, and later work in it is a change
to one of its features.

Each epic's documents:

| Epic | Documents |
| --- | --- |
| `simulation/` | `README.md`, `ADR.md`, `architecture.md`, `backend-mujoco.md`, `simulation-loop/`, `steps/`, `experiments/` |
| `policy/` | `README.md`, `ADR.md`, `architecture.md`, `data.md`, `perception.md`, `experiments/`, `research/` |
| `runtime/` | `README.md`, `ADR.md`, `architecture.md`, `safety-review.md`, `experiments/` |
| `evaluation/` | `README.md`, `ADR.md`, `architecture.md`, `experiments/` |
| `shared/` | `README.md`, `geometry/primitives/README.md` |

An epic's document set names only the documents that hold something no feature
holds. The capability detail of `policy/` lives in its features
(`window-order`, `cleaning`, `navigation`), and of `runtime/` in
`command-authorization`, `control-loop`, and `stability`; the epic document
describes how they fit together and links to them.

`prd.md` is the one product requirements document. It states the problem, the
roles, and the observable outcome in domain language. It does not name modules,
data models, or file paths.

## Shared

Five directories have no package and must not have one:

| Directory | What it holds |
| --- | --- |
| `general-architecture/` | rules that are true for every feature and name no single feature |
| `infrastructure/` | shared machinery: compute, assets, rendering |
| `hardware/` | the physical machine: chassis, water system, power, stability |
| `paper/` | the manuscript, its LaTeX source, and its figures |
| `todo/` | the ledger convention and the index of feature ledgers |

The list is short on purpose. Adding a directory needs a reason, not a heading.

`general-architecture/` holds `README.md`, `ADR.md`, `data-models.md`,
`file-trees.md`, `record-readers.md`, `stack.md`, `testing.md`, `todo.md`,
`verification/`, and `ci-cd.md`.
`infrastructure/` holds `README.md`, `ADR.md`, `compute.md`, `assets.md`, and
`rendering.md`. `hardware/` holds `README.md`, `ADR.md`, `architecture.md`,
`mechanism.md`, `brush-pose.md`, `sensors.md`, `stability.md`, `images/`, and
`research/`, which holds the design studies and the computation studies under
`research/computation/`. `todo/` holds `README.md` and `ADR.md`;
the feature actions live beside their features. `paper/` holds `README.md`, the
LaTeX source, and `figures/`, the directory its LaTeX source names.

## Generated

Run output sits in the tree but outside Git: an entry point writes to
`scripts/manual-verification/<epic>/.../<feature>/artifacts/<name>/`, the
output directory named for the script, and the `artifacts/` name keeps it out
of every commit. The output stays beside its script so the next run can reuse
it as an incremental cache and the owner can re-read the case it recorded. A
curated file that a document cites is copied into `docs/` with its source and
stops being run output.

A numeric-derivation `results.json` is not run output. It is a small, typed
value another derivation reads, so it is committed beside its `derive.py`.
