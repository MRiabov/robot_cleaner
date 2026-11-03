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
