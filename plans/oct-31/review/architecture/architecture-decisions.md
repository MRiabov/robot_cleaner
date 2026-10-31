# Architecture decision backlog

Status (2026-10-31): open. **Product scope.** For the thesis, the actionable set
is in [the thesis gaps](../thesis/thesis-gaps.md) and [the thesis plan](../thesis/thesis-plan.md);
this backlog is the future-work reference for the product areas.

Twenty decisions that close most of the
[97-gap register](architecture-gaps.md). They are ordered by dependency, not by
importance: a decision that others depend on comes first even when it is cheap.

Each entry says what must be decided, which gaps it closes, the default I would
take, where the decision should live, and what it blocks. The defaults are
proposals; the owner decides.

## Why twenty and not ninety-seven

The gaps are not ninety-seven independent problems. They cluster:

- one **safety concept** decides the hazard log, safe states, independence,
  watchdog, e-stop, failure taxonomy, and regulatory route;
- one **actor and tenancy model** decides permissions, supervision, fleet,
  identity, privacy ownership, and service roles;
- one **robot–cloud seam** decides telemetry, jobs, updates, media, offline
  behaviour, and the P2 platform;
- one **hardware description contract** decides sensors, calibration
  provenance, command ranges, safety inputs, and the second prototype;
- one **state-estimate contract** decides localization, mapping, uncertainty,
  planning inputs, control feedback, and safety margins;
- one **dataset artifact** decides training reproducibility, adequacy,
  invalidation, splits, and the model registry;
- one **qualification statistics decision** decides the bar, the suite size,
  the report, and the human baseline.

Fix those seven and the rest becomes implementation.

## Phase 0 — decide before writing more code

### D1 · Publish the system context and container view

**Question.** What are the system's actors, external systems, containers,
trust boundaries, and deployment targets, in one diagram that every epic
agrees on?

**Why now.** There is no such view in `docs/`; each epic has a flow diagram and
none shows the product. Every gap below is easier to place once the boxes
exist, and the coverage chart in the audit (`architecture-audit.md#the-system-as-designed`)
is a draft of it.

**Closes.** The missing meta-view; anchors PROD, PLAT, SAFE, DATA placement.

**Default.** A C4-style context and container view in
`docs/general-architecture/architecture.md`, with the robot edge, cloud,
company systems, development/simulation, and the people, and one trust boundary
per interface.

**Lands in.** A new `docs/general-architecture/architecture.md` and an ADR entry
 admitting the view as canonical.

**Blocks.** Every decision that needs to name where a component runs.

### D2 · Decide the safety concept and open a hazard log

**Question.** What are the hazards, their severity and likelihood classes, the
safety goals, the derived safety requirements, the safe state per hazard, and
the argument that the design meets them?

**Why now.** The runtime specifies refusals, not a safety case. Without a hazard
log, "safe state" is one generic `halt_motion`, the e-stop is a workflow state,
and the evidence a notified body or insurer will ask for cannot be produced.

**Closes.** SAFE-1, SAFE-2, SAFE-7, SAFE-11, SAFE-12, SAFE-13, SAFE-14,
PHYS-9.

**Default.** STPA for the control structure plus a FMEA-style hazard log; five
severity classes; one safe state per hazard (stop, hold, retract, disable
water, lock out); safety requirements derived with ids and traced to tests.

**Lands in.** A new `docs/safety/` area (hazard log, safety concept, standards
map, evidence ladder), or `docs/runtime/safety-case.md` if the owner refuses a
new area; entries in `runtime/ADR.md` and `hardware/ADR.md`.

**Blocks.** D3, D16, D18; any physical build.

### D3 · Make the safety functions independent of the thing they gate

**Question.** Which safety functions must be independent of the main computer,
where do they run, how are they tested, and what is the stop architecture?

**Why now.** The adapter produces the safety input *and* executes the command;
the watchdog is a freshness rule inside the deciding process; the e-stop is a
software state. A Linux or process failure removes the safety behaviour the
product relies on.

**Closes.** SAFE-3, SAFE-4, SAFE-5; part of SAFE-9.

