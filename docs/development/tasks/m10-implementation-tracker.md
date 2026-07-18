# M10 Policy Contracts And Evidence Foundation Delivery Tracker

Status: Not started; blocked on accepted `DQA-9`; 0 of 5 batches accepted
Owner: Maksym Riabov
Scope owner: [Milestone 10 in the software implementation plan](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation)
Audited revisions: `origin/main` at `eb4eb0a`; reusable unmerged branch
`feature/p0-model-integration` at `963f619`

## Outcome

M10 establishes the simulator-neutral contracts that let oracle,
deterministic, replay, stub, model-backed, and hybrid policy providers consume
revisioned state and produce bounded, attributable proposals and evidence.
It also runs deliberately small real-model probes before those contracts are
frozen, so later 2D, 3D/reconstruction, slow-reasoning, and fast-action work is
not forced through interfaces designed only around fixtures or one pane demo.

M10 is complete when one evidence vocabulary distinguishes provider kind,
provenance, artifact identity, result status, capability quality, downstream
policy effect, authorization, and job outcome; one revisioned policy kernel
defines the state seen by providers; and one proposal protocol supports the
four architecture-owned proposal families without granting motion authority.

M10 does not deliver a qualified perception model, reconstruction system,
reasoning policy, VLA, autonomous job, or paper result. Real-model probe success
is risk-reduction evidence only. Schema-valid output, deterministic replay,
oracle agreement, transport success, or a passing stub cannot satisfy a later
model-backed capability gate.

This document owns M10 delivery order, detailed state, blocker routing, probe
evidence, and acceptance evidence. The broader [robotic policy execution
tracker](./robotic-policy-execution-tracker.md) remains authoritative for the
M9--M22 dependency route, remediation policy, milestone state, and the sole
paper-capability closure matrix.

## Source Requirements

