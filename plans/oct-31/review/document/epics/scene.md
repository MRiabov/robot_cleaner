# Scene audit

Status (2026-10-31): open. Read-only audit of `docs/simulation/scene/` — the
epic documents, the ten content features, and their data models — at commit
`b3bb8d85`. Thirteen mechanical findings and fourteen that need a decision,
across the core and the content features.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).


Read-only audit of `docs/simulation/scene/` (README, architecture, ADR, todo,
features README) and the terrain, street-base, house-structure, openings and
glazing features, cross-checked against
`src/robot_cleaner/simulation/environment/residential/`,
`src/robot_cleaner/scene/`, `src/robot_cleaner/evaluation/data/`,
`inspection of config/procedural-environments/`, `tests/`, and
`scripts/`. Nothing in the repository was modified.

### SCN-1 · The scene has four artifacts in one document and three in every authority
Class: BUG
Where: docs/simulation/scene/README.md:12
Claim: “The assembled scene is one [scene manifest] plus four [scene artifacts]”
Problem: The manifest is one of the artifacts, and the count is three. The
glossary defines scene artifacts as “the manifest, OpenUSD stage, and OpenUSD
stage sidecar”; `docs/simulation/ADR.md` entry 10 decides “a scene is a manifest,
an OpenUSD stage, and an OpenUSD stage sidecar. There is no asset closure”; the
same scene architecture says “The three scene
artifacts are the manifest, the OpenUSD stage, and the OpenUSD stage sidecar”.
The README sentence counts four, and architecture.md:97 repeats the mistake in a
heading (“the manifest and the three scene artifacts” = four things). A reader
cannot tell whether the asset closure (still present as
`EnvironmentArtifactBundle.asset_closure`) is in or out.
Evidence: `docs/glossary.md:602-612`; `docs/simulation/ADR.md:191-214`;
`docs/simulation/scene/architecture.md:97-103`;
`src/robot_cleaner/simulation/environment/factory.py:54-71` (bundle still names
`asset_closure`);
`docs/simulation/scene/features/imported-assets/todo.md:8` (deletion is open
work). A fourth count exists one level out: `docs/simulation/steps/01-assembly.md:116`
says “The five stored scene artifacts above” over a table of four files.
Fix:
- README, exact:
  old:
  ```
  The assembled scene is one scene manifest (`../../glossary.md#scene-manifest`)
  plus four scene artifacts (`../../glossary.md#scene-artifacts`), and the content
  they describe:
  ```
  new:
  ```
  The assembled scene is three scene artifacts (`../../glossary.md#scene-artifacts`)
  — one scene manifest (`../../glossary.md#scene-manifest`), one OpenUSD stage, and
  its sidecar — and the content they describe:
  ```
- architecture.md:97 `### The manifest and the three scene artifacts` → `### The manifest and its two derived scene artifacts`.
Confidence: high

### SCN-2 · The privacy-glazing requirement falls out of the requirements table
Class: BUG
Where: docs/simulation/scene/features/glazing/requirements.md:28
Claim: “| Privacy glazing on a bathroom or door pane changes appearance only: the pane / stays `GLASS`, … / specification. | `ENV-006` |”
Problem: The row is wrapped over three lines, preceded by a blank line, so it is
no longer part of the requirements table. With a GFM renderer it becomes a
paragraph beginning with `|`; the requirement is invisible as a table row, and
`rumdl check` (which passes) does not catch it. This is the only requirement row
that carries `ENV-006` in this file, so an acceptance check that greps the table
misses privacy glazing entirely.
Evidence: `sed -n 22,32p … | cat -A` (blank line at 27, row spanning 28-30);
`uv run --locked rumdl check docs/simulation/scene` → “No issues found”.
Fix: delete the blank line and join the row:
old:
```
| An unsupported or unsafe combination is refused with a stable reason; it is never simplified to a rectangle. | `ENV-008` |

| Privacy glazing on a bathroom or door pane changes appearance only: the pane
stays `GLASS`, keeps its cleanability, and keeps its place in the job
specification. | `ENV-006` |
```
new:
```
| An unsupported or unsafe combination is refused with a stable reason; it is never simplified to a rectangle. | `ENV-008` |
| Privacy glazing on a bathroom or door pane changes appearance only: the pane stays `GLASS`, keeps its cleanability, and keeps its place in the job specification. | `ENV-006` |
```
Confidence: high

### SCN-3 · ENV-013's default frontage is specified as one mechanism and built as another, and no ledger records it
Class: OPEN
Where: docs/simulation/scene/features/terrain/requirements.md:16 (also docs/prd.md:285, docs/simulation/scene/reference/procedural-environments/terrain-and-stability-requirements.md:100-106)
Claim: “the offset sampled from a zero-centred truncated normal of `sigma = 0.5 m` bounded to `[-1.5 m, +1.5 m]`, and the two datums blended by the quintic smoothstep `s(t) = 6t^5 - 15t^4 + 10t^3`”
Problem: The built generator has no `signed_house_offset` sample at all. It
samples a **grade in degrees** from `gauss(0.0, 10.0)` clamped to ±30° and
quantised to `0.1°`, derives the rise as `tan(grade) × run`, then caps the
absolute rise at `1.5 m`; the only datum blend is a **cubic** smoothstep
`t²(3−2t)` over a `1.5 m` band. They are not the same function, and ENV-013 is
P0. No acceptance in terrain/testing.md
tests the distribution (the E2E asks for one scene at 3°, the rest check the
cap and support). Nothing in `docs/simulation/scene/todo.md` or
`docs/simulation/scene/features/terrain/todo.md` records the divergence, so an
owner reading the requirement believes a mechanism exists that does not.
Evidence: `…/generation/site/terrain.py:88-104` (`sample_frontage_grade_deg`,
`gauss(0.0, 10.0)`), `:186-210` (`tan(grade) × run`, `copysign(min(...), 1.5)`);
`src/robot_cleaner/simulation/genesis/environment/terrain/residential.py:362-366`
(`transition²·(3−2·transition)`); `rg 'quintic|signed_house_offset|sigma' src/`
returns nothing.
Fix (options):
- **A (recommended):** amend ENV-013 and terrain requirement 16 to the built
  mechanism — a seeded grade from `gauss(0, 10°)` bounded to ±30°, rise
  `tan(grade)·run` capped at `1.5 m`, cubic smoothstep across the `1.5 m`
  blending band — and add a `scene ADR` entry, because the 1,000 preregistered
  manifests and the frozen corpus encode today's sampler.
