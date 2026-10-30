# Hardware definition decisions

Numbered decisions owned by the hardware-definition feature. The entry format is
in [the docs conventions](../../docs-conventions.md#decisions).

### 01. The robot is described in URDF

**Decided:** `p0_robot.urdf` is the single hand-maintained robot description.
Xacro may generate it when repetition warrants; there is no second MJCF copy.
Collision is primitive and inertia is explicit. The simulator backend resolves
its own indices from stable link and joint names, and those indices never leave
the backend. The mast elevation angle is the independent coordinate; the
two-ended elevation actuator is drawn at the 75° reference pose, not modelled as
a loop.

**Why:** URDF keeps link and joint names readable by common robotics tooling,
and those names are the mapping to later hardware.

**Rejected:** MJCF as the source, which carries richer actuator and contact
settings but narrows tooling and invites a second description.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the Genesis loader clauses move to MuJoCo, which loads the same URDF through
`MjSpec`.

2026-07-11

### 02. The robot moves only through its wheels and joints

**Decided:** the robot is one free articulated body, and accepted motion arises
only from its represented mechanism. Four visible, collidable wheels on
continuous joints are driven as left and right pairs (differential skid-steer).
Yaw, elevation, extension, stabilizer, and camera joints are actuated by
controller targets. The cleaning head has a rigid backing and a tufted working
face. Writing a free-base velocity or a final joint position is a test fixture,
never accepted motion. Forward, reverse, curves, and stopping are required;
zero-radius turning is not claimed.

**Why:** free-base injection cannot show wheel-ground propulsion, slip, support,
or collision, so it cannot qualify a mobile robot.

**Rejected:** free-base injection; Ackermann steering, whose geometry the
hardware reference does not define; a hidden driven collision body; a rigid or
visual-only brush block; individually simulated bristles.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the coarse PBD brush volume (one entity, at most 500 particles) becomes a
compliant tuft array. The drive and the articulation stand.

2026-07-14

### 03. The mast bends as a passive reduced rigid beam

**Decided:** the mast bends through passive compliant joints, never through an
assigned deflection. Nominal 0.25 m collision-bearing segments (6 contracted, 16
intermediate, 26 at full reach) each carry two orthogonal hinges with stiffness
`EI/h` and damping `2 ζ sqrt(k J_downstream)`, ζ = 0.70. A stepped
Euler-Bernoulli beam is the independent static reference: 0.1127 m at 6.5 m
reach under a 5 N tip load. The reference section and the load envelope are in
[the requirements](requirements.md#requirements).

**Why:** it measured 0.1256 m against that reference (within 12%), returned
within 0.00014 m in five seconds, did not move with timestep between 0.001 and
0.004 s, and ran on CPU in tens of seconds.

**Rejected:** the analytic beam alone, which has no collision body or recovery;
a native FEM body, which took over 90 s for 3 simulated seconds and could not
mesh a hollow stepped tube.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the hinges become MuJoCo passive joint stiffness and damping, with a physics
step of at most 2 ms.

2026-07-16