**Default.** A microcontroller or safety relay owns the e-stop chain, actuator
power removal, the freshness watchdog, and the basic fault latch; the Linux
runtime may *request* motion and can only *remove* permission. The stop function
has a category and a proof test.

**Lands in.** `docs/runtime/architecture.md` and `docs/hardware/architecture.md`
with an ADR; the contract in `src/robot_cleaner/contracts/control/`.

**Depends on.** D2. **Blocks.** D7, D16.

### D4 · Decide actors, roles, permissions, and tenancy

**Question.** Who are the actors, what may each do, on which robot and which
company's data, and how is that represented and enforced?

**Why now.** There is one unauthenticated `CommandAuthority` label. Every
supervision, fleet, privacy, and service decision needs the actor model, and
retrofitting identity into a digest-chained evidence store is expensive.

**Closes.** PROD-1, PLAT-11; underpins PROD-2, PROD-8, DATA-2, DATA-1.

**Default.** Four roles (field technician, remote supervisor, company admin,
service engineer) and two machine identities (robot, cloud service), scoped to
a company and a robot; authority is an authenticated session, not a label; the
local panel always outranks remote.

**Lands in.** A product/platform requirements section, a data model in
`docs/general-architecture/data-models.md`, and an ADR.

**Blocks.** D5, D6, D12, D13.

## Phase 1 — decide before the P0 gate is called meaningful

### D5 · Design supervision as a protocol and a console

**Question.** What does the supervisor see, at what latency and bandwidth, what
may they do, when must the robot ask, how is control handed back, and which
interventions count as a failed attempt?

**Why now.** "A person watching rather than driving" is the product's central
claim and has no interface, no escalation taxonomy, no handback, and a metric
that punishes the safety function.

**Closes.** PROD-2, PROD-3, AUTO-10, SAFE-6.

**Default.** Three escalation classes (inform, approve a preregistered
exception, take control); a console with a live job view, fault history, and
one intervention control; a handback that revalidates state and re-reads the
belief; preregistered exception approvals do not fail the attempt, control
takeover does.

**Lands in.** A `docs/runtime/supervision.md` and a product requirement; the
accounting rule in `docs/evaluation/`.

**Depends on.** D4.

### D6 · Define the job lifecycle and the robot–cloud contract

**Question.** How does a job get to the robot, what crosses the wire, what
happens offline, and what does the robot return?

**Why now.** The job specification has no author outside the scene generator,
there is no dispatch seam, and the required fast policy role already assumes a
cloud call. P2 can be deferred; the contract cannot.

**Closes.** PROD-4, PROD-5, PROD-6, PROD-8, PROD-14, PLAT-5; part of PROD-7.

**Default.** A versioned job bundle (job spec + scene reference + permissions)
delivered as a signed file or API; an append-only event/telemetry uplink with
an offline buffer; a completion package (job record + proof images + digests)
returned; device and company ids on every message.

**Lands in.** A new `docs/platform/` area or `docs/general-architecture/` plus
an ADR; contracts in `src/robot_cleaner/contracts/`.

**Depends on.** D4.

### D7 · Pick the edge runtime, release target, and update path

**Question.** What runs on the robot, under which OS and scheduler, with what
real-time guarantees, persistence, crash recovery, and OTA/rollback?

**Why now.** The safety contract is expressed in simulation seconds; the only
assembly point is a CLI; events are buffered in memory until the run ends; a
missed deadline cannot fail a test.

**Closes.** SAFE-9, PLAT-1, PLAT-8, PLAT-9, PLAT-14; part of PLAT-6.

**Default.** A Linux edge image with the safety MCU beside it, a supervised
process set with restart policy, append-only local event persistence, signed
A/B updates with rollback, and a hardware-in-the-loop test in the release gate.

**Lands in.** `docs/infrastructure/` plus a runtime ADR; `pyproject.toml`/CI for
the build.

**Depends on.** D3, D6. **Blocks.** D18.

### D8 · Publish the hardware description and control contract

**Question.** Which physical channels exist, in which units and frames, at what
rate, with which ranges, calibration revision, and fault taxonomy — and how does
a second prototype reuse the runtime?

