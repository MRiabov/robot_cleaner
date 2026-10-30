# Abandoned July 2026 Pull Request Triage

- Status: eight pull requests closed without merge on 2026-10-30
- Owner: Maksym Riabov
- Archived refs: `archive/2026-07/*` tags, listed under
  [Archived refs](#archived-refs)

Between 2026-07-18 and 2026-07-27 eight pull requests were produced by agents
working toward a goal, not from a plan. Each records a real search, and the
failed result is worth more than the code that produced it. This document says
what each attempt did, why none was merged, and which findings were carried
forward. Closing a pull request destroys nothing: the branches remain on
`origin` and every tip is tagged.

## Why none was merged

- **Nothing was checked.** `.github/workflows/ci.yml` has run on
  `pull_request` since 2026-07-11. All eight show only the GitGuardian check.
  The "758 passed" and "737 passed" counts in their descriptions are local
  `pytest tests/general` runs made by the branch that wrote them.
- **Every one conflicted.** `main` moved 146 to 328 commits past their merge
  points, and 4 to 43 files per attempt no longer exist on `main`.
- **The robot they measured no longer exists.** Five attempts were tuned against
  the placeholder robot that [M3-R1](p0-genesis-robot-mobility.md) replaced:
  fixed visual wheels, speed written to the free base, mast endpoints assigned
  directly. The
  [Milestone 5 gate](../../software/implementation-plan.md#milestone-5-autonomous-pane-cleaning)
  now refuses that trajectory by name, and `p0_robot.urdf` on `main` carries
  collidable continuous wheels.
- **Their contact and collision code is Genesis-only.**
  [Simulation ADR 03](../../simulation/ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend)
  replaces the simulator, so Genesis contact tuning and Genesis collision
  preparation do not survive the migration.

A pull request had to pass all four to be mergeable. None did: 225 passed only
the first.

## What each attempt did

| Pull request | Branch | Attempted | Why it was closed |
| --- | --- | --- | --- |
| 233 | `feature/m5-window-cleaning-ground-floor` | Whole-window cleaning to a ground-floor pass: mounted clearance, pane coverage measured from confirmed strokes, top-frame pass | Closed. Its own description reports the second floor at 9 of 32 strokes, wind unplumbed, and a target carrying no soil. 15.1k lines, 146 commits behind, on the replaced robot |
| 232 | `feature/m5-multi-setup-coverage` | The ground-floor pass and the withdrawal of an elevated-base approach | Closed. It is an ancestor of 233, so 233 contains it. Nothing is lost |
| 206 | `feature/m5-soiling-removal` | Soil removed only where a confirmed stroke treats it: film cells, adhered soil per scrub cycle, an additional-cleaning request | Closed as a superseded lineage. Three files exist nowhere else; see [Salvage](#salvage) |
| 204 | `feature/m5-measured-coverage` | Top-first whole-window planning against exact window geometry | Closed. Superseded by 232 and 233. Its own draft records that the first floor never cleaned |
| 176 | `feature/m5-review-renderer` | The first evaluation of the layered window pane, which found compression at 0.0334 m against a 0.020 m limit | Closed. Its renderer was rebuilt; the failure it found is kept as a finding |
| 211 | `fix/watertight-runtime-colliders` | Watertight OBJ collision meshes for imported assets, 870 and 1134 triangles | Closed. Genesis-only, and MuJoCo takes convex hulls, so the repair is not on the migration path |
| 217 | `feature/m8-runtime-qualification` | Corpus execution, exact-scene render, and context-mode comparison for scene qualification | Closed. `main` already carries `simulation/evaluation/corpus_execution.py` and `procedural_review.py`, and the tracker owns delivery |
| 225 | `fix/residential-scene-single-terrain` | One final terrain path for residential generation, net -134 production lines | Closed. It is the only attempt that passed CI, and it rewrites the Genesis terrain builder that the migration replaces. Reopened as a todo entry |

## Findings worth keeping

These are properties of the problem, not of the code. Each is cheap to carry
and expensive to rediscover.

- **A measured removal ratio must be derived from confirmed strokes.** The
  metric returned the plan's own number for 33 strokes and for zero strokes.
  Restating the plan is the failure mode to test for first.
- **Point stamping under-counts a sweep.** Waypoints 250 mm apart against a
  120 mm brush scored a perfect run at 0.497 until consecutive samples were
  joined into swept segments.
- **Credit belongs to strokes that hold it.** Counting every accepted contact
  against a glass-only region scored 0.180 on a run whose waypoints were all
  observed.
- **Sweeping upward beats sweeping downward.** Extending the mast under load
  closed a 163 mm unswept band at the bottom of each band, and removing the
  band change removed the drift source, because drift accrued during
  mast-extended transits: 12 of 33 strokes to 37 of 37.
- **Yaw foreshortening was over-credited.** The worst stroke centreline gave
  0.843 where the worst credited point gives 0.783, worth about 2 percent at
  the edge.
- **Decoration entered the clearance gate.** 74 boxes that the simulator never
  collides with were tested against the mounted assembly, and `world_bounds()`
  is an axis-aligned box, so a 34 degree roof fascia inflated 1.72 m downward
  and its box floor swallowed the head at a real 1.7 m clearance.
- **The two storeys fail in opposite directions.** The ground floor fails by
  never reaching compression. At 3.8 m of extension the upper floor fails
  because compression exceeds the bound, as the mast sags into the glass. A
  fix tuned to one storey pushes the other the wrong way.
- **Nothing computed a reach limit.** The upper window swept 9 of 32 strokes
  and reported a contact fault instead of refusing the window. The missing
  piece is a feasibility gate derived from the robot's own reach and cantilever,
  which no attempt contained.

## Salvage

Two pieces are worth porting, and neither is worth porting now: M5 waits on
motion-backed reruns on the new simulator, and the scene generation decision
waits on its terrain builder. Both are recorded in [the
ledger](../../todo/README.md).

- From 233, the simulator-neutral part only: `policy/cleaning/base_standoff.py`,
  `policy/cleaning/mounted_clearance.py`, `policy/cleaning/window_coverage.py`,
  and the cleaning contracts. That is about 3k lines of geometric policy that
  takes measured mast and tool pose from the contracts, not from the simulator.
  The other 12k lines are scene wiring, review rendering, and Genesis contact
  tuning.
- From 206, three files that exist in no other branch:
  `simulation/evaluation/soiling_progress.py`, plus
  `tests/general/policy/test_window_additional_cleaning.py` and
  `tests/general/simulation/test_soiling_progress.py`. They hold the
  once-per-stroke and once-per-scrub-cycle debit rule.

## Archived refs

| Tag | Branch | Tip |
| --- | --- | --- |
| `archive/2026-07/pr-233-m5-ground-floor` | `feature/m5-window-cleaning-ground-floor` | `72bb15a4` |
| `archive/2026-07/pr-232-m5-multi-setup` | `feature/m5-multi-setup-coverage` | `a0d93ba3` |
| `archive/2026-07/pr-225-single-terrain` | `fix/residential-scene-single-terrain` | `47b86e40` |
| `archive/2026-07/pr-217-m8-qualification` | `feature/m8-runtime-qualification` | `a294d1fb` |
| `archive/2026-07/pr-211-watertight-colliders` | `fix/watertight-runtime-colliders` | `5298171f` |
| `archive/2026-07/pr-206-soiling-removal` | `feature/m5-soiling-removal` | `5751bada` |
| `archive/2026-07/pr-204-measured-coverage` | `feature/m5-measured-coverage` | `984957b6` |
| `archive/2026-07/pr-176-review-renderer` | `feature/m5-review-renderer` | `969add1f` |

Read one with `git log --oneline archive/2026-07/pr-233-m5-ground-floor` and
`git show archive/2026-07/pr-233-m5-ground-floor:<path>`. A tag outlives the
branch, so the branches may be deleted once nobody needs to push to them.
