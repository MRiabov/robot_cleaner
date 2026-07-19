# 0012: Coupled Telescope And Measured Tool Pose

Status: Accepted
Date: 2026-07-18
Owner: Robotics
Related requirements: `ARM-013`, `AUT-004`, `ROB-002`, `ROB-004`, `SAF-004`, `PHY-009`
Related architecture: [Hardware architecture](../hardware/architecture.md), [simulation architecture](../software/simulation/architecture.md), [robot runtime architecture](../software/robot-runtime/architecture.md), [robot policy architecture](../software/robot-policy/architecture.md)
Related pull requests: pending

## Context

The P0 Genesis robot represents the mast with yaw, elevation, and four nested
prismatic telescope stages. The existing runtime maps one semantic extension
request onto four independent Genesis position controllers. That representation
is useful geometrically but implies four independently powered extension axes
that the proposed robot does not have. The yaw servo and elevation linear
actuator are separate mechanisms. The physical telescope transmission remains
an open hardware decision between pneumatic and coordinated internal-cable
approaches.

The mast is also elastic. Its cleaning head can move away from the pose implied
by yaw, elevation, and extension because of gravity, cleaning contact, hose
load, lateral wind, and transient vibration. A nominal inverse-kinematics result
therefore cannot be treated as proof that the brush is over glass. The risk is
material: a target or base-pose error of centimetres to metres can place the
head against the facade beside the window, while vegetation or other occupied
geometry can intersect the mast, head, brush, or hose envelope on approach.

P0 needs a simulator-faithful actuation abstraction and a simulator-neutral
feedback contract without prematurely selecting the physical transmission.

## Decision Drivers

- Represent only independently commandable actuator coordinates as powered.
- Preserve the visible and collision-relevant motion of every nested stage.
- Observe mast bending through the actual descendant link pose.
- Fail closed before contact when bounded uncertainty consumes available clearance.
- Keep Genesis APIs and indexes out of policy and runtime contracts.
- Avoid claiming a physical actuator, transmission force, or calibration that
  P0 has not selected or measured.

## Considered Options

### Option 1: Continue controlling every telescope stage independently

This preserves the current implementation and permits arbitrary per-stage
motion. It is rejected because it models actuator authority that the proposed
robot does not have, permits physically inconsistent stage combinations, and
makes controller gains and force ceilings look like four hardware actuators.

### Option 2: Replace the telescope with one long prismatic joint

This gives one actuator coordinate but removes nested-stage movement and the
stage geometry needed for visual, collision, mass, overlap, and elastic
evidence. It is rejected because it weakens the articulated-robot acceptance
contract.

### Option 3: Drive one stage and constrain the remaining stages to equal travel

Genesis URDF mimic constraints couple the follower stages bidirectionally to
one leader coordinate. The four represented joint positions still sum to the
semantic `0-5 m` extension, but only the leader receives position gain, damping,
force range, and command targets. This accurately represents coordinated
extension at the P0 abstraction level while keeping the physical transmission
open.

For Cartesian feedback, nominal forward kinematics alone was considered and
rejected because it omits elastic deflection. The actual cleaning-head/tool pose
must be read from the articulated descendant link after the Genesis step and
published with simulation time, validity, and bounded uncertainty.

## Decision

P0 uses one independently commanded semantic telescope actuator. The first
prismatic stage is the Genesis control leader; stages two through four are
equal-travel constrained followers. A semantic extension request `e` maps to a
leader target of `e / 4`, and the observed semantic extension remains the sum
of all four physical stage positions. Followers are measured and checked
against their limits but never receive independent controller configuration or
commands. Direct state placement of all stages is allowed only during scene reset.

This is a coordinated-extension simulation abstraction, not selection of a
pneumatic, winch, cable, or other physical transmission. The leader force limit
is a versioned simulation-controller ceiling and must not be presented as a
physical actuator rating or distributed across imaginary stage actuators.

The simulation adapter publishes both the measured cleaning-tool pose and an
ordered mast centerline from the actual elastic bend-station/descendant links
after elastic and contact dynamics. Each contract includes the world/reference
frame, simulation timestamp, validity, and conservative position uncertainty;
the tool contract also includes orientation and velocity. An endpoint alone
cannot prove clearance for a curved mast. Nominal analytic inverse kinematics
remains a feed-forward target generator; measured Cartesian feedback closes
execution.

The existing semantic `elevation_rad` coordinate is the Genesis joint's tilt
away from its vertical home axis: `0` is upright and `pi/2` would be horizontal.
Stability, wind transformation, inverse kinematics, and rendering must use that
same convention. User-facing height above ground may be reported as
`pi/2 - elevation_rad`; it must not be substituted into the joint contract.

Mounted-cleaning authorization must validate a conservative swept envelope for
the mast, cleaning head, brush, and declared hose allowance against facade,
frame, vegetation, protected-object, and other obstacle geometry. Clearance is
reduced by target, base-pose, tool-pose, geometry, elastic-deflection, and wind
uncertainty. Approach begins water-off at a safe normal backoff and advances in
bounded Cartesian increments. The initial route lifts away from the facade
before approaching the upper backoff. The asymmetric tool envelope follows the
measured terminal mast tangent and predicted target axis; the separate mast
envelope has a flat terminal end instead of extending a capsule beyond the
cleaning head. Unexpected contact, invalid/stale feedback,
excessive tracking error or deflection, insufficient clearance, or wind/load
outside the stability envelope causes a structured halt and retreat/pause; it
cannot be accepted as cleaning contact.

## Consequences

### Positive

- Runtime actuator semantics match the proposed mechanism topology.
- Retraction follows the same coupled constraint as extension.
- The policy observes the head displacement caused by mast non-rigidity.
- A metre-scale localization or target error cannot be hidden by joint-target convergence.
- Trees and facade geometry participate in predictive clearance rather than
  relying on collision response after impact.

### Negative Or Cost

- Existing four-controller Genesis evidence must be rerun and superseded.
- Mimic-constraint behavior and controller lifecycle require focused Genesis tests.
- Tool-pose and swept-envelope contracts add state, uncertainty propagation,
  and failure modes to M3/M5 integration.
- Equal stage travel is a provisional P0 abstraction and may change after a
  physical transmission and telescope sequencing mechanism are selected.

### Follow-Up Work

- Reaccept M3 articulation and elastic-load cases with the coupled mechanism.
- Add measured tool-pose observations and prove they follow elastic deflection.
- Publish and validate the measured flexible centerline used by M5 clearance.
- Bind scenario wind to the elastic mast load and stability inputs.
- Add M5 guarded Cartesian approach and swept-clearance authorization using M8
  facade/window/vegetation geometry.
- Recreate product-owner review video after the mechanism and safety gates pass.

## Validation And Revisit Trigger

Validation requires one Genesis entity in which the leader extends and retracts
all followers without direct follower commands; every stage remains within its
limit; the semantic coordinate remains monotonic and within terminal tolerance;
and stop, timeout, and reset behavior remain finite. A wind/contact load must
change the measured tool pose consistently with the elastic observation, and a
test must reject a nominal window target whose uncertainty-inflated swept
envelope intersects wall or vegetation geometry.

Revisit equal travel when the physical telescope transmission, stage sequencing,
or measured extension/load relationship is selected. Revisit uncertainty and
clearance bounds after calibrated sensor, mast, wind, hose, and brush data exist.
