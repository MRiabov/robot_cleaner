# Adhesion cleaning head

The cleaning head is the brush assembly at the top of the mast. The mast
positions it, and the mast presses it against the pane. That press is the part
of the machine that couples mast motion to brush contact: a gust, a joint, or a
flexible mast section arrives at the pane as a change in contact force.

This study asks a different arrangement. If the head holds itself to the pane
with a pressure difference, the brush contact loop closes against the pane, and
the mast becomes a coarse positioner that carries the head from patch to patch.
The questions are what that costs in mechanism, control, and frame handling,
and whether a low-degree-of-freedom arm is enough to clean locally.

The study does not select an architecture, change a requirement, or change a
safety invariant. It records what published machines and research do, separates
what is documented from what is inferred, and names the measurements that would
decide between the arrangements.

## The question

Three questions decide the arrangement:

1. How many degrees of freedom does the cleaning motion need?
2. What closes the contact loop while the brush is on the pane?
3. How does the head find the frame at the distance where it matters?

The answers are not independent. The degree-of-freedom count depends on which
body carries the contact force, the frame sensor depends on which body touches
the pane, and the control loop depends on both.

The third question is a perception and policy question rather than a mechanism
one. It is studied in
[the close-range frame detection study](../../../policy/research/adhesion-head-perception/README.md).

## What the machines do

| Machine | Holds on the pane | Motion | Contact control | Frame sensing |
| --- | --- | --- | --- | --- |
| Skyline Ozmo | No adhesion; the arm presses the pane and the basket carries the load | 6-axis KUKA KR AGILUS-2, about `51 kg`, IP67 | 6-axis force/torque sensor at the brush; path recalculated `200` to `250` times per second | Ouster lidar, spaced cameras, visual odometry, point-cloud stitching; frames from the map and "paint between the lines" |
| Korean gondola robot | No adhesion; the gondola carries the load | 2-DOF manipulator: `150 mm` normal translation and `±13°` tilt, later a 2-DOF parallel mechanism and a 3-DOF parallel disturbance compensator | Force-tracking impedance control with a disturbance observer and sliding mode; series-elastic version measures force without a force sensor; H-infinity vertical error control | Laser and optical sensors; contact |
| 3-DOF-MHRFCR | Four retractable vacuum cups on the lifting platform | 3-DOF XYZ Cartesian module, `10.5 kg`, `1.0 m × 0.6 m` stroke | Dual PLC, S-curve motion; suction cups hold the platform while the module cleans | Ultrasonic array `50` to `300 mm`, contact sensors |
| Serbot GEKKO | Vacuum suction-cup crawler, suspended from the roof | Tracked platform, no arm | Not published | Not published |
| Fraunhofer SIRIUS | Vacuum suckers, gantry-held by cables, no curtain-wall rails | Stride mechanism | Sensor-driven automatic program generation | Facade-structure and obstacle sensors |
| Kite | No adhesion; four cables | Cable winch, four anchor points | Brush pressure compared with its set value every `10 ms`; cable tension adjusted | Programmed building-face map |
| IPC Eagle HighRise | Thruster fans press the wash head to the wall | Vertical hoist only | Constant-pressure thrusters | None published; operator remote |
| BladeBUG | Vacuum-padded feet on six legs | Six-legged platform plus a 6-DOF tool arm | Leg gait, arm | Leading-edge recognition |

Two observations organize the rest of the study.

First, the only shipping high-rise machine with an arm, Ozmo, does not adhere.
It presses the arm against the pane, and it uses that press as a stabilizer for
the basket: the arm stays against the window for an extra half second to keep
the basket from rocking. Its six axes are a general-purpose choice, not a
statement that cleaning needs six. The KUKA case study says six-axis motion
mattered for approaching complex building geometry.

Second, the machines that do adhere are climbing platforms, not arms. GEKKO,
SIRIUS, and the 2025 3-DOF platform put the vacuum on the platform and carry a
short cleaning mechanism. The 2025 paper states the trade directly: Ozmo "lacks
adhesion mechanisms, relying instead on obstacle-crossing wheels beneath the
pod, which induces noticeable swaying during arm operation." Its answer is four
retractable cups on the lifting platform and a 3-DOF XYZ module above them.

