# Reference, paper, and shared audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 6 mechanical findings and 8 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Reference, shared, and paper audit

Findings are ordered by severity. Paths are relative to the repository root.

### REF-1 · The reference checklists are unowned acceptance criteria

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:40
Claim: "`[ ]` under either implementation or policy/evaluation is a scene
obligation. Check it only when the neutral scene grammar/materializer supports
the scene and repeatable tests plus review records prove the required behavior."
Problem: The document opens "This is background: a research checklist, not a
requirement", then defines scene obligations proved by tests and review — which
is acceptance. The same shape appears in all four engineering checklists:
`## Required ...`, checklist items phrased as `must`, and a `## Definition Of
Done` in backyard, window, terrain, and rendering. The two frontage and two
street image sets also carry `## Required ... Consequences` sections. No obligation in these files
carries an `ENV-*` anchor or is cited by a product or feature requirement. The
reference ADR open question assumes the checklists "restate conditions that the
scene features also require"; for street furniture/topology, rendering profiles,
window operating styles, and setback topology that premise is false. The area
index also defines `reference/` as external typology, yet
`backyard-requirements.md` is owner-declared internal scope with no photographs.
Evidence: read all four checklists; `rg` for their filenames outside
`docs/simulation/scene/reference/` returns only fan-out test rows; `street-base/requirements.md`,
`glazing/requirements.md`, and `backyard/requirements.md` do not carry the
corresponding obligations; `docs/simulation/scene/reference/ADR.md:26-29`.
Fix: Options: (a) keep the observation catalog here, move each obligation into
`prd.md` or the owning feature's `requirements.md` with an `ENV-*` anchor, delete
the `Definition Of Done` sections, and rewrite the ADR question to name the
destination documents (recommended); (b) keep the checklists but remove
"obligation", "required", and "Definition Of Done" and state plainly that nothing
here is checked; (c) delete the four checklists and keep only the image sets and
their observations. Do not leave a background document that tells a reader a
review can pass or fail on it.
Confidence: high

### REF-2 · Zero/minimal setback is claimed but cannot be generated

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:530
Claim: "Setback topology: zero/minimal, shallow hardstanding, shallow garden,
driveway, and frontage divided between several uses."
Problem: Every sampled topology chooses `front_setback_m` from exactly
`6.8`, `7.2`, `7.6`, or `8.0 m`, including the profile named
`dublin-zero-setback-bay` and the `minimal-setback` reference profile. The
checked-in coverage axis likewise exposes only `6.8` to `8.0 m` in four `0.4 m`
bins. The glossary says "Zero and shallow setbacks produce the terraced street",
and Dublin reference 13 says there is "effectively no private chassis-sized front
garden"; a 6.8 m garden is neither. No product or feature requirement states a
setback range, so nothing arbitrates the contradiction.
Evidence: `src/robot_cleaner/scene/model/residential/topology.py:115`;
`config/procedural-environments/m8-final-coverage-v1.json:113-120`;
`src/robot_cleaner/simulation/environment/residential/generation/frontages.py:213`;
`docs/glossary.md:805-810`; `docs/prd.md` ENV-005 has no setback requirement.
Fix: Options: (a) add a setback axis to ENV-005 or
`simulation/scene/features/house-structure/requirements.md` and sample a
zero/minimal band (for example `0` to `1 m`) for the zero-setback profile
(recommended); (b) rename `dublin-zero-setback-bay` and the `minimal-setback`
reference tag, and delete "zero/minimal" from the reference and glossary; (c)
record the missing band as a scene todo. The current state names a scene the
generator cannot produce.
Confidence: high

