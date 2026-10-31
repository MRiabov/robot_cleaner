# Hardware audit

Status (2026-10-31): open. Read-only audit of the documents named below, at
commit `b3bb8d85`. 5 mechanical findings and 9 findings that need a
decision or the owner's attention.

Part of [the documentation audit](../../README.md). The mechanical fixes are listed in
[bugs](../../bugs.md); the decisions are listed in [open questions](../../open-questions.md).

# Hardware and hardware-definition audit

Read-only audit of `docs/hardware/` and `docs/simulation/hardware-definition/`
against the URDF, `config/stability/`, `contracts/control/`, the Genesis
adapter, the named tests, and the scripts. Findings are ordered by severity.

### HDL-1 · The elevation field still means two different angles

Class: OPEN
Where: `docs/simulation/hardware-definition/ADR.md:102`, `src/robot_cleaner/contracts/control/stability.py:132`, `src/robot_cleaner/runtime/safety/stability.py:263`, `src/robot_cleaner/orchestration/scenarios/single_pane.py:279`, `src/robot_cleaner/orchestration/jobs/pane_cleaning.py:349`
Claim: "Every runtime, policy, and simulator field that carries elevation carries this value. An angle above the ground is `90° − tilt`, derived once where a decision needs it and never stored."
Problem: the decision says every field carries tilt, but the stability contract's `elevation_rad` is an angle above the ground. `_mast_direction` computes `horizontal = cos(elevation_rad)` and `z = sin(elevation_rad)`, so a small value is a low mast. `SinglePaneStabilityInputProvider` passes `MastTargetPose.elevation_rad` (tilt: `0.08`, `0.4`, `0.2` in the scenarios) straight into `StabilityInput.elevation_rad` (above-ground). `pane_cleaning.py` then compares a tilt (`target_pose.elevation_rad`) with `assessment.maximum_elevation_rad`, which the evaluator computed as an above-ground angle. The comparison is between two frames; a tilt of 0.4 is compared with an above-ground maximum (up to the config's `1.57 rad`), so the elevation-limit branch almost never rejects. `docs/glossary.md:820` adds a fourth wording, "mast elevation (the angle of the mast above horizontal)", and there is no glossary entry for the term. `docs/hardware/todo.md:7` says "rename the elevation field to tilt", which confirms the rename is known but not landed.
Evidence: opened the four code sites above; the URDF uses `mast_elevation` as tilt (`p0_robot.urdf:175`), and `data-models.md:17`/`60` says the joint is forward tilt; `runtime/safety/stability.py:263-269` proves the stability contract uses the above-ground meaning.
Fix (options):
1. (Recommended) Rename `StabilityInput.elevation_rad` to `tilt_rad` and `StabilityAssessment.maximum_elevation_rad` to `maximum_tilt_rad`; make `_mast_direction` use `cos(pi/2 - tilt)` / `sin(pi/2 - tilt)`; convert the config's absolute limit to a tilt minimum/maximum. This makes every field carry the joint coordinate and makes the `pane_cleaning.py` comparison correct.
2. Keep the stability contract in above-ground terms and convert at `SinglePaneStabilityInputProvider` and at the `maximum_elevation_rad` comparison. Add a sentence to `docs/runtime/features/stability/data-models.md` naming the reference, and change ADR 05's "every field" claim to name the exception.
3. Only document the split in ADR 05 and leave the code; not recommended, because the live gate comparison stays wrong.
Also add a `Mast elevation` glossary entry that points at ADR 05, and change `docs/glossary.md:820` to not paraphrase the angle.
Confidence: high

### HDL-2 · The reach study is computed with the tank in the wrong place

