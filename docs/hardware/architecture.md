# Hardware architecture

The machine the robot is: a wheeled ground chassis that carries a rotating base,
a telescopic water-fed mast, a cleaning head, two front support legs, four
cameras, a water system, and a battery. It drives to a window, stabilizes,
extends, cleans, retracts, and drives on.

This document owns the machine's arrangements and its physical constraints.
[Mechanism](mechanism.md) owns the mast and the cleaning head,
[stability](stability.md) owns the loads and the interlocks, and
[decisions](ADR.md) owns the choices between alternatives.

## The machine

| Assembly | What it is | Where it is owned |
| --- | --- | --- |
| Chassis | four-wheeled ground platform, `750 mm` by `400 mm` target footprint, `60 mm` clearance target | this document |
| Yaw base | powered turntable carrying the mast assembly | [mechanism](mechanism.md) |
| Elevation | two swivels, a nut-and-bolt actuator, and a structural stop at each end | [mechanism](mechanism.md) |
| Extension | telescopic carbon mast, `6.5 m` reach target | [mechanism](mechanism.md) |
| Cleaning head | brush, rinse jets, compliance | [mechanism](mechanism.md) |
| Support legs | two front outriggers with load-sensed feet | [stability](stability.md) |
| Water | vehicle hose inlet, `10 L` reserve tank, pump, valves, filter | this document |
| Sensing hardware | four cameras, an inertial unit, support and actuator load sensing | this document, [stability](stability.md) |
| Compute and electronics | single-board computer, low-level controller, radios | this document |
| Power | one installed battery cartridge at a time, `24 V` prototype bus | this document |

The arrangement borrows from a compact fire-extinguishing robot: a low outdoor
chassis with a rotating top assembly, hose routing, a remote view, and onboard
power. It differs in what the top assembly does. A fire-extinguishing robot aims
a nozzle; this one presses a brush against glass, holds a contact force, sweeps
a pattern, and stays upright with a long lever extended. Controlled contact and
stability come before chassis ruggedness.

## Chassis

The chassis is wheeled, not tracked. Wheels cost less, are simpler to source and
maintain, are more efficient on paving and tarmac, are easier to clean after a
wet job, and fit a company vehicle. The trade is that wheels are weaker on mud,
deep gravel, wet grass, and uneven garden ground, and are easier to wedge
between paving edges, loose stones, and lawn borders. Tyres are rubber pneumatic
or semi-pneumatic rather than small hard wheels, and the machine runs slowly: it
is a positioning platform, not a transit vehicle.

The footprint is a packaging argument, not a measured optimum. `750 mm` by
`400 mm` is narrow enough for residential side access and long enough to give
pitch stability. The real tension is between four things at once: narrow enough
for a side passage, wide enough for an extended mast, low enough for a vehicle,
and large enough inside for battery, tank, pump, electronics, and cable routing.

Heavy parts sit low and central: battery, water tank, pump, and the actuator
base. Compute and electronics are protected, and mounted high only where cable
routing demands it. Water is the largest variable mass, and the design does not
rely on a full tank for stability.

![Chassis concept draft](images/chassis-concept-draft.png)

