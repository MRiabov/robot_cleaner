# Navigation requirements

## Outcome

The robot moves between the working positions of a job, inside the job site
edge, without a person driving. It knows where it is and which part of the job
site it may occupy, chooses a route it can prove safe, drives it, and arrives at
the window with enough position and heading for the mast. When it cannot prove
the next motion safe, it stops where it is, records why, and never invents an
exit.

At P0 that is the front elevation of an [`EASY`](../../../glossary.md#job-tier)
job: three or four target windows, level or gently sloped ground, and no
route-blocking [job complication](../../../glossary.md#job-complication). At P1
the same capability covers the rear elevation, side access, narrow passage,
uneven ground, and route-blocking complications.

The position a window face is worked from is searched, not fixed. A position
that cannot stand on the ground it finds, reach the required glass, clear the
building, or hold the per-edge margin is refused with that condition named, and
a window face with no feasible position is not attempted
([the workable window face decision](../../architecture.md#the-workable-window-face-decision)).

## Requirements

### P0

| ID | Requirement |
| --- | --- |
| [MOB-008](../../../prd.md#mobility) | The robot navigates and repositions between windows inside the inferred job site edge under human supervision. |
| [MOB-014](../../../prd.md#mobility) | Autonomous and remote-assisted chassis motion stays inside the job site edge and does not enter a public road, a footpath, or a neighbouring property. |
| [MOB-015](../../../prd.md#mobility) | The robot stops before the job site edge when the localization estimate is too uncertain for the configured buffer, and it does not leave when a job ends, on a fault, during recovery, or when connectivity is lost. |
| [AUT-008](../../../prd.md#autonomy) | The robot navigates between windows and avoids obstacles under supervision. |
| [MOB-017](../../../prd.md#mobility) | Accepted motion is measured from the chassis: forward and reverse displacement, left and right heading change, stopping, and bounded attitude and support. |
| [ARM-005](../../../prd.md#mast-and-reach) | The window is worked from a searched position, not a constant stand-off: the position stands on ground that carries the stance, lies inside the stay region, seats every planned stroke, clears the front elevation, and holds the per-edge tipping margin across the pass ([ADR 03](ADR.md#03-the-working-position-is-derived-not-a-constant), [05](ADR.md#05-a-working-position-requires-ground-that-carries-the-stance)). |

### P1

| ID | Requirement |
| --- | --- |
| [MOB-007](../../../prd.md#mobility) | The robot detects or prevents unsafe operation on excessive slope or unstable ground. |
| [MOB-011](../../../prd.md#mobility) | The robot uses a supervised narrow-passage mobility profile for frequent residential side access, with about `0.8 m` clear width as the provisional validation case. |
| [MOB-012](../../../prd.md#mobility) | The narrow-passage profile constrains speed, acceleration, steering, and mast travel, and stops before clearance falls below the validated envelope. |
| [MOB-016](../../../prd.md#mobility) | Movement outside the current work region requires local manual transit or a physical move, a runtime event that captures the manual transit, and an automatically rebuilt and validated work region before autonomy resumes. |
| [ARM-007](../../../prd.md#mast-and-reach) | The robot absorbs small base-positioning error with the mast rather than demanding perfect placement. |

### The P0 capability

The feature must hold:

1. **One frame and one revision.** The geometry, the localization estimate, the
   approach pose, the working position, and the route carry one shared
   `frame_id` for one decision. A mismatch refuses the route; it is never
   transformed, inferred, or silently remapped at the check.
2. **Localization is an estimate, never the simulated pose.** The robot carries
   a position, a heading, a confidence, a capture time, and a frame. It
   initializes from the start pose without a per-job map, is updated from
   measured chassis motion, is corrected against the estimated map when one
   exists, and is re-localized after a view is lost. It does not carry the exact
   simulated pose, spawn truth, or a localization written by the evaluator, and
   a direct fake localization update is not a measurement.
3. **P0 uses the scene's oracle-backed positions; P1 uses the estimated map.**
   At P0 there is no estimated map, so navigation reads the scene's
   oracle-backed job site geometry: the stay and no-go regions, the protected
   scene objects, the terrain traversability, the safe terminal pose, and the
   window and obstacle positions. A P0 navigation result is a route result on
   known geometry, not an estimated-map result. At P1 the estimated map replaces
   the scene source: it is built from the robot's observations, no per-job map
   is supplied by the field technician, and navigation does not read compiled
   scene truth, spawn truth, or the route and cleaning-base candidates the job
   specification declares. In both cases the stay region is the authority for
   what is inside the job site, a neighbouring property is outside it even when
   the source sees its windows, and a new policy observation never widens the
   edge.
4. **The goal is the working position.** Window order selects the window face
   and owns the work queue; navigation does not add to, remove from, or reorder
   it. The goal of a window approach is the window face's feasible working
   position and its heading, not the qualified approach pose alone. The
   approach pose is the search origin; the route ends at the position the mast
   can work from. A window face with no feasible working position is reported
   as not workable with its reason, and the robot does not drive to it.
5. **A goal outside the job site is never a route.** A window face outside the
   stay region or on a neighbouring property is not a navigation goal, even
   when the estimated map detects it and a caller proposes it. The route is
   refused with the outside-region reason, and the feature never widens the
   edge to include it.
6. **The route is produced and checked before it is driven.** In P0 the feature
   produces the route as a fixed rule. At P1 a
   [policy proposal](../../../glossary.md#policy-proposal) from the fast
   execution responsibility may propose the route instead, and the same check
   applies. The route starts at the current localization position and ends at
   the goal, and every point of it is inside the stay region and outside the
   configured stop buffer of the edge and of every no-go region. No segment
   crosses a no-go region. The swept chassis envelope, with the mast in its
   travel pose and the outriggers retracted, clears every obstacle and every
   protected scene object. Every segment is inside the terrain slope,
   cross-slope, step, and roughness the chassis may traverse. A route that
   fails any condition is refused with that condition named; the robot does not
   drive a partial route.
7. **A proposed route is checked, not trusted.** A route proposed by the fast
   execution responsibility, a field technician request, or a remote-assisted
   request passes the same check, including the start point, the goal, the
   frame, the confidence and age of each input, the buffer, the no-go regions,
   the obstacle clearance, and the envelope. A remote request is not a second
   authority.
8. **Authorized motion is bounded and measured.** The robot drives only in the
   mobility mode with the mast contracted and parked, the cleaning head
   secured, and both outriggers retracted, which the runtime enforces. Speed
   and acceleration are bounded by the configured profile; forward, reverse,
   and turning motion are permitted as the route requires. The robot stops at
   the route's end and never continues past it.
9. **Arrival is a measured pose, not an actuator command.** Arrival requires the
   measured position and heading to be inside the tolerance the working-position
   search
   assumed. At P1 the mast may absorb a wider residual
   ([ARM-007](../../../prd.md#mast-and-reach)). The arrival is recorded with the
   window id, the working position, the route revision, and the geometry and
   localization revisions behind it. An accepted actuator command without
   measured arrival is not an arrival.
10. **An obstacle is avoided in the route; an unexpected obstacle stops the
   robot.** A static obstacle, a protected scene object, or an occupied region
   is planned around or the route is refused. An unexpected obstacle, a
   contact, or a changed scene object stops the robot before contact,
   invalidates the route, and forces a re-observation. Within the configured
   recovery budget the feature may produce a new route from the current pose
   through the same check; when the budget is spent, the outcome is a skip, a
   stop, or a request for a remote supervisor. The robot never drives through
   unknown or occupied space.
11. **A refusal stops in place and produces no exit path.** A refusal for
    uncertain localization or geometry, the edge or its buffer, a no-go region,
    a frame mismatch, or a fault stops the robot where it is and records the
    reason with the geometry revision. It does not search for an alternative
    route, a recovery pose, or a way back. A new route may be produced only
    from a valid map and localization, starting at the current pose, through the
    same check
    ([ADR 02](ADR.md#02-a-refused-trajectory-pauses-in-place-and-never-produces-an-exit-path)).
12. **A terminal pose is a route too.** The safe in-region terminal pose is
    reachable from an accepted position only through the same check. At the end
    of a job, on a fault, during recovery, and when connectivity is lost, the
    robot stops and does not leave the job site; it drives to the terminal pose
    only when that route is authorized, and otherwise stops where it is.
13. **Every decision is recorded.** Each route decision emits an event with the
    route revision, the geometry and localization revisions, the window id, the
    decision, and the stable reason. Each arrival and each refusal is visible in
    the job record, with the distance and simulated time of the route. A
    navigation failure is never converted silently into a cleaned pane.
14. **Accepted motion is measured from the chassis.** Forward and reverse
    displacement, left and right heading change, stopping, attitude, and support
    are measured from the created, collision-aware chassis. An accepted actuator
    command, a direct fake localization update, and an injected free-base pose
    do not satisfy this requirement ([MOB-017](../../../prd.md#mobility)).
15. **P0 stays inside the easy job.** P0 covers the front elevation of an
    `EASY` job and ordinary non-blocking scene objects the route must avoid. It
    does not claim rear elevations, side access, narrow passage, route-blocking
    complications, uneven ground beyond the `EASY` slope, a scene-declared
    occupied-site change, manual transit, or a route that needs a person.

### The P1 capability

16. **Rear elevation and side access.** Navigation covers the rear elevation
    through side access. The route passes through the measured side access only
    when the access and the swept envelope fit; a window whose route cannot pass
    is skipped with the access reason rather than forced.
17. **The narrow-passage profile.** In a narrow passage the feature applies the
    narrow-passage profile: it constrains speed, acceleration, steering, and
    mast travel, and it stops before clearance falls below the validated
    envelope. The provisional `0.8 m` clear width is a validation case, not a
    guarantee.
18. **A route-blocking complication removes a route, not the rule.** A vehicle,
    a narrow passage, a restricted approach, or a garden obstruction may remove
    a route or a cleaning base. Navigation plans the remaining route when one
    exists, and a window with no route is skipped with the reason. It never
    plans through the complication.
19. **Uneven ground is a traversability input.** The route check reads the
    terrain class, height, slope, cross-slope, step, roughness, and clearance
    from the estimated map. A segment outside the chassis limit is refused with
    the terrain reason; a slope or support decision that the runtime owns is
    still re-checked there.
20. **A solvable job-site change is handled, not ignored.** A gate, vehicle,
    bin, person, hose, or piece of clutter that changes keeps its identity where
    association still holds, invalidates the affected route and working
    position, and triggers a stop, a re-observation, a replan, a skip, or a
    request for a remote supervisor. The bounded recovery budget in requirement
    10 applies.
21. **Manual transit rebuilds the region.** Movement outside the current work
    region requires local manual transit or a physical move, a runtime event
    that records it, and an automatically rebuilt and validated work region
    before autonomy resumes. The feature does not produce the manual transit and
    does not treat it as an autonomous route.

## Acceptance

### Two reachable windows are visited and the job ends inside

- Given a fixed-seed P0 job site, a current localization estimate, two window
  working positions, and a matching frame.
- When the workflow produces and drives the route to each working position and
  then to the terminal pose.
- Then each route is authorized, each arrival is recorded with its window id,
  working position, and geometry revision, and the run ends at the safe
  in-region terminal pose.

### A neighbour's window is not a route goal

- Given an estimated map that detects a window on the neighbouring property.
- When a route to that window's working position is proposed.
- Then it is refused because the working position is outside the stay region,
  and the robot does not leave its edge.

### The working position clears the building and stands on the ground

- Given a chosen window, its qualified approach pose, the estimated map, and the
  measured mechanism.
- When the working position is searched.
- Then the chosen stand-off keeps the chassis and the deployed outrigger pads on
  support-suitable ground, with the stance inside the stay region, every planned
  stroke inside the permitted stroke, the boom and the brush envelope outside
  the front elevation and the projecting members, and the predicted per-edge
  tipping margin at or above its requirement across the whole pass; a candidate
  that fails any condition is refused with that condition named.
- A window with no such position is reported as not workable with its reason
  rather than swept from a position that fails a condition.

### A route is planned around an obstacle on the direct line

- Given a working position whose straight line from the current pose crosses a
  non-blocking obstacle or a protected scene object.
- When the route is produced.
- Then the route leaves the stay region untouched, goes around the obstacle with
  the swept envelope clear of it, and arrives at the goal; a route that clips
  the obstacle, the edge buffer, or a no-go region is refused.

### A route into a no-go region is refused

- Given a route whose segment enters a no-go region.
- When an autonomous request and a remote-assisted request propose it.
- Then both are refused with `NO_GO_REGION`, no drive actuator command is
  forwarded, and the workflow pauses in place.

### Low confidence and stale input refuse a route

- Given a localization estimate below the minimum confidence, an estimate older
  than the maximum age, or geometry that is stale or future-dated.
- When the route is validated.
- Then it is refused with the matching reason, and the robot does not drive on
  the strength of a guess.

### A route inside the stop buffer is refused

- Given a route that stays inside the stay region but passes closer to the edge,
  or to a no-go region, than the configured buffer.
- When the route is validated.
- Then it is refused with `BOUNDARY_BUFFER` or `NO_GO_BUFFER`, and the robot
  stops before the buffer rather than at the edge.

### A frame mismatch transforms nothing

- Given geometry in one job site frame and a route or pose in another.
- When the route is validated.
- Then it is refused with `FRAME_MISMATCH`, and no silent remap is attempted.

### A blocked route is a skip, not a partial drive

- Given a goal the robot cannot reach without leaving the stay region, entering
  a no-go region, or crossing an obstacle the envelope cannot clear.
- When the route is produced.
- Then no route is produced, the window is skipped with a stable reason, and no
  drive actuator command is forwarded.

### An unexpected obstacle stops and re-plans within the recovery budget

- Given an authorized route in progress and an obstacle that appears on it.
- When the robot detects the obstacle before contact.
- Then it stops, invalidates the route, re-observes, and either produces a new
  route from its current pose through the same check or records a skip, stop, or
  intervention when the budget is spent. It never drives through the obstacle.

### Arrival is inside the working position's tolerance

- Given an authorized route to a working position.
- When the route completes.
- Then the measured position and heading are inside the tolerance the search
  assumed, the arrival event names the working position, and the mast may start
  from that measured pose. At P1 the mast may absorb a wider residual
  ([ARM-007](../../../prd.md#mast-and-reach)). A route that stops outside the
  tolerance is refused rather than corrected by an unmeasured assumption.

### A fault or lost connection stops in place

- Given an accepted route in progress.
- When a fault occurs, connectivity is lost, or the job ends.
- Then the robot stops in place, records the reason, and produces no alternate
  route. The terminal pose is reachable only through the same check, from the
  current position.

### Measured motion visits both poses and returns inside

- Given a frozen P0 scene manifest, a qualified articulated robot, and a fixed
  seed.
- When the two-window scenario runs with no direct pose write and no fake
  localization update.
- Then forward and reverse displacement, left and right heading change,
  stopping, and bounded attitude are measured from the chassis, both working
  positions are visited, and the job ends at the safe in-region terminal pose.

### Narrow side access stops before the envelope

- Given a P1 rear-elevation goal reached through side access.
- When the route is validated under the narrow-passage profile.
- Then the profile constrains speed, acceleration, steering, and mast travel,
  the route passes only while the swept envelope fits the measured clear width,
  and the robot stops before that clearance falls below the validated envelope.

### A route-blocking complication removes the route and the window is skipped

- Given a P1 job with a vehicle, a restricted approach, or a garden obstruction
  that removes the only route to a window face.
- When the route is produced.
- Then the window is skipped with the access reason, no route through the
  complication is produced, and the rest of the job continues.

### A solvable job-site change stops, invalidates, and re-plans

- Given an authorized P1 route and a scene-declared occupied-site change on it.
- When the change is observed.
- Then the robot stops, the route and the working position that depended on it
  are invalidated, and the job takes the expected response for that change:
  replan, skip, stop, or intervention. A change never widens the job site edge.

### Manual transit rebuilds and validates the work region

- Given a robot moved outside its current work region by local manual transit.
- When autonomy is requested again.
- Then the manual transit is recorded as a runtime event, the work region is
  rebuilt and validated from the new position, and no autonomous route starts
  until that validation passes.

## Out of scope

- Semantic inference of the job site edge, the stay and no-go regions, the
  terrain, and the obstacles. Perception owns the estimate; this feature owns
  the use of it and the refusal when it is uncertain or stale. At P0 the scene's
  oracle-backed geometry stands in for the estimate; the estimator is P1.
- Stability and support authorization during chassis motion and at a working
  position. The search reads the planning prior and predicts the margin; the
  runtime re-checks the measured stance.
- Collision authorization and actuator command authorization. This feature
  plans and checks the route; the runtime owns whether an actuator command may
  move the robot.
- The job scope (front elevation only or the front and rear elevations), the
  window count, window selection, the work queue, and when a discovered window
  is selected or allowed to preempt a route, which window order owns.
- Active exploration to find a window that is not visible from the start pose,
  which P0 does not require.
- The cleaning pass and the mast motion after the working position is reached,
  which the cleaning feature owns.
- The learned fast-execution controller at P1. This feature owns the route and
  its check; the controller that follows it is the policy's fast execution
  responsibility.
- Local manual transit and a physical move, which are a field technician action.
- Remote-assisted motion, mast detachment, and fleet routing between job sites,
  which are P2.
- Global positioning and mapping between one property and the next.

## Open questions

- Is the P0 localization baseline wheel odometry from the start pose, or the
  simulator's configured estimate? There is no map to correct against until P1,
  so the answer decides what a P0 navigation result may claim.
- Does P0 accept a re-plan around an unexpected static obstacle, or is every
  obstacle that invalidates an authorized route a stop or a skip until P1? The
  answer changes requirement 10 and the P0 acceptance set.
- What position and heading tolerance must arrival hold, and is it derived from
  the mast's absorbing range, the cleaning planner's stroke envelope, or both?
  The answer adds the tolerance to the data model and the arrival test.
- Does a P0 route ever reverse or execute a multi-point turn on the front
  elevation, or is reverse travel only a P1 narrow-passage behaviour? MOB-017
  measures reverse, but the P0 route may not need it.
- Is `stay region` the same region as the `work region` in
  [MOB-016](../../../prd.md#mobility), or are they two regions with different
  rules? The answer settles the word in the glossary and in the data model.

## Resolved questions

- Does P0 use the compiled scene, passed through the estimator adapter, as its
  estimated map, or does the first navigation acceptance wait for an
  estimated-map implementation? *Answered (owner, 2026-11-02):* P0 uses the
  scene's oracle-backed positions because there is no estimated map; P1 uses the
  estimated map ([requirement 3](#the-p0-capability)).