### REF-3 · The window-family list contradicts the glazing scope

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/window-configuration-requirements.md:212
Claim: "The policy qualification suite is not capped at ten. It must collectively
cover at least the following families, with multiple dimensional and condition
variants:"
Problem: The list requires horizontal sliding, tilt-and-turn, top-hung awning,
bottom-hung hopper, pivot, louvre, and rooflight families.
`simulation/scene/features/glazing/requirements.md` puts
"Tilt-and-turn, bottom-hung hopper, pivot, louvre, rooflight, and folding
systems" explicitly out of scope, and `openings/requirements.md` covers
rectangular windows only. `ENV-011` names no window-family quota. The "must" has
no owner and the owning feature says the opposite.
Evidence: `docs/simulation/scene/features/glazing/requirements.md:68-69`;
`docs/simulation/scene/features/openings/requirements.md:59-65`;
`docs/prd.md` ENV-011 (job-condition quotas, no window families).
Fix: Options: (a) prune the reference list to the families the requirements
actually cover and record the rest as a P2 question in
`simulation/scene/features/glazing/ADR.md` (recommended); (b) add a P2
requirement and quota for the additional families; (c) move the coverage list
to an experiment plan. A background document cannot hold a "must" that the
owning requirement excludes.
Confidence: high

### REF-4 · Genesis is described as the official simulator backend

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/terrain-and-stability-requirements.md:17
Claim: "The official simulator backend
[terrain simulation and generation guide](https://genesis-world.readthedocs.io/…)
documents `gs.morphs.Terrain` as height-field geometry…"
Problem: The simulator backend is MuJoCo; Genesis is the frozen reference until
the migration lands (`docs/glossary.md:637-641`, `simulation ADR 03`). The
checklist requires `gs.morphs.Terrain`, `material`/`solver` pairs, and a pinned
`genesis-world==1.2.2`, none of which is the P0 backend. The rendering checklist
repeats the same claim ("geometry (`morph`), physical behavior (`material`), and
rendered appearance (`surface`)"), which is Genesis vocabulary, not MuJoCo. The
owning terrain requirement is backend-neutral and the MuJoCo mapping is a native
`hfield`.
Evidence: `docs/simulation/ADR.md:47`; `docs/simulation/backend-mujoco.md:40`;
`docs/simulation/scene/features/terrain/requirements.md:14-22`;
`docs/simulation/scene/reference/procedural-environments/realistic-rendering-pipeline-requirements.md:22-28`.
Fix: Options: (a) rewrite the Genesis API paragraphs as historical and make the
normative items point at `terrain/requirements.md` and `backend-mujoco.md`
(recommended, because the checklist currently reads as the backend contract);
(b) minimal change: replace "The official simulator backend" with "Genesis, the
frozen reference backend", add a note that MuJoCo's native `hfield` is P0, and
remove "must use these facilities"; (c) delete the API paragraphs and keep only
the backend-neutral checklist. At minimum no reference document may call Genesis
"the official simulator backend".
Confidence: high

### REF-5 · The published-vs-produced table names models that do not exist

Class: BUG
Where: docs/shared/README.md:24
Claim:
"| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code sets |"
Problem: `Metres`, `Seconds`, `Radians`, `Seed`, and `StepIndex` exist nowhere:
not in `src/`, not in the glossary, not in the data-model index. The glossary
defines a unit *suffix* (`_m`, `_s`, `_deg`, `_rad`), the `simulation_seed`
field, and the `step_index` field. `ActuatorCommand` is also not a model; the
published commands are `DriveVelocityCommand`, `MastPositionCommand`,
`MastVelocityCommand`, and `WaterSetCommand` (`SemanticCommand` is the base).
The identical table is duplicated in `docs-conventions.md:146-147`, where it
already differs ("the four fault-code enums" against "the fault-code sets"), so
the two copies are guaranteed to drift.
Evidence: `rg "Metres|Seconds|Radians" docs` returns only these two tables;
`docs/glossary.md:1624-1663`; `src/robot_cleaner/contracts/control/commands.py`;
`docs/general-architecture/data-models.md:54-56`.
Fix:
old →
"| `Metres`, `Seconds`, `Radians` and the unit suffixes | `ActuatorCommand`, `PolicyObservation`, `CommandResult` |
| `Seed`, `StepIndex` | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code sets |"
new →
"| the unit suffixes (`_m`, `_s`, `_deg`, `_rad`) | `DriveVelocityCommand`, `MastPositionCommand`, `MastVelocityCommand`, `WaterSetCommand`, `PolicyObservation`, `CommandResult` |
| the `simulation_seed` and `step_index` fields | `PhysicalMode`, `WorkflowState`, `CommandRejectionReason`, the fault-code enums |"
Apply the same correction at `docs-conventions.md:146-147`, or (preferred)
delete that copy and link to `shared/README.md`, because one fact has one home.
Confidence: high

### REF-6 · `shared/` has no code, and the code it describes has behaviour

Class: OPEN
Where: docs/shared/README.md:3
Claim: "The names every epic uses and no epic owns. Nothing here has behaviour,
and nothing here has an exit condition."
Problem: There is no `src/robot_cleaner/shared/` package. The primitives live in
`src/robot_cleaner/scene/model/geometry.py` and
`src/robot_cleaner/contracts/` under scene and runtime ownership. They are not
plain data: `Transform3D` carries `apply`, `apply_vector`, `apply_normal`,
`rotation_matrix`, and `compose`; `Polygon2D` validates area and
self-intersection; `ElevationBand` validates order and exposes `overlaps`. The
same concepts are defined more than once: `Point2D` in
`contracts/jobs/navigation.py` and again in `contracts/control/stability.py`
(which adds `Point3D`), and `ElevationBand` in both `scene/model/geometry.py`
and `scene/model/residential/regions.py`. The move map admits the duplication and
declines to fix it, and no todo or ADR records the debt.
Evidence: `find src/robot_cleaner -maxdepth 1` (no `shared`);
`src/robot_cleaner/scene/model/geometry.py:43-95,195-240`;
`src/robot_cleaner/contracts/jobs/navigation.py:9-40`;
`src/robot_cleaner/contracts/control/stability.py:39-50`;
`src/robot_cleaner/scene/model/residential/regions.py:58-70`;
`scripts/development/checks/folder_structure/move-map.json:74`.
Fix: Options: (a) add `shared/geometry/` to the move map and let the in-flight
restructure create the package, merging the duplicate `Point2D`, `Point3D`,
and `ElevationBand` in the same move (recommended; it fits the
existing 209/266-row plan); (b) declare the scene the owner of geometry
primitives and rewrite `shared/README.md`, the data-model index, and the
cross-epic table (contradicts the current admission test); (c) keep the documents
and add a `todo.md` row for the move. Whichever is chosen, amend the "no
behaviour" rule to allow pure shape validation and coordinate arithmetic, or move
those methods out; the current rule cannot be true of the code that exists.
Confidence: high

### REF-7 · The paper is presented as preserved but has been edited and contradicts current decisions

Class: OPEN
Where: docs/paper/README.md:3
Claim: "This directory preserves the supplied IEEE conference-paper source for
the WindowCleaner project. It owns the research framing and claims…"
Problem: The manuscript is not preserved. Commit `e937fbae` added a 24-line
policy-acceptance paragraph to `window-cleaner-paper.tex:176-199` plus a metric
bullet (the 90 % target now restated from `AUT-009`). The manuscript still says
"We construct the system using Genesis embodied simulator" (`:148`) and the
abstract says "We evaluate the system in simulation" (`:32`), while the
repository's P0 backend is MuJoCo and no model-backed evaluation exists. The README reconciles neither. It
also says the target is "mirrored by `AUT-009`/`AUT-010`", but `AUT-010` is the
zero-safety-failure requirement, not the 90 % target.
Evidence: `git show e937fbae -- docs/paper/window-cleaner-paper.tex`;
`docs/simulation/ADR.md:47`; `docs/development-context.md:22-27,41-59`.
Fix: Options: (a) add a "Provenance and canonical status" paragraph saying the
paper is a repository-edited snapshot, list the injected target paragraph, and
state that `simulation ADR 03` and the PRD override its Genesis/evaluation
statements (recommended); (b) revert the injected paragraph and declare the file
untouched; (c) make the paper canonical and update it after every decision
(rejected: a manuscript is not a specification). Correct `AUT-009`/`AUT-010` to
`AUT-009` in the same change.
Confidence: high

### REF-8 · The rendering checklist restates an out-of-date asset budget

Class: BUG
Where: docs/simulation/scene/reference/procedural-environments/realistic-rendering-pipeline-requirements.md:45
Claim: "The scene optimizes for a small coherent investor-review portfolio rather
than a large asset count: `15-30` mesh families, `16-24` residential material
families, and three scene-lighting families…"
Problem: The owning requirement says "13-30 mesh families". The reference is
background and must not own a number that the imported-assets requirement owns;
the two copies already disagree by two families.
Evidence:
`docs/simulation/scene/features/imported-assets/requirements.md:29-31`.
Fix:
old → "`15-30` mesh families"
new → "`13-30` mesh families"
Better: delete the duplicated counts here and link to
`simulation/scene/features/imported-assets/requirements.md`, so the budget has
one home.
Confidence: high

### REF-9 · The manuscript states the target with the wrong unit and a banned term

Class: BUG
Where: docs/paper/window-cleaner-paper.tex:179
Claim: "jobs, with at least 20 eligible jobs in each mandatory operating-domain
stratum.
The overall observed success rate and every mandatory stratum must meet the"
Problem: `AUT-009` requires "at least 20 eligible attempts in every mandatory
job condition quota". The manuscript substitutes *jobs* for *attempts* and
*stratum* for *job condition quota*; the glossary's Don't say table explicitly
maps "stratum / strata" to "job condition quota". The `.tex` file is not scanned
by `check_dont_say.py`, so the violation passes CI.
Evidence: `docs/prd.md:221`; `docs/glossary.md:1831`;
`scripts/development/checks/docs/check_dont_say.py` (Markdown only).
Fix:
old → "jobs, with at least 20 eligible jobs in each mandatory operating-domain stratum."
new → "jobs, with at least 20 eligible attempts in every mandatory job condition quota."
old → "The overall observed success rate and every mandatory stratum must meet the"
new → "The overall observed success rate and every mandatory job condition quota must meet the"
Confidence: high

### REF-10 · A decision is cited without a link or number

Class: BUG
Where: docs/simulation/scene/reference/procedural-environments/README.md:39
Claim: "The scene content decisions that these sets inform are in
scene ADR 01
and the imported-asset decision."
Problem: "the imported-asset decision" is neither linked nor numbered, although
two imported-assets decisions exist. `docs-conventions.md` requires a decision
to be cited as `<owner> ADR NN` and linked to `path/ADR.md#NN`; as written the
reader cannot tell whether it means ADR 01 or 02, and `rumdl` cannot check it.
Evidence: `docs/simulation/scene/features/imported-assets/ADR.md` has entries 01
and 02; `docs/docs-conventions.md:441,563-565`.
Fix:
old → "and the imported-asset decision."
new → "and imported-assets ADR 01 (`../../simulation/scene/features/imported-assets/ADR.md#01-imported-assets-are-curated-cc0-prepared-once-stored-in-r2`)."
Confidence: high

### REF-11 · The grade range is attributed to research that disclaims grades

Class: BUG
Where: docs/development-context.md:91
Claim: "`near level` to `30` degrees within `1.5 m` of elevation | A scene range
derived from the typology research, not a survey"
Problem: All four typology sets state that slopes and grades cannot be recovered
from their images. The `30`-degree/`1.5 m` range is a design cap owned by
`ENV-013`, not a finding of the reference set, and no derivation record exists.
As written, the row claims a provenance the reference explicitly refuses.
Evidence:
`docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:18-20`
("Dimensions, slopes, clearances … cannot be recovered reliably");
`tralee-residential-frontages/README.md:21-22`;
`dublin-residential-streets/README.md:22-23`;
`docs/prd.md` ENV-013.
Fix:
old → "A scene range derived from the typology research, not a survey"
new → "A design cap chosen to cover the declared `30`-degree capability; the typology sets state that grades cannot be recovered from their images"
Confidence: high

### REF-12 · The primitive table is incomplete against the geometry module

Class: BUG
Where: docs/shared/geometry/primitives/README.md:16
Claim: "| `OrientedBox` | a local box placed by a transform | `size_x_m`,
`size_y_m`, `size_z_m`, and `transform` as `Transform3D` |"
Problem: The table claims to list "The primitives" but omits `ExtrudedPolygon`,
which lives beside `OrientedBox` in the same module and is used by house and
vegetation geometry. It also omits the `geometry_type` discriminator both
`OrientedBox` and `ExtrudedPolygon` carry, so a reader cannot construct either
model from the table. `ElevationBand` is defined in the same module as well, but
it is duplicated in the region tree; that ownership question belongs with REF-6.
Evidence: `src/robot_cleaner/scene/model/geometry.py:212-240` (both models and
their `geometry_type` fields), `:195-210` (`ElevationBand`).
Fix:
old →
"| `OrientedBox` | a local box placed by a transform | `size_x_m`, `size_y_m`, `size_z_m`, and `transform` as `Transform3D` |
| `Transform3D` | an intrinsic XYZ local-to-parent rotation and translation | `translation` as `Vec3`, `roll_deg`, `pitch_deg`, `yaw_deg` |"
new →
"| `OrientedBox` | a local box placed by a transform | `geometry_type`, `size_x_m`, `size_y_m`, `size_z_m`, and `transform` as `Transform3D` |
| `ExtrudedPolygon` | a simple polygon extruded symmetrically along local Z | `geometry_type`, `vertices_xy_m`, `height_m`, and `transform` as `Transform3D` |
| `Transform3D` | an intrinsic XYZ local-to-parent rotation and translation | `translation` as `Vec3`, `roll_deg`, `pitch_deg`, `yaw_deg` |"
Confidence: high

### REF-13 · Reference checklists record delivery progress and reuse `[x]` for two meanings

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/dublin-residential-frontages/README.md:500
Claim: "- [x] Implement one-storey canted bays with three distinct window faces,
physical masonry/frame members, a flat cap and exact 45-degree return walls."
Problem: The document's legend says `[x]` "means the feature is visibly present
in the supplied screenshot"; the implementation checklist uses `[x]` for
"implemented", so the mark has two meanings in one file. A canonical document is
also not allowed to record how far along the work is. The window checklist does
the same with "Implemented opening baseline" at `:48-64`. Delivery state belongs
in `development-context.md`; open work belongs in the owning `todo.md`.
Evidence: `docs/docs-conventions.md:569-571`;
`docs/simulation/scene/reference/procedural-environments/window-configuration-requirements.md:48`;
`docs/development-context.md:24`.
Fix: Options: (a) clear the implementation `[x]` marks, keep the legend for
observations only, and move the delivery note to `development-context.md` or the
scene todo (recommended); (b) keep the marks and add a second legend that says
they are review state — but then the document still records progress, which the
conventions forbid; (c) delete the implementation checklists and leave
observations only.
Confidence: high

### REF-14 · The reference vocabulary uses "stabilizer" for the glossary's "outrigger"

Class: OPEN
Where: docs/simulation/scene/reference/procedural-environments/backyard-requirements.md:41
Claim: "mast, stabilizers, or cleaning pose will fit in the rear work region."
Problem: The glossary coins the part as *outrigger*, and the PRD uses
"outriggers" throughout; the reference sets use "stabilizer" 28 times and
"outrigger" zero times. The glossary's own Outrigger entry uses
`STABILIZER_LEFT`/`STABILIZER_RIGHT` as code names, which is likely where the
synonym came from. Two words for one part force the reader to guess which is
authoritative, and the reference is supposed to feed the glossary, not fork it.
The same pattern exists for "protected object" (reference) against "protected
scene object" (policy) with no glossary entry.
Evidence: `rg -i stabilizer docs/reference` (28 hits) and `rg -i outrigger
docs/reference` (0); `docs/glossary.md:1360-1367`;
`docs/prd.md:117-171`.
Fix: Options: (a) add `stabilizer → outrigger` to the Don't say table, sweep the
reference and hardware prose, and let the code identifiers move with the
restructuring (recommended; the glossary already chose the word); (b) accept
"stabilizer" as the domain word and rename the glossary entry and PRD; (c) leave
the reference as background and record the synonym, which does not fix the
canonical-document use. While doing (a), add *protected scene object* to the
glossary so the reference's "protected object" has one meaning.
Confidence: high
