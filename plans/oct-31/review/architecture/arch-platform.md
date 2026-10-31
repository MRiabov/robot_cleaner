# Architecture deep dive: Software platform

Status (2026-10-31): open. Read-only architectural review at commit `b3bb8d85`.
5 critical, 7 high, and 2 medium gaps.

Part of [the architecture audit](architecture-audit.md); the consolidated index
is [the gap register](architecture-gaps.md). This file holds the evidence,
options, and recommendation per gap.
# Platform architecture: gap analysis (PLAT)

Scope: system decomposition and assembly, contract/schema evolution, configuration,
extensibility, deployment and release, cloud/fleet services, security, operations,
developer experience, product observability, localisation/regulatory configuration,
and supply chain. Repository state as read on 2026-10-31.

Severity is about architectural exposure, not about delivery priority. A `critical`
gap is one where a decision made later costs a rewrite of something already frozen
(a stored evidence format, a safety contract, a published seam). A `high` gap blocks
a named next step. A `medium` gap is survivable but will be paid for repeatedly.

## The placement problem, which shapes every recommendation

The document tree has no home for platform concerns, and it is closed by rule: the
epic list is closed and adding one is an entry in `docs/general-architecture/ADR.md`
(`file-trees.md`). `general-architecture/` is defined as "rules that are true for
every feature and name no single feature", `infrastructure/` as "shared machinery:
compute, assets, rendering". A cloud service, a robot release, and an operator
identity are none of those: they are a system with a lifecycle, not a rule and not
a shared tool.

So each gap below names a *decision* and a *home*, and several homes require the
same ADR entry: a `platform/` area, admitted as a new top-level area with an
explicit P0/P2 split. Until that entry exists, platform work has nowhere to be
specified, which is the mechanical reason the gaps persist: they are not forgotten
requirements, they are unpublishable ones.

---

### PLAT-1 · There is no composition root, and the only assembly point cannot be imported

Severity: critical

**What the architecture must decide:** where the deployed system is assembled —
which module owns wiring of ports to adapters, in which process, for which of the
four lifecycles the product implies (evaluator run, robot runtime, simulator
session, cloud worker), and what a consumer is allowed to import to get an
assembled system. Assembly is a contract, not a convenience: it decides what the
base install can do and what a second entry point has to duplicate.

**What exists today:** one console entry point,
`robot_cleaner.orchestration.cli.main:main` in `pyproject.toml`, and that module is
the de-facto composition root: 34 Typer commands, each wiring its own scenario,
adapter and parameter set. Ports exist (`RuntimeEnvironment`, `SimulationClock`,
`EnvironmentAdapter`, `EnvironmentSession`), so the *seams* are typed but the
*assembly* is prose. `SeparatedEpisodeStores` is the one place the tree calls a
"trusted storage composition root".

**What is missing:** an importable assembly module per lifecycle; a rule for what
the CLI is allowed to import; and a check that the base install can build the base
system. Today importing the entry point loads `pxr` through
`simulation.openusd`, so the declared console script of the *base* install depends
on the `render` extra. `check_dependency_extras.py` validates the declaration, not
the import graph, so the rule "the base install pulls no render stack" is checked
in the one place it cannot fail.

**Consequence:** the MuJoCo backend, the evaluator, a robot process and a cloud
worker each grow a second composition root that drifts from the CLI's. Every new
lifecycle copies 34 commands' worth of wiring knowledge, and the base-install
promise is unenforceable.

**Where it should live:** `general-architecture/` gains the assembly rule (one
short document, "composition and entry points"); each lifecycle's root lives with
its epic. The placement of the rule itself needs no new area.

**Recommendation:** declare one `assemble_*` function per lifecycle returning a
typed `Assembled<Lifecycle>` model; make the CLI a thin adapter over them; add a
check that imports each assembly in the base environment and fails on a missing
extra. Then extend `check_dependency_extras.py` to assert the import graph, not
just the dependency table.

---

### PLAT-2 · Stored contracts are immutable and closed, with no evolution or migration rule