- **B:** change `sample_frontage_grade_deg` to sample a metre offset
  (`sigma 0.5`, bounds ±1.5) and swap the blend for the quintic, then regenerate
  the corpus and re-baseline the digests.
Either way, add the terrain acceptance that proves the chosen distribution
(mean/variance and support over N seeds), so ENV-013's clause has a test.
Confidence: high (facts), medium (which option the owner wants)

### SCN-4 · `AggregateCompilationReason` is documented with a refusal code that does not exist
Class: BUG
Where: docs/simulation/scene/features/house-structure/data-models.md:62
Claim: “`AggregateCompilationReason` — the stable refusals: a duplicate id, a missing root, a missing parent, a cycle, several owners, an over-large assembly, and an unreachable member.”
Problem: There is no unreachable-member code. The enum is
`DUPLICATE_IDENTIFIER`, `MISSING_ROOT`, `MISSING_PARENT`, `MULTIPLE_OWNERS`,
`CYCLE`, `INVALID_CROSS_AGGREGATE_REFERENCE`, `INVALID_WINDOW_REFERENCE`,
`WINDOW_GRAPH_TOO_LARGE`, `INVALID_ASSET_REFERENCE`, `UNSTABLE_ORDERING`. An
unreachable member is refused *as* `CYCLE` with the remaining ids; “an
over-large assembly” is only `WINDOW_GRAPH_TOO_LARGE`, which bounds the window
graph (32 members / 96 links), not a house assembly. Four real codes are missing,
so a reader cannot map a refusal message back to the document, and a test that
expects an “unreachable” code fails.
Evidence: `src/robot_cleaner/scene/model/residential/aggregates.py:22-34`,
`:394-421` (`AggregateCompilationReason.CYCLE` for members no root reached),
`:286` (`WINDOW_GRAPH_TOO_LARGE`).
Fix:
old:
```
`AggregateCompilationReason` — the stable refusals: a duplicate id, a missing
root, a missing parent, a cycle, several owners, an over-large assembly, and an
unreachable member.
```
new:
```
`AggregateCompilationReason` — `DUPLICATE_IDENTIFIER`, `MISSING_ROOT`,
`MISSING_PARENT`, `MULTIPLE_OWNERS`, `CYCLE` (also used for a member no root
reaches), `INVALID_CROSS_AGGREGATE_REFERENCE`, `INVALID_WINDOW_REFERENCE`,
`WINDOW_GRAPH_TOO_LARGE`, `INVALID_ASSET_REFERENCE`, and `UNSTABLE_ORDERING`.
```
Confidence: high

### SCN-5 · Street-base's semantic-id table omits the driveway crossing and a kerb variant
Class: BUG
Where: docs/simulation/scene/features/street-base/data-models.md:13
Claim: “| `site.kerb`, `site.kerb.east` | `FOOTPATH` | … | box member |” (and no row for `site.driveway.crossing` or `terrain.driveway`)
Problem: The table is the stable-id contract, but the compiler emits more ids
than it lists. With a driveway and an even seed the kerb is emitted as
`site.kerb`, `site.kerb.east.west`, and `site.kerb.east.east`; `site.kerb.east`
is not emitted at all in that branch. The driveway is `terrain.driveway`
(customer, `DRIVEWAY`, `STATIC_COLLIDABLE`) plus `site.driveway.crossing`
(public), and the crossing is the member this feature's own requirement and its
E2E test name. An exporter or review that aliases the table's ids misses the
crossing, and a reader learns a kerb id that a generated scene may not contain.
Evidence: `…/generation/site/generation.py:256-300` (kerb segment suffixes),
`:416-455` (both driveway ids, different `owner`);
`tests/environment_generation/test_street_base_stage.py:24-41` (export asserts
`terrain.driveway`; no-drive variant asserts `site.driveway.crossing` absent).
Fix:
old:
```
| `site.kerb`, `site.kerb.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | box member |
| `site.verge`, `site.verge.east` | `LAWN` | `STATIC_COLLIDABLE` | grass box region |
| `site.footpath`, `site.footpath.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | paving box region |
| `site.drain.frontage` | `DRAIN` | `STATIC_COLLIDABLE` | box member in the kerb line |
| `terrain.entrance-path` | `PATH` | `STATIC_COLLIDABLE` | entrance path region |
```
new:
```
| `site.kerb`, `site.kerb.east`, or `site.kerb.east.west` and `site.kerb.east.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | kerb segments split around the crossing and the drain |
| `site.verge`, `site.verge.east` | `LAWN` | `STATIC_COLLIDABLE` | grass box region |
| `site.footpath`, `site.footpath.east` | `FOOTPATH` | `STATIC_COLLIDABLE` | paving box region |
| `site.drain.frontage` | `DRAIN` | `STATIC_COLLIDABLE` | box member in the kerb line |
| `site.driveway.crossing` | `DRIVEWAY` | `STATIC_COLLIDABLE` | public crossing over kerb, verge, and footpath |
| `terrain.driveway` | `DRIVEWAY` | `STATIC_COLLIDABLE` | customer drive region on the height map |
| `terrain.entrance-path` | `PATH` | `STATIC_COLLIDABLE` | entrance path region |
```
Confidence: high

### SCN-6 · Five modules are named as owned by two to five features at once
Class: OPEN
Where: docs/simulation/scene/features/house-structure/file-trees.md:9 and docs/simulation/scene/features/glazing/file-trees.md:9 (both `architecture/features.py`)
Claim: “`…/generation/architecture/features.py` — projected entries, bays, conservatory, and dormer geometry.” / “`…/generation/architecture/features.py` — bays, corner windows, dormers, clerestories, and conservatory glazing.”
Problem: `file-trees.md` answers “if I change this file, whose document must I
update”. Five modules have more than one owner across the ten scene features:
`scene/model/residential/environment.py` (terrain, house-structure, glazing,
interior-dressing, vegetation), `topology.py` (house-structure, street-base),
`architecture/features.py` (house-structure, glazing), `site/terrain.py`
(terrain, street-base), `site/side_gates.py` (backyard, front-garden). The
descriptions also overlap (`features.py` is “projected entries, bays,
conservatory, dormer” in one and “bays, corner windows, dormers, clerestories,
conservatory glazing” in the other), so the split is not even stated. This is the
“one fact, one home” rule: two owners means neither owns the change.
Evidence: scripted parse of every `## Owned` block under
`docs/simulation/scene/features/*/file-trees.md` (it returns exactly these five
modules and no others); `wc -l src/robot_cleaner/scene/model/residential/environment.py`
= 841 lines.
Fix (options):
- **A (recommended):** one `## Owned` entry per module — `features.py` → glazing
  (bays/dormers/clerestories), house-structure lists it under `## Shared` and
  names the functions it calls; `terrain.py` → terrain, street-base lists it
  under `## Shared`; `topology.py` → house-structure, street-base keeps its
  width fields under `## Consumes`; `side_gates.py` → front-garden. Split
  `environment.py` by family (`terrain.py`, `structure.py`, `glazing.py`,
  `interior.py`, `vegetation.py`) so each feature owns one module, or declare
  house-structure the sole owner and let the rest consume it through
  `scene/model/residential/__init__.py`.
