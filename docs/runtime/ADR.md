# Runtime decisions

Numbered decisions owned by the runtime epic. The entry format is in [the docs
conventions](../docs-conventions.md#decisions).

### 01. Workflow state and physical mode are separate dimensions

**Decided:** the runtime tracks two independent dimensions. The workflow state
says where the job stands; the physical mode says which actuators may move.
`MANUAL` and `ASSISTED` describe who is requesting an action and prove nothing
about the chassis, the mast, or the outriggers, so every actuator command is
checked against both dimensions.

**Why:** one combined dimension needs a value for every combination of job
progress and machine configuration, and it lets "the job is paused" be read as
"the mast may move". Two dimensions keep each fact owned by the check that can
actually measure it.

**Rejected:** folding the physical mode into the workflow state, which made
every workflow transition re-prove unrelated mechanism facts and still left the
mechanism condition unrepresented.

2026-06-29

### 02. One simulator-neutral port sits under the authority

**Decided:** the runtime reaches the machine through `RuntimeEnvironment`: four
execution functions — drive, mast position, mast velocity, water — and one halt.
A fake adapter implements the port for fast tests and the simulator backend
adapter implements it against a scene. The runtime imports no simulator API. An
adapter executes only actuator commands the runtime accepted, and its own
measured check of the parked assembly supplements that acceptance rather than
replacing it.

**Why:** the same authority has to run against a fake and against a scene, and
an interlock implemented inside an adapter is a second authority that no
ordinary test can see.

**Rejected:** per-backend interlocks, which duplicated the check and drifted
from it as the backends changed.

2026-06-29

### 03. Human and autonomous operators drive the same machine

**Decided:** the field technician at the local control panel and the remote
supervisor are the [human operators](../glossary.md#human-operator), and the
policy is the [autonomous operator](../glossary.md#autonomous-operator). All
three send an [actuator command](../glossary.md#actuator-command), and the
`authority` label is the only difference between them. A human operator never
touches the machine; they control it only by sending actuator commands. The
autonomous operator reaches the machine the same way. At the same measured
machine position, the machine answers the same actuator command the same way
whichever label it carries. Every operator therefore passes the same safety
check in the same order, and is held to the same mechanism limits. A mechanism
limit that belongs to the machine, such as how far a commanded pose may run
ahead of the measured one, is implemented once, below the authority: in the
adapter or in the shared mechanism description, never inside one operator's
path.

**Why:** a limit that one operator meets and another does not protects nobody,
because any of them can hold the controls. The stronger reason is learning from
human demonstrations. A demonstration is a human operator's run stored as
[training pairs](../glossary.md#training-pair): each
[policy observation](../glossary.md#policy-observation) with the actuator
command the human operator sent in response. That pairing transfers only if the
machine answers the autonomous operator's actuator command the way it answered
the human operator's. If it does not, every demonstration describes a machine
the autonomous operator never drives. A human operator's runs are also the
[human-expert baseline](../development-plan.md#the-build-order) and the way a
person accepts the machine. Neither speaks for the autonomous operator unless a
human operator and the autonomous operator drive the same machine.

**Rejected:** a mechanism limit, or any other mechanism behaviour, that applies
to one operator only. The case that raised this decision is a mast that winds up
under a human operator's held keys because the anti-windup limit exists only in
the autonomous operator's path.

2026-11-03

### 04. An actuator command is answered against the measured machine

**Decided:** every value the adapter combines with an accepted actuator command
is measured at the step that applies it, never a pose the machine expected to be
in. A mast velocity command is bounded against the measured joints, not against
the pose an earlier actuator command asked for. Whether a section of a mechanism
has arrived is decided from measured travel. The applied pose keeps at most a
bounded lead over the measured one, and an axis that reaches that lead stops
gaining it. A mast pose command's setpoint may lie farther away; the applied
pose stops at the bound until the arm catches up. The lead is measured per mast
axis: how far that axis has been asked to travel beyond where it reports it is.
It needs no estimate of where the brush is, so it holds at any extension.
Reaching the lead is reported, and it does not take control away from the human
operator. The lead belongs to the push: it exists only while an actuator command
keeps pushing that axis in the same direction. While the push continues, the
applied pose is never pulled back toward the measurement, so a held mast still
does not follow gravity sag. When a push that reached the lead ends or reverses,
the applied pose is re-based onto the measurement at that step, so a human
operator letting go stops the press and a reversal moves the joint from the next
tick instead of paying back a lead the arm never took. A lead short of the bound
is tracking lag, not a press: the ordinary ramp already returns it, so a path
that turns around mid-stroke keeps the contact its setpoint asks for. Re-basing
moves the applied pose toward the joints, so it demands no displacement in one
tick. A lead that outlives its push is a wound-up spring nobody can see: at
`4.5 m` the `0.04 rad` elevation lead is `0.24 m` of brush travel that a
reversal would otherwise spend before moving the brush.

**Why:** an expected pose is a prediction, and it drifts exactly when something
unexpected happens, which is when it matters. Two defects found on 2026-11-03
had this shape. A held key against a window left the commanded extension `1.19
m` past the measured one, and the brush took `6.95 s` to move after the human
operator reversed. A telescope whose tip was stopped by a soffit kept commanding
the two lower sections, so they spent their stroke against a blocked tip. Both
were silent: the adapter returned `SUCCEEDED` for every actuator command that
produced no motion, so the machine looked idle rather than faulted. A human
operator cannot diagnose a machine that is answering a pose they cannot see.

**Rejected:** integrating a rate into the commanded pose and leaving the human
operator to notice the gap; and leaving the lead unbounded, which is what made a
reversal cost seconds. An anti-windup that lives only in the manual loop is
already rejected by
[03](#03-human-and-autonomous-operators-drive-the-same-machine).

Also rejected: a per-operator window on the actuator command, after which the
machine would hold because the actuator command has outlived the span its
operator
predicted. An actuator command is replaced on every mechanism step and the last
one wins, so it never outlives a step: the manual loop sends a mast velocity
command on every tick, and a position setpoint is a target the adapter
ramps toward, not a prediction. How long a policy proposal may run is the
[fast responsibility](../policy/architecture.md#fast-responsibility)'s window,
and a policy proposal that outlives its inputs is already refused there rather
than
shortened.

2026-11-03

### 05. The mast guardrail bounds the press and keep-out below every operator

**Decided:** every applied mast step passes a mast guardrail at the actuator
update, inside the adapter and the real motion controller, whatever operator
sent the [actuator command](../glossary.md#actuator-command). The mast guardrail
keeps the boom, the rigid head, and the bristle tips out of every scene object
except the current target pane and its frame regions, with a `0.10 m`
general-wall clearance and a `0.010 m` window-return clearance. It bounds the
contact force at `10 N` soft and `20 N` hard, with `0.006 m` and `0.012 m`
deepest-tuft backstops. The soft mast guardrail press limit holds the toward
component and leaves tangential and away motion; the hard mast guardrail press
limit holds and the runtime raises `BRUSH_CONTACT_FORCE_LIMIT`. The adapter's
measured non-target contact is a `PROPERTY_CONTACT` warning, not a fault. The
force values are `PROVISIONAL` until the P2 brush-stiffness and seal/frame-wear
measurement.

**Why:** a press develops between actuator commands, and a held key is a mast
velocity command with no force readout. The measured case bottomed the tuft
slides at `0.030 m` and about `100 N` while the extension sat at its `80 N`
ceiling, in a manual hold the cleaning executor never saw. A limit in one
operator's path would also break
[03](#03-human-and-autonomous-operators-drive-the-same-machine).

**Rejected:** a policy or executor mast guardrail presented as the general rule;
a compression-only bound; bounding the mean rather than the deepest tuft; a
missing load channel treated as zero load.

**Consequence:** the mast guardrail publishes its own feature, models, and
report at [mast guardrail](features/mast-guardrail/README.md). The adapter calls
it after the applied pose is advanced and before the servo targets are written;
the runtime reads the report and owns the fault.

2026-11-03

## Open questions

- [02](#02-one-simulator-neutral-port-sits-under-the-authority) keeps an
  adapter-side parked-assembly check beside the runtime's drive precondition.
  Two checks of one rule is the duplication this tree otherwise refuses: what
  does the adapter check add that the precondition cannot?
- [03](#03-human-and-autonomous-operators-drive-the-same-machine) says the
  machine behaves the same for every operator, but they still do not send the
  same actuator command types: a human operator's manual mast work sends
  `MastVelocityActuatorCommand` mast velocity commands, and the
  [cleaning executor](../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)
  sends `MastPositionActuatorCommand` mast pose commands. A demonstration
  captured under today's commands would therefore carry actuator commands the
  autonomous operator never sends. Two answers are open: capture a
  demonstration as a sequence of mast pose commands so it matches the executor,
  or keep the mast velocity commands and convert them to poses during training.
  The answer decides which data model a captured demonstration carries. Nothing
  captures a demonstration yet, so the question decides the first capture rather
  than an existing one.
