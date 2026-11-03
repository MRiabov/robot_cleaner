# Specification-to-code checklist, part 2

Status (2026-11-03): branch `implement-proper-deterministic-cleaning` at
`ae2f6a3c`. This continues
[part 1](../nov-01/spec-to-code-checklist.md), which stops at `58b074bf`
(2026-11-02). Part 1's marks, closed drift rows, owner answers, and evidence
stay there; this file tracks only what is still open from it and every decision
documented since. Each row was checked against the named symbol, file, or test
in the tree, not against commit messages.

The marks are part 1's: `CODE+TEST`, `CODE`, `PARTIAL`, `DOC`, `DEFERRED`,
`DRIFT`. A `DOC` row waits for implementation after owner review; a `DRIFT` row
is a defect in one direction or the other.

## Where the order of work stands

Part 1's group 1 (the machine and the review instrument) is done except step
15. Group 2 and group 3 have not started acceptance.

- [ ] **6. Rung 0**: one stroke, recorded. Run before groups 1 and 2 landed;
      that run is development evidence only and must be repeated.
- [ ] **6b. Declared versus measured compression.** Part of the cause is now
      known (cleaning ADR 10: the head rested on the lintel, so the tufts peaked
      at `0.6 mm` while the carrier gap read `24.6 mm`). The wall-return fault
      lands the fix for that cause; whether the press seats on clear glass is
      still unmeasured. Cleaning ADR 13 (preload sized on the measured wobble)
      is the documented press below.
