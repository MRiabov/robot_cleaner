# 0010: Use A Common Model Request With Typed Task Payloads

Status: Proposed Date: 2026-07-18 Owner: Maksym Riabov Related requirements:
AUT-003, AUT-004, AUT-006, AUT-007, AUT-008, AUT-009 Related architecture:
[Robotic policy architecture](../software/robot-policy/architecture.md#5-policy-information-model),
[AI/ML architecture](../software/ai-ml/architecture.md#4-aiml-architecture)
Related pull requests: #165

## Context

M13--M20 will call different kinds of models: image-space perception, learned
3D/reconstruction, slower VLM reasoning, navigation policy, and
alignment/cleaning policy. They do not need identical tensors or context
windows, but their requests must identify the same authoritative robot, world,
job, and mission state. The repository also needs to compare an oracle,
deterministic baseline, replay, and one or more models on the same logical
request.

The policy architecture currently lists the information available to a model
but intentionally leaves the exact request schema to M10. M9 supplies
policy-safe observation identities, calibrated channel references, simulation
timestamps, and separate training/evaluator truth. The request boundary must
use those records without copying evaluator-only truth into model input.

Large sensor inputs create a second concern. Embedding camera images, depth
arrays, point clouds, clips, or audio in JSON makes routine event logs large and
risks persisting customer/site imagery unintentionally. Omitting their identity,
however, would make model results impossible to reproduce or compare.

## Decision Drivers

- Compare several providers against exactly the same logical request.
- Make stale state, wrong coordinate frames, and changed assumptions detectable.
- Give each model only the inputs required for its declared responsibility.
- Keep evaluator truth and exact simulator-only state out of online model input.
- Retain enough metadata for replay and experiment analysis without embedding
  large binary inputs in events or evaluation records.
- Support models with different input histories and output representations.
- Preserve deterministic runtime authority over every proposed action.

## Considered Options

### Option 1: One Flattened Payload Containing All Policy State

Every model receives all observations, belief fields, job state, mission state,
history, and safety state. This produces one nominal schema, but couples every
provider to unrelated fields, sends privileged or unnecessary context too
easily, increases transfer and prompt size, and makes schema evolution costly.

### Option 2: A Separate Ad Hoc Request Per Provider

Each provider adapter defines its own request. This is initially convenient,
but provider comparisons no longer share one request identity, source-state
tracking diverges, and safety-critical freshness or frame fields can be omitted
by one adapter.

### Option 3: A Common Request Header, Typed Task Payloads, And Detached Inputs

One provider-neutral request identifies source state, simulation-time validity,
selected input slots, task type, and allowed output. A discriminated task
payload carries only the fields required by that model responsibility. One or
more provider invocations add model-specific execution configuration without
changing the logical request. Large inputs travel as detached attachments keyed
by the request's input slots.

## Decision

Select Option 3 for the M10 model-worker boundary.

The external Pydantic boundary will contain two nested records:

1. `ModelRequest` is provider-neutral. It has a stable `request_id` and
   canonical digest covering task, source-state revisions, validity, selected
   input-slot metadata, task payload, and allowed output. The same
   `ModelRequest` may be evaluated by an oracle, deterministic baseline, replay,
   or several models.
2. `ModelInvocation` identifies one execution of that request. It adds a unique
   `invocation_id`, true provider kind, provider-specific implementation and
   configuration revisions, and wall-clock provider timeout. For a real model,
   those fields include model/weights, prompt where applicable, and inference
   configuration. It has a separate digest so provider/configuration changes do
   not change the provider-neutral request identity.

Both digests use SHA-256 over UTF-8 canonical JSON with sorted keys, compact
separators, ASCII escaping, and non-finite numbers rejected. `request_id` is
excluded from `request_digest`; `invocation_id` is excluded from
`invocation_digest`, which covers the invocation schema version,
`request_digest`, and `execution`. Schema versions remain covered. Correlation
IDs therefore identify events, while the digests identify exact request and
execution content.

`ModelRequest.task` is a strict discriminated union with these initial variants:

- `perception_2d`;
- `spatial_3d`;
- `slow_reasoning`;
- `fast_navigation`; and
- `fast_alignment_cleaning`.

Every sensor or structured-context input is represented by an `InputSlot`.
Unavailable slots explicitly state `MISSING`, `OCCLUDED`, `UNSUPPORTED`, or
`STALE`. An `AVAILABLE` slot identifies media/data type, SHA-256 digest, source
observation revision, capture simulation time, and applicable frame and
calibration revisions. Its bytes, tensor, or structured document are delivered
through a transient attachment map or an authorized artifact resolver keyed by
`input_id`.

The persisted request/invocation record contains the complete safe metadata,
task payload, digests, and artifact references. It does not contain attachment
bytes, credentials, evaluator truth, exact simulator-only pose, qualification
answers, or model chain-of-thought-like text.

The execution record is itself a discriminated union for `MODEL`, `ORACLE`,
`DETERMINISTIC`, `REPLAY`, `STUB`, and `HYBRID`. Each kind must supply the
revision fields that identify how its output was produced. This prevents, for
example, an oracle execution from populating `model_revision` and being counted
as a model result.

Simulation time determines request validity. `wall_clock_timeout_ms` controls
provider execution and is recorded as a performance result; it cannot advance
or alter simulated state. Spatial outputs declare a frame. The request limits
which proposal families, action semantics, and maximum horizon the provider may
return. A response echoes request and invocation identity plus the source-state
revisions. No response authorizes its own execution.

The planned v1 field-level schema and task-variant requirements are maintained
in the
[M10 implementation guide](../development/tasks/m10-implementation-tracker.md#model-request-and-invocation-schema).

## Consequences

### Positive

- Paired model/baseline comparisons share one logical input digest.
- Provider configuration remains attributable without contaminating request
  identity.
- Each model receives a deliberately selected, reviewable view of policy state.
- Missing inputs and stale evidence cannot be silently replaced.
- Routine logs remain small while retaining reproducible input identity.
- New task payloads can be added without adding unrelated optional fields to
  every existing provider.

### Negative Or Cost

- The runtime must construct and validate task-specific model views.
- Attachment storage/resolution and retention need explicit configuration.
- Request and invocation digests add another compatibility boundary that must be
  versioned and migration-tested.
- Provider adapters must translate from the common task payload rather than
  defining their own authoritative request.

### Follow-Up Work

- `DQA-10` audits whether M9 can populate every required common and
  task-specific field without evaluator leakage.
- `MLP-10` probes validate history length, input media, task variants, latency,
  and output constraints against real models.
- `KRN-1` implements source-state revisions, validity, and targeted
  invalidation.
- `PROP-1` implements the request/invocation boundary, detached attachments,
  response identity, and bounded proposal union.
- The older `feature/p0-model-integration` pane request is migrated through this
  boundary or removed.

## Validation And Revisit Trigger

Validate the decision with strict Pydantic round-trip and rejection fixtures,
paired provider invocations sharing one request digest, attachment-digest
verification, stale/wrong-frame failures, evaluator-leakage mutation tests, and
the four `MLP-10` real-model probes.

Revisit before accepting the decision if a probe demonstrates that a required
provider cannot consume detached inputs, that one task discriminator cannot
express a required model responsibility without unrelated optional fields, or
that the request metadata is insufficient to reproduce model inputs and their
effect on policy decisions.
