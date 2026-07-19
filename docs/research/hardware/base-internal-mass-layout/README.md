# Robot Base Internal Mass Layout Study

Revision: `base-internal-layout-v0`  
Status: Concept study only; not fabrication or procurement data  
Coordinate frame: `+X` forward, `+Y` left, `+Z` up

## Recommendation

Use a deliberately rear-heavy dry layout that becomes approximately neutral
when the `10 L` tank is full:

1. Put a low-profile, baffled tank in the front half of the base, with its
   centre at approximately `X=+185 mm`, `Y=0`, `Z=+68 mm`. It remains behind
   the front body edge and approximately behind the front axle load path.
2. Package the battery as one `25.6 V`, `30 Ah`, `768 Wh` LiFePO4 system split
   into two mechanically identical side modules around the rear-centre yaw
   drive. The two modules are one electrical `8S` pack with one pack-level BMS;
   they are not two casually paralleled retail batteries.
3. Keep the yaw servo and gearbox on the centreline at approximately
   `X=-150 mm`. Give it a sealed dry chimney and conduct heat upward into the
   turret plate and an external finned heat spreader. Do not place a battery
   over it and do not rely on tank water for cooling.
4. Put the pump, strainer, drain and valves in a small wet bay immediately aft
   of the tank. A sealed transverse bulkhead separates this bay from the yaw,
   battery and power compartments.
5. Put the Raspberry Pi, BMS/contactors/fuses, and motor controllers on a dry,
   removable upper tray over the tank. The tray needs a drip lip, drain route,
   conformal protection appropriate to the final service strategy, and a
   conductive path to the outer lid.
6. Keep the four geared drive motors at the corners and the two stabilizer
   mechanisms in the side rails. Their symmetric placement is more important
   than moving a few hundred grams to correct trim later.

![Recommended plan](generated/layout-plan.png)

## Why This Placement Is Preferable

The rear yaw assembly and battery are permanent masses. The water is a variable
mass of almost `10 kg`. Locating the tank at the geometric centre would leave
the dry robot strongly rear-heavy and still would not clear the rear turret
drive. Putting the tank forward uses its variable mass to correct that permanent
rear bias without placing water ahead of the chassis or relying on it for
stability.

The resulting preliminary base-only trim is:

| Tank state | Base mass | CoM X | CoM Z | Front axle static share |
| --- | ---: | ---: | ---: | ---: |
| Empty | `27.1 kg` | `-77 mm` | `90 mm` | `35.8%` |
| Half | `32.1 kg` | `-36 mm` | `86 mm` | `43.3%` |
| Full | `37.1 kg` | `-6 mm` | `84 mm` | `48.8%` |
| Full, retracted `5 kg` mast and head | `42.8 kg` | `+4 mm` | `215 mm` | `50.7%` |

