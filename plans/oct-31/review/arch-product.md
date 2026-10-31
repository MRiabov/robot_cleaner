# Architecture deep dive: Product and operating model

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
4 critical, 8 high, and 2 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# PROD · Product, actors, and the operating model around the robot

Scope: the system as a business, not the machine. Who uses it, what the job is
end-to-end, what supervision actually is, what the fleet layer carries, who
serves and repairs the robot, and which decisions nobody owns.

Method: read `prd.md`, `development-plan.md`, `development-context.md`,
`glossary.md`, `runtime/`, `evaluation/`, `hardware/`, `infrastructure/`,
`policy/`, `development-principles.md`, `docs/README.md`, the todo ledgers, and
`src/robot_cleaner/contracts/jobs/job.py`. A gap is reported only where an
architectural concern (actor, component, interface, data flow, quality
attribute, life-cycle stage, or decision) has no owner — not where a sentence is
wrong.

The framing fact: the repository is an excellent specification of **one robot
attempt on one simulated job**. Everything that makes it a product sold to a
cleaning company — assignment, supervision, identity, evidence, service,
compliance, money — exists only as requirement rows in `prd.md`, and the PRD
itself declares that layer undefined ("No platform architecture is defined; this
is P2", `prd.md` §Out of scope). Fourteen of those rows are load-bearing and
have no seam at all.

---

### PROD-1 · No actor, role, permission, or tenancy model
Severity: critical

**What the architecture must decide:** who the principals are (cleaning company
account, administrator, field technician, remote supervisor, maintenance
technician, property owner or tenant), what each may see and do, how identity is
proven on a device that lives in a van, and how one company's robots, job
records, property maps and images stay separate from another's. It must also
decide how a person's action is attributed, because REM-005 requires every
remote intervention to record "who, when, and what".

**What exists today:** a four-row parties table (`prd.md` §The parties), three
roles in one requirement (COM-005), four glossary entries (`glossary.md`
§People), and one deliberate refusal: command authority is a source *label*
(LOCAL/REMOTE/AUTONOMY) with precedence and no authentication
(`runtime/features/command-authorization/ADR.md` 01), whose open question asks
if that mechanism must be decided there. P0 scope explicitly excludes accounts
and databases (`development-principles.md` §Scope and escalation).

**What is missing:** an identity and permission model; a tenant key on every
stored result; actor identity on runtime events — `runtime.operator_intervention`
has no documented actor field, so REM-005 cannot be satisfied by the current
event schema; and a definition of the administrator, who appears exactly once in
the whole tree.

**Consequence:** no shipped behaviour can answer "who did this", the remote
supervisor cannot be enabled without inventing authentication inside the safety
path, and two companies' customer imagery and property maps would land in one
store by default.

**Where it should live:** a new product/platform epic architecture plus an ADR;
the authentication question is resolved as a superseding entry in
`runtime/features/command-authorization/ADR.md`; tenant keys belong in
`evaluation/features/job-records/data-models.md`.

**Recommendation:** tenant = cleaning company; a fixed role enum for principals;
every runtime and job event carries a principal id even when the authority label
is LOCAL; the safety path still keys on the label, proven by physical enrolment
at the local panel.

---

### PROD-2 · "A person watching rather than driving" has no console
Severity: critical

**What the architecture must decide:** what the field technician and the remote
supervisor actually see, on which device, at what refresh rate and bandwidth,
which actions they may take and with what confirmation, and what one supervisor
does with several robots. This is the product's core interaction and its
differentiator; it is currently a verb list.

**What exists today:** OPR-004 gives a status list (connected, armed, moving,
cleaning, paused, faulted, water on/off, tank or hose, battery); OPR-005..007
give verbs; REM-001..007 give remote visibility, three intervention verbs, and
"prioritised alerts" for several robots; AUT-001 requires "enough camera
feedback" without a number. `runtime/architecture.md` names "the local control
panel" as a consumer of the controller API, and `contract.md` lists the methods
it calls. Nothing describes the panel, the console, the alert, or the view.
`ASSISTED` is defined only as "a person requested the action" and has no
remote-specific behaviour.

**What is missing:** a supervision data model (team view, robot card, alert with
priority, acknowledgement, escalation, timeout); a video and status latency and
bandwidth budget; a defined degraded mode when video is unavailable on a
residential cellular link; an intervention record type carrying actor, action,
timestamp and effect; and a supervision ratio (robots per supervisor, robots per
technician).

**Consequence:** REM-001, REM-006, OPR-004 and OPR-005 have no acceptance that
can be run; the P2 field-trial line "remote visibility or intervention for at
least one field-trial workflow" has nothing to trial; and the intervention rate
the qualification report publishes cannot be attributed to a person or a
surface.

**Where it should live:** a new supervision epic with `architecture.md`,
`data-models.md` and `verification.md`, consuming the runtime event stream and
telemetry gateway; `hardware/architecture.md` keeps the on-robot gateway.

**Recommendation:** two surfaces over one typed snapshot: a technician panel
bound to the local control source, and a read-mostly supervisor console whose
whole action set is pause, skip, request local check, and acknowledge — with a
stated 1 Hz status and one video stream as the design point.

---

### PROD-3 · Exceptions are never classified, and supervision contradicts the acceptance rule
Severity: critical

**What the architecture must decide:** which exceptional conditions require a
person, at what class, with what approval, and what happens if nobody answers.
The PRD asserts that supervision includes "approve a classified exception" and
simultaneously that "routine … exception approval" is not autonomy
(`prd.md` lines 52–56), but no document defines an exception class, a
"routine" threshold, an escalation path, an approval budget, or a no-answer
policy. The acceptance rule then goes further and makes *any* human approval or
intervention that changes the outcome an autonomous failure (`prd.md` lines
331–335), while REM-003 makes approving a policy proposal a product feature.

**What exists today:** reason codes that describe *why the machine refused*
(`CommandRejectionReason`, `StabilityReason`, ENV-003's stable scene reason
codes) and an `intervention_rate` in the qualification report. No exception
taxonomy, and no link between a refusal reason and an escalation decision.

**What is missing:** a closed `ExceptionClass` enum with a per-class rule
(autonomous refusal, local-only, supervisor-approvable), the per-job approval
budget that separates "classified exception" from "not autonomous", the
escalation and timeout behaviour, and the counting rule the qualification suite
uses for each class.

**Consequence:** the P2 rate is uninterpretable — a policy that stops and asks
for approval on a third of jobs could still report 90 % — and the field
workflow has no rule for when to call the supervisor, so supervisor staffing
cannot be planned.

**Where it should live:** `prd.md` §Supervision plus a supervision ADR; the same
taxonomy must appear in `evaluation/features/policy-qualification/`.

**Recommendation:** one enum, one table from class to rule, and one number: a job
that needs more than its stated approval budget is not an autonomous success,
whatever the completion rate says.

---

### PROD-4 · The job specification has no author, and no way to reach the robot
Severity: critical

**What the architecture must decide:** at a real property, who produces the
target pane list, the expected unreachable or manual panes, the protected
objects, the water supply mode and the terminal pose — and how that artifact is
versioned, delivered to the robot agent, accepted or refused, and superseded if
the job changes mid-visit. In simulation the scene generator creates it as
`ResidentialTaskTruth`; the policy "reads it and never writes it"
(`policy/architecture.md` §Context). There is no production analogue.

**What exists today:** ENV-001 and ENV-004 define the fields from the scene
side; OPR-006 lets the technician select windows from "a job checklist" whose
origin is unstated; OPR-008 mentions a reusable map; window-order requires stable
job/window/pane ids and one status per pane.

**What is missing:** the authoring flow (office proposal, kerbside confirmation,
or policy-proposed and person-confirmed); validation of the list against the
actual site; version, re-issue and mid-job scope change; and a job-assignment
interface to the robot agent with a typed accept/refuse result — the one thing
the simulator runner does silently today.

**Consequence:** build steps 21–22 have no way to start a real job; the
"counted job", on which every published number depends, has no production
definition; and a customer asking for one more window mid-visit has no
representation.

**Where it should live:** a new job-intake feature (or an extension of
`policy/features/window-order/`) with `architecture.md` and `data-models.md`;
the job specification becomes a versioned artifact with a named producer in
`prd.md`.

**Recommendation:** offsite proposal from the stored property profile, kerbside
confirmation by the technician before the first pass, then one immutable
assignment the robot may refuse — scope changes are a new assignment, never a
live edit during a pass.

---

### PROD-5 · No end-to-end job life cycle or dispatch seam
Severity: high

**What the architecture must decide:** the states of a business job — sold,
scheduled, assigned, en route, on site, started, paused, part-completed, failed,
reviewed, billed — which system owns each, and where the robot's record stops and
the company's system begins. The route is "the unit a company scales, schedules,
and sells" and is explicitly "not a runtime concept" (`glossary.md` §Route);
window-order excludes "fleet scheduling, route planning between job sites, and
quoting".

**What exists today:** `Job`, `Route`, `JobSummary` (pane statuses plus
estimated runtime, water and battery), and the evaluator's `JobEvaluation`. No
dispatch record, no assignment, no start authorisation ("who may start a job at
this property"), no handover to a company system beyond LOG-003's one-line
"export a job summary for company review".

**What is missing:** the life-cycle state model and transition owners; the
assignment/dispatch record; the system-boundary statement; and an outbound
contract — format, direction, idempotency, per-customer mapping — for the
company's own software.

**Consequence:** COM-004's "job time, robot utilisation, skipped windows,
interventions" and PWR-006's charge-aware planning cannot be computed because
nothing knows when a robot was travelling, setting up, waiting, or idle; and
there is no place for a scheduling tool to plug in.

**Where it should live:** a product architecture section plus the job-intake
feature; `evaluation/` keeps owning the counted attempt.

**Recommendation:** own only the robot-side life cycle (assigned → started →
ended with a reason) and publish one outbound event contract; leave quoting,
payroll and invoicing to the company explicitly, but not the assignment and
outcome handshake.

---

### PROD-6 · A job the robot cannot finish has no product behaviour
Severity: high

**What the architecture must decide:** what happens operationally when the
robot stops short — water out, battery low, wind rising, a blocked side access, a
fault. Who completes the remaining panes (the technician by hand, a second
visit, or nobody), what the customer is told and when, what is charged, whether
another job's slot is sacrificed, and what the record says to each reader.

**What exists today:** the measurement vocabulary is complete — `SKIPPED`,
`MANUAL_CLEANED`, `FAILED`, `INCOMPLETE`, autonomous-incomplete, water and
battery warnings (CLN-007, PWR-004), the stop-on-connectivity rule (MOB-015) —
and every one of them is defined as an *accounting* outcome, not an operating
one.

**What is missing:** an incomplete-job policy, a reason-code → commercial-action
mapping table, the customer notification, and the rebooking path.

**Consequence:** the most common real-world ending has no defined behaviour; the
technician improvises; and "the subscription pays for itself" cannot be
evidenced because the shortfall is never accounted anywhere.

**Where it should live:** product architecture plus the job-intake feature; the
mapping table belongs with the job record so the reason codes stay single-source.

**Recommendation:** every unfinished required pane gets exactly one disposition
(manual, rebook, accepted shortfall) written into the job record, proposed by the
technician's app, and always stated in the customer summary.

---

### PROD-7 · "Proof of the job" and household imagery have no artifact and no policy
Severity: high

**What the architecture must decide:** what evidence the customer receives, in
what form, kept how long, shared with whom — and on what lawful basis a machine
photographs a home, a garden, a neighbour's car and a passer-by. Proof of the
job is named as half the subscription's value (`prd.md` lines 58–60, 69, 428);
LOG-004 permits images "where privacy policy allows" while no privacy policy
exists anywhere in the tree.

**What exists today:** `JobEvaluation` — evaluator-owned, with `attempt_id` and
`counted`, and an invariant that "no stored result carries a raw image";
LOG-003's one-line export; and `policy/data.md` deferring field capture to "its
own privacy decision", unnamed. `policy/features/window-order` records pane
statuses, which is the closest thing to a customer artifact.

**What is missing:** a customer-facing evidence artifact (schema, media
references, retention, sharing, redaction); the capture rules for bystanders and
neighbouring property visible from a front garden; the deletion and
subject-request path; and the separation between the evaluator record and the
customer record, which today are the same name for different things.

**Consequence:** the differentiator cannot be delivered, and capturing household
imagery without a stated basis is a live legal exposure in Ireland/EU; the only
existing record is contractually the evaluator's, so it cannot be shown to a
customer without shipping `counted` and attempt internals.

**Where it should live:** product architecture plus an evidence/privacy ADR owned
outside `evaluation/`; `job-records` keeps the evaluator artifact and states the
customer artifact as a consumer.

**Recommendation:** two artifacts — an immutable customer job report (pane
outcomes, real timestamps, optional before/after images with a stated retention
window) and the unchanged evaluator record; images live outside the evaluator
root under a written redaction and retention rule.

---

### PROD-8 · The fleet/cloud data plane is absent, not seamed
Severity: high

**What the architecture must decide:** what leaves the robot, at what rate, in
what schema, buffered how long while offline, stored where, for how long; and how
a robot is provisioned to a company. LOG-005/006, PWR-006 and COM-003/005 assume
all of it. This is the clearest "absent with no seam" in the tree:
`infrastructure/` is developer compute only ("There is no runner pool, no
dispatch program, and no persistent remote studio"), and the PRD states the
platform is undefined.

**What exists today:** two outward seams, neither wired for a fleet — the
append-only `RuntimeEvent` stream written to local JSONL, and the job record. No
robot serial, company id, wall-clock time, location or wire schema on either;
`job_id` is a bare `str` in `contracts/jobs/job.py` against the repository's own
typed-identifier rule.

**What is missing:** a device registry and provisioning flow; a telemetry ingest
contract with a stated rate and payload; offline-first store-and-forward
behaviour; retention; and tenancy on the store.

**Consequence:** "fleet oversight, updates, telemetry-backed support, job
analytics" have no path; a job completed on a site with no signal cannot be
proven later; and any future platform must retrofit identity into stores that are
declared append-only and hash-chained, which is the expensive way to do it.

**Where it should live:** a new platform/fleet epic; the seam additions belong in
`evaluation/features/job-records/data-models.md` and the runtime event envelope
now, at P0 cost.

**Recommendation:** add robot id, company id and a wall-clock pair to both
envelopes while they are still cheap to change, define a bounded telemetry
sample set, and defer the platform itself.

---

### PROD-9 · Only simulation time exists, and every commercial measure is wall clock
Severity: high

**What the architecture must decide:** how a real job's duration is measured and
attributed. Every timestamp in the system is simulation time: the trace is
"never wall-clock time", the job record has no duration field, and the runtime
refuses on simulated staleness. Yet COM-004 wants job time and utilisation,
LOG-002 wants "runtime", PWR-002 claims "4 hours under documented normal use",
and the field-trial acceptance wants "the data needed to judge route economics".
`JobSummary.estimated_runtime_s` is an estimate, not a measurement, so even the
one runtime number is not a measurement.

**What exists today:** one clock, deliberately, with a strong and correct
argument for simulated behaviour (`simulation/simulation-loop/timing.md`,
`development-plan.md` rule 6). The only wall-clock quantities recorded are
inference latency in the experiment result record.

**What is missing:** a wall-clock layer — session start/end, per-stage durations
(setup, travel, per pane, pauses, downtime), the skew relationship to the
simulated clock on a real robot, and the distinction between estimated and
measured duration in the schema.

**Consequence:** route economics, the four-hour claim and robot utilisation
cannot be measured after a trial, so the trial cannot close its own acceptance
line; and a slow policy origin cannot be distinguished from a slow robot.

**Where it should live:** job-records (schema) plus a product measurement
section; `simulation/simulation-loop/timing.md` keeps owning simulated behaviour.

**Recommendation:** dual-stamp the artifacts — simulated time for behaviour,
wall time for duration — with one per-stage duration breakdown per job that no
behaviour ever reads.

---

### PROD-10 · The reusable property map has no owner, life cycle, or privacy basis
Severity: high

**What the architecture must decide:** the artifact that makes the second visit
cheaper than the first. OPR-008 is a single row: the technician "shall keep a
reusable scene map for a recurring property owner". `scene` is a reserved
internal term for the simulated site, which is itself evidence that no production
concept exists. Nothing defines the first-visit/repeat-visit split, invalidation
when the property changes (a new car, gate, fence, hedge, season), what happens
when the customer changes cleaning company, or deletion.

**What exists today:** the simulated scene/estimated-map formats, and OPR-008.
No published data model in `general-architecture/data-models.md`, no owner in any
ledger.

**What is missing:** a `PropertyProfile` model (versioned geometry, pane
inventory, access notes, prior outcomes, media references), its invalidation and
re-survey rule, its storage and tenancy, and its lawful basis and deletion path.

**Consequence:** every visit repeats the survey cost the business case depends on
removing, while a stored map of someone's garden becomes personal data with no
owner, no retention rule and no deletion route.

**Where it should live:** product architecture plus a property-profile feature
that consumes the scene and estimated-map formats; the glossary needs the term.

**Recommendation:** a versioned profile keyed to property and company, cheaply
invalidated by a kerbside check each visit, owned by the company account and
deletable on request.

---

### PROD-11 · Service, maintenance, and consumables have no model
Severity: high

**What the architecture must decide:** who cleans the filter, changes the brush,
replaces the lens shield, re-calibrates after a routine mast refit, stores and
charges the robots between jobs, transports them, and repairs them; what the
service interval is; how a fault code becomes a service action; what the
field-replaceable units and spares are. Uptime is what the buyer pays for, and it
has no owner.

**What exists today:** "maintenance tracking" as a requirement row (LOG-006),
"maintenance tooling" in the subscription's risk mitigation, "maintenance
burden" as a trade-off in `hardware/stability.md`, and a hardware line that
makes mast attach/recalibrate "a routine field action, not a workshop
procedure" — without saying who performs it or how competence is assured.

**What is missing:** a wear and life model per consumable; scheduled versus
condition-based service; a fault-code → service-action map; a service record
against the robot id; the between-jobs handling model (wet robot, charge,
storage, transport); and a maintenance actor in the party list.

**Consequence:** the subscription's maintenance claim cannot be built or priced;
brush wear silently degrades cleaning quality with no data; and MTTR — the
variable that decides whether a route survives a fault — is unmeasured.

**Where it should live:** `hardware/` gains a service architecture section; the
service record belongs in the platform data model; COM-003's claim needs it.

**Recommendation:** define a minimal field-replaceable-unit list with wear days,
a fault→action table, and record every service event against the robot id before
the first field trial.

---

### PROD-12 · Regulatory, insurance, and pre-trial compliance is an open question with no owner
Severity: high

**What the architecture must decide:** the conformity route (machinery, EMC,
electrical and water safety for a wet machine near outdoor sockets and hosepipes),
public and product liability cover, the GDPR basis for imagery, operator
training and competence, a method statement and per-site risk assessment, and
who signs off. The PRD asks exactly this as an open question ("What regulatory,
insurance, and job site safety requirements apply before paid trials in
Ireland?") and stops; the risk table's liability row lists mitigations as "product
work" with no artifact.

**What exists today:** the question, the risk row, and build steps 21–22 whose
acceptance is "a supervisor" and "a field trial". No compliance gate exists
between step 20 and 21, and no party in the tree is the regulator or the insurer.

**What is missing:** a compliance gate in the build order, an owner outside
engineering, a training curriculum with a competence record, and a site
risk-assessment template that the field workflow consumes before a job starts.

**Consequence:** the physical milestones can be declared met with no legal basis
to operate them, and the first paid trial pushes unbounded liability onto the
buyer's insurance rather than the product's.

**Where it should live:** a new product/compliance document plus an ADR, and a
gate row in `development-plan.md`; `hardware/ADR.md` stays technical.

**Recommendation:** insert one gate before the supervised prototype that must
name the conformity route, the cover, the training standard and the site
assessment template; no gate, no trial.

---

### PROD-13 · The vehicle hose is a tether the operating model ignores
Severity: medium

**What the architecture must decide:** the hose from the van to a moving robot is
the normal water supply (tank is explicitly the reserve), so it decides which
panes are reachable, whether a side passage can be traversed at all, whether the
technician is free to supervise (someone must tend the hose), how a footpath
crossing is handled, and what happens when it snags on a gate, a car or a
planter. The architecture treats it only as a mast load (ARM-013,
`hardware/stability.md`) and as water routing (`hardware/architecture.md` §Water
system); hose length and dynamics are out of scope for simulation.

**What exists today:** a load term, a routing requirement, a changeover manifold,
and CLN-001/002's "hose where it reaches, tank where it does not" — no length,
no routing practice, no detection, no job-level constraint.

**What is missing:** a maximum working hose length; a routing and footpath rule;
a hose-bind fault that stops motion; and a `water supply mode` that is derived
from reach rather than declared per job.

**Consequence:** the "clean front and rear from one parked van" assumption is
unvalidated, the technician's real workload — and therefore the supervision
ratio of PROD-2 — is unknown, and a snag is a stability input rather than a job
constraint.

**Where it should live:** `hardware/architecture.md` (water system) plus the
product operating model; `policy/features/navigation/` needs the constraint.

**Recommendation:** state a maximum working hose length, make a hose bind a
detected fault that stops motion, and let the job specification split the visit
into hose-reach and tank-reach phases.

---

### PROD-14 · The P2 product layer has no epic, no ledger, no acceptance, and no economics
Severity: medium

**What the architecture must decide:** where product, platform, service and
commercial work lives and how it is accepted. The build order's last four rows
name an owner ("policy, runtime", "hardware") and a check ("the owner driving",
"a bench measurement", "a supervisor", "a field trial") that is prose, not a
check. There is no epic document, no requirements/testing/verification set and no
todo ledger, while `docs/README.md` the router and the todo index list only five
epics and no product or platform area. The docs conventions require that document
set per feature, so nothing here can be reviewed, scheduled or closed. In the
same hole sits the money: COM-002's `$4,000` and `$2,500`/month have no cost model
— no BOM rollup, no install or service labour, no cellular data, and no
inference cost, although `policy/README.md` §"What a tier costs" counts "one
fast call per `1 s` chunk", which over a four-hour job is thousands of calls per
robot-day that the subscription must absorb.

**What exists today:** the requirement rows, the hardware prototype sequence, and
one chassis quote of about `$2.5k` that predates the current design.

**What is missing:** an epic home with the standard document set; a unit-economics
model with a cost per job and a break-even utilisation; and a measurable closing
step for the physical product.

**Consequence:** every gap above has nowhere to be owned, physical acceptance
stays prose, and the commercial hypothesis cannot be falsified before hardware
spend.

**Where it should live:** a new `product/` (or `platform/`) epic in the docs tree,
a row in the build order that closes it, and an entry in the todo index.

**Recommendation:** create the epic with one closing step — "one paid,
supervised job at one property, with a complete record, a measured cost per job
and a customer sign-off" — and put the cost model inside it.
