# General architecture decisions

Numbered decisions that span epics and so belong to no single epic. The entry
format is in [the docs conventions](../docs-conventions.md#decisions).

### 0001. Ruff is the only Python quality tool

**Decided:** Ruff formats and lints all Python, with rules `E4`, `E7`, `E9`,
`F`, `I`, and `ANN`; there is no separate type checker. `ANN401` is ignored only
in the simulator backend adapter, whose simulator API is dynamically typed.

**Why:** one fast tool in hooks and CI, while annotations and import order still
fail the same check.

**Rejected:** Ruff plus strict basedpyright, which keeps static compatibility
checking at the cost of a second tool and its Node runtime. The lost coverage
is accepted: a bad annotated call now reaches the tests. Selecting a type
checker later amends this entry.

2026-07-14

### 0002. Python packages are named by responsibility

**Decided:** packages are named for what they own: `contracts`, `scene`,
`evaluation`, `policy`, `runtime`, `simulation`, `orchestration`. Package roots
hold no implementation, imports name leaf modules, milestone codes never appear
in a module name, and static tests enforce the dependency direction.

**Why:** ownership and allowed imports become visible in the import path, and
policy and runtime cannot depend on simulated construction.

**Rejected:** broad flat packages; an `application` package for end-to-end
flows.

Superseded 2026-10-30 by the epic and feature layout in [the docs
conventions](../docs-conventions.md#epics-and-features): the layer packages
dissolve into the epics that produce their data models, and `shared/` holds
only what has no producer.

2026-07-20