Class: OPEN
Where: `docs/hardware/research/mast-reach-limits/README.md:90`, `docs/hardware/research/mast-reach-limits/README.md:243`, `config/stability/p0-feasibility-v1.json:8`, `docs/hardware/research/base-internal-mass-layout/README.md:14`
Claim: "The tables come from the shipped evaluator with the packaging study's mass and the proposed clearance:" — and the input row "Tank at full | `10.0 kg` | the packaging study".
Problem: the `Reproduce` snippet copies the study's empty-base `chassis_com_m = (-0.051, 0, 0.089)` and `tank_capacity_kg = 10.0`, but never overrides `tank_com_m`. It therefore keeps the config's tank at `(0, 0, 0.12)`, whereas the packaging study places the tank at `X=+185 mm` and its full-tank base CoM is `+23 mm` (`base-internal-mass-layout/README.md:14,58`; `generated/analysis.json` `base_full`). The snippet's base-only (chassis + tank) full-tank CoM is about `-35 mm`, not the study's `+23 mm`. I ran the published snippet and reproduced the table exactly (30° = 2.46 m stroke, 60° = 5.00 m); moving the tank CoM to the study's `(0.185, 0, 0.0675)` changes 30° to 2.01 m, 40° to 2.46 m, 60° to 4.58 m, and moves full stroke from 60° to 65°. The published conclusions ("full stroke from about 60°", "2.5 m at the bottom") are therefore optimistic, and the same numbers are repeated in `docs/hardware/ADR.md:135-139`, `docs/hardware/mechanism.md:109-113`, and `docs/hardware/stability.md:247-258`. The study also has no `Revision:` line and no checked-in generated output, unlike the packaging study, and `docs/hardware/research/README.md:12-16` does not list it.
Evidence: ran `uv run --locked python` with the snippet from the README; compared `layout-v0.json:56` (`tank_shell` at `[0.185, 0, 0.0675]`), `analysis.json` `base_full.center_of_mass_m[0] = 0.0230`, and the config's `tank_com_m`.
Fix (options):
1. (Recommended) Add `"tank_com_m": Point3D(x_m=0.185, y_m=0.0, z_m=0.0675)` to the snippet, regenerate the stroke and clearance tables, and update ADR 08, mechanism, and stability to the new numbers. Add a `Revision:` line and a `generated/analysis.json` so the table is checkable, and add the study to `research/README.md`.
2. State that the table uses the stability parameter set's tank at `X=0` rather than the packaging study, relabel the input row, and remove the claim that it is the packaging study's machine. This keeps the numbers but invalidates the stated mass source.
Confidence: high

### HDL-3 · "Pivot height" is three different heights

Class: OPEN
Where: `docs/simulation/hardware-definition/data-models.md:17`, `docs/simulation/hardware-definition/architecture.md:54`, `docs/hardware/research/mast-reach-limits/README.md:94`, `config/stability/p0-feasibility-v1.json:11`, `src/robot_cleaner/simulation/genesis/robot/cleaning/geometry.py:10`
Claim: "`0.18 m` pivot height" — and the reach study's "Mast pivot height | `0.24 m` | `config/stability/p0-feasibility-v1.json`".
Problem: `0.18 m` is the `mast_elevation` joint's offset from the trunnion link, not a height above ground; the same documents call it a "pivot height" without a frame. The config's `mast_base_m` is `(-0.15, 0, 0.24)`, which matches the yaw base (`0.155 + 0.075 = 0.23` above ground), not the elevation pivot. The actual elevation pivot in the description is `0.155 + 0.075 + 0.060 + 0.180 = 0.47 m` above ground and `x = -0.27 m`, which `cleaning/geometry.py:10` already uses. The reach study's `h0 = 0.24 m` therefore understates every brush height by 0.23 m and understates the lever length; its `asin(0.51/1.5) = 20°` sill derivation uses the same 0.24 m. With the actual 0.47 m, the contracted mast at 30° reaches `0.47 + 1.5·sin 30° = 1.22 m`, not `0.99 m`, so the 0.25 m best-effort strip and the 30° floor argument change. The horizontal `0.525 m` vs `0.645 m` is acknowledged in the study's parenthetical, but the vertical is not.
Evidence: composed the URDF chain (`p0_robot.urdf:111,132,177`), read `cleaning/geometry.py:10`, `config/stability/p0-feasibility-v1.json:11`, and ran the study's own snippet.
Fix (options):
1. (Recommended) Define `mast_base_m` as the elevation pivot and set `(-0.27, 0, 0.47)`; or model the yaw-to-elevation offset explicitly. Add the reference frame to `data-models.md:17` ("`0.18 m` above the trunnion; `0.47 m` above ground") and to `architecture.md:54`, then regenerate the reach study and ADR 07/08.
2. Keep the stability gate at the yaw base but add a separate `elevation_pivot_offset_m` and apply it to the mast direction; document the two points.
3. State that the reach study deliberately uses the yaw base as an idealised pivot and label every height as approximate; this keeps the 0.25 m strip claim false for the described machine.
Confidence: high

### HDL-4 · The support polygon has three incompatible versions

