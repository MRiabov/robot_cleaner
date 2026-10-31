# Review: product requirements and the physical machine

Read: `docs/prd.md` (all of it, including the 31 open questions),
`docs/development-context.md`, `docs/hardware/` (README, architecture, mechanism,
stability, ADR, and the `research/base-internal-mass-layout/` study with its
`layout-v0.json`, `analysis.json` and render script), and
`docs/reference/procedural-environments/*-requirements.md`. Every number that
claims to be computed was checked against `config/stability/`,
`config/procedural-environments/`, and `src/robot_cleaner/`.

Three findings were reproduced by running code; those are marked **Reproduced**
with the inputs. Order is the order I would refuse to merge in.

## Status

| Id | State | Where it landed |
| --- | --- | --- |
| HW-1 | Decided (owner, 2026-10-31); code and config pending | [hardware definition ADR 05](../../../docs/simulation/hardware-definition/ADR.md#05-mast-elevation-is-forward-tilt-from-vertical), [hardware ADR 07](../../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground) |
| HW-2 | Deferred to P2 (owner, 2026-10-31) | simulate the packaging study; `PHY-001`/`PHY-002` stay targets |
| HW-3 | Decided (owner, 2026-10-31); per-pane exclusion pending | [the reach study](../../../docs/hardware/research/mast-reach-limits/README.md), [hardware ADR 07](../../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground) |
| HW-4 | Decided (owner, 2026-10-31); scenario config pending | [hardware ADR 10](../../../docs/hardware/ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it) |
| HW-5 | Open | tank sizing |
| HW-6 | Open | water, battery, and slope budgets |
| HW-7 | Open | access width and the narrow-access profile |
| HW-8 | Deferred (out of scope for the thesis) | product claim, no acceptance tier |

## Findings

- HW-1 — prd.md + hardware/mechanism.md + config
- HW-2 — prd.md `### Power, weight, and transport` (`PHY-001`, `PHY-002`)
- HW-3 — prd.md `## Operating domain` + `ARM-005`
- HW-4 — hardware/stability.md `## Support legs` + ADR 02 + `PHY-011`
- HW-5 — hardware/architecture.md `## Water system` + `CLN-002`
- HW-6 — prd.md `AUT-002` + the acceptance ladder
- HW-7 — prd.md `MOB-011` + the operating domain
- HW-8 — prd.md `COM-002`

---

## HW-1 · prd.md + hardware/mechanism.md + config: "mast elevation" is three different angles, and the gate's interpretation caps P0 reach at about 2 m

**The claim.** `hardware/mechanism.md#elevation` says the elevation axis "changes
the mast's pitch", the current design "is understood to reach about `75°` from
the ground", and a redesign toward `90°` is open question 26.
`simulation/hardware-definition/data-models.md` defines the `mast_elevation`
joint as `0..0.61 rad`, and in `p0_robot.urdf` the mast runs along `+Z` at joint
value zero, so `0.61` is `35°` forward of vertical. The stability parameter set
uses `"maximum_elevation_rad": 1.57`, `contracts/control/commands.py:38` accepts
`elevation_rad <= 1.57`, and `runtime/safety/stability.py::_mast_direction`
computes `z = sin(elevation)`, i.e. it reads the same field as an angle above the
horizontal.

**The objection.** The Genesis adapter passes the command straight to that joint
(`adapter.py:533`) and reports the joint position back as
`MastTargetPose.elevation_rad` (`adapter.py:461-465`), so the gate is handed a
*tilt from vertical* and evaluates it as a *tilt from horizontal*. At the joint's
own home value the gate's model has the mast lying flat.

**Reproduced** with `config/stability/p0-feasibility-v1.json`, 5 kg mast, 50 %
tank, 1 m extension, evaluating joint values as they arrive from the adapter:

| joint value (from vertical) | what the gate computes | `maximum_extension_m` |
| --- | --- | --- |
| `0.099 rad` (5.7°, the contact pose) | CoM `324 mm` forward, mast nearly horizontal | `1.78` |
| `0.40 rad` (23°) | CoM `297 mm` forward | `2.06` |
| `0.61 rad` (35°, the joint limit) | CoM `260 mm` forward | `2.53` |
| `1.31 rad` (= 75° from ground, outside the joint limit) | CoM `54 mm` forward | `6.00` |

`orchestration/jobs/pane_cleaning.py:345` refuses any pass whose
`target_pose.extension_m` exceeds `maximum_extension_m`, with
`SAFETY_EXTENSION_LIMIT`, and that refusal becomes a fault plus a pause. So the
shipped P0 pipeline allows roughly `1.8–2.5 m` of reach on a mast that is
almost upright, refuses every 4–5 m pane, and gets *more permissive* the further
the mast leans forward. The 90 % gate would be measured on a machine that cannot
reach the second storey. Separately, any stability-approved elevation between
`0.61` and `1.57 rad` is a command the robot cannot execute: the adapter rejects
it as `JOINT_LIMIT` (`adapter.py:740-752`).

**Alternatives.**

- A: one definition — `mast_elevation_rad` measured from horizontal, `0..1.57`,
  used identically in the URDF, the command contract, the gate, and the adapter,
  with the trunnion modelled so the joint value *is* that angle.
- B: keep the joint as tilt-from-vertical (`0..0.61`) and convert once at the
  adapter/gate boundary, with a named conversion and a test that `0.26 rad` maps
  to `75°` from ground.
- C: fix the machine near `90°` (delete the `75°` claim and question 26) so the
  pose, the study, and the gate are the same number.

**Question for the owner.** Which single definition of mast elevation is
canonical: from horizontal (A), from vertical with a documented conversion (B),
or a machine fixed near 90° (C)?

**Answered (owner, 2026-10-31):** B. The joint stays tilt from vertical, with a
named conversion at the adapter and gate boundary and a test that the contract
angle maps to the angle above the ground.
[hardware definition ADR 05](../../../docs/simulation/hardware-definition/ADR.md#05-mast-elevation-is-forward-tilt-from-vertical)
and [hardware ADR 07](../../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)
own it; the code and config change is a ledger action.

**If answered A.** Change `data-models.md`, the URDF joint limits,
`commands.py:38`, `p0-feasibility-v1.json`, `mechanism.md#elevation` and the
study's `elevation_deg`, and add one contract test on the mapping.

---

## HW-2 · prd.md `### Power, weight, and transport` (`PHY-001`, `PHY-002`): the machine has three masses and the requirement pair cannot be met even with an empty tank

**The claim.** `PHY-001` targets "less than `10 kg` without water, excluding the
separately weighed mast"; `PHY-002` targets "about `20 kg` operating weight with
water, excluding the mast"; `PHY-005` requires one person to "unload, carry or
roll" it. `hardware/architecture.md` reproduces both rows in its mass table and
concedes only the dry miss: the packaging study is `21.8 kg` empty, `26.8 kg`
half full, `31.8 kg` full, and `37.5 kg` with the retracted `5 kg` mast and head.

**The objection.**

- `PHY-002` is not a trade-off, it is arithmetically unsatisfiable by the study's
  own component list: the *empty* base is `21.8 kg`, already `1.8 kg` above the wet
  target. No tank size, no water policy and no component choice inside that list
  reaches `20 kg` wet.
- Nothing in `docs/` reports the wet miss. `architecture.md`'s table lists
  `PHY-002` with a source as if it held, and the P2 acceptance says "demonstrates
  the target weight class, or records the engineering gap" — the gap is recorded
  for the dry target and nowhere for the wet one, so nothing in the acceptance
  list fails when the machine is `12 kg` over it.
- The P0 artefacts use a third mass. `config/stability/p0-feasibility-v1.json`
  has `chassis_mass_kg: 10.0` with `chassis_com_m.z_m: 0.2`; the articulated robot
  in `p0_robot.urdf` sums to `22.56 kg` with no water at all; the study is
  `31.8 kg` wet. So the requirement, the simulated machine and the study are three
  different bodies, and the qualification gate is tuned to the lightest.
- `PHY-005`'s "carry" branch is already conceded dead: the study says the wet
  base "should not be specified as a routine manual lift without a separate
  manual-handling assessment". "Roll" plus a vehicle ramp is a different product
  requirement, and it is not the one written.
- The requirements and the tank are circular. Question 2 asks what tank "fits
  less than `10 kg` dry and about `20 kg` wet"; the chosen answer is `10 L`
  (`10 kg`), which is `31 %` of the study's wet mass. The tank was sized to a
  target the base already breaks, and the target is then quoted as if the tank
  caused the gap.

**Alternatives.**

- A: raise `PHY-001`/`PHY-002` to the study's numbers (about `22 kg` dry, `32 kg`
  wet, `38 kg` with mast), record the change in `architecture.md` and the P2
  acceptance, and set the P0 config to the study's mass and `83–89 mm` CoM height.
- B: keep `PHY-001`/`PHY-002` and make mass reduction a funded P2 gate before any
  physical build (removable tank, cartridge exchange, a `15–18 kg` component
  target), with P0 explicitly qualifying against the study's mass, not the target.
- C: split the requirement — accept about `22 kg` dry for the field trial, keep
  `<10 kg` as the product target with a dated decision point and a named owner.

**Question for the owner.** Which mass is the requirement: the study's
`22/32 kg` (A), `<10/20 kg` with a funded reduction gate (B), or a dated split
(C)?

**Answered (owner, 2026-10-31):** B. `PHY-001` and `PHY-002` stay as product
targets, mass reduction is a P2 gate before a physical build, and P0 simulates
the packaging study at `21.8 kg` dry with a centre of mass `83` to `89 mm` above
the ground. The simulated mass and centre of mass are a ledger action.

**If answered A.** Update `prd.md` `PHY-001`/`PHY-002`, the mass table and prose
in `hardware/architecture.md`, the P2 acceptance bullet, and
`config/stability/p0-feasibility-v1.json`.

---

## HW-3 · prd.md `## Operating domain` + `ARM-005`: a `5.5 m` sill needs about `7.2 m` of reach, and the suite already contains a required pane at `7.08 m` that the machine cannot touch

**The claim.** The operating domain is "upper sill height up to about `5.5 m`;
cleaning distance from the wall of about `0.5 m` to `2.5 m`". `ARM-005` targets
"about `6.5 m` maximum reach". `ARM-001` requires reaching "common first-floor
and two-storey residential panes from the ground".

**The objection.** With the mast pivot at `0.24 m` and `6.5 m` of mast, the
highest point the head can occupy is `6.74 m` at zero stand-off and `6.52 m` at
the documented `75°` working pose. A `5.5 m` sill plus the `1.65 m` pane the
generator builds above it puts the top of the glass at `7.15 m`, needing about
`6.9–7.4 m` of reach across the `0.5–2.5 m` stand-off. The `5.5 m` figure is
therefore reachable only as a sill, and the glass above it is not reachable at
any stand-off — the product's headline reach and its headline domain cannot both
be true.

The qualification suite does not catch this, and in one mandatory quota it makes
it worse. The generator's ordinary upper level is `2.9 m` with a `0.25 m` sill
and a `1.65 m` pane (`architecture/openings.py:40,94`), and
`select_cleanable_panes` (`site/validation.py:521-541`) selects on cleanability
only — no height, no reach — while `_task_truth` sets
`required_pane_count = len(target_panes)`.

**Reproduced**: `ResidentialSceneGenerator().generate(100891,
"dublin-raised-basement-terrace")` yields 18 eligible panes, all required, and the
highest front pane spans `5.95 m` to `7.08 m` above a flat `z = 0` terrain. That
pane's top is `0.34 m` beyond the machine even at zero stand-off, and `0.84 m`
beyond it at the `2.5 m` stand-off the domain allows. The `raised or
terraced frontage` quota is mandatory (`stratum:raised-or-terraced-frontage`,
minimum 100; 205 such scenes in `m8-synthesis-plan-v1.json`), so a whole
mandatory quota contains required panes that `AUT-009` counts as failures, while
`ENV-004` promises that "an impossible or out-of-scope pane cannot distort a
result silently".

The numbers on the reach itself also disagree: `commands.py:39` allows `6.0 m`
of extension on a `1.5 m` retracted mast (`7.5 m` total), the robot description is
a `0..5 m` semantic coordinate with a `6.5 m` full reach, and the config repeats
`maximum_extension_m: 6.0`. The gate models a `7.5 m` mast; the machine is
`6.5 m`.

**Alternatives.**

- A: raise reach to about `7.2 m`, and take the mass, wind and stiffness
  consequences with it (see the wind and mass findings).
- B: lower the domain to a `4.7 m` pane top — an ordinary two-storey upper floor
  — delete the `5.5 m` claim, and remove raised-basement upper storeys from the
  eligible set.
- C: keep `6.5 m` and make reach a computed, pane-level exclusion in the job
  specification (base pose, stand-off, mast envelope, reason code), so an
  unreachable pane is `out-of-scope` before the attempt rather than a failure
  after it.

**Question for the owner.** Is the first product's ceiling a `5.5 m` sill at
`7.2 m` reach (A), an ordinary two-storey pane near `4.7 m` (B), or `6.5 m`
reach with per-pane reach exclusion (C)?

**Answered (owner, 2026-10-31):** C, with the target restated. The target is a
`5.5 m` head and a `0.75 m` sill, which the `6.5 m` mast covers with about `1 m`
of margin; a raised-basement upper storey is out of scope and is excluded per
pane by the reach check. [the reach study](../../../docs/hardware/research/mast-reach-limits/README.md)
and [hardware ADR 07](../../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)
own the target; the per-pane exclusion is a ledger action.

**If answered A.** Change `ARM-005`, the operating domain, the mast stages in
`data-models.md`, `mechanism.md#extension`, and the elastic-mast reference; if
answered C, add the reach exclusion to `ENV-001`/`ENV-004` and the scene
generator.

---

## HW-4 · hardware/stability.md `## Support legs` + ADR 02 + `PHY-011`: the outrigger angle is not the lever; the real lateral limit is about `11 m/s`, and the only P0 wind case is a storm

**The claim.** ADR 02 and `PHY-012` make two front outriggers at roughly
`30` to `45°` the baseline support, with "the final angle chosen from the support
polygon and the clearance at the job site", rear wheels braked and no rear legs
unless a measurement says otherwise. `PHY-011` makes lateral wind and gusts
field-trial-blocking.

**The objection.** The `30–45°` choice moves the feet `0.14 m` to `0.20 m`
sideways — `59 mm` — because the leg stroke is `0.285 m`
(`stabilizer_support_target_m`), and that is worth only about `3 N` of lateral
wind: `23 N` permitted at `30°`, `26 N` at `45°`. The lateral margin is set by
the chassis width, not the angle: the feet land at `(0.492, ±0.322)`
(`p0_robot.urdf` stabilizer origin `0.30/0.13`, `rpy 0.305 0.7854`) and the rear
track is `±0.275`.

**Reproduced** with the study machine (`31.8 kg` base, `5 kg` mast, `0.75 kg`
head, `6.5 m` at `75°`) and the simulated robot's foot positions: the lateral
wind force that preserves the configured `20 N·m` margin at full extension is
about `23 N` at `30°` and `26 N` at `45°`; rearward and forward are about `37 N`.
On the mast's own projected area (`≈0.31 m²`, `Cd ≈ 1.1`) that is roughly
`10–11 m/s` lateral — a strong breeze. The angle choice cannot change that
verdict, and a rear pair would raise it only to about `28 N`, because the rear
feet can be no wider than the front ones; only a wider stance (blocked by the
corridor, next finding), ballast (blocked by the mass finding), or less reach
would.

Nothing states the wind speed. Question 6 owns it and is unanswered,
`development-context.md` records "the limit is a simulation input", and the only
wind scenarios are `20 N` nominal and `340 N` unsafe
(`config/stability/p0-review-scenarios-v1.json`). `340 N` is about `40 m/s` on
that area — a storm the PRD explicitly excludes ("heavy wind ... storms"), and
thirteen times the machine's own lateral limit. So the one P0 wind test cannot
fail for any weather the product claims to work in, and the two-leg decision has
never been bounded by a real case.

A second, quieter problem: the gate is a static point-mass check, so it reports a
`53 N·m` margin at `90°` yaw with full extension even though the mast tip is then
`6.3 m` to the side with nothing under it. `maximum_yaw_rad: 90°` at full reach
is an artefact of the model, not a support result.

**Alternatives.**

- A: state an operating wind limit in the PRD (mean and gust at the machine, e.g.
  `8 m/s` mean / `12 m/s` gust), derive the stability matrix from
  `F = 0.5·rho·Cd·A·v²` in `stability.md`, and make the unsafe case the weather
  that actually happens.
- B: keep the outrigger pair and add the missing lateral support (four legs or a
  rear pair) with a wider stance, accepting the corridor cost.
- C: keep two legs and make extension an explicit inverse function of wind, so
  the machine works shorter in a breeze and the reachable set shrinks visibly
  rather than the machine refusing the job.

**Question for the owner.** Which wind is the operating limit, and is it met with
two legs (A), with added support (B), or by trading reach against wind (C)?

**Answered (owner, 2026-10-31):** A and C together. Full extension works to
`6 m/s` mean and `9 m/s` gust at the machine, reach falls between `6` and
`10 m/s`, and the machine refuses above `10 m/s`; the unsafe P0 case becomes
`12 m/s` mean with `18 m/s` gusts instead of the `340 N` storm.
[hardware ADR 10](../../../docs/hardware/ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)
owns it; the scenario config is a ledger action.

**If answered A.** Add the wind limits to `prd.md`, replace the `20 N`/`340 N`
pair in `p0-review-scenarios-v1.json`, state the derivation in
`stability.md#wind-and-gust`, and close question 6.

---

## HW-5 · hardware/architecture.md `## Water system` + `CLN-002`: `10 L` is seven to ten minutes and a third of the wet mass, sized for the case it cannot serve

**The claim.** The vehicle hose is the normal supply; a `10 L` onboard tank is
"an access reserve where the hose cannot reach", giving "about `7` to `10`
minutes of continuous water-on time" at `1.0–1.5 L/min`; tank work uses a
conservation profile.

**The objection.** The reserve is sized for the elevation that needs it most and
covers less than that elevation. The P0 per-pane estimate is a hard-coded
`0.7–0.8 L` (`orchestration/scenarios/site_navigation.py:498-509`,
`cli/main.py:987-1009`); the mandatory jobs I generated have 18–38 eligible
panes, i.e. `13–30 L`. One house needs two to three tanks, and the rear
elevation — the only case where the hose cannot reach — is itself 10–20 panes.
At the same time the tank is `10 kg`: 31 % of the `31.8 kg` wet study base, half
of the `PHY-002` target, and the single largest discretionary mass after the
battery. It is also `9.996 L` gross before the 3 % headspace the study says it
still needs, so "10 L usable" is not the modelled volume.

The hose boundary is undefined too. "Hose where it reaches, tank where it does
not" has no length, no drag limit, and no maximum distance from the vehicle,
although `stability.md` makes hose drag a stability input and the route planner
would need the same number. A technician with a `30 m` hose and a corner to walk
around is outside every document.

**Alternatives.**

- A: keep `10 L` but make it removable and hand-carried, so the base stays near
  `22 kg` and the reserve is filled at the rear; drop the `20 kg` wet claim.
- B: cut the reserve to `4–5 L` for one rear elevation plus a refill/backpack
  workflow, removing `5–6 kg` of variable mass.
- C: hose-first product: the tank is a two-to-three-minute buffer only, the
  "limited work where the hose cannot reach" claim is deleted, and jobs that
  need a rear elevation are not sold.

**Question for the owner.** Is the reserve one elevation (A), a small buffer with
a refill workflow (B), or a hose-first product where the tank is not a work
source (C)?

**Still open (owner, 2026-10-31).** Tank sizing is a bench question.

**If answered A.** Change `CLN-002`, the water section of
`hardware/architecture.md`, `PHY-002`, the tank model in `layout-v0.json`, and
the per-pane water estimate in the scenario data.

---

## HW-6 · prd.md `AUT-002` + the acceptance ladder: the water, battery and slope budgets in the agreed bar are constants that no requirement or code provides

**The claim.** The acceptance ladder requires an attempt to "stay inside the preregistered
simulation-time, water, and battery budget"; `ENV-007` requires water exhaustion
and action-latency as published inputs; `AUT-002` (P0) requires detecting "low
battery"; `PHY-008` (P2) requires stability to account for tank fill.

**The objection.** None of the quantities exists in P0.

- Water is a boolean. `WaterSetCommand.enabled` is the whole model
  (`adapter.py:616-646`); litres appear only as a per-pane constant summed into a
  job summary (`orchestration/jobs/sequencing.py:117`) and are never compared
  with a tank, a pump or a flow rate.
- Battery has no state. The only occurrence of "battery" in `src/` is
  `estimated_battery_wh` in a job record; there is no level, no state of charge,
  and no low-battery detection, so `AUT-002`'s battery clause and `PWR-003` are
  met by nothing.
- Tank fill is the constant `0.5` in the single-pane scenario
  (`single_pane.py:327`) and never changes during a job, so `PHY-008` is
  satisfied by a number, not by a check.
- Slope is `maximum_slope_rad: 0.12` (`6.9°`), which is the unowned answer to
  question 7 and a silent product narrowing: a `1:8` frontage is the limit for
  mast operation, so every `ENV-005` case on a steeper grade is refused unless the
  scene provides a level landing the machine can actually reach.

The result is a check that cannot fail, sitting inside the qualification bar:
"inside the water and battery budget" is reportable without measuring either,
and `water exhaustion` cannot occur as a failure category.

**Alternatives.**

- A: implement water and energy ledgers as P0 contracts (capacity, flow, per-pane
  draw, remaining-before-pane, exhaustion reason, Wh per action) seeded from the
  study's `256 Wh`, `117.8 W`, `1.0–1.5 L/min`, so the budget is real arithmetic.
- B: delete water, battery and slope from the P0 bar, record them as P2
  field-trial evidence, and stop listing water exhaustion as a P0 failure.
- C: keep the budgets but source them per job from the job specification, so the
  check is arithmetic over declared inputs rather than a measured model.

**Question for the owner.** Does P0 measure water and energy (A), defer them to
P2 (B), or check only declared per-job budgets (C)?

**Still open (owner, 2026-10-31).** The water, battery, and slope budgets are
not decided.

**If answered A.** Add the water and energy contracts to the runtime, wire
`tank_fill_fraction` to consumption, add the slope and wind limits to the
requirement table, and remove the claim that P0 already covers them.

---

## HW-7 · prd.md `MOB-011` + the operating domain: the `0.8 m` corridor cannot hold the deployed legs, and a side pane cannot be cleaned from inside it

**The claim.** The operating domain assumes side access "of about `0.8 m` clear
width as a provisional case"; `MOB-011` (P1) makes a narrow-passage profile a
baseline; `hardware/architecture.md` says "awkward side access is expected on
roughly half of target residential jobs, so a constrained mobility profile is a
baseline case and not an exception".

**The objection.**

- The legs do not fit while working. The machine transits retracted — a `0.4 m`
  chassis and about `0.55 m` across the wheels — so `0.8 m` is a driving
  envelope. The deployed feet span `0.764 m` outside-to-outside (centres
  `±0.322`, `0.06 m` pads), leaving `18 mm` per side in a `800 mm` gap before
  body roll, foot sinkage or wall irregularity. Mast operation *requires* the
  legs, so the profile that exists for the passage cannot be used to work while
  in it.
- Even if it fitted, a side-elevation pane needs yaw near `90°`; at that yaw the
  mast is a `6.3 m` cantilever out of the passage with nothing under the tip, and
  the static gate calls that stable. So the narrow passage buys transit, not work.
  The side elevation has to be worked from the front or rear garden with line of
  sight down the passage, which is a different access requirement.
- "Half of jobs" has no source. The PRD risk row says "about half of target jobs
  have an awkward side passage, gravel, planting, or a blocked rear" — a
  disjunction of four conditions. `architecture.md` drops three clauses and
  derives "narrow side access on half of jobs", which is the number that makes the
  profile a baseline and drives `MOB-011` into P1.
- The P0 `narrow access` quota has no width. `stratum:narrow-access` maps to the
  `dublin-high-wall-narrow-gate` profile; no generator value, validator or test
  measures a passage width, so the quota can neither confirm nor refute `0.8 m`.

**Alternatives.**

- A: keep `0.8 m` as a driving-only profile, state that mast operation is not
  available inside it, work the side elevation from outside the passage, and
  delete the "half of jobs" claim.
- B: measure representative Irish and UK passages before P1 and set the width
  from data, re-sizing the leg stance (`0.55 m` or narrower) so the two match.
- C: drop the narrow-passage requirement and require front or rear access.

**Question for the owner.** Is `0.8 m` a driving envelope only (A), a measured
target with redesigned legs (B), or out of scope (C)?

**Still open (owner, 2026-10-31).** Access width and the narrow-access profile
are not decided.

**If answered A.** Change `MOB-011`, `MOB-012`, `PHY-009`, the narrow-passage
section of `hardware/architecture.md`, and add "mast operation unavailable inside
the narrow envelope" to the stability modes.

---

## HW-8 · prd.md `COM-002`: the price and subscription have no baseline that could show they pay for themselves, and the technician is still on site

**The claim.** `COM-002` supports "about `$4,000` hardware and about `$2,500` per
month rolling subscription"; the product section says "the subscription is the
product as much as the machine is"; the parties table wants "a subscription that
pays for itself"; the MVP business question is whether a company can "remove
enough routine work to justify the purchase and the subscription".

**The objection.** No requirement or report creates the comparison that would
answer that. `AUT-009` measures completion rate, `ENV-007` measures simulated job
time, and nothing measures a human cleaner's time or cost on the same job — so
"pays for itself" is unfalsifiable as written.

More concretely, the machine does not remove the site labour that the price
assumes. The PRD requires a field technician to supervise, intervene and recover,
`PHY-005` requires one person to unload and set up, and passive supervision is
still a person at the site. At `$2,500` per month — roughly a full-time cleaner's
monthly gross cost in this market — the subscription is priced as if it replaced
the person who is still standing there; the saving is fatigue and throughput, not
a headcount.

The hardware number also has no recorded gap. The chassis quote alone is about
`$2.5k` (`architecture.md`), and it predates the reserve tank, the revised camera
set, the full mast assembly, the support legs, final battery sizing and the
study's three `256 Wh` cartridges. A `37.5 kg`, `0.75 m` machine additionally
needs the transport and handling work `PHY-005` concedes. `$4,000` is not a
BOM; nothing records the difference.

**Alternatives.**

- A: keep the numbers as hypotheses and add a required human baseline to
  `ENV-007` and the qualification report (same job, same panes, technician time
  and cost), so the business question has a denominator.
- B: restate `COM-002` as a target BOM with a dated validation point at the end of
  the prototype build, and price the subscription against measured jobs per day.
- C: drop the subscription from the MVP business question and make the first
  product a per-job service, so the MVP measures job economics rather than a
  recurring charge it cannot yet justify.

**Question for the owner.** Does the MVP business case get a human baseline (A),
a BOM-validation point (B), or drop the subscription claim (C)?

**Answered (owner, 2026-10-31):** deferred. The business case is outside P0 and
outside the thesis; the product claim stays unvalidated and no acceptance tier depends
on it.

**If answered A.** Add the baseline to `ENV-007`, the acceptance report, and
the MVP business question in `prd.md`.

---

## No challenge

- **ADR 01 (wheels, not tracks).** The argument is the ground the jobs are
  actually worked from, and the ADR states its own limitation on mud, deep gravel
  and wet grass. It survives the challenge.
- **ADR 03 (lead screw sets elevation, not extension).** Correct on stroke,
  stiffness and collapse protection; the rejection of the earlier CAD implication
  is well argued.
- **ADR 05 (brush and rinse only).** Matches proven water-fed practice and keeps
  one contact problem on the glass. Adding a squeegee before a measured quality
  failure would be speculative complexity.
- **ADR 06 (no mast-tip thrust baseline).** Rightly refuses to let an unmeasured
  active system carry a stability claim.
- **Self-righting as a non-assumption, mast detach as a routine field action,
  tank as reserve rather than a full-job source, and "software never compensates
  for poor mechanical stability"** are all sound, and the last one is the reason
  the wind finding above matters.
- **The packaging study** is the strongest document in this area: it states its
  own gaps, lists the measurements revision 2 needs, and refuses to claim an
  optimality proof. My objection is to the requirement table above it and to the
  P0 config that ignores it, not to the study.

---

## Where the documents and the code disagree

1. **Three chassis geometries.** The study has axles at `±0.27` and wheels at
   `±0.235`; `data-models.md` has a `0.42 m` wheelbase and `0.55 m` track; the
   stability config has rear supports at `(-0.3, ±0.2)` and front at
   `(0.55, ±0.35)`. The articulated robot's feet are at `(0.492, ±0.322)`. Every
   stability margin is computed over a polygon no machine has, and the study's
   `static_*_support_margin_nm` uses the hard-coded `0.55`/`0.35` rather than its
   own axles (`scripts/hardware/render_base_internal_layout.py:122-137`).
2. **Three masses and two centre-of-mass heights.** Config `10 kg` with `z=0.2 m`;
   URDF sum `22.56 kg` with no water; study `21.8/31.8/37.5 kg` with
   `z=0.083–0.089 m`. `stability.md` says the study "seeds the mass and
   centre-of-mass side of this calculation"; the config does not use it.
3. **Extension stroke.** `commands.py:39` and the config allow `6.0 m` on a
   `1.5 m` retracted mast (`7.5 m`); `data-models.md` and the URDF are `0..5 m`
   with a `6.5 m` reach; `elastic_mast.py` caps at `5.0 m`.
4. **Tank volume.** `layout-v0.json` says `usable_capacity_l: 10.0` and the study
   text says the rendered volume is `≈10.0 L` **gross** without the `3 %`
   headspace; the config models `tank_capacity_kg: 10.0`.
5. **`AUT-002` low battery** is P0 in the PRD and absent from `src/`.
6. **Water is a boolean.** No litre model; `estimated_water_l` is a constant per
   pane summed into a record and never checked against a tank.
7. **Tank fill never changes.** `single_pane.py:327` passes a fixed `0.5`, so
   "stability accounts for tank fill" is a constant.
8. **Slope `0.12 rad`** is in the config with no requirement and no owner;
   question 7 is open, and `ENV-005` asks for scenes up to `30°`.
9. **Wind scenarios skip the envelope.** `20 N` nominal and `340 N` unsafe, with
   nothing between, and neither derived from the formula in `stability.md`.
10. **`FakeCleaningSafetyGate.maximum_yaw_rad = 3.14`** contradicts the machine's
    `±1.57` and every real assessment; a fake that is more permissive than the
    machine can mask a yaw refusal in tests.
11. **No `0.8 m` anywhere in geometry or tests.** The narrow-access quota is a
    profile name, not a measured passage.
12. **`_maximum_safe` takes the largest passing sample, not the largest
    contiguous one** (`stability.py:205-220`), and the elevation margin is not
    monotone in the gate's own model (`13 N·m` at `35°`, `36` at `45°`, `110` at
    `75°`, `76` at `90°`, study mass, full extension). `maximum_elevation_rad`
    therefore sits above poses the gate itself refuses, and
    `pane_cleaning.py:349-350` only compares `> maximum`.
