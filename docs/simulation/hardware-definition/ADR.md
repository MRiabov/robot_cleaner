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

### 02. Accepted motion comes from the represented mechanism

**Decided:** after reset, the only accepted cause of chassis displacement and
heading change is bounded actuation of the wheel joints through wheel-ground
contact; every articulation joint follows the same rule. The P0 drive is
four-wheel skid-steer, because the hardware reference defines no steering
linkage: equal left and right pair targets drive straight, and differential pair
targets curve. A free-base pose or velocity write, a directly assigned joint
endpoint, or a hidden driven body may initialize a test fixture but never counts
as motion. The PRD owns robot composition and the required motion repertoire in
its [P0 robot simulation
qualification](../../product/prd.md#1112-p0-robot-simulation-qualification); the
simulation architecture owns the model and its motion evidence in
[P0 robot model and
motion](../../software/simulation/architecture.md#11-p0-robot-model-and-motion).

**Why:** injecting a free-base velocity cannot show wheel-ground propulsion,
slip, support, or collision, so it cannot qualify a mobile robot.

**Rejected:** free-base injection; Ackermann steering, whose geometry the
hardware reference does not define; a hidden driven collision body.

Superseded in part 2026-10-29 by
[simulation ADR 03](../ADR.md#03-mujoco-replaces-genesis-as-the-simulator-backend):
the Genesis mechanics move to MuJoCo, and the drive and the articulation stand.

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
