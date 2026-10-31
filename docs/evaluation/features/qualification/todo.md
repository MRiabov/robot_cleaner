# Qualification todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The qualification corpus control | Re-home the corpus ordering detail from the deleted qualification task document: the four sets, the review selection, and the `10 GiB` budget. | The scene qualification run |
| The missing-result writer | Nothing writes a row for an attempt that produced no result, so the counted denominator has no producer. Close every manifest window in the runner with `FAILED` and `MISSING_RESULT`. (review `RT-4`) | The counted attempt |
| The sealed-run state | A run that stops after some attempts have closed has no defined outcome. Record `published`, `void`, or `aborted`, with `void` allowed only before the first closed attempt. (review `RT-5`) | The qualification protocol |
| The job tier and complications | Add `JobComplication` (`VEHICLE_IN_PROPERTY`, `NARROW_PASSAGE`, `RESTRICTED_APPROACH`, `GARDEN_OBSTRUCTION`, `LOOSE_DEBRIS`, `OBSTRUCTED_PANE`, `UNEVEN_GROUND`, `OCCUPIED_SITE_CHANGE`) and a derived `JobTier` (`EASY`, `STANDARD`, `HARD`) to `ResidentialTaskTruth`; derive each from the compiled scene; record the tier and the complications on the counted attempt; and report `tier_rates` beside the quota rates. ([glossary](../../../glossary.md#job-complication)) | The acceptance ladder; the qualification report |
| The report arithmetic | `SynthesisCorpusReport`, `M8CorpusExecutionReport`, and `QualificationResult` recompute their producer's counts inside model validators. Compute once and keep the reproduction as a test over a stored fixture. (review `VER-4`) | The qualification evidence contracts |
| The coverage reproduction | `_coverage_reproduces` and `_selection_reproduces` rebuild the report from the report's own scenes. Record one digest over the specification and scene set, or move the reproduction to a regression test. (review `VER-5`) | The qualification evaluator |
| The evidence re-hash | `_neutral_artifacts_valid` re-parses every neutral scene and `_execution_artifacts_valid` re-hashes every render artifact, after generation already wrote the digests. Use one evidence-root digest, or verify when evidence is exported. (review `VER-6`) | The qualification evaluator; evidence archival |
| The seal and view-isolation flags | `PopulationReservation.outcomes_sealed` and `selected_without_model_or_policy_outcomes` default true and the writer never sets them, and `DataSourceManifest.view_isolation_verified` is hard-coded true. Derive them from the artifact set or delete the fields. (review `VER-7`) | The seal; the data-adequacy audit |