This study found no shipping product that puts a suction-adhering brush on a
low-degree-of-freedom arm. The nearest mechanisms are flat crawlers whose brush
or bristle skirt is part of the vacuum seal. Wall-C is the clearest case: its
two circular brushes, `200 mm` and `180 mm`, are simultaneously the cleaning
element and the vacuum seal, and the cups and brushes together form the chamber.
City-Climber uses a bristle skirt with a plastic sheet over the bristles for the
same reason. In both, the "brush that sucks" is a brush ring plus a flexible
lip, not bare bristles: bristles alone do not hold a pressure difference.

## Degrees of freedom

Count the degrees of freedom the task needs, not the degrees of freedom the arm
happens to have.

For a flat pane, a circular brush, and a head that must stay normal to the pane:

- position in the pane plane: `2`
- distance from the pane: `1`
- tilt to stay normal: `2`
- rotation about the brush axis: `0`, because a round brush is symmetric
- rotation about the pane normal: `0` for a round brush, `1` for a wide roller

The task is therefore `5` at most. If the suction cup sets the distance and the
tilt mechanically, the arm supplies only the in-plane position and, for a
non-circular brush, the yaw. That is `2` or `3` active degrees of freedom. The
distance and the two tilts are approach motions, not cleaning motions.

The published counts match that count. A 2-DOF manipulator held contact on a
63-storey building and crossed a `15 mm` frame at `8 m/min`. A 2-DOF parallel
mechanism adjusted distance and contact angle on a scaffold. A 3-DOF parallel
mechanism cancelled horizontal gondola disturbance. A 3-DOF XYZ module covered a
`1.0 m × 0.6 m` patch and crossed a `120 mm` obstacle.

Ozmo's six axes are what a general industrial arm provides. They are useful for
reaching around mullions and deep reveals, and for cleaning the frame faces as
well as the pane. They are not required to move a round brush across flat glass.

For this machine, the natural minimum is three active axes: in-plane `x` and
`y`, plus yaw if the brush is not round, with a passive or compliant normal
axis. A separate 1-DOF approach axis on the mast handles attach and detach. Six
axes become worthwhile only if the head must reach around reveals or clean the
frame faces.

There is a caveat. Fewer degrees of freedom does not mean a lighter or more
forgiving structure. The arm must keep the cup flat while the brush drags
across the pane. A compliant arm that twists under the drag will peel the cup,
and a peeled cup loses more than a cleaning pass.

## How the contact is controlled

The serious machines use nested loops, not position playback.

The outer loop, at `1` to `10 Hz`, owns pane coverage: the building-face map,
the pane polygon, and the order of patches. Ozmo's patent makes the split
explicit. Arm instructions and elevator instructions are temporally intertwined,
the arm has at least six degrees of freedom, the elevator has at least three,
and the two are sent through different interfaces.

The middle loop, at `50` to `250 Hz`, owns contact and path tracking. Two
families appear:

- **Force and impedance control.** Measure the contact force, close a loop on
  it, and let position be the dependent variable. The 2-DOF wall-cleaning
  manipulator holds a constant contact force within a bound while different
  brushes rotate against walls of different shape. The series-elastic version
  measures force from spring deflection and needs no force sensor. Ozmo uses a
  six-axis force/torque sensor at the brush and recalculates the path `200` to
  `250` times per second.
- **Position-based impedance.** Send a position and let the controller yield
  when the force exceeds a threshold. It is used when the arm is stiff and the
  contact is uncertain.

The inner loop, at `1` to `10 kHz`, owns joint current and velocity, vacuum
pressure, and the brush motor.

Adhesion changes what the middle loop regulates. Without adhesion, the arm
generates the normal force, and that force reacts through the mast. The mast is
a cantilever whose tip stiffness falls with the cube of its length, so a long
mast converts a small tip force into a large deflection. A position-controlled
head on the end of that mast has poor force resolution, and every gust or joint
disturbance arrives as a force change.

With adhesion, the pressure difference generates the normal force locally. A
`100 mm` cup at `20 kPa` carries about `157 N`; the same cup at `6 kPa` carries
about `47 N`; a `200 mm` cup at `8 kPa` carries about `251 N`. The arm supplies
tangential motion and resists peel. The contact loop then closes against the
pane, and the mast's compliance is outside it. This is a macro-micro
arrangement: the mast is the slow, coarse macro positioner, the arm is the fast,
fine micro positioner, and the pane is the micro positioner's ground.

