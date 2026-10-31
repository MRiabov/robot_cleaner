# Docs cutover plan

Execution order across the plans is in [the build order](../../docs/development-plan.md#the-build-order).

PRs 1-5. The code restructure that follows the docs is
[code-restructure.plan.md](code-restructure.plan.md).

Status (2026-10-30): PRs 1 and 2 are merged - the glossary, the empty epic
and feature tree, the conventions, the principles, and `docs/README.md` as the
router. PR 3 merged: `docs/decisions/` is gone, the 19 files are 20 entries
across 11 `ADR.md` files, each numbering its own entries from `01`, and the
MuJoCo decision's backlog is in `docs/todo/`. PR 4 is written on
`docs-cutover-pr4`: the canonical set is re-homed, the journals are deleted, and
`docs/` is 208 Markdown files with no banned term, no unresolved link, and no
document over 800 lines. PR 5 is next. At the start `docs/` was 113 files and 29,382 lines
- 49 development-task journals with 37 distinct status strings, 19 numbered
decision files, and canonical architecture documents that still describe
Genesis as the backend in 113/61/35 places. Naming is not stable: milestone
codes (`O1`-`O9`, `M8`, `M9`, `ENVF-1`, `LOAD-1`, `DQA-10`, `R3E`) act as
identifiers for capabilities, and the same concept appears as `environment`,
`scene`, `site`, and `layout` in different modules.

Context and decisions:
- The working reference tree is `~/Work/job/RunAudit/runaudit/docs/`; the
  `develop` worktree carries the current convention and its own cutover plan
  (`plans/clarify-docs-structure.md`) is the model for this one.
- [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend) - the simulator decision, whose
  implementation backlog moves out of the ADR and into a plan.

## Measured context

These numbers fixed the order and are not re-litigated:

| | lines | fate |
| --- | --- | --- |
| `simulation/genesis/` neutral files (58) | 13,246 | move |
| `simulation/genesis/` coupled files (21) | 11,772 | replaced by MuJoCo |
| of which the review harness | 7,969 | re-hosted; content survives |
| `tests/genesis/` | 9,883 | re-expressed, then deleted (developer-loop PR 1) |
| Genesis scripts (42) | 9,986 | deleted (developer-loop PR 2) |
| scene generation | 20,276 | moves unchanged into the scene epic |
| OpenUSD (one-way to Blender) | 6,107 | kept by [simulation ADR 04](../../docs/simulation/ADR.md#04-openusd-stays-as-the-scene-interchange-format); one fixture move and two field renames |

`genesis` appears 4,004 times in 341 files, but only **212 are API calls**:
1,366 are docs, 772 are tests, 253 are scripts, and the rest of `src` is naming.
The rename is a script, not a rewrite.

## Open questions

None. The last one, the R2 asset store, is decided in
[infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store): keep the
development asset store, and move CI caches to GitHub.

The epics are settled: `simulation`, with `simulation/scene` (the assembled
scene and its content), `simulation/infrastructure` (backend, renderer, OpenUSD),
and `simulation/hardware-definition` (the URDF and mechanism models) as its
nested epics; `policy`, which owns both the robot policy and the AI/ML architecture;
`runtime`, `evaluation`, and `kernel`.

Decided, not open: the type checker is Pyrefly at its `strict` preset, enforced
as the last step of the quality check by
[code restructure](code-restructure.plan.md) PR 13, after the glossary renames.
The choice is
[general-architecture ADR 03](../../docs/general-architecture/ADR.md#03-pyrefly-checks-type-compatibility),
which amends
[general-architecture ADR 01](../../docs/general-architecture/ADR.md#01-ruff-is-the-only-python-quality-tool)
and settles the Pyrefly intention this plan recorded as deferred. Still
deferred: the anchor-to-frame scene model (trigger: a high violation rate in the
scene-integrity gate; code restructure PR 7).

## PR 1 - Glossary and taxonomy (blocking)

Goal: one word per concept, written down, before anything is moved.

The reference is explicit that this phase blocks every content phase: the
glossary and the gates are what stop a restructured tree drifting back. Moving
files under unstable names only relocates the confusion.

In scope:
- `docs/glossary.md` with the reference's closed sections: `## Why`,
  `## The rule`, `## Domain`, `## Enums`, `## Internal`, `## Don't say`.
  Domain entries are the terms the product and code actually use; parent terms
  are `###`, their children `####`.
- A rename map for the milestone codes, which are currently load-bearing
  identifiers: each of `M1`-`M22`, `O1`-`O9`, `ENVF-1`, `LOAD-1`, `OBS-1`,
  `TRACE-1`, `TRUTH-1`, `DQA-*`, `R3E` either becomes a capability name in
  Domain/Internal or is deleted as a milestone label that should never have been
  a noun. The map and the acceptance regex must cover the same set.
- `environment` / `scene` / `site` / `layout` resolved to one term each, with
  `Don't say` entries for the losers. This decides package names in a later
  PR, so it must precede them.
- A `docs/reference/` home for the Dublin/Tralee typology research, which is
  the domain authority here the way the pinned corpora are in the reference.
  It gets the banner: background, not a PRD, not a source of requirements.

Out of scope:
- Renaming code. The glossary is normative for code, but the code sweep is
  [code restructure](code-restructure.plan.md) PRs 11-12, after the tree is
  stable.

Acceptance:
- Every term in `## Domain` appears in the current source or product docs, or
  is explicitly marked as a term being introduced.
- No milestone code is used as a noun in any `## Domain` entry.
- The rename map is complete: every code found by
  `rg -o '\b(O[1-9]|M[0-9]{1,2}|(?:ENVF|LOAD|OBS|TRACE|TRUTH|DQA)-[0-9]+|R3E)\b' docs`
  is either mapped or deleted.

## PR 2 - The skeleton and the conventions

Goal: the tree exists with the rules written down, additively.

In scope:
- `docs/README.md` as a router: reading order plus a canonical-references table.
- `docs/docs-conventions.md`: the layout, the stage file set, the nesting test,
  the ADR entry format, the closed headings, the line caps.
- `docs/development-principles.md`, carrying the rules this cutover is
  built on: docs are the spec and change before code; a script earns its place
  by reproduction, gate, or documented operation; verification is a predicate,
  not a picture; a decision lives in the narrowest owning document.
- **`docs/` defines the structure, and `src/` is restructured to match.** Not the
  reverse: the current package layout is not the authority, because parts of it
  are wrong - `policy/jobs/__init__.py` is a 46-byte docstring, `policy` is 834
  lines against `orchestration`'s 3,232, and the sequencing the architecture
  assigns to `policy` lives in `orchestration/jobs/`. Mirroring that would
  preserve it in prose forever.

  The organising principle is **verticality**: when working on feature A, the
  code, tests, and docs for A are all at `.../<area>/.../feature-a/...`, and
  nothing about A lives anywhere else. Feature boundaries are also area
  boundaries: `terrain` and `house-structure` are orthogonal to
  `job-sequencing` and to `rendering`, and they never share a directory.

  **Every epic of the app has its own `infrastructure/`.** That is why the tree
  is nested: the nesting is not taxonomy, it is recurring machinery. The backend
  adapter, the scene geometry kernel, and the policy's sequencing plumbing have
  nothing to do with each other, and none of them may be imported by another
  epic. An epic is a slice of the app with its own lifecycle; it contains its own
  machinery and either `features/` or further nested epics.

  ```text
  simulation/
    infrastructure/      MuJoCo backend, bindings, assets, rendering, OpenUSD export
    scene/               nested epic: the assembled scene
      infrastructure/    geometry kernel, assembly, queries, validation, anchors
      features/          terrain  street-base  house-structure  openings  glazing
                         vegetation  front-garden  backyard  interior-dressing
                         imported-assets
    hardware-definition/ the URDF, mechanism models, mechanism gates
  policy/
    infrastructure/      sequencing engine, plan structures, proposal plumbing
    features/            job-sequencing  cleaning  navigation
                         (perception and proposal features when their code exists)
  runtime/
    infrastructure/      controller plumbing, safety evaluation
    features/            control-loop  authority  stability
  evaluation/
    infrastructure/      run records, evidence store, corpus tooling
    features/            qualification  evidence
  kernel/                geometry primitives, units, seeds, step index - no behaviour, no owner
  ```

  Import rules, by *what* is imported rather than by *where* it sits:

  | Surface | Cross-epic? | Declaration needed |
  | --- | --- | --- |
  | `kernel/` | yes | none - it holds no behaviour |
  | another epic's public surface: `models.py`, `api.py`, `__init__.py` | **yes** | yes - the importing feature lists it in its `README.md`, and the global model index records the consumer |
  | another epic's `infrastructure/` | **never** | - |
  | another feature's modules other than its public surface | **never** | - |
  | its own epic's `infrastructure/` | yes | none |

  So models may cross epics, but only through a **published surface**, not through
  any module that happens to define a class. The distinction matters because
  cross-epic model imports are the invisible kind of coupling: with no type
  checker, a changed field fails at runtime in an epic nobody edited. Declaring it
  in the importer's `README.md` and indexing the consumer makes it visible, and
  keeps the count honest - if an epic ends up with twenty published models, it is
  publishing internals and the boundary is wrong.

  Infrastructure never crosses an epic boundary, which is the point of having one
  per epic. `simulation/scene` and `policy` are distinct epics, so nothing in
  `policy/` may depend on scene materialization - only on the assembled scene
  specification that `simulation/scene` publishes.

  This matches what the code already does: every cross-epic import in `runtime/`
  (12 modules) and `policy/` (9) targets models only, never behaviour.

  Each feature directory carries its own README, requirements, `data-models.md`,
  `ADR.md`, `testing.md`, and `file-trees.md`; `architecture.md` is added when
  the logic needs explaining. Its code is
  `src/robot_cleaner/<epic>/.../<feature>/`, its tests are
  `tests/<epic>/.../<feature>/`, and its docs are `docs/<epic>/.../<feature>/` -
  the same path suffix in all three, so the feature is unambiguous without a
  search.

  `evaluation/` is an epic, not a verb. Qualification and evidence are its
  features, they own the denominator, and `policy` depends on them rather than
  the reverse.

  `kernel/` has an admission test, because a shared kernel either stays tiny or
  becomes the new `contracts/`: **would this type belong in a generic library
  that knows nothing about cleaning robots?** Geometry primitives, units, seeds,
  and a step index pass. Anything that has an *emitter* - an epic that produces it
  and is therefore its owner - fails, and is published instead of shared.

  | In `kernel/` | Published by its producer |
  | --- | --- |
  | `Vec3`, `Bounds3D`, `Transform3D`, `OrientedBox`, `Point2D`, `Polygon2D` | `SceneObject`, `ResidentialSceneSpec` on the scene side |
  | `Metres`, `Seconds`, `Radians` and the unit conventions | `Command`, `Observation`, `CommandResult` from runtime and the backend |
  | `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, and the four fault sets (`RuntimeFaultCode`, `CleaningFaultCode`, `SimulationFaultCode`, `ElasticMastFaultCode`) from runtime |
  | dimensionless scalars: confidence, probability, budget | anything named after a pane, a frontage, or a plinth |

  A thing needed by three epics is not a reason to move it into `kernel/`; it is a
  reason for one epic to publish it and three to declare the dependency. That is
  what keeps the shared surface from growing with the feature count, and it is
  also the only version that stays checkable: a kernel module may be imported by
  anything, so every addition to it is a silent widening of every epic's
  dependency set.

  **Data models are owned by their producer and shaped by the consumer's
  requirements.** Not by a layer, not by a central registry. The producer is the
  code that has to keep the model true; the consumer states what it needs.

  Under verticality that resolves cleanly:

  - each feature documents the models it produces in its own `data-models.md`,
    with fields, units, enums, and the invariants it enforces;
  - a feature's `README.md` lists the models it consumes from other features,
    with a link to the producer - which is what makes a dependency visible
    instead of hidden in an import;
  - `general-architecture/data-models.md` holds only the conventions that bind
    every area - what may cross a feature boundary, units in field names, no
    bare dicts, no `Any` at edges - plus the index of every model and its owner.
    It owns no models itself.

  This dissolves both existing type-layer packages:
  - `scene/` splits three ways - `Vec3`, `Bounds3D`, `Transform3D`, `OrientedBox`
    and the units go to `kernel/`; `ResidentialSceneSpec`, `SceneObject`,
    `HeightFieldTerrain` and the assembled-scene models go to
    `simulation/scene/`; and each
    geometry descriptor goes to the content feature that emits it
    (`GablePrismGeometry` to `house-structure`, `PolygonPaneGeometry` to
    `openings`, and so on).
  - `contracts/` dissolves the same way: `CommandResult`, `ActuatorCommandResult`
    and the stability models to `runtime/`, the job and target models to
    `policy/`, the observation model to simulation's backend.

  Which also answers the descriptor question: `BoxGeometry` and its siblings stop
  being visible to ten areas. Inside scene assembly they are implementation; the
  only thing that crosses into materialization is the assembled scene
  specification.

  Naming caution: `implementation-plan.md` §4 used `models/` for the model
  *providers* (oracle, protocol, replay), not for data models. Two different
  things called models is how a document starts lying, so boundary types are
  `data-models.md` and `models/` stays for providers.

  **The test is not the design.** `ALLOWED_LAYERS` in
  `tests/general/tooling/test_dependency_boundaries.py` enforces seven layers
  that do not match the six packages in `implementation-plan.md` §4 -
  `domain/` became `contracts/`, `models/` and `telemetry/` dissolved, and
  `scene/`, `evaluation/`, `orchestration/` were invented during delivery. The
  test ratifies that drift because no document was updated to own the structure.
  The cutover states the intended structure once, then the test enforces the
  document. Never the reverse. Under verticality the test's job changes anyway:
  it stops policing a layer ladder and starts enforcing that a feature imports
  only `kernel/` and the features it declares in its `README.md`.

  The index is what makes it checkable: `docs-check` fails a model that appears in
  code and in no `models.md`, and fails an `io-contracts.md` that names a model
  no area owns. `contracts` survives only as the word in `io-contracts.md`,
  matching the reference stage documents.
  - The scene model is described inside `simulation/scene/`, because that is
    where it is produced and consumed, and because it is the next thing to be
    redesigned (anchors to frames).

- **`evaluation/` is an epic, and it owns the gate.** Its 5,657 lines answer one
  question - did this attempt count, and did it succeed - so they stay together.
  Policy evaluation and evidence production become
  `evaluation/features/evidence/`; environment and policy qualification become
  `evaluation/features/qualification/`; data adequacy is a qualification input,
  not a separate owner. The denominator - what counts as a completion-eligible
  attempt - has exactly one definition and lives in
  `evaluation/features/qualification/data-models.md`; every area links to it.
  `general-architecture/evidence.md` holds only the conventions that bind every
  area, never the number.

- `runtime/` names its three safeties rather than batching them as "safety":
  `authority.md` (may this be commanded - freshness, authorization, review
  approval), `stability.md` (is the machine physically able - mass, slope,
  support, wind), `review.md` (refusal reason codes and their evidence).

- The glossary is a first-class document, and its length tracks the domain's
  external terminology weight rather than editorial taste. Calibration from the
  four places this convention runs:

  | Repository | Lines | Why that length |
  | --- | --- | --- |
  | RunAudit | 2,384 | audit and compliance: ISACA and IIA standard vocabularies, pinned as corpora |
  | placis | 2,014 | contractor and marketing: many near-synonyms a customer would use one way and the code another |
  | CAD-QA | 762 | mostly technical, few borrowed standards |

  robot_cleaner's vocabulary is pulled in three directions: Irish/UK
  residential construction (`frontage` 72 uses, `pane` 36,
  `bay` 32, `reveal`, `sash`, `casement`, `transom`, `mullion`, `dormer`,
  `setback`, `plinth`, `coping`), robotics (`mast`, `pole`, `brush`, `tuft`,
  `compliance`, `skid-steer`), and ML (`grounding`, `reconstruction`,
  `proposal`). The draft landed at about 1,300 lines, most of it Internal: the
  Domain list is the typology corpus and the cleaning job, not the machinery.

  The rule is **anchored, not selective**: a term enters because an external
  source uses it and the code has to agree with that source, not because it
  feels important. The architectural half anchors to
  `docs/research/procedural-environments/` (the Dublin and Tralee typologies),
  the way the reference anchors to its pinned ISACA and IIA corpora; that
  research tree is a corpus, not decoration, and it should be marked as a source
  of terms rather than discarded as background reading.

  Format is the same in all three: `# Glossary`, the *ubiquitous language* line,
  the Eric Evans epigraph (both paragraphs), then `## Why`, `## The rule`,
  `## Domain`, `## Enums`, `## Internal`, `## Don't say`, plus placis's
  `## Proposed additions` for terms awaiting a decision. Parent terms are `###`,
  children `####`, and term headings are Title Case while definitions stay
  lowercase. Exactly one `glossary.md` in the repository - `demo.placis.com`
  carries two 1,624-line copies at `glossary.md` and `docs/glossary.md`, and that
  is the failure to avoid.

- **The `## Don't say` table is the enforced half of the glossary.** The
  definitions are for readers; the ban list is for the machine. It is checked in
  docs *and* in code - identifiers, docstrings, backticks, paths - because an
  unspecific word is just as harmful as a class name as it is in prose.

  Mechanics, identical in all three repositories:

  - `Don't say | Say` header, separator, data rows, parsed until the next `##`.
    The table is data, not schema: adding a row is a content change, and the
    table only grows. The union below is the seed, not the finished list.
  - **Every entry bans the bare term. Qualification is the escape.** No home
    markers, no path scoping. Do not reintroduce markers because placis has
    them: placis was the first repository to run this rule and its markers were
    abandoned afterwards. redo-product-launch and RunAudit, both later, carry
    none, except redo's `(in prompts)`, which scopes by file kind rather than by
    feature home. Nothing in this repository scopes by file kind today; when
    prompts exist the ban applies to them too, because a prompt that needs an
    unqualified word is a prompt that will be misunderstood.
    That said: `surface` alone is banned because it could be an
    API surface or a part surface, while `mounting surface`, `pane surface` and
    `route` are all permitted because they say which one. The qualified forms
    are `## Domain` terms with their own definitions, so the glossary already
    contains the escape - the ban list only says the bare word is not one of
    them.
  - That is also what makes it checkable: a ban matches a term used as the whole
    name - `surface`, `Surface`, `surface_id`, `def surface()` - and does not
    match a compound, so `mounting_surface` passes without a per-directory
    allowlist. In prose it matches the bare noun against the glossary's qualified
    terms as the allowlist, which grows the same way the ban list does.
  - Covering: a permitted phrase does not flag the shorter banned term inside it.
  - Group synonyms that share one Say on a single comma-separated row.
  - The checker's own `ref.md` directory is excluded so its examples may contain
    banned words.

  Union of the generic, non-domain entries from the three repositories - this is
  the seed table for this repository:

  | Don't say | Say |
  | --- | --- |
  | instantiate / instantiation / populate / population | create / copy / seed |
  | materialize(d) | name the concrete output |
  | normalize(d) | combine / turn into |
  | payload | name the object or the request body |
  | DTO / `JsonRecord` / `JsonPayload` / `map[string]any` / `dict[str, Any]` | the typed record |
  | endpoint | route |
  | slug | path label or prefix |
  | repo | repository |
  | surface / surfaced / surfacing | show, or name which surface |
  | state / state machine | workflow state, contact state, run state - say which |
  | artifact | the specific deliverable |
  | provenance | where it came from |
  | deterministic | name the guarantee |
  | fail closed | reject / refuse with a reason |
  | idempotent | safe to retry |
  | de-duplicated | duplicates removed |
  | immutable | kept / never overwritten |
  | gate | name the check |
  | provider | name the concrete source (Poly Haven, Cloudflare R2, MuJoCo) |
  | knob / knobs | option (product); field or variable (technical) |
  | kind | name the kind of what |
  | user / operator | name the role |
  | blueprint / skeleton | the actual thing |
  | overlay | name the source |
  | what-if, in dev, live preview | the named result or status |
  | a bare stage code (`O3`, `M9`, `ENVF-1`, `04b`, `Stage 5`) | the full stage name |

  Bare-term bans specific to this repository, on the same principle:

  | Don't say (bare) | Say |
  | --- | --- |
  | model | data model, or model provider - the ambiguity that produced the `models/` naming collision |
  | pipeline | name the pipeline: scene assembly, qualification |
  | stage | the named stage |
  | handler / service / manager / engine / util | name what it does |
  | config | configuration, and name the setting |

  Two consequences, both of which are the point:

  1. `AGENTS.md` currently says "fail closed" and "deterministic runtime safety"
     repeatedly. Under this table both are banned and must name the actual
     guarantee. The rule applies to the repository's own voice first.
  2. The bare-stage-code row is the one that matters most here. `O1`-`O9`,
     `M8`, `M9`, `ENVF-1`, `LOAD-1`, `DQA-10`, `R3E` are exactly the
     unqualified codes the reference bans, and they are load-bearing identifiers
     in 49 task documents and in the CLI command names. The ban forces each one
     to be named or deleted, which is what PR 1's taxonomy work already requires.

  The checker is a test under `tests/general/tooling/` scanning `docs/` and
  `AGENTS.md` in this PR, plus a `ref.md` of worked pass/fail examples outside
  the scan tree. `src/` and `scripts/` join the same test in code restructure
  PR 10: the identifier sweep is part of that move, and enabling the scan here
  would leave the gate red for the whole restructure and teach everyone to
  ignore it.

- The check is a bijection between the doc areas and the packages, but the
  authority runs one way: a disagreement is fixed by moving the code, or by
  amending the architecture document and then moving the code. It is never fixed
  by editing a document to describe whatever the package tree happens to be.

- Six directories are declared **doc-only**, exempt from the bijection because
  they have no package and should not have one: `general-architecture/` (rules
  that bind every area), `hardware/` (the physical machine), `infrastructure/`
  (compute, assets, rendering), `paper/` (the LaTeX paper and its figures - an
  artifact, kept where it is), `reference/` (Dublin/Tralee typology), `todo/`
  (the ledger). The exception list is explicit and short on purpose; adding to
  it needs a reason.

- `docs/software/` already half-follows this, one level too deep and with
  milestone-era prefixes: `simulation/`, `robot-policy/`, `robot-runtime/`,
  `ai-ml/`, `platform/`. The move is a flattening, not a rewrite:
  `docs/software/simulation/` -> `docs/simulation/`,
  `docs/software/robot-runtime/` -> `docs/runtime/`, and
  `docs/software/robot-policy/` plus `docs/software/ai-ml/` -> `docs/policy/`.
  The policy area owns both the robot policy and the AI/ML architecture.

- Within `simulation/`, the environment is **engine and content**, the two
  orthogonal shapes:
  - **Engine** - the staged artifact flow, described by a pipeline doc set:
    `simulation/environment/pipeline/` with `00-end-to-end.md`,
    `io-contracts.md`, and numbered stage docs. A stage stays a file until it
    earns a directory.
  - **Content** - independently reviewable families, described by feature
    directories:
    `simulation/scene/features/{street-base,house-structure,openings,glazing,vegetation,front-garden,backyard,interior-dressing,imported-assets}/`.
  A stage doc says how content flows; a feature doc says what one family is and
  how it is accepted. Six stage documents could never hold the content
  families, which is exactly why the earlier flat six-stage layout was too
  small.

- `contracts/` defines the boundary models; each pipeline's `io-contracts.md`
  says which of them cross its stage boundaries and wins over the stage docs.
  Models are described once, where they live.

- `hardware/` is documentation of a physical machine, and the URDF is not the
  robot - it is the simulation's *definition* of the hardware it instantiates.
  So the machine-readable side lives under the layer that consumes it:
  **`simulation/hardware-definition/`**.
  - It owns `p0_robot.urdf` - the single canonical hand-maintained description
    per [hardware-definition ADR 01](../../docs/simulation/hardware-definition/ADR.md#01-the-robot-is-described-in-urdf),
which [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
says MuJoCo loads unchanged - plus the
    two simulator-neutral mechanism models (`brush.py`, `elastic_mast.py`, 496
    lines) and the mechanism gates (wheels turn under drive, mast articulates,
    mast deflects within 12% of the 0.1127 m reference, brush complies).
  - The URDF currently sits at `simulation/genesis/assets/p0_robot.urdf`, inside
    the backend being deleted. Moving it is a prerequisite of the MuJoCo plan,
    not a detail discovered mid-port.
  - It is derived from `hardware/`. If the two disagree, the document wins and
    the definition changes; that derivation belongs in its `file-trees.md`.
  - `single_pane.urdf` stays clearly marked as a scenario fixture, not a second
    product description.

- A content family earns a feature directory on the robotics translation of the
  reference's nesting test - all of: its own scene-object family or semantic-id
  prefix, its own acceptance review (a `scripts/verification/` entry point),
  at least one numbered decision in its own `ADR.md`, and enough content to
  breach the line cap in one document. A family that fails any of these is a
  section in its parent area document, not a directory.
- A pipeline doc set for every area that has a staged artifact flow. Model:
  `~/Work/proj/Problemologist/CAD-QA/docs/dataset/implementation/pipeline/`,
  with its `implementation/` level dropped: that level exists there to separate
  a six-document requirements tree from the engineering plans, and this
  repository has one product PRD at the root, so an area has nothing to separate
  it from. Requirements live in the feature's own `requirements.md`, which is a
  file, not a directory. Per area, `<area>/pipeline/`:
  - `00-end-to-end.md` - narrative: why a pipeline, the stages table, the flow
    as a diagram, supporting docs, and an explicit **What is not here** section
    pointing at the owning documents.
  - `io-contracts.md` - **authoritative** typed stage interfaces: one row per
    stage with responsibility, input model, output model; a sub-steps table;
    and contract invariants. A stage document that disagrees with this file is
    wrong.
  - `NN-<stage>.md` - `Purpose`, a pointer to `io-contracts.md` rather than a
    copy of it, a sub-steps table, a **sub-step contracts** table
    (`Sub-step | Input model | Output model | Persisted artifact`), a
    **Parallelism** section, and the stage's domain semantics.
  - `NNx-<substep>.md` - the sub-step owns its fields and algorithms.
  - `testing/` - one mirror per stage. Each mirror names the
    `scripts/verification/<epic>/.../<stage>/` entry points that prove that
    stage and is their index: a script with no stage document, or a stage document naming a
    script that does not exist, both fail `docs-check`.
- A stage stays a file until it earns a directory, on the reference's test: its
  own sub-steps, its own persisted artifacts, and enough content that one
  document would pass the line cap. CAD-QA has exactly one such directory
  (`extraction/`) across five stages.
- Measurements live in `<area>/experiments/<YYYY-MM-DD>-<slug>.md`, one file per
  measurement, dated because the numbers are hardware- and package-version
  specific. There is no global experiments tree: an experiment is owned by the
  area whose question it answers. `policy/` is expected to hold the most of
  them, by a wide margin - model, data, and policy measurements are the bulk of
  the evidence this project will ever produce.
- The language is Python for every sub-step. The reference's stage docs carry a
  "Language and parallelism" section because CAD-QA splits sub-steps between Go
  and Python; this repository does not, so the section records parallelism only
  (process count, CPU/GPU, per-sub-step fan-out). A non-Python sub-step needs a
  decision record, not a section in a stage doc.
- `io-contracts.md` is the file that answers "you cannot put all the code into
  six docs": the top level stays one page per stage, and depth moves into
  sub-step documents that own their own models. The count grows with the code
  instead of compressing it.
- The cross-cutting directories `general-architecture/`, `infrastructure/`,
  `reference/`, `todo/`, each with `README.md` and `ADR.md`, initialised
  empty the way the reference does it - an `ADR.md` may carry no numbered
  decision yet. `policy/` is an epic, not a cross-cutting directory: it holds
  the AI/ML architecture alongside the job and cleaning policy.

The file set is deliberately **not** the reference's web file set. There is no
HTTP and no database here, so `api.md` becomes `contract.md` (the Pydantic
boundary object), `persistence.md` becomes `storage.md` (scene specs, corpora,
evidence artifacts), and `design-decision-record.md` becomes `behaviour.md`
(operator-visible and motion behaviour). `file-trees.md` is mandatory in every
stage: with 266 modules and 74k lines it is the only thing that answers "if I
change this file, whose document must I update".

Out of scope:
- Moving any canonical content. This PR adds structure and removes nothing.

Acceptance:
- The tree matches an explicit inventory recorded in the PR. The automated
  check arrives in PR 5; PR 2 does not add a script for it, because a gate is a
  test, not an entry point.
- The only existing file rewritten is `docs/README.md` (25 lines today), which
  becomes the router. Every other change is additive.

## PR 3 - Relocate the decisions

Goal: `docs/decisions/` is gone and every decision has exactly one home.

In scope:
- Each of the 19 numbered `docs/decisions/NNNN-*.md` files becomes an entry in
  the `ADR.md` of the area that owns it. Decisions that cross areas go to
  `general-architecture/ADR.md`. `README.md` and `template.md` die with the
  directory. The former 0019 already has the target five-to-fifteen-line shape;
  the former 0016 becomes the rejected option in `simulation/ADR.md`, because
  the renderer is area infrastructure and has no feature directory of its own.
- Numbers are per `ADR.md`: each file counts its own entries from `01`. A
  decision is cited from outside its file by naming its owner and linking the
  entry, `simulation ADR 03`.
  The two former files numbered `0010` now sit in different files and are both
  `01`.
- Entries are rewritten to the five-to-fifteen-line shape: `**Decided:**` and
  one paragraph, `**Why:**`, `**Rejected:**`, date.
- Superseded decisions keep their old text and gain the supersession date in
  place, the way the reference amends rather than appends. Nothing is deleted
  for being superseded.
- The former 0016 (Blender authoritative static renderer) was **Proposed and
  never accepted**. Record it as rejected in `simulation/ADR.md`, keeping its context
  and the measured PR #224 findings: the authority claim and the parity corpus
  are dropped, while the renderer-neutral lifecycle and OpenUSD are kept.
- The implementation backlog inside the MuJoCo decision becomes owner actions in
  `docs/todo/`; it is not a pre-written plan. The MuJoCo plan is written when
  that initiative starts, as `plans/<batch>/mujoco-migration.plan.md`, per the
  plan-format rule. The ADR keeps the decision and its consequences.
- The benchmark table stays in the experiment document that PR 4 moves to
  `simulation/experiments/`. `io-contracts.md` links to it instead of copying
  numbers that go stale.
- Delete `docs/decisions/`.

Acceptance:
- No `ADR.md` carries per-decision status lines.
- Every former decision resolves to exactly one entry in its owner's `ADR.md`,
  cited as `<owner> ADR NN` and recorded in the PR description as a mapping
  table.
- No `ADR.md` exceeds 200 lines.

## PR 4 - Move the canonical content and delete the journals

Goal: the specification lives in `docs/`, and the journals are gone.

In scope:
- Fill `pipeline/`, `infrastructure/`, `general-architecture/`, and the epics
  from the existing `docs/software/`, `docs/hardware/`, `docs/product/`, and
  `docs/evaluation/` content, one fact one home, in glossary words.
- Review three glossary calls before rewriting prose: `pole` -> `mast` (26 doc
  uses; confirm the hardware team means one object), `site` kept as its own
  meaning rather than folded into `scene`, and `POP-1`, which needs a Say that
  does not use the banned `population` - use `preregistered sample set`.
- Rewrite prose to the `## Don't say` table. PR 5 makes the table a gate over
  `docs/`, so `gate`, `artifact`, `provenance`, `deterministic`, `fail closed`
  and the bare terms in the seed table leave every surviving document. This is
  the same edit as "one word per concept", not a second pass: landing PR 5 with
  the old vocabulary leaves the gate red from its first run.
- `docs/development/tasks/` (49 files, 12,479 lines) is not one genre. Sorting
  it by kind before deleting anything: roughly 44% is content that re-homes and
  56% is journal and history.

  | Class | Files | Lines | Fate |
  | --- | --- | --- | --- |
  | Environment content - openings, glazing, vegetation, front garden, backyard, interior, assets, street base, canted bays | 13 | ~2,530 | seed the environment **feature** directories |
  | Pipeline capabilities - robot mobility, elastic mast, single-pane cleaning, navigation, job workflow, brush sensing, mass layout | 7 | ~2,100 | seed the **stage** documents |
  | Integration seams - LOAD, OBS, TRACE, TRUTH, ENVF, static collision links, episode storage, viewer | 15 | ~2,020 | seed **`io-contracts.md` and the stage `testing/` mirrors** |
  | Trackers, infrastructure, one-off runs - three trackers, package refactor, Blender transfer, four CI docs, corpus capture, final qualification | 14 | ~5,540 | **delete**; live items become `plans/` or `docs/todo/` |

  A task document is a work order: `Status`, `Owner`, `Branch`, `In scope`,
  `Out of scope`, `Acceptance`. The work-order fields are all dropped. What
  survives is the part that describes the thing - the content, its
  requirements, and what acceptance required.
- Resolve the 17 files beside it (2,624 lines) one by one. Nothing here is
  deleted wholesale, because two of them are the evidence for accepted
  decisions:

  | File | Lines | Fate |
  | --- | --- | --- |
  | `mujoco-cpu-benchmark.md` | 300 | keep - it is the evidence
  [simulation ADR 03](../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
  rests on, it calls itself an experiment, and `scripts/benchmarks/mujoco/` reproduces it. Move to `simulation/experiments/2026-10-29-mujoco-cpu-benchmark.md`.
  | `r2-asset-store.md` | 191 | keep - rewrite as `infrastructure/assets.md`; [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store)
  keeps the store and deletes only its CI transport. |
  | `developer-compute-runbook.md` | 184 | mostly delete. The R2 overlay and transfer rules fold into `infrastructure/assets.md`; the pool, dispatch, and Studio sections die with the CI apparatus. |
  | `genesis-scene-content-cull.md` | 253 | delete - a Genesis build optimisation for a backend being removed. |
  | `lightning-studio.md` | 68 | delete - superseded provider. |
  | `task-template.md` | 130 | delete - the genre it templates no longer exists; `plans/*.plan.md` has its own format. |
  | `milestone-4-stability-policy.md` | 66 | delete as a document. Its invariants are owned by the runtime architecture and
  [stability ADR 01](../../docs/runtime/features/stability/ADR.md#01-stability-is-a-signed-moment-about-every-support-edge); its acceptance scenarios move to the runtime stage's `testing/` mirror if they are not already there. Check before deleting. |
  | 10 x `m8-*.md` | 1,142 | delete the evidence, extract the criteria. Several record "accepted O1/O2/P1-P4"; that status is void, because Genesis-produced acceptance is historical and every gate is re-proven on MuJoCo. What survives is what defined acceptance: the review criteria, camera portfolios, and defect classes, into `scripts/verification/01-environment-source/` and its stage testing document. |

  Net: 491 lines certainly survive and 2,133 are deleted.

- `docs/development/tasks/python-package-hierarchy-refactor.md` is held back.
  Part-restructure PR 6 needs its module inventory and deletes it there; deleting
  it here removes the only copy before the move map is written.

- Two directories are decided here rather than left unassigned:
  `docs/evaluations/` is the m8 review evidence (53 images, 36 lines of prose)
  and dies with the `m8-*` documents once its acceptance criteria are extracted;
  its images are evidence artifacts, not documentation.
  `docs/paper/` stays where it is: it is a paper - LaTeX source, IEEE class, and
  figures - not background reading for another area. It is doc-only and exempt
  from the package bijection.

- **R2 is decided in [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store).**
  Keep the development asset store; delete only its CI transport. The CI half -
  `compute/object_store.py`, the digest-addressed source overlay, and the
  presigned overlay/artifact URLs - goes with the compute platform in the
  developer-loop plan. GitHub Actions cache and artifacts replace it.
  The store keeps the three lock manifests, `scripts/assets/asset_store.py`
  (208), and the 605 lines under `simulation/assets/`, which move to
  `simulation/infrastructure/assets/`. The four preparation scripts and both
  `render_distributed_*` are re-judged by the script rule: they stay only if
  `infrastructure/assets.md` documents them as the way a family is prepared.
  Runtime, ordinary tests, and CI never fetch from R2 implicitly, which
  [infrastructure ADR 03](../../docs/infrastructure/ADR.md#03-the-r2-asset-store-stays-as-the-development-asset-store)
  keeps as a boundary.
- `docs/todo/` becomes a one-table ledger, `Item | Owner action | Blocks`,
  entries of twenty to a hundred lines, deleted when done.
- Re-home `docs/software/` (9 files, 6,687 lines). This is the canonical
  architecture set that `AGENTS.md` points at, and it is the raw material for
  the new tree, not a casualty of it. Every file below is transformed, not
  copied - each one exceeds or strains the line cap, which is why the CAD-QA
  stage shape exists.

  | Current | Lines | Becomes |
  | --- | --- | --- |
  | `implementation-plan.md` | 1,914 | **survives at roughly a seventh of its length**, as two documents - see below. |
  | `simulation/architecture.md` | 1,534 | the simulation area: `architecture.md`, `io-contracts.md`, `backend-mujoco.md`, `timing.md`. Split by subject, not by section number. |
  | `robot-policy/architecture.md` | 1,089 | the policy area: `architecture.md`, `jobs.md`, `cleaning.md`, `navigation.md` |
  | `ai-ml/architecture.md` | 846 | the policy area, merged with `robot-policy/`: `architecture.md`, `data.md`, `perception.md`; its measurements go to `policy/experiments/` |
  | `robot-runtime/architecture.md` | 836 | the runtime area: `architecture.md`, `control-loop.md`, `safety.md` |
  | `stack.md` | 188 | `general-architecture/stack.md` |
  | `quality-standards.md` | 163 | `general-architecture/testing.md` and `verification.md` |
  | `developer-compute.md` | 106 | `infrastructure/compute.md`, rewritten to describe what the developer-loop plan actually built |
  | `platform/architecture.md` | 11 | fold into `infrastructure/` or delete |

  `stack.md` and `quality-standards.md` carry
  [general-architecture ADR 03](../../docs/general-architecture/ADR.md#03-pyrefly-checks-type-compatibility)
  through the move: `general-architecture/stack.md` names Pyrefly at `strict` as
  the type checker, pinned, and `general-architecture/testing.md` names it as the
  last step of the quality check. Both files are corrected in `docs/software/`
  before the move, so a re-home that copies the old wording cannot bring back
  the intention-only text the entry replaced.

- Split `implementation-plan.md` deliberately, because it is not a status
  board and the milestone dependency order is the most valuable content in
  `docs/`:
  - **`development-plan.md`** (~200 lines, modelled on the reference's 116-line
    plan): the goal, how work proceeds, and the 22 milestones as a dependency
    route with each gate named and labelled P0/P1/P2. Then, and only then,
    cross-cutting rules, open questions, resolved questions. The order survives;
    the per-milestone narrative does not.
  - **`development-context.md`** (~150 lines): what is actually true now -
    proven, assumed or unverified, and gaps/risks - which today lives in
    `AGENTS.md` under "Current Delivery Position" and in 49 task trackers. This
    is the document that is rewritten every batch, and the only one allowed to
    go stale.
  - Milestone **acceptance criteria** move to each stage's `testing/` mirror,
    because that is where they are executed. `development-plan.md` names the
    gate and links to it; it never restates it.
  - `6. Feature Tactics` (10 subsections) distributes to the owning areas;
    `7. Cross-Cutting Definition Of Done` goes to `development-principles.md`;
    `8`-`10` fold into the plan and `todo/`.
  - The milestone-to-stage mapping is stated explicitly in
    `development-plan.md`: milestones are build order, stages are system
    structure, and both are needed. A milestone that completes no stage is a
    milestone to delete.
- `hardware/` is an area of its own. It maps nowhere else: chassis, the
  water-fed pole, water system, sensing and computing hardware, power, the
  stability model, self-righting, and the prototype build sequence are not a
  section of `simulation/` and not infrastructure. Keep `docs/hardware/architecture.md`
  (983 lines - split at the 800 warning) as the area's main document, and move
  `docs/research/hardware/base-internal-mass-layout/` under the hardware area
  rather than the global reference tree, because its question is a hardware
  question.
- Images live beside the document that uses them, in an `images/` directory
  inside that document's directory. There is no global image tree. Today's
  `docs/images/` holds 5 files: two commercial-facade and residential concepts
  used by `product/prd.md`, two CAD drafts used by `hardware/architecture.md`,
  and one orphan with no referrer - the first four move to their owners, the
  orphan is deleted, and `docs/images/` goes. Of the 99 images in `docs/`, the
  other 94 are already co-located and stay.
- Delete `docs/software/`, `docs/product/`, `docs/research/` once their content
  is re-homed, on the same rule as above: enumerate the files, map each to one
  destination, then delete. No directory disappears without its contents
  accounted for.
- Write `docs/general-architecture/ci-cd.md` from what the developer-loop plan
  actually built, not from what was once intended. It records that there is no
  custom plan job: this repository is one package, the tiers are fixed jobs, and
  path filtering is GitHub's, not a script's.

Out of scope:
- Re-proving engineering claims. This PR moves prose. A claim that is now false
  is deleted, not softened.

Acceptance:
- No file over 1,200 lines; over 800 warns.
- No document references a milestone number, a task document, or a JSON
  evidence blob as its acceptance.
- Every internal link resolves.

## PR 5 - The gates, and AGENTS.md

Goal: the tree cannot silently drift again.

In scope:
- The missing structure assertions, added to `tests/general/tooling/` where
  `test_glossary.py`, `test_todo_ledgers.py`, `test_dependency_boundaries.py`,
  and `test_package_layout.py` already are: the documented area set, each
  area's `README.md` and `ADR.md`, the closed `##` set, router reachability, and
  the Markdown line limit in `test_docs_structure.py`. One module, not a
  `docs-check` command: the pre-commit hook already runs `tests/general`, so a
  test needs no second wiring, and a script would. Relative links and heading
  anchors need no module of their own, because `rumdl` already checks them. The
  folder fan-out limit is gated by `test_directory_fanout.py`; this PR does not
  repeat it. The step-to-script bijection waits until the verification tree
  exists; it has no subject today.
- Three banned-pattern tests in the same directory and the same shape:
  `import mujoco` outside the adapter package (the Genesis test retargeted);
  wall-clock reads (`datetime.now`, `time.time`, `monotonic`, `perf_counter`)
  outside telemetry, which are zero today in `policy/`, `runtime/`, and `scene/`
  and must stay zero; and milestone codes used as identifiers, completing the
  partial `MILESTONE_NAME` rule already in `test_package_layout.py`.
- Markdown lint and format, with `plans/` excluded. It already runs as
  `rumdl check .`; it stays as it is and is not folded into the tests, because
  it checks style and wrapping, not structure. Its `MD051` and `MD057` link
  rules are enabled, so every relative link and heading anchor resolves without
  a second checker.
- `AGENTS.md` reduced to the entry rules, the doc router, the verification
  command, and the worktree rule. There is no line target — the requirement is
  that it carries nothing a canonical document owns, because a length is a proxy
  for that and the proxy is wrong whenever the entry rules genuinely need more
  room. "Current Delivery Position" moves to `development-context.md`; the
  canonical-document list becomes the doc router, not a second copy of it; the
  CI and Genesis performance rules move to the document that owns them or die
  with the backend.
- The structure module runs with the general test tier, which is what the
  pre-commit hook already invokes. It is not an entry point and there is no
  wrapper command: the CLI is itself a feature, and the gate is a test.
  `robot-cleaner check` does not exist today and is not created. Older lines in
  this plan say `docs-check`; that is shorthand for this module.
  Because developer-loop PR 1 points the pre-commit `pytest` hook at the general
  tier, the same test runs at pre-commit and in CI; there is no second hook and
  no duplicated rule.

Acceptance:
- A missing `README.md`, an over-long file, and a glossary term that is not in
  `## Domain` each fail their gate at pre-commit and in CI.
- A broken link or a missing heading anchor fails `rumdl check` in the
  pre-commit hook and in the CI `quality` job.
- `AGENTS.md` restates no canonical document: the delivery position, the
  document list, and the CI and performance rules are links, not copies.

## Order and handoff

PR 1 → PR 2 → PR 3 → PR 4 → PR 5. PR 1 blocks everything: moving files under
unstable names only relocates the confusion, and PR 2's directory names are
decided by PR 1's glossary.

PR 2 is additive and safe on its own. PR 4 is the destructive one and must not
start until PR 3 has given every decision a home, because PR 4 deletes the
directory those decisions came from.

Do not translate the journals. A task document that matters is a plan in
`plans/` or an owner action in `docs/todo/`. Everything else is deleted, and git
keeps it.