Class: OPEN
Where: `config/stability/p0-feasibility-v1.json:14`, `docs/hardware/research/mast-reach-limits/README.md:96`, `src/robot_cleaner/simulation/genesis/assets/p0_robot.urdf:336`
Claim: "Support feet | front `(0.492, ±0.322) m`, rear `(-0.30, ±0.275) m` | `p0_robot.urdf`."
Problem: no version matches the description. The URDF's deployed feet at the `0.285 m` support target are `x = 0.30 + 0.285·cos(0.305)·cos(45°) = 0.492`, `y = 0.13 + 0.192 = 0.322`; the rear wheel contacts are at `x = -0.21`, `y = ±0.275` (wheel joints `-0.21 ±0.275`, radius 0.1). The reach study uses the correct front points but keeps the config's `x = -0.30` rear and the URDF's `y = 0.275`, a hybrid that is in neither source. The shipped config uses front `(0.55, ±0.35)` and rear `(-0.30, ±0.20)`: the front is 5.8 cm farther forward than the real feet, so the gate reports a larger tipping margin than the machine has. The `y = 0.35` front point is also outside the URDF foot (`0.322`). No todo row records this.
Evidence: opened the config, the URDF stabilizer joints and wheel joints, and the study's input table and snippet. The reach study's stroke table uses only the front line and is unaffected by the rear `x`; the stability gate and the study's "checks that the machine is stable at both ends" are affected.
Fix (options):
1. (Recommended) Set the config's support points to the URDF values: front `(0.492, ±0.322)` at the support target, rear `(-0.21, ±0.275)`; add the support target and leg angle to the config so the points are derived, not typed. Change the reach study's rear point to `-0.21` and re-run its stability claim. Add a todo row for the re-run.
2. Keep the config's points as an explicitly optimistic scenario, rename them `scenario_support_points`, and say in `docs/hardware/stability.md` that they are not the described machine's feet. This is acceptable only if the qualification gate does not claim the physical envelope.
Confidence: high

### HDL-5 · The brush contact and manual entry poses are outside the declared band

Class: OPEN
Where: `docs/simulation/hardware-definition/data-models.md:85`, `docs/simulation/hardware-definition/data-models.md:60`, `src/robot_cleaner/contracts/control/manual.py:21`, `docs/hardware/ADR.md:106`
Claim: "`rest_elevation_rad`, `contact_elevation_rad` | `0.08`, `0.099` | mast tilt before and during contact" — while the elevation axis is "`0.18` to `1.04 rad`, the `10` to `60` degrees of tilt".
Problem: `0.08` and `0.099 rad` are `4.6°` and `5.7°` of tilt, i.e. `85.4°` and `84.3°` above the ground. ADR 07 fixes the working band at 30–80° and says "Outside the band the machine refuses the pose". The brush acceptance scenario therefore runs above the top of the band, and its "approaching a fixed pane along the pane normal" is about 5° off normal. `MAST_ENTRY_ELEVATION_RAD = 0.08` in `contracts/control/manual.py` is the same pose: the manual entry pose is also outside the band. The mobility hold `0.26 rad` (75°) is inside, so only the entry and brush poses are affected. With the proposed lower bound `0.18`, both `0.08` and `0.099` are below the limit and the brush parameter validator would need a new range.
Evidence: read `brush.py:44-45`, `manual.py:21`, `data-models.md:60,85`, `requirements.md:83-86`, and ADR 07. The URDF's current limit `0..0.61` admits both poses; the documented future limit `0.18..1.04` does not.
Fix (options):
1. (Recommended) Separate a named stowed pose from the working band: keep `MAST_ENTRY_ELEVATION_RAD` as a stowed pose and state that it is outside the band; move `BrushParameters.rest_elevation_rad`/`contact_elevation_rad` into the band (e.g. `0.18`–`0.20` tilt) and re-baseline the brush test and `cleaning/geometry.py`.
2. Extend the band top to about 85°, which contradicts ADR 07's contact and wind argument and needs a new decision.
3. Keep the poses and document the brush test as a near-vertical fixture that is not a working pose; the acceptance wording "pane normal" must then change.
Confidence: high

### HDL-6 · ADR 03 still describes the 26-segment beam, not the five-station model

