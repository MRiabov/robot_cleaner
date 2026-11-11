# Robot Base Internal Mass Arrangement Study

- Revision: `base-internal-layout-v2`
- Status: Concept study only; not fabrication or procurement data
- Coordinate frame: `+X` forward, `+Y` left, `+Z` up

## Recommendation

Use a deliberately rear-heavy dry arrangement that becomes approximately neutral
when the `10 L` tank is full:

1. Put a low-profile, baffled tank in the front half of the base, with its
   centre at approximately `X=+185 mm`, `Y=0`, `Z=+68 mm`. It remains behind
   the front body edge and approximately behind the front axle load path. This
   is an access-reserve tank; the normal water source is the vehicle hose.
2. Put the vehicle-hose quick-connect on the rear-starboard face at
   approximately `X=-355 mm`, `Y=-145 mm`, `Z=+135 mm`. Route it forward in a
   protected wet conduit above the rear motor and outside the rear-centre
   battery drawer, then turn inboard to the changeover/check-valve manifold.
3. Use three identical operator-swappable `25.6 V`, `10 Ah`, `256 Wh` LiFePO4
   cartridges, with only one installed at a time. Put the active cartridge in a
   low rear-centre drawer behind the yaw drive. The other two cartridges remain
   offboard until exchanged between jobs or during a safe powered-down pause.
4. Keep the yaw servo and gearbox on the centreline at approximately
   `X=-150 mm`. Give it a sealed dry chimney and conduct heat upward into the
   turret plate and an external finned heat spreader. Do not place a battery
   over it and do not rely on tank water for cooling.
5. Put the pump, strainer, drain and changeover/check valves in a small wet bay
   immediately aft of the tank. The manifold selects vehicle supply or onboard
   reserve without allowing uncontrolled backfill. A sealed transverse
   bulkhead separates this bay from the yaw, battery and power compartments.
6. Put the Raspberry Pi, BMS/contactors/fuses, and motor controllers on a dry,
   removable upper tray over the tank. The tray needs a drip lip, drain route,
   conformal protection appropriate to the final servicing strategy, and a
   conductive path to the outer lid.
7. Keep the four geared drive motors at the corners and the two stabilizer
   mechanisms in the side rails. Their symmetric placement is more important
   than moving a few hundred grams to correct trim later.

![Recommended plan](generated/layout-plan.png)

## Why This Placement Is Preferable

The rear yaw assembly, hose inlet and installed cartridge are permanent
operating masses.
The water is a variable mass of almost `10 kg`. Putting the tank forward uses
its variable mass to correct the rear bias without placing water ahead of the
chassis or relying on it for stability. The smaller single cartridge leaves
more servicing and cooling clearance around the yaw drive than the original
single-route battery envelope.

The resulting preliminary base-only trim is:

| Tank fill | Base mass | CoM X | CoM Z | Front axle static share |
| --- | ---: | ---: | ---: | ---: |
| Empty | `21.8 kg` | `-51 mm` | `89 mm` | `40.5%` |
| Half | `26.8 kg` | `-7 mm` | `85 mm` | `48.7%` |
| Full | `31.8 kg` | `+23 mm` | `83 mm` | `54.3%` |
| Full, retracted `4.5 kg` mast and head | `37.0 kg` | `+30 mm` | `232 mm` | `55.6%` |

These are static arithmetic results from provisional point masses. They do not
include suspension, acceleration, slope, hose drag, wind, slosh transient,
brush contact, structural deformation, or measured support reactions.
The asymmetric rear-starboard plumbing shifts lateral CoM only `1.9-2.8 mm`
across the modeled fill levels, inside the study's `5 mm` lateral limit.

![Fill sensitivity and power budget](generated/mass-power-balance.png)

## Battery Calculation

The four-hour estimate uses an assumed average load of `117.8 W`. The largest
contributors are intermittent chassis drive (`38.4 W` average from a `320 W`
installed allowance), the water pump (`15 W` average), compute/cooling
(`12 W`), and the elevation actuator (`10 W`). Every load and duty factor is in
[`layout-v0.json`](layout-v0.json); these values must be replaced by logged
power measurements.

The arithmetic is:

```text
four-hour load energy = 117.84 W * 4 h = 471.36 Wh
required nominal energy = 471.36 Wh / (0.85 end-of-life * 0.80 usable-to-reserve)
                        = 693.18 Wh
route inventory = 3 * (25.6 V * 10 Ah) = 768 Wh
one-cartridge end-of-life runtime to 20% reserve = 1.48 h
three-cartridge route runtime to 20% reserve = 4.43 h
```

