# Navigation requirements

## Outcome

The robot moves between window approach poses inside the job site, on a route
that has been checked against the job site edge, the no-go regions, the stop
buffer, the localization confidence, and the freshness of the geometry. When it
cannot prove a route safe, it stops where it is and names the reason.

The position a window face is worked from is searched, not fixed. A position
that cannot stand on the ground it finds, reach the required glass, clear the
building, or hold the per-edge margin is refused with that condition named, and
a window face with no feasible position is not attempted
([the workable window face decision](../../architecture.md#the-workable-window-face-decision)).

## Requirements

| ID | Requirement |
| --- | --- |
| [MOB-008](../../../prd.md#mobility) | The robot navigates and repositions between windows inside the inferred job site edge under human supervision. |
| [MOB-014](../../../prd.md#mobility) | Autonomous and remote-assisted chassis motion stays inside the job site edge and does not enter a public road, a footpath, or a neighbouring property. |
| [MOB-015](../../../prd.md#mobility) | The robot stops before the job site edge when the localization estimate is too uncertain for the configured buffer, and it does not leave when a job ends, on a fault, during recovery, or when connectivity is lost. |
| [MOB-016](../../../prd.md#mobility) | Movement outside the current work region requires local manual transit, a runtime event that records the manual transit, and a rebuilt and validated work region before autonomy resumes. |
| [AUT-008](../../../prd.md#autonomy) | The robot navigates between windows and avoids obstacles under supervision. |
| [MOB-017](../../../prd.md#mobility) | Accepted motion is measured from the chassis: forward and reverse displacement, left and right heading change, stopping, and bounded attitude and support. |
| [ARM-005](../../../prd.md#mast-and-reach) | The window is worked from a searched position, not a constant stand-off: the working position stands on ground that carries the stance and lies inside the stay region, every planned stroke is inside the permitted stroke at its elevation, the boom and brush envelope clear the front elevation, and the pose keeps the per-edge tipping margin across the pass ([ADR 03](ADR.md#03-the-working-position-is-derived-not-a-constant), [05](ADR.md#05-a-working-position-requires-ground-that-carries-the-stance)). |

The feature must hold:

1. One job site frame for the geometry, the localization estimate, the approach
   pose, and the trajectory. A mismatch refuses the trajectory; it is never
   transformed or inferred at the check.
2. A trajectory whose first point is the current localization position and whose
   last point is the approach pose position. Anything else is a different policy
   proposal and is refused.
3. A stay region, zero or more no-go regions, and a stop buffer. Every point is
   inside the stay region, no segment crosses a no-go region, and no part of the
   route comes within the buffer of the job site edge or of a no-go region.
4. A minimum semantic confidence and a minimum localization confidence on the
   geometry and the estimate, and a maximum age on each, in simulation time.
5. A safe in-region terminal pose, reachable by the same checked route, that
   ends an autonomous job.
6. A stable reason for every refusal, and an event for every decision.
7. The same check for an autonomous request and a remote-assisted request. A
   remote request is not a second authority.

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

## Acceptance

### Two reachable windows are visited and the job ends inside

- Given a fixed-seed job site, a current localization estimate, two window
  approach poses, and a matching frame.
- When the workflow validates and drives the route to each pose and then to the
  terminal pose.
- Then each trajectory is authorized, each arrival is recorded with its window
  id and geometry revision, and the run ends at the safe in-region terminal
  pose.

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

- Given geometry in one job site frame and a trajectory or pose in another.
- When the route is validated.
- Then it is refused with `FRAME_MISMATCH`, and no silent remap is attempted.

### A fault or lost connection stops in place

- Given an accepted route in progress.
- When a fault occurs, connectivity is lost, or the job ends.
- Then the robot stops in place, records the reason, and produces no alternate
  route. The terminal pose is reachable only through the same check, from the
  current position.

## Out of scope

- Local manual transit and a physical move, which are a field technician action.
- Semantic inference of the job site edge from an image. Perception owns the
  estimate; this feature owns the enforcement.
- The stability and support authorization during chassis motion and at a working
  position, which the runtime owns. The search reads the planning prior and
  predicts the margin; the runtime gate re-checks the measured stance.
- Global positioning, mapping between job sites, and route planning between one
  property and the next.
- Narrow-passage mobility and its speed and clearance profile, which are P1.