That is the control simplification the architecture offers. The mast no longer
has to be stiff enough to hold a force; it has to be accurate enough to put the
head inside the cup's capture envelope. The arm absorbs the rest.

The simplification has three costs.

First, the load path changes. The vacuum pulls the head toward the pane. The
mast and its joints see a load directed toward the pane rather than the push the
current head applies. Whether that load is axial tension or bending depends on
the mast angle, but it is not the load the current structure was sized for. The
joints, the base, and the mast sections must be checked for it.

Second, the cup is a support polygon, not a rigid clamp. It carries high normal
and shear stiffness and low moment stiffness, and it peels. The resultant of
the brush drag, the head weight, and any acceleration must stay inside the seal
area. The same support-polygon reasoning the chassis uses in
[stability](../../stability.md) applies to the cup. Co-locating the brush axis
with the cup axis is the cheapest way to keep the resultant centred; an offset
brush on a small cup is a peel load by construction.

Third, the arm's stiffness matters more, not less. The cup needs the head held
flat within a small angle. A lightweight 3-DOF arm that deflects under the drag
will lose the seal before it loses position.

A sliding cup adds one more control fact. The seal leaks continuously, so the
pressure is a flow equilibrium, not a sealed volume: the fan curve and the leak
curve meet at the operating point. As the arm moves faster or the lip lifts, the
leak rises and the pressure falls. The vacuum loop therefore needs either enough
bandwidth or a feedforward term from arm velocity to fan actuator command. A
large cup is slower to react, because its chamber volume sets the time constant.
Cup size for adhesion trades against sensing bandwidth.

## The frame is a perception problem

The seal is also an edge sensor. As the lip reaches a frame or a gap, the leak
rises, the pressure falls, and the vacuum source draws more flow. The signal is
local to the head and costs no extra sensor, but it is directionless unless the
seal is divided into sectors, and a large chamber is slow. The sensor stack, the
fusion, the failure modes, and the policy decision that consumes them are in
[the close-range frame detection study](../../../policy/research/adhesion-head-perception/README.md).

The hardware side of that trade is the cup. A larger cup gives more normal force
and more peel margin, and a slower pressure signal. The mechanism consequence is
here; the perception consequence is in the policy study.

## Two architectures

The phrase "a suction cup system with a brush" can mean two different machines.

**The cup is the ground; the arm moves the brush.** A suction base fixes to the
pane, and a 3-DOF planar arm, or a 2-DOF SCARA, sweeps the brush across it. The
base carries the reaction moments, so the arm can be light. Pane coverage per
attach is the arm's reach. The head releases, steps, and re-attaches at the next
patch. This is BladeBUG's logic applied to glass: vacuum feet hold the platform,
and a tool arm does the work. It keeps the mast out of the contact loop
completely. The cost is attach and detach cycles, and a base that must resist
peel.

**The brush is the cup; the arm drags it.** The brush and the vacuum cup are one
body, with a lip around the brush. The cup adheres and slides, and the arm only
guides it in the pane plane. This is closer to the description that started the
study. The mechanism is simpler, the pane coverage is continuous within a patch,
and the brush axis can sit on the cup axis. The hard parts are the sliding lip
and frame crossing: a sealed lip cannot ride over a `40 mm` mullion, so the head
either releases and steps or uses a compliant skirt that bridges the frame.

A hybrid is the most promising arrangement. An annular cup around the brush
holds the head; a 3-DOF planar arm on the cup covers a pane-sized patch; the
mast indexes the whole assembly to the next patch. The cup handles adhesion and
the last-centimetre frame sensing, the arm handles the patch, and the mast only
has to get within capture range. Attach and detach happen once per pane rather
than once per stroke.

The load path differs between the variants. In the first, the base carries the
arm's reaction and the mast carries only the base's weight. In the second, the
arm is the strut between the mast and the cup, and the vacuum load passes
through it. The second is mechanically simpler and structurally more demanding.

## What has to be true

Before any of this becomes a design, six things have to hold.