Severity: critical

**What the architecture must decide:** which records are frozen forever, which are
upgradable, who owns the upgrade, and what "compatible" means for a reader that
predates a writer. The product keeps qualification evidence as regression data
indefinitely (`job-records/storage.md`: written once, never overwritten, kept after
the run), so the evolution rule is a permanent constraint, not a launch concern.

**What exists today:** records carry a schema tag as a closed set —
`schema_revision: Literal["m9-policy-observation-v1"]`,
`Literal[EVIDENCE_SCHEMA_REVISION]` — and the stored record models are
`extra="forbid"`, `frozen=True`, with digest and canonical-bytes methods. The digest chain is the
proof of the claim (general ADR 04). Formats are recorded per record and per
artifact.

**What is missing:** any statement of what happens when a field is added, renamed,
or removed. There is no upcaster, no reader-version negotiation, no deprecation
window, no rule for a record written under `v1` being read by a `v2` reader, and no
statement of whether a *newer* record may be rejected by an older reader. The
combination of `Literal` tags and `extra="forbid"` makes every change a hard break
by construction, and the immutable-store rule means the old records cannot be
rewritten to match.

**Consequence:** the first field addition to `PolicyObservationRecord` or
`ExperimentResultRecord` either (a) strands every stored qualification result, which
destroys the regression corpus the reliability loop depends on, or (b) is done by
mutating a frozen type and invalidating the digests that prove the number was not
edited. Both outcomes are unacceptable, and both arrive at the first ordinary
schema change.

**Where it should live:** `general-architecture/data-models.md` gains an
"evolution" section next to "the rules"; the per-record policy lives in each
feature's `storage.md`.

**Recommendation:** decide three things explicitly: (1) append-only additive
changes with `extra="ignore"` on read and strict on write; (2) one explicit upcaster
per stored record, invoked by the reader that owns the type, never by the producer;
(3) a versioned reader contract where a reader states the oldest revision it
accepts, and the store refuses a record it cannot prove it reads correctly. Add a
regression test per stored record that reads a checked-in oldest-revision fixture.

---

### PLAT-3 · Revision provenance is a free string, so evidence cannot be resolved back to a build

Severity: critical

**What the architecture must decide:** what a revision identifier *is* — a commit, a
commit plus dirty state, an artifact digest, a tag — and how a consumer resolves it
to bytes. The product's claim is a rate over a frozen candidate on a frozen suite;
the entire chain rests on the identifier being resolvable by a third party later.

**What exists today:** `ExperimentProvenance` carries `software_revision`,
`scenario_revision`, `parameter_revision`, `policy_revision`, `data_revision` as
`str` with `min_length=1`; provider identities carry `weights_digest` and
`inference_configuration_digest` as SHA-256; the scene and stage carry content
digests; `ArtifactIdentity` has `revision: str`. The digest chain is real where it
exists: scene artifacts, runtime mapping, sensor rig, record bytes.

**What is missing:** a rule binding each string to a resolveable object, and a
statement of what a dirty working tree, an uncommitted config edit, or a local
patch does to a run. `parameter_revision` is self-declared *inside* the JSON file it
labels (`"revision": "p0-feasibility-v1"`), so it is a name, not a digest; the file
can change under a stable name. `software_revision` has no stated meaning at all.

**Consequence:** a qualification result can carry a provenance block that is
syntactically complete and semantically void. Two runs with different code can
produce equal `software_revision` strings, and a later reader cannot reproduce the
run. This undermines the one property the whole evidence design exists to protect.

**Where it should live:** `general-architecture/data-models.md` (the rule for
revision fields) and `policy/data.md`, which already owns "seeds and revisions".

**Recommendation:** make every revision field a typed variant: `ContentDigest` for
bytes, `CommitRevision` (commit, plus a dirty-flag that a qualification run refuses
to accept), and `ResolvableRevision` (an identifier plus a locator). Digest the
parameter file, not its self-declared name, and record both. A run that cannot
resolve a revision is not a result.

---

