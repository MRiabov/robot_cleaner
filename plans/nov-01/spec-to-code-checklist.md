# Specification-to-code checklist

Status (2026-11-02): frozen snapshot, branch
`implement-proper-deterministic-cleaning` at `11867ef8`, plus the component mass
model (hardware ADR 18), after the third merge
of `origin/main` (`dc9c7475`, including the numeric-derivation layer
`93ee362d`), the outrigger stance derivation, the mount-height decision
(hardware ADR 16), and the tilt-sensor decision (hardware ADR 17, `ROB-007`).
Earlier phases recorded here: the second merge (`e8111d19`, including
`6737a5ef`), the documentation consistency pass, the manual-verification
additions, and the P0 mass decision (the packaging study's `21.8 kg` plus tank).
Derived by reading each commit's diff and then checking the named symbol, file,
or test in the tree. Commit messages were not trusted as evidence.

This file stops at `58b074bf`. It is kept as the record of the 2026-11-02 pass.
[Part 2](../nov-03/spec-to-code-checklist-2.md) continues it from that commit,
carries every decision documented since, and is the live checklist at
`8668d02c` (2026-11-03): the mast guardrail, the brush-pose and camera-pointing
decisions, the mast-lead push, and the stale documents the code has outrun.
Read part 2 for the current open state.

This is not acceptance. A `CODE` row means the change landed; step 8 acceptance
is still a recorded pass over each face of a multi-face window from that face's
working position, watched by the owner
([manual verification](../../docs/policy/features/cleaning/manual-verification.md)).

## How to read this

| Mark | Meaning |
| --- | --- |
| `CODE+TEST` | The behaviour exists and a covering test exists and passed on this branch. |
| `CODE` | The behaviour exists, but no test covers it directly. |
| `PARTIAL` | Code exists and one clause of the same decision is still missing. |
| `DOC` | The decision is committed and no code acknowledges it. |
| `DEFERRED` | The decision is committed and the owner has deferred it; it is not a gap and it does not gate the static pass. |
| `DRIFT` | A document claims behaviour or a named test that the tree does not contain. |

A `DOC` row is not a defect by itself: the repository rule says a specification
change is reviewed before implementation. A `DRIFT` row is a defect in one of
the two directions and must be fixed before the branch can claim the decision.

## What the branch actually changed

The feature branch carries 51 commits before the first merge: eight with code,
forty-three documentation only. The two merges add main's hardware ADR 15, the
Tralee scene fix, and the bare-band rename; none is part of this branch's
implementation. After the first merge the branch adds five documentation
commits: the merge record, the reconciliation pass, and the three
manual-verification changes. The eight code commits are:

| Commit | Change | Covering test | State |
| --- | --- | --- | --- |
| `1e4a80aa` | Mast stroke envelope per elevation, wired into the executor and the reachable floor/head search | `test_reach_envelope.py` (7 tests) | `CODE+TEST`, with the curve drift below |
| `b0e1572a` | `preview_window_cleaning.py`, a brush-first animation of the plan | none (manual script) | `CODE`, manual only |
| `2ba47681` | `halt_motion` no longer releases the chassis weld | none directly; runtime lifecycle tests exercise halts, not the weld | `CODE` |
| `eefcc5f4` | Sequential mast mass centre at `4.5 kg`, `MastMassCase` reduced to `LIGHT`/`DESIGN` | `test_the_mast_mass_centre_is_the_first_moment_of_its_sections` | `CODE+TEST` |
| `4d694a18` | Section masses rescaled to the URDF proportion and the envelope table recomputed | `test_reach_envelope.py`, stability policy tests | `CODE+TEST` |
| `b4e33230` | One semantic extension spent from the tip section down, in spawn and control paths | `test_mast_extension_sections.py`, `test_the_mast_spends_the_tip_section_before_the_section_below_it` | `CODE+TEST` |
| `b4bc5b36` | Convex tuft bed on a quarter cylinder; press on engaged tips; reachable head | `test_brush_bed.py`, `test_the_brush_tips_lie_on_the_quarter_cylinder` | `CODE+TEST` for geometry; executor press is untested |
| `f4b89827` | Working position moved to navigation; stand-off search against reach and clearance | `test_working_position.py` (3 tests) | `CODE+TEST` for reach/clearance; no margin |

The forty-two documentation commits are the decisions and questions below.
`3dcd7fac` also added the docs-first rule to `AGENTS.md`: implementation follows
an owner-reviewed specification change.

Verification run on this branch: `uv run --locked pytest -q` over
`tests/general/simulation/hardware_definition`,
`tests/general/runtime/features/stability/test_stability_policy.py`,
`tests/mujoco/policy/features/navigation/test_working_position.py`, and
`tests/mujoco/simulation/mujoco/test_backend.py` — `70 passed in 19.97s` on the
merged tree.

## Cleaning specification

| Decision or claim | State | Evidence or gap |
| --- | --- | --- |
| [ADR 03](../../docs/policy/features/cleaning/ADR.md#03-the-executor-measures-the-engaged-tips-not-the-brush-centre), pre-amendment: correct on the engaged tips, not the brush centre | `CODE` | `_reach_waypoint` presses until `engaged_tip_count() > 0` and closes on `contact_center_world_frame` (`cleaning.py:372-406`). |
| ADR 03 amendment: credit coverage from the carrier pose and the gap it held | `CODE` | `StrokeCreditRule.credited_segments` joins neighbouring accepted in-band waypoints at the carrier point with the engaged width, and `credited_pane_coverage_ratio` clips each sweep to its planned stroke (`records.py`, `planning.py`). The engaged-tip count is kept for the carried predicate only. |
| [ADR 04](../../docs/policy/features/cleaning/ADR.md#04-the-water-path-orders-the-working-positions): water path orders regions across working positions | `DOC` | One window, one working position; no region precedence or position sequence exists. |
| [ADR 05](../../docs/policy/features/cleaning/ADR.md#05-the-region-partition-is-a-policy-decision-job-completion-is-the-whole-window): partition is policy, completion is the whole window | `DOC` | The plan still emits strokes for one rectangle set; no required/best-effort region model. |
| [ADR 06](../../docs/policy/features/cleaning/ADR.md#06-the-contact-bound-is-the-carriers-clearance-not-the-bristles-compression): contact bound is carrier clearance; result names its channels | `CODE` | `WindowCleaningExecutor._hold` closes on `brush_carrier_pose().closest_point_to_plane` and refuses a waypoint as `CARRIER_CLEARANCE_BOUND` below `minimum_carrier_clearance_m` (`executor.py`). The result carries `contact_input_source`, `pane_surface_source`, and `tool_pose_source`. The declared gap is not yet the achieved compression; see the plan's rung results. |
| [ADR 07](../../docs/policy/features/cleaning/ADR.md#07-the-job-counts-windows-and-a-window-face-is-the-unit-of-a-working-position): a window has faces; a face is the unit of a working position | `DOC` | No cleaning `WindowAssembly` model and no face layer; the scene's `WindowAssemblyInput` is a different contract, and `WindowTargetSet` is still one face-shaped target (`cleaning.py:133`). |
| Requirement 2: swath is the engaged width, `2√(2Rδ)` | `CODE+TEST` | The credit uses `BrushParameters.engaged_width_m` at the held compression, and the plan now draws its footprint from `design_swath_width_m` (`0.36 m`) and `design_swath_height_m` (`0.071 m` at the `0.005 m` design compression). The review scripts default to the same parameters; `plot_window_plan.py` emits `42` strokes at `0.876` planned glass coverage. |
| Requirement 8 and the carrier acceptance case | `PARTIAL` | `test_window_stroke_record.py` asserts every accepted waypoint's carrier gap is at or above the bound on a real MuJoCo stroke. No run yet holds the `0.002`–`0.020 m` band as measured tuft compression. |
| Acceptance: the pass completes from each face's working position | `DOC` | The named test is marked planned in `testing.md`; it does not exist. |
| Manual verification: the whole-window plan is drawn in the 3D scene, with the next five uncredited strokes brighter | `DOC` | The case is in `manual-verification.md`; `view_window_plan.py` and the `clean_window.py` viewer mode do not exist, so no plan is drawn. |
| Manual verification: a window the job does not skip completes from a position in front of it | `DOC` | The case is in `manual-verification.md`; no run has completed a window, and `clean_window.py` still aborts at the first waypoint. |
| `WindowAssembly`, `PausedPaneProgress` data models | `DOC` | Neither class exists. |
| `WindowCleaningResult` source labels and per-stroke fields | `CODE` | `records.py`: `WindowCleaningResult` with `strokes`, `reward_sequence`, `simulation_time_s`, and the three source labels; `WindowStrokeResult` and `WindowWaypointResult` per the data model. `contact_points` is gone. |
| Out of scope: splitting one face across positions | `DOC` | Scope decision only; one position is still the only path. |

## Navigation specification

| Decision or claim | State | Evidence or gap |
| --- | --- | --- |
| [ADR 03](../../docs/policy/features/navigation/ADR.md#03-the-working-position-is-derived-not-a-constant): accept a position only when stroke, clearance, and tipping margin hold | `PARTIAL` | `plan_working_position` checks permitted stroke and boom clearance (`working_position.py:46-118`). It does not consume a stability or tipping margin and does not name a refused condition. |
| [ADR 04](../../docs/policy/features/navigation/ADR.md#04-the-working-position-cost-is-a-lexicographic-order-not-a-weighted-score): feasible set, then worst-edge margin, then support/travel cost, then angle | `DOC` | The search minimises the reachable floor and breaks ties on the smallest stand-off. It has no feasible set, support cycle, travel cost, or angle band. |
| `ARM-005` and the `WorkingPosition` data model | `PARTIAL` / `CODE` | The model and fields are live; the requirement's third condition is not. |
| Testing: working position meets reach, clearance, and margin | `PARTIAL` | Three unit tests cover reach and sill clearance; the named E2E and margin case are absent. |

## Hardware and simulation specification

| Decision or claim | State | Evidence or gap |
| --- | --- | --- |
| [Hardware ADR 08](../../docs/hardware/ADR.md#08-full-stroke-is-available-only-at-the-top-of-the-working-elevation-band): full stroke from about `46°`, about `4.2 m` at the bottom; the packaging study's `21.8 kg` plus tank is the P0/P1 machine | `CODE` + `DRIFT` | `P0_MAST_STROKE_ENVELOPE` is `3.59 m` at `30°` and full only from `60°` (`reach_envelope.py:73-84`). The code table is derived from `config/stability/p0-feasibility-v1.json`, which carries the `10 kg` chassis; the owner chose the study on 2026-11-02. The code is the drift; the config and the curve must be corrected. |
| [Hardware ADR 11](../../docs/hardware/ADR.md#11-the-mast-extends-sequentially): sequential mast, `4.5 kg`, section first moments | `CODE+TEST` | `MastMassApproximation` and the URDF/config section masses; tests below. |
| [Hardware ADR 12](../../docs/hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face): convex tuft bed, tufts on the curved face and both flat sides | `CODE+TEST` | `BrushParameters` geometry and `_add_tuft_brush`; geometry and tip-placement tests. |
| [Hardware ADR 13](../../docs/hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge): per-edge `a = g·d/h` margin | `CODE+TEST` | `StabilityEvaluator` reports `available_acceleration_g`, `required_acceleration_g`, and `margin_g` for every hull edge, and refuses a pose below the `0.10 g` requirement (`runtime/features/stability/evaluator.py`). `test_hand_calculated_symmetric_fixture_matches_signed_edge_margin` and `test_the_front_edge_limits_a_pose_that_reaches_forward` cover the calculation and the limiting edge. |
| [Hardware ADR 14](../../docs/hardware/ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load): deployed outrigger locks and carries support load | `CODE+TEST` | Each leg carries an inactive joint equality, engaged when the deployment settles and released before retraction (`MuJoCoBackend.set_outrigger_lock`), so the servo's `120 N` ceiling no longer bounds the support. `test_a_deployed_outrigger_locks_under_a_support_load` holds the deployed extension within `2 mm` under a working mast load and reads the measured pad loads. |
| [Hardware ADR 15](../../docs/hardware/ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-working-elevation-band): elevation stop is structural at each end of the band | `CODE+TEST` | The URDF stops are `0.18` to `1.047 rad`, both joint limits are stiffened, and a contact pair on the trunnion meets a sphere on the boom at each end. `test_the_lower_elevation_stop_holds_against_an_upright_moment` holds the bottom within `0.05 rad` of `0.18` under `-200 N·m`; the existing top-stop test covers `1.047`. The entry, spawn, and policy poses now start at `0.18`. |
| [Simulation ADR 07](../../docs/simulation/hardware-definition/ADR.md#07-the-simulated-mast-spends-the-tip-section-first): the simulated mast spends the tip section first | `CODE+TEST` | `mast_extension_section_targets`, spawn/control paths, URDF order, and two tests. |
| [Simulation ADR 08](../../docs/simulation/hardware-definition/ADR.md#08-the-simulated-brush-is-a-convex-tuft-bed): convex bed, engaged centroid, engaged width reported | `CODE` | Each waypoint result reports `engaged_width_m` and `tuft_compression_m`; the press is the carrier bound, not the first tip. |
| [Simulation ADR 09](../../docs/simulation/hardware-definition/ADR.md#09-the-simulated-outrigger-locks-when-deployed): simulated outrigger locks at `0.24 m` | `CODE+TEST` | The lock is a joint equality on each `stabilizer_left`/`stabilizer_right` axis, activated above the interlock and released for retraction; the named test exists. The cleaning executor feeds the runtime the measured pad loads directly, and the declared `60 N` floor is gone. `_settle_base` now waits for the commanded preload pose as well as a still base, so the loads describe the pose the machine reached. |
| Brush data-model fields: `bed_arc_length_m`, `bed_chord_m`, `side_face_tufts`, `tuft_count`, `tuft_stiffness_n_m`, `tuft_damping_ratio` | `CODE` | Fields and derived properties on `BrushParameters`; `robot.py` builds the bed from them (commit `8970fb8a`). |
| Brush contact requirement: engaged width reported beside compression | `CODE` | Every waypoint result carries both; the rung-0 artifact reports them. |

## Stability, runtime, representation, evaluation

| Decision or claim | State | Evidence or gap |
| --- | --- | --- |
| `PHY-010`: `4.5 kg` design mast, `1.5 kg` reference, first-moment mass centre | `CODE+TEST` | `MastMassApproximation.center_offset_m`; `test_the_mast_mass_centre_is_the_first_moment_of_its_sections`. Product text and `MastMassCase`/config agree. |
| Stability ADR open questions: per-edge gate, brush reaction | `PARTIAL` | The per-edge gate is decided and implemented (step 9); the brush-reaction question remains open. |
| Runtime: a pause holds partial cleaning progress in memory | `PARTIAL` | `PaneCleaningWorkflow.completed_passes` survives the pause and resume re-enters at the next pass, but there is no `PausedPaneProgress`, no coverage-at-pause, no `next_pass_index`, and no job-summary field. |
| Policy architecture and perception: faces, named regions, depth per region, depth map only a producer | `DOC` | No face or region-depth representation beyond `WindowGeometry.panels` and `proud_of_glass_m`. |
| Evaluation: recompute coverage from the episode trace, not the policy's claim | `DEFERRED` | Owner decision, 2026-11-02: evaluation is per capability and custom to each policy evaluation, never a shared framework, and the cleaning evaluator is built with the cleaning capability when it is built. Nothing on this branch waits on the stacked `capability-evaluation` branch. The run's own record comes first (next-hours PR 3), so the data an evaluator would read exists before the evaluator does. |
| Window order: does the cost include station plans and support cycles? | `DOC` | Open question only; the order code is unchanged. |
| Preview animation and its documentation | `CODE` | `preview_window_cleaning.py` exists and writes a GIF/MP4; manual only. |
| Glossary, docs conventions, audit ledger, docs-first rule | `DOC` | Documentation only, no code claim. |

## Doc-versus-tree drift to resolve

These are the places where the branch currently makes a reader guess. Each is
either a doc fix or an implementation, and should be chosen deliberately.

1. **The stroke curve has two numbers, and the decision is made.** Hardware ADR
   08 and the reach study say full stroke from about `46°` and `4.2 m` at the
   bottom, on the packaging study's `21.8 kg` chassis plus tank. The code and
   the shipped `p0-feasibility-v1` say `60°` and `3.59 m`, on a `10 kg` chassis.
   The owner chose the packaging study on 2026-11-02; the code, the config, and
   the curve are the drift to fix. This is a major change: the stability gate,
   the reach envelope, the working position, and the executor all read it. See
   [the next-hours plan](../nov-02/next-hours.plan.md). **Resolved** by
   [hardware ADR 18](../../docs/hardware/ADR.md#18-one-component-list-carries-the-machines-mass):
   the machine is `22.773 kg`, the gate and the build read one component list,
   and the curve is `3.92 m` at `30°`, full from `55°`.
2. **Two testing documents name tests that do not exist**: the multi-position
   cleaning qualification test and the deployed-outrigger lock test. Either add
   the tests or mark them planned. **Resolved**: both are marked planned, and
   `file-trees.md` no longer names the absent `test_window_parking.py`.
3. **The contact bound is specified and unused.** `minimum_carrier_clearance_m`
   is validated but nothing reads it; `WindowCleaningResult` cannot say which
   contact channel bounded the press. **Resolved** in the executor (step 2).
4. **The coverage credit is still the old one.** ADR 03's amendment retires the
   engaged-tip centroid as the credit basis, but the executor still credits it.
   **Resolved** (step 4).
5. **The brush parameter set is narrower than its data model.** Six documented
   fields do not exist, and two values live as literals in `robot.py`.
   **Resolved**: they are parameters.
6. **The outrigger lock is specified twice and built nowhere.** ADR 14 and
   simulation ADR 09 agree. **Resolved** (step 12): each leg carries a joint
   equality that holds the deployed extension.
7. **Faces are specified and absent.** `WindowAssembly`, `WindowTargetSet` as a
   per-face target, and the face-scoped working position have no code.
8. **The plan's solver note is now partly stale.** `MastKinematics.solve`
   already clamps to the mechanism envelope, and the executor refuses an
   out-of-envelope pose. What remains true is the global re-seed
   (`initial=None` at `cleaning.py:415` and `440`), the unclamped
   `_joint_increment` addition, no yaw check in `MastStrokeEnvelope.permits`, and
   no per-waypoint record of the refusal.
9. **The elevation lower stop is required and not simulated.** Hardware ADR 15
   requires `0.18 rad`; the URDF and controller still allowed `0`. **Resolved**
   (step 13): the URDF and controller start at `0.18`, the reach envelope's
   joint-band check reads the same constant, the entry and spawn poses start at
   `0.18`, and a contact pair makes the lower end structural.
10. **`ROB-006` still budgets particles.** The PRD says a compliant volume and a
    particle budget; ADR 12, the simulation requirements, and the simulated
    brush say a tuft bed and a tuft budget. Changing a P0 requirement is an
    owner decision, not a docs cleanup.
11. **The plan view is specified and absent.** `manual-verification.md` names
    `view_window_plan.py` and a `clean_window.py` viewer mode; neither exists,
    so the plan is only in the 2D plot and the preview animation. **Resolved** in
    step 0b: `view_window_plan.py` draws the plan in the viewer's window and
    `clean_window.py --viewer` draws the same plan while the run credits it.
12. **The outrigger mount height pitches the machine.** ADR 16 sets the mount
    `50.4 mm` higher. **Resolved** (step 11): the URDF carries the raise, the
    support pose now holds `2.1 mm` rise and `0.54°` pitch, and the derivation
    asserts the built mount. Both numbers, and the `50.4 mm`, come from
    [the stance derivation](../../scripts/numeric-derivation/hardware/stability/derive.py).
13. **The machine cannot see its own tilt.** ADR 17 and `ROB-007` require a
    measured tilt. **Resolved** (step 10): `SensorId` names the two IMU channels,
    the chassis carries them, the snapshot and `SafetyInputs` carry the tilt and
    its sample time with `0.1 s` freshness, the gate reads it, and the
    kinematics calibration takes roll and pitch from the measurement. The
    single-pane workflow case supplies a fresh level tilt as its fixed scenario
    input and does not assess a stance.
14. **The declared support load hides the measured one.**
    `WindowCleaningExecutor.declared_support_load_n` floored the interlock at
    `60 N`. **Resolved** (step 12): the floor is gone and the runtime reads the
    measured pad loads, which the mount and the lock make sufficient at the
    preload pose.

## Documentation consistency pass (2026-11-02)

The merge made main's new elevation-stop decision ADR 15 and exposed
doc-versus-doc conflicts that predate it. These were fixed without changing a
product requirement:

- main's `11. The elevation stop...` is now `15`, and the link in
  `docs/hardware/mechanism.md` points at it; the branch's `11` to `14` are
  unchanged.
- coverage credit now says the carrier's pose and the gap it held everywhere:
  cleaning ADR 06, the cleaning requirements and README, the hardware mechanism,
  hardware ADR 12, and simulation ADR 08. The engaged centroid is only the
  localisation point.
- the elevation data model and architecture separate the current `0` to
  `1.047 rad` joint stop from the required `0.18` to `1.047 rad` travel, and
  name `0.26 rad` (`75` degrees) as mobility.
- the simulation brush test no longer says "500 particles"; it uses the tuft
  bed. The scene architecture says tuft bed instead of compliant volume.
- the multi-face acceptance, manual-verification case, development-plan step, and
  cleaning ADR resolved question now follow ADR 07 and the face scope.
- simulation ADR 04 is amended: elevation stays the independent coordinate; only
  the simulated actuator representation is open.

Still an owner decision, not a docs fix: the `ROB-006` particle wording, the
`0.18 rad` lower-stop implementation and spawn poses, and the two named tests
that do not exist.

## Rung 0 blockers, as the plan defines them

The plan's five blockers are the implementation checklist. All five are closed
in commits `8970fb8a` and `85a31d06`; rung 0 still fails, for the reasons in
[the rung results](cleaning-pass.plan.md#rung-results).

- [x] **1. Carrier-clearance press.** Replace the press-until-a-tuft-reports
      loop with the closest carrier clearance to the estimated pane surface,
      bounded by `minimum_carrier_clearance_m` and the accepted compression
      band. Keep the engaged set for credit only.
      Current: `_reach_waypoint` (`cleaning.py:372-406`).
- [x] **2. Per-stroke result.** Add the waypoints attempted and accepted, contact
      count, compression range, first refused waypoint, and the reward sequence
      per stroke. Current: one aggregate result and a flat `contact_points`
      tuple (`cleaning.py:249-267`, `325-370`).
- [x] **3. Per-stroke coverage credit.** Credit against the planned stroke's
      region, join only inside a stroke, never stamp an isolated point, and
      never join across a stroke boundary. Current:
      `swept_pane_coverage_ratio` (`planning.py:811-863`) still takes a flat
      tuple, joins any consecutive points within `0.30 m`, and stamps every
      point.
- [x] **4. Survivable refusal and local seeding.** Record a refused waypoint and
      continue the stroke; seed each waypoint from the previous solution; clamp
      the joint increment; include yaw in the envelope check. Current: refusal
      returns `False`, the stroke still counts as executed, and both solve calls
      pass `initial=None`.
- [x] **5. Effort channel and free-space baseline.** Add joint effort to the
      observation contract and record a baseline, so the residual can bound
      contact. Current: `SimulationRuntimeStateSnapshot` carries joint positions
      and limits, no effort (`simulation/models.py:68-92`).

The P0 mass and curve correction is a sixth prerequisite, outside the plan's
five: the owner chose the packaging study on 2026-11-02. It landed with the
component mass model (`22.773 kg` dry, ADR 18), so the config, the URDF, the
gate, and the stroke envelope now describe one machine. It changes the working
position and the reachable floor and head, so it stays ahead of every rung.

## Order of work

**Rule: every decision documented on this branch lands before the static pass
sweeps.** A rung measured on a machine that later changes is invalidated by the
change, so the work that changes the machine lands first, and the rungs run on
the finished machine. The step numbers are kept so other plans can refer to
them; the groups below are the order. Do not skip ahead within a group because
a later item is easier.

### Done

- [x] **0. Reconcile the drift above.** Fix or mark the named tests, and decide
      whether the six brush fields become parameters or leave the data model.
      The stroke curve is decided (the packaging study); it is corrected in 0c.
- [x] **0c. Correct the P0 mass and the stroke curve.** Done with
      [hardware ADR 18](../../docs/hardware/ADR.md#18-one-component-list-carries-the-machines-mass):
      `config/hardware/mass-components.json` is the one list, the build places
      it, `p0-feasibility-v1` reads it, the URDF's `10 kg` chassis is zero, and
      `P0_MAST_STROKE_ENVELOPE` is regenerated (`3.92 m` at `30°`, full from
      `55°`). The derivations' caches are refreshed and the stance derivation
      asserts the built mass instead of overwriting the chassis.
- [x] **1. Effort channel and baseline** (blocker 5). Without it the achieved gap
      is unknown and every later number is against a guess.
- [x] **2. Carrier-clearance bound** (blocker 1), replacing the tuft press.
- [x] **3. Per-stroke identity and reward sequence** (blocker 2).
- [x] **4. Per-stroke coverage credit** (blocker 3).
- [x] **5. Survivable refusal with local seeding** (blocker 4).

### 1. The machine and the review instrument, independent of the pass

None of these needs a credited stroke, and each changes the machine or the
scene a rung is measured on. They land before any rung is accepted, in any
order, and alongside step 6b.

- [x] **0b. Plan review instrument.** Draw the plan in the 3D scene and in the
      `clean_window.py` viewer, with the reward window brighter, and give the
      recording a view that shows the gap between the brush and the pane. Done:
      `view_window_plan.py` draws the run's plan through `plan_window_pass` and
      `plan_review_boxes`; `clean_window.py --viewer` draws the same boxes and
      drops each stroke out of the reward window as the run credits it; the
      plan-only view compiles its boxes into visual geom group `3`, so the
      viewer's Rendering panel shows and hides the plan; the recording's first
      view looks at the carrier along the pane's outward normal from the
      exterior side, so the bed and the pane it meets share one frame.
- [x] **9. Per-edge stability gate.** Replace the `20 N·m` margin with the
      per-edge `0.10 g` margin; keep `0.15 m` as its full-stroke form. Done:
      each bounding edge reports the acceleration it can absorb and its margin,
      `p0-feasibility-v1` carries `minimum_tipping_acceleration_g: 0.10`, and
      the reach curve's `0.15 m` clearance is unchanged.
- [x] **10. Measured chassis tilt** ([ADR 17](../../docs/hardware/ADR.md#17-the-machine-measures-its-own-tilt)).
      The sensor in the mechanism, the tilt and its freshness in the safety
      seam, the gate's gravity vector from the measurement, and the kinematics
      calibration reading the measurement instead of the simulator body matrix.
      It lands before the gate is trusted on a slope. Done: the chassis carries
      an accelerometer and gyroscope fused by a complementary filter, the
      snapshot carries the tilt and its sample time, `SafetyInputs` refuses
      `MISSING_TILT`, `STALE_TILT`, and `UNSAFE_TILT`, the stability gate reads
      the measurement, and `measure_mast_kinematics` takes roll and pitch from
      it.
- [x] **11. Outrigger mount height** ([ADR 16](../../docs/hardware/ADR.md#16-the-outrigger-mount-height-keeps-the-deployed-stance-still)).
      `50.4 mm`, derived: the support pose lands the pad on the ground instead
      of dragging it below the wheel plane. Done: the URDF legs sit at
      `0.0004 m`, the derivation asserts the built raise, and the built stance
      holds `2.1 mm` rise and `0.54°` pitch at the support pose.
- [x] **12. Outrigger lock.** A deployed leg locks and carries its own load; no
      measured-support oracle, and the `60 N` declared floor goes with it.
      Done: one joint equality per leg engaged above the interlock, released
      for retraction, with the measured pad loads read directly.
- [x] **13. Elevation lower stop.** The `0.18 rad` stop lands before the static
      pass. Done: the URDF, the controller bound, the reach envelope, the entry
      and spawn poses, and a lower contact stop all carry `0.18 rad`.
- [x] **14. Compression and brush design.** The `0.005 m` design compression,
      the held-compression swath, the `90` degree tuft bed, and `ROB-006`'s
      tuft budget. Done: `design_compression_m`, the two design-swath
      properties, the `90` degree carrier, and `maximum_tufts` (`40`) are
      parameters; the planner and review scripts read the design swath.
- [ ] **15. Faces and named regions.** ADR 05's partition and ADR 07's faces;
      the canted bay and the reposition between faces.

### 2. The press, until one stroke sweeps

- [ ] **6. Rung 0**: one stroke, plan cut with `--max-strokes 1`, recorded in
      `artifacts/` and as a row beside the plan. Run and recorded; the gate
      fails. The stroke is not credited, and on the first glass stroke the held
      gap gave at most `0.65 mm` of measured tuft compression against the
      `0.002`–`0.020 m` range. The cause is open; see step 6b.
- [ ] **6b. Close the gap between the declared and the measured compression.**
      Record which bodies touch during a stroke (carrier, tufts, lintel, frame,
      glass), and press the carrier square to the glass at a known gap to
      compare the declared and the measured depth. The fix belongs in the press
      or the measured gap, never in the planner's stroke geometry.

### 3. The rungs, on the finished machine

Every rung, rung 0 included, is rerun after groups 1 and 2 land; a rung run
before that is development evidence, not acceptance.

- [ ] **7. Rungs 1 to 3**, one run each: 2, 4, and 10 strokes.
- [ ] **8. Frame completion.** The frame, including the top pass, is part of P0
      pane completion; the acceptance and the manual-verification case name it.
- [ ] **16. Rung 4**: the whole static pass, the recording, and the
      `manual-verification.md` row. This is the last acceptance.

## What not to do yet

- Do not touch planner stroke geometry while a rung's strokes fail to sweep
  ([plan](cleaning-pass.plan.md#rules)).
- Do not raise a rung to make a lower one pass.
- Do not trade settle time, waypoint spacing, correction steps, or tick budget
  for wall time.
- Do not accept the static pass before the documented decisions land. Rungs 0 to
  3 are development; the static pass is the last acceptance
  ([the next-hours plan](../nov-02/next-hours.plan.md#the-static-pass-is-the-last-acceptance)).

The P0 mass question is resolved: the packaging study's `21.8 kg` chassis plus
its `10 kg` tank governs; the `10 kg` chassis is a P2/P3 target
([hardware ADR 08](../../docs/hardware/ADR.md#08-full-stroke-is-available-only-at-the-top-of-the-working-elevation-band)).
The code and the curve are the drift, not a decision.

## Owner decisions answered on 2026-11-02

| Question | Answer |
| --- | --- |
| Per-edge gate or `N·m` | The per-edge `0.10 g` gate before the static pass. `0.15 m` was the old clearance proxy, not a separate distance. |
| Outrigger lock or oracle | The lock; a deployed leg is locked, so there is no oracle. |
| Frame in P0 completion | Yes; glass alone is incomplete. |
| Water and rinse in P0 | Not modelled; the P0 pass is dry. |
| Swath compression | `0.005 m` design; credit the compression the pass holds. |
| Claim tolerance | Deferred with the measurement; not a blocker. |
| `ROB-006` | A `90` degree tuft bed and a tuft budget. |
| Elevation lower stop | Before the static pass. |
| Outrigger mount height | `50.4 mm` above the built geometry, derived, not the `52.7 mm` a hand formula gave. |
| Stance acceptance | Deploying the legs leaves the station where the wheels put it. The load split is not a stability input. |
| Equal preload per leg | Not required; the target is a stable stance, and the compression is sized to the gate's `50 N` minimum. |
| Leg lock and preload | Approved, for as long as the chassis does not move. |
| Reposition nudge | Dropped as de minimis; uneven ground refuses and the pane is skipped. |
| Folded outrigger clearance | P2: the pad level with the chassis underside, a fixed stop, `PHY-009`. |
| Chassis tilt | Measure it: `ROB-007`, a six-axis sensor, `0.1 s` freshness (ADR 17). |

## Recorded evidence on the branch

Rung 0 is recorded in [the rung results](cleaning-pass.plan.md#rung-results)
with a diagnostic run of the first glass stroke beside it. The older
`artifacts/verification/clean/window-cleaning.json` (2026-11-01, `38` strokes,
pane coverage `0.219`, worst compression `0.127 m`) predates the executor and is
evidence of the failure the plan describes, not of progress after it.

A new run must be recorded with the rung, seed, stand-off, plan, result, reward
sequence, wall and simulation time, and the recording, before the next rung
starts.

The component mass model is the branch's answer to drift row 1, the `10 kg`
chassis: the machine is `22.773 kg` dry with its base centre at `(-7, 0, -11) mm`
in the chassis frame with the legs deployed, `32.753 kg` at full tank, and the
gate, the mechanism, and the derivations read the same list. The stabilizer mass
is counted where the legs sit at the support pose, so the gate evaluates the
stance the machine is in.

The numeric derivations are the branch's evidence for numbers that are arithmetic
rather than measured. The outrigger stance derivation reports the pad's drop at
the support pose, the mount raise, and the stance as built and corrected; the
reach derivation reports the stroke table against the research document. Merging
main exposed three defects in that layer, all fixed: the reach derivation read a
`MastMassCase` member that does not exist, its comparison column held numbers the
document never states, and the stability audit cache was stale against the
parameter file it reads. The reach derivation now computes `3.92 m` at `30°`
against the document's `4.23 m`; the remaining `-0.31 m` is the tank centre the
document's table used and a trim the study draws with the legs stowed.
Recording that difference in the document is `HDL-2`; the shipped curve carries
the computed column, not the document's.
