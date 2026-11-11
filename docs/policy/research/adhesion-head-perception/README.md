# Frame detection at close range

This is the perception half of the adhesion cleaning head study. The
[hardware study](../../../hardware/research/adhesion-cleaning-head/README.md)
owns the mechanism, the degrees of freedom, and the contact loop. This study
owns the question that follows: when the head is against the pane, what does the
policy need to know about the frame, which sensor can prove it, and what may a
model-backed estimator own?

The answer matters before the mechanism exists. A head that adheres changes the
policy's action set: attach, sweep a patch, release, step. Each of those actions
needs a different fact about the frame, and a fact the policy cannot observe is
a decision it cannot make.

## Why close range is different

A building-face image is a good place to find a pane and a poor place to find
the last centimetre of its frame. The glass is transparent and reflective, the
frame is often the only high-contrast feature, and the frame leaves the camera's
field of view as the head approaches. At the distance where the head must decide
whether to attach, release, or step, the camera is looking past the target.

The signals that remain at that distance are geometric and proprioceptive:

- the pressure difference across the seal, and the flow the vacuum source needs
  to hold it;
- the drag force on the head, read from the arm or a force sensor;
- a laser line or a small scanner aimed along the pane, which sees the frame as
  a step rather than as a picture;
- contact force, which arrives only when the head touches something.

This is why the close-range problem is not "train a better window detector". It
is a sensor-fusion and decision problem over signals that are already local to
the head.

## What the policy needs to know

The fields below are a draft for discussion, not a data model. Each one names
why the policy needs it and which estimator could produce it. A field that no
action depends on is not worth estimating.

| Field | Why the policy needs it | Plausible estimator |
| --- | --- | --- |
| Pane polygon | where the cleanable area is, and whether the pane is worth attaching to | coarse map from the mast camera or lidar; the existing pane geometry |
| Frame line set and height | where not to attach, where to stop a sweep, and whether the head can cross | laser line or 2D scanner; coarse map for the prior |
| Head pose relative to the pane | whether the head is flat, inside the pane, and clear of the frame | the arm's kinematics plus a local plane fit; the existing brush-pose estimate where it applies |
| Edge distance and direction | when to stop, release, or step, and which way the frame lies | pressure and leak rate, with a sector seal for direction |
| Head attachment | whether the head is attached, slipping, or detached | pressure, flow, and drag together; a safety input before a policy input |
| Contact force | whether the brush is loaded and whether the head is pressing too hard | force sensor or arm current |
| Applied pane coverage | whether the patch is complete | the existing pane coverage accounting, extended to a patch |
| Confidence and age | whether the fact is good enough to act on | every estimator, as the perception rule requires |

The attachment condition is the field that changes the safety case. A false
"attached" is worse than a false "detached": the first can drop the head, and
the second only costs a retry. It belongs to the runtime's safety input first,
and the policy consumes a summary of it. This study does not move it.

## What each sensor proves

| Method | Useful range | What it proves | What it cannot prove |
| --- | --- | --- | --- |
| Pressure and leak | `0` to `30 mm` | a leak path is near; a raised frame is touching the seal | which direction, unless the seal is segmented; a flush frame with no leak path |
| Grazing laser line or 2D scanner | `5` to `200 mm` | the frame step and its geometry along the scan line | a frame outside the scan line; a flush or negative-slope frame |
| Time-of-flight array | `10` to `300 mm` | a raised frame at a known distance | a frame below about `40 mm`, or a sensor farther than about `15 mm` from the pane |
| Camera or structured light | `50 mm` to `5 m` | the pane polygon, mullions, dirt, and the approach | the last centimetre, glare, reflection, and a frame outside the field of view |
| Force and torque | contact | contact, collision, and the safety stop | anything before contact |

The documented limits are worth keeping in view.

Mantis v2 detects the frame with two time-of-flight sensors on either side of
the robot. The method works only on square windows with a frame around the pane
about `40 mm` high, and it fails when frames are flat or negatively sloped. Its
vision-marker method was the best orientation estimator, with less than `0.8°`
error. That is a clear case of a geometric sensor that is excellent on one
building-face type and absent on another.

A 2D laser range scanner mounted perpendicular to the pane can scan along the
frame, build a pose graph, and close the loop to recover the window shape. It
does not depend on glass transparency, because it measures the frame step. The
cost is motion: the head has to travel the frame to learn its shape.