**Why now.** The safety input cannot express wind, tilt, force, water, battery,
wheel load, or brake state; command ranges are copies of one mechanism revision
and wider than the machine; the URDF is the only abstraction.

**Closes.** PHYS-14, AUTO-1 (physical side), parts of AUTO-12 and SAFE-9.

**Default.** A versioned hardware-description artifact separate from the URDF:
channels, units, frames, ranges, rates, calibration revision, and faults;
range authority moves to the description; the runtime reads only the contract.

**Lands in.** `docs/simulation/hardware-definition/` and
`docs/runtime/features/control-loop/`; contracts in
`src/robot_cleaner/contracts/control/`.

**Depends on.** D2. **Blocks.** D9, D11, D16.

### D9 · Specify the sensor suite, calibration, and sensor health

**Question.** What sensors exist on the real machine, at what rate and latency,
and how are intrinsics/extrinsics produced, verified, versioned, and invalidated?

**Why now.** `depth`, `semantic`, and `normal` are policy channels with no
physical depth source; refit is routine and recalibration is undefined; the
wind input has no instrument.

**Closes.** AUTO-1, AUTO-2, PHYS-7; part of SIMA-3.

**Default.** A sensor table per platform (simulated, bench, field); depth from
stereo or ToF with a stated error; semantic/normal channels debug-only and
forbidden in a counted attempt; a calibration artifact with a field check after
every mast refit; per-sensor health state.

**Lands in.** A new `docs/hardware/sensing.md`, with the observation rule in
`docs/runtime/features/control-loop/`.

**Depends on.** D8. **Blocks.** D10, D15.

### D10 · Define the state estimate, the map, and the uncertainty contract

**Question.** What is the robot's state, how is it fused, what uncertainty does
each field carry, how is the map represented and queried, and what happens when
estimates disagree?

**Why now.** Localization is a point with a scalar confidence; the map has no
data model; the job-site edge is supplied by the scene; confidence gates are
uncalibrated constants.

**Closes.** AUTO-3, AUTO-4, AUTO-5, AUTO-9; part of AUTO-11.

**Default.** One typed state estimate with per-component provenance,
covariance/interval, and a consistency gate; a layered map with explicit
unknown space and a query API returning value + uncertainty + age; declared
versus estimated job-site edge with an intersection rule that never widens a
declared region in a counted attempt.

**Lands in.** A new `docs/policy/estimation.md` (or `mapping.md`), consumed by
`perception.md` and `navigation`.

**Depends on.** D9. **Blocks.** D11, D14.

### D11 · Decide the planning and control architecture

**Question.** What planning layers exist, what does each optimise, what is the
control law per axis, and what closes the force/alignment loop?

**Why now.** A spatial goal goes to a planner that does not exist; navigation
can only refuse; control stops at actuator bounds; alignment is one sentence.

**Closes.** AUTO-6, AUTO-7, AUTO-8, AUTO-13; part of AUTO-11 and AUTO-12.

**Default.** A two-layer planner (job/route over the map, short-horizon local
planner producing a time-parameterised feasible trajectory) and per-axis
controllers with rate, feedback, tolerance, saturation, a contact-force loop, a
braking model that feeds the navigation buffer, and a named alignment phase.

**Lands in.** `docs/policy/` (planning, control) and the cleaning feature's
alignment contract.

**Depends on.** D8, D10. **Blocks.** D15.

### D12 · Make the dataset a real artifact and name the ML owner

**Question.** What is a dataset as a stored object, who may create or amend a
split, who signs off adequacy and a checkpoint, and where does inference run?

**Why now.** `data_revision` is optional free text; training reads reservations
directly; there is no dataset digest, labelling pipeline, registry, or release
authority; the team that trains can also certify.

**Closes.** DATA-1, DATA-3, DATA-4, DATA-5, DATA-6, DATA-7, DATA-8, DATA-9,
DATA-10, DATA-11, DATA-14.

**Default.** A `DatasetRecord` (digest, selection predicate, members, split,
lineage) written by a materialisation step that is the only training input; a
split custodian separate from the model owner; a model registry pinning weights,
prompt, and provider revision; a named release approver recorded in the
candidate freeze.