### PLAT-4 · Configuration has no ownership model, no environments, and no reproduction rule

Severity: high

**What the architecture must decide:** which layer owns which knob (product
envelope, robot variant, site/job, run, machine), how a layer overrides another,
which values are secret, how a parameter set is versioned and retired, and how the
exact resolved configuration of a run is reproduced. The repository already treats
"a number without its revisions is an anecdote" as a rule; configuration is the
layer where that rule is weakest.

**What exists today:** 15 JSON files under `config/`, each with its own version key
(`schema_version`, `revision`, `catalog_revision`, `plan_revision`,
`capability_revision`) and its own field naming. `load_stability_parameters(path)`
reads a path and validates against a Pydantic model; the model does not verify that
the file's `revision` matches anything. `pydantic-settings` is used exactly once,
for R2 credentials. `compute.md` states the reproduction rule in one sentence
("read from a tracked file or recorded with the run; never inferred from the
ambient shell") and the model-provider credential has no home at all.

**What is missing:** a configuration contract (one base model with provenance and
layer identity); an environment concept (development, CI, bench, field) and what may
differ between them; a secret model beyond the asset store — a cloud inference
endpoint needs a credential, an egress policy and a quota, and the policy
architecture already assumes a 400–700 ms cloud call; a retirement rule for a
parameter set; and a resolved-configuration digest carried by every run. Units,
locale, language and region are also unaddressed: the unit-suffix convention fixes
SI naming, but nothing decides display language, customer-facing units, or which
regional rule set applies to a job site (road, footpath, property boundary).

**Consequence:** configuration drifts silently across runs, and a stability decision
can be reproduced only if someone guesses which of several `-v1`/`-v2` files was
used. Regional differences are handled by prose in the PRD rather than by a
configured rule set, so the first non-Ireland site is a code change.

**Where it should live:** a new `general-architecture/configuration.md` (layer
model, precedence, secrets, reproduction) plus a `platform/` area for the runtime
environments; `infrastructure/assets.md` keeps owning its own credential.

**Recommendation:** one `ResolvedConfiguration` model with a per-layer provenance
record and a whole-config digest; every run writes the digest and the resolved
values it read; secret fields are typed as `SecretRef` (a name, never a value) so a
resolved-config dump is safe to store. Add `region`, `locale` and `display_units` as
first-class layers now, even if the only supported region is Ireland.

---

### PLAT-5 · The robot-to-cloud seam is undefined while the requirements depend on it

Severity: critical

**What the architecture must decide:** the boundary contract between a robot in the
field and everything off it: what the robot emits, at what granularity, with which
identity and ordering guarantees; what the cloud may send back; how authority is
arbitrated when the two disagree; and what a partition does. This is the one
platform decision that constrains already-frozen contracts (event schema, command
authority, evidence chain), so it cannot be deferred with the platform.

**What exists today:** `CommandAuthority` with `LOCAL`, `REMOTE`, `AUTONOMY` and a
precedence rule; a documented remote supervisor as one of three actors; a runtime
event stream; the explicit deferral in `command-authorization/ADR.md` 01 ("accounts,
credentials, and sessions are P2") with an open question that names the risk; and
the PRD's "no platform architecture is defined; this is P2".

**What is missing:** transport, delivery semantics (at-least-once, dedupe key,
ordering), a session/liveness model for a remote operator, a statement of what the
cloud may *propose* versus what it may *authorize*, the offline behaviour of the
robot when the seam is down for the whole job (which the PRD requires: "stay inside
the inferred job site edge ... when a job ends, on a fault, or during recovery"), and
the unit of upload — job record, trace, frames, or a summary.

**Consequence:** the seam gets discovered while building the remote supervisor, at
which point the event schema, the command authority model and the evidence records
have all been frozen without a delivery model, and the "safe behaviour on network
loss" risk from the PRD is answered by whatever the first implementation happens to
do. Because the event payload is unversioned (PLAT-6), a cloud ingestion contract
would have to be invented against an unstable producer.

**Where it should live:** a `platform/` area, `platform/seam.md`, with the authority
half referenced from `runtime/architecture.md` rather than restated there.

**Recommendation:** specify only the seam now, not the service: an envelope
(id, producer, tenant, robot, job, attempt, monotone sequence, schema revision,
produced-at, content digest), a proposal channel that carries bounded policy
proposals and never actuator commands, an explicit partition rule ("the robot
continues the job; the cloud observes and may only pause"), and a rule that cloud
authority is a *lease* with an expiry the runtime enforces. Answer the open question
in `command-authorization/ADR.md` 01 with a mechanism, even if the mechanism is
implemented at P2.

---

### PLAT-6 · The runtime event is unversioned free-form data, and it is held in memory until the run ends

Severity: high

**What the architecture must decide:** whether the runtime event is a versioned,
schema-bound telemetry contract or a debug convenience. It is currently the only
candidate for the cloud, safety-review and business telemetry path, and it decides
whether a fleet can be queried at all.

**What exists today:** `RuntimeEvent` is `sequence_id`, `event_name`,
`simulation_time_s`, and `fields: dict[str, EventValue]` where
`EventValue = str | int | float | bool`. `safety-review.md` documents the exact
fields per event in a table, and nothing enforces it: the type is a mapping. Events
carry no producer, robot, run, attempt, tenant or schema identity; the sequence is
`len(self.events)` on the `EventLog` instance. `EventLog` accumulates the whole run
in a Python list and writes JSONL once, at the end.

**What is missing:** a typed payload per event name (a discriminated union, which the
repository's own typed-code rule would demand); a schema revision on the envelope;
producer/consumer identity; a bounded-memory write path (an append per event or a
ring buffer with a flush policy); and a join key that ties the event stream to the
episode trace and the job record. The double write to `application.jsonl` and the
event stream has no shared key beyond a timestamp.

**Consequence:** safety review cannot be automated (the fields it must read are
convention, not type), the cloud cannot validate what it ingests, and a four-hour
job attempt accumulates an unbounded list in memory and loses every event if the
process dies — the exact case where the events matter most.

**Where it should live:** `runtime/architecture.md` for the envelope and the write
policy; `runtime/safety-review.md` keeps the field tables, now as the source for the
typed union.

**Recommendation:** replace `fields` with `payload: EventPayload` (a discriminated
union keyed by `event_name`), add `schema_revision`, `producer_id`, `run_id`,
`attempt_id`, and a `trace_entry_digest` join; write per event behind a bounded
buffer with an explicit loss policy. This is cheap now and a migration later.

---

### PLAT-7 · There is no security architecture and no threat model

Severity: critical

**What the architecture must decide:** who may act on a machine and how that is
proven; how a robot is identified to the cloud and the cloud to the robot; how
images and job records are protected in transit and at rest; how signing keys are
held and rotated; how an update is proven authentic; and what the threat model
actually is (property theft/vandalism, hostile neighbour, stolen robot, malicious
tenant, compromised model endpoint, supply-chain injection).

**What exists today:** an explicit, well-argued P0 decision to use a *label* rather
than authentication, with the safety argument for local precedence, and the open
question that names the gap. Secrets: one `.env.r2` at mode `0600`. Actions in CI
pinned by commit SHA. Update integrity, key management and transport security: no
statement.

**What is missing:** everything else. There is no trust boundary diagram, no
authentication for the two human roles the PRD names, no robot identity, no
statement of what data is sensitive (camera frames of private houses are the most
sensitive data this product will ever create), no key custody, no audit of who
intervened, and no rule for a stolen or decommissioned robot.

**Consequence:** the compensating control (local physical presence) is real and
correct for P0, which is precisely why the gap is easy to leave open past the point
where it is cheap. The first cloud call for inference introduces an egress path, a
credential, and a cost-abuse surface into a system whose safety argument is
"nothing off the machine can move it". Retrofitting identity into an evidence chain
built without an actor dimension is a breaking change (see PLAT-11).

**Where it should live:** `platform/security.md` plus a threat model that names
assets, actors and trust boundaries; the authority half stays in
`runtime/features/command-authorization/ADR.md`.

**Recommendation:** write the threat model now, even though implementation is P2,
because it is the document that decides whether the current contracts are
sufficient. Minimum decisions: a robot identity (device key, issued at
provisioning), an operator identity mapped to `CommandAuthority`, signed update
artifacts with a rollback-protected version, and a data classification with a
retention rule for imagery.

---

### PLAT-8 · The real-time and release target is undefined, and the safety contract is expressed only in simulation time

Severity: high

**What the architecture must decide:** what the runtime runs *on* (OS, process
model, scheduling class, container or not, hardware class), what real-time guarantee
it can assume, and how the robot is packaged, signed, updated, rolled back and
pinned. And underneath that: how a contract written in simulated seconds becomes a
contract on a machine whose clock is real.

**What exists today:** `stack.md` defers board deployment, firmware and "production
platform runtime"; `ci-cd.md` states there is no deployment and P0 has no deployed
target; `simulation-loop/timing.md` fixes the control tick at 0.01 s and states that
simulation time advances only when the backend steps; every freshness bound in the
runtime is in simulated seconds (0.5 s command age, 0.5 s observation age, watchdog
expiry, first-missed-step safety input expiry).

**What is missing:** a statement of the field-time model. On a robot, "0.5 s old"
must become a deadline against a monotonic clock with a bounded scheduling jitter,
and "the first missed mechanism step" must become a missed deadline with a defined
consequence. Also missing: the OS/process decision, packaging and dependency
pinning for a device (the lock is a CPU wheel set resolved for `ubuntu-latest`),
artifact signing, OTA with A/B rollback, fleet rollout rings and the version
pinning that lets a qualification result name the software that will actually run.

**Consequence:** if freshness and expiry stay bare floats with no source-labelled
clock, the field implementation either re-derives every bound (and diverges from the
validated envelope) or imports simulated semantics into a real-time loop, where a
"simulation time" that never advances is a silent safety failure. The packaging
decision also arrives at the worst moment: the first prototype, when nobody wants to
re-litigate the runtime contract.

**Where it should live:** `platform/deployment.md` (target, packaging, signing, OTA,
rollout) and a timing decision in `runtime/architecture.md` (field clock and
deadline model).

**Recommendation:** state now that every timestamp is `(clock_source, tick_or_time)`
rather than a bare float, so the same contract holds on a simulator and on a CPU
monotonic clock; and decide the device packaging boundary (process count, real-time
class, update unit) before the first hardware sprint, because it is the constraint
every later deployment choice inherits.

---

### PLAT-9 · No operations model: no SLOs, no durability for the product's number, no capacity or cost budget

Severity: high

**What the architecture must decide:** what "healthy" means for each lifecycle, who
is told when it is not, how long evidence lives and where, how it is restored, and
what a policy qualification run is allowed to cost. The product's measured number is
a service-level object whether or not anyone calls it one.

**What exists today:** structured JSONL logs, one measurement discipline ("report the
measurement with the change": setup time, duration, peak memory, machine, seed), CI
budgets of 15 and 30 minutes, and a policy qualification tier with "sets its own
limit". Durability: `artifacts/` is git-ignored; `compute.md` says there is "no
wrapper to dispatch it and no transport for what a run produces"; the third compute
location is "a person's judgement, not infrastructure".

**What is missing:** SLOs for the things that will exist (evaluation throughput,
qualification turnaround, artifact durability); health and readiness signals for the
future service; metrics and tracing (there is no counter, histogram or span anywhere,
only log lines); alerting and incident response; backup/restore and retention for
the evidence store; capacity planning for the four-scene concurrency and for model
inference; and a cost budget per qualification run, which the PRD's business case
depends on but no document bounds.

**Consequence:** the qualification result — the artifact the whole product claim
rests on — currently lives on whichever machine ran it, and its loss is not a
detectable event. When the cloud arrives there is no operational vocabulary to grow
into: no metric names, no SLO language, no incident runbook, so operations gets
improvised against a system that was never instrumented for it.

**Where it should live:** `platform/operations.md`; the measurement conventions stay
in `general-architecture/verification.md`.

**Recommendation:** declare the evidence store a durable service now, with a
content-addressed store, an off-machine copy, and a restore test that is part of the
qualification procedure. Define three SLOs and their instrumentation points before
the cloud exists; instrumentation added with the service is instrumentation that
reflects the service's shape, not the product's needs.

---

### PLAT-10 · Extensibility rests on ad-hoc Protocols with no registry, no conformance suite, and closed sets where variants belong

Severity: high

**What the architecture must decide:** what is a stable, published extension point
and what is internal. The candidates are already visible: simulator backends,
prediction providers, renderers, sensor rigs, robot variants, and cleaning tools. For
each, the architecture must say who may implement it, how it is declared, how it is
validated, and how it is versioned.

**What exists today:** structural `Protocol`s declared where they are needed
(`EnvironmentAdapter`, `EnvironmentAdapterBuilder`, `RuntimeEnvironment`,
`SimulationClock`, `S3Client`, `CleaningPathPlanner`); a documented backend contract
in `simulation/architecture.md`; a renderer contract with three steps; provider
identity as a discriminated union of six origins. The import-boundary check refuses
a simulator import "by name, for Genesis and MuJoCo".

**What is missing:** (a) a conformance suite — nothing tests that a backend satisfies
`EnvironmentAdapter` beyond the tests of the one backend that exists, which is the
reason "delete Genesis once MuJoCo passes" has no mechanical proof; (b) a declared
extension surface: which Protocols are published API and which are local;
(c) extensibility of the *robot*: one `p0_robot.urdf`, no robot-variant registry, no
capability declaration, so a second robot is a fork of the model rather than a
parameterisation; (d) extensibility of the *rig*: `RobotMountedSensorRig` requires
exactly the four `CameraRole` members, so a rig with three or six cameras cannot be
represented; (e) extensibility of the *tool*: brush behaviour is a mechanism
parameter set, with no notion of a different cleaning tool; (f) registry mechanics:
the import-boundary check hardcodes backend names, so adding a third backend means
editing a checker.

**Consequence:** every second implementation renegotiates the contract informally, and
the "second backend" the migration needs is validated by copy rather than by
conformance. Robot and rig variants — the most likely commercial extension — are
frozen into a single URDF and a closed enum, which is the classic point where a
product line becomes a fork.

**Where it should live:** `general-architecture/` for the rule (stable vs internal,
conformance required); `simulation/architecture.md` keeps the backend contract and
gains the conformance suite; robot variants belong with
`simulation/hardware-definition/`.

**Recommendation:** publish one small extension contract per seam with a
parametrised conformance test that any implementation must pass; make backend
discovery data (a declared backend id and a lazy factory) rather than a hardcoded
name list; turn `CameraRole` into a role-plus-capability declaration so the rig's
completeness check is "the required roles are present", not "the set equals this
enum"; and add a `RobotVariant` model that the URDF and the mechanism parameters are
resolved through.

---

### PLAT-11 · Identity and multi-tenancy are absent from the data model, and the evidence store cannot be retrofitted

Severity: high

**What the architecture must decide:** the identity hierarchy the business runs on —
tenant (cleaning company) → site → job → attempt → robot → operator — and where each
level is recorded. The PRD's product is a subscription where "proof of the job" is
delivered to a company and a property owner, and fleet oversight is sold as a
feature; both are queries over this hierarchy.

**What exists today:** the evidence records carry `scene_id`, `attempt` identity,
`job_id` (nullable), `experiment_id`, `record_id`; the runtime event carries a
sequence and a simulation time; the command carries an authority *label*. The store
layout is four roots on one filesystem, distinguished by reader, not by tenant.
`job-records/storage.md` defers "production retention periods, encryption, filesystem
principals, and remote storage".

**What is missing:** a tenant dimension, an operator identity, a site identity that
is not a synthetic scene id, and a robot identity that survives across jobs. There is
no statement of how a record is scoped so that one customer cannot read another's,
and no place in the digest chain where a tenant boundary could be enforced.

**Consequence:** the evidence store is immutable and digest-chained by design, so
adding a required field later is a version break across the entire regression corpus
(PLAT-2), and partitioning an existing chain by tenant after the fact is a rewrite of
the thing that must never be rewritten. Multi-tenancy is also the decision that makes
"one robot, one customer" versus "one robot, shared fleet" a product question rather
than a database question.

**Where it should live:** `platform/tenancy.md` for the hierarchy and the isolation
rule; the field-level placement in each producing feature's `data-models.md`.

**Recommendation:** decide the hierarchy now and reserve the fields — `tenant_id`,
`site_id`, `robot_id`, `operator_id` — even if they are optional at P0 and populated
only in tests. Make the store's root layout take a tenant scope so the isolation rule
is structural rather than a filter. Deciding the hierarchy is cheap today; deciding
it after the first paid fleet is not.

---

### PLAT-12 · Product observability is one stream for three audiences, with no data-protection rule

Severity: medium

**What the architecture must decide:** what the engineer needs (step-level
diagnostics, hot-loop timing, solver state), what the safety reviewer needs (the
refusal and the measurement behind it), and what the business needs (job completed,
panes, water, time, intervention rate) — and how those three are kept separate,
sampled differently, retained differently, and redacted differently.

**What exists today:** a strong separation for *evaluation* readers (policy,
training, evaluator: three types, three roots, three serializers, one authorized
join). For operational telemetry there is one `RuntimeEvent` stream and one
application log, both written for every consumer; `safety-review.md` says what a
refusal logs; `EventLog` has no sampling, filtering or redaction.

**What is missing:** the audience split, the retention tiers (step-level traces are
large and short-lived; job outcomes are small and permanent), the redaction rule
(images of private houses, faces, number plates — the product's most sensitive
artifact), the aggregation contract that produces the business number, and the rule
that a business metric cannot be computed from a stream the policy can write to.

**Consequence:** the two costs compound. Operationally, the trace is too coarse for
diagnosis and too detailed to keep, so it is kept anyway. Commercially, the "proof of
the job" delivered to a customer is derived from the same untyped stream the engineer
debugs with, which means a debugging change can change the customer's number — the
same failure mode the record-reader separation exists to prevent, one layer up.

**Where it should live:** `platform/observability.md`, explicitly modelled on
`record-readers.md` (audience, type, store, retention, join key).

**Recommendation:** define three telemetry products with three schemas, three
retentions and one authorized join, mirroring the existing reader discipline. Add a
data-classification field to the artifact identity so imagery carries its handling
rule with it.

---

### PLAT-13 · The code and model supply chain has no licence, provenance or vulnerability gate

Severity: medium

**What the architecture must decide:** what may enter the dependency and model
supply chain, how it is proven, and what is recorded about it. The asset store
already has a licence allow-list and a provenance record per family; the software and
model supply chain has no equivalent, which is an inconsistency in a product whose
evidence is supposed to be auditable.

**What exists today:** `uv` with a committed lock; a dependency-extras check; GitHub
Actions pinned by commit SHA; `ml` extra with `torch` and `huggingface-hub`; model
provenance fields `model_revision`, `weights_digest`, `prompt_revision`,
`inference_configuration_digest`; the asset store's "only a reviewed family enters"
rule with licence, source URI, revision and source hash.

**What is missing:** a licence policy for code dependencies and for weights (a
permissively licensed framework does not make a checkpoint redistributable, and a
commercial VLA's terms govern what the evidence may claim and what may be shipped);
a vulnerability scan of the locked set; a model registry with a review gate
analogous to the asset store's; a rule for what happens when a model endpoint's terms
change; and a statement of which artifacts are redistributed (scenes, weights,
fixtures) and under what terms.

**Consequence:** the licence question surfaces at the worst time — the first
commercial pilot or the first paper submission — and either forces a swap of the
model behind a capability that has already been measured, or forbids distributing the
evidence. A vulnerability in the locked set is found by an incident rather than by a
gate.

**Where it should live:** `platform/supply-chain.md`, with the asset-store rule
generalised rather than duplicated.

**Recommendation:** reuse the asset store's manifest shape for models (licence,
source, revision, digest, review) so there is one provenance concept in the product;
add a licence and vulnerability check to the quality job; and record in each
experiment whether the weights' terms permit publication and shipment.

---

### PLAT-14 · The merge authority cannot run the thing the product is built on

Severity: high

**What the architecture must decide:** how a change is validated when the gate that
decides a merge is simulator-neutral, and how the monorepo scales past the point
where a full tier fits in 30 minutes. This is the developer-experience
architecture: what is gated, what is measured, what is accepted by a person, and
which of those three may block a merge.

**What exists today:** `ci-cd.md` states plainly that no CI job starts a simulator,
with the reason (the Genesis tier was removed with its tests and the MuJoCo tier
arrives with the backend). Validation is split: cheap checks and two simulator-neutral
tiers in CI; "visual acceptance" by the owner for behaviour; a measured number for
performance, reported with the change. `tests/qualification/` exists as a declared
tier with no CI job. The environment-generation tier never uses affected-test
selection by design.

**What is missing:** a gate for the backend itself. Every step in the build order that
matters (robot motion, cleaning, navigation, the MuJoCo migration, the Genesis
deletion) depends on code that CI never executes, so a merged change can break scene
load, a step-time budget, or the observation binding with a green pipeline. Also
missing: a measured build/test-time budget for a 266-module, 74k-line tree (CI reports
phases over 60 s, but no target or regression rule exists); a policy for how a
qualification run is scheduled and paid for; and a rule for which generated artifacts
are committed versus derived, given that a corpus result is now checked in under
`config/`.

**Consequence:** the most expensive class of defect — "the simulator no longer
starts" — has the weakest gate, and it is discovered by the owner's manual drive
session, which is the scarcest resource on the critical path. The gap widens exactly
as the backend work intensifies.

**Where it should live:** `general-architecture/ci-cd.md` (the gate) and
`general-architecture/testing.md` (the tier budget).

**Recommendation:** add a minimal backend smoke tier that boots one frozen scene,
resets, steps a fixed number of ticks and checks a digest — small enough for a hosted
runner, large enough to fail on a broken backend, a broken binding, or a step-time
regression. Keep the full qualification run out of CI, but record the qualification
tier's executor and budget so it is a declared tier rather than an orphan directory.
Publish a build-time and tier-time trend so a slow drift is visible before it blocks
a day.

---

## What I would decide first

Four of these are decisions whose cost grows with delay, because they touch records
and contracts that are frozen by design: **PLAT-2** (evolution), **PLAT-3**
(resolvable provenance), **PLAT-5** (the seam envelope) and **PLAT-11** (identity in
the evidence chain). They are cheap while the evidence corpus is small and the event
schema is unversioned, and expensive once the first qualification result is published
and kept forever.

**PLAT-1** and **PLAT-14** are next, because they block the MuJoCo work that is
already in flight rather than a future platform. **PLAT-7** should be written now and
implemented at P2: a threat model is the only artifact that can tell you whether
today's contracts are sufficient, and it costs a document rather than a sprint.

The rest (PLAT-4, 6, 8, 9, 10, 12, 13) are real and will be paid for repeatedly, but
each can start as a single owned document with an ADR entry rather than as code.

## Excluded on purpose

Not reported here, because they are doc-bug or prose findings rather than
architectural ones: contradictory statements between `ci-cd.md` and
`infrastructure/ADR.md` about the compute substrate, the absent `pyrefly` step in the
workflow that `verification.md` describes, the stale root `main.py` import, and
milestone-coded document and config names. The compute contradiction is worth one
owner decision, but it is a decision about a supplier, not about the platform's
shape.