These are static arithmetic results from provisional point masses. They do not
include suspension, acceleration, slope, hose drag, wind, slosh transient,
brush contact, structural deformation, or measured support reactions.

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
selected study size = 25.6 V * 30 Ah = 768 Wh
end-of-life runtime to 20% reserve = 4.43 h
```

Therefore a `25.6 V`, `30 Ah` pack is the appropriate starting envelope. A
`24 V`, `20 Ah` pack in the `480-512 Wh` class is a useful early prototype pack
but is not a robust four-hour choice under this duty model. For scale, Tracer's
current `24 V`, `20 Ah`, `480 Wh` LiFePO4 module is `216 x 150 x 100 mm` and
`4.6 kg`; the product page and technical sheet are linked from
[Tracer Power](https://tracerpower.com/products/batteries/tracer-24v-20ah-lifepo4-battery-module/).
Canbat's current `25.6 V`, `30 Ah`, `768 Wh` reference is approximately
`260 x 168 x 214 mm` and `8.5 kg`, but its `15 A` continuous-discharge rating
and tall case do not suit this concept; it is a mass/energy cross-check, not a
selection ([Canbat CLI30-24 datasheet](https://www.canbat.com/downloads/CLI30-24.pdf)).

The study conservatively carries `8.5 kg` of battery mass and allocates two
`250 x 80 x 130 mm` conceptual modules. That split package requires battery-
engineer design and certification. It must have one coordinated 8S BMS, cell-
level temperature sensing, service disconnect, pre-charge where required,
contactors, branch and pack fusing, isolation, crush protection, restrained
mounts, and an ingress strategy. The `60 A` continuous BMS allowance is a
packaging/electrical-design target; final current follows measured motor stall,
actuator, pump, and interlock behavior.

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
then add a non-combustible thermal barrier and the supplier-required air/service
clearance. Keep the BMS and pack temperature sensors away from the servo heat
path. Do not make cold tank water a safety-critical heat sink because tank fill
and water temperature vary and condensation would occur at the wet/dry boundary.

The tank should have three transverse baffles or an equivalent anti-slosh
structure, `3%` expansion/headspace beyond the usable `10 L`, a bottom drain,
top fill/vent routing that cannot spill onto the dry tray, and a level sensor
whose reading feeds the stability model. The rendered rectangular volume is
approximately `10.0 L` gross and therefore does **not** yet include that
headspace; a production tank must grow slightly or reduce usable capacity.

![Longitudinal section](generated/layout-side.png)

## Mass Requirement Conflict

The most important result is that the current `<10 kg` dry chassis target is not
credible with the documented architecture. This deliberately rough budget is
already `27.1 kg` dry before the detachable mast, and approximately `37.1 kg`
with `10 L` of water. Battery alone is carried as `8.5 kg`; the current URDF's
entire homogeneous blue base is only `10 kg`.

This is not a tolerance problem. It requires a product-level choice among:

- make the `10 L` tank removable and separately handled;
- make the battery a separately handled/swappable cartridge;
- reduce reserve-water capacity;
- accept a materially heavier wheeled base and define ramp/lift handling;
- reduce runtime and use rapid battery swaps; or
- remove/replace major actuators after measured subsystem studies.

The recommended near-term prototype is a wheeled `25-30 kg` dry base with a
removable empty tank and removable battery for vehicle loading. One person can
roll it on site, but the complete wet base should not be specified as a routine
manual lift without a separate manual-handling assessment.

## Service And Safety Details To Preserve

- Battery modules extract rearward or upward without removing the tank.
- The tank extracts forward/upward without disturbing battery high-current
  wiring.
- The wet bay has a drain path to ground that cannot cross electronics.
- The service disconnect and emergency-stop power contactor are accessible
  without opening the wet bay.
- Motor phase/current paths stay short along the side rails; camera and sensor
  wiring cross them once at right angles where practical.
- The yaw heat spreader stays outside the tank and battery load paths.
- Lifting handles attach to the structural frame, not the tank, battery cases,
  or decorative blue shell.

## Reproducible Artifacts

- [`layout-v0.json`](layout-v0.json): all dimensions, masses and duty factors.
- [`generated/layout-v0.glb`](generated/layout-v0.glb): named-component 3D model.
- [`generated/analysis.json`](generated/analysis.json): calculated scenarios.
- [`generated/layout-plan.png`](generated/layout-plan.png): dimensioned plan.
- [`generated/layout-side.png`](generated/layout-side.png): longitudinal section.
- [`generated/layout-isometric.png`](generated/layout-isometric.png): 3D review.
- [`generated/mass-power-balance.png`](generated/mass-power-balance.png): fill and power plots.

Regenerate them with:

```bash
uv run --locked python scripts/render_base_internal_layout.py
```

![Isometric packaging model](generated/layout-isometric.png)

## Required Measurements Before Revision 1

1. Four drive-motor mass, gearbox envelope, stall current and representative
   paving/grass duty traces.
2. Yaw continuous/peak torque, speed, holding duty, gearbox efficiency, case
   temperature and supplier thermal limits.
3. Elevation, extension and stabilizer actuator force-speed-current traces.
4. Pump pressure/flow/current at the intended brush flow and bypass state.
5. Complete battery supplier drawing, discharge curve, BMS limits, ingress and
   certification evidence.
6. Tank wall/baffle/headspace volume and measured slosh response.
7. Frame, guards, mounts, harness, hoses, connectors and service-margin mass.
8. Corner scales at empty, half and full tank with mast detached, in travel pose,
   and at restrained cleaning poses.

Until those inputs exist, this layout is a strong packaging hypothesis, not an
optimality proof or a safe physical operating envelope.
