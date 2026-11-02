# Data models

The conventions that bind every data model, and the index of what each epic
publishes. A data model's shape is owned by the feature that produces it, in
that feature's `data-models.md`; the evaluator's stored results are the
exception and belong to the evaluator that reads them. This document owns only
the rules and the index.

## The rules

- **The producer owns the data model; the consumer states what it needs.** A
  feature documents what it produces. A consumer links to that document and
  never copies the fields. A data model with two explanations has none. The
  evaluator's stored results are the one exception: the evaluator publishes
  them, because the producer that is measured must not decide the format of its
  own stored results
  ([evaluation ADR 02](../evaluation/features/job-records/ADR.md#02-the-evaluator-owns-the-stored-result-format)).
- **One producer.** If two features build the same data model, one of them is
  wrong.
- **The narrowest published interface.** Import another epic's `__init__.py`,
  its `models.py`, or a named `contract.py`. A feature's other modules are
  private.
- **A name is a glossary name.** If a field needs a concept that has no word,
  the word enters [the glossary](../glossary.md) first.
- **A unit lives in the name.** `_m` metres, `_s` seconds, `_deg` degrees,
  `_rad` radians, `_n` newtons, `_kg` kilograms, `_pa` pascals. A field with no
  unit suffix is a count, a ratio, or a dimensionless scalar.
- **A coordinate frame is named.** A pose or a point carries the frame it is
  expressed in, and a transform names both frames it joins: `T_site_chassis`.
- **A closed set is a `StrEnum`,** never a bare string and never a `Literal`.
- **An identifier is typed.** A database column and a Python field hold a
  `UUID4` for a random id and a `UUID5` where the same input must produce the
  same id; a plain string id needs a reason.
- **Pydantic at an interface, a lighter type inside.** Network, file,
  configuration, model-provider, simulator, and hardware interfaces are
  Pydantic. A per-step sample in a hot loop is a plain typed data model or a
  NumPy array, because validation there is a cost with nothing to protect.
- **Every field says what it accepts.** A `Field(...)` carries its bounds, and a
  default lives in the field rather than in the function that builds it.
- **No free-form mapping between functions.** Anything passed between two
  functions is a named data model. A dictionary survives only where the data is
  genuinely dictionary-shaped, such as a parsed document.

## Published data models

The index answers "who owns this name". The owning document holds the fields.

### Runtime

| Data model | Purpose | Owner |
| --- | --- | --- |
| `WorkflowState` | where the job stands | [runtime](../runtime/features/command-authorization/data-models.md) |
| `PhysicalMode` | which actuators may move | [runtime](../runtime/features/command-authorization/data-models.md) |
| `DriveVelocityCommand`, `MastPositionCommand`, `MastVelocityCommand`, `WaterSetCommand` | a bounded actuator command | [runtime](../runtime/features/command-authorization/data-models.md) |
| `CommandResult`, `ActuatorCommandResult` | accepted, rejected, or dropped | [runtime](../runtime/features/command-authorization/data-models.md) |
| `CommandRejectionReason` | why an actuator command was rejected | [runtime](../runtime/features/command-authorization/data-models.md) |
| `RuntimeObservation`, `SafetyInputs` | what the safety check reads | [runtime](../runtime/features/control-loop/data-models.md) |
| `StabilityInput`, `StabilityAssessment`, `StabilityReason` | whether the machine physically can | [runtime](../runtime/features/stability/data-models.md) |
| `PolicyObservation`, `ChannelState`, `ObservationChannelReason` | what the policy sees, including what it cannot | [runtime](../runtime/features/control-loop/data-models.md) |
| `RuntimeEvent`, `EventName` | the runtime event | [runtime](../runtime/architecture.md) |
| `RuntimeFault`, `CleaningFault` | a structured fault | [runtime](../runtime/architecture.md) |

### Policy

| Data model | Purpose | Owner |
| --- | --- | --- |
| `CleaningJob`, `JobWindow`, `JobPane`, `JobSummary` | the job and its windows | [window order](../policy/features/window-order/data-models.md) |
| `PaneJobStatus` | one window's status in a job | [window order](../policy/features/window-order/data-models.md) |
| `WindowAssembly` | one window, which is one or more faces | [cleaning](../policy/features/cleaning/data-models.md) |
| `PaneGeometry`, `PaneTarget`, `MastTargetPose` | the target and the pose that reaches it | [cleaning](../policy/features/cleaning/data-models.md) |
| `CleaningPathPlan`, `VerticalPass` | the motion across the pane | [cleaning](../policy/features/cleaning/data-models.md) |
| `PausedPaneProgress` | the partial progress of a paused pane | [cleaning](../policy/features/cleaning/data-models.md) |
| `WindowCleaningResult`, `WindowPaneCoverageBreakdown`, `PaneCoverage` | what one whole-window run swept, and its origin labels | [cleaning](../policy/features/cleaning/data-models.md) |
| `SiteGeometry`, `Trajectory2D`, `WindowApproachPose` | where the robot may go | [navigation](../policy/features/navigation/data-models.md) |
| `LocalizationEstimate` | where the robot thinks it is | [navigation](../policy/features/navigation/data-models.md) |
| `NavigationAuthorization`, `NavigationRejectionReason` | whether a trajectory may run | [navigation](../policy/features/navigation/data-models.md) |
| `PredictionRequest` | the question the policy asks an origin | [policy](../policy/architecture.md) |
| `ProviderKind` | what produced one prediction | [policy](../policy/architecture.md) |

### Simulation

| Data model | Purpose | Owner |
| --- | --- | --- |
| `ResidentialSceneSpec` | one scene, fully described | [scene](../simulation/scene/architecture.md) |
| `EnvironmentArtifactBundle`, `ArtifactReference` | the three scene artifacts, by location and hash | [simulation](../simulation/steps/io-contracts.md) |
| `UsdStageSidecar` | semantic id to prim and runtime entity | [simulation](../simulation/architecture.md) |
| `InteractionRole` | how a scene object takes part in physics | [scene](../simulation/scene/architecture.md) |
| `SimulationFault` | a simulator-reported fault | [simulation](../simulation/architecture.md) |

### Evaluation

| Data model | Purpose | Owner |
| --- | --- | --- |
| `JobEvaluation` | one attempt's outcome and whether it counts | [job records](../evaluation/features/job-records/data-models.md) |
| `RawTrace`, `RawTraceEntry`, `TraceIdentity` | the episode trace the simulation handoff writes | [job records](../evaluation/features/job-records/data-models.md) |
| `ExperimentResultRecord`, `ExperimentProvenance` | one experiment and where it came from | [job records](../evaluation/features/job-records/data-models.md) |
| `CapabilityAssessment`, `PolicyDecisionEffect`, `AuthorizationEvaluation`, `JobOutcome` | the separate answers one experiment gives | [job records](../evaluation/features/job-records/data-models.md) |
| `QualificationResult`, `QualificationSummary` | one policy qualification run | [policy qualification](../evaluation/features/policy-qualification/data-models.md) |
| `PopulationCatalog`, `PopulationReservation`, `PopulationSplit` | which job manifests belong to which split | [policy qualification](../evaluation/features/policy-qualification/data-models.md) |

### Shared

| Data model | Purpose | Owner |
| --- | --- | --- |
| `Vec3`, `Point2D`, `Point3D`, `Polygon2D`, `Bounds3D`, `OrientedBox`, `Transform3D` | geometry primitives | [shared geometry](../shared/geometry/primitives/README.md) |
| `Seed`, `StepIndex` | the repeatability and the clock | [shared](../shared/README.md) |

## What this document does not own

The fields, units, enum values, and invariants of any data model: those are in
the producing feature's `data-models.md`. A disagreement between this index and
a producing feature is a defect in this index.