- **B:** keep the current files and add an explicit “jointly owned, changes land
  in X's file-trees” line; rejected by the conventions' one-owner rule but
  honest if the restructure is deferred.
Confidence: high (overlap), medium (preferred split)

### SCN-7 · Two classes named `ElevationBand`; the documented invariant holds for only one
Class: OPEN
Where: docs/simulation/scene/features/terrain/data-models.md:62-65
Claim: “`ElevationBand` — An inclusive vertical extent in metres (`minimum_z_m`, `maximum_z_m`) used by terrain and region placement. A reversed band is refused.”
Problem: There are two models under one name. `scene/model/geometry.py:195`
validates order and raises `REVERSED_ELEVATION_BAND`; the one a region actually
carries, `scene/model/residential/regions.py:58`, has no order validator (it has
`overlaps`), and `garden.py` uses it for every `ResidentialRegion`. So
`minimum_z_m=1.0, maximum_z_m=0.0` is refused in geometry tests and accepted on
the garden path, while the terrain document, the terrain file-trees and
house-structure/testing.md (“reverse an elevation band … refuses the scene”)
assert the opposite. The doc names only the validating copy.
Evidence: `src/robot_cleaner/scene/model/geometry.py:195-211`;
`src/robot_cleaner/scene/model/residential/regions.py:58-70`;
`src/robot_cleaner/simulation/environment/residential/generation/site/garden.py:19,125`;
`tests/general/scene/test_residential_region_tree.py:12,41` (imports the
regions copy); `tests/environment_generation/test_scene_geometry_kernel.py:272`
(expects the geometry copy to refuse).
Fix (options):
- **A (recommended):** delete the `regions.py` class and import
  `ElevationBand` from `scene/model/geometry.py`; then the invariant is true on
  every path and the file-trees entry stays correct.
- **B:** add the same validator to `regions.py`; keeps two shapes under one name,
  which the conventions call a defect even when both validate.
- **C:** document both copies and state which one each consumer uses; truthful
  but leaves the one-name-two-shapes trap.
Confidence: high

### SCN-8 · The terrain profile invariant cites a field the model does not have
Class: BUG
Where: docs/simulation/scene/features/terrain/data-models.md:59
Claim: “the requested grade and the realised macro grade are separate fields and neither is derived from the other.”
Problem: `ResidentialTerrainProfile` has `frontage_grade_deg` (requested) and
`frontage_target_rise_m` (the realised **rise**, metres); it has no realised
grade field. The realised macro grade is computed later, in review evidence
(`signed_macro_grade_deg` in `simulation/openusd/terrain_evidence.py`), not in
the profile. The invariant therefore names a field a consumer cannot read, and
contradicts terrain/requirements.md:22, which asks the manifest to carry the
realised macro and local grade as separate fields.
Evidence: `src/robot_cleaner/scene/model/residential/environment.py:167-200`
(field list); `src/robot_cleaner/simulation/openusd/terrain_evidence.py:75,419`.
Fix:
old:
```
grade and the realised macro grade are separate fields and neither is derived
from the other.
```
new:
```
grade and the realised rise (`frontage_target_rise_m`) are separate fields and
neither is derived from the other; the realised macro and local grade are
measured in review evidence, not stored on the profile.
```
Confidence: high

