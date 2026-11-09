# Specification-to-code checklist, part 2

Status (2026-11-03): branch `implement-proper-deterministic-cleaning` at
`11d6f409`, after the mast-guardrail specification and plan, the
`implement-brush-pose-channel` merge (`83bc5668`, `471973da`, `584acc3b`), the
mast-lead push fix (`5eeed785`), and the batched working-position search
(`efb6343d`). The cleaning loop now closes on the optical brush-pose channel
rather than the simulator's oracle carrier pose. This continues
[part 1](../nov-01/spec-to-code-checklist.md), which is frozen at
`58b074bf` (2026-11-02). Part 1's marks, closed drift rows, owner answers, and
evidence stay there; this file tracks only what is still open from it and every
decision documented since. Each row was checked against the named symbol, file,
or test in the tree, not against commit messages.

The marks are part 1's: `CODE+TEST`, `CODE`, `PARTIAL`, `DOC`, `DEFERRED`,
`DRIFT`. A `DOC` row waits for implementation after owner review; a `DRIFT` row
is a defect in one direction or the other.

This pass adds what landed after the previous part-2 snapshot: the mast guardrail
(`56b9afa2`, amended by `e8c18581` and `8668d02c`), the brush-pose channel and
the camera-pointing decisions (hardware ADR 20 to 28, cleaning ADR 14), the
water instrument's P2 deferral, the mast-lead push, and the stale documents the
code has outrun. None of the new specifications has implementing code except the
mast lead and the batched search; the brush-pose numeric layer is derivation
code, not the channel.

Progress (2026-11-04, branch `fix/spec-to-code-drift-part-2`): suggested order
item 1 is done. ADR 12's `ON_PLAN` gate, window-order ADR 02's `JobPane.reachable`
and the start-time skip, and the three stale claims are closed; the mast path
planning feature is being implemented on the parent branch and is not part of
this pass.

## Where the order of work stands

Part 1's group 1 (the machine and the review instrument) is done except step 15.
Group 2 and group 3 have not started acceptance.

- [ ] **6. Rung 0**: one stroke, recorded. Run before groups 1 and 2 landed;
      that run is development evidence only and must be repeated.
- [ ] **6b. Declared versus measured compression.** Part of the cause is known
      (cleaning ADR 10: the head rested on the lintel, so the tufts peaked at
      `0.6 mm` while the carrier gap read `24.6 mm`). The wall-return fault now
      lands the fix for that cause; whether the press seats on clear glass is
      still unmeasured. Cleaning ADR 13 (preload sized on the measured wobble)
      defines the press, and cleaning ADR 14 says which deflection term the
      bound spends. The mast guardrail's `10 N` soft and `20 N` hard bound is
      the bound that press must sit inside.