Class: OPEN
Where: `docs/simulation/hardware-definition/ADR.md:51`, `docs/simulation/hardware-definition/architecture.md:66`, `docs/simulation/hardware-definition/data-models.md:19`, `src/robot_cleaner/simulation/robot/elastic_mast.py:254`
Claim: "Nominal 0.25 m collision-bearing segments carry two orthogonal hinges each (6 contracted, 16 at intermediate reach, 26 at full reach), with stiffness `EI/h` and damping `2ζ√(k·J)`."
Problem: the architecture, data model, URDF, and code all use five fixed station pairs and a fixed topology (`bend_station_count = 5`, `mast_elastic_y_0..4`/`x_0..4`). The 26 is the stepped-beam reference's `segment_count`, not the simulated topology. The code's hinge stiffness is not `EI/h`: `runtime_condensed_stiffnesses_nm_rad` allocates the analytical tip compliance equally over five stations. ADR 03's only supersession note is for MuJoCo, not for this change, so the decision record and architecture disagree. The same stale model appears in the extension geometry: `architecture.md:55` says 1.45 m sections with 0.20 m overlap, while `ElasticMastParameters` says 1.5 m tubes with 0.25 m overlap; the test only checks `1.5 + 5 = 6.5`.
Evidence: read `elastic_mast.py:90` (`segment_count = 26`), `:254` (`bend_station_count = 5`), `:300-320` (condensed compliance), the URDF's ten elastic links, and `test_elastic_mast_contract.py`.
Fix (options):
1. (Recommended) Add a superseding entry (or amend 03 with a dated supersession) that records the fixed five-station topology, the condensed compliance, and that the 26 one-quarter-metre segments remain only the independent static reference. Update `architecture.md:70` from "Stiffness is `EI/h`" to the condensation rule. Reconcile the 1.45/0.20 stage geometry with the 1.5/0.25 reference section, or say the reference is an idealised section.
2. Keep the 26-segment rule and change the code back to it; rejected in practice because the fixed topology was chosen to keep the contracted mast finite.
Confidence: high

### HDL-7 · The face-travel angle is 50°, not 73°

Class: BUG
Where: `docs/hardware/mechanism.md:212`, `docs/hardware/ADR.md:205`
Claim: "The face also has to stay on the glass across the band, which is `73°` of face travel: at `30°` the face is `60°` from the glass and at `80°` it is `10°`."
Problem: the two reported endpoints differ by 50°, not 73°. The reach study's own open question says "the band needs `50°` of face travel" (`mast-reach-limits/README.md:269`), and its "Head Has To Stay Flat" section gives 60° at the bottom and 10° at the top. ADR 07's open question repeats the 73.
Evidence: read both files and the study. Simple arithmetic: 60 − 10 = 50.
Fix:
- `docs/hardware/mechanism.md:212`: "which is `73°` of face travel" → "which is `50°` of face travel".
- `docs/hardware/ADR.md:205`: "The face swings `73` degrees across the band" → "The face swings `50` degrees across the band".
Confidence: high

### HDL-8 · The todo conflates the joint coordinate with the angle above ground

Class: BUG
Where: `docs/hardware/todo.md:7`
Claim: "Re-limit the joint travel to `30` to `80` degrees above the ground and rerun the robot geometry and motion review"
Problem: the joint coordinate is forward tilt from vertical (ADR 05), so the 30–80° band above ground is a joint travel of 10–60° of tilt (`0.18`–`1.04 rad`, as `data-models.md:60` says). As written, the action would set the joint to 30–80° of tilt, which is 10–60° above ground — the opposite mapping, and it would put the mast below the band at the low end. The same row already says "rename the elevation field to tilt", so the row is internally inconsistent.
Evidence: read ADR 05, `data-models.md:17,60`, and the todo row.
Fix:
- old: "Re-limit the joint travel to `30` to `80` degrees above the ground and rerun the robot geometry and motion review"
- new: "Re-limit the joint travel to `10` to `60` degrees of tilt from vertical (the `30` to `80` degree band above the ground) and rerun the robot geometry and motion review"
Confidence: high

### HDL-9 · The visual-only row denies inertia the URDF actually has