The draft is inherited design context: a rotating top, front and rear cameras,
a rough `20 kg` mass note, `40 N·m` minimum and `80 N·m` continuous upward
load torque, `0.65 RPM` rotation, and a chassis quote of about `$2.5k`. It
predates the reserve tank, the revised camera set, the full mast assembly, the
support legs, and final battery sizing, so none of it is a requirement. The
footprint, clearance, and mass targets in
[the product requirements](../prd.md#power-weight-and-transport) govern.

### Narrow-passage mobility

Awkward side access is expected on roughly half of target residential jobs, so a
constrained mobility profile is a baseline case and not an exception. Until
representative Irish and UK job sites are measured, `0.8 m` clear width is
the provisional test case.

At `400 mm` chassis width a straight `800 mm` corridor leaves about `200 mm`
nominal per side. The real margin is smaller: gate hinges and latches,
downpipes, wall irregularity, wheel tracking error, guards, folded support legs,
and bodywork all intrude into the swept envelope. Gate width alone is not the
requirement either; corners, vertical clearance, cross-slope, drains,
thresholds, and protrusions decide whether the route exists.

The attached-mast case adds four rules. The mast travels contracted and held at
its validated elevated pose. Yaw, elevation, and extension are inhibited while
the chassis moves. The brush, the camera package, the mast overhang, cables, and
hose are part of the swept envelope. And entry and exit are straight and slow,
because a narrow corridor does not allow a turn in place with the mast attached.

Where the attached sweep cannot pass, the mast detaches, the base drives through
in its smaller envelope, and the mast is carried and refitted by hand. That
makes the attachment and recalibration workflow a routine field action, not a
workshop procedure.

## Water system

The robot cleans from purified water in two supply modes.

| Mode | Source | Role |
| --- | --- | --- |
| Hose | the cleaning company's vehicle-mounted purified-water system | the normal supply |
| Tank | a `10 L` onboard reserve | access reserve where the hose cannot reach |

Purified water is the baseline input. Tap water is not a normal supply for
streak-free exterior glass. The tank is not presented as a full-job source: at a
conservative `1.0` to `1.5 L/min` it gives about `7` to `10` minutes of
continuous water-on time, which real elapsed work stretches because water is off
during repositioning, alignment, pauses, and travel between windows.

Tank work therefore uses a conservation profile: lower controlled flow where
cleaning quality allows, automatic shutoff between active passes, a
water-remaining estimate before a pane or a group of panes, and an early warning
before the robot enters an access-constrained area it cannot leave with the
water it holds.

The components are a quick-connect hose inlet, the reserve tank, fill and drain
points, a pump or controlled valve, a filter or strainer, flow or low-flow
sensing, a pressure relief or bypass on a pumped supply, a shutoff valve, and a
hose route through the yaw, elevation, and extension assembly that cannot kink,
snag, or wind up destructively.

The tank sits low and central because its placement is a stability decision as
much as a water decision. Slosh, changing fill level, leakage onto electronics,
and fill and drain access are design constraints. A changeover and check-valve
manifold selects vehicle supply or the reserve and refuses uncontrolled
backfill, reverse flow, and external pressure reaching a tank not rated for it.
The reserve tank is the reserve: the vehicle hose remains the primary source for
a whole job.

## Cameras and sensing hardware

Four cameras cover navigation and cleaning.

| Camera | Mounting | Purpose |
| --- | --- | --- |
| Front | low and wide on the chassis | supervised driving, approach, obstacle awareness |
| Rear | rear or rear-side on the chassis | reversing, hose and cable awareness |
| Elevated | retractable mast or slide above the chassis | front elevation context, window detection, pane selection, remote view |
| Head | watertight, on two rods fixed to the mast behind the cleaning head, set back from its forward edge ([ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)) | fine alignment, brush contact, pane edges, cleaning-path input |

The elevated camera deploys upward and retracts for transport and narrow
passages. A simple telescopic mast, manual at first, is the prototype path;
powered retraction waits until the view proves it earns its mass and failure
modes. The cleaning-head camera is the hardest mounting: it watches the brush
contact from behind the mast's forward edge, on two rods at the head's bottom
edge, so its lens must be wide enough to cover the contact face, and its mass
sits at the mast tip. Spray and the water film from the brush still reach the
lens. The mitigations are a lens hood, a hydrophobic or replaceable transparent
shield, cable strain relief, and a low-cost replaceable module.

The head camera has no unobstructed position. A lower lens sits in the water
film and the debris the brush leaves, so it fouls quickly. A higher lens is the
first part to meet a soffit, a deep reveal, or a low overhang above the pane, so
the brush cannot reach the top of the window. A lens in front meets the pane or
the frame before the brush does. A lens behind the head sees the back of the
brush, and moving it farther back trades the obstruction for a wide,
low-resolution view of the head. No position satisfies all four, so the
baseline is the compromise: behind the head at its bottom edge on two rods,
with a fisheye lens and a shield. The bottom edge clears the soffit; the dirty
lens and the mast in the centre of the view remain the gaps
([ADR 19](ADR.md#19-the-cleaning-head-camera-is-set-back-from-the-masts-forward-edge)).

Beyond cameras the machine needs an inertial unit for tilt and fall detection,
support-load sensing at the legs and wheels, actuator position and current
feedback, and water flow or level measurement. [Stability](stability.md) owns
how those signals are combined and which of them the safety decision needs;
[mechanism](mechanism.md) owns the separate question of where the brush
actually is.

## Computing and electronics

On-device compute is minimal: camera capture, video streaming, telemetry
gateway, a relay for accepted actuator commands, local setup, and health
monitoring. A single-board computer of Raspberry Pi class is the assumption, and
heavy inference is not assumed on it for a first version. A local accelerator is
added only after the video and control path is proven.

Safety-critical actuation does not depend on that computer. A microcontroller or
dedicated motor-controller layer owns drive, yaw, elevation, extension, pump and
valve control, limit switches, the emergency-stop chain, the freshness bound,
and the basic fault conditions, because a streaming or Linux process failure
must not remove basic safety behaviour.

Communications cover a local connection for the field technician, remote
supervision where connectivity allows, telemetry, video, and maintenance
access. Wi-Fi
serves local setup and job site use, a cellular modem covers job sites
without usable Wi-Fi, and an external antenna sits as high as the transport
envelope allows.

## Power

The runtime target is four hours of normal use on a rechargeable battery. Sizing
has to cover drive motors, yaw, elevation, extension, pump or valve, compute,
cameras, modem, microcontroller, sensors, and any support-leg or camera-mast
actuator.

The likely architecture is one main battery bus for motors and actuators, a
regulated `5 V` rail for compute and cameras, a regulated `12 V` rail where a
camera, modem, pump, or accessory needs it, a protected low-voltage cutoff,
battery measurement, and fuses or electronic protection per subsystem. A `24 V`
prototype bus with direct-current conversion for compute is the working
assumption; chemistry and voltage follow actuator and pump sizing.

The base packaging study turns the runtime target into a route inventory: three
identical `25.6 V`, `10 Ah`, `256 Wh` cartridges, one installed at a time and
two carried offboard, sized for an assumed average load of `117.8 W` and a
`4.43 h` route after a `20%` reserve and `15%` end-of-life capacity loss. Those
loads are study assumptions to be replaced by logged power measurements; the
arithmetic and every duty factor are in
[the base packaging study](research/base-internal-mass-layout/README.md).
Cartridge exchange is not hot-swap: it happens between jobs or in a deliberate
safe pause, after contactors open, the robot powers down, the replacement
latches, and readiness checks pass.

## Mass and transport

| Quantity | Target | Source |
| --- | --- | --- |
| Chassis dry mass | under `10 kg`, mast excluded | `PHY-001` |
| Chassis operating mass | about `20 kg` with water, mast excluded | `PHY-002` |
| Mast mass | tracked separately from the chassis | `PHY-003` |
| Mast cases for validation | `1.5 kg` unpowered reference, `4.5 kg` design | `PHY-010` |
| Transport | one person unloads, carries or rolls, and sets up | `PHY-005` |
| Handling | handles, lifting points, tie-down points, or fixtures | `PHY-007` |
| Travel envelope | chassis, folded legs, parked head, cameras, guards, and attached mast inside a documented narrow-passage envelope | `PHY-009` |

The packaging study does not meet the dry target and says so, and the machine
now carries its component list rather than a lump: `22.773 kg` dry, `32.753 kg`
at full tank
([ADR 18](ADR.md#18-one-component-list-carries-the-machines-mass)). The study's
own arrangement is deliberately rear-heavy when dry and close to neutral with
the tank full: `21.8 kg` empty, `26.8 kg` half full, `31.8 kg` full, with the
centre of mass moving from `51 mm` behind the axle midpoint to `23 mm` ahead of
it.
With the retracted `4.5 kg` mast and head the mass is `37.0 kg` and the centre
of mass rises to `232 mm`. The `<10 kg` dry target therefore remains unmet, and
closing it is a product-level choice among a removable tank, the cartridge
exchange workflow, less reserve water, a heavier base with a defined handling
method, lower average power, or different actuators. The near-term
recommendation is a roughly `22 kg` dry study base with one cartridge installed,
with component work targeting `15` to `18 kg` assembled.

The consequence for handling is explicit: one person can roll the base on the
job site, and the wet base is not a routine manual lift until a separate
manual-handling assessment says it is. The machine is designed for the cleaning
company's vehicle, not for travel between job sites.

## Prototype build sequence

Each step leaves a machine that can be tested, and the step that follows depends
on it.

1. **Rebaseline the existing design.** Collect old CAD, quotes, actuator
   datasheets, and supplier links. Establish what the chassis quote includes,
   what the `4.5 kg` mast quote includes, and build the first subsystem mass
   budget and mass and stability calculation from `750 mm` by `400 mm`, measured
   mass properties, mast cases, and support geometry.
2. **Chassis and drive.** Validate wheeled movement on paving, concrete, grass
   edge, gravel, and shallow thresholds. Validate one-person unload, battery
   mounting, the electronics enclosure, the emergency stop, and the mobility
   interlock. Validate attached- and detached-mast traversal through a `0.8 m`
   test corridor with gate protrusions, corners, drains, cross-slope, reversing,
   and reduced-clearance stops.
3. **Mast mount and manual cleaning head.** Mount the water-fed mast on a
   non-final support. Validate reach, brush contact, water routing, and cleaning
   quality, and measure loads and deflection before committing to final
   actuators.
4. **Powered yaw and elevation.** Add the servo yaw base and the elevation
   actuator with limit switches, position feedback, current sensing, and
   emergency-stop integration, then test slow controlled contact on a mock
   window.
5. **Telescopic extension.** Add powered or semi-powered extension, close the
   mast architecture decision on full-system and moving-stage mass, validate
   hose and cable routing and head stability, and measure stability at empty,
   half, and full tank.
6. **Cameras.** Add the chassis cameras, the retractable elevated camera, and
   the cleaning-head camera, then validate field of view, water exposure,
   vibration, and cable routing.
7. **Support and recovery.** Measure the restrained wheels-only envelope,
   validate mast operation on the two front legs with direct load sensing, add
   wider or four-leg support only if the two-leg envelope is insufficient, test
   self-righting as a recovery experiment, and test mast-tip thrust assist on a
   restrained rig only if the heavy mast cases remain limiting.

The prototype is ready for integrated software testing when it meets
[the acceptance list](#what-makes-a-prototype-testable).

## What makes a prototype testable

- It transports in a company vehicle and one trained person unloads it.
- It drives slowly on representative house-side ground.
- It rejects chassis drive unless the mast and head are in their validated
  mobility configuration and every support leg is confirmed retracted.
- It holds the mast assembly in a controlled raised position.
- It rejects mast operation until chassis motion is stopped, the drive hold is
  engaged, and both front legs are deployed with confirmed support load.
- It checks the deployed leg geometry and support loads before it uses the
  forward and lateral stability envelope that depends on them.
- It traverses the narrow-passage test envelope in the constrained profile
  without collision, mast sweep outside the envelope, uncontrolled steering, or
  loss of stability.
- It delivers water to the cleaning head from hose or tank.
- It performs repeated controlled brush contact on a test pane.
- It stops drive, mast motion, and water through the emergency stop.
- It reports battery, water, tilt, actuator limits, and faults.
- It carries the camera set without blocking motion or transport.
- It documents its safe limits for reach, slope, tank fill, wind, and leg
  configuration.