### SCN-9 · The scene's “requirements it proves” list omits two requirements the run proves
Class: BUG
Where: docs/simulation/scene/README.md:42
Claim: “The requirements it proves are `ENV-010` for the review, `ENV-013` for the ground, and `ENV-012` for breadth.”
Problem: The same table states that the backend group checks every unit “meets its
budget” (ENV-009) and that the business group checks the reservation is qualified
and the 1,000 scenes are disjoint from every other split (ENV-011). The
implemented suite names those checks explicitly
(`synthesis-population-disjoint` “ENV-012 and ENV-011 IDs and structural
fingerprints are disjoint”; `exact-1000-runtime-renders` “… met budgets”). An
owner reading the closure sentence concludes ENV-009/ENV-011 are not part of the
epic's close.
Evidence: `src/robot_cleaner/orchestration/qualification/procedural_environment.py:353-356`
(budgets), `:441-454` (disjointness);
`src/robot_cleaner/evaluation/evidence/environment_qualification.py:348`
(`minimum_review_count = 100`).
Fix:
old:
```
The requirements it proves are
`ENV-010` for the review, `ENV-013` for the ground, and `ENV-012` for breadth.
```
new:
```
The requirements it proves are `ENV-009` for the budgets, `ENV-010` for the
review, `ENV-011` for the disjoint reserved splits, `ENV-012` for breadth, and
`ENV-013` for the ground.
```
Confidence: high

### SCN-10 · The terrain E2E cannot be run as written
Class: OPEN
Where: docs/simulation/scene/features/terrain/testing.md:11-35
Claim: “The manifest is written by `scripts/environment/generate_neutral_corpus.py` … Then count the ground entities the backend created and read the realised road and house-pad heights back from the loaded scene.”
Problem: The setup artifact is unused and the verify step has no entry point.
`render_final_scene.py` builds its own spec through
`materialize_o1_runtime_specification(seed, profile, grade)` and returns only
the render path; it counts no entities and returns no datum. Nothing in `tests/`
asserts exactly one ground entity or the realised datums (ENV-013's central
claim), and the test list names no file. The same section's Setup asserts the
manifest “carries the digest of its `HeightFieldTerrain`”, but no model has a
height-map digest field: `ResidentialSceneSpec`, `EnvironmentArtifactBundle`,
and `SynthesisCorpusReport` carry only whole-scene digests.
Evidence: `scripts/qualification/render_final_scene.py:40-60` (returns a path via
`print(result)`); `src/robot_cleaner/simulation/genesis/environment/review/final_scene.py:75-114`;
`rg 'ground' tests -g '*.py'` (no ground-entity count);
`src/robot_cleaner/evaluation/data/synthesis_corpus.py:115` (`manifest_digest`
only); `development-context.md:53` claims “one height map and one ground entity
per scene” as proven.
Fix (options):
- **A (recommended):** replace the Exercise with a factory-load test under
  `tests/simulation/environment/` that loads the generated stage, asserts one
  terrain entity, and compares `house.foundation.plinth` / `site.road` heights
  with `frontage_road_surface_height_m` / `frontage_house_pad_datum_y_m`; drop
  the unused corpus setup and the height-map-digest sentence.
- **B:** mark the test Planned and add the missing acceptance as a scene todo
  row, so the epic close does not cite an untested clause.
Confidence: high

### SCN-11 · The street-base E2E claims more than the named test asserts
Class: OPEN
Where: docs/simulation/scene/features/street-base/testing.md:21-23
Claim: “The exported OpenUSD stage contains the road, footpath, kerb, verge, entrance path, and foundation with their stable semantic ids, and the entrance path meets the footpath at the recorded anchor.”
Problem: The named test asserts `site.road`, `site.kerb`, `site.footpath`,
`terrain.driveway`, `site.drain.frontage`, `house.foundation.plinth` and that
every sidecar prim resolves; it never asserts `site.verge`, and it never reads
the anchor join. So the test proves the export contains members, not that the
entrance path meets the footpath — the claim the E2E is named after. The
`ENV-002` anchor is also loose: the test proves access continuity, not the
two-window/four-pane nominal job ENV-002 defines.
Evidence: `tests/environment_generation/test_street_base_stage.py:16-41`.
Fix (options):
- **A (recommended):** add the missing assertions (verge id in the sidecar; the
  entrance-path and footpath anchors resolve to one connection in
  `compiled joins`) so the test matches the claim, and re-anchor the E2E to
  `ENV-013`/`ENV-001` with ENV-002 named only where the pane counts are checked.
- **B:** narrow the Verify text to what the test asserts and record the anchor
  join as a separate Planned test.
Confidence: high

### SCN-12 · `StreetContextVariant` has no declared producer and sits under `## Models`
Class: OPEN
Where: docs/simulation/scene/features/street-base/data-models.md:30
Claim: “### `StreetContextVariant` — The reviewed street arrangement used by the neighbourhood context: `DUBLIN_CLOSE`, …”
Problem: This is a `StrEnum`, so it belongs under `## Enums`, and its producer is
not street-base: it is declared in `scene/model/residential/topology.py`, a file
that street-base's *and* house-structure's file-trees both claim. house-structure
owns `ResidentialSiteTopology` from the same module but never declares
`StreetContextVariant`, and street-base's README `## Consumes` table does not
list it either. The result is a consumed model with two would-be producers and no
producer document, against “a data model has one producer”.
Evidence: `src/robot_cleaner/scene/model/residential/topology.py:22-32`;
`docs/simulation/scene/features/house-structure/data-models.md:5-20` (no
`StreetContextVariant`); `…/street-base/README.md:25-31` (Consumes table);
`…/generation/site/context_property.py:17` (consumer).
Fix (options):
- **A (recommended):** declare `StreetContextVariant` in
  house-structure/data-models.md (producer, under `## Enums`), and in
  street-base move the entry from `## Models` to `## Consumes` with a link to
  house-structure. Pick one owner for `topology.py` (SCN-6).