Class: BUG
Where: `docs/simulation/hardware-definition/data-models.md:23`, `docs/simulation/hardware-definition/data-models.md:141`
Claim: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision, no inertial claim |"
Problem: the URDF gives `elevation_actuator_body` a mass of `0.4 kg` and `elevation_actuator_rod` `0.15 kg`, each with an inertia tensor (`p0_robot.urdf:141-157`). They are visual-only for collision, but not for inertia. The invariant "Every link that propels, supports, contacts, or constrains the robot carries non-empty collision geometry, a finite mass, and a positive-definite inertia" also has no category for the ten `mast_elastic_*` frame links, which carry `0.001 kg` each but no collision and are not in the visual-only list. A reader checking the invariant against the URDF finds both exceptions.
Evidence: read the URDF links and inertias, `data-models.md:23,141-143`, and the URDF's elastic links.
Fix:
- `data-models.md:23` old: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision, no inertial claim |"
- new: "| visual only | elevation actuator body and rod, camera housings and lenses, brush tuft detail | no collision; the actuator body and rod carry a provisional mass so the assembly mass is complete |"
- Add after the invariant at `data-models.md:141-143`: "The ten `mast_elastic_*` links are passive joint frames: they carry a nominal frame mass and no collision, because the telescoping sections carry the contact geometry."
Confidence: high

### HDL-10 · The brush budget is required and tested but never declared

Class: BUG
Where: `docs/simulation/hardware-definition/requirements.md:26`, `docs/simulation/hardware-definition/testing.md:176`, `docs/simulation/hardware-definition/data-models.md:88`
Claim: "with measurable compression and recovery inside a declared particle, step-time, and memory budget" — and "the paired benchmark stays inside the declared median step time and added memory budget against `visual_only`."
Problem: the `BrushParameters` data model lists particle size/count and solver iterations, but no step-time or memory budget. The numbers exist only in `src/robot_cleaner/simulation/genesis/robot/cleaning/benchmark.py:39-40` (`maximum_soft_step_time_s = 0.030`, `maximum_added_peak_rss_mib = 128.0`). The requirement and test point at a declaration that is missing from the canonical document, so the acceptance has no documented threshold.
Evidence: read `requirements.md`, `testing.md`, the `BrushParameters` table, and `benchmark.py`.
Fix:
- `data-models.md:88` old: "`revision` names the set that a run keeps, and `BrushCapabilityMode` states whether the run carried compliant contact at all."
- new: "`revision` names the set that a run keeps, and `BrushCapabilityMode` states whether the run carried compliant contact at all. The paired benchmark budgets are `maximum_soft_step_time_s` `0.030 s` and `maximum_added_peak_rss_mib` `128`."
Confidence: high

### HDL-11 · "Three checks run today" is two

Class: BUG
Where: `docs/simulation/hardware-definition/testing.md:7`
Claim: "Three of these checks are simulator-neutral and run today."
Problem: the three Integration checks are the description check (explicitly "Planned at `tests/general/simulation/test_robot_description.py`" and absent), the elastic-mast contract test (exists), and the manual-control test (exists). I ran the two existing files: `tests/general/simulation/test_elastic_mast_contract.py` and `tests/general/simulation/test_drive_genesis_robot.py` — 25 tests pass. No test reads `p0_robot.urdf`; `rg "p0_robot|urdf" tests` finds only an unrelated single-pane fixture. So two, not three, run today.
Evidence: `ls tests/general/simulation`, `rg -l "p0_robot|urdf" tests`, `uv run --locked pytest -q` on the two files.
Fix:
- old: "Three of these checks are simulator-neutral and run today."
- new: "Two of these checks are simulator-neutral and run today; the description check is planned."
Confidence: high

### HDL-12 · The acceptance entry points have three different homes

Class: OPEN
Where: `docs/hardware/ADR.md:159`, `docs/simulation/hardware-definition/file-trees.md:22`, `docs/simulation/hardware-definition/verification.md:24`, `docs/docs-conventions.md:544`
Claim: ADR 09: "the acceptance entry points will be backend-neutral: `scripts/robot/evaluate_wheel_motion.py`, ... and `render_robot.py`." — verification.md: "they live at `scripts/verification/simulation/hardware-definition/` when that tree exists."
Problem: ADR 09, `testing.md`, and `file-trees.md` put the backend-neutral entry points under `scripts/robot/`; `verification.md` puts the manual cases under `scripts/verification/simulation/hardware-definition/`; the docs conventions put a verification entry point at `scripts/verification/<epic>/.../<feature>/` and require it to name the `verification.md` back. None of the new scripts exists; `scripts/verification/` does not exist at all. `testing.md`'s `#### Exercise` commands (`scripts/robot/evaluate_wheel_motion.py`, etc.) name files that do not exist and are not marked Planned, although `file-trees.md:19` calls them planned and ADR 09 says "None of them exists yet."
Evidence: listed `scripts/` (no `scripts/verification`), `ls scripts/robot` (only the Genesis `*_genesis_*` scripts), read ADR 09, testing.md, verification.md, file-trees.md, and the conventions.
Fix (options):
1. (Recommended) Keep the *software* E2E entry points under `scripts/robot/` and mark every missing one `Planned` in `testing.md`; put the *manual* verification cases under `scripts/verification/simulation/hardware-definition/` and have `verification.md` name those scripts, so the conventions' pairing rule holds.
2. Declare `scripts/robot/` the single home for both, and record that exception in an ADR; update the conventions.
3. Keep `verification.md` as "no entry point exists" and delete the `scripts/verification/...` sentence until a script exists.
Confidence: high

