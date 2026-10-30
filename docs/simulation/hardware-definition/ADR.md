# Hardware definition decisions

Numbered decisions owned by the hardware-definition feature. The entry format is
in [the docs conventions](../../docs-conventions.md#decisions).

### 01. The robot is described in URDF

**Decided:** `p0_robot.urdf` is the single hand-maintained robot description.
Xacro may generate it once the repetition justifies it; there is no second MJCF
copy. Collision is made of primitives and inertia is written out explicitly.
The simulator backend resolves its own indices from stable link and joint names,
and those indices never leave the backend. The mast elevation angle is the
independent coordinate; the elevation actuator is placed with both ends at the
75° reference pose and is not closed into a loop.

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

**Decided:** the robot is one free articulated body, and accepted motion comes
only from the mechanism it represents. Four visible wheels with collision, on
continuous joints, are driven as a left pair and a right pair, which is
skid-steer. Yaw, elevation, extension, stabilizer, and camera joints follow
controller targets. The cleaning head has a rigid backing and a tufted working
face. Setting a free-base velocity, or setting a joint to its final position,
is allowed in a test fixture only and is never accepted as motion. Forward,
reverse, curves, and stopping are required; zero-radius turning is not claimed.

**Why:** injecting a free-base velocity cannot show wheel-ground propulsion,
slip, support, or collision, so it cannot qualify a mobile robot.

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
assigned deflection. Nominal 0.25 m collision-bearing segments carry two
orthogonal hinges each (6 contracted, 16 at intermediate reach, 26 at full
reach), with stiffness `EI/h` and damping `2ζ√(k·J)`. Here `E` and `I` are the
tube's bending modulus and second moment, `h` is the segment length, `k` is the
hinge stiffness, `J` is the inertia of everything below the hinge, and ζ = 0.70.
The segment length stays nominal at every reach, because squeezing 26 segments
into the contracted mast stiffens it until the step becomes unstable. A stepped
Euler-Bernoulli beam is the independent static reference: 0.1127 m of tip
deflection at 6.5 m reach under a 5 N load. The reference section and the load
envelope are in [the requirements](requirements.md#requirements).

**Why:** it measured 0.1256 m against that reference (within 12%), settled back
to within 0.00014 m of its resting position in five seconds, did not change when
the timestep moved between 0.001 and 0.004 s, and ran on CPU in tens of seconds.

**Rejected:** the analytic beam alone, which has no collision body or recovery;
a native finite-element body, which took over 90 s for 3 simulated seconds and
could not mesh a hollow stepped tube.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the hinges become MuJoCo passive joint stiffness and damping, with a physics
step of at most 2 ms.

2026-07-16
