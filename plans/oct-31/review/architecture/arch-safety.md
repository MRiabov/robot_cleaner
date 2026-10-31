# Architecture deep dive: Safety and assurance

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
5 critical, 8 high, and 1 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# SAFE — architectural gap analysis: safety, runtime, assurance

Scope: hazard analysis, safety architecture, human supervision, e-stop and
remote stop, failure taxonomy, security, edge runtime, observability, assurance
and regulation, and safety verification, for a wheeled robot that presses a
brush on exterior glass with a 6.5 m mast, from the ground, near water,
electricity, property, and the public, under human supervision.

Read: `prd.md`, `runtime/architecture.md`, `runtime/safety-review.md`,
`runtime/features/{command-authorization,control-loop,stability}`,
`hardware/{architecture,mechanism,stability}.md`, `simulation/ADR.md`,
`simulation/simulation-loop/timing.md`,
`general-architecture/{testing,verification}.md`, `evaluation/architecture.md`,
`development-{plan,context,principles}.md`.

Severity here means: **critical** — the repository cannot produce a defensible
safety argument without this decision, and a single plausible failure defeats
every defence that does exist; **high** — a required safety function has no
architecture, owner, or acceptance, so the product cannot be shown to meet a
safety goal; **medium** — required before a controlled physical trial, but its
absence does not by itself invalidate the argument.

The single unifying finding: the repository specifies a *decision procedure*
(what may move, what is refused, what is logged) very precisely, and a *safety
system* almost not at all. There is no hazard, no severity, no safe state, no
independence, no standard, and no incident. Everything is expressed as "the
runtime refuses", which is a property of one process, not a property of a
machine near people.

---

### SAFE-1 · There is no hazard analysis, no safety goals, and no safety case

Severity: critical

