# Glossary and vocabulary audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 4 mechanical findings and 11 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Glossary audit (GLOS)

Scope: `docs/glossary.md`, `scripts/development/checks/docs/check_glossary.py`,
`scripts/development/checks/docs/check_dont_say.py`, `check_dont_say_ref.md`, checked
against the code enums, the shared names, the feature `data-models.md` set, and
the configuration.

Baseline: both checks are green on this worktree (`check_glossary` rc=0,
`check_dont_say.py --all-tracked` rc=0, `rumdl check docs/glossary.md` clean).
All nine enum sets the glossary claims are spelled exactly as the code spells
them; no value drifts in either direction. The defects below are what the
checkers cannot see, plus definition-level contradictions.

Note on method: I resolved every `In code:` cell against `src/` and read the
declaration, not just the word. The checker does not do that, which is why
several pointer defects survive it (GLOS-3, GLOS-5, GLOS-6).

---

### GLOS-1 · Window, opening, and glazing are three names for one assembly

Class: OPEN
Where: docs/glossary.md:164, docs/glossary.md:220, docs/glossary.md:864
Claim:
- Window: "One opening in a house with its frame, glass, and operating parts.
  ... Distinct from: ... opening (the hole in the wall)."
- Glazing: "The glass and the assemblies that carry it: pane topology,
  subdivision, glazing type, projection, opening panels ..."
- Opening: "The aperture in the shell and the assembly that fills it: the hole,
  the frame, the sill, the lintel, the reveal, and the opening panel."
Problem: the same physical unit is defined three times, and the word "opening"
means three different scopes inside one file. Window says an opening is "the
hole in the wall"; Glazing says it is "the aperture and its frame"; the Opening
entry says it is the aperture *and* the whole filling assembly (frame, sill,
lintel, panel). A reader cannot tell whether a frame, a sill, or an opening
panel belongs to the window, to the opening, or to the glazing. This is both a
synonym defect (three words, one concept) and a homonym defect (one word, three
concepts), which the file's own rule calls a defect.
Evidence: docs/glossary.md:164-172, 220-225, 864-868 read verbatim. The code
does not resolve it: `SceneObjectKind` has `WINDOW_FRAME`, `WINDOW_SILL`,
`PANE`, `BAY`, `PORCH`, `DOOR` but no `WINDOW` and no `OPENING`
(src/robot_cleaner/scene/model/residential/environment.py:51-95), while the
openings data model speaks of "an opening's members and panes"
(docs/simulation/scene/features/openings/data-models.md:86) - the opening *is*
the assembly there.
Fix options:
1. **Window = the assembly (Domain), Opening = the aperture (structural hole and
   its reveal), Glazing = the glass-and-carrier system.** Then strip "the frame,
   the sill, ... the opening panel" from the Opening definition and fix the two
   `Distinct from` lines to say "the aperture the window sits in".
2. Keep Opening as the assembly and demote Window to a synonym of it (not
   recommended: "window" is the trade word and the unit a job counts, so the
   Domain entry must be the assembly).
Recommendation: option 1. It keeps the trade word on the thing a cleaner
counts, and it leaves "glazing" as the material/subdivision concept its feature
already models. Then add one sentence to each entry that names the boundary
member ("the frame belongs to the window, not to the opening").
Confidence: high

---

### GLOS-2 · The ban list matches one surface form, so banned plurals and verbs pass

