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

## Open questions

- [02](#02-one-simulator-neutral-port-sits-under-the-authority) keeps an
  adapter-side parked-assembly check beside the runtime's drive precondition.
  Two checks of one rule is the duplication this tree otherwise refuses: what
  does the adapter check add that the precondition cannot?
