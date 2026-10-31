# Scene: the residential content nested epic

Scope: `docs/simulation/scene/` (architecture, ADR, the ten `features/*`
documents), the `ENV-001`–`ENV-013` requirements they implement, and the
coverage and population contracts the scene generator is acceptance-checked
against.

Checked against `src/robot_cleaner/simulation/environment/residential/`,
`src/robot_cleaner/scene/`, `src/robot_cleaner/evaluation/data/`,
`src/robot_cleaner/simulation/evaluation/`, `tests/environment_generation/`,
`scripts/environment/`, and `config/procedural-environments/`.

Three things were measured rather than read, and the counts below are
reproducible from a clean worktree:

- the 1,000-entry plan at
  `config/procedural-environments/m8-synthesis-plan-v1.json`, generated once
  through `ResidentialSceneGenerator` and `SceneValidator` (239 s);
- `derive_synthesis_strata()` over that plan, which is the function the
  coverage report and the corpus report both count;
- `sample_frontage_grade_deg()` over the four seed blocks in
  `config/procedural-environments/m8-population-plan-v1.json`.

## Status

Parked for owner iteration. The generator produces output defects beyond the
ones listed here, so none of these findings closes by a document change, and the
corpus must not be called accepted until the owner has iterated on it. `SC-2`'s
failing seed and its missing clean control are reproduced defects inside that
work.

## Findings

- SC-1 — scene/prd.md ENV-011 (with `m8-population-plan-v1.json`)
- SC-2 — scene/prd.md ENV-012 (with `m8-final-coverage-v1.json`)
- SC-3 — scene/synthesis.py `derive_synthesis_strata` (ENV-006, ENV-012)
- SC-4 — scene/features/terrain requirements.md (with ENV-005, ENV-011, ENV-013)
- SC-5 — scene/features/street-base ADR 02 + data-models.md
- SC-6 — scene/architecture.md "Flow" step 14 and the review contracts
- SC-7 — scene/features/openings/ADR 03 and glazing/ADR 03
- SC-8 — scene/features/openings requirements.md `25 %` cap and `ResidentialPaneSoiling`

---

## SC-1 · scene/prd.md ENV-011 (with `m8-population-plan-v1.json`): the reserved qualification sets cannot fill the quotas they must fill

**The claim.** `ENV-011` requires that "each validation set and each fresh
qualification suite shall hold at least 100 unique completion-eligible job
manifests and at least 20 eligible attempts in every mandatory job condition
quota". `docs/glossary.md` §"Job condition quota" makes the quota list
concrete: a quota "is declared with the qualification suite" and `In code:
ENV_012_STRATUM_MINIMA, mandatory_stratum_counts, derive_synthesis_strata()`.
`ENV_012_STRATUM_MINIMA`
(`src/robot_cleaner/evaluation/data/synthesis_corpus.py`) declares 21 quotas,
including `positive-grade-27-through-30-degrees: 20`.
`audit_population_catalog` (`simulation/evaluation/corpus_analysis.py:539`)
enforces "≥ 20" for every one of them on the VALIDATION and
FUTURE_QUALIFICATION splits.

**The objection.** The only reserved population that exists,
`config/procedural-environments/m8-population-plan-v1.json`, is four seed
blocks: DEVELOPMENT 100, VALIDATION 500, FUTURE_QUALIFICATION 500, CHALLENGE
100. Frontage grade is drawn per seed (`sample_frontage_grade_deg`, a
zero-centred Gaussian of σ = 10° truncated at ±30°, then rounded). Over those
exact blocks the draw is:

| Split | seeds | grade 1–5° | 5–15° | 15–30° | 27–30° |
| --- | ---: | ---: | ---: | ---: | ---: |
| DEVELOPMENT | 100 | 25 | 58 | 12 | 0 |
| VALIDATION | 500 | 156 | 239 | 62 | **4** |
| FUTURE_QUALIFICATION | 500 | 174 | 224 | 68 | **2** |
| CHALLENGE | 100 | 25 | 50 | 15 | 0 |