A 2004 visual sensor used a CCD camera and two laser diodes as a triangulation
sensor to measure distance and orientation to the frame. It states the general
limit: a laser or ultrasonic beam cannot reach a low frame unless the beam is
exactly parallel to the pane. The same geometry limits a line projected from a
head that is not yet flat.

HOBOT ships the close-range signal under the name Edge-Leakage. It detects the
air leak at a frameless edge or a window seal, and a patent in the same line
uses the attached suction cup to detect a frameless edge from the air leak. This
is the same physics that holds the head, so it costs no extra sensor. It is also
a fixed rule, not a learned one.

Skyline takes the other route. Lidar and spaced cameras build a 3D map, the
human operator or the software marks the windows on it, and the arm is told to
clean between the lines. The force sensor handles the last contact. The map is
the coarse fact, and the force is the fine one; nothing learned is required to
find the frame at the moment of contact.

## Geometry or a learned estimator

The policy rule is that a model-backed origin owns a responsibility only when a
measured result shows what it observes, what it produces, what software computes
before and after it, and which downstream behaviour changes. The origin must
also name the fixed rule that could ship without it
([the perception rule](../../perception.md#the-rule-every-estimator-follows)).

A close-range frame detector has a high bar under that rule.

The geometric methods are strong precisely where the learned methods are weak.
A laser line and a plane fit give the frame step in millimetres, with a known
uncertainty, on transparent glass. A pressure signal gives the edge with no
image at all. The frame's line geometry is a strong prior, because mullions are
vertical and horizontal. A learned detector that returns a line the geometry
already knows owns nothing.

There are two places where a learned estimator could own something real:

- **Coarse pane and frame detection on the building-face image**, where
  reflections, shadows, decorative glazing bars, and unusual frames make a fixed
  rule fail. This is the existing target-decision problem, not a close-range
  one.
- **Classifying the frame or the pane condition** when the geometric signal is
  ambiguous: flush versus recessed, sealed versus openable, cleanable versus
  decorative. The output changes whether the policy attaches or steps, so the
  responsibility is real.

Even then, the classifier may not need an image. A small classifier over the
pressure, flow, and drag traces can separate a raised frame from a seal leak
without a camera, and it is cheaper to collect and to explain. That is a
candidate, not a conclusion; the experiment decides.

The risk of a learned close-range detector is distribution shift exactly where
the safety case is weakest: a new building face, a wet pane, a low sun, a frame
the training set did not contain. A fixed rule that fails visibly is easier to
guard than a learned estimator that fails confidently.

## Fusion, uncertainty, and time

No single sensor covers the close-range problem, so the policy needs a small
belief state, not a chain of independent detectors.

The estimate has four parts: the pane plane, the frame line set, the head pose
relative to the plane, and the attachment condition. Each signal updates the
part it can prove and leaves the rest alone:

- the coarse map supplies the pane polygon and a frame prior;
- the laser line refines the frame geometry where it has a line of sight;
- the pressure and flow refine the edge distance near the seal;
- the force confirms contact and bounds the load.

Two properties matter more than the fusion method.

**Latency is part of the fact.** A pressure signal from a large chamber arrives
after the head has moved. A laser line arrives at the scan rate. A camera
arrives at the frame rate. The belief state must carry the age of each input,
and the policy must not act on a stale edge fact at approach speed. The
perception rule already requires an expiry; this is the case that makes it
concrete.

**A missing signal is not a zero.** A flush frame gives no leak, a transparent
pane gives no depth, and a low sun gives no image. The estimate records the
reason and widens the uncertainty; it does not substitute a default. That is the
same rule the policy already applies to occluded and unsupported fields.

A sector seal is the one mechanism change that would help perception directly.
If the lip is divided into sectors, each with its own pressure tap, the sector
that loses vacuum first is the side nearest the edge. The seal becomes a
direction-sensitive tactile sensor, and the direction is what a step decision
needs. This is a hardware change with a perception payoff; the hardware study
owns whether it is worth building.

## What the policy would decide

The policy does not need the frame geometry for its own sake. It needs it to
choose among four actions:

- **Attach.** Choose a point inside the pane, far enough from the frame that the
  seal is not on the frame and the brush covers the corner. The margin is a
  policy parameter, not a sensor output.
- **Sweep.** Cover the patch without crossing the frame. The existing pane
  coverage accounting extends from a pass to a patch, and the frame line set is
  the pane edge.
- **Release and step.** Decide that the patch is done, or that the frame is in
  the way, and move to the next attach point. The edge distance and direction
  are the inputs; the step distance is a mechanism limit.
- **Abort and recover.** Decide that the attachment is lost or the frame is not
  where the map said, and stop. This is the action that makes the attachment
  make it a safety input rather than a convenience.

The current policy proposal carries a pane, an approach pose, a route, and a
pane completion decision. A patch-level action is a new primitive, and adding it
is an architecture change, not something this study can do. The study's job is
to show which facts the primitive would need.

## Evaluation

A close-range frame capability is only real if the policy qualification suite
can fail it.

The scenario matrix should include, at minimum:

- frame heights of `0`, `5`, `15`, and `40 mm`, because the published methods
  change behaviour across that range;
- flush, positive, and negative frame profiles, because the time-of-flight and
  leak methods fail on the flush and negative cases;
- aluminium, concrete, and sealed frames, because the leak and the reflection
  differ;
- a wet pane, a low sun, and a dark building face, because the camera and the
  laser both lose contrast;
- approach speeds of `0.1`, `0.3`, and `0.5 m/s`, because latency becomes a
  decision error at speed.

The metrics should be the ones the decision consumes:

- edge distance error at `1` to `3 cm`, in millimetres;
- edge direction accuracy, which is the input to a step;
- detection latency, from the signal to a usable fact;
- false-negative rate by frame type, because a missed frame is a collision;
- false-positive attachment rate, because a false attachment is a drop;
- pane coverage of the patch against the pane polygon.

The simulation question is the hard one. The current scene can produce pane
geometry and frames, but a suction head needs a leak and attachment description
that the simulator does not have today. Without it, the policy qualification
suite cannot count the capability, and a simulated rate would not mean what the
policy qualification suite means elsewhere. A test rig that records pressure,
flow, drag, and force on real frames is the cheaper source of the close-range
traces; the images are the expensive part, because close-range building-face
images are scarce and carry privacy constraints.

## Read next

- [The hardware study](../../../hardware/research/adhesion-cleaning-head/README.md):
  the mechanism, the degrees of freedom, and the contact loop this perception
  serves.
- [Policy perception](../../perception.md): the rule every estimator follows and
  the fields the belief state carries today.
- [Policy architecture](../../architecture.md): the policy observation, the
  policy proposal, and where authority sits.
- [Policy data](../../data.md): where training and evaluation data comes from.
- [Policy experiments](../../experiments/README.md): how a capability is
  measured.

## Open questions

- Is a close-range frame detector a new model-backed predictor role, or a fixed
  rule that the policy can ship without? The geometric and pressure methods are
  strong enough that the burden is on the learned candidate.
- Does the policy need the frame geometry, or only a keep-out margin and a
  stop signal? The simpler interface is cheaper to estimate and harder to get
  wrong.
- Is the attachment estimate a policy observation or a runtime safety input?
  This study argues for runtime first, with a summary for the policy.
- Is the pane frame a target to clean, or only an obstacle to avoid? Cleaning
  the frame faces changes the required pane coverage and the head's reach.
- Can the simulator represent leak and attachment well enough for the policy
  policy qualification suite to count the capability, or does the capability
  need a separate instrumented rig before it can be claimed?
- Does a sector seal earn its mechanism cost by turning the cup into a
  direction-sensitive edge sensor?

## Sources

- Close-range frame sensing:
  [Mantis multi-sensor orientation](https://pmc.ncbi.nlm.nih.gov/articles/PMC7085780),
  [window shape estimation with a 2D scanner](https://www.mdpi.com/2075-1702/11/2/175),
  [camera and laser diodes](https://www.sciencedirect.com/science/article/abs/pii/S0957415804000650),
  [HOBOT edge-leakage](https://www.hobot.com.tw/hobot-s6),
  [suction-cup edge patent](https://patents.google.com/patent/US10423160B2/en).
- Coarse mapping and the arm:
  [Skyline patent WO2019155473A1](https://patents.google.com/patent/WO2019155473A1/en),
  [Uncrewed Systems](https://www.uncrewed-systems.com/uncrewed-system-brings-the-windows-of-tall-buildings-back-to-their-best/).
- The hardware half:
  [the adhesion cleaning head study](../../../hardware/research/adhesion-cleaning-head/README.md).
- Survey:
  [glass and facade-cleaning robots](https://link.springer.com/article/10.1007/s40684-019-00079-4).