**The seal has to survive water.** A water film is both a lubricant and a leak
path. A lip seal can pump water, and a dry perimeter ahead of the cup helps, but
a sealed low-flow pump will not hold a wet pane. A high-flow impeller that
tolerates leakage is the more robust choice. Wall-C uses two `8 kPa` blowers for
this reason.

**The head has to cross or avoid the frame.** A `15 mm` frame is routine for a
compliant mechanism. A `40 mm` frame is the limit for GEKKO Façade, and SIRIUS
crosses cover strips and ventilation grilles with a stride mechanism. A sealed
sliding cup has no equivalent, so the frame decision is architectural: release
and step, bridge with a skirt, or use segmented cups that keep one seal while
another crosses.

**The force budget has to close.** The vacuum normal force is large compared
with the brush drag. If the seal's friction coefficient is of order one, the
shear capacity is of the same order as the normal force, so traction is not the
limit; peel is. The brush should sit under the cup, and the cup should be sized
from the peel moment, not from the drag.

**The brush pressure must not depend on lip wear.** If the lip sets the brush
stand-off, a worn lip changes the brush contact force. A compliant brush mount,
or a stand-off set by a separate skid, decouples the two.

**The failure modes must be complementary.** A vacuum loss releases the head; a
power loss at the arm may leave it attached but unable to move. HOBOT ships a
UPS for suction and a safety rope; SIRIUS has a fall arrester. The head needs a
check valve or accumulator on the vacuum side and a brake or mechanical lock on
the arm side, plus a secondary retention that does not depend on either.

**Throughput has to be worth it.** GEKKO cleans `360` to `400 m²/h`; Kite cleans
`300` to `800 m²/h`; Ozmo claims about three times a human crew. A
step-and-place suction head will be slower per square metre than a continuous
cable brush. The gain is stability and simplicity, not raw speed. On a
residential pane, where a patch is one pane, the step cost is small; on a
curtain wall it is not.

## What this means for this machine

The current machine is a ground robot with a `6.5 m` mast, not a suspended
high-rise platform. The principle transfers, but the numbers do not.

The mast is the compliant element that couples to brush contact, so the
pane-as-reference argument applies directly. The residential pane is small, so a
single cup and a 3-DOF arm could cover a pane in one attach. The frame is often
deeper than a curtain-wall mullion, and the sill is an obstacle, so the head
must cross, release, or stay above the sill. The mast also carries the head's
weight and the vacuum pull, with no suspension cable to share the load, so the
load-path change is more significant here than on a gondola.

The brush is a compliant tuft bed with a convex contact face, not a flat ring.
Putting a lip around it changes the brush contact: the lip, not the tuft
compression, would set the stand-off. That is a change to the cleaning head, and
it belongs in a document first if it is pursued.

## What I would measure first

1. **Seal drag and leak on wet glass.** Drag force and leak rate against vacuum,
   sliding speed, and water film. This sets the arm's force budget and the cup
   diameter.
2. **Step crossing.** `5 mm`, `15 mm`, and `40 mm` frames. Measure the pressure
   and drag signature at each, and decide whether the lip rides over or the head
   must release. The detection and fusion experiment is in
   [the policy study](../../../policy/research/adhesion-head-perception/README.md).
3. **Pressure-loop bandwidth.** Response to a step leak against chamber volume.
   This sets the approach speed and the cup size.
4. **Mast and arm decoupling.** Compare contact-force variance with a
   position-controlled arm and a force sensor against a pressure-regulated cup
   and a position-controlled planar arm. If the second is much lower, the value
   of the architecture is measured rather than asserted.
5. **Peel margin.** Apply the brush drag at increasing offset from the cup axis
   and find the moment that starts a peel. This decides whether the brush can be
   offset for reach.
6. **Insulating glass deflection.** Vacuum bows the panes of a sealed unit. The
   pressure limit needs a source, not a guess.

## Documented and inferred

Documented by the cited machines and papers:

- the degree-of-freedom counts and the field tests;
- the force and impedance control families, and the `200` to `250 Hz` Ozmo
  replanning;
- the brush-as-seal geometry in Wall-C and City-Climber;
- the load ratings and the vacuum pressures quoted above.