Class: OPEN
Where: scripts/development/checks/docs/check_dont_say.py:172, scripts/development/checks/docs/check_dont_say_ref.md:128
Claim: "The word is also a verb ... a verb that shares its spelling is that word
on the page. The alignment pass either sharpens the row or the sentence takes
another verb. `Record every call.` fails."
Problem: `_prose_pattern` requires a non-word character after the phrase, so
only the exact singular/imperative form can match. Plurals ("stages",
"objects", "sites") and third-person verbs ("records", "commands") are
invisible. The reference file shows "Record every call." failing but never shows
"It records every call.", which passes. Governed prose already relies on that
gap: "the two scene stages a scene passes through" and "telescopic stages inside
the mast" both contain a bare banned term, and both pass, as does every "it
records ..." sentence.
Evidence: ran the checker's own `scan_text` on both forms:
`"stages a scene passes through" -> []` while `"the stage a scene passes
through" -> ['stage']`; `"The simulation loop records each step." -> []` while
`"Record each step." -> ['record']`. Real misses: docs/simulation/architecture.md:4-5
and :73 ("two scene stages"), docs/hardware/mechanism.md:22 and :157
("telescopic stages", a third sense of stage the glossary does not define),
docs/glossary.md:655 ("records each step"), docs/evaluation/architecture.md:61.
Fix options:
1. Add the inflected forms to the rows that matter (`stage / stages`,
   `object / objects`, `record / records`, `site / sites`). The rule already
   allows this - the `surface` row lists `surfaced` and `surfacing` - and it
   keeps "inflections are listed, not guessed" true.
2. Widen `_prose_pattern` to accept a trailing `s`/`es`, and rewrite the ref
   section to say every listed form and its plural are banned.
Recommendation: option 1 for `stage`, `object`, `record`, `site`, and `command`,
because option 2 makes "a command" and "commands" both banned but also makes
"records" (the storage noun in "stored records") banned, which the row list
would then have to carve out by hand. Whichever is chosen, add the
"It records every call." example to the ref so the gap is either closed or
recorded.
Confidence: high

---

### GLOS-3 · The `In code:` check is a substring search over all of `src/`

Class: OPEN
Where: scripts/development/checks/docs/check_glossary.py:99
Claim: "Every `In code:` reference names something the source carries today."
Problem: the check strips a dotted prefix, drops `()`, and then searches for the
bare word anywhere in the concatenated source, and it silently skips any
backticked reference containing a space. So a loop counter satisfies a claimed
field, and a reference it cannot parse is not a failure. Four of the defects
below (GLOS-5, GLOS-6, GLOS-10, and the unbackticked pointer in GLOS-7) survive
because of this. It also cannot check the claim that matters: that the named
symbol means what the entry says.
Evidence: `check_glossary.py:107` (`if " " in reference: continue`) and
`:116-117` (`removesuffix("()").split(".")[-1]` then `re.search`). Concretely:
`step_index` matches only local loop variables
(simulation/genesis/robot/locomotion/motion.py:388); `leaf_width_m` matches only
local variables (simulation/environment/residential/generation/site/extensions.py:503);
the reference `simulation_seed: int` is skipped by the space guard;
`docs/glossary.md:801` has no backticks at all, so it is not an `In code:` line.
Fix options:
1. Require a declaration: in the file(s) the cell names, match `class <Symbol>`,
   `def <symbol>`, or `^\s+<field>\s*:`; fail when the cell names no file.