- **B:** move the enum into a street-base module and list it under `## Enums`;
  then street-base owns it and house-structure consumes it.
Confidence: high

### SCN-13 · Street-base's ownership requirement is anchored to the corpus-split requirement
Class: BUG
Where: docs/simulation/scene/features/street-base/requirements.md:22
Claim: “| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-011` |”
Problem: ENV-011 is the reserved development/validation/qualification/challenge
sets, their 100-manifest minimums, and their 20-per-quota counts. It says nothing
about member ownership or the work region. The claim is a job-specification
boundary (work region, protected objects) and is covered by ENV-001; the lot/
public split is geometry, ENV-013. A reader checking ENV-011 for this requirement
finds no acceptance that can fail on ownership.
Evidence: `docs/prd.md:283` (ENV-011 text), `:273` (ENV-001 text).
Fix:
old: ``| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-011` |``
new: ``| Membership and ownership are recorded for every member, so the public footpath stays outside the property owner's lot and outside the work region. | `ENV-001`, `ENV-013` |``
Confidence: high (mis-anchor), medium (that ENV-001 is the intended single anchor)

### SCN-14 · An 8.4 GiB memory measurement with no experiment record
Class: OPEN
Where: docs/simulation/scene/README.md:61
Claim: “The run peaks at `8,790,368 KiB`, so the policy qualification runner is sized for `10 GiB`, which is separate from the ordinary CI budget.”
Problem: The number is a measurement, and no experiment record, artifact path, or
report field carries it. `rg 8790368` finds only this line; the checked-in budget
is `maximum_peak_rss_kib: 10485760` (`config/procedural-environments/m8-final-performance-budget-v1.json:7`),
so the sizing decision is checkable but not the “peaks at” claim. The conventions
put a measurement in a dated `experiments/` record and let the decision link to
it; a raw number in the close-when section will silently rot on the next run.
Evidence: repo-wide `rg 8790368` (one hit, this line); `docs/simulation/experiments/`
holds only the MuJoCo benchmark; `docs/evaluation/experiments/` is empty except
its README.
Fix (options):
- **A (recommended):** add
  `docs/simulation/scene/experiments/<YYYY-MM-DD>-m8-qualification-memory.md`
  with the command, corpus revision, machine, peak RSS, and the artifact paths,
  then replace the sentence with the budget and a link to that record.
- **B:** delete the peak figure and state only the checked-in `10 GiB` budget,
  which is what the runner actually enforces.
Confidence: high (no source), medium (A vs B)

---

## Content features


Scope: `docs/simulation/scene/features/{backyard,front-garden,interior-dressing,vegetation,imported-assets}/`.
Cross-checked against `src/robot_cleaner/simulation/environment/residential/`,
`src/robot_cleaner/scene/`, `config/procedural-environments/`, `config/assets/`,
`tests/environment_generation/`, `scripts/assets/`, `docs/prd.md` ENV-001..013,
`docs/infrastructure/assets.md`, and `docs/development-context.md`.

---

### SCX-2 · Front-garden edge-height requirement contradicts the palette and its own test

Class: OPEN
Where: `docs/simulation/scene/features/front-garden/requirements.md:18`
Claim: "Job site edge heights stay inside their family range: `0.85` to `1.20 m`
for a low wall, `1.10` to `1.65 m` for a mixed timber fence, `1.25` to `1.80 m`
for a hedge, and `1.45` to `1.90 m` for side masonry."
Problem: Three of the four ranges name families the pipeline does not have, and
the low-wall range is contradicted by the code and by the feature's own test.
`FrontagePalette` has five styles with `boundary_height_range_m`: Dublin iron
terrace `(0.36, 0.52)`, Irish low wall `(0.55, 0.90)`, Tralee rendered drive
`(0.62, 0.84)`, Tralee timber garden `(0.55, 0.76)`, Dublin high wall
`(1.45, 1.80)`; only "side masonry" matches (it is hard-coded `1.45`–`1.90`).
There is no timber-fence range and no hedge range in the frontage compiler —
hedges are built by the vegetation feature. The requirement cannot be verified
against any artifact.
Evidence: `frontage_layout.py:60-104`, `frontage_layout.py:178-179`;
`tests/environment_generation/test_front_garden_access.py:178-198` asserts
front-wall `0.55`–`0.90` and side walls `1.45`–`1.90`.
Fix options:
1. Restate the requirement as the five `FrontageStyle` ranges (one row per
   style) and delete the fence/hedge rows; no code change.
2. Keep the four typology families as the requirement and extend
   `FrontagePalette`/`FrontageStyle` to express them, then update the test.
Recommendation: option 1 for the low-wall and side rows; if the owner wants
fence and hedge families, add them to the palette (option 2) because
`FrontagePalette` is the only place compatible axes are declared today. Either
way, fix the `0.85`–`1.20` low wall, which no created geometry satisfies.
Confidence: high

---

### SCX-3 · Vegetation requires 1.8 m of passage width that the scene intentionally does not have

Class: OPEN
Where: `docs/simulation/scene/features/vegetation/requirements.md:22`
Claim: "A side passage keeps at least `1.8 m` of clear width beside every hedge
proxy, including beside a passage protrusion."
Problem: The generator creates side passages from the measured house-to-lot
clearance with a floor of `0.08 m`, deliberately caps one seeded variant at
`1.25 m`, and records narrow or blocked passages as valid outcomes
(`REVERSE_ONLY`, `NO_TURNAROUND`). `development-context.md` treats `0.8 m` side
access as a hypothesis. No reachable hedge can leave `1.8 m` in those scenes, so
the requirement contradicts both delivered geometry and the backyard and
front-garden acceptance that *require* narrow passages.
Evidence: `backyard.py:188-208` (`max(measured_clearance_m, 0.08)`,
`min(natural_width_m, 1.25)`), `access_plan.py:635-638`
(`passage_width_m < 1.05`, `< 1.55`), `test_front_garden_access.py:163`
(asserts a `1.25 m` passage), `development-context.md:83`.
Fix options:
1. Reword to a relative rule: the hedge proxy leaves the recorded passage
   clearance (or `1.8 m` where the passage is that wide), and a hedge never
   reduces the clearance selected for the route.