The 27–30° quota needs 20 and the two suites that `ENV-011` constrains hold 4
and 2. The band is 2.3 % of the generator's distribution, so a 500-seed block
cannot fill a 20-per-quota requirement by construction; it needs roughly 870
seeds, or deliberate steering that the plan does not do. Two further
consequences follow. First, the same block cannot be both "≥ 100 eligible"
and "≥ 20 in every quota" for every quota unless allocation is designed, not
sampled — and nothing in the plan, the generator, or
`derive_synthesis_strata()` steers a single stratum. Second, "every mandatory
job condition quota" is declared three different ways: `ENV-011` names 18
conditions, the code's binding list has 21 keys, and
`config/procedural-environments/m8-final-coverage-v1.json` declares 56
categorical minima plus 28 continuous bins and 8 pair minima. There is no
single quota set a reviewer can point at.

**Alternatives.**

- A: quotas are *targets the reservation must be constructed against*: add a
  preregistered allocation step that assigns seeds to (settlement × grade band
  × water) cells before any scene is generated, and make
  `m8-population-plan-v1.json` carry the cell it is filling, so 500 seeds can
  hold 20 steep ones without a lucky draw.
- B: quotas are *reported marginals, not minima*: keep the seed blocks, report
  the achieved counts, and change `ENV-011` to "≥ 100 eligible jobs and a
  published per-quota count that is not zero" — the 90 % bar is then
  conditioned on whatever the set contains.
- C: keep the minima and shrink the tail: drop `positive-grade-27-30` (a
  sub-band of the 15–30 band the PRD actually names) and keep the 18 PRD
  conditions as the only mandatory list.

**Question for the owner.** Which of A, B, C — or "keep it" (the 12—2 steep
scenes are fine because the PRD only names three bands)?

**If answered A.** `docs/prd.md` ENV-011 gains the allocation rule, the
glossary's "declared with the qualification suite" gains the cell definition,
and `m8-population-plan-v1.json` becomes a cell plan; the code change is in the
reservation builder, not in `derive_synthesis_strata`.

---

## SC-2 · scene/prd.md ENV-012 (with `m8-final-coverage-v1.json`): two of the corpus's own minima cannot be met, and one of them cannot be met by any generator revision

**The claim.** `ENV-012` requires "exactly 1,000 valid and materially distinct
residential scenes from 1,000 fixed seeds, without replacement, retry, or
post-result filtering. All 1,000 shall compile, load, reset, step … The set
shall meet its declared per-quota minima".

**The objection.** Two independent failures, and they have different answers.

1. **The clean-control minimum is unsatisfiable.** `m8-final-coverage-v1.json`
   declares `soiling:CLEAN_CONTROL: 20`; `audit_population_catalog` additionally
   fails any validation/qualification/challenge split with
   `clean-control-missing`. But `compile_window_soiling` is called
   unconditionally (`generation/site/generation.py:1004`) and always assigns one
   window per soiling class, `ADHERED_SPOT` included. No seed produces
   `pane_soiling == ()`, so `soiling:CLEAN_CONTROL` is 0 of 1,000 by
   construction. The corpus is invalid before a single scene is inspected, and
   no generator bug fix can change it: the decision that created it is
   "every scene carries all four soiling classes".
2. **The exact-1,000 clause is currently false.** Ordinal 467 of the checked-in
   plan (seed 100467, `tralee-multi-glazed-bungalow`) fails generation with
   `INVALID_GARDEN_PLACEMENT` on `('access.side-passage.protrusion',
   'garden.side-access')`, reproduced in a fresh process. The corpus is 999/1000
   and `SynthesisCorpusReport.neutral_stage_complete` is False. This one *is* a
   generator defect and should be repaired at the source, but it shows the plan
   has never been consumed end to end: a single preregistered seed that no one
   has run is enough to void the set.

**Alternatives.**

- A: soiling becomes a seeded per-scene condition (some scenes clean, some with
  one class, some with several), so the clean control exists by construction
  and the corpus minima mean something.
- B: clean controls move out of the corpus: delete `soiling:CLEAN_CONTROL` and
  the population audit's `clean-control-missing` check, and reserve clean
  scenes in a separate soiling evaluation set.
- C: keep every scene soiled and change `ENV-012`/the coverage spec to say so —
  the "clean control" then is only ever the unsoiled *panes* inside a soiled
  scene, and the coverage bucket is renamed accordingly.

**Question for the owner.** A, B, or C for the clean control?

**If answered A.** `openings` ADR 03 and requirements gain the "seeded, may be
clean" rule; `soiling.py` gains the per-scene class selection;
`m8-final-coverage-v1.json` keeps its 20 and becomes reachable.

