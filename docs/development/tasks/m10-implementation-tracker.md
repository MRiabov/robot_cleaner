# M10 Policy Contracts And Evidence Foundation — Implementation Guide

Status: implementation groundwork may begin; none of the five M10 batches is
accepted because `DQA-9` has not passed
Owner: Maksym Riabov
Milestone definition: [Milestone 10 in the software implementation plan](../../software/implementation-plan.md#milestone-10-policy-contracts-and-evidence-foundation)
Authoritative batch status: [robotic policy execution tracker](./robotic-policy-execution-tracker.md#m10-batches-policy-contracts-and-evidence-foundation)
Audited revisions: `origin/main` at `00b0c65`; reusable unmerged branch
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
5. What forms of output may a model return without directly commanding the
   robot?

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
| Did the inference call run? | The provider returned valid JSON in 420 ms. |
| Was the model output correct? | It selected the wrong pane despite returning valid JSON. |
| Did the output change policy behaviour? | The selected pane differed from the deterministic baseline, so the planner considered a different base pose. |
| Did deterministic safety permit the proposed motion? | The boundary checker rejected the resulting path. |
| Did the autonomous job finish? | The robot stopped safely, leaving one required pane incomplete. |

These are not different names for success. In the example above, transport
succeeded, model quality failed, safety worked correctly, and the job failed.
Collapsing that into `success: false` would hide whether we need to repair the
provider, model, planner, safety integration, or data.

A representative stored result might say:

```yaml
provider_kind: model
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

- **Provider:** the code path that supplies an output. Examples are a real
  model, an oracle reading simulator truth, a deterministic algorithm, a saved
  replay, or a stub used to test failure handling.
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
- final synchronized robot-camera RGB, depth, semantic, and normal observations
  have not been captured;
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
| 1 | `EVID-1` | What happened during this provider or model run? | Versioned result schemas and fixed example records | `[ ]` |
| 2 | `DQA-10` | Are the current inputs fit for the four M10 model probes and later policy contracts? | Executable audit report with failures routed to the source that must be repaired | `[ ]` |
| 3 | `MLP-10` | What do real 2D, 3D, slow-reasoning, and fast-action models require from our interfaces and data? | Four small real-model experiment reports and a frozen model-responsibility map | `[ ]` |
| 4 | `KRN-1` | Which exact observation, world estimate, job state, and instructions produced an output? | Immutable state snapshots, revision IDs, and invalidation rules | `[ ]` |
| 5 | `PROP-1` | What may a provider suggest, and what information must accompany the suggestion? | One typed provider API covering four bounded proposal forms | `[ ]` |

## EVID-1 — Record What Actually Happened

### Goal

Make experiment results comparable without confusing a working API call with a
good model or a safe stop with a completed job.

### Build

Define versioned records for:

- what produced the output: oracle, deterministic code, replay, stub, real
  model, or an explicitly described hybrid;
- the exact provider, model weights, prompt, policy, data, and configuration;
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
contains useful pane-selection and provider code, but its older contracts must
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
- model/provider, exact weights, provenance, and license;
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
first by deterministic code and merely approved by a model. That commitment includes real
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

## PROP-1 — Define What A Model May Suggest

### Goal

Support different model output styles without allowing any provider to send an
open-ended actuator command.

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
selection. Keep compatible provider, worker, timeout, failure, and deterministic
gate behaviour. Replace or migrate pane-specific contracts that would otherwise
compete with the four-form M10 API.

### Done When

All four proposal forms round-trip through one provider API, invalid mixtures
are rejected, every motion-producing form is bounded, and the repository has no
second pane-only provider protocol.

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