2. Keep the word search but make a space in a backticked reference an error, and
   add a `leftover_*` list for the cells that legitimately name no symbol ("no
   single type").
Recommendation: option 1. Most cells already name a module; resolving the symbol
in that module turns these four defects into failures and makes the check mean
what its docstring says.
Confidence: high

---

### GLOS-4 · The job record is said to carry "whether it counts", which the owning data model forbids

Class: OPEN
Where: docs/glossary.md:1591
Claim: "One durable row per job attempt (`#job-attempt`): how it ended, why, and
whether it counts towards a success rate. It is the accounting row, not the
trace: it says whether the attempt counted ..."
Problem: two canonical documents say the opposite, and the code agrees with
them. The job-records data model lists the field but its own invariant says "No
stored result decides eligibility ... a job stored result cannot add, remove, or
relabel one"; the policy-qualification data model says its counted-job-attempt
is "the only definition of the counted job attempts". The `JobEvaluation` type
has no `counted` field. So seven documents assert a fact that the owner's own
single-home rule assigns elsewhere.
Evidence: src/robot_cleaner/evaluation/evidence/policy_evidence.py:454-461
(`outcome`, `job_id`, `terminal_event`, `reason_codes` only);
docs/evaluation/features/job-records/data-models.md:20 (field) and :101-103
(invariant); docs/evaluation/features/policy-qualification/data-models.md:9-11.
Same claim at docs/evaluation/architecture.md:97,
docs/evaluation/features/job-records/README.md:11,
docs/evaluation/features/job-records/contract.md:11,
docs/general-architecture/data-models.md:91, docs/policy/data.md:44.
Fix options:
1. **Eligibility stays with the counted job attempt.** Delete `counted` from the
   job-record field table and rewrite the prose that says the row answers it.
2. Give the job record a `counted` answer and delete the invariant.
Recommendation: option 1, which is what the code, the invariant, and the
policy-qualification document already implement. Glossary replacement:
"How it ended and why. It is the accounting row, not the trace: it points at the
trace that shows what happened, and whether the attempt counts is decided by the
counted job attempt, not by this row." Then drop the `counted` row at
docs/evaluation/features/job-records/data-models.md:20.
Confidence: high

---

### GLOS-5 · "Step index" names a field that does not exist

Class: BUG
Where: docs/glossary.md:1658
Claim: "`In code:` the `step_index` field on step-scoped records, and
`sequence_id`."
Problem: no record carries `step_index`. Every occurrence in `src/` is a local
loop variable in the Genesis adapter. The current carrier of the monotonic
counter is `sequence_id` on `RawTraceRecord` and on `ObservationJoinKey`. As
written the entry sends a reader to a field they will never find.
Evidence: `rg -n "step_index" src/robot_cleaner` returns nine hits, all
`for step_index in range(...)` in
simulation/genesis/{environment/review/spawn_qualification.py,
robot/manipulation/motion.py, robot/locomotion/motion.py}. `sequence_id` is the
step counter at src/robot_cleaner/evaluation/evidence/trace.py:30 and
:evaluation/evidence/truth.py:19, and the job-records data model already calls it
"monotonic step index" (docs/evaluation/features/job-records/data-models.md:31).
Fix:
old:
```
`In code:` the `step_index` field on step-scoped records, and `sequence_id`.
```
new:
```
`In code:` the `sequence_id` field on `RawTraceRecord` and on
`ObservationJoinKey`.
```
Confidence: high

---

### GLOS-6 · "Terrain height map" points at a digest, not the height field

Class: BUG
Where: docs/glossary.md:673
Claim: "The single scene-wide height field the whole job site rests on. ...
`In code:` `terrain_heightmap_digest`."
Problem: a digest is the identity of the map, not the map. The field the
definition describes is `HeightFieldTerrain`, with origin, sample spacing,
vertical scale, and `height_samples`; the glossary sends the reader to a 64-hex
string instead.
Evidence: src/robot_cleaner/scene/model/residential/environment.py:131
(`class HeightFieldTerrain`, `height_at_m`); the digest appears only as a
manifest/evidence identity
(src/robot_cleaner/simulation/genesis/environment/loading.py:126,
src/robot_cleaner/evaluation/evidence/environment_qualification.py:94). The
terrain data model names the map `HeightFieldTerrain` and says "the digest of
this data model is the manifest's terrain identity"
(docs/simulation/scene/features/terrain/data-models.md:18-20).
Fix:
old: `` `In code:` `terrain_heightmap_digest`. ``
new:
```
`In code:` `HeightFieldTerrain`; its identity in the manifest is
`terrain_heightmap_digest`.
```
Confidence: high

---

### GLOS-7 · "Frontage grade" mixes an angle with a height difference and a request with a realisation

Class: BUG
Where: docs/glossary.md:794
Claim: "The height difference between the road datum and the house pad across
the frontage. Positive grade means the house sits above the road. ...
In code: `frontage_grade_deg`."
Problem: two errors in four lines. (1) A grade is an angle; the definition gives
it in metres, while the field is in degrees and the realised rise is a different
field in metres. (2) `frontage_grade_deg` is the *requested* band: the terrain
model caps the realised rise at `1.5 m` and records it as
`frontage_target_rise_m`, and its invariant says "the requested grade and the
realised macro grade are separate fields and neither is derived from the other".
So the definition describes the realised quantity and points at the requested
one. The `In code:` line also lacks backticks, which is why GLOS-3 never checked
it.
Evidence: src/robot_cleaner/scene/model/residential/environment.py:184-190
(comment: "Requested signed terrain-severity band ... the resulting signed macro
grade separately from this request"); field `frontage_grade_deg` at :188 and
`frontage_target_rise_m` at :190;
docs/simulation/scene/features/terrain/data-models.md:45-47, :59;
docs/simulation/scene/features/terrain/requirements.md:17 (`-30` to `+30`
degrees requested, realised difference never above `1.5 m`).
Fix:
old:
```
#### Frontage grade

The height difference between the road datum and the house pad across the
frontage. Positive grade means the house sits above the road. It decides
approach, access, and stability, and it is the job site relationship Irish
houses vary most.

In code: `frontage_grade_deg`.
```
new:
```
#### Frontage grade

The slope of the frontage between the road datum and the house pad, requested as
an angle in degrees and realised as a rise in metres, capped at `1.5 m`.
Positive grade means the house sits above the road. It decides approach, access,
and stability, and it is the job site relationship Irish houses vary most.

`In code:` `frontage_grade_deg` is the request and `frontage_target_rise_m` is
the realised rise.
```
Confidence: high

---

### GLOS-8 · The Enums section claims a home it does not have

Class: OPEN
Where: docs/glossary.md:47, docs/glossary.md:429
Claim: "**Enums** are the closed value sets. They live together under Enums,
each with the module that owns it." / "Each set below is closed and owned by one
module."
Problem: the code has 104 `StrEnum`/`Enum` classes. This section lists nine sets.
Fifty-four are named in some `data-models.md`, and 19 of the 20
`data-models.md` files have their own `## Enums` section - which the structure
rule requires
(docs/docs-conventions.md:353). So the claim "they live together under Enums" is
false, and the reader cannot tell which enums this file owns. The selection is
also inconsistent: `CommandRejectionReason` and `StabilityReason` are here, but
`NavigationRejectionReason` is not; `ProviderFailureReason` is here, but
`InvocationStatus` is not; `EventName` is cited in an entry but not listed.
Evidence: counted from `rg "class \w+\((StrEnum|Enum|IntEnum)\)" src/robot_cleaner`
(104 classes, 54 named in a `data-models.md`, 16 named in the glossary); the
nine headings are docs/glossary.md:432, 449, 464, 478, 491, 511, 531, 545, 558.
Concrete omissions that a reader will meet: `NavigationRejectionReason`,
`JobOutcome`, `AuthorizationOutcome`, `PaneCleanability`, `SceneObjectKind`,
`WaterSupplyMode`, all documented in feature data models.
Fix options:
1. **Narrow the rule**: "the sets below are the ones whose values a reader has to
   interpret in domain language; every other closed set is owned by the
   producing feature's `data-models.md`." Add the rule for what qualifies
   (reason codes, run state, origins - i.e. values that replace a sentence).
2. Move all 104 sets here. Rejected: it breaks one fact, one home, and would
   double every enum against the producer's data model.
Recommendation: option 1, and then add `NavigationRejectionReason` (a third
rejection-reason set beside the two already listed) so the stated rule is
applied evenly.
Confidence: high

---

### GLOS-9 · The Don't-say escapes name words the glossary never defines, one of them explicitly "not a term yet"

Class: OPEN
Where: docs/glossary.md:1859, docs/glossary.md:1840, docs/glossary.md:1874
Claim: "| layout | job site topology, scene arrangement, or the named structure |"
and "## Proposed additions — Names still under decision. Nothing here is a term
yet ... - **job site topology** — ..."
Problem: the table's escape hatch is supposed to be the file's own qualified
terms ("The qualified forms are the Domain and Internal terms of this file, so
the file already contains the escape", docs/docs-conventions.md:36-38; the same
rule is restated at glossary:119-121). Several escapes are not terms at all, and
the sharpest is `job site topology`: the table requires it as the replacement for
a banned word while the same file says it is not a term yet. The others are
undefined in the file: `run state`, `mounting surface`, `road surface`,
`world frame`, `instruction grounding`, `artifact reference`,
`model-backed prediction`, `scene arrangement`.
Evidence: docs/glossary.md:1877-1879 (Proposed additions). The term is already
used as if settled in docs/simulation/scene/architecture.md:16 and :44, and the
code carries `ResidentialSiteTopology`. `run state` is used in governed prose in
two different senses: docs/policy/architecture.md:195 (the runtime's state at the
start of an inference chunk) and
docs/evaluation/features/policy-qualification/todo.md:8 (the status of a
qualification run: published/void/aborted). `mounting surface` exists only inside
another entry's `Distinct from` clause (:1113); `road surface` appears nowhere
else in the file.
Fix options:
1. Settle `job site topology` now: move it out of Proposed additions into
   Internal, with the definition already drafted there, and delete the Proposed
   additions section's only row.
2. Keep it undecided and change the `layout` row to an existing term
   ("job site arrangement" is not one either; "the named structure" alone would
   work).
Then, for the rest: add entries for `run state` (or drop it from the `state`
row and say "workflow state, channel state, or the physical mode"), `mounting
surface`, `world frame`, and `model-backed prediction`; or delete them from the
Say cells. Do not leave a banned-word replacement that a reader cannot look up.
Recommendation: option 1 for `job site topology` (it is already load-bearing in
three documents and in code), and replace `run state` with "the physical mode,
the workflow state, or the qualification run status" so the two current uses are
told apart.
Confidence: high

---

### GLOS-10 · `leaf_width_m` is a local variable, so "Opening panel" points at no name

Class: BUG
Where: docs/glossary.md:846
Claim: "`In code:` `open_leaf`, `closed_leaf`, `leaf_width_m`."
Problem: `open_leaf` and `closed_leaf` are real fields (on the three
`*MotionGeometry` dataclasses), but `leaf_width_m` is computed inside three
different functions and stored nowhere. A reader looking for the opening panel's
width finds no field. (This is also the evidence for GLOS-3: the check passes
because the string exists.)
Evidence: rg shows `leaf_width_m` only as a local at
simulation/environment/residential/generation/site/extensions.py:503,
.../site/frontage_layout.py:461, and
.../architecture/openings.py:712. The declared fields are at
src/robot_cleaner/scene/geometry/operable_windows.py:61-82.
Fix:
old: "`In code:` `open_leaf`, `closed_leaf`, `leaf_width_m`."
new: "`In code:` `open_leaf` and `closed_leaf` on the motion-geometry records;
the leaf width is derived from the opening."
Confidence: high

---

### GLOS-11 · Coined names used across the docs and inside glossary definitions have no entry

Class: OPEN
Where: docs/glossary.md:1551
Claim: "A named condition of the property that makes a job harder by
constraining a route, a cleaning base, or a pass."
Problem: `cleaning base`, `stay region`, `no-go region`, and `spawn candidate`
are load-bearing coined names: they appear in requirements, data models, step
contracts, and in the glossary's own definitions, yet none is in the glossary.
The glossary is supposed to be the only place such a name is coined, and a
reader who follows a link into it finds nothing. `Spawn admission` is defined
("one candidate robot spawn pose") without the `spawn candidate` it admits.
Evidence: `cleaning base` in the Job-complication definition (:1551, :1557) and
in docs/simulation/scene/features/interior-dressing/requirements.md:21, :43;
`stay region` / `no-go region` in
docs/policy/features/navigation/requirements.md:29-30, :69 and
docs/policy/architecture.md:135-138; `spawn candidate` in
docs/simulation/steps/io-contracts.md:33 and docs/simulation/steps/02-loading.md.
None appears as a heading in `docs/glossary.md`.
Fix options:
1. Add four short entries under Internal/Policy (stay region, no-go region,
   cleaning base) and one under Internal/Scene and simulation (spawn candidate),
   with `In code:` absent until the names land.
2. Declare them private to the navigation feature and reword the glossary's
   Job-complication definition to avoid `cleaning base` ("a route or a cleaning
   position").
Recommendation: option 1 for `stay region`, `no-go region`, and `cleaning base`
(they are used in acceptance prose a cleaner-adjacent reader meets) and option 1
for `spawn candidate` (it is a step input the reader must be able to look up).
Confidence: high

---

### GLOS-12 · "Elevation" carries three senses, and only two of them are named

Class: OPEN
Where: docs/glossary.md:813, docs/glossary.md:819
Claim: "Front elevation — The face of the house that meets the street ...
Distinct from: ... mast elevation (the angle of the mast above horizontal)."
Problem: `elevation` means (1) a building face, (2) the mast angle, (3) a height
in metres. The file coins only "front elevation" and "rear elevation", while the
openings data model uses a third face ("the front, rear, or side elevation") and
the terrain and development documents use it for height ("`1.5 m` of
elevation", `frontage_elevation_cap_m`). "mast elevation" appears only inside a
`Distinct from` clause, never as a term, though it is an actuator id and a
command field.
Evidence: docs/simulation/scene/features/openings/data-models.md:13
(`facade_id` = "the front, rear, or side elevation"); the Don't-say row permits
only "front elevation, or rear elevation" (:1831); docs/hardware/mechanism.md:22
calls the same axis "Elevation" and "mast pitch" in one row;
`ActuatorId.MAST_ELEVATION` and `MastPositionCommand.elevation_rad`
(src/robot_cleaner/simulation/environment/contracts.py:12,
contracts/control/commands.py:34); `frontage_elevation_cap_m`
(scene/model/residential/environment.py:193); "`30` degrees within `1.5 m` of
elevation" (docs/development-context.md:91).
Fix options:
1. Add entries: **Side elevation** (the third face), **Mast elevation** (the
   angle; or decide that "mast pitch" is the term and `MAST_ELEVATION` is a
   rename), and use "rise" or "height" for the metres sense in prose.
2. Broaden the `facade` Say cell to "front, rear, or side elevation" and leave
   the other senses as ordinary English.
Recommendation: option 1. The third face is already in a data model, and the
mast axis is a control degree of freedom, so neither is ordinary English.
Confidence: medium

---

### GLOS-13 · One enum is both "Window status" and the pane status

Class: OPEN
Where: docs/glossary.md:464
Claim: "### Window status — The status of one window inside a job, as a person
reads it on a checklist. ... `In code:` `PaneJobStatus`, `contracts/jobs/job.py`."
Problem: the same type is the pane's status as well as the window's, and the
glossary coins only the window one. The job summary stores
`pane_statuses: dict[str, PaneJobStatus]` and
`window_statuses: dict[str, PaneJobStatus]`, and the window status is *derived*
from the pane statuses by a six-step rule. So there are two concepts with one
name in code and one term in the glossary, and the entry's heading says "window"
while its `In code:` note says `Pane...`.
Evidence: src/robot_cleaner/contracts/jobs/job.py:87-88;
src/robot_cleaner/orchestration/jobs/sequencing.py:23;
docs/policy/features/window-order/data-models.md:49-50 and the derivation
invariant at :87-94. Enum values themselves match (verified member by member).
Fix options:
1. Rename the heading to **Pane status** (the value the code stores), and add a
   **Window status** entry describing the derived roll-up, linking to the
   derivation rule instead of repeating it.
2. Keep the heading and add a "Pane status" entry, accepting that two headings
   list the same seven values.
Recommendation: option 1. It matches the type name, gives the derived concept
its own word, and keeps the values in one place (the `Distinct from` line of the
new Window status entry points at Pane status).
Confidence: high

---

### GLOS-14 · "Episode trace" is called hash-chained, which its data model cannot express

Class: OPEN
Where: docs/glossary.md:1468
Claim: "The append-only trace of one episode, kept as locked hash-chained entries
and replayable to the same digests."
Problem: `RawTraceRecord` has `identity`, `sequence_id`, `simulation_time_s`, and
five content references. Nothing links one entry to the hash of the previous
one; `RawTrace.digest` is one sha256 over the whole trace. So "hash-chained" is
either a claim about a property nobody can check (content references are hashes,
but nothing chains them) or an unimplemented design. Four other documents repeat
the claim, and no `todo.md` row owns it.
Evidence: src/robot_cleaner/evaluation/evidence/trace.py:24-36 (`RawTraceRecord`
fields) and :77-85 (`digest` over the whole model);
docs/evaluation/features/job-records/requirements.md:17;
docs/evaluation/features/job-records/README.md:12;
docs/evaluation/architecture.md:94; the owning data model says only
"append-only ... replayable to the same digests"
(docs/evaluation/features/job-records/data-models.md:24-25).
Fix options:
1. Drop "hash-chained" here and in the four other places, and say "append-only,
   content-addressed, and replayable to the same digest" - which the data model
   supports today.
2. Add `previous_digest` to `RawTraceRecord` in the job-records data model, add
   the invariant, and leave the prose alone.
Recommendation: option 1 unless tamper evidence is a requirement; if it is,
option 2 plus a row in docs/evaluation/todo.md (or the job-records todo), so the
claim and the shape move together.
Confidence: medium

---

### GLOS-15 · "Scene manifest" points at a file reference, not the typed request it defines

Class: OPEN
Where: docs/glossary.md:591
Claim: "The typed request that selects one scene and everything needed to
reproduce it: seed, profile, generator revision, asset catalogue revision,
terrain, simulator backend revision, sensor rig, robot revision, and job
revision. ... `In code:` `EnvironmentArtifactBundle.neutral_manifest`."
Problem: `neutral_manifest` is an `ArtifactReference` - an id, a location, and a
sha256 - so the pointer proves that a file is named, not that the typed request
exists. The described fields (seed, profile, revisions) live on
`EnvironmentFactoryRequest` + `EnvironmentRevisionBundle`, which the loading
stage's `io-contracts` names as its input. A reader following the note finds
three strings, not a manifest.
Evidence: src/robot_cleaner/simulation/environment/factory.py:38-45
(`ArtifactReference`), :59 (`neutral_manifest: ArtifactReference`), :77-88
(`EnvironmentRevisionBundle` with the eight revisions the entry lists), :92-104
(`EnvironmentFactoryRequest` with `simulation_seed`, `artifacts`, `revisions`);
docs/simulation/steps/io-contracts.md:12 names `EnvironmentFactoryRequest` as the
loading-stage input.
Fix options:
1. Define the manifest as the recorded document (which is what step 01 writes)
   and keep the pointer, adding that it is addressed as an `ArtifactReference`.
2. Define it as the typed request and point at `EnvironmentFactoryRequest`, with
   a `Distinct from` line that separates it from the manifest file.
Recommendation: option 1. The field list in the entry describes the file's
content, the file is what travels with the OpenUSD stage, and the request is a
different term (the loading stage's input).
Confidence: medium