The close-range sensing sources — time-of-flight limits, 2D-scanner window
shape, laser triangulation, and edge-leakage — is in
[the policy study](../../../policy/research/adhesion-head-perception/README.md).

Inferred by this study, and to be measured before they are relied on:

- the two-time-scale benefit of closing the contact loop on the pane;
- the load-path reversal and its effect on the mast and joints;
- the water-film leak trade and the dry-perimeter remedy;
- the claim that a 3-DOF arm is sufficient for a residential pane.

Not found in the search: a shipping product that adheres a brush to the pane
through a low-degree-of-freedom arm, or a published control result for that
arrangement. The closest published design is the 2025 3-DOF platform with four
vacuum cups, which adheres the platform rather than the head.

## Open questions

- Does the product allow the head to adhere, or is the pane only a reaction
  plane? This is a safety and product question before it is an engineering
  one, because a failed seal is a dropped head.
- Is the target flat panes only, or panes with deep reveals and raised frames?
  The answer decides the degrees of freedom and the frame strategy.
- Does the head slide continuously, or attach and step? Continuous sliding is
  faster per patch and harder to seal; stepping is slower and more robust.
- Is the seal dry or wet? A wet seal needs a high-flow vacuum and a dry
  perimeter; a dry seal needs a cloth or squeegee sequence.
- Does the arm carry the cup, or does the cup carry the arm? The first puts the
  vacuum load through the arm; the second puts the arm's reaction through the
  cup.
- What pane coverage per attach is acceptable? It sets the cup diameter against
  the arm reach and the mast indexing.
- What is the allowed response time to a vacuum loss, and what stops the head
  when it happens?
- Is the mast's structure rated for the reversed load, and at which angle?

## Sources

- Skyline Ozmo:
  [Uncrewed Systems](https://www.uncrewed-systems.com/uncrewed-system-brings-the-windows-of-tall-buildings-back-to-their-best/),
  [KUKA case study](https://www.kuka.com/en-us/industries/solutions-database/2022/03/skyline-robotics-fassadenreinigung-roboter),
  [Skyline patent WO2019155473A1](https://patents.google.com/patent/WO2019155473A1/en).
- Gondola manipulators:
  [field test on the 63 Building](https://doi.org/10.1109/ACCESS.2019.2902386),
  [force-tracking impedance control](https://doi.org/10.1109/TMECH.2020.2978251),
  [parallel 2-DOF manipulator](https://www.sciencedirect.com/science/article/abs/pii/S0926580518308720),
  [3-DOF parallel disturbance compensation](https://doi.org/10.1109/ACCESS.2020.2964010),
  [vertical error control](https://www.sciencedirect.com/science/article/abs/pii/S0957415823000016).
- 3-DOF platform:
  [Machines 2025, 13(4), 294](https://www.mdpi.com/2075-1702/13/4/294),
  [mirror](http://www.glassonweb.com/article/design-and-implementation-3-dof-modular-high-rise-facade-cleaning-robot-with-xyz-motion).
- Climbing platforms:
  [GEKKO](https://www.designworldonline.com/skyscraper-window-washing-ripe-for-automation),
  [SIRIUS](https://www.iff.fraunhofer.de/en/business-units/robotic-systems/facade-cleaning-sirius.html),
  [Kite](https://www.kiterobotics.com/en/the-robot/),
  [IPC Eagle HighRise manual](https://www.ipcworldwide.com/us/wp-content/uploads/sites/7/2017/11/High-Rise-Operation-Manual-HR202.pdf),
  [BladeBUG](https://asmedigitalcollection.asme.org/GT/proceedings-pdf/GT2023/87127/V014T37A004/7045989/v014t37a004-gt2023-101713.pdf).
- Brush as seal: [Wall-C](https://doi.org/10.3390/sym12010122),
  [City-Climber](https://cdn.intechopen.com/pdfs/485/InTech-City_climber_a_new_generation_wall_climbing_robots.pdf),
  [adhesion-aware control](https://doi.org/10.3390/sym12010122).
- Survey:
  [glass and facade-cleaning robots](https://link.springer.com/article/10.1007/s40684-019-00079-4).

The frame-sensing sources are in
[the policy study](../../../policy/research/adhesion-head-perception/README.md),
which owns that half of the question.