2. Keep `1.8 m` and make it a profile constraint that excludes narrow-passage
   scenes from carrying neighbour-edge hedges; requires a new profile axis.
Recommendation: option 1. A fixed `1.8 m` cannot coexist with the narrow-access
quota in ENV-005/ENV-011.
Confidence: high

---

### SCX-4 · Acceptance covers 21 scenarios for 67 requirements; named requirements have none

Class: OPEN
Where: `docs/simulation/scene/features/front-garden/requirements.md:18` (example)
Claim: "Job site edge heights stay inside their family range…" and 66 other
requirement rows.
Problem: Across the five features there are 67 `ENV`-anchored requirement rows
and 21 `###` acceptance scenarios (backyard 13/5, front-garden 16/4,
interior-dressing 12/4, vegetation 12/4, imported-assets 14/4). Several
owner-visible rows have no acceptance at all, for example:
front-garden edge heights (line 18), ironwork termination (line 24), dynamic
plants/planters (line 27); backyard tap/hose-source anchor (line 22) and rear
lot edge (line 23); vegetation hedge cap (line 21) and root-area exclusions
(line 23); interior-dressing bathroom privacy (line 24) and seed
reproducibility (line 22); imported-assets material-catalogue coverage (line 54)
and review-derivative sizes (line 56). A requirement with no acceptance cannot
be reviewed or closed.
Evidence: counted table rows and `###` headings in each `requirements.md`;
acceptance headings listed above have no matching scenario.
Fix options:
1. Add one acceptance scenario per uncovered row (46 rows), naming the test or
   verification in `testing.md`.
2. Split each `requirements.md` into outcome rows (each with acceptance) and
   construction detail moved to `data-models.md` invariants.
Recommendation: option 2 for construction detail such as rails, tiling, and
derivative sizes; option 1 for the owner-visible rows listed above. The
conventions already say acceptance is concrete scenarios, so a 67/21 ratio is
not a "small gap".
Confidence: high

---

### SCX-5 · Every scene feature file-tree names a test home with no tier segment

Class: BUG
Where: `docs/simulation/scene/features/backyard/file-trees.md:32`,
`front-garden/file-trees.md:41`, `interior-dressing/file-trees.md:29`,
`vegetation/file-trees.md:34`, `imported-assets/file-trees.md:49`, and
`docs/simulation/scene/todo.md:7`
Claim: "`tests/simulation/scene/features/backyard/` — planned home for the
feature-local tests".
Problem: `tests/<tier>/...` makes the tier the first segment.
`check_package_layout.py` defines `TEST_TIERS = ("general",
"environment_generation", "qualification")`, so `tests/simulation/` is not a
test path at all, and the mirrored home cannot be created as written. The same
defect is repeated by the five sibling scene features and by the scene ledger
row that is supposed to execute the move.
Evidence: `scripts/development/checks/folder_structure/check_package_layout.py:40-44`;
`docs/general-architecture/testing.md:16-27`; no `tests/simulation` directory
exists; the current tests are under `tests/environment_generation/`, the tier
that builds a complete scene.
Fix (one edit per file, path only):
old: `` `tests/simulation/scene/features/backyard/` ``
new: `` `tests/environment_generation/simulation/scene/features/backyard/` ``
and the same substitution for `front-garden`, `interior-dressing`, `vegetation`,
`imported-assets`, plus `tests/simulation/scene/features/<feature>/` in
`docs/simulation/scene/todo.md:7`. The five out-of-scope siblings
(`terrain`, `street-base`, `house-structure`, `openings`, `glazing`) carry the
same string and should move in the same change.
Confidence: high

---

### SCX-6 · Most `testing.md` sections are manual render reviews, not the CI tests the file is defined to hold