**Lands in.** A new `docs/data/` epic (or a data feature under policy) and an
ADR; types in `docs/general-architecture/data-models.md`.

**Depends on.** D4, D6.

### D13 · Decide privacy and data egress

**Question.** What imagery may leave the robot, to whom, under what lawful
basis, with what redaction, retention, and deletion, and how is that audited?

**Why now.** Household imagery is personal data; the fast role is budgeted
around a cloud call; `LOG-004` says "where privacy policy allows" and no policy
exists.

**Closes.** DATA-2, PROD-7, PLAT-12; part of PROD-10.

**Default.** A per-request egress contract as a field of the prediction request
(input slots, resolution, redaction, provider allowlist, region); raw media
separated from derived evidence; a deletion procedure that removes raw media
and invertible derivatives while keeping digests and arithmetic.

**Lands in.** `docs/policy/data.md` plus a `privacy.md`; the job-record storage
doc for retention.

**Depends on.** D4, D12.

### D14 · Decide the qualification statistics and the human baseline

**Question.** What sample size, interval method, multiplicity control, power
target, quota independence rule, and human-expert protocol does the bar need?

**Why now.** The bar is a point estimate with 20 attempts per quota; the CI
method is an open question; sixteen quota checks at 95% give a family-wise
error near 56%; the human baseline has no methodology.

**Closes.** DATA-12, DATA-13, SIMA-8, SIMA-13; part of SIMA-7 and SIMA-14.

**Default.** A preregistered analysis plan: Wilson or exact intervals with a
stated method, a family-wise or false-discovery rule across quotas, a power
calculation that sets the suite size, a rule for a quota with too few attempts,
and a recorded human baseline with a scoring rubric and inter-rater agreement.

**Lands in.** `docs/evaluation/features/policy-qualification/` (requirements,
ADR, testing) and `docs/policy/experiments/`.

**Depends on.** D10, D12.

## Phase 2 — decide before hardware and field work

### D15 · Write the fidelity requirements and the sim-to-real plan

**Question.** Which phenomena must be simulated, at what fidelity, how is
fidelity validated, which parameters need bench identification, and where is
the boundary of a simulation claim?

**Why now.** No fidelity document, no claim-to-phenomenon map, no parameter
identification, no domain randomisation, and wind/hose/water/battery are inputs
rather than physics.

**Closes.** SIMA-1, SIMA-2, SIMA-3, SIMA-4, SIMA-5, SIMA-7, SIMA-9, SIMA-10,
SIMA-12, SIMA-14, PHYS-13.

**Default.** A fidelity matrix (phenomenon × claim × fidelity × validation), a
bench parameter table with target accuracy, a domain-randomisation policy for
the gap, and an explicit statement that a simulated rate is not a physical
claim until the bench table closes.

**Lands in.** `docs/simulation/` (a `fidelity.md` and a bench plan under
`hardware/`).

**Depends on.** D9, D10, D11, D14.

### D16 · Establish the physical engineering basis

**Question.** What are the structural allowables, mast stiffness and vibration
budget, joint tolerances, outrigger lock and feet, peak power and thermal paths,
water control and tether, and environmental envelope?

**Why now.** The machine is a point mass plus a kinematic tree; the numbers that
decide buildability do not exist.

**Closes.** PHYS-1, PHYS-2, PHYS-3, PHYS-4, PHYS-5, PHYS-6, PHYS-8, PHYS-10.

**Default.** One stress/fatigue case per element with explicit factors; a tip
stiffness derived from the brush band and pose budget; a tolerance stack that
decides mechanism accuracy versus measured pose; a lock-and-hold outrigger with
a mechanical wheel brake; a two-column continuous/peak power and thermal budget;
a hose decision (carried or trailed) with a length and interlock; an ingress and
temperature target per zone.

**Lands in.** `docs/hardware/mechanism.md`, `architecture.md`, `stability.md`,
and a new water/electrical document; research studies where the arithmetic lives.

**Depends on.** D2, D8.

### D17 · Decide the service, manufacturing, and cost model