- Product requirements: [AI, perception, and autonomy](../../product/prd.md#116-ai-perception-and-autonomy), especially `AUT-003`, `AUT-006`, `AUT-009`, and `AUT-010`, plus [P0 software-only policy acceptance](../../product/prd.md#p0-software-only-policy-acceptance).
- Implementation milestone: [Milestone 10](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation).
- Policy architecture: [learned responsibility](../../software/robot-policy/architecture.md#21-learned-responsibility-must-be-material), [policy information model](../../software/robot-policy/architecture.md#5-policy-information-model), [proposal representation](../../software/robot-policy/architecture.md#8-proposal-representation), and [oracle-to-model substitution](../../software/robot-policy/architecture.md#13-oracle-to-model-substitution).
- AI/ML architecture: [required model work-package record](../../software/ai-ml/architecture.md#13-required-model-work-package-record), [real-model probes](../../software/ai-ml/architecture.md#14-real-model-probes-start-with-contract-work), and [model and data strategy](../../software/ai-ml/architecture.md#8-model-and-data-strategy).
- Runtime authority: [semantic site boundary](../../software/robot-runtime/architecture.md#73-semantic-site-boundary) and [Python AI/ML integration](../../software/robot-runtime/architecture.md#python-aiml-integration).

## Status Convention

Status is tri-state:

- `[x]` means the complete batch and its evidence are merged and independently
  accepted against the exact prerequisite revisions.
- `[-]` means significant implementation exists, but required integration,
  evidence, verification, or independent acceptance is still open.
- `[ ]` means less than half implemented or not started.

A `[-]` marker is progress visibility only. It does not satisfy a dependency
or acceptance gate. Implementing agents do not promote their own batches to
`[x]`; acceptance follows merged implementation and an independent review of
the evidence.

Use `BLOCKED(<owner or decision>)` when a batch cannot proceed because a named
dependency or consequential decision is unresolved. Use
`REOPENED(data:<DQA-ID>)` when later error analysis invalidates a previously
accepted source or contract. Preserve the prior evidence and add a named
remediation batch rather than rewriting history.

## Non-Negotiable Boundaries

1. `DQA-9` must pass on accepted M8/M9 sources before `EVID-1` or `DQA-10` can
   be accepted. Fixtures may inform contract development, but cannot stand in
   for the accepted source boundary.
2. Oracle, deterministic, replay, stub, model-backed, and hybrid providers are
   distinct evidence kinds. No conversion, default, or missing field may let
   one kind satisfy another kind's requirement.
3. M10 uses the paper-capability closure matrix in the robotic policy execution
   tracker. It does not create a second human-maintained capability checklist,
   a placeholder qualification runner, or a second source of milestone truth.
4. Every real-model probe runs actual weights or a hosted model response. A
   replay, recorded response, deterministic fake, subprocess stub, or
   schema-valid fixture can test plumbing only.
5. A failed, unavailable, unsupported, timed-out, malformed, or deferred result
   remains explicit. Probe failure is valid investigation evidence but is not a
   capability pass.
6. Provider output never supplies authoritative simulation time, job truth,
   safety state, authorization, or evaluator outcome and never authorizes its
   own execution.
7. Policy and model code remain simulator-neutral. Genesis owns reset,
   stepping, and simulation time; wall-clock inference latency is recorded as
   performance evidence only.
8. Missing, stale, future, frame-incompatible, low-confidence, or
   safety-relevant uncertain evidence fails closed with stable reason codes.
9. Raw images, credentials, and unstructured model reasoning are absent from
   persistent proposal, evidence, evaluation, event, and log records. Records
   retain references and digests needed for authorized retrieval and replay.
10. The four proposal families remain semantically distinct. A semantic goal
    is not executable, a spatial goal does not authorize an unknown path, and a
    trajectory or action chunk cannot grant open-ended actuation.
11. The minimum model-backed operating slice and responsibility map are frozen
    before downstream capability qualification. Observed failures cannot
    silently narrow them.
12. Data defects route to the earliest owning M1--M9 or unmerged-M10 source.
    M10 does not filter failures, inject oracle truth, hard-code examples, or
    weaken contracts to keep a consumer moving.

## Delivery Map

| Order | Batch | Delivered boundary | Required closure | Status |
| --- | --- | --- | --- | --- |
| 1 | `EVID-1` | Versioned provider-kind, provenance, artifact-identity, evidence-reference, capability-result, and evaluation-result contracts | Distinguish source kind and every explicit result state; separate transport, capability, downstream decision, authorization, and job effects; prove deterministic serialization and oracle/model non-substitutability | `[ ]` |
| 2 | `DQA-10` | Consumer-specific audit result and invalidation contract for M10 inputs | Audit accepted M9 sources plus current fixtures, event/proposal plumbing, revisions, provenance, and reusable branch examples; route every failure to the earliest owner and pass after remediation | `[ ]` |
| 3 | `MLP-10` | Four real-model probe work packages and frozen minimum model-ownership/operating-slice map | Execute 2D perception, model-backed 3D/reconstruction, slow VLM/omnimodal reasoning, and fast embodied-action probes; record provenance, license, I/O, data, latency, failures, baselines, ablations, contract conclusions, and downstream responsibility | `[ ]` |
| 4 | `KRN-1` | Revisioned observation, belief, job, mission, policy, and proposal information model informed by probe results | Define simulation-time validity, frames, provenance, uncertainty, evidence references, derivation, expiry, and invalidation; reject stale/future/frame-incompatible state and prove deterministic replay | `[ ]` |
| 5 | `PROP-1` | One provider protocol and discriminated semantic-goal, spatial-goal, trajectory, and bounded-action-chunk envelope | Audit/migrate or reject reusable unmerged work; round-trip every family; reject cross-family/unsafe shapes; preserve bounded horizons and deterministic authority; remove competing protocols | `[ ]` |

The order is dependency order. Schema sketches and branch audits may be used to
discover risks early, but a later batch cannot be accepted before every prior
batch is accepted. `KRN-1` deliberately follows `MLP-10`: actual model I/O,
latency, uncertainty, and history constraints must shape the kernel rather than
being retrofitted after fixture-only contracts have hardened.

## Batch Execution Contracts

### EVID-1 — Provider And Evidence Vocabulary

Deliver one versioned vocabulary for:

- provider kind and provider/model/prompt/policy revisions;
- artifact identity, digest, source revision, authorized reference, and
  derivation relationships;
- evidence availability and execution state, including missing, unsupported,
  not run, failed, deferred, and successful outcomes;
- capability metrics and declared operating slice;
- downstream target, route, policy-decision, authorization, job, and safety
  effects; and
- model work-package records required by the AI/ML architecture and task
  template.

Acceptance requires byte-stable fixed fixtures, strict unknown-field and
unknown-enum handling, mutation tests proving oracle evidence cannot satisfy a
model requirement, and explicit failure records that remain queryable without
raw images, secrets, or free-form reasoning. A generic `success: true`, a
provider-specific result model, or a duplicate paper checklist cannot accept
this batch.

### DQA-10 — M10 Consumer Data Audit

Audit the exact revisions that will shape M10 contracts:

- accepted M9 observation, training/evaluator separation, trace, population,
  and `DQA-9` outputs;
- existing runtime event, command/result, job, safety, and proposal fixtures;
- identities, units, frames, timestamps, calibration, revisions, missingness,
  provenance, visibility, action/observation alignment, and leakage barriers;
- real-input availability for all four `MLP-10` probes; and
- reusable examples from `feature/p0-model-integration` without granting that
  branch implicit acceptance.

Every finding is `PASS` or a structured failure with the earliest owner,
affected artifact digests, invalidated dependents, and required rerun. The
audit is not accepted until the owning source is repaired and the exact audit
passes. A waiver, consumer-side normalization, oracle fill-in, or a fixture-only
audit cannot close the batch.

### MLP-10 — Real-Model Probes And Responsibility Freeze

Run one bounded probe for each required path:

1. image-space 2D perception;
2. model-backed 3D grounding or reconstruction;
3. slow VLM/omnimodal reasoning; and
4. fast embodied action generation.

Each probe records the business hypothesis, material model responsibility,
model/provider and exact weight revision, provenance and license, data and
splits, prompting/adaptation/checkpoint status, input/history and output/action
representation, inference hardware, memory, cadence/horizon, latency and cost,
deterministic baseline, oracle upper bound, ablations, capability metrics,
downstream policy effects, failures, and concrete contract/data-plan
conclusions. Hosted and local candidates are both allowed, but choosing a
long-term provider, major framework, or representation remains a documented
decision gate rather than an incidental probe choice.

The frozen map must retain actual image-space perception, a model-backed
3D/reconstruction path, persistent update, slow reasoning, and fast embodied
action for at least one navigation and one alignment/cleaning responsibility.
A probe may fail honestly; M10 then records the constraint and remediation or
escalation. It may not relabel the failed path as unnecessary or replace it
with a deterministic implementation.

### KRN-1 — Revisioned Policy Information Kernel

Define immutable, composable revisions for observation, belief, deterministic
job state, mission constraints, policy history/context, and proposals. Every
derived field identifies its source revisions and evidence references. Time is
simulation time; frame, calibration, provider/model, uncertainty, confidence,
visibility, validity horizon, expiry, and invalidation semantics are explicit.

Acceptance includes deterministic serialization/replay and adversarial cases
for stale, future, missing, expired, frame-incompatible, superseded, and
partially invalidated evidence. A new belief revision invalidates only the
dependent evidence and proposals it actually affects. Model context remains a
derived view; conversational or hidden state is never authoritative job,
mission, safety, or recovery memory.

### PROP-1 — Bounded Proposal And Provider Protocol

Implement one discriminated envelope for:

- semantic subgoals that require later grounding;
- spatial goals whose path remains separately planned and authorized;
- time-parameterized trajectories with frame, start state/time, horizon,
  tolerances, contacts, and termination;
- bounded action chunks with explicit action semantics, rate, source
  observation, horizon, limits, and expected outcome; and
- provider success/failure through one simulator-neutral protocol.

Every family carries provider and proposal identities, model/prompt/policy or
planner revision, source observation/belief/job/mission revisions, source and
expiry times, semantic IDs and frames, uncertainty, assumptions, evidence,
predicted progress/outcome, required runtime mode, preconditions, termination,
and fallback. Cross-family fields and unbounded motion reject at validation.
Authorization records both proposed and executed bounds; it may shorten a
defined limit but cannot silently change the task or predicted outcome.

The unmerged pane-selection implementation is audited field by field. Reusable
provider, worker, failure, and gating ideas are migrated only where they match
the accepted M10 contracts. Its pane-specific schema and protocol do not remain
as a competing policy boundary.

## Current Baseline And Reusable Inventory

At audited `origin/main` revision `eb4eb0a`:

- M9 includes simulator-neutral source-supply and common `DQA-10` through
  `DQA-22` preflight contracts, but `DQA-9` is not accepted against final M8/M9
  sources;
- the robotic policy architecture defines the information model, proposal
  families, authority boundaries, provider substitution sequence, and minimum
  model-backed operating slice;
- existing deterministic runtime, job, safety, boundary, and event contracts
  are inputs to `DQA-10`, not evidence that M10 is implemented; and
- no merged general M10 evidence vocabulary, real four-path probe portfolio,
  revisioned policy kernel, or four-family proposal protocol exists.

The unmerged `feature/p0-model-integration` revision `963f619` contains:

- a pane-selection request/envelope and provider protocol;
- oracle, replay, stub-worker, and hosted OpenRouter-oriented provider paths;
- typed provider failures and deterministic pane-proposal authorization;
- a narrow proposal evaluation record; and
- credential-free fixtures and a demo path.

That branch is prototype inventory only. Its task and proposed decision predate
the current M9--M22 decomposition, describe the work as an older M9 boundary,
and cover one pane-selection shape rather than the accepted M10 evidence,
kernel, responsibility, and four-family proposal contracts. Nothing from it is
accepted by reference or merged wholesale.

## Active Blocker Ledger

| Priority | Owner | Blocking evidence | Required remediation | Invalidates or prevents |
| --- | --- | --- | --- | --- |
| 1 | M8/M9 and `DQA-9` | M9's tracker and global execution ledger do not accept the final source supply, populations, traces, or common-source audit | Complete accepted M8/M9 sources and pass `DQA-9` on their exact revisions | Acceptance of `EVID-1`, `DQA-10`, and every later M10 batch |
| 2 | `EVID-1` | No merged general provider/evidence/result vocabulary exists | Implement and independently accept the versioned contracts and mutation evidence | `DQA-10` |
| 3 | `DQA-10` | Current fixtures and unmerged examples have not been audited against accepted real M9 inputs | Run the consumer audit, repair earliest sources, regenerate, and pass the rerun | `MLP-10` and every probe-derived conclusion |
| 4 | `MLP-10` | No recorded real-model portfolio covers all four required paths and no minimum responsibility map is frozen | Run actual models/providers, publish complete work packages and contract conclusions, then freeze the map | `KRN-1`, `PROP-1`, and later capability scope |
| 5 | `KRN-1` / `PROP-1` | Current policy contracts do not form the required revision graph or four-family protocol | Implement from accepted probe findings and audit/migrate reusable branch work | M11 and every downstream provider integration |

## Evidence Ledger

| Batch | Current evidence | Claim boundary | Required acceptance artifact |
| --- | --- | --- | --- |
| `EVID-1` | Architecture and execution-ledger requirements only | Requirements are not an implemented schema | Versioned schema fixtures, deterministic serialization, kind-isolation and explicit-result-state mutation tests |
| `DQA-10` | M9 common-source requirement machinery and unaccepted fixtures | Common preflight is not the M10 consumer audit | Exact source inventory, structured findings, owner routing, invalidation set, remediation evidence, and passing rerun |
| `MLP-10` | No accepted probe portfolio | Stub/replay/provider plumbing is not real-model evidence | Four model work packages, raw-reference manifests, measured results/failures, conclusions, and frozen ownership/slice map |
| `KRN-1` | Conceptual policy information model in architecture | Conceptual types and existing isolated domain contracts are not the kernel | Versioned schemas, derivation/invalidation graph, adversarial validity tests, and deterministic replay artifact |
| `PROP-1` | Unmerged pane-selection prototype at `963f619` | One pane proposal cannot establish the general protocol | Migration audit, four-family fixtures, rejection corpus, provider failure fixtures, bounded authorization evidence, and competing-protocol removal |

Evidence records use repository-relative references and immutable digests where
practical. Large/raw model inputs remain in the authorized artifact boundary,
not Git. Every stochastic or provider result records software, data, scenario,
parameter, provider, model, prompt, and policy revisions plus fixed seeds where
the source is seedable.

## Next Execution Order

1. Complete the accepted M8/M9 source boundary and pass `DQA-9`; do not accept
   fixture-only M10 work while that dependency is open.
2. Implement `EVID-1` without adding another paper-capability ledger or
   qualification runner.
3. Run `DQA-10` over accepted M9 sources, current runtime/job/proposal fixtures,
   and the unmerged branch inventory. Repair every failure at its earliest
   owner and rerun the audit.
4. Preregister and execute the four `MLP-10` real-model probes. Record failed
   probes as failures, not omissions, and freeze the minimum model-backed
   operating slice and responsibility map.
5. Implement `KRN-1` from accepted probe findings, including simulation-time,
   revision, frame, evidence, uncertainty, and invalidation semantics.
6. Implement `PROP-1`; audit and selectively migrate reusable pane/provider
   work, add all four proposal families, and remove competing protocols.
7. Run `just check`, focused success/failure tests, deterministic fixture
   regeneration, secret/raw-image scans, and the required probe/evidence
   commands on one coherent revision set.
8. Request independent M10 acceptance only after every acceptance check below
   passes and all five batches are merged.

Bounded schema exploration and probe harness design may proceed before final
M9 acceptance, but cannot claim accepted input adequacy, provider capability,
or stable M10 contracts. If a consequential provider, framework, action
representation, world representation, or scope choice is required, collect the
named probe evidence and request the owning decision instead of assuming it.

## Acceptance Gate

M10 is accepted only when all of the following hold:

- [ ] `DQA-9` passes against the exact accepted M8/M9 source revisions consumed
  by M10.
- [ ] `EVID-1` distinguishes every provider kind and explicit result state;
  oracle, replay, deterministic, stub, and hybrid evidence cannot satisfy a
  model-backed requirement.
- [ ] Capability, downstream policy decision, deterministic authorization,
  integrated job outcome, and transport/provider health are separate fields
  and can disagree without information loss.
- [ ] `DQA-10` audits exact source revisions, returns structured earliest-owner
  failures, invalidates dependents, and passes after every required remediation.
- [ ] All four `MLP-10` probes execute real weights or hosted model responses
  and publish complete model work-package records plus concrete contract and
  data-plan conclusions.
- [ ] The minimum model-backed operating slice and material responsibility map
  are frozen with image-space perception, model-backed 3D/reconstruction,
  persistent update, slow reasoning, and fast embodied action covering at least
  one navigation and one alignment/cleaning responsibility.
- [ ] Observation, belief, job, mission, policy, and proposal revisions have
  deterministic serialization, source derivation, simulation-time validity,
  frames, uncertainty, expiry, and targeted invalidation semantics.
- [ ] Stale, future, missing, unsupported, low-confidence, uncertain,
  frame-incompatible, and superseded evidence fails closed with stable reasons.
- [ ] Semantic goals, spatial goals, trajectories, and bounded action chunks
  round-trip through one discriminated protocol and reject invalid or
  cross-family fields.
- [ ] No proposal grants open-ended motion or bypasses deterministic workflow,
  physical-mode, boundary, collision, stability, contact, freshness, or control-
  authority gates.
- [ ] The reusable unmerged branch has a recorded migration disposition and no
  competing pane/provider proposal protocol remains.
- [ ] Raw images, credentials, secrets, and unstructured model reasoning are
  absent from persistent proposals, evidence, evaluation records, events, logs,
  committed fixtures, and generated review artifacts.
- [ ] Fixed fixtures regenerate byte-for-byte; stochastic/provider evidence
  records every required revision and fixed seed where applicable.
- [ ] `just check` and focused success, explicit-failure, mutation, replay, and
  provider-boundary tests pass on the final revision.
- [ ] An independent reviewer accepts the complete evidence set and changes all
  five delivery-map statuses to `[x]`.

Passing M10 establishes contracts and an evidence-backed implementation scope.
It does not accept M11, any later model capability, integrated autonomy, the
90% qualification gate, or the paper claim.

## Final Decision

M10 is currently `BLOCKED(DQA-9)`. The next acceptance-eligible batch is
`EVID-1` after `DQA-9` passes. The pane-selection/provider work at `963f619` is
retained as audit input for `DQA-10` and `PROP-1`; it is not a base branch,
accepted batch, or reason to bypass the dependency order.