Class: OPEN
Where: `docs/simulation/scene/features/backyard/testing.md:37` and
`interior-dressing/testing.md:40` (examples; 15 of 20 sections across the five)
Claim: "### Rear work leaves the job when the route cannot exist" / "### Every
interior member is kinematic and collision-free" — sections with no named test,
module, or script.
Problem: `testing.md` is defined as "software tests that run in CI" with `###`
one test. Five sections name a test module or command; the other fifteen are
prose procedures that say "read the render", "read the runtime entity types", or
name nothing runnable. Two of them ("Rear work leaves the job", interior
"Every interior member is kinematic") have no implementation at all, and no
`Planned` marker, so the file implies a test that does not exist. Meanwhile
executable tests for the same acceptance exist and are not named
(`test_backyard_access.py` has nine tests, `test_interior_background.py` has
seven), so the contract is both over- and under-stated.
Evidence: 20 `###` headings across the five files; only six name a path.
`backyard/testing.md:37-54` has no test or code path; no generator or test
filters rear windows out of `required_pane_ids` (`generation.py:1159-1185`).
Fix options:
1. Add `verification.md` to the scene features, move the render-and-read cases
   there, and make `testing.md` name only the existing
   `tests/environment_generation/...` modules. This requires retracting the
   blanket sentence in `docs/simulation/scene/todo.md:7` ("A scene feature has
   no `verification.md`").
2. Keep the cases in `testing.md` and name each one's test module, marking the
   unbuilt ones `Planned`.
Recommendation: option 1 plus naming the existing modules. Option 2 leaves
manual review inside a machine-checked file, which the conventions forbid.
Confidence: high

---

### SCX-7 · Backyard data-models names four semantic ids the generator never emits

Class: OPEN
Where: `docs/simulation/scene/features/backyard/data-models.md:59` and `:61`
Claim: "`rear.shed`, `rear.greenhouse`, `garden.pergola`" and
"`garden.clothesline`, `garden.storage`, `garden.compost`".
Problem: `backyard.py` emits `rear.pergola`, `rear.clothesline`,
`rear.storage-box`, and `rear.compost-bin`. A manifest, query, or review colour
rule written from the data model will not match the created object. The
mismatch also silently degrades the review: the O6 colour map tests for exactly
the four documented `garden.*` ids, so those branches are dead and pergola,
clothesline, storage, and compost render with the default material colour. The
data model is the declared source of truth for these ids, so the direction has
to be chosen once instead of patched on one side.
Evidence: `rg -o` over `backyard.py` returns `rear.pergola.post.*`,
`rear.clothesline.post.*`, `rear.storage-box`, `rear.compost-bin`;
`review/backyard_access.py:337-349` colour-maps `garden.pergola`,
`garden.storage`, `garden.compost`, `garden.clothesline`, none of which reach
it.
Fix options:
1. Rename the four generator ids to the documented `garden.*` names, update
   tests, manifests, and the review colour map; keeps `data-models.md`
   authoritative but changes produced semantic ids and invalidates earlier O6
   reviews.
2. Change `data-models.md` to the shipped ids and fix the dead branches in
   `review/backyard_access.py:337-349`:
   old: `` | `rear.shed`, `rear.greenhouse`, `garden.pergola` | … ``
   new: `` | `rear.shed`, `rear.greenhouse`, `rear.pergola` | … ``
   old: `` | `garden.clothesline`, `garden.storage`, `garden.compost` | … ``
   new: `` | `rear.clothesline`, `rear.storage-box`, `rear.compost-bin` | … ``
Recommendation: option 2. The generator ids are what the scene, manifests, and
existing review evidence already use; renaming them buys nothing a doc fix does
not, and the review colour map must change either way.
Confidence: high

---

### SCX-8 · Imported-assets E2E setup runs a script the infrastructure docs delete

Class: OPEN
Where: `docs/simulation/scene/features/imported-assets/testing.md:21-25`
Claim: "`python scripts/assets/render_distributed_asset_catalog.py
<asset-manifest> --output-dir artifacts/milestone-8/o8-imported-development`".
Problem: `docs/infrastructure/assets.md:85-89` says the two
`render_distributed_*` scripts "are not part of this contract and are recorded
for removal", and `docs/infrastructure/todo.md` has an open action to delete
them. The E2E test's setup therefore depends on a script the repository has
already decided to remove, and the `<asset-manifest>` placeholder means the
command is not runnable as written. The same test's Setup calls the fixture set
"accepted", which conflicts with `development-context.md:24`.
Evidence: `docs/infrastructure/assets.md:85-89`,
`docs/infrastructure/todo.md:7`, CLI command `render-m8-o8-imported-development`
exists at `orchestration/cli/main.py:925` and takes `--asset-root`.
Fix options:
1. Replace the setup with
   `uv run --locked --extra sim --extra render robot-cleaner
   render-m8-o8-imported-development --asset-root <fetched-lock-dir>
   --output-dir artifacts/milestone-8/o8-imported-development` and name the lock
   file instead of a bare `<asset-manifest>` placeholder.
2. Keep the script and withdraw the deletion action.
Recommendation: option 1. It matches the assets doc ("a scene render exercises
a published family") and removes the last runnable reference before the delete
lands.
Confidence: high

---

### SCX-9 · Backyard README claims to consume two models its own documents produce

Class: BUG
Where: `docs/simulation/scene/features/backyard/README.md:32`
Claim: "| `ResidentialAccessRoute`, `AccessRouteMode` | front garden (`../front-garden/README.md`) |"
Problem: `backyard/data-models.md:21-39` declares `ResidentialAccessRoute` as a
model the backyard produces, and `backyard/file-trees.md:8` claims
`scene/model/residential/access.py` as owned. The front-garden README neither
publishes nor consumes either name; its only mention of `access.py` is a
`## Shared` line in `file-trees.md`. A reader cannot tell who must update the
route contract, and the "one producer" pairing rule is broken.
Evidence: the three backyard documents above; `front-garden/README.md:29-35`
and `front-garden/file-trees.md:33-34`.
Fix (delete the consumed row, keep the region tree):
old:
```
| `ResidentialAccessRoute`, `AccessRouteMode` | front garden (`../front-garden/README.md`) |
| `ResidentialRegionTree` | front garden (`../front-garden/data-models.md`) |
```
new:
```
| `ResidentialRegionTree` | front garden (`../front-garden/data-models.md`) |
```
If the owner instead intends front-garden to publish the route model, the
backyard `## Models` entry and the `access.py` ownership line move to
front-garden; the README must not stay as it is either way.
Confidence: high

---

### SCX-11 · Imported-assets requirements render the last row as a table header

Class: BUG
Where: `docs/simulation/scene/features/imported-assets/requirements.md:61`
Claim: `| --- | --- |` after the `ENV-008` lock row, immediately before
`## Acceptance`.
Problem: The delimiter row closes the requirements table and starts a second
table whose header becomes the previous row. The last requirement renders as a
header with no body, and the table shape no longer matches the "Requirement |
Anchored in" contract the rest of the file uses.
Evidence: the raw lines 60-61 (`cat -A` shows the trailing row and the
delimiter).
Fix:
old:
```
| A prepared file is fetched only through the Git-tracked lock manifest, by content-addressed key, so a scene cannot resolve an asset at another revision. | `ENV-008` |
| --- | --- |
```
new:
```
| A prepared file is fetched only through the Git-tracked lock manifest, by content-addressed key, so a scene cannot resolve an asset at another revision. | `ENV-008` |
```
Confidence: high

---

### SCX-12 · The collision enum is spelled three ways, and the requirement uses a name that does not exist

Class: BUG
Where: `docs/simulation/scene/features/imported-assets/requirements.md:33`
Claim: "Each catalogue entry declares its collision as `runtime_mesh`, `proxy`,
or `none`."
Problem: The enum is `CollisionRepresentation` with values `runtime_mesh`,
`bounded_proxy`, `none` (`data-models.md:74`, `assets.py:33-36`). A reader who
writes `proxy` gets a value the producer rejects. The prose sentence also calls
the middle value "A separate proxy", which is the concept but not the value.
Evidence: `src/robot_cleaner/simulation/openusd/assets.py:33-36`;
`data-models.md:74`.
Fix:
old: "declares its collision as `runtime_mesh`, `proxy`, or"
new: "declares its collision as `runtime_mesh`, `bounded_proxy`, or"
Confidence: high

---

### SCX-13 · The region-tree table mixes two data models and omits the connection model

Class: BUG
Where: `docs/simulation/scene/features/front-garden/data-models.md:20-21`
Claim: "| `connections` | — | deliberate access or blockage entries |" and
"| `capability_manifest` | — | which pairs of uses may not overlap |"
Problem: Both rows sit in a table under "`ResidentialRegionTree` and
`ResidentialRegion`" (line 5), so they read as `ResidentialRegion` fields.
They are fields of `ResidentialRegionTree`; `ResidentialRegion` has neither. The
producer classes `DeliberateRegionConnection` and `RegionCapabilityManifest` are
never named, although the invariant "a required connection names two regions and
two anchors" depends on them. A consumer derived from this table builds the
wrong model.
Evidence: `regions.py:73-99` (`ResidentialRegion` fields end at `anchor_ids`),
`regions.py:101-115` (`DeliberateRegionConnection`), `regions.py:118-131`
(`ResidentialRegionTree.connections`, `.capability_manifest`).
Fix:
old:
```
| `contents`, `anchor_ids` | — | the members and joins the region owns |
| `connections` | — | deliberate access or blockage entries |
| `capability_manifest` | — | which pairs of uses may not overlap |
```
new:
```
| `contents`, `anchor_ids` | — | the members and joins the region owns |

`ResidentialRegionTree` also carries `connections`, a tuple of
`DeliberateRegionConnection` (source and target region, source and target
anchor, traversal, blockage, required), and `capability_manifest`, a
`RegionCapabilityManifest` naming the forbidden pairs of `RegionUse`.
```
Confidence: high

---

### SCX-14 · `tree_assembly_lifts` is described as a data contract it is not

Class: BUG
Where: `docs/simulation/scene/features/vegetation/data-models.md:23-25`
Claim: "`tree_assembly_lifts` carries the declared root and branch envelopes
that raised the assembly, so a route change can name the reason."
Problem: `tree_assembly_lifts` is a function returning one support translation
(`dict[str, float]`) per trunk; it declares no envelopes and carries no reason.
The declared root and branch envelopes are `TREE_ROOT` and `TREE_BRANCH` scene
objects, and `route_obstacles.py` is what turns them into route obstacles. As
written the data model points an implementer at a helper that cannot supply the
route reason.
Evidence: `vegetation.py:206-218` (returns
`{semantic_id.removesuffix(".trunk"): support_height - min_z}`),
`vegetation.py:255-285` (root/branch objects), `route_obstacles.py:40`,
`route_obstacles.py:69`.
Fix:
old: "`tree_assembly_lifts` carries the declared root and branch envelopes that
raised the assembly, so a route change can name the reason."
new: "`tree_assembly_lifts` returns the one support translation per tree, so
the members keep their offsets. The declared root and branch envelopes are the
assembly's `TREE_ROOT` and `TREE_BRANCH` members, and a route change names the
member that raised it."
Confidence: high

---

### SCX-15 · Imported-assets requires an author field that no model or catalogue entry holds

Class: OPEN
Where: `docs/simulation/scene/features/imported-assets/requirements.md:47`
Claim: "the entry names its author, page, revision, licence, and source hash."
Problem: The checked-in catalogue entries for the twelve Poly Haven families
hold only `polyhaven_id`, `gltf_md5`, and per-file `include_md5`; they name no
author, page, revision, or licence. The one BlendKit entry has `author_name`,
`license_slug`, and `source_sha256`. None of the data models
(`RuntimeAssetRequest`, `PreparedRuntimeAsset`, `O8CatalogAsset`,
`O8ImportedAssetSource`) has an author field, and the data-models "catalog
entry" (lines 31-38) omits provenance entirely. The lock manifest holds
licence, URI, revision, and hash, but not author. The requirement therefore
names a field with no home, and 12 of 13 accepted families cannot satisfy it.
Evidence: `config/procedural-environments/m8-o8-polyhaven-catalog-v1.json`
(all 12 assets), `m8-o8-blenderkit-catalog-v1.json`,
`config/assets/locks/m8-o8-development-v1.json` provenance blocks,
`ordinary_asset_catalog.py:113-124`.
Fix options:
1. Add `author` to `O8AssetSpec`/`O8CatalogAsset` and to the two catalogue
   files, and list it in `data-models.md`; the Poly Haven pages name their
   authors.
2. Drop "author" from the requirement and state that the lock carries licence,
   page, revision, and hash, which is what CC0 requires.
Recommendation: option 2. Poly Haven is CC0 with no attribution obligation, and
the lock already carries the auditable provenance; adding an author field only
for twelve textures recreates a second provenance store.
Confidence: high