---

## SC-3 · scene/synthesis.py `derive_synthesis_strata` (ENV-006, ENV-012): eight of the twenty-one corpus quotas are satisfied by nearly every scene, so the coverage report is not evidence

**The claim.** `ENV-006`: "Every claimed scene condition shall be derived from
the compiled geometry, the relationships, the materials, the task status, and
reviewed assets. A requested profile name or a self-declared tag without
matching geometry shall not count." `ENV-012` publishes "condition counts" as
proof that the corpus covers the product's conditions.

**The objection.** `derive_synthesis_strata()`
(`simulation/environment/residential/synthesis.py:120`) derives strata from
(a) whether *any object anywhere in the scene* has a material, and (b) whether
*any* traversable garden region exists. Measured over the 999 scenes that
generate:

| Declared quota | minimum | achieved |
| --- | ---: | ---: |
| `settlement-property-form` | 100 | 999 (any topology) |
| `concrete-asphalt` | 100 | 999 (the `house.main` floor is `CONCRETE`) |
| `grass` | 100 | 999 (the front lawn) |
| `rock-irregular-obstructed-terrain` | 100 | 999 (the `site.kerb` and path pavers are `STONE`; the rear ground is always `MUD_RISK`) |
| `rear-access` | 200 | 999 (any traversable region behind the house) |
| `narrow-access` | 100 | 999 (any traversable region ≤ 1.0 m in one span) |
| `raised-or-terraced-frontage` | 100 | 999 (any `STEP`, and every non-zero grade) |
| `target-height` | 100 | 986 |

Eight of twenty-one minima are met by 98.7–100 % of scenes, including all three
terrain-material quotas. A job site with no rock, no irregular ground and no
obstruction counts as "rock-irregular-obstructed-terrain" because it has a stone
kerb and a rear ground labelled `MUD_RISK`; a job site whose backyard cannot be
entered counts as "rear-access" because it has a rear lawn; every scene counts
as "narrow-access". These are the
exact counts that `ENV-012` publishes as "condition counts", so the document's
proof that the corpus is not carried by easy jobs is a proof that the scenes
contain concrete, grass and stone.

The same defect appears one layer down: the pane denominator is selected from
tags, not geometry. `compile_o3_pane_surfaces` and `select_cleanable_panes`
filter on `"cleanable" in item.tags`, `"complex-glazing" not in item.tags`,
`"non-target" not in item.tags` (`generation/site/panes.py:37-45`), while
`openings/requirements.md` says "A pane is never selected from a tag or a legacy
reachability flag alone". A pane can be geometrically cleanable and excluded by
a tag, or vice versa, and no audit compares the two.

**Alternatives.**

- A: derive each stratum from the *task-relevant* geometry it names: the
  material of the region the robot's route crosses, a rear route that is
  `executable`, a passage whose measured clear width is ≤ the chassis width,
  target panes from `pane_surfaces` rather than tags.
- B: keep the cheap derivation but stop counting it as coverage — delete the
  vacuous quotas from the corpus minima and report them as informational
  counts.
- C: keep the quotas and add a negative control: every quota must also be
  demonstrated absent in at least one scene of the corpus.

**Question for the owner.** A, B, or C?

**If answered A.** `derive_synthesis_strata()` and `panes.py` change together;
`ENV-012`'s "condition counts" becomes a claim about routes and materials the
job uses; the coverage config's minima stay where they are.

---

## SC-4 · scene/features/terrain requirements.md (with ENV-005, ENV-011, ENV-013): the three "house-to-road grade" bands are measured on the requested angle, and the realised grade never exceeds ~8.5°

**The claim.** `ENV-011` requires quota coverage of "positive house-to-road grade
in three bands (`1` to `5`, over `5` to `15`, and over `15` to `30` degrees)";
`ENV-005` requires "near-level through `30`-degree house-to-road grades with
raised house pads and coherent slope, step, terrace, and retaining
transitions". `terrain/requirements.md` records "the realised house-to-road
difference never exceeds `1.5 m`".