- [ ] **15. Faces and named regions.** See [Faces](#faces-regions-and-the-job-unit).
- [ ] **7. Rungs 1 to 3**, **8. Frame completion**, **16. Rung 4**: blocked on
      6 and 6b; every rung reruns on the finished machine.

The mast guardrail is now the gating design for the press. Its specification
landed at `56b9afa2` and awaits owner review; no guard code exists. The suggested
order below puts the press guard before 6b and the keep-out guard before the
static pass, because the measured top-frame drag is the case the guard exists to
prevent. Whether rungs 0 to 3 wait for the keep-out is the owner's call, not a
checklist decision.

## Decisions part 1 never tracked (2026-11-02)

These ADRs landed before part 1's last edit, but part 1 has no row for them.
They were found by listing every `### NN.` heading under `docs/**/ADR.md` and
matching each one against both checklists.

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Policy ADR 04](../../docs/policy/ADR.md#04-window-face-workability-is-a-policy-decision-on-the-estimated-map): one predicate, `assess_window_face_workability`, returns `WORKABLE`/`SKIP`/`DEFERRED` on the estimated map | `DOC` | Neither the predicate nor `WindowFaceWorkability` exists. Step 15 territory. |
| [Window-order ADR 02](../../docs/policy/features/window-order/ADR.md#02-the-job-definition-carries-scene-intent-not-reachability): the job definition carries no reachability flag; `JobPane.reachable` is removed | `CODE+TEST` | Closed 2026-11-04: `JobPane` has no `reachable` field and `JobWorkflow.start` records no skip, so every pane starts `PENDING` and a skip is recorded only when a policy or runtime attempt reports one (`test_the_start_skips_no_pane_and_the_order_is_deterministic`). The scene's `SceneObject.reachable` stays: it is the compiled-scene intent behind `expected_manual_pane_count`, which policy ADR 04 allows. `assess_window_face_workability` and `JobPane.window_face_id` remain step 15. |
| [Navigation ADR 05](../../docs/policy/features/navigation/ADR.md#05-a-working-position-requires-ground-that-carries-the-stance): feasible only on ground that carries the stance; no obstacle under a pad; slope inside the bound; per-edge margin at the pass's worst pose; stay/no-go as a filter | `DOC` | `WorkingPosition` has no limiting edge, margin, or stance slope (`working_position.py:34-43`). The search reads no support suitability, pad footprint, or no-go geometry. |
| [Cleaning ADR 08](../../docs/policy/features/cleaning/ADR.md#08-pane-coverage-credits-the-compression-the-pass-holds): `0.005 m` design compression; credit at the held compression | `CODE+TEST` | Part 1 step 14. |
| [Cleaning ADR 09](../../docs/policy/features/cleaning/ADR.md#09-every-plastic-member-on-the-glass-is-a-frame-region-and-the-sill-is-best-effort): every plastic member is a required frame region; `FRAME_REGION_UNREACHABLE` refuses the face; one `FrameRegionOutcome` per region | `CODE` + partial `TEST` | Region derivation is tested (`test_window_frame_regions.py`, 4 tests, including Georgian bars and the sill). `FrameRegionOutcome`, `frame_pass_complete`, `FRAME_TRANSOM`, and the `FRAME_REGION_UNREACHABLE` refusal have no test. |
| [Stability ADR 03](../../docs/runtime/features/stability/ADR.md#03-the-gate-reports-a-tipping-acceleration-per-support-edge): per-edge tipping acceleration, `0.10 g` | `CODE+TEST` | Same as hardware ADR 13, part 1 step 9. |
| [Simulation ADR 10](../../docs/simulation/hardware-definition/ADR.md#10-the-brush-owns-its-contact-stiffness): only the brush declares a contact pair; hard tuft contact; visible lattice follows the measured slide | `CODE+TEST` | `TUFT_CONTACT_SOLREF` and `priority=1` (`mujoco/robot.py:77`, `:604`); `test_scene_contact.py::test_the_brush_cannot_be_commanded_through_a_pane`. |

## Mast guardrail (documented 2026-11-03)

[Runtime ADR 05](../../docs/runtime/ADR.md#05-the-mast-guardrail-bounds-the-press-and-keep-out-below-every-operator)
and the feature at
[docs/runtime/features/mast-guardrail/](../../docs/runtime/features/mast-guardrail/README.md)
are a specification change only. The design is written; the code is not.

| Decision | State | Evidence or gap |
| --- | --- | --- |
| Runtime ADR 05 and feature ADR 01 to 11: one mechanism guard below every operator; keep-out plus press bound; per-class clearances and the `10 N`/`20 N` provisional press pair | `DOC` | `src/robot_cleaner/runtime/features/` has `command_authorization`, `control_loop`, and `stability`, but no `mast_guardrail`; there is no `MastGuardrail`, `MastGuardrailParameters`, `MastGuardrailKeepOutVolumeSet`, `MastGuardrailObservation`, or `MastGuardrailReport` in `src/` or `tests/`. |
| The feature's test contract | `DOC` | Every case in [testing.md](../../docs/runtime/features/mast-guardrail/testing.md) is marked "Planned at"; the module paths do not exist. The feature's `file-trees.md` lists the same paths under its owned tree; nothing exists yet. |
| `MG-012`, `MG-015`, and feature ADR 09: a measured non-target contact is a `PROPERTY_CONTACT` warning, not a fault | `DOC` | No `PROPERTY_CONTACT` event in `src/` or `tests/`. `RuntimeFaultCode` correctly has no such value; the warning, the named scene object, and `critical_safety_failures` are still absent from the run record. |
| `MG-018` and feature ADR 11: a measured pose inside a no-touch area is a retreat, not a pause | `DOC` | No guard report reaches the executor, and the executor has no escape step before re-observation or a "clearance restored" resume condition. Cleaning ADR 06's amendment and requirement 14 say the same and are also unbuilt. |
| `MG-019` and feature ADR 12: an empty mast guardrail keep-out volume set is a no-op, and mast operation is not entered without an installed work area | `DOC` | `mast_preconditions_met` (`authorization.py:169`) has no work-area conjunct, and no runtime state carries a work-area identity. Lands with the keep-out check, because the work area has no runtime representation before it. |
| `MG-022`: every guard decision is published to the active operator, `FREE` included | `DOC` | No guard report in `SimulationRuntimeStateSnapshot`, the runtime state snapshot, or the policy observation. A missing report has no `UNKNOWN` value because the report does not exist. |
| `MG-016` and hardware ADR 23: the head inertial unit's first-contact event may seed the pane depth | `DOC` | No mast-tip inertial link or sensor. `SensorId` names only the chassis accelerometer and gyroscope, and no head inertial unit is built. |
| The runtime todo row "Guardrails on mast and drive actions" | `DOC` | The row still asks for the design that `56b9afa2` wrote. It should shrink to the off-simulator scene-object map and the chassis-drive half when the specification PR merges, as the plan says. The off-simulator map and the P2 press measurement stay owner actions in the feature todo. |

## Brush pose, camera pointing, and the contact bound (merged 2026-11-03)

`spec-brush-pose-sensing` is now merged (`9c66ae85`); the previous part-2 entry
that called it unmerged is superseded. The channel is a specification and a
numeric derivation. No marker, estimator, camera degree of freedom, or runtime
consumer is built.

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Hardware ADR 20](../../docs/hardware/ADR.md#20-the-pose-camera-watches-the-mast-from-the-base), [21](../../docs/hardware/ADR.md#21-a-pose-marker-sits-at-each-section-exit), [22](../../docs/hardware/ADR.md#22-a-pose-marker-is-identified-by-its-modulation), [27](../../docs/hardware/ADR.md#27-the-elevated-camera-provides-the-brush-pose-while-it-is-held-at-home), [28](../../docs/hardware/ADR.md#28-any-caller-may-point-the-camera-and-the-pose-pays), and [29](../../docs/hardware/ADR.md#29-the-optical-channel-measures-position-and-the-inertial-units-measure-pose): one elevated camera held at home measures the marker chain; markers are identified by modulation; the inertial units supply the orientation; a pointing deviation makes the channel unknown until the return verifies | `CODE+TEST` | `policy/features/cleaning/brush_pose/estimator.py` recovers the head origin and the section-exit offsets from the calibrated home view; `infrastructure/bindings/brush_pose_binding.py` projects the markers at the contract's `30 Hz` and `50 ms`; `test_brush_pose_estimator.py` (11 tests) covers the refusal reasons. The executor spends the estimate and names `brush_pose_channel`, with the oracle pose as the fallback (`executor.py:362`, `:829`). The URDF carries the marker planes; it still has no pan or tilt. |
| [Hardware ADR 24](../../docs/hardware/ADR.md#24-the-elevated-camera-turns-to-look-around) and [26](../../docs/hardware/ADR.md#26-the-elevated-cameras-pointing-follows-the-physical-mode), amended by 28: the elevated camera turns inside its housing in `MOBILITY`; the mode gates what a turn costs the measurement, not the actuator | `DOC` | No pan or tilt joints or absolute output-side feedback in the URDF. `docs/hardware/todo.md` names the gap in "The elevated camera's mount". |
| [Hardware ADR 25](../../docs/hardware/ADR.md#25-the-pose-channel-uses-a-camera-that-does-not-move): a dedicated fixed pose camera | Superseded by 27 | No second camera exists in the URDF, which is the final decision. |
| [Hardware ADR 23](../../docs/hardware/ADR.md#23-the-mast-tip-carries-an-inertial-unit): a six-axis inertial unit rigid to the mast tip | `DOC` | No mast-tip inertial link or sensor. See the guardrail's `MG-016` row above. ADR 29 gives the inertial units the head orientation; `MG-016`'s first-contact event is a second use of the same unit, not a competing claim on it. |
| [Cleaning ADR 14](../../docs/policy/features/cleaning/ADR.md#14-the-contact-bound-spends-the-measured-deflection-when-the-channel-is-available): the `18 mm` window is spent on the pane estimate and the measured deflection when the channel is available, the assumed term otherwise; the run names the term | `PARTIAL` | The carrier pose is now the measured estimate and the waypoint names `brush_pose_channel`. The `18 mm` window is still the assumed term, and no field names a deflection source; step 6b sets the press. |
| The brush-pose numeric layer | `CODE` | `scripts/numeric-derivation/hardware/brush_pose/{models,derive,report}.py` and `results.json` compute the `0.1127 m` reference, `4061 N·m²`, the wind and latency rows, and the marker counts. No test covers them; they are arithmetic, not a mechanism. |
| The water quantity instrument (`docs/hardware/sensors.md`) | `DEFERRED` | Owner decision, 2026-11-03: flow, pressure, a low-flow switch, and a computed reserve are deferred to P2. The reserve is computed from commanded flow and valve-open time; the simulator carries no water sensor. No P0 or P1 decision reads a water quantity. |

## Decisions documented since part 1

### Cleaning

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [ADR 10](../../docs/policy/features/cleaning/ADR.md#10-a-wall-return-is-never-touched-and-an-edge-member-is-swept-by-the-side): a wall return is never touched; an edge member is swept by the brush's side | `CODE+TEST` (plan), `CODE` (executor) | `wall_returns.py`, `WindowGeometry.wall_returns`, `WindowWallReturn`; the executor stops the stroke on `WaypointRefusal.WALL_RETURN_CONTACT` (`executor.py:525`). Plan-side tests in `test_top_first_window_planner.py` and `test_window_frame_regions.py`. No test drives a head into a return and asserts the stroke fails. |
| ADR 10 consequence: frame credit is the union of footprints clipped to the member | `CODE` | Commit `ed0755f8`. No test names a side wipe on a member next to a return. |
| [ADR 11](../../docs/policy/features/cleaning/ADR.md#11-a-cleaning-pass-goes-down-or-across-up-is-a-return): a cleaning pass goes down or across; up is an uncredited return | `DRIFT` (recorded exception) | `planning.py:176` still sweeps each pane column upward. The ADR calls this out of spec until the extension can retract under load. That needs a mechanism change, and the order of work does not schedule one. |
| [ADR 12](../../docs/policy/features/cleaning/ADR.md#12-a-pass-covers-an-area-a-waypoint-is-one-sample-of-it): a pass is judged on its area; `ON_PLAN` reports, it does not fail | `CODE+TEST` | Closed 2026-11-04: `StrokeCreditRule.failed_predicates` no longer appends `ON_PLAN`; the distance stays on the waypoint's `in_plane_error_m`, and `test_an_off_plan_waypoint_reports_its_distance_without_failing_the_stroke` holds a `50 mm` offset stroke credited. The unused `credit_margin_m` went with the gate. |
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
| [Runtime ADR 04](../../docs/runtime/ADR.md#04-an-actuator-command-is-answered-against-the-measured-machine): commands answered against measured joints; bounded per-axis lead; blocked axis reported; the lead belongs to the push | `CODE+TEST` | `MastPose.push` and `velocity_driven`; `_rebase_changed_push` drops a lead on release or reversal when the axis had reached it, and keeps a shorter lead as tracking lag. `test_mast_pose.py` has 7 tests: release, short lead, reversal, pose retarget, mid-stroke retarget, held pose, and zero velocity. `limit_mast_lead` and `MAST_LEAD_*` remain. |
| `docs/simulation/todo.md` row "The mast command lead" | Closed 2026-11-04 | The row asked for the lead, the blocked-axis report, the yellow sphere, and the arrival tolerance that `8870d979` and `5eeed785` implemented. It is deleted; the remaining mast work is the pressing-force bound and the guardrail. |
| [`ARM-014`](../../docs/prd.md) (P2): a held axis stops being driven; the pressing force stays inside a declared bound | `PARTIAL` | The blocked-axis detection exists (`MAST_BLOCKED_CONFIRM_TICKS`). The force bound is now specified provisionally at `10 N` soft and `20 N` hard by runtime ADR 05, but no guard code enforces it. The P2 measurement replaces the `PROVISIONAL` values. |
| Runtime todo: guardrails on mast and drive actions | `DOC` | The 2026-11-03 deferral was overtaken: the mast-guardrail specification landed at `56b9afa2` and awaits review; the code does not exist. The row still asks to define the design and should shrink to the off-simulator map and the chassis-drive half when the specification PR merges. |
| Vocabulary: human/autonomous operator, mast velocity/pose command, command lead, blocked mast axis; `jog` banned | Verified 2026-11-04 | The glossary holds the terms. A whole-tree scan finds `jog` and "control source" only in the glossary's Don't say table, so code and the review panel are clean. |
| Command-authorization todo: one sequence counter per `CommandAuthority` (`RT-2`) | `DOC` | Not started. |

### Hardware and simulation

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Hardware ADR 19](../../docs/hardware/ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge): cleaning-head camera on two rods from the top mast section, behind the head, at its bottom edge | `CODE+TEST` | `cleaning_head_camera_fixed` parents to `mast_extension_section_4`; the rods are collision shapes; `test_the_cleaning_head_camera_rods_collide_where_they_draw`, `test_every_camera_housing_collides_and_only_its_lens_is_visual_only`, `test_the_cleaning_head_camera_rods_draw_the_geom_that_collides`. |
| ADR 19 consequence: camera mass moves to the mast tip in the stability derivation | `DOC` | `docs/hardware/todo.md`: the `0.3 kg` `cameras_and_mounts` component is not split by mount; waits on a weighing. |
| [Simulation ADR 11](../../docs/simulation/hardware-definition/ADR.md#11-a-camera-is-the-lens-its-housing-draws), amended: every housing and support is a contact shape | `CODE+TEST` | Same tests as ADR 19. |
| [Simulation ADR 12](../../docs/simulation/hardware-definition/ADR.md#12-the-kinematics-turn-the-pivot-with-the-turret): the pivot turns with the turret (`0.139 m` off-axis) | `CODE+TEST` | `kinematics.py:147-155`; `test_mast_pivot.py` (3 tests). |
| Simulation todo: the manual drive's caster yaw transient on a quick reverse-turn | `DOC` | Recorded in `docs/simulation/experiments/2026-11-03-caster-yaw-transient.md`; the decision is open. |
| Policy todo: working-position search cost | Closed 2026-11-04 (claim) | `efb6343d` batched the search (`MastKinematics.solve_many`, `MastStrokeEnvelope.permitted`, array frame transforms): `49.2 s` to `0.35 s` on seed `801`, identical `WorkingPosition`. `docs/development-context.md` and `docs/policy/todo.md` now carry the batched number and the history. The open decision about the specified grid and solver remains. |
| Simulation todo: the elevation actuator is a depiction | Closed 2026-11-04 (stale clause) | The URDF `mast_elevation` limit is `0.18` to `1.047 rad` (`p0_robot.urdf:222`), and a trunnion/sphere contact pair plus `test_the_lower_elevation_stop_holds_against_an_upright_moment` covers the bottom. The todo row no longer says the lower stop is unmodeled. The decision whether to close the elevation loop as a prismatic actuator remains open. |

### Review instrument

| Decision | State | Evidence or gap |
| --- | --- | --- |
| [Manual verification: the live review instrument](../../docs/general-architecture/verification/manual-verification.md#the-live-review-instrument) | `CODE+TEST` | `6765f5e6` and the review commits after it (M mode toggle, R reset, C copy diagnostics, expected/measured brush point); `tests/mujoco/simulation/mujoco/review/test_review_session.py`. |

## Still open from part 1

Closed on this check, not in part 1: drift 8 (no `initial=None` solve remains
in the cleaning policy, and `MastStrokeEnvelope.permits` takes and checks yaw)
and drift 10 (`ROB-006` now says a compliant tuft bed).

- **Requirement 8 carrier acceptance**: no run holds the `0.002`–`0.020 m`
  band as measured tuft compression. The guardrail's soft bound is now the
  press this acceptance also has to respect. This is step 6b.
- **Acceptance test, the pass from each face's working position**: still
  planned in `testing.md`, does not exist. This is step 15 plus step 16.
- **Stability ADR open question, brush reaction**: still open. ADR 13's preload
  makes it concrete, because the preload is the reaction the stance carries,
  and the guardrail's press bound is the same reaction.

## Suggested order for the remaining work

1. Fix the `DRIFT` rows that are pure code against an accepted decision:
   ADR 12's `ON_PLAN` as a report, window-order ADR 02's `JobPane.reachable`,
   and the three stale claims above (the mast-lead todo, the `50 s` search
   claim, and the lower-stop clause). None of these needs a new design.
   *Done 2026-11-04 on `fix/spec-to-code-drift-part-2`.*
2. Owner review of the mast guardrail specification. Merge the specification,
   then the press guard, then the keep-out guard. The press guard should land
   before 6b, because 6b sets the press the guard bounds; the keep-out guard
   should land before the static pass, because the top-frame drag is its
   measured case. If the owner chooses to run a rung before the keep-out, record
   that as a development run, not acceptance.
3. Decide whether the brush-pose channel is P0, P1, or P2. Cleaning ADR 14 lets
   the pass run on the assumed term while the channel is absent, but the run
   must name the term it spent. Do not make the channel a silent prerequisite
   for 6b.
4. Step 6b with ADR 13 and ADR 14: measure the wobble, set the press floor,
   report held gap, wobble, swing, and the deflection term spent. Then rerun
   rung 0 (step 6).
5. Step 15, faces and regions, before rung 4. It now carries policy ADR 04
   (workability), navigation ADR 05 (stance feasibility) and 06, and
   window-order ADR 03 and 04. It changes the job unit and the working-position
   search, so a whole-pass rung run before it is development evidence only.
6. Rungs 1 to 3, frame completion, rung 4.

ADR 11 (downward passes) stays a recorded exception until the extension can
retract under load. Do not schedule it ahead of the rungs without an owner
decision. The `capability-evaluation` branch still carries its "one predicate,
two adapters" ADR; part 1 records it as `DEFERRED` by owner decision, and
nothing here waits on it.