13. **`PHY-010`'s three mast cases** are `1.5/5/8 kg`, but the URDF's mast is
    exactly `5.0 kg` (boom `2.5` + stages `0.8/0.7/0.6/0.4`) and the head `0.5 kg`
    against the study's `0.75 kg`, so the simulated pessimistic case does not
    exist as geometry.

---

## The 31 open questions, sorted by what they block

Six questions block a P0 or product decision, and five of those six already have
a silent answer in `config/` — which is why the list reads as open when it is
not.

| Question | Blocks | Silent answer today |
| --- | --- | --- |
| 10. What sub-system budget proves or refuses the sub-`10 kg` chassis? | `PHY-001`, `PHY-002`, handling, transport, price | `chassis_mass_kg: 10.0` |
| 11. What is inside the `5 kg` mast? | the whole stability envelope, reach, outrigger and mass decisions | `5.0 kg` in the config and the URDF |
| 1. Is `6.5 m` reach enough? | reach, domain, the qualification denominator | `6.0 m` stroke |
| 6. What wind defines Dublin non-winter work? | `PHY-011`, ADR 02, every outdoor hour | `20 N` / `340 N` |
| 7. What maximum slope applies? | the `ENV-005` `30°` band, raised frontages | `0.12 rad` |
| 24. What access width covers the segment? | `MOB-011`, `PHY-012`, the narrow profile | `0.8 m` |

The other 25 are bench, field or P2 questions and can stay open without changing
the P0 plan: 2–3 (tank size — answered by 10 L, revisited above), 4–5 and 12–16
(stand-off, brush force, head mass, mast architecture, brush type — bench tests
with a prototype), 8–9 (ground materials, water quality — field trial), 17–20
(setup time, connectivity, remote actions, regulation — P2 design and legal), 21
(jobs per day — downstream of 1, 6 and 10), 22–23 (CAD reuse, field-trial records
— process), 25–29 (mast angle, architecture, mass reduction, outrigger angle —
subsumed by the elevation, mast-scope and wind findings), 30–31 (map-based edge
inference — policy).

Two structural points about the list itself: it has no owner, no decision date
and no "blocks" column, so a reader cannot tell the six that matter from the 25
that do not; and five of the six were answered by whoever wrote `config/` without
changing the PRD, which means the document's "open" label is currently false and
the answers are invisible.