**The objection.** The cap and the band cannot both be true over the frontage
runs the generator produces. `_bind_frontage_datums` clamps the rise to
`min(|tan(grade) × run|, 1.5 m)`; for every scene whose requested grade is over
15°, the realised rise is exactly 1.5 m, and the run is the road centre to the
house pad — the front setback (`6.8`–`8.0 m`, four choices) plus kerb, verge,
footpath and half the road, every one of which is positive. The measured runs
are 10.5–13.0 m and the measured realised grades are **6.6–8.3°** over the 80
such scenes inspected. The cap itself bounds the grade at `atan(1.5 / 10) ≈
8.5°`. No scene in the plan realises a house-to-road grade above ~8.5°, so the
"over 15 to 30" band — and the 27–30 sub-band used by the quota audit — is
asserted from `frontage_grade_deg`, which is a *request*.
`terrain/data-models.md` even states the separation as an invariant ("the
requested grade and the realised macro grade are separate fields and neither is
derived from the other"), and then the quota is derived from the requested one.

Two smaller errors in the same derivation: `derive_synthesis_strata()` bands
`abs(scene.terrain_profile.frontage_grade_deg)`, so a house pad 1.5 m *below*
the road counts as "positive grade"; and `sample_frontage_grade_deg` draws an
angle from a Gaussian of σ = 10°, while `ENV-013` says the elevation offset is
sampled "from a versioned zero-centred truncated normal distribution of
`sigma = 0.5 m`". There is no `signed_house_offset` anywhere in the scene
model or the generator.

**Alternatives.**

- A: the quota becomes "realised access grade", measured on the explicit
  transition (the 2.6 m stair run *is* 30° at the cap) and named that way, with
  the house-to-road band reduced to what the cap permits.
- B: the cap applies only to `continuous-slope` / `slope-steps-landing`; a
  `terraces-retaining-stairs` frontage may exceed 1.5 m of rise, so a 30° house
  pad exists and the band is real.
- C: keep the cap and drop the >15° band from `ENV-005`/`ENV-011` as a stated
  scope cut: the P0 robot never meets a 30° frontage.

**Question for the owner.** A, B, or C?

**If answered A.** `ENV-005`, `ENV-011`, `terrain/requirements.md` and the
`positive-grade-*` strata all move to the realised/access-grade definition in
one change.

---

## SC-5 · scene/features/street-base ADR 02 + data-models.md: the street is two support authorities, the road's ADR premise is false, and no route ever reaches either

**The claim.** `street-base/ADR.md` 02: "The public road is drawn, never
collidable … leaving the property owner's lot onto the public road is refused
by the navigation contract, so a collidable road would only add solver cost",
and its open question asks whether a robot that reached it "would fall
through". `street-base/README.md` says the outcome is that "the robot arrives at
a plausible street, crosses a real kerb and footpath". `terrain/requirements.md`
says "Every ordinary single-valued elevation of the street … is a sample or a
region of that map" and refuses "supporting boxes"; `ENV-013` says the same.

**The objection.** The code splits the street into two kinds of ground:

- `site.road`, `terrain.driveway`, `site.driveway.crossing` are in
  `O1_TERRAIN_BOUND_SURFACE_IDS` (`simulation/openusd/street_base.py:32`) — they
  are painted into the one collidable height field, so the road *is* collidable.
  ADR 02's premise ("a collidable road would only add solver cost") is false;
  the road already costs nothing extra and a robot that reached it would not
  fall through, because the terrain spans the whole footprint. The open
  question is answering a scenario that cannot occur.
- `site.footpath`, `site.verge`, `site.kerb`, `site.drain.frontage` are **not**
  terrain-bound. They are separate `STATIC_COLLIDABLE` boxes
  (`generation/site/generation.py:290-345`) whose tops sit 0.06–0.16 m above the
  height map sample beneath them. That is the "supporting box" `ENV-013` and
  `terrain/requirements.md` refuse, and it means the footpath's elevation is not
  a region of the map: the map answers 0.0 m, the collider answers 0.15 m.

Nothing tests the split because nothing reaches it. `stay_region` is the lot
inset by 0.6 m and `no_go_regions` covers the street
(`scene/model/residential/topology.py:59-94`); spawns are sampled inside the
stay region with a street setback (`site/spawn_sampling.py`), and the front
route runs spawn → approach poses. So `site.kerb` and the kerb-crossing story
are unreachable collision geometry, in direct conflict with the epic's own rule
that a scene object collides only when the robot, the task, or a fault envelope
can reach it. The scene acceptance never drives the robot, so a scene passes
while the robot has never crossed a kerb — and today it cannot, because the
M3-R1 robot's wheels are fixed and visual-only.

**Alternatives.**

- A: the street is inside the task region: spawn on the road, let the terrain
  carry the road collision, make the kerb a height-field step the robot must
  climb, and make "crosses the kerb" a driven acceptance test.
- B: the street is scenery: mark `site.footpath`, `site.verge`, `site.kerb`
  and `site.drain.frontage` `KINEMATIC_VISUAL`, delete the "crosses a real kerb
  and footpath" outcome, and make ADR 02's statement true rather than
  aspirational.
- C: keep the street collidable and reachable in principle, but require every
  hardscape region to be a terrain region (paint the footpath into the map,
  keep only the kerb as explicit joined geometry, per
  `terrain/requirements.md`).

**Question for the owner.** A, B, or C?

**If answered A.** `ENV-002`, `street-base` requirements/README, the occupancy
of `O1_TERRAIN_BOUND_SURFACE_IDS`, `stay_region`/`no_go_regions`, and one E2E
test that drives over the kerb all change together.

---

## SC-6 · scene/architecture.md "Flow" step 14 and the review contracts: ENV-010's second fresh reader exists in no contract, and "renderer-neutral" evidence accepts only Genesis cameras

**The claim.** `scene/architecture.md` closes with: "A review is of created
geometry … A change to a relevant content or renderer revision invalidates the
earlier review, and each scene-object family and the final portfolio need a
second reader." `ENV-010` says the same ("every batch of scene objects and the
final portfolio need a second review by a fresh reader or a person"). The
architecture also says the review verdict contracts "are renderer-neutral"
(line 19).

**The objection.** The digest binding is implemented; the second reader is not,
and the neutrality is false.

- The only review artifact for the corpus is `M8VisualReviewSubmission`
  (`evaluation/evidence/environment_qualification.py:485`), which carries one
  `reviewer_id` and a list of decisions. `M8VisualReviewClosure` copies that one
  id. No field, check, or test requires a second, distinct reviewer, and
  `minimum_reviews_per_bucket` counts *units*, not readers
  (`corpus_analysis.py:330`). "A second review by a fresh reader" is therefore
  a sentence with no artifact behind it: nothing in the acceptance can fail
  because the second reader is the first reader.
- `RuntimeReviewEvidence` (`simulation/genesis/environment/review/contracts.py`)
  rejects every evidence kind except `GENESIS_CAMERA`
  (`P3_NON_RUNTIME_REVIEW_EVIDENCE`). Under
  [simulation ADR 03](../../../docs/simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend),
  Genesis is frozen and MuJoCo is the P0 backend. When scenes are reviewed
  through MuJoCo there is no admissible evidence kind, so `ENV-010` cannot be
  recorded at all. Calling these contracts renderer-neutral when the enum has
  exactly one accepted value is the kind of claim that lets a migration look
  complete while the review gate silently stops accepting anything.
- The looser corpus review path does not compensate: `M8VisualReviewDecision`
  binds a `render_manifest_digest` and nothing else, so "a diagram is never a
  review result" is enforced in the contract that is *not* wired to the
  portfolio closure.

**Alternatives.**

- A: make the second reader real: `M8VisualReviewSubmission` gains
  `reviewer_id` + `second_reviewer_id` (or a per-family review record with two
  independent ids and a disagreement policy), and `M8VisualReviewClosure`
  refuses equal ids.
- B: delete the second-reader clause from `ENV-010` and
  `scene/architecture.md`; one reviewer per family and per portfolio is the
  P0 standard.
- C: keep one reviewer but add a deterministic adversarial check (a second,
  differently seeded camera set and a re-render digest) so "fresh reader" means
  "fresh evidence", not "fresh person".

**Question for the owner.** A, B, or C — and, separately, is a MuJoCo camera an
admissible review source now or only after `MJ-4`?

**If answered A.** One review contract and its two call sites change; the
architecture sentence becomes enforceable. The evidence-kind fix is a second,
one-line change (`GENESIS_CAMERA` → a backend-neutral `SIMULATOR_CAMERA` plus a
recorded backend revision) and should be made before the MuJoCo rerun.

---

## SC-7 · scene/features/openings/ADR 03 and glazing/ADR 03: two features own the same decision — which panes are in the cleaning job

**The claim.** The epic is split into ten content families, each owning "its own
scene objects, requirements, data models, decisions, checks, and files"
(`features/README.md`). `openings` owns "one pane surface per pane, and the pane
soiling truth attached to it", including `PaneCleanability`
(`CLEANABLE | MANUAL | NON_TARGET`) and the rule that "the nominal integrated
house exposes at least two target windows and four cleanable panes".
`glazing` owns "the reachable pane surfaces", "decides what the brush can
reach", and `glazing/ADR.md` 03 decides that "a window containing an open
section is labelled `do-not-clean` and is removed from the cleaning target
set".

**The objection.** "Is this pane cleaned?" is one decision with two owners and
two mechanisms:

- `openings` represents it as `ResidentialPaneSurface.cleanability` and
  `MANUAL`/`NON_TARGET` values.
- `glazing` represents it as a tag (`"do-not-clean"`,
  `generation/architecture/operable_windows.py:245`; `"non-target"` for context
  glazing, `generation/site/generation.py:877`) and as a separate rule that
  removes a whole window because one section is open.
- The target set is then built from *tags*, not from either model
  (`generation/site/panes.py:37-45`), so the two representations can disagree
  silently. `audit_task_oracle` checks only one direction
  (`target_panes - cleanable`), so a pane that is `CLEANABLE` and excluded by a
  tag, or `NON_TARGET` and included by a tag, passes every current check.

The split also pushes a job-scope decision (`ENV-004`'s "expected manual panes")
into the glazing feature, which is supposed to own appearance and geometry, not
the denominator. That is the nesting failure: one requirement ("what the brush
can reach and what the job counts") appears in both requirement tables
(`openings` requirements 6–7, `glazing` requirements 10–11) with different
models, and `openings` requirement 7 forbids exactly the tag-based selection the
code uses.

**Alternatives.**

- A: merge `openings` and `glazing` into one `windows-and-glazing` feature whose
  data model has one `cleanability` field, with shaped/multi-plane forms as
  values rather than a second owner; delete the duplicate ADR.
- B: keep the split and move every cleanability/target decision to `openings`,
  leaving `glazing` to emit geometry plus a `pane_obstruction` fact that
  `openings` consumes; delete `glazing` ADR 03.
- C: keep both and add a validator invariant that `cleanability`, the
  target-set membership and the `do-not-clean` tag agree in both directions —
  the overlap stays, but it can fail loudly.

**Question for the owner.** A, B, or C?

**If answered A.** `features/README.md`, the two feature directories, the two
requirement tables and both ADR files collapse into one; the
`cleanability`-versus-tag audit disappears with the second model.

---

## SC-8 · scene/features/openings requirements.md `25 %` cap and `ResidentialPaneSoiling`: soiling declares an expected outcome that nothing reads

**The claim.** `openings/ADR.md` 03: "generated soiling records its seed, class,
severity, pane-local regions, expected extra passes, and scrub intent … Those
fields are kept out of any policy observation, and a region is capped at `25 %`
of the pane", with the reason "an unbounded region would authorise a cleaning
pass the mounted executor cannot perform". `ENV-007` says the generator
"supplies the inputs and the expected outcomes".

**The objection.** The `25 %` cap is per region, in a model that permits several
regions, and the cap does not gate a pass: `extra_pass_count` is what authorises
extra work, and it is `1` or `2` by class regardless of area. Measured, the
largest class (`HEAVY_FILM`) totals 13.5 % of a pane in five regions, so the cap
is never binding and never has been; the "Why" describes a constraint that the
field does not implement.

The larger problem is that the declared expected outcome has no consumer.
`extra_pass_count`, `extra_scrub_required` and `severity` are written by
`compile_window_soiling`, validated by `ResidentialPaneSoiling`, and then read
only by the corpus stratum counter and by tests. `removed_soiling_visual_ids`
and `removed_soiling_instance_ids` — the functions that would turn a completed
pass into "dirt removed" — are called only from
`tests/environment_generation/test_window_soiling.py`. No attempt record, no
episode trace, no cleaning evaluator and no qualification output compares the
policy's chosen number of passes with the generator's expected number. So
`ENV-007`'s "expected outcomes" for soiling exist as a field that can never be
wrong, and the `openings` out-of-scope line "soiling is appearance and the job
specification only" is the opposite of what the model says (the labels are
evaluator truth, and they are not in the job specification).

**Alternatives.**

- A: wire it: the cleaning evaluation compares expected extra passes and scrub
  against the attempt, so a policy that cleans a heavy film once is a measured
  failure, and the fields earn their place.
- B: shrink it: delete `extra_pass_count`, `extra_scrub_required` and
  `severity`; keep class, regions and seed as visual/appearance truth; drop the
  `25 %` cap and the extra-pass sentence from ADR 03.
- C: keep the fields but move the cap and the pass expectation to the cleaning
  feature, where the mounted executor's capability lives, and have the scene
  supply only the soiled region.

**Question for the owner.** A, B, or C?

**If answered A.** `evaluation/features/cleaning` gains the comparison, the
`openings` ADR keeps its fields, and the qualification record gains one expected
column; nothing in the scene changes.

---

## Surviving decisions

These were challenged and held; the absence of a finding above is deliberate.

- **Terrain ADR 02 (soft ground stays a semantic label).** Correct for P0: the
  alternative is a second ground body against `ENV-013`, and no measurement yet
  shows grass changes a support decision. The one thing to watch is that
  `derive_synthesis_strata` currently counts grass by the *material*, not the
  support answer, so "soft ground" never changes anything measurable — that is
  the coverage finding, not this decision.
- **Vegetation ADR 01 (one conservative box per shrub or hedge).** The right
  trade: a decimated foliage collider is expensive and unstable, and the
  alternative box-per-branch buys nothing the robot can use. Its open question
  is the real risk (a box that hides a passable gap), and it should be answered
  with the measured clear-width rule the side-passage requirement already
  states.
- **Vegetation ADR 02 (hedge cap inherits the wall datum).** Cheap, local, and
  it fixes a visible defect. No objection.
- **Imported-assets budgets (triangles, texture ceilings, 13–30 families,
  1 GiB).** Ceilings with a stated exception path and a measured trigger; they
  are the kind of number a reviewer should keep. The `300`-triangle and
  `900`-triangle tiers are plausible for a thousand-scene corpus.
- **Interior dressing (visual-only, seeded, behind the shell).** Justified by
  the cleaning-head camera at centimetres from the glass, and it is correctly
  excluded from pane truth and collision. The cost is real but bounded and the
  alternative (a pasted image) is a review failure.
- **house-structure ADR 01 (`300 mm` wall everywhere).** Defensible as a local
  implementation choice for the four supported forms; the Irish terrace question
  in its own open question is the only real consequence, and no current
  acceptance depends on the reveal being true for a 450 mm brick wall. Not worth
  a finding unless the terrace form is meant to be a business claim.
- **Terrain ADR 01 (frontage run snaps to the `0.25 m` grid in the compiler).**
  The reason is sound (an adapter-side repair would move geometry after the job
  specification is derived) and the adjustment is recorded. The open question
  about short steep runs is already the sharper half of the grade finding.

## Documents and code that disagree (not findings)

- `AGENTS.md` names `docs/simulation/scene/README.md` as the authoritative M8
  delivery tracker; that file is nine lines and contains no tracker state.
- `docs/simulation/scene/features/street-base/README.md` says street base "never
  owns a ground body of its own: every element here is a region of the terrain
  height map or an explicit member joined to it"; the footpath, verge, kerb and
  drain are separate collidable boxes (the street-base finding).
- `openings/requirements.md` says a pane "is never selected from a tag"; the
  pane denominator is selected by tag (the coverage finding).
- `scene/architecture.md` says the review verdict contracts are renderer
  neutral; the evidence kind accepts only `GENESIS_CAMERA` (the review finding).
- `features/openings/requirements.md` (out of scope) says soiling is "appearance
  and the job specification only"; the model says evaluator truth, and the job
  specification does not carry it (the soiling finding).
- The scene architecture's neighbourhood section (five neighbours per side, a
  public green or one row opposite, child seeds, `KINEMATIC_VISUAL`) is
  implemented and tested (`site/neighbourhood.py`,
  `tests/environment_generation/test_residential_neighbourhood_context.py`) but
  is owned by no feature: no requirement row, no data model for the child-seed
  rule, and no acceptance test in any `testing.md`. It is the one content family
  that the ten-feature split does not cover, and `ENV-010`'s "every distinct
  visible assembly family" therefore has a family with no review owner.
