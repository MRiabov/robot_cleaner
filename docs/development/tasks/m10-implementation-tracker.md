# M10 Policy Contracts And Evidence Foundation — Implementation Guide

Status: implementation groundwork may begin; none of the five M10 batches is
accepted because `DQA-9` has not passed Owner: Maksym Riabov Milestone
definition:
[Milestone 10 in the software implementation plan](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation)
Authoritative batch status:
[robotic policy execution tracker](./robotic-policy-execution-tracker.md#m10-batches-policy-contracts-and-evidence-foundation)
Audited revisions: `origin/main` at `77e6003`; reusable unmerged branch
`feature/p0-model-integration` at `963f619`

## What M10 Is For

M10 defines the interfaces used by later model experiments. Before M13--M20
train or integrate substantial models, the repository needs clear answers to
five practical questions:

1. What exactly do we record when a model or baseline runs?
2. Are the images, state, labels, timestamps, and episode traces suitable for
   the experiment we want to run?
3. What input, output, history, latency, and compute constraints do real models
   impose?
4. How do we identify the exact robot and world state seen by a model?
5. What exact request do we send, and what output forms may a model return
   without directly commanding the robot?

Those questions correspond to `EVID-1`, `DQA-10`, `MLP-10`, `KRN-1`, and
`PROP-1` respectively.

M10 is infrastructure for experiments. It does not prove that a detector,
reconstruction model, VLM, or VLA works well. It does not prove autonomous job
completion. A real-model probe in M10 is deliberately small: its purpose is to
find interface and data constraints before we commit to interfaces that only
work for test fixtures.

## How To Read The Results

A single model call can succeed at one level and fail at another. M10 keeps the
following observations separate because they answer different engineering
questions:

| Question | Example |
| --- | --- |
| Did the inference call run? | The model provider returned valid JSON in 420 ms. |
| Was the model output correct? | It selected the wrong pane despite returning valid JSON. |
| Did the output change policy behaviour? | The selected pane differed from the deterministic baseline, so the planner considered a different base pose. |
| Did deterministic safety permit the proposed motion? | The boundary checker rejected the resulting path. |
| Did the autonomous job finish? | The robot stopped safely, leaving one required pane incomplete. |

These are not different names for success. In the example above, transport
succeeded, model quality failed, safety worked correctly, and the job failed.
Collapsing that into `success: false` would hide whether we need to repair the
model provider, the model, the planner, safety integration, or the data.

A representative stored result might say:

```yaml
prediction_origin: model
inference_status: completed
output_quality: wrong_target
changed_policy_decision: true
authorization_result: rejected
authorization_reason: site_boundary
job_outcome: autonomous_incomplete
```

The exact field names belong to `EVID-1`; this example explains the information
that must survive.

## Small Glossary

- **Prediction origin:** what produced an output. Examples are a model-backed
  policy, an oracle reading simulator truth, a deterministic algorithm, a saved
  replay, or a stub used to test failure handling.
- **Model provider:** the external adapter that answers a model-backed
  prediction, such as Amazon Bedrock, OpenRouter, OpenAI, Anthropic, Qwen, or a
  local weights server. It is not the weights and not the prediction origin.
- **Evidence:** a machine-readable result used to support a specific claim.
  For example, a latency measurement supports a runtime-cost claim; it does not
  support an accuracy claim.
- **Revision:** a stable identifier for an exact input or configuration
  snapshot, such as observation 184, belief 52, model weights v3, or prompt v7.
- **Proposal:** a bounded suggestion from policy code or a model. It is not an
  actuator command and cannot approve itself for execution.
- **Operating slice:** the tasks and conditions for which we commit to giving
  the model real responsibility. M10 freezes this before later results are
  inspected so failures cannot be removed from scope after the fact.

## Prediction Request And Invocation Schema

This is the planned M10 v1 boundary for data sent to an inference worker. The
rationale and alternatives are recorded in
[policy ADR 01](../../policy/ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task).
The field names below are normative for the M10 implementation. `MLP-10` may
propose a revision before the decision and contracts are accepted, but
prediction origins must not invent competing authoritative request formats.

A request is the question: the state it was built from, the inputs the origin
may use, the task it is asked to answer, and the output forms it may return. An
invocation is the attempt: which prediction origin answered, with which model,
prompt, and inference configuration, and whether it completed. The same request
can be sent to several origins without changing its digest, which is what makes
their answers comparable.

### Why Request And Invocation Are Separate

`PredictionRequest` describes the robotics question independently of the origin
used to answer it. `PredictionInvocation` describes one attempt to answer that
question with a particular prediction origin, model, prompt, and inference
configuration.

For example, one pane-alignment request can be sent to a deterministic baseline
and two VLA checkpoints. All three invocations share `request_id` and
`request_digest`; each has a different `invocation_id` and
`invocation_digest`. This makes paired evaluation possible without pretending
the model configurations were identical.

### Complete Envelope

```yaml
schema_version: m10.prediction-invocation.v1
invocation_id: invocation-000042

request:
  schema_version: m10.prediction-request.v1
  request_id: request-000017
  access_scope: POLICY_VISIBLE
  created_at_simulation_time_s: 31.0
  valid_until_simulation_time_s: 31.5

  source_state:
    policy_observation_revisions:
      - observation-0181
      - observation-0182
      - observation-0183
      - observation-0184
    belief_revision: belief-0052
    job_revision: job-0019
    mission_revision: mission-0007
    policy_history_revision: history-0028
    runtime_state_revision: runtime-0310

  inputs:
    - input_id: cleaning-head-rgb-0181
      role: cleaning_head_rgb
      state: AVAILABLE
      source_revision: observation-0181
      artifact:
        media_type: image/png
        sha256: "<sha256 of observation 181>"
        storage_reference: observations/0181/cleaning-head-rgb
        captured_at_simulation_time_s: 30.7
        frame_id: cleaning_head_camera_optical
        calibration_revision: m9-sensor-rig-development-v1
    - input_id: cleaning-head-rgb-0182
      role: cleaning_head_rgb
      state: AVAILABLE
      source_revision: observation-0182
      artifact:
        media_type: image/png
        sha256: "<sha256 of observation 182>"
        storage_reference: observations/0182/cleaning-head-rgb
        captured_at_simulation_time_s: 30.8
        frame_id: cleaning_head_camera_optical
        calibration_revision: m9-sensor-rig-development-v1
    - input_id: cleaning-head-rgb-0183
      role: cleaning_head_rgb
      state: AVAILABLE
      source_revision: observation-0183
      artifact:
        media_type: image/png
        sha256: "<sha256 of observation 183>"
        storage_reference: observations/0183/cleaning-head-rgb
        captured_at_simulation_time_s: 30.9
        frame_id: cleaning_head_camera_optical
        calibration_revision: m9-sensor-rig-development-v1
    - input_id: cleaning-head-rgb-0184
      role: cleaning_head_rgb
      state: AVAILABLE
      source_revision: observation-0184
      artifact:
        media_type: image/png
        sha256: "<64 lowercase hexadecimal characters>"
        storage_reference: observations/0184/cleaning-head-rgb
        captured_at_simulation_time_s: 31.0
        frame_id: cleaning_head_camera_optical
        calibration_revision: m9-sensor-rig-development-v1
    - input_id: cleaning-head-depth-0184
      role: cleaning_head_depth
      state: MISSING
      source_revision: observation-0184
      unavailable_reason: capture_not_available

  task:
    kind: fast_alignment_cleaning
    target_pane_id: pane-0012
    phase: approach
    observation_history_input_ids:
      - cleaning-head-rgb-0181
      - cleaning-head-rgb-0182
      - cleaning-head-rgb-0183
      - cleaning-head-rgb-0184
    slow_context_revision: slow-context-0004
    requested_action_semantics: cleaning_head_pose_increment

  allowed_output:
    proposal_families:
      - spatial_goal
      - bounded_action_chunk
    required_frame_id: robot_base
    maximum_horizon_s: 0.5
    maximum_action_count: 8
    required_runtime_mode: MAST_OPERATION

execution:
  prediction_origin: MODEL
  origin_id: local-vla-worker
  model_provider_id: openrouter
  model_revision: checkpoint-sha256:<digest>
  prompt_revision: null
  inference_configuration_digest: "<64 lowercase hexadecimal characters>"
  wall_clock_timeout_ms: 450
```

The serialized `request` has a canonical digest independent of `execution`.
Canonical bytes are UTF-8 JSON with sorted keys, compact separators, ASCII
escaping, and non-finite numbers rejected. `request_digest` is SHA-256 over the
request with `request_id` excluded. `invocation_digest` is SHA-256 over
the top-level invocation `schema_version`, `request_digest`, and `execution`,
with `invocation_id` excluded. Schema versions remain inside both digested
values. This follows the repository's
existing content-digest convention without making correlation IDs part of
content identity.

The response echoes `request_id`, `request_digest`, `invocation_id`,
`invocation_digest`, and every source-state revision used to produce it.

### Common Fields

| Field | Required meaning |
| --- | --- |
| Top-level `schema_version` | Exact invocation schema version. Unknown major versions reject. |
| `invocation_id` | Unique identity for one prediction execution. Retries, when permitted by a non-qualification workflow, receive new invocation IDs. |
| `request.schema_version` | Exact prediction-origin-neutral request schema version used to calculate `request_digest`. |
| `request.request_id` | Identity of the robotics question, independent of prediction origin. Paired prediction origins share it. |
| `access_scope` | Must be `POLICY_VISIBLE` for online inference. Training and evaluator views use separate contracts. |
| `created_at_simulation_time_s` | Simulation time of request construction. It is not wall-clock inference start. |
| `valid_until_simulation_time_s` | Last simulation time at which the output may be considered. It must be later than creation time. |
| `source_state` | Exact observation, belief, job, mission, history, and runtime revisions from which the prediction view was derived. |
| `inputs` | Selected inputs, including explicit unavailable slots. This is not the complete policy state. |
| `task.kind` | Discriminator selecting one task-specific payload from the table below. |
| `allowed_output` | Proposal forms, frame, action semantics, horizon, count, and runtime-mode limits the prediction must obey. |
| `execution` | True prediction origin and its exact implementation/configuration identity plus the inference timeout for this invocation. |

`wall_clock_timeout_ms` controls the inference call only. It is recorded for
latency analysis but does not advance simulation time or extend the request's
validity.

`execution` is also a strict discriminated union. `MODEL` records the external
`model_provider_id`, the weights, the prompt where applicable, and the inference
configuration. `ORACLE` records the oracle and simulator-truth query revisions.
`DETERMINISTIC` records algorithm and parameter revisions. `REPLAY` records the
source invocation and replay artifact digest. `STUB` records the stub/worker
revision and configured failure behaviour. `HYBRID` records its component
invocation IDs and the revision that assigns each component's responsibility.
Fields from one prediction origin cannot be used to make another origin look
model-backed.

`origin_id` names the worker or endpoint instance that produced the prediction.
For a `MODEL` origin, `model_provider_id` separately names the external adapter
that served the call, such as `openrouter` or `amazon_bedrock`. The two are not
interchangeable: a local worker reached through OpenRouter is one `origin_id`
behind one `model_provider_id`.

### Input Slots And Attachments

Every selected input is an `InputSlot` with a stable `input_id`, semantic role,
source revision, and state:

- `AVAILABLE` requires an `artifact` and forbids `unavailable_reason`;
- `MISSING`, `OCCLUDED`, `UNSUPPORTED`, and `STALE` require an
  `unavailable_reason` and forbid an artifact reference.

An available artifact records media/data type, SHA-256 digest, capture
simulation time, and applicable frame and calibration revision.
`storage_reference` is optional when retention policy allows only transient
delivery; the digest and metadata remain mandatory.

Image, clip, audio, depth, point-cloud, tensor, and large structured-context
bytes are not embedded in the request JSON. The transport supplies them as
`attachments[input_id]`, or the worker resolves an authorized
`storage_reference`. The worker verifies the digest before inference. Routine
events and evaluation records persist the envelope, digests, and allowed
references, not attachment bytes.

### Task Payload Variants

`task` is a strict discriminated union. A request contains exactly one of these
payloads; it does not expose every field as optional.

| `task.kind` | Required task-specific content |
| --- | --- |
| `perception_2d` | Selected camera input IDs and history order; requested classes, masks, boxes, keypoints, or pointing outputs; optional allowed target IDs; camera/image coordinate convention. |
| `spatial_3d` | Ordered RGB/depth/point-cloud input IDs; camera and calibration revisions; site/robot frame query; requested objects, surfaces, occupied regions, localization update, or reconstruction query; required uncertainty form. |
| `slow_reasoning` | References to structured belief, job, mission, policy-history, and selected visual/audio/text inputs; the decision question; allowed outputs limited to mission constraints, priorities, semantic subgoals, recovery choices, or clarification. Raw motion is forbidden. |
| `fast_navigation` | Ordered observation history; current localization/runtime and slow-context revisions; route or local-goal context; requested action semantics, cadence, and bounded horizon. |
| `fast_alignment_cleaning` | Ordered cleaning-head/elevated observation history; target pane; current mast/head/contact state reference; cleaning phase; requested action semantics; bounded horizon and termination/contact expectations. |

The model view referenced by a task payload is derived from authoritative state.
It must not contain evaluator-only task truth, exact simulator-only pose,
qualification answers, expected outcomes, or safety authorization decisions.

### Validation And Logging Rules

The Pydantic implementation uses `extra="forbid"`, strict values, immutable
models, and a discriminator on `task.kind`. It also enforces:

1. `access_scope` is `POLICY_VISIBLE` for online inference.
2. Source observations are not newer than request creation time.
3. Spatial inputs and outputs name compatible frames and calibration revisions.
4. Every task input ID resolves to exactly one declared input slot.
5. Output families and action semantics are allow-listed for that task.
6. Requested horizons are finite and within task/runtime limits.
7. No credential, evaluator-truth record, exact simulator pose, expected job
   answer, or hidden model reasoning is serializable through the schema.
8. Prediction failures return a typed failure tied to the same request and
   invocation IDs; they do not fabricate an empty prediction.
9. A valid response remains a proposal. Deterministic runtime safety separately
   decides whether any bounded motion may execute.

The append-only invocation event records both digests, timing, input-slot
states, prediction-origin, model, prompt, and configuration revisions, response
or failure identity, and measured wall-clock latency. Later evaluation joins
that event to model-quality, policy-decision, authorization, and job outcomes
without copying those later outcomes into the original request.

## Current M9 Input And Its Limits

The newly merged M9 work gives M10 a useful development input:

- an exact O1--O6 residential bundle can be admitted;
- Genesis can materialize its terrain, environment geometry, and robot;
- policy-visible runtime state can be bound to the admitted scene;
- evaluator truth can be joined without putting it in the policy record;
- trace contracts can bind observations, commands, and evaluator references;
  and
- the scene has a reviewed visual-only preview.

This is enough to exercise M10 schemas and expose missing fields. It is not yet
accepted experiment data:

- the source covers O1--O6 rather than the final accepted O1--O9 corpus;
- the rigid scene does not pass its stationary-reset threshold;
- a four-role development rig now captures synchronized RGB/depth plus separate
  training-only semantic/normal truth, but its rear view is unusable, it does
  not yet emit measured-state `PolicyObservation` records, and missingness,
  staleness, and accepted-source coverage remain open;
- training and evaluator data have logical separation, but their physically
  separate storage paths are not yet proven;
- representative motion-qualified episode traces do not exist; and
- final population reservations and `DQA-9` acceptance do not exist.

Consequently, M10 contract implementations can be developed against current
data, but no M10 batch can be accepted on the strength of that data.

## Delivery Tracker

Status notation follows the authoritative execution tracker: `[ ]` is not
accepted, `[-]` is substantially implemented but not accepted, and `[x]` is
merged and independently accepted. The execution tracker owns status changes;
this table is a readable view of the same five batches.

| Order | Batch | Plain-language question | Concrete output | Status |
| --- | --- | --- | --- | --- |
| 1 | `EVID-1` | What happened during this prediction run? | Versioned result schemas and fixed example records | `[-]` |
| 2 | `DQA-10` | Are the current inputs fit for the four M10 model probes and later policy contracts? | Executable audit report with failures routed to the source that must be repaired | `[-]` |
| 3 | `MLP-10` | What do real 2D, 3D, slow-reasoning, and fast-action models require from our interfaces and data? | Four small real-model experiment reports and a frozen model-responsibility map | `[ ]` |
| 4 | `KRN-1` | Which exact observation, world estimate, job state, and instructions produced an output? | Immutable state snapshots, revision IDs, and invalidation rules | `[ ]` |
| 5 | `PROP-1` | What exact request does a prediction origin receive, and what may it return? | One typed request/invocation API with detached inputs and four bounded response forms | `[ ]` |

## EVID-1 — Record What Actually Happened

### Goal

Make experiment results comparable without confusing a working API call with a
good model or a safe stop with a completed job.

### Build

Define versioned records for:

- what produced the output: oracle, deterministic code, replay, stub, real
  model, or an explicitly described hybrid;
- the exact prediction origin, weights, prompt, policy, data, and configuration;
- whether inference completed, timed out, failed, or did not support the
  requested operation;
- the model-quality measurements appropriate to that experiment;
- whether the output changed the selected target, route, plan, or action;
- whether deterministic runtime checks accepted or rejected it; and
- the resulting task and job outcome.

Store references and digests for large inputs. Do not put raw camera images,
credentials, or hidden model reasoning into routine event or evaluation
records.

### Done When

Fixed examples serialize identically on repeated runs; missing and failed
results remain explicit; and tests demonstrate that an oracle result cannot be
reported as evidence that a model performed the same task.

### Current Implementation Foundation

The [EVID-1 implementation task](./m10-evid1-experiment-records.md) delivers a
strict, immutable `ExperimentResultRecord` with five deliberately separate
parts:

1. `invocation` says whether the prediction call ran and identifies its true
   model, oracle, deterministic, replay, stub, or hybrid origin;
2. `capability` measures whether the output was correct for one named
   responsibility;
3. `policy_effect` records whether that output changed a policy decision;
4. `authorization` records the deterministic accept, limit, reject, stop, or
   escalation result; and
5. `job` records success, failure, incomplete, or unevaluated job effect.

The [generator](../../../scripts/qualification/generate_probe_fixture.py) writes
a canonical example in which a model returns the wrong target, changes the
policy decision, is rejected by the site-boundary authorization check, and
leaves the job incomplete. The checked-in
[record](../../../tests/fixtures/m10/evid1-model-boundary-rejection.json) and
[contract tests](../../../tests/general/evaluation/test_policy_evidence.py)
prove stable serialization, explicit timeout handling, strict unknown-field
rejection, and model/oracle non-substitutability.

The foundation still carries the earlier `provider` identifiers in code
(`ProviderKind`, `ProviderIdentity`, `ProviderFailureReason`). The
glossary-alignment PR renames them to `PredictionOrigin`, `PredictionIdentity`,
and `PredictionFailureReason`; this tracker already uses the target language.

This is implementation evidence, so the batch is `[-]`, not accepted. It
cannot become `[x]` until `DQA-9` supplies accepted source evidence and EVID-1
receives independent acceptance.

### What This Does Not Prove

It proves that results can be recorded and compared. It proves nothing about
model accuracy or autonomous performance.

## DQA-10 — Check Whether The Inputs Are Usable

### Goal

Fail before model conclusions are drawn from broken or incomplete inputs.

### Build

Create an executable audit that checks the exact data used by M10 for:

- observation and label availability;
- stable scene, job, window, and pane identities;
- coordinate frames, units, calibration, and timestamps;
- alignment between observations, actions, and outcomes;
- explicit missing, stale, unsupported, and occluded values;
- separation of policy inputs from training labels and evaluator-only truth;
- source, software, generator, and schema versions; and
- enough examples of the conditions each probe is expected to handle.

Also audit reusable examples from `feature/p0-model-integration`. That branch
contains useful pane-selection and prediction code, but its older contracts must
not determine M10 merely because they already exist.

### Failure Example

If the 3D probe requires synchronized RGB, depth, calibration, and robot pose,
but current traces contain only RGB plus an exact evaluator pose, the audit must
fail. It should report that the sensor capture is incomplete and that using the
evaluator pose would leak privileged truth. The repair belongs in M9 sensor or
trace production, not in a special-case M10 data loader.

### Done When

Every required input either passes or produces a specific failure naming the
source that must change and the derived artifacts invalidated by that change.
After repair, the audit is rerun against the new source revisions.

### Current Executable Audit

The [DQA-10 implementation task](./m10-dqa10-input-audit.md) defines a strict
sample-level manifest for the four M10 probes. This is intentionally finer than
DQA-9's source-supply inventory. For example, DQA-9 can require an accepted
observation source; DQA-10 additionally checks that one proposed 3D sample has
synchronized RGB and depth, camera calibration, policy-safe localization,
separately stored spatial truth, matching stable identities, compatible frames
and units, and an authorized development split.

The [audit command](../../../scripts/qualification/audit_probe_data.py),
[contracts](../../../src/robot_cleaner/evaluation/data/probe_adequacy.py), and
[tests](../../../tests/general/evaluation/test_probe_data_adequacy.py) cover:

- exact source revision and evidence-digest matching against DQA-9 manifests;
- accepted source maturity rather than code or fixture existence;
- policy/training/evaluator view separation;
- stable scene, sensor, frame, job, window, pane, sequence, and population
  identity;
- explicit available, missing, occluded, unsupported, and stale input states;
- frame, unit, calibration, timestamp, action/result, and terminal-outcome
  alignment; and
- required condition coverage for image-space, 3D, slow-reasoning, and
  fast-action probes.

The checked-in
[current-source report](../../../tests/fixtures/m10/dqa10-current-audit-report.json)
fails with 24 structured findings: 14 missing accepted-source mappings and 10
uncovered probe conditions. The source findings route to `M9-OBS-1`,
`M9-TRUTH-1`, `M9-TRACE-1`, and `M9-POP-1`; condition coverage remains owned by
`M10-MLP-10` after those sources exist. This means no MLP-10 probe is ready to
claim an adequate data basis.

The older `feature/p0-model-integration` examples at `963f619` are explicitly
excluded from the audited data program. They demonstrate a bounded prediction
and deterministic gate, but use fixture image bytes, cover only pane selection,
lack complete M9 observation/calibration provenance and verified physical view
separation, and contain no real-model evidence. Their useful concepts may be
migrated later; their fixtures cannot make DQA-10 pass.

DQA-10 is therefore `[-]`: the executable audit and verified failure evidence
exist, but `[x]` requires the upstream accepted sources, complete exact samples,
a passing rerun, and independent acceptance.

## MLP-10 — Probe Real Models Before Freezing Interfaces

### Goal

Learn what real models require while interface changes are still inexpensive.

### Required Probes

Run one small experiment for each path:

1. image-space detection, segmentation, or pointing;
2. learned depth, 3D grounding, or reconstruction;
3. slower VLM or omnimodal reasoning; and
4. fast embodied target, trajectory, or action generation.

Each experiment must run real weights or a hosted model. A replay or stub may
test the harness, but it is not one of the four probes.

### Record For Each Probe

- the robotics responsibility being tested and why it matters to job success;
- model and model provider, exact weights, provenance, and license;
- input observations and history;
- output representation;
- dataset, labels, split, and preprocessing revisions;
- frozen, prompted, adapted, fine-tuned, or trained status;
- compute, memory, inference latency, cadence, horizon, and cost;
- the actual deterministic baseline and oracle upper bound;
- relevant ablations;
- model-quality measurements; and
- the effect of errors on target selection, planning, authorization, and job
  completion.

Probe failure is useful if it reveals, for example, that a VLA needs four frames
of history rather than one image, or that a reconstruction model's uncertainty
cannot be converted into collision margins. It is not a capability pass.

### Done When

The four reports produce concrete interface and data decisions, and the project
freezes which navigation and alignment/cleaning responsibilities must be
produced or selected by models in later evaluation, rather than being computed
first by deterministic code and merely approved by a model. That commitment
includes real
image-space perception, a model-backed 3D/reconstruction path, persistent world
updates, slow reasoning, and fast embodied action.

## KRN-1 — Identify The Exact State Behind Every Output

### Goal

Make stale or mismatched model output detectable and make experiments
replayable.

### Build

Define immutable snapshots and revision IDs for:

- observations;
- the current world estimate;
- deterministic job progress;
- mission instructions and constraints;
- policy history and slow-model context; and
- proposals.

For example, a proposal might state that it was produced from observation 184,
world estimate 52, job state 19, and mission constraints 7, and that it expires
at simulation time 31.5 seconds. If a moving car changes world estimate 52 to
53 and invalidates the proposed path, the old proposal must no longer be used.
A change to an unrelated battery estimate should not automatically invalidate a
pane-detection result.

### Done When

Tests cover stale, future-dated, missing, wrong-frame, expired, superseded, and
partly invalidated inputs. Replaying the same accepted input stream recreates
the same policy-visible revisions.

## PROP-1 — Define What A Model Receives And May Suggest

### Goal

Implement the common request/invocation schema above, then support different
model output styles without allowing any prediction origin to send an open-ended
actuator command.

### Four Proposal Forms

1. **Semantic subgoal:** “inspect rear window 3” or “clean pane 12 next.” It
   still needs geometric grounding.
2. **Spatial goal:** a target chassis or cleaning-head pose. A planner must
   still produce and validate the path.
3. **Trajectory:** a time-parameterized chassis, mast, or cleaning-head path
   with a start state, duration, tolerances, and termination condition.
4. **Bounded action chunk:** a short sequence of velocity, pose-increment, or
   tokenized actions tied to a specific observation and maximum duration.

Every proposal identifies the state revisions used to produce it, its reference
frame, validity window, assumptions, uncertainty, expected outcome, required
robot mode, termination condition, and safe failure behaviour.

The runtime remains authoritative. It checks freshness, physical mode, site
boundary, collision, stability, contact, and actuator constraints before any
motion. Accepting a spatial goal does not implicitly accept an unknown path,
and accepting one short action chunk does not grant continuing control.

### Existing Branch Audit

`feature/p0-model-integration` implements a narrower image-backed pane
selection. Keep compatible prediction-origin, worker, timeout, failure, and
deterministic gate behaviour. Replace or migrate pane-specific contracts that
would otherwise compete with the four-form M10 API.

### Done When

Requests neutral about their prediction origin, origin-specific invocations,
detached inputs, and all four proposal forms round-trip through one API. Invalid
request/response mixtures are rejected, every motion-producing form is bounded,
and the repository has no second pane-only prediction protocol.

## What Can Be Implemented Now

The current M9 development source is sufficient for the following work:

1. Implement `EVID-1` schemas, examples, and tests. They may merge as a
   development foundation, but the batch remains unaccepted until its declared
   data dependency passes.
2. Implement `DQA-10` and run it against current M9 data. The honest initial
   result should be a structured failure identifying the missing accepted
   camera, trace, population, and source evidence.
3. Audit `feature/p0-model-integration` and preregister the four `MLP-10`
   experiments, including candidate models, required inputs, metrics, compute,
   and stopping conditions.

Do not freeze the model-responsibility map from inadequate data. Do not finalize
`KRN-1` before real-model probe findings exist, and do not finalize `PROP-1`
before the policy kernel defines the state and validity information proposals
must reference.

## Acceptance Checklist

M10 is accepted only when:

- [ ] `DQA-9` has passed against the M9 sources consumed by M10.
- [ ] A result record can distinguish inference failure, wrong model output,
  changed policy behaviour, safety rejection, and incomplete job outcome.
- [ ] Oracle, deterministic, replay, stub, model, and hybrid results retain
  their true origin.
- [ ] `DQA-10` passes on the exact data revisions used by the four probes.
- [ ] All four probes run real models and publish the required experiment
  information and findings.
- [ ] The minimum model-owned navigation and alignment/cleaning responsibilities
  are frozen before later capability results are inspected.
- [ ] Every proposal names the exact state revisions and simulation-time window
  from which it was produced.
- [ ] The same request, neutral about its prediction origin, can be invoked
  through a baseline and multiple model configurations while retaining one
  request digest and distinct invocation digests.
- [ ] Large sensor inputs are digest-verified attachments or authorized
  references rather than embedded event/log payloads.
- [ ] Stale, missing, uncertain, expired, or wrong-frame inputs fail closed.
- [ ] All four proposal forms are supported without granting open-ended motion
  or bypassing deterministic safety.
- [ ] Raw images, credentials, and hidden model reasoning are absent from
  persistent experiment and proposal records.
- [ ] Fixed examples serialize identically and focused success/failure tests
  plus `just development-dispatch 'just check'` pass.
- [ ] An independent reviewer accepts the evidence and updates the five batch
  statuses in the robotic policy execution tracker.

Completing M10 means later experiments have trustworthy inputs, records, state
references, and output boundaries. It does not mean any later model capability
or autonomous-completion target has passed.