- [ ] **15. Faces and named regions.** See [Faces](#faces-regions-and-the-job-unit).
- [ ] **7. Rungs 1 to 3**, **8. Frame completion**, **16. Rung 4**: blocked on
      6 and 6b; every rung reruns on the finished machine.

## Decisions part 1 never tracked (2026-11-02)

These ADRs landed before part 1's last edit, but part 1 has no row for them.
They were found by listing every `### NN.` heading under `docs/**/ADR.md` and
matching each one against both checklists.

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Policy ADR 04](../../docs/policy/ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map): one predicate, `assess_window_face_workability`, returns `WORKABLE`/`SKIP`/`DEFERRED` on the estimated map | `DOC` | Neither the predicate nor `WindowFaceWorkability` exists. Step 15 territory. |
| [Window-order ADR 02](../../docs/policy/features/window-order/ADR.md#02-the-job-definition-carries-scene-intent-not-reachability): the job definition carries no reachability flag; `JobPane.reachable` is removed | `DRIFT` | `window_order/models.py:28` still declares `reachable: bool`, and `sequencing.py:41` skips on it. The scene's `PaneCleanability` still has `reachable` too (`simulation/scene/models.py:205`). |
| [Navigation ADR 05](../../docs/policy/features/navigation/ADR.md#05-a-working-position-requires-ground-that-carries-the-stance): feasible only on ground that carries the stance; no obstacle under a pad; slope inside the bound; per-edge margin at the pass's worst pose; stay/no-go as a filter | `DOC` | `WorkingPosition` has no limiting edge, margin, or stance slope (`working_position.py:34-43`). The search reads no support suitability, pad footprint, or no-go geometry. |
| [Cleaning ADR 08](../../docs/policy/features/cleaning/ADR.md#08-pane-coverage-credits-the-compression-the-pass-holds): `0.005 m` design compression; credit at the held compression | `CODE+TEST` | Part 1 step 14. |
| [Cleaning ADR 09](../../docs/policy/features/cleaning/ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort): every plastic member is a required frame region; `FRAME_REGION_UNREACHABLE` refuses the face; one `FrameRegionOutcome` per region | `CODE` + partial `TEST` | Region derivation is tested (`test_window_frame_regions.py`, 4 tests, including Georgian bars and the sill). `FrameRegionOutcome`, `frame_pass_complete`, `FRAME_TRANSOM`, and the `FRAME_REGION_UNREACHABLE` refusal have no test. |
| [Stability ADR 03](../../docs/runtime/features/stability/ADR.md#03-the-gate-reports-a-tipping-acceleration-per-support-edge): per-edge tipping acceleration, `0.10 g` | `CODE+TEST` | Same as hardware ADR 13, part 1 step 9. |
| [Simulation ADR 10](../../docs/simulation/hardware-definition/ADR.md#10-the-brush-owns-its-contact-stiffness): only the brush declares a contact pair; hard tuft contact; visible lattice follows the measured slide | `CODE+TEST` | `TUFT_CONTACT_SOLREF` and `priority=1` (`mujoco/robot.py:77`, `:604`); `test_scene_contact.py::test_the_brush_cannot_be_commanded_through_a_pane`. |

## Documented on another branch, not on this one

`spec-brush-pose-sensing` (2 commits, `3c86c38b`, `2df7e7a4`, 2026-11-03) is
not merged into this branch or into `main`. Its four ADRs are `DOC` until it
merges. Cleaning ADR 14 changes the contact bound that 6b and ADR 13 work on,
so merge it, or decide it waits, before starting 6b.

| Decision | State |
| --- | --- |
| Hardware ADR 20: the pose camera is on the base and looks up the mast | `DOC`, unmerged |
| Hardware ADR 21: a near-infrared pose marker at each section exit, plus a constellation on the head | `DOC`, unmerged |
| Hardware ADR 22: a marker is identified by its modulation frequency | `DOC`, unmerged |
| Cleaning ADR 14: the contact bound spends the measured deflection when the brush-pose channel is available, else the assumed term; the run names which | `DOC`, unmerged |

`capability-evaluation` also carries an ADR ("one predicate, two adapters").
Part 1 records it as `DEFERRED` by owner decision.

## Decisions documented since part 1

### Cleaning

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [ADR 10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side): a wall return is never touched; an edge member is swept by the brush's side | `CODE+TEST` (plan), `CODE` (executor) | `wall_returns.py`, `WindowGeometry.wall_returns`, `WindowWallReturn`; the executor stops the stroke on `WaypointRefusal.WALL_RETURN_CONTACT` (`executor.py:525`). Plan-side tests in `test_top_first_window_planner.py` and `test_window_frame_regions.py`. No test drives a head into a return and asserts the stroke fails. |
| ADR 10 consequence: frame credit is the union of footprints clipped to the member | `CODE` | Commit `ed0755f8`. No test names a side wipe on a member next to a return. |
| [ADR 11](../../docs/policy/features/cleaning/ADR.md#11-a-cleaning-pass-goes-down-or-across-up-is-a-return): a cleaning pass goes down or across; up is an uncredited return | `DRIFT` (recorded exception) | `planning.py:176` still sweeps each pane column upward. The ADR calls this out of spec until the extension can retract under load. That needs a mechanism change, and the order of work does not schedule one. |
| [ADR 12](../../docs/policy/features/cleaning/ADR.md#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it): a pass is judged on its area; `ON_PLAN` reports, it does not fail | `DRIFT` | `StrokeCreditRule` still appends `ON_PLAN` to the failed predicates when a waypoint's `in_plane_error_m` exceeds `credit_margin_m` (`records.py:147-152`). Requirement 8 now says "reported as the distance from the planned footprint rather than as a gate on a single point." |
| [ADR 13](../../docs/policy/features/cleaning/ADR.md#13-the-brush-is-preloaded-and-the-press-rides-out-the-wobble): preload above the measured wobble, below the carrier bound; the run reports held gap, wobble, swing | `DOC` | No wobble measurement, no press floor, and no wobble or swing field on the result. The executor's opening pose (`5e43cc06`) is explicitly "not a support preload" and is not this. |
| Requirement 14: no stroke touches a wall return | `CODE` | Same as ADR 10. |

### Faces, regions, and the job unit

Step 15 owns all of these. None has code: there is no `window_face_id`,
`SECOND_POSITION_REQUIRED`, required/best-effort region model,
`PausedPaneProgress`, or cleaning `WindowAssembly`. The only `WindowAssembly`
in the tree is the scene's `WindowAssemblyInput`.

| Decision | State |
| --- | --- |
| [Navigation ADR 06](../../docs/policy/features/navigation/ADR.md#06-a-window-face-is-the-unit-of-a-working-position): one working position per window face; the reposition between faces is a priced support cycle | `DOC` |
| [Window-order ADR 03](../../docs/policy/features/window-order/ADR.md#03-job-completion-is-the-whole-window-not-the-region-set): the policy partitions; completion is the required panes; `SECOND_POSITION_REQUIRED` skips at P0 | `DOC` |
| [Window-order ADR 04](../../docs/policy/features/window-order/ADR.md#04-the-job-counts-windows): `window_id`, `window_face_id`, `WindowTargetSet` per face | `DOC` |
| Cleaning ADR 04 (water path across positions), 05 (partition), 07 (faces) — carried from part 1 | `DOC` |
| Navigation ADR 03 tipping margin in the position search; ADR 04 lexicographic cost — carried from part 1 | `PARTIAL` / `DOC` |
| Runtime: `PausedPaneProgress`, coverage at pause, `next_pass_index` — carried from part 1 | `PARTIAL` |

### Runtime and control

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Runtime ADR 03](../../docs/runtime/ADR.md#03-human-and-autonomous-operators-drive-the-same-machine): human and autonomous operators drive the same machine; a mechanism limit lives below the authority | `CODE` | The lead limit sits in the MuJoCo adapter (`simulation/mujoco/models.py`), not in an operator path. No test sends the same command under two authorities and compares the answers. |
| [Runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine): commands answered against measured joints; bounded per-axis lead; blocked axis reported | `CODE+TEST` | `limit_mast_lead` and `MAST_LEAD_*` (`0.2 s` of travel at each axis rate, `kinematics.py:36-38`); `SimulationRuntimeStateSnapshot.mast_applied_pose` and `blocked_mast_axes`; `test_mast_lead.py` (6 tests), `test_mast_extension_sequence.py`, `test_brush_markers.py`. |
| `docs/simulation/todo.md` row "The mast command lead" | `DRIFT` (stale todo) | The row still asks for what `8870d979` implemented. Close it, or reduce it to whatever part is still missing (check the application-log line for a blocked axis). |
| [`ARM-014`](../../docs/prd.md) (P2): a held axis stops being driven; the pressing force stays inside a declared bound | `PARTIAL` | The blocked-axis detection exists (`MAST_BLOCKED_CONFIRM_TICKS`). The force bound is unchosen and unmeasured (`docs/simulation/todo.md`, "The mast pressing-force bound"). P2, so it does not gate the static pass. |
| Vocabulary: human/autonomous operator, mast velocity/pose command, command lead, blocked mast axis; `jog` banned | `DOC` | Glossary only. Check code and the review panel for leftover `jog`/"control source" wording before closing. |
| Command-authorization todo: one sequence counter per `CommandAuthority` (`RT-2`) | `DOC` | Not started. |
| Runtime todo: guardrails on mast and drive actions (property clearance, `AUT-010` prohibited contact) | `DEFERRED` | Owner deferred, 2026-11-03. `critical_safety_failures` is still never populated. |

### Hardware and simulation

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Hardware ADR 19](../../docs/hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge): cleaning-head camera on two rods from the top mast section, behind the head, at its bottom edge | `CODE+TEST` | `cleaning_head_camera_fixed` parents to `mast_extension_section_4`; the rods are collision shapes; `test_the_cleaning_head_camera_rods_collide_where_they_draw`, `test_every_camera_housing_collides_and_only_its_lens_is_visual_only`, `test_the_cleaning_head_camera_rods_draw_the_geom_that_collides`. |
| ADR 19 consequence: camera mass moves to the mast tip in the stability derivation | `DOC` | `docs/hardware/todo.md`: the `0.3 kg` `cameras_and_mounts` component is not split by mount; waits on a weighing. |
| [Simulation ADR 11](../../docs/simulation/hardware-definition/ADR.md#11-a-camera-is-the-lens-its-housing-draws), amended: every housing and support is a contact shape | `CODE+TEST` | Same tests as ADR 19. |
| [Simulation ADR 12](../../docs/simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret): the pivot turns with the turret (`0.139 m` off-axis) | `CODE+TEST` | `kinematics.py:147-155`; `test_mast_pivot.py` (3 tests). |
| Simulation todo: the manual drive's caster yaw transient on a quick reverse-turn | `DOC` | Recorded in `docs/simulation/experiments/2026-11-03-caster-yaw-transient.md`; the decision is open. |
| Policy todo: working-position search cost (about `50 s`; no specified grid or solver) | `DOC` | Open decision. |

### Review instrument

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Manual verification: the live review instrument](../../docs/general-architecture/verification/manual-verification.md#the-live-review-instrument) | `CODE+TEST` | `6765f5e6` and the review commits after it (M mode toggle, R reset, C copy diagnostics, expected/measured brush point); `tests/mujoco/simulation/mujoco/review/test_review_session.py`. |

## Still open from part 1

Closed on this check, not in part 1: drift 8 (no `initial=None` solve remains
in the cleaning policy, and `MastStrokeEnvelope.permits` takes and checks yaw)
and drift 10 (`ROB-006` now says a compliant tuft bed).

- **Requirement 8 carrier acceptance**: no run holds the `0.002`–`0.020 m`
  band as measured tuft compression. This is step 6b.
- **Acceptance test, the pass from each face's working position**: still
  planned in `testing.md`, does not exist. This is step 15 plus step 16.
- **Stability ADR open question, brush reaction**: still open. ADR 13's preload
  makes it concrete, because the preload is the reaction the stance carries.

## Suggested order for the remaining work

1. Fix the `DRIFT` rows that are pure code against an accepted decision:
   ADR 12's `ON_PLAN` as a report, the stale mast-lead todo, and window-order
   ADR 02's `JobPane.reachable`.
2. Decide whether `spec-brush-pose-sensing` merges first, because its ADR 14
   changes the contact bound. Then step 6b with ADR 13: measure the wobble, set
   the press floor, report held gap, wobble, swing, and the deflection term
   spent. Then rerun rung 0 (step 6).
3. Step 15, faces and regions, before rung 4. It now carries policy ADR 04
   (workability), navigation ADR 05 (stance feasibility) and 06, and
   window-order ADR 03 and 04. It changes the job unit and the working-position
   search, so a whole-pass rung run before it is development evidence only.
4. Rungs 1 to 3, frame completion, rung 4.

ADR 11 (downward passes) stays a recorded exception until the extension can
retract under load. Do not schedule it ahead of the rungs without an owner
decision.
