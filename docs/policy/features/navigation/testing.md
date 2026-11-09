# Navigation testing

The end-to-end and integration tests for navigation. Unit tests live beside the
code.

## Integration

These run `SiteNavigationWorkflow` and `DeterministicNavigationGate` against a
fixed-seed job site, the real runtime controller, and the real event sink, in
`tests/general/policy/features/navigation/test_site_navigation.py`.

### An in-region approach is authorized, driven, and recorded

#### Setup

A stay region, a clear route, an estimate above the confidence floor, and one
approach pose inside the region.

#### Exercise

Propose the route, validate it, and drive it.

#### Verify

The decision is authorized with no reason, the arrival event names the window
and the geometry revision, and a zero-velocity actuator command follows the
drive.

### A no-go crossing is refused for both authorities

#### Setup

A route whose segment enters a no-go region.

#### Exercise

Propose it once as an autonomous request and once as a remote-assisted request.

#### Verify

Both are refused with `NO_GO_REGION`, no drive actuator command is forwarded,
and the workflow pauses with the reason and the geometry revision recorded.

### Low confidence, stale input, and the stop buffer each refuse a route

#### Setup

An otherwise valid route, with one input degraded at a time: low confidence, an
old estimate, stale geometry, and a route inside a buffer.

#### Exercise

Validate the route in each configuration.

#### Verify

Each is refused with its own reason. None is accepted with a warning, and none
produces a drive actuator command.

### The end of a job, a fault, and lost connectivity never create an exit route

#### Setup

An accepted route in progress, then a fault, a lost connection, and the end of a
job.

#### Exercise

Continue the workflow to its stop in each case.

#### Verify

The robot stops in place, and the terminal pose is reached only through a route
that starts where it is and passes the same check.

## E2E

Planned, in `tests/qualification/policy/test_site_navigation_motion.py`, on the
simulator backend with the qualified robot revision.

### Measured motion visits both poses and returns inside

#### Setup

A frozen scene manifest, a qualified articulated robot, and a fixed seed.

#### Exercise

Run the two-window scenario with no direct pose write and no fake localization
update.

#### Verify

Forward and reverse displacement, left and right heading change, stopping, and
bounded attitude are measured from the chassis, both poses are visited, and the
job ends at the safe in-region terminal pose
([MOB-017](../../../prd.md#mobility)). A free-base write or an actuator command
without measured motion fails the test.

### The working position stands, reaches, clears, and holds its margin

#### Setup

A generated window, its qualified approach pose, the estimated map's terrain and
support, and the measured mechanism on the built backend.

#### Exercise

Search the stand-off from the approach pose, then report what the chosen
position can reach.

#### Verify

The chosen position stands on support-suitable ground inside the stay region,
keeps every planned stroke inside the permitted stroke at its elevation, keeps
the boom and brush envelope outside the front elevation and the projecting
members, and keeps the predicted per-edge margin at or above its requirement
across the whole pass. A window face with no such position returns a rejection
with the first failed condition, and no position
([ADR 03](ADR.md#03-the-working-position-is-derived-not-a-constant),
[ADR 05](ADR.md#05-a-working-position-requires-ground-that-carries-the-stance)).
