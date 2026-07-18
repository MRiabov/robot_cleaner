# 0011: Keep Mounted Cleaning Execution Deterministic

Status: Accepted
Date: 2026-07-18
Owner: Maksym Riabov
Related requirements: `ARM-010`, `AUT-004`, `AUT-005`, `CLN-005`
Related architecture: [Robotic policy architecture](../software/robot-policy/architecture.md), [robot runtime architecture](../software/robot-runtime/architecture.md), [AI/ML architecture](../software/ai-ml/architecture.md)
Related pull requests: [#172](https://github.com/MRiabov/robot_cleaner/pull/172)

## Context

The product requirements and paper describe autonomous pane targeting followed
by repeatable cleaning coverage. The paper specifically says that a large model
does not need to command every brush stroke and names a deterministic window-
cleaning system as a required component. M5 implements that interpretation with
a deterministic pane-local coverage plan and workflow.

Later policy-planning text nevertheless required a model to materially own an
alignment or cleaning-motion responsibility. The AI/ML architecture also
described direct VLA mast and cleaning action streaming as an ideal path. Those
statements made the mounted-cleaning execution boundary ambiguous and could
cause M19 to replace an inspectable, low-latency cleaning skill with a learned
trajectory generator merely to close a model-capability row.

The decision is required before M10 freezes provider ownership and M19 chooses
its action representation. It distinguishes model-derived understanding and
supervision from the actuator references that physically clean a pane.

## Decision Drivers

- Make repeatable pane coverage independent of model latency and availability.
- Keep every physical cleaning movement inspectable and reproducible.
- Preserve deterministic contact, force, workspace, water, and stability
  handling throughout mast operation.
- Allow models to add value where visual and semantic uncertainty exists.
- Preserve passive human supervision without routine alignment or per-pane
  confirmation.
- Match the deterministic cleaning system described in the paper and M5.

## Considered Options

### Option 1: Require Learned Cleaning Trajectories

A VLA or specialized learned policy would generate mast trajectories or
bounded action chunks for alignment, contact acquisition, and brush coverage.
Deterministic runtime authority would still reject unsafe output.

This could test end-to-end embodied action learning, but the available task has
a strong geometric solution, scarce specialized trajectory data, tight contact
and latency constraints, and a direct need for repeatability. Requiring learned
motion would also make model availability part of an otherwise local cleaning
servo path.

### Option 2: Deterministic Cleaning Executor With Model-Derived Evidence

Models may identify and ground panes, propose an alignment target and approach
vector, detect obstructions or anomalies, estimate visibility and completion,
and request stop, reobserve, skip, review, or a second pass. After deterministic
authority accepts a pane target and enters `MAST_OPERATION`, deterministic
software generates and executes all actuator references for alignment,
approach, contact acquisition, coverage, interruption response, back-off, and
retraction. The same executor owns water timing and measured progress.

Model output can materially change whether and where cleaning starts, whether
it is interrupted, and whether another deterministic pass is requested. It
cannot stream or persist the physical cleaning trajectory.

### Option 3: Human-Confirmed Cleaning Execution

An operator would confirm alignment and each pass while deterministic software
executes the movements. This reduces autonomous perception requirements, but it
violates the P0 passive-supervision contract and makes routine operation depend
on human decisions.

## Decision

Use Option 2 for P0 and the product architecture.

Once the runtime accepts a pane target and authorizes `MAST_OPERATION`, the
deterministic mounted-cleaning executor owns:

- conversion of the accepted target pose and approach vector into bounded yaw,
  elevation, and extension references;
- contact acquisition, maintenance, loss handling, force limiting, and bounded
  back-off;
- geometric coverage-path generation and measured progress reconciliation;
- water enablement and shutoff;
- pause, resume, abort, interruption, and bounded local recovery; and
- retraction to the declared safe mast state.

ML and other uncertain providers may propose pane geometry, target or approach
refinement, obstruction and accident evidence, contact or visibility evidence,
completion and gap estimates, and stop, reobserve, skip, review, or second-pass
outcomes. These remain revisioned evidence or goals. A model provider must not
emit mast trajectories or action chunks for mounted cleaning, and model loss or
timeout must not leave persistent mast motion or water flow.

The deterministic executor advances from measured state and simple local
confirmations, not from command acceptance alone. Runtime safety and firmware
remain independently authoritative. Routine human alignment and per-pane
completion confirmation remain outside nominal P0 operation.

This boundary does not prohibit model-backed chassis navigation or local
obstacle response before mast operation. The minimum model-backed P0 slice may
satisfy fast embodied action ownership through those mobility
responsibilities. Cleaning-related model capability is evaluated through target,
anomaly, visibility, contact, and completion evidence and its downstream effect
on the deterministic executor.

## Consequences

### Positive

- M5 becomes the permanent cleaning execution boundary rather than a temporary
  oracle baseline to be replaced by M19.
- Cleaning remains local, bounded, reproducible, and available if a model
  worker is delayed or unavailable.
- M19 can measure genuine model value without requiring a learned solution for
  a well-defined geometric control problem.
- Model and deterministic ownership can be attributed separately in traces and
  ablations.

### Negative Or Cost

- The deterministic executor must handle pane geometry variants, contact
  transitions, interruption, and measured-progress reconciliation explicitly.
- Models cannot claim cleaning-motion ownership merely by outputting or
  approving a trajectory.
- A later learned cleaning controller would require this decision to be
  revisited rather than entering as an implementation detail.

### Follow-Up Work

- Keep M10 proposal contracts capable of distinguishing model-derived evidence
  and goals from deterministic mounted-cleaning trajectories.
- Make M11 `REF-1` exercise the executor across normal and interrupted panes.
- Replace M19's learned cleaning-motion gate with model-backed navigation and
  mounted-cleaning supervision evidence.
- Record planned coverage, measured executed coverage, and visual completion as
  distinct evidence sources.

## Validation And Revisit Trigger

Validate the decision with fixed normal and faulted M5/M11 episodes that use
measured Genesis mast and compliant-brush state, never direct endpoint
assignment. The executor must meet coverage, contact, water, pause, abort,
freshness, force, and safe-retraction gates without a model generating physical
cleaning motion.

Revisit only if measured held-out evidence shows that deterministic target-to-
trajectory conversion cannot achieve the required coverage or contact behavior
inside the declared pane geometry and actuator envelope, and a learned
controller demonstrates a material improvement with acceptable latency,
reliability, data provenance, failure behavior, and deterministic safety
authority. Such a change requires a new decision record and matching product,
plan, architecture, evaluation, and paper updates before qualification.