**What the architecture must decide:** which hazard-analysis method is used and
at which granularity (STPA for the control structure and unsafe control actions,
HAZOP or a guideword pass for the cleaning, stabilising, and mobility functions,
FMEA per component and per interface); a hazard log with stable IDs, cause,
hazardous situation, harm, severity, exposure, and avoidability classes; a
target risk per class; safety goals stated as outcomes ("no injury to a person
in the work area", "no unplanned loss of support with the mast above 2 m", "no
glass failure that reaches a person"), each with a derived safety requirement
that is traceable to a requirement ID, a check, and a test; and the argument
that connects goal → requirement → implementation → evidence. It must also
decide which hazards are *not* mitigated by design but accepted, and by whom.

**What exists today:** a seven-row strategic risk table in `prd.md` (stability,
subscription value, cleaning quality, access, autonomy cost, remote operation,
liability) with mitigations named in prose. A set of refusal reason codes, a
stability criterion, a wind envelope, and a list of "gross unsafe conditions" in
AUT-002. `hardware/mechanism.md` states that optical-pose limits "come from a
hazard analysis before any data is collected" and then defines the limits
anyway — a forward reference to a document that does not exist. `AUT-010`
enumerates four event classes as critical safety failures (fall or unsafe
support, departure past the edge, uncontrolled motion, prohibited contact) but
defines no threshold for any of them, so none of the four can be detected
independently of the code that produced it.

**What is missing:** the hazard log, the classification scheme, the safety
goals, the derived safety requirement set, the traceability, the argument, the
acceptance of residual risk, and an owner. Nothing in the tree is allowed to own
it: the area set is closed, so the concept has no home and therefore no gate.

**Consequence:** safety requirements exist only where someone happened to write
a check. Completeness cannot be argued, so effort is allocated by intuition —
stability is heavily specified while "a child walks behind the robot" has no
requirement at all (SAFE-13). Every failure in the reliability loop is
attributed to scene, policy, or runtime, because "safety" is not an owner with
requirements to fail. An insurer or a notified body has nothing to assess, and
`AUT-010` reduces to "no failures in the scenarios we happened to run".

**Where it should live:** a new cross-cutting `docs/safety/` area (hazard log,
safety goals and requirements, safety case, assurance plan), added to the area
set in `scripts/development/checks/docs/check_docs_structure.py` and to
`general-architecture/file-trees.md`, with one router row. Scattering the hazard
log across `hardware/`, `runtime/`, and `policy/` violates one-fact-one-home and
guarantees the four copies disagree.

**Recommendation:** before any further safety feature work, land one document
that holds the hazard log and the goal list, with a rule that a new safety check
must cite the hazard it controls. Make "every safety goal has at least one
requirement and one test" a checked invariant, not a review habit.

---

### SAFE-2 · There is no safe state per hazard; one generic halt is claimed for all of them

Severity: critical

**What the architecture must decide:** the set of safe states the machine can
actually reach — de-energised stop, braked hold, controlled retract, controlled
lower to a stowed pose, drive to a designated safe spot, controlled descent of
an extended mast, full power-down with the mast locked — and the mapping from
each hazard to one of them. For each actuation function, fail-safe versus
fail-operational: is an extended mast *held*, *retracted*, or *lowered* on power
loss, on link loss, on sensor loss, on an e-stop, and after what delay? What is
the time-to-safe-state budget per hazard, derived from the physics (stopping
distance at the validated speed, mast inertia at the validated extension, wind
rise time)? What does "halt" mean on a cross-slope — zero wheel velocity target,
brake engaged, or both? Is a halt with the mast at 6 m in a gust a safe state or
the worst possible one?

**What exists today:** `halt_motion` on the adapter port — zero wheel targets,
hold each articulation at its measured position, water off — called by pause,
abort, e-stop, fault, expired keepalive, lost safety input, and adapter
rejection. `FAULT_LOCKOUT` as "no powered movement except the separately
validated emergency response". `CONTROLLED_RECOVERY` as "only the bounded
movements selected for the active fault". A four-stage hysteretic wind response
(reduce, reject, pause-and-retract, lock out). `mechanism.md` requires
"fail-safe behaviour on power loss" and "a mechanical lock or brake against
collapse under load" without choosing either.

**What is missing:** the hazard→safe-state table, the fail-safe/fail-operational
decision per axis, the time budget, the power-loss behaviour, and any statement
that holding a pose is unsafe under lateral wind, on a slope, after a fall, or
with a person underneath. There is no defined "emergency response" for
`FAULT_LOCKOUT` to refer to, and no descent or retraction trajectory that has
been validated as safe under load.

**Consequence:** one halt is treated as the answer to every hazard. An e-stop
during a gust with the mast at full extension holds the mast in the pose with
the largest overturning moment; a runtime that dies leaves the last accepted
targets applied, because nothing de-energises. The single most important
question in the safety concept — what the machine does when it stops being
driven — is unanswered, and the answer differs per hazard.

**Where it should live:** `hardware/architecture.md` owns the physical safe
states and the power-loss behaviour; `runtime/architecture.md#failure-behaviour`
owns the mapping from event to state; the recovery trajectories belong with
`policy/features/cleaning` and `runtime/features/stability`.

**Recommendation:** write a hazard→safe-state matrix as the first artefact of
SAFE-1, then delete the phrase "the separately validated emergency response"
until the document it names exists.

---

### SAFE-3 · The safety gate has no independence from the thing it gates

Severity: critical

**What the architecture must decide:** what the independent protection layer is
and how it is separated. The runtime decides; the adapter executes; today both
are in one process on one single-board computer, and the adapter *also produces
the safety input* the gate reads. So the architecture must decide: is the MCU the
enforcing layer, and does it independently expire targets, monitor the e-stop
circuit, and refuse motion on its own sensors? Is the safety input produced by a
path that does not share power, clock, process, or code with the executor? Which
single sensors are allowed to be single-channel (one IMU, one pair of outrigger
load cells, one wind estimate), and what diagnostic coverage is required for
each? What performance level or safety integrity target applies (ISO 13849 PL
or IEC 62061 SIL, with an architecture category), and therefore what redundancy
and diagnostics are mandatory? The common-cause list must be explicit: shared
24 V rail, shared enclosure, shared water path, shared firmware, shared
calibration, and the fact that the same physical model supplies both the
"measured" and the "commanded" value.

**What exists today:** one `RuntimeSafetyGate`, one `RuntimeEnvironment` port,
and an adapter whose measured parked-assembly check is described as a
"supplement" that "never replaces" acceptance. `hardware/architecture.md` says
in one paragraph that a microcontroller layer owns drive, yaw, elevation,
extension, pump, valves, limit switches, the e-stop chain, the freshness bound,
and "basic fault conditions", because "a streaming or Linux process failure must
not remove basic safety behaviour". `runtime/ADR.md` keeps an open question
about why two checks of one rule exist.

**What is missing:** any requirement, data model, timing budget, test, or owner
for the MCU layer; any statement of independence between the producer of
`SafetyInputs` and the executor; any diverse or redundant measurement; any
stuck-sensor, drift, or plausibility requirement; any common-cause analysis.

**Consequence:** every safety claim in the repository is currently "one Python
process agreed with itself". A stuck outrigger load cell reading 60 N, a
corrupted boolean, a shared rail brownout, or a firmware bug in the adapter
satisfies every check, and the adapter is the only witness. In simulation this
is invisible because the same model generates the input and the motion. A
single-point failure defeats the entire defence, which is precisely what a
safety architecture exists to prevent.

**Where it should live:** `hardware/architecture.md` (the safety chain and its
independence claims) plus `runtime/architecture.md` (what the upper layer may
assume the lower one enforces). The declared PL/SIL target belongs in the safety
case (SAFE-1).

**Recommendation:** pick the enforcement layer explicitly, give it requirements
and a timing budget, and state for each safety input whether it is
single-channel by decision or redundant by design — then test the decision by
injecting a stuck value at the port boundary.

---

### SAFE-4 · The watchdog is a freshness rule inside the deciding process, not a watch on it

Severity: critical

**What the architecture must decide:** what watches the runtime. Command
freshness (0.5 s of simulation time) answers "is this request old?"; it does not
answer "is the process that would refuse a request still alive?". The
architecture must decide: which component expires targets if the SBC stops
scheduling, and on what timeout; whether that timeout has its own clock, power,
and reset path; what the MCU does when the host disappears (brake, de-energise,
retract, hold); what happens when the policy stalls, the camera read blocks, the
GC pauses, or the disk is full; what happens on host reboot mid-job; and whether
the last accepted targets survive a crash. It must also fix the relationship
between the 100 Hz mechanism rate and the worst-case wall-clock deadline — a
deadline, not an average.

**What exists today:** a keepalive refreshed by an accepted actuator command, a
`runtime.watchdog_timeout` event, `WATCHDOG_EXPIRED`, and the rule that an
expired input is never stretched. The end-to-end rate evidence is simulation
throughput (MuJoCo steps 4.5–15× real time). The control-loop architecture
states the property that makes the gap invisible: "a slow host produces fewer
steps in a wall second, not a different result" — so a missed deadline *cannot*
fail a test by construction. `hardware/architecture.md` asserts an MCU owns the
freshness bound, nothing more.

**What is missing:** an independent watchdog with a specified timeout derived
from stopping distance; a stall/blocking test; liveness as a safety input; crash
and reboot semantics; any measurement of worst-case step time on target
hardware.

**Consequence:** the machine's stop depends on the process most likely to be the
thing that failed. And because simulation time only advances when the loop runs,
the one test that would expose it cannot be written in the current test model.
This is the classic single-channel liveness failure, and it is currently not
represented anywhere in the tree.

**Where it should live:** the MCU/firmware section of `hardware/architecture.md`
plus a new edge-runtime document (SAFE-9); the test belongs in
`general-architecture/testing.md` as a wall-clock category, which today
explicitly does not exist.

**Recommendation:** state the dead-man contract — "if the host does not refresh
within T, the actuator layer does X" — with T and X derived and measured, and
add a deliberate stall test that runs the wall clock, as the one documented
exception to "wall time decides nothing".

---

### SAFE-5 · The emergency stop is a software state, not an architected safety function

Severity: critical

**What the architecture must decide:** the stop category (IEC 60204-1 category
0 uncontrolled, 1 controlled, or 2 controlled with power maintained), the
de-energisation path, whether drive brakes or coasts, and what happens to an
extended mast and to water. The circuit architecture: single or dual channel,
monitored or not, where the reset is, and whether the e-stop state is latched
across reboot. The reset policy: who is authorised, from where, after which
readiness checks, and whether a reset can ever be remote. Remote stop as a
distinct function from pause, and its behaviour on link loss. And the validation
method: proof that pressing the button removes energy and stops motion, not that
a flag became true.

**What exists today:** `OPR-003` requires an e-stop "independent of the
application and the remote oversight connection". The runtime holds `E_STOP` as
a workflow state, `e_stop_active` in the snapshot, `E_STOP_ACTIVE` as a refusal,
`activate_e_stop`/`reset_e_stop` on the controller called by "the local control
panel and the cleaning workflow", and a test proving preemption from every
workflow state. Release returns to `DISABLED` and clears `FAULT_LOCKOUT`.
`hardware/architecture.md` says the MCU owns "the emergency-stop chain".

**What is missing:** the stop category, the circuit, the de-energisation, the
mast behaviour, the latch, the authorised resetter, the remote stop, and any
validation that is not a software test. Also unresolved: `runtime/todo.md`
records that an e-stop cycle currently *clears* a raised fault, so the e-stop is
an actuator of the fault state rather than an independent stop.

**Consequence:** the documented e-stop is a boolean set by the application it is
supposed to be independent of. The physical chain is one sentence with no
requirement, no component, no test, and no owner. For a machine that operates
next to a footpath, this is the safety function most likely to be relied on by a
bystander and the one with the least evidence.

**Where it should live:** `hardware/architecture.md` (circuit, category,
de-energisation) with the reset and remote-stop rules in `prd.md` Supervision
and `runtime/architecture.md`.

**Recommendation:** replace the e-stop prose with a short functional
specification — category, channels, monitored state, latch, reset authority,
mast behaviour, validation — and make the physical e-stop a P2 acceptance item
with a measurement, not a demo.

---

### SAFE-6 · The human supervisor is assumed, not architected as a safety function

Severity: high

**What the architecture must decide:** what "supervised" guarantees. Detection
time (how long before a stuck or unsafe robot is noticed), response time (how
long before a person acts), the alarm taxonomy and escalation order, the
authority handover state machine (local↔remote, and whether motion must stop
during handover), whether supervision presence is a precondition for motion (a
dead-man latch), the attention model behind `REM-006` ("one remote supervisor
shall monitor several robots"), and what the robot does when the technician has
walked away, the link is down, or the supervisor is at six robots and one
screen. It must also decide whether "no person available locally or remotely" is
prohibited by requirement or merely out of scope in prose.

**What exists today:** supervision is defined by capability (see, pause,
intervene, approve, recover), not by timing or presence. Local always outranks
remote. A remote intervention is recorded with who/when/what. `MOB-015` says the
robot shall not leave the job site when connectivity is lost. `REM-002` says
local rules keep being enforced. One remote supervisor may watch several robots.
The metric in `evaluation/architecture.md` counts an intervention that changes
the outcome as a *policy failure*.

**What is missing:** any latency, attention, presence, escalation, or handover
requirement; an alarm severity model; a supervision-presence interlock; a model
of the degraded link (video only, telemetry only, none). And there is an
unresolved conflict: the measurement penalises the supervisor for intervening,
which pushes against the behaviour safety wants.

**Consequence:** the product's central safety claim — "a person is watching" —
is unenforced and unmeasured, while the one-to-many ratio makes attention the
weakest link. An incident has no defined response time, so it has no defined
mitigation. Worse, the qualification metric teaches the team to treat human
intervention as a defect, so the safest human action is the one that costs the
score.

**Where it should live:** a supervision document (new area, or the runtime epic
if supervision is treated as part of authority) plus the `prd.md` Supervision
section; the metric conflict is a `general-architecture` or
`evaluation/architecture.md` decision.

**Recommendation:** state a supervision contract with numbers — detection
window, response window, alert priorities, what stops motion — and separate
"intervention changed the outcome" (a policy failure) from "intervention
prevented harm" (a success) so the metric stops punishing the supervisor.

---

### SAFE-7 · No failure taxonomy: no detection, containment, terminal state, or degraded mode per fault

Severity: high

**What the architecture must decide:** one fault model and a table per fault:
class (sensor, actuator, mechanism, power, compute, comms, environment, human),
detection source and detection-time requirement, containment action, terminal
state (recoverable / lockout / manual-only / job abort / return to base), and
who resets it. The `CONTROLLED_RECOVERY` matrix — which movements are permitted
for which fault, and which are never permitted. The degraded modes: with one
outrigger sensor failed, does the machine clean, refuse, or clean with reduced
envelope? With the head camera gone, does it retract or continue blind? With the
wind estimate stale, is the answer pause or lockout? And the reset path, which
today must be local.

**What exists today:** four producer-owned fault-code sets totalling eighteen
codes (`RuntimeFaultCode`, `CleaningFaultCode`, `SimulationFaultCode`,
`ElasticMastFaultCode`), each meaningful only within its set; a single generic
path — fault → halt → `FAULT_LOCKOUT` → local reset; `CONTROLLED_RECOVERY` as a
mode with no contents; two named behaviours (contact loss and low water pause
for the technician; force transient and actuator limit lock out); the wind
response ladder.

**What is missing:** the taxonomy, the detection-time requirement, the terminal
state per fault, degraded operation, the recovery matrix, and coverage for the
faults that have no code at all — stuck sensor, localization jump, water leak,
hose snag, outrigger sinking, battery brownout, thermal derating, blocked
camera, disk full, clock jump. `runtime/todo.md` also records that the fault is
not yet a latch and does not always log.

**Consequence:** every fault ends in the same place, so a recoverable sensor
drop costs the whole job and the operator learns to reset reflexively. With no
terminal state defined, "every fault reaches a defined end" cannot be asserted,
and `AUT-010`'s "zero critical safety failures" has no fault coverage behind it.
The absence of a fault code is indistinguishable from the absence of a fault.

**Where it should live:** the fault catalogue belongs with the runtime epic
(data model and enum owner) with the containment behaviour in
`runtime/architecture.md#failure-behaviour`; physical failure modes belong in
`hardware/`.

**Recommendation:** publish one fault table with a terminal state and a
detection-time bound per row, require a code and a test for every row, and make
`CONTROLLED_RECOVERY` name its movements or be deleted.

---

### SAFE-8 · No threat model, and control authority is an unauthenticated label

Severity: high

**What the architecture must decide:** the trust boundaries (robot, local panel,
robot's own Wi-Fi AP, cellular, cloud, supervisor app, update channel,
maintenance port), what authenticates the control source and the telemetry, how replay is prevented across a reboot (the accepted-sequence counter lives
only in the controller's memory), how firmware and software updates are signed and rolled back, where
keys live, and what physical access exposes. Then which of these are
safety-relevant versus privacy-relevant, and which risks are accepted for the
simulation and prohibited for the product.

**What exists today:** `runtime/features/command-authorization/ADR 01` decides
that "control authority is a source label with precedence, not authentication",
because an authenticated session would make the safety path depend on a platform
component that does not exist, and its open question asks what proves the label.
`REM-005` requires that a remote intervention be recorded. The robot provides
its own Wi-Fi AP. Nothing else.

**What is missing:** the threat model, any security requirement, key management,
update integrity, telemetry authenticity, debug-port policy, and an explicit
statement that a label-only remote source is acceptable *only* in simulation.

**Consequence:** in the field, anyone who can reach the network — including over
the robot's own local Wi-Fi link — can present themselves as the remote source and
drive it, and a replayed command is blocked only by a counter that a reboot
resets. A stolen or resold unit can be reflashed. Recorded evidence can be
forged, which undermines SAFE-10. None of this is currently visible as a safety
property because security has no home in the tree.

**Where it should live:** a security section in `general-architecture` (or its
own cross-cutting area alongside `safety/`), with the update-integrity and
physical-access requirements in `hardware/architecture.md`.

**Recommendation:** write the trust-boundary diagram and a STRIDE pass over the
control and update paths, then bind the outcome to a rule: no remote or local
source may be honoured unless it authenticates, from the first physical build
onward.

---

### SAFE-9 · There is no edge runtime architecture: process model, real time, persistence, crash recovery, update

Severity: high

**What the architecture must decide:** the process and thread layout (capture,
policy, runtime, telemetry, MCU link) and the failure semantics of each IPC
boundary; scheduling class and priority; memory budget and out-of-memory policy;
whether 100 Hz is a hard deadline on a Pi-class SBC and what the measured
worst-case is; the startup and shutdown sequence and readiness definition; which
state persists across a reboot (e-stop latch, fault latch, authority, job
position); crash recovery and restart policy; log durability across power loss;
and OTA update, rollback, and whether motion is inhibited during an update.

**What exists today:** one paragraph of hardware intent — a single-board
computer of Raspberry Pi class, a microcontroller for safety-critical
actuation, Wi-Fi and cellular radios. Everything else in the runtime documents is
shaped by the simulator: the backend owns the clock, the runtime never advances
time, and "wall time decides nothing". The measured numbers are simulator
throughput and memory.

**What is missing:** all of it. There is no process model, no deadline, no
persistence, no startup/shutdown, no crash recovery, no update path, no memory
policy. The product description promises four hours of unattended-ish operation
and subscription updates; neither has an architectural home.

**Consequence:** the 100 Hz claim has never been a deadline on hardware, so the
safety loop's timing is an assumption. The design has no answer for a stalled
camera, a full disk, a reboot with the mast extended, or an update that bricks a
unit in a customer's garden — and the first two are the most common real causes
of a robot doing something unexpected.

**Where it should live:** a new edge-runtime document under `runtime/` (or a
`hardware/` companion) that the simulator-facing documents do not contradict.

**Recommendation:** specify the target process model and the deadline budget
before the bench prototype (build-order step 20), and record the measured
worst-case step and end-to-end stop latency with the prototype, not after the
field trial.

---

### SAFE-10 · Observability records decisions, not the physical incident

Severity: high

**What the architecture must decide:** what the physical product records, at
what rate, for which downstream question, and for how long. A crash-safe
pre-trigger ring buffer (the 10–30 s before an event), the signal set and rates
(IMU, support loads, actuator current, wheel speed, e-stop circuit state, link
state, policy latency), the trigger conditions, the export format an insurer or
investigator can read, who may access it, and the lawful basis and retention for
camera images of a neighbour's garden, a person, or a child.

**What exists today:** an append-only, hash-chained runtime event stream and an
episode trace, both indexed by simulation time, written twice from one typed
event, with a documented reading method in `runtime/safety-review.md`. `LOG-004`
allows before/after images "where privacy policy allows". Production retention,
encryption, access control, and remote storage are explicitly P2.

**What is missing:** any physical recorder, any sampling rate above the event
level, any pre-trigger buffer, any privacy impact assessment, any retention
period for images, and any incident-export path. The observability design is
step-indexed to a simulator, so the safety-review method cannot be applied to
the machine at all.

**Consequence:** after a real incident there is no record of the two hundred
milliseconds that matter, and the reading method that makes a refusal explicable
in simulation has no analogue in the field. Simultaneously, images of private
property are captured with no stated basis or limit, which is a liability of its
own.

**Where it should live:** a runtime observability document (rates, triggers,
retention, export) with the image privacy and retention rules in
`evaluation/features/job-records/storage.md` and the field-trial evidence
requirements in the safety case.

**Recommendation:** specify a black-box recorder with a named trigger list and a
declared pre-trigger window, and a written image policy (what is captured, why,
for how long, who can see it) before the first physical build leaves the bench.

---

### SAFE-11 · No regulatory route, no standards mapping, no separation of simulation from physical evidence

Severity: high

**What the architecture must decide:** the applicable law and standards and the
conformity route — machinery (risk assessment, essential health and safety
requirements, and whether the machine is partly autonomous machinery), EMC,
electrical safety and battery/charger safety, radio, ingress protection for a
wet outdoor machine, outdoor noise, and data protection for recorded images.
Then the technical file, the evidence each item requires, the self-declaration
versus notified-body decision, and the evidence ladder that states what a
simulated result can support and what only a physical test can.

**What exists today:** one open question — "what regulatory, insurance, and job
site safety requirements apply before paid trials in Ireland?" — and repeated
disclaimers that simulated success does not prove physical readiness. The P2
field-trial acceptance is a list of demonstrations ("one trained person can
deploy it", "it demonstrates 4 hours", "It completes repeated cleaning passes
without mast collapse") with no measurement, tolerance, or sample size.

**What is missing:** the standards list, the conformity route, the technical
file, the risk assessment artefact the standards require, the evidence ladder,
a named responsible person, and any numeric physical acceptance criterion.

**Consequence:** the field trial cannot legally or commercially proceed on the
current evidence, and the acceptance ladder ends at "the owner watched it",
which is not evidence an insurer or a market-surveillance authority accepts.
Because simulation and physical evidence are not separated by rule, a simulated
stability result risks being cited as physical evidence the first time a
deadline is tight.

**Where it should live:** the assurance plan in the new `docs/safety/` area, with
the physical acceptance criteria replacing the demonstration list in
`prd.md#p2-controlled-physical-field-trial-acceptance`.

**Recommendation:** answer the open question as a decision, name the standards
and the route, and rewrite the P2 acceptance as measurable criteria with
tolerances and sample sizes — including the ones the machine must fail to pass.

---

### SAFE-12 · Safety verification has no fault injection, no independent checker, and no physical criteria

Severity: high

**What the architecture must decide:** fault-injection coverage — every refusal
path, every safety input, every fault code, injected at the port boundary and at
the sensor boundary, with an expected containment; scenario-based testing
derived from the hazards (one scenario per safety goal, not per function); the
independence of the checker (a safety function verified by a different
implementation, observer, or method than the one that decides); and the physical
acceptance measurements — stopping distance, time-to-safe-state, maximum brush
force, maximum tilt, outrigger load at refusal — with tolerances.

**What exists today:** "a refusal is tested as a refusal": every safety check has
a test that supplies the input it must refuse and asserts the reason code. Seven
acceptance scenarios in command authorization, four in stability, five in the
control loop, and a wind/slope scripted case set reviewed by the owner.
`AUT-010` requires zero critical safety failures across the qualification sets.
The tests are strong at the level of "does the check reject this value it was
handed".

**What is missing:** injection at the boundary that a real failure crosses — a
stuck sensor, a lying adapter, a dead process, a delayed step; coverage
requirements; any independence (stability is verified by the stability evaluator,
authorization by the authorizer); hazard→test traceability; and numeric physical
criteria. `AUT-010` therefore measures absence of failures in scenarios someone
chose, which is evidence of absence.

**Consequence:** the suite proves the checks reject what the test author thought
of, and cannot show the safety function works when its input is wrong or its
process stops. That is exactly the failure class SAFE-3 and SAFE-4 describe, so
the tests cannot catch the two most important gaps in this document.

**Where it should live:** `general-architecture/testing.md` for the
fault-injection and independence rules; each feature's `testing.md` for the
cases; the safety case for the hazard→test trace.

**Recommendation:** add a fault-injection tier whose pass condition is "every
safety input can be corrupted and every process can be stopped without producing
motion", and make one safety function proven by an independent observer as a
worked example.

---

### SAFE-13 · A person in the work area is not a protected object

Severity: high

**What the architecture must decide:** whether a person is a safety-relevant
object with a detection requirement, and if so with what sensor, range, latency,
and response (stop, hold, retract, refuse to start). How a person is
distinguished from a hedge, a bin, or a shadow at the required range. Whether
the requirement applies during mobility only, or also during mast operation and
cleaning, where the camera is looking at glass. What happens at the job-site
edge adjacent to a footpath, and whether the machine may operate with a public
path inside its reach envelope at all.

**What exists today:** `AUT-008` requires obstacle avoidance; the job
specification carries "protected scene objects"; the policy architecture
invalidates a route when "a gate, vehicle, bin, person, hose, or piece of clutter
that moves" is seen, and can request a supervisor. `AUT-002` lists the gross
unsafe conditions the robot must detect — tilt, e-stop, communication loss, low
battery, mast over-limit — and a person is not among them. `hardware/stability`
mentions "no person near" only as a precondition for self-righting.

**What is missing:** the requirement, the sensor chain, a reason code, a refusal
path, and a test. "Person" exists as a scene-object noun in the policy layer and
as a hazard in the risk table, but never as a safety requirement with a detector
and a response.

**Consequence:** the highest-severity hazard for an outdoor machine working a
residential frontage — a person walking behind it, or under an extended mast —
has no requirement, so the policy is free to plan through one because a person
is not a protected class with a stop rule. This is the clearest example of what
SAFE-1 costs: without a hazard log, a hazard this obvious still has no owner.

**Where it should live:** `prd.md` as a safety requirement (its own ID, not a
clause inside autonomy), with the detection and response in
`runtime/architecture.md` and `policy/perception.md`.

**Recommendation:** decide explicitly whether the first product detects people
or relies on the technician's line of sight and a boundary rule — and if it
relies on the person, say so as a stated limitation with the operating
constraint that follows, rather than leaving the hazard unaddressed.

---

### SAFE-14 · Glass and property damage has no numeric limit, no measurement, and no severity class

Severity: medium

**What the architecture must decide:** the contact force and pressure limits for
glass, seal, and frame; how the limit is measured (a force sensor, actuator
current, or compliance deflection) and with what latency; what happens on
exceedance (pause and re-align, or lockout); how the limit is validated on a
real pane without breaking one; how water ingress into a neighbour's property or
an electrical fixture is classified; and whether glass failure is a safety goal
(it is, the moment a pane is above a person) or a property goal.

**What exists today:** `ARM-004` requires the robot to "limit the applied force
to protect glass, seal and frame" — with no number. `AUT-010` forbids
"prohibited contact with glass, frame, or protected property" — with no
definition of prohibited. The stability model includes brush contact and
contact loss as a load case, and the cleaning executor bounds force with a fault
on a transient (`FORCE_SPIKE`) and on an actuator limit. The brush force is an
open question in the PRD.

**What is missing:** the number, the measurement chain, the detection time, the
validation method, the damage severity class, and the link to a safety goal. As
written, "no critical property event" is not measurable, so the acceptance
criterion that guards the main liability cannot fail.

**Consequence:** the product's most likely damage claim — a cracked pane, a
scratched frame, a flooded sill — has no threshold to design to and no test to
pass. The reliability loop will record these as policy or scene failures because
there is no property-safety owner, which is where a recurring £500 claim goes to
be ignored.

**Where it should live:** `hardware/mechanism.md` (the limit and how it is
measured) with the refusal behaviour in `policy/features/cleaning` and the
severity class in the safety case.

**Recommendation:** resolve the open brush-force question into a number with an
uncertainty bound and a measurement method, then define "prohibited contact" as
a threshold so the acceptance criterion can actually be evaluated.

---

## Cross-cutting note

Four decisions unlock most of the rest, and they are cheap to take now while the
product is still simulated:

1. A hazard log with severity classes (SAFE-1) turns every other gap into a
   ranked requirement instead of a list of good intentions.
2. A hazard→safe-state matrix (SAFE-2) plus an enforcement-layer decision
   (SAFE-3) are the safety architecture; everything else is detail under them.
3. A wall-clock category in the test model (SAFE-4, SAFE-9) is the one change
   that lets the current suite see the failures it is structurally blind to.
4. Writing down what "supervised" guarantees (SAFE-6) prevents the qualification
   metric from teaching the team to discourage the safest human action.
