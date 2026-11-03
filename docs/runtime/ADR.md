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

### 03. A control source changes only who may act, never how the machine acts

**Decided:** the field technician at the local control panel, the remote
supervisor, and the policy are three
[control sources](../glossary.md#control-source). The label on an
[actuator command](../glossary.md#actuator-command) is the only difference
between them. For the same actuator command, at the same measured machine
position, the machine does the same thing whichever source sent it. Every
source therefore meets the same safety check in the same order, and the same
mechanism limits. A mechanism limit that belongs to the machine, such as how far
a commanded pose may run ahead of the measured one, is implemented once, below
the authority: in the adapter or in the shared mechanism description, never
inside a single control source.

**Why:** a limit that only one source meets protects nobody, because any other
source can hold control. The stronger reason is learning from human
demonstrations. If the machine answers a person differently from the way it
answers the policy, then every manual action captured for training describes a
machine the policy will never drive, and the policy learns the wrong pairing of
a policy observation and the actuator command it should send. Manual runs are
also the [human-expert baseline](../development-plan.md#the-build-order) and the
way a person accepts the machine, and both only speak for the policy when a
person and the policy drive the same machine.

**Rejected:** a mechanism limit, or any other mechanism behaviour, applied to
one control source only. Examples are a mast wind-up that is prevented only in
the manual loop, or tighter mechanism limits for the policy than for a person.

2026-11-03

## Open questions

- [02](#02-one-simulator-neutral-port-sits-under-the-authority) keeps an
  adapter-side parked-assembly check beside the runtime's drive precondition.
  Two checks of one rule is the duplication this tree otherwise refuses: what
  does the adapter check add that the precondition cannot?
- [03](#03-a-control-source-changes-only-who-may-act-never-how-the-machine-acts)
  says the machine behaves the same for every control source, but the sources
  still do not send the same actuator command types: manual mast work sends
  `MastVelocityCommand` jogs, and the
  [cleaning executor](../policy/features/cleaning/ADR.md#01-the-mounted-cleaning-executor-not-the-policy-owns-mast-motion)
  sends `MastPositionCommand` poses. A manual run captured today therefore
  carries actuator commands that the policy never sends. Two answers are open:
  capture a manual run as a sequence of `MastPositionCommand` poses so it
  matches the executor, or keep the jog capture and convert it to poses during
  training. The answer decides which data model a captured manual run carries.