Therefore the route carries three `25.6 V`, `10 Ah` cartridges while the robot
carries only one. The field technician expects two exchanges during a four-hour
powered route under this conservative duty assumption. For scale, Tracer's
current `24 V`, `20 Ah`, `480 Wh` LiFePO4 module is `216 x 150 x 100 mm` and
`4.6 kg`; the product page and technical sheet are linked from
[Tracer Power](https://tracerpower.com/products/batteries/tracer-24v-20ah-lifepo4-battery-module/).
Canbat's current `25.6 V`, `30 Ah`, `768 Wh` reference is approximately
`260 x 168 x 214 mm` and `8.5 kg`, but its `15 A` continuous-discharge rating
and tall case do not suit this concept; it is a mass/energy cross-check, not a
selection
([Canbat CLI30-24 datasheet](https://www.canbat.com/downloads/CLI30-24.pdf)).

The study assigns one third of the earlier `8.5 kg` route-pack allowance to the
installed cartridge: `2.833 kg` in a conceptual `135 x 190 x 75 mm` envelope.
Each cartridge is a complete 8S battery with its own coordinated BMS,
temperature sensing, fuse, keyed blind-mate connector, restrained enclosure and
ingress strategy. The current placeholder is `20 A` continuous and `60 A`
short-surge capability; final limits follow measured motor stall, actuator,
pump and interlock behavior.

### Cartridge exchange workflow

The cartridges are **not hot-swappable**. Exchange occurs only between jobs or
during a deliberate safe pause:

1. Stop the chassis, park/retract working mechanisms and preserve job progress.
2. Open traction and actuator contactors and complete an orderly shutdown.
3. Confirm the pack-present/contactor indicators show a safe removal status.
4. Unlatch and remove the keyed rear cartridge; insert and positively latch the
   replacement.
5. Restart, validate cartridge identity, BMS status, temperature and charge,
   then repeat readiness checks before motion or mast operation resumes.

Raspberry Pi documentation lists `800 mA` typical bare-board active current for
Pi 5 and recommends a `5 V`, `5 A` supply when full peripheral current is
needed. The study's `15 W` compute/cooling rating and separate camera allowance
are therefore reasonable placeholders, not measurements
([Raspberry Pi power documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply)).

## Thermal And Water Zoning

The yaw servo is the most concerning concentrated heat source because it is
enclosed under the turntable and may hold torque for long periods. The preferred
thermal path is:

```text
servo/gearbox housing -> machined mounting plate -> turret plate -> external fins
                                      |
                                  temperature sensor
```

Use thermal conduction through a sealed structure before considering forced
air. Outdoor intake/exhaust vents create water, dirt and condensation paths.
The final servo must be selected from a measured continuous torque-speed-duty
cycle; the inherited `40 N m` and `80 N m` notes are not enough to calculate
losses. Instrument case temperature and winding temperature if supported, and
derate or stop before the supplier limit.

Maintain at least the modeled `10 mm` battery-to-servo horizontal clearance,
then add a non-combustible thermal barrier and the supplier-required air and
servicing clearance. Keep the BMS and pack temperature sensors away from the
servo heat path. Do not make cold tank water a safety-critical heat sink because
tank fill and water temperature vary and condensation would occur at the wet/dry
bulkhead.

The tank should have three transverse baffles or an equivalent anti-slosh
structure, `3%` expansion/headspace beyond the usable `10 L`, a bottom drain,
protected fill/vent routing that cannot spill onto the dry tray, and a level
sensor whose reading feeds the stability calculation. Vehicle supply enters
through the modeled rear quick-connect and a protected starboard conduit; it
reaches a fail-closed changeover/check-valve manifold before either the pump or
reserve tank. The exact hydraulic sequence depends on vehicle supply pressure
and the selected pump, and must prevent tank overpressure and reverse flow. The
rendered rectangular volume is approximately `10.0 L` gross and therefore does
**not** yet include that headspace; a production tank must grow slightly or
reduce usable capacity.

![Longitudinal section](generated/layout-side.png)

## Mass Requirement Conflict

The three-cartridge strategy removes approximately `5.67 kg` from the robot
relative to carrying all `768 Wh` onboard. The deliberately rough budget is now
approximately `21.8 kg` dry before the detachable mast and `31.8 kg` with
`10 L` of water. Only one `2.833 kg` cartridge is installed; all three
cartridges still total the earlier `8.5 kg` route inventory offboard.

The current `<10 kg` dry chassis target therefore remains unmet, but the gap is
smaller and no individual battery exchange requires handling the complete route
energy mass.

This is not a tolerance problem. It requires a product-level choice among:

- make the `10 L` tank removable and separately handled;
- retain the selected three-cartridge exchange workflow;
- reduce reserve-water capacity;
- accept a materially heavier wheeled base and define ramp/lift handling;
- reduce average power and validate whether smaller cartridges are practical; or
- remove/replace major actuators after measured subsystem studies.

The recommended near-term prototype is now a roughly `22 kg` dry study base with
one cartridge installed, while additional component optimization targets a
`15-18 kg` assembled dry robot. One person can roll it on the job site, but the
complete wet base should not be specified as a routine manual lift without a
separate manual-handling assessment.

## Servicing And Safety Details To Preserve

- The single installed cartridge extracts rearward without removing the tank.
- The rear hose quick-connect is offset to starboard so the connected hose and
  protected internal conduit do not obstruct the rear-centre battery drawer.
- The external-supply conduit stays in the wet zone, passes above the rear
  motor with modeled clearance, and terminates at the changeover manifold.
- Hose strain is reacted into the chassis at the rear port, not into the tank,
  pump, valve bodies or internal tubing.
- A mechanical/electrical interlock prevents unlatching before contactors open
  and prevents startup before positive latching and BMS checks complete.
- The tank extracts forward/upward without disturbing battery high-current
  wiring.
- The wet bay has a drain path to ground that cannot cross electronics.
- The supply disconnect and emergency-stop power contactor are accessible
  without opening the wet bay.
- Motor phase/current paths stay short along the side rails; camera and sensor
  wiring cross them once at right angles where practical.
- The yaw heat spreader stays outside the tank and battery load paths.
- Lifting handles attach to the structural frame, not the tank, battery cases,
  or decorative blue shell.

## What The Machine Carries

This is a study, not the machine's parameter file. The mechanism build and the
stability gate read one component list,
`config/hardware/mass-components.json`, which carries these twenty-seven
components plus the parts the study does not describe
([hardware ADR 18](../../../ADR.md#18-one-component-list-carries-the-machines-mass)).
The difference is itemized, not absorbed:

| Part | Mass | Where it comes from |
| --- | ---: | --- |
| This study's twenty-seven components | `21.813 kg` | the table above |
| Two front-wheel steering swivels | `0.08 kg` each | the mechanism, which steers the front pair |
| Elevated camera sleeve and mast | `0.20 kg` each | `ROB-001`'s elevated camera role |
| Stabilizer build over the study's assembly | `0.20 kg` per side | the built leg, foot, and pad against the study's `1.0 kg` |
| **Dry base** | **`22.773 kg`** | |

The centres are the study's, moved into the chassis frame: this document's zero
is the shell's floor, and the chassis frame's origin is the shell's centre,
`0.09 m` above it. The gate counts the stabilizer components where they sit with
the legs deployed, because that is the stance it evaluates. The arithmetic in
this document is unchanged by that: it is the study's own answer, at its own
frame, with the legs stowed.

An engineer who recomputes a mass or a position edits the component list and
reruns the derivations; git is the history, and there is no revision number to
keep in step.

## Reproducible Artifacts

- [`layout-v0.json`](layout-v0.json): all dimensions, masses and duty factors.
- [`generated/layout-v0.glb`](generated/layout-v0.glb): named-component 3D
  mesh.
- [`generated/analysis.json`](generated/analysis.json): calculated scenarios.
- [`generated/layout-plan.png`](generated/layout-plan.png): dimensioned plan.
- [`generated/layout-side.png`](generated/layout-side.png): longitudinal
  section.
- [`generated/layout-isometric.png`](generated/layout-isometric.png): 3D review.
- [`generated/mass-power-balance.png`](generated/mass-power-balance.png): fill
  and power plots.

Regenerate them with:

```bash
uv run --locked python scripts/hardware/render_base_internal_layout.py
```

![Isometric packaging view](generated/layout-isometric.png)

## Required Measurements Before Revision 2

1. Four drive-motor mass, gearbox envelope, stall current and representative
   paving/grass duty traces.
2. Yaw continuous/peak torque, speed, holding duty, gearbox efficiency, case
   temperature and supplier thermal limits.
3. Elevation, extension and stabilizer actuator force-speed-current traces.
4. Vehicle-hose pressure/flow envelope, coupling and bend radius; pump
   pressure/flow/current at brush flow, tank draw and external-supply bypass.
5. Complete battery supplier drawing, discharge curve, BMS limits, ingress and
   certification documents.
6. Tank wall/baffle/headspace volume and measured slosh response.
7. Frame, guards, mounts, harness, hoses, connectors and service-margin mass.
8. Corner scales at empty, half and full tank with mast detached, in travel
   pose, and at restrained cleaning poses.

Until those inputs exist, this arrangement is a strong packaging hypothesis, not
an optimality proof or a safe physical operating envelope.
