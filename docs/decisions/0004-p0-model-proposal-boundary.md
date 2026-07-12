# 0004: Use a Schema-Validated Proposal Boundary for P0 Model Integration

Status: Proposed
Date: 2026-07-12
Owner: Maksym Riabov
Related requirements: ARM-010, CLN-005, P0 software-only policy acceptance
Related architecture: [Robot Runtime Architecture](../software/robot-runtime/architecture.md#11-aiml-integration-contract), [AI/ML Architecture](../software/ai-ml/architecture.md#4-aiml-architecture)
Related pull requests: M9 `feature/p0-model-integration`

## Context

Milestones 5 through 8 prove deterministic cleaning, job, boundary, stability,
and scene-ground-truth behavior using oracle providers. M9 must introduce a
real image-capable provider without making provider availability, formatting,
or a model's safety judgment a source of motion authority. The initial hosted
provider is OpenRouter, but later replay, separately executed, or local model
providers must remain interchangeable.

## Decision Drivers

- Preserve deterministic runtime, boundary, collision, and stability authority.
- Support versioned, comparable provider evaluations without storing images or secrets.
- Make stale, uncertain, missing, and malformed model output fail closed.
- Avoid a provider-specific policy or Genesis dependency.

## Considered Options

### Option 1: Let a model emit actuator commands

This is quick to prototype but lets an unavailable, stale, malformed, or
misinterpreted remote response reach a safety-critical path. It violates the
runtime and AI/ML architecture.

### Option 2: Use provider-specific ad-hoc text parsing in each policy

This keeps early code small but duplicates validation, makes evaluation
inconsistent, and makes provider replacement risky.

### Option 3: Use a typed bounded proposal envelope and deterministic gate

Every provider returns the same Pydantic-validated pane-selection envelope.
The envelope contains the provider/model revision, source-observation time,
target, normalized image box, confidence, uncertainty, and bounded debug
metadata. Trusted policy code supplies job context and current visibility,
collision, boundary, and stability evidence; a deterministic gate selects the
only allowed outcome.

## Decision

Select Option 3. The first proposal type is pane selection from a camera image.
It is deliberately not a drive, mast, water, or raw actuator command. OpenRouter
uses its chat-completions endpoint with strict JSON-schema response formatting;
the application validates the returned JSON again at the local boundary.

Provider failures produce a typed failure result and force `MANUAL_FALLBACK`.
Unsafe evidence produces `STOP`; uncertain, stale, or job-mismatched output
requests intervention. Only a proposal with all current deterministic evidence
can produce `EXECUTE`, which still means policy may construct a separately
authorized bounded action through the existing runtime gates.

## Consequences

### Positive

- A hosted provider, replay fixtures, and future workers share one testable seam.
- P0 can compare a proposal with M8 truth and record model/version outcomes.
- No API secret or camera bytes need appear in reproducible artifacts.

### Negative Or Cost

- Every new proposal category requires a typed schema and deterministic evidence adapter.
- The selected OpenRouter model must support image input and strict structured outputs.
- Actual provider calls are nondeterministic; replay remains the regression path.

### Follow-Up Work

- Wire accepted pane selections into the M5 target/alignment seam.
- Add image generation from the fixed M8 Genesis scenarios and measured model evaluation.
- Introduce semantic boundary and reconstruction proposal types only through the same gate.

## Validation And Revisit Trigger

Validate with credential-free transport fixtures, replayed evaluation records,
and fixed-seed scene inputs. Revisit if structured-output support, measured
latency, or image-target accuracy makes the hosted request path unsuitable, or
when a local worker can meet the same contract with better measured behavior.