### HDL-13 · Two requirement rows have no acceptance, and the stopping bounds are untested

Class: OPEN
Where: `docs/simulation/hardware-definition/requirements.md:29`, `docs/simulation/hardware-definition/requirements.md:57`, `docs/simulation/hardware-definition/testing.md:108`
Claim: "The published interface is stable semantic identifiers for actuators, sensors, links, joints, and cameras. A backend index, tensor, or class never crosses it." — and "One versioned parameter set governs the wheel drive, the articulation controllers, the brush, and the elastic mast."
Problem: neither row has an acceptance scenario, and neither is named by a `testing.md` test. The "halt" row (line 31) is only partly covered: the articulation test mentions stop/timeout/out-of-limit, but there is no test for pause, fault, or emergency stop holding the wheels at zero and the axes at the measured pose. Separately, the "Stopping" acceptance requires roll/pitch within `10` degrees and settled body height within `0.03 m`; the wheel E2E's Verify lists displacement, drift, heading, reverse, curves, stop speed/distance, contacts, and repeatability, but not the attitude or height bounds.
Evidence: read the requirements rows and acceptance sections, `testing.md`'s wheel test, and `verification.md`'s Cases table.
Fix (options):
1. (Recommended) Move the semantic-identifier and single-parameter-set rows to `data-models.md`'s invariants (they are invariants, not behaviours) and add a halt test for pause/fault/e-stop; add the roll, pitch, and body-height checks to the wheel E2E.
2. Keep them as requirements and add an acceptance scenario and a named test for each.
Confidence: high

### HDL-14 · development-context still describes the old placeholder robot

Class: OPEN
Where: `docs/development-context.md:22`, `docs/hardware/ADR.md:164`
Claim: "The simulator robot is still a partial placeholder: wheels are visual only, the support bodies are invisible, the base is moved by direct velocity writes, and the mast is set by assigning its end joints."
Problem: the URDF now gives the wheels collision cylinders and inertias (`p0_robot.urdf:34-100`), the outrigger legs and feet collision (`:331-364`), and the adapter drives through wheel targets (`adapter.py:489` `execute_drive`, `mechanisms.set_drive_target`/`prepare_step`), not a free-base velocity write; the runtime scene loads the full URDF with collision (`scene.py:136-144`). ADR 09 (2026-10-31) says "the description is complete, with 36 links, four continuous wheel joints, mast yaw and elevation, four extensions, both outriggers, and four camera frames". The parenthetical is stale, and the "Not proven" headline should stay only for the missing mechanism acceptance.
Evidence: opened the URDF wheels/outriggers, `adapter.py`, `mechanisms.py`, `scene.py`, and ADR 09.
Fix (options):
1. (Recommended) Rewrite the line to: "**Not proven.** The articulated description exists, with collision wheels, outriggers, and a controlled mast, but no mechanism acceptance has run; no motion result counts yet."
2. If the placeholder still exists in a specific atlas or preview mode, name that mode and path in the sentence instead of describing the whole simulator robot.
Confidence: medium

## Notes not raised as findings

- `config/stability/p0-review-scenarios-v1.json` still carries the `20 N` nominal and `340 N` unsafe cases; this is already a `docs/hardware/todo.md` row, so it is bookkeeping, not a new defect.
- `config/stability/p0-feasibility-v1.json` still has `maximum_extension_m = 6.0` and `maximum_elevation_rad = 1.57`; the hardware todo covers the extension maximum and the elevation bound, so I did not duplicate it.
- The planned test paths in `testing.md` (`tests/environment_generation/test_robot_motion.py` and the flat `tests/general/simulation/test_robot_description.py`) do not mirror the feature tree required by `docs-conventions.md:79-90`; this is worth fixing when the planned tests land, but it is a smaller issue than the entry-point split in HDL-12.
- The reach study's rear support point is also `-0.30` in its snippet; that is covered by HDL-4.