**Question.** What is the BOM and cost roll-up, make/buy, assembly and EOL test,
wear-part list and intervals, field diagnostics, spares, warranty, and
end-of-life?

**Why now.** The `$4,000` target has no arithmetic, and the subscription
promises uptime with no maintenance architecture.

**Closes.** PHYS-11, PHYS-12, PROD-11.

**Default.** A costed prototype BOM, a one-page EOL test, a wear-part table with
intervals, a service procedure per replaceable unit, and a handling class
(two-person lift or roll-on ramp) that the mass target must meet.

**Lands in.** A manufacturability/lifecycle document under `docs/hardware/`;
owner rows in `hardware/todo.md`.

**Depends on.** D16.

### D18 · Set the regulatory route and the evidence ladder

**Question.** Which standards apply, what evidence does each need, and how are
simulation, bench, and field evidence separated and labelled?

**Why now.** The regulatory question is open with no gate before the first
field trial, and simulation evidence is currently the same kind of artifact as
physical evidence.

**Closes.** PROD-12, SAFE-11; part of SAFE-12 and SIMA-14.

**Default.** A standards map (machinery, EMC, electrical, IP, water, GDPR), an
evidence ladder with a label per claim (simulated, bench, field), and a gate
before step 21 that refuses a field trial without the pre-trial items.

**Lands in.** `docs/safety/` and the PRD's P2 acceptance.

**Depends on.** D2, D15, D16.

## Phase 3 — decide before the product scales

### D19 · Separate simulation time from commercial time

**Question.** Which quantities use simulation time, which use wall clock, and
how are job duration, battery runtime, utilisation, and supervision latency
measured and recorded?

**Why now.** Only simulation time exists in the schema, while every commercial
claim is wall clock.

**Closes.** PROD-9, PLAT-8 (time part); part of SIMA-9.

**Default.** Two explicit clocks in every record: `simulation_time_s` for
reproducibility and `wall_time_utc` plus monotonic duration for operations;
commercial metrics computed from wall time; the four-hour budget a measured
distribution, not a target.

**Lands in.** `docs/general-architecture/data-models.md` and the job-record
storage doc.

**Depends on.** D6.

### D20 · Decide contract evolution, provenance, and supply chain

**Question.** How do stored records, wire contracts, models, and configuration
evolve; how is a revision string resolved to a build; and what licence,
vulnerability, and provenance gate applies?

**Why now.** Stored records are immutable and closed with no migration rule;
revision provenance is a free string; no supply-chain gate exists. Retrofitting
this after evidence exists is expensive.

**Closes.** PLAT-2, PLAT-3, PLAT-4, PLAT-10, PLAT-13; part of PLAT-6.

**Default.** Schema versions with upcasters on read and a deprecation window; a
build manifest resolving every revision to a commit and artifact digest; a
licence and vulnerability gate in CI; a registry of extension points with a
conformance test.

**Lands in.** `docs/general-architecture/` (contracts, data models, CI).

**Depends on.** D6, D8.

## Sequence at a glance

| Phase | Decisions | Gate it protects |
| --- | --- | --- |
| 0 | D1, D2, D3, D4, D8, D12 | Any further code, and the honesty of the P0 contracts |
| 1 | D5, D6, D7, D9, D10, D11, D13, D14 | A P0 rate that means something |
| 2 | D15, D16, D17, D18 | The first bench prototype and field trial |
| 3 | D19, D20 | Fleet scale, audits, and evidence that survives a release |

## The cheap-now, expensive-later five

If the owner does only five things this batch, these are the ones that change
the shape of everything after them:

1. **D4 — identity and roles.** Retrofitting tenancy into digest-chained
   evidence is the classic irreversible mistake.
2. **D6 — the robot–cloud contract.** Every field trial produces data; without
   the seam it produces unusable data.
3. **D8 — the hardware description contract.** The first wire is cheaper to
   design than the second rewrite.
4. **D12 — the dataset artifact.** Without it, no training run is reproducible
   and no adequacy claim is checkable.
5. **D19 — two clocks.** It is a field in a record today and a schema migration
   after the first field trial.
