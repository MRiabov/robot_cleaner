# Guardrails and the human policy plan

Status (2026-11-01): planning only. No specification or code change has landed.
Issue [#297](https://github.com/MRiabov/robot_cleaner/issues/297) is the trigger.
[#294](https://github.com/MRiabov/robot_cleaner/pull/294) merged the presented
support sequence; [#295](https://github.com/MRiabov/robot_cleaner/pull/295) is
open and supplies the rigid upper elevation stop; #300 records why the stroke
ends are the stops.

This plan replaces the enforcement proposal in #297. The defect there is real,
but the framing was wrong: it described "manual" and "autonomous" as two command
paths, and proposed a second envelope for entry and return. Both are wrong. There
is one entrypoint, every producer is a policy, and the elevation has one envelope.

## The decision this plan implements

Owner direction, 2026-11-01, on #297:

1. The human is a policy. The field technician and the remote supervisor produce
   [policy proposals](../../docs/glossary.md#policy-proposal) like the autonomy
   policy does; a person's action is one input to a decision and a major one, not
   an authority that stands outside the checks.
2. The human policy has inputs, not authority. A local control panel, a viewer's
   keys, a manual-verification script, and a remote teleop link are control
   surfaces of one human policy. Each is an input; none is a path to an actuator.
3. Guardrails bind every policy. Whatever produced an
   [actuator command](../../docs/glossary.md#actuator-command) — autonomy, the
   field technician, the remote supervisor, or a script — the same fixed-rule
   checks decide whether it runs. A script cannot be more privileged than a key
   press.
4. Entry is one guarded entrypoint. Every producer, including a setup action,
   reaches the machine through the same authority path. No script, viewer, test,
   or policy calls an adapter's setup function directly.
5. The elevation envelope is the working band, `30` to `80` degrees above the
   ground, with no reserved sub-band. The linear elevation actuator's stroke
   sets both ends: it cannot retract past the floor or extend past the ceiling.
   Nothing can hold the mast between `80` and `90` degrees above the ground.
   There is no stowed-upright pose at `90` degrees and no entry or setup
   exception below the floor.
6. Guardrails are tiered by the capability they first serve. P0 is the basic
   defence against tipping over and uncontrolled motion: the mechanism envelope,
   the drive and mast exclusion, the support interlock, and a bounded approach
   that slows before a limit. P1 adds the property and cleaning-result limits as
   they are decided. `ARM-004` stays P2.

The decisions this depends on:

- [Hardware ADR 07](../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)
  — the working band is `30` to `80` degrees above the ground. The elevation is
  always quoted to a person as an angle above the ground; the joint coordinate
  and its conversion are
  [hardware-definition ADR 05](../../docs/simulation/hardware-definition/ADR.md#05-mast-elevation-is-forward-tilt-from-vertical)'s.
- [Hardware ADR 11](../../docs/hardware/ADR.md#11-the-elevation-stop-is-the-end-of-the-actuator-stroke)
  — the nut-and-bolt actuator between two swivels ends its travel at the band,
  so both stops are the end of the stroke and no pose outside the band is
  reachable. Recorded in #300.
- [Hardware ADR 03](../../docs/hardware/ADR.md#03-the-lead-screw-sets-mast-elevation-not-extension)
  — the elevation is a short-stroke linear actuator, not the telescopic
  extension.
- [Hardware-definition ADR 04](../../docs/simulation/hardware-definition/ADR.md#04-mast-elevation-is-the-independent-coordinate)
  and [05](../../docs/simulation/hardware-definition/ADR.md#05-mast-elevation-is-forward-tilt-from-vertical)
  — `mast_elevation` is the independent revolute coordinate, quoted as forward
  tilt from vertical.
- [Runtime ADR 02](../../docs/runtime/ADR.md#02-one-simulator-neutral-port-sits-under-the-authority)
  — one simulator-neutral port sits under the authority.
- [Command-authorization ADR 01](../../docs/runtime/features/command-authorization/ADR.md#01-control-authority-is-a-source-label-with-precedence-not-authentication)
  — `LOCAL`, `REMOTE`, and `AUTONOMY` are source labels with precedence.
- [Runtime architecture](../../docs/runtime/architecture.md#flow) — the ordered
  check and the refusal reason codes.
- [Policy architecture](../../docs/policy/architecture.md#where-authority-sits)
  — the runtime owns whether a policy proposal may move the robot.

## What is wrong today

The code and the documents disagree with the mechanism, and one setup path
bypasses the authority.

| Where | What it says or does | Why it is wrong |
| --- | --- | --- |
| [hardware-definition data models](../../docs/simulation/hardware-definition/data-models.md) | `mast_elevation` joint stops `0` to `1.047 rad`, and `0` is "the stowed upright pose" | The actuator cannot retract past the band floor, so `0` is unreachable. The same claim appears in the elevation controller row. |
| [manual models](../../src/robot_cleaner/runtime/features/control_loop/models/manual.py) | `MAST_ELEVATION_MIN_RAD = 0.0`, with a comment that the lower stop stays at the stowed pose | The joint stop is not the operating limit; the band floor is both. `MAST_ENTRY_ELEVATION_RAD = 0.08` and the `0` home target are unreachable poses. |
| [command authorization](../../src/robot_cleaner/runtime/features/command_authorization/authorization.py) | The mast envelope is `0.0` to `1.047 rad`, which includes `80` to `90` degrees above the ground | The machine cannot reach that pose and must not hold it. |
| [kinematics](../../src/robot_cleaner/simulation/hardware_definition/kinematics.py) | The IK clamp is the full `0.0` to `1.047 rad` stop range, and the seed list starts below the floor | It solves for poses the mechanism does not have. |
| [MuJoCo backend](../../src/robot_cleaner/simulation/mujoco/backend.py) | The spawn field allows `ge=0.0`, and the default spawn is below the floor | The scene spawns a pose outside the actuator stroke. |
| [manual loop](../../src/robot_cleaner/runtime/features/control_loop/manual_loop.py) | `_apply_deployment_pose` and `_setup_stabilizers` call `set_stabilizers` and `prime_support` on the machine | The setup sequence bypasses `RuntimeController` and the safety gate. |
| [window cleaning](../../src/robot_cleaner/policy/features/cleaning/window/cleaning.py) | `prepare_window_cleaning` calls `set_outrigger_anchor`, `set_parking_brake`, `set_stabilizers`, and `prime_support` on the machine | The policy drives adapter setup actions directly. |
| [glossary](../../docs/glossary.md) | No entry for the human policy or the control source | The PRD and the architecture cannot state the rule in the tree's words. |

The manual loop and the policy already reach the actuator path for ordinary
motion through `RuntimeController`; the setup actions are the remaining bypass.
That is why #297 showed a near-horizontal mast with the boom at `10` to `20`
degrees: the envelope was the joint stop and the band was only a comment.

## PR 1 - The specification states the guardrail ladder and the corrected stop

Goal: a reader learns from `docs/` that the human is a policy, that one
entrypoint is guarded, and that the elevation has one envelope with a hard floor.

In scope:

- [The product requirements](../../docs/prd.md): a new `### Guardrails`
  requirement section, and the MVP and acceptance bullets corrected from "no
  policy proposal can override" to "no policy input can override". Proposed
  requirements, priority per the owner's 2026-11-01 direction:
  - `GRD-001` (P0): every actuator command passes the same command-authorization
    and stability checks whatever produced it — the autonomy policy, the field
    technician, the remote supervisor, or a script. A control surface, a script,
    or a refused check is never a second path to an actuator.
  - `GRD-002` (P0): the P0 guardrail is the mechanism envelope, the drive and
    mast exclusion, the support interlock, and a bounded approach that slows
    before a limit. The machine refuses a pose outside the envelope and does not
    arrive at a limit at full speed.
  - `GRD-003` (P1): the P1 guardrail adds the property and cleaning-result
    limits as they are decided. `ARM-004` stays P2 and no priority moves in this
    plan.
- [The glossary](../../docs/glossary.md): `Human policy` under Policy, and
  `Control source` under Enums. `Human policy` states that the local control
  panel, a manual-verification script, a viewer's keys, and a remote teleop link
  are its inputs, and that it produces actuator commands under the same checks
  as the autonomy policy. `Control source` names `LOCAL`, `REMOTE`, and
  `AUTONOMY` and their precedence.
- [The runtime architecture](../../docs/runtime/architecture.md): the context
  and flow name two policies, not three actors, and one guarded entrypoint.
  Setup actions are named as typed requests on that entrypoint.
- [Runtime ADR 03](../../docs/runtime/ADR.md): one entrypoint for every policy.
  The human policy's inputs are control surfaces; a script is an input adapter,
  never a driver; guardrails attach to the entrypoint, not to the producer.
- [Command-authorization ADR 02](../../docs/runtime/features/command-authorization/ADR.md):
  the mast envelope is the working band, not the joint stops. No source gets a
  wider envelope, and no pose below the floor is admitted for entry, return, or
  setup.
- [Command-authorization requirements](../../docs/runtime/features/command-authorization/requirements.md):
  one requirement row for the band and one for the setup entrypoint, with the
  failure case.
- [hardware-definition data models](../../docs/simulation/hardware-definition/data-models.md):
  the joint stops become the band, `30` to `80` degrees above the ground; the
  travel pose stays at `75` degrees; and the elevation controller row stops
  claiming a stowed pose at `90` degrees.
  [Hardware ADR 11](../../docs/hardware/ADR.md#11-the-elevation-stop-is-the-end-of-the-actuator-stroke)
  and [the mechanism](../../docs/hardware/mechanism.md) already record why the
  stroke ends are the stops (#300); this PR makes the simulated description
  agree with them. The existing [hardware todo](../../docs/hardware/todo.md) row
  "Mast elevation and stroke limits" owns re-limiting the joint travel and
  rerunning the geometry and motion review.
- [The policy architecture](../../docs/policy/architecture.md#where-authority-sits):
  one sentence that the human is another policy and the runtime applies the same
  list to it.

Out of scope: any code change, any envelope constant, and any scene or spawn
value.

Acceptance: the documentation gate passes; `rg` finds no document claiming a
stowed, entry, return, or mobility pose above `80` degrees above the ground;
every new requirement is referenced by the row that implements it.

## PR 2 - Setup actions join the guarded entrypoint

Goal: the anchor, parking brake, outrigger deployment and retraction, and the
support preload are typed requests that pass the controller and are recorded as
setup actions, so no policy or loop calls an adapter's setup function.

In scope:

- A typed setup request and one port function, on the same port that already
  carries drive, mast position, mast velocity, water, and halt. A runtime ADR
  entry records the port change, because
  [runtime ADR 02](../../docs/runtime/ADR.md#02-one-simulator-neutral-port-sits-under-the-authority)
  currently fixes the port at four execution functions and one halt.
- The controller checks the physical mode, the sequence, the freshness, and the
  elevation envelope for a setup preload, and logs the action and its refusal.
- The manual loop and `prepare_window_cleaning` call the controller. The
  `getattr(machine, "set_stabilizers", ...)` and `prime_support` calls are
  deleted.
- A fake adapter implements the setup path for simulator-neutral tests.

Out of scope: changing the entry sequence's timing or pose, which #294 settled.

Acceptance: a policy that asks for an out-of-envelope preload is refused with a
reason code and reaches no adapter; the recorded run shows the setup action as a
runtime event, not as a direct write; `rg` finds no call to a backend setup
function outside the command-authorization module and the adapter.

## PR 3 - One elevation envelope and a bounded approach

Goal: every source is bounded by the working band, `30` to `80` degrees above
the ground, the integration slows before the floor and the ceiling instead of
hitting them, and no spawn, seed, home, or default pose sits outside the band.

In scope:

- Replace the joint-stop constants with one band definition, and use it in the
  manual targets, the velocity integration, the command authorization envelope,
  the IK clamp and seeds, the backend spawn field, the default spawn, and the
  home target.
- Derive the ceiling from the same band so
  [hardware ADR 07](../../docs/hardware/ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)
  is the one home for the numbers.
- Add a braking distance to the envelope: a velocity target that cannot stop
  inside the band is reduced or refused, and a target within the braking
  distance is clamped to a rate that stops at the stop.
- Update the manual `0` home target and `MAST_ENTRY_ELEVATION_RAD` to a pose
  inside the band; the support preload and the mobility hold are already inside
  it.

Out of scope: the mechanical contact pair in
[#295](https://github.com/MRiabov/robot_cleaner/pull/295), the presented
entry sequence in #294, and the joint-stop and geometry review that the
[hardware todo](../../docs/hardware/todo.md) row already owns. This PR moves the
software envelope and the spawn, seed, and home defaults; PR 1 states why the
joint travel is the band.

Acceptance: a position command below `30` degrees above the ground is refused
from `LOCAL`, `REMOTE`, and `AUTONOMY` with the same reason; a velocity command
toward the floor stops at `30` degrees and does not overshoot it in simulation;
no spawn, seed, or home target lies outside the band; the failure cases are
tests named after the requirement.

## PR 4 - The entrypoint check and the reach measurement

Goal: a direct path to an actuator fails a repository check, and the product
answer for the lowest pane is measured under the corrected band.

In scope:

- Extend the import-boundary check so only the command-authorization module and
  the adapter may call a port execution or setup function, and a script may
  import an entry adapter but not an adapter implementation.
- A planted violation in the failure test, so the check can fail.
- The reach measurement: the lowest ground-floor target at a `0.8 m` stand-off,
  with the mast at the band floor, against
  [CLN-009](../../docs/prd.md#cleaning) and the `0.25 m` best-effort strip. The
  record names the invocation, the seed, the band, and the measured brushed
  strip.

Out of scope: the policy qualification rate, which this measurement does not
prove.

Acceptance: the check fails on a planted direct call and passes on the tree; the
measurement record exists with its invocation, and it either confirms the
`0.25 m` strip or states the gap.

## PR 5 - Manual verification

Goal: the owner sees a local command, a remote command, and a script each refused
at the same boundary, and sees the setup action on the entrypoint.

In scope: cases for a local out-of-band target, a remote out-of-band target, a
scripted setup action logged as a setup action, and a full local entry and return
with every pose inside the band.

Acceptance: the cases run from the published entry point and the owner's verdict
is kept with the output. A green test is not the verdict.

## Order and handoff

Merge order: #300 (the mechanism decision), then PR 1, then PR 2, then PR 3.
PR 4's check needs PR 2 and PR 3; the measurement needs #295 and PR 3. PR 5 is
last.

- PR 3 must not ship before PR 2, or the band would refuse the setup preload the
  manual loop still sends behind the controller.
- The next agent must not add an entry, return, or mobility exception below
  `30` degrees above the ground. The owner's 2026-11-01 direction is that the
  segment does not exist; a mechanism change that needs it is a hardware
  decision, not a runtime exception.
- #294 owns the presented entry sequence and the pose hold; this plan changes
  only the envelope it moves inside.
- #295 owns the rigid upper stop; the PR 4 measurement assumes it and waits if it
  is not merged.
- The work is P0 enforcement plus the P1 guardrail tier. It does not move the
  policy qualification ladder.

## Open questions for the owner

- The PRD's tier model marks basic capability rows (`ARM-001`, `ARM-002`,
  `ARM-003`, `ARM-005`, `ARM-006`, `MOB-001`, `MOB-002`, `MOB-004`) as P2 and
  states `ARM-011` as a command gate rather than product behaviour.
  [#299](https://github.com/MRiabov/robot_cleaner/issues/299) owns the fix. This
  plan does not change the P0/P2 split.
