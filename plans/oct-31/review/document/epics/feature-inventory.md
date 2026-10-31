# Feature inventory

Status (2026-10-31): the per-feature view of the audit, at commit `b3bb8d85`.
It answers "is this feature complete enough to accept?" rather than "is this
sentence true"; the sentence-level findings are in the area audits.

All 19 features have the six mandatory documents (`README.md`,
`requirements.md`, `data-models.md`, `ADR.md`, `testing.md`, `file-trees.md`),
and every feature that writes stored data has `storage.md` or a named reason it
does not. The gaps are in what those documents contain.

| Feature | PRD ids cited | Requirement rows | Acceptance scenarios | Test headings | Headings naming an id | Verify cases | ADR entries | Ledger rows | Optional files present |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| evaluation/features/job-records | 4 | 9 | 4 | 4 | 0 | 0 | 2 | 2 | contract.md, storage.md, todo.md |
| evaluation/features/policy-qualification | 6 | 11 | 5 | 3 | 0 | 0 | 0 | 8 | storage.md, todo.md |
| policy/features/cleaning | 9 | 9 | 5 | 5 | 0 | 5 | 2 | 4 | todo.md, verification.md |
| policy/features/navigation | 6 | 7 | 6 | 5 | 0 | 6 | 2 | 0 | verification.md |
| policy/features/window-order | 5 | 6 | 5 | 4 | 0 | 5 | 1 | 0 | verification.md |
| runtime/features/command-authorization | 6 | 10 | 7 | 8 | 3 | 7 | 1 | 3 | contract.md, todo.md, verification.md |
| runtime/features/control-loop | 4 | 10 | 5 | 6 | 0 | 0 | 1 | 0 | architecture.md, contract.md |
| runtime/features/stability | 6 | 10 | 4 | 8 | 2 | 4 | 2 | 2 | todo.md, verification.md |
| simulation/hardware-definition | 11 | 12 | 6 | 8 | 0 | 6 | 5 | 1 | architecture.md, todo.md, verification.md |
| simulation/scene/features/backyard | 7 | 13 | 5 | 4 | 1 | 0 | 3 | 0 | — |
| simulation/scene/features/front-garden | 6 | 16 | 4 | 4 | 1 | 0 | 3 | 0 | — |
| simulation/scene/features/glazing | 5 | 14 | 4 | 4 | 1 | 0 | 3 | 0 | — |
| simulation/scene/features/house-structure | 6 | 12 | 4 | 4 | 1 | 0 | 2 | 0 | — |
| simulation/scene/features/imported-assets | 6 | 25 | 4 | 4 | 1 | 0 | 2 | 1 | todo.md |
| simulation/scene/features/interior-dressing | 6 | 12 | 4 | 4 | 1 | 0 | 2 | 0 | — |
| simulation/scene/features/openings | 6 | 13 | 4 | 4 | 1 | 0 | 3 | 0 | — |
| simulation/scene/features/street-base | 5 | 9 | 4 | 4 | 1 | 0 | 2 | 0 | — |
| simulation/scene/features/terrain | 4 | 10 | 4 | 4 | 2 | 0 | 3 | 2 | todo.md |
| simulation/scene/features/vegetation | 7 | 12 | 4 | 4 | 1 | 0 | 2 | 0 | — |

## Per-feature verdict

"Ready to accept" means its stated acceptance can be run and its documents do
not contradict the code. None passes today; the table names the one finding I
would fix first in each.

| Feature | Ready? | First blocker |
| --- | --- | --- |
| job-records | no | `counted` and `attempt_id` are required but absent, and the trace table puts record fields on the trace ([EVAL-6](evaluation.md#eval-6--the-job-records-counting-fields-are-contradictory-and-attempt_id-is-untracked), [EVAL-13](evaluation.md#eval-13--the-episode-trace-table-puts-rawtracerecord-fields-on-rawtrace)) |
| policy-qualification | no | the report cannot publish the P0 pane alternative or the ENV-007 inputs, and its checked-in result test fails ([EVAL-1](evaluation.md#eval-1--the-checked-in-per-scene-result-is-gone-and-its-test-fails), [EVAL-4](evaluation.md#eval-4--the-report-cannot-publish-the-p0-partial-credit-measure-or-env-007-inputs)) |
| cleaning | no | the pass has never been delivered, and the test is described as using a real stability evaluator it does not use ([POL-3](policy.md#pol-3--cleaning-integration-tests-are-described-as-using-the-real-stability-evaluator-and-a-fixed-seed-scene)) |
| navigation | no | the verification cites a smoke that disclaims route execution, and the approach pose it consumes is produced nowhere ([POL-4](policy.md#pol-4--navigation-verification-cites-a-manual-smoke-that-disclaims-route-execution), [POL-10](policy.md#pol-10--navigation-says-window-order-supplies-approach-poses-it-does-not)) |
| window-order | no | the test document describes a different fixture and a window outcome the code does not produce ([POL-5](policy.md#pol-5--window-order-testingmd-misdescribes-the-fixture-the-replay-test-and-a-window-outcome)) |
| command-authorization | no | the permitted transitions are unpublished and `CommandResultStatus` is consumed but not published ([RT-3](runtime.md#rt-3--the-permitted-transitions-are-claimed-but-never-published-and-resume-cannot-name-cleaning-or-assisted), [RT-7](runtime.md#rt-7--commandresultstatus-is-consumed-across-epics-but-is-not-published)) |
| control-loop | no | the keepalive rule has no home, and the loop-cost measurement has no experiment record ([RT-10](runtime.md#rt-10--the-keepalive-rule-has-no-home-and-its-adr-open-question-cites-a-document-that-never-mentions-it), [RT-14](runtime.md#rt-14--the-loop-cost-measurement-has-no-dated-record-and-the-decision-copies-numbers-that-disagree-with-it)) |
| stability | no | requirement 6 states the refusal threshold against the net margin, so the checked-in safe scenario is refused as written ([RT-1](runtime.md#rt-1--the-stability-refusal-threshold-is-20-nm-too-high)) |
| hardware-definition | no | elevation is still two frames, and the brush budget is required but undeclared ([HDL-1](../areas/hardware.md#hdl-1--the-elevation-field-still-means-two-different-angles), [HDL-10](../areas/hardware.md#hdl-10--the-brush-budget-is-required-and-tested-but-never-declared)) |
| scene/terrain | no | ENV-013's sampler and blend are not the built ones ([SCN-3](scene.md#scn-3--env-013s-default-frontage-is-specified-as-one-mechanism-and-built-as-another-and-no-ledger-records-it)) |
| scene/street-base | no | the semantic-id table omits the driveway crossing and a kerb variant ([SCN-5](scene.md#scn-5--street-bases-semantic-id-table-omits-the-driveway-crossing-and-a-kerb-variant)) |
| scene/house-structure | no | `AggregateCompilationReason` lists codes that do not exist ([SCN-4](scene.md#scn-4--aggregatecompilationreason-is-documented-with-a-refusal-code-that-does-not-exist)) |
| scene/openings | no | 13 requirement rows against 4 acceptance scenarios ([SCX-4](scene.md#scx-4--acceptance-covers-21-scenarios-for-67-requirements-named-requirements-have-none)) |
| scene/glazing | no | the privacy-glazing row is outside the table ([SCN-2](scene.md#scn-2--the-privacy-glazing-requirement-falls-out-of-the-requirements-table)) |
| scene/backyard | no | four semantic ids do not match the generator, and the README consumes a model it produces ([SCX-7](scene.md#scx-7--backyard-data-models-names-four-semantic-ids-the-generator-never-emits), [SCX-9](scene.md#scx-9--backyard-readme-claims-to-consume-two-models-its-own-documents-produce)) |
| scene/front-garden | no | the edge-height ranges name families the palette does not have ([SCX-2](scene.md#scx-2--front-garden-edge-height-requirement-contradicts-the-palette-and-its-own-test)) |
| scene/interior-dressing | no | 12 requirement rows, 4 scenarios, and no data model ([SCX-4](scene.md#scx-4--acceptance-covers-21-scenarios-for-67-requirements-named-requirements-have-none)) |
| scene/vegetation | no | a fixed `1.8 m` passage rule contradicts the narrow-access scenes ([SCX-3](scene.md#scx-3--vegetation-requires-18-m-of-passage-width-that-the-scene-intentionally-does-not-have)) |
| scene/imported-assets | no | the last requirement row renders as a table header, and the collision value is misspelled ([SCX-11](scene.md#scx-11--imported-assets-requirements-render-the-last-row-as-a-table-header), [SCX-12](scene.md#scx-12--the-collision-enum-is-spelled-three-ways-and-the-requirement-uses-a-name-that-does-not-exist)) |

## What the table shows

1. **No feature traces a test to a requirement id by default.** Seven features
   (job-records, policy-qualification, cleaning, navigation, window-order,
   control-loop, hardware-definition) name an id in none of their test headings.
   The whole-tree count is 16 of 91 headings ([X-4](../areas/cross-cutting.md#x-4--the-test-contract-names-a-requirement-id-in-16-of-91-headings)).
2. **The scene features are the widest gap between requirement and acceptance.**
   The ten features hold 139 requirement rows and 43 acceptance scenarios, and
   four of them (`imported-assets`, `front-garden`, `glazing`, `openings`) carry
   more than three rows per scenario. None has a `verification.md` or a
   `scripts/verification/` entry point; `testing.md` is partly a manual render
   review, which is the defect [SCX-6](scene.md#scx-6--most-testingmd-sections-are-manual-render-reviews-not-the-ci-tests-the-file-is-defined-to-hold).
3. **Two ledger-bearing features have no decision of their own.**
   `policy-qualification` has 0 `###` ADR entries but 6 open questions in the
   same file, and 8 ledger rows; `job-records` has 2 entries, one of which is
   about prediction origin rather than the record. A feature with no decision
   and no acceptance test is a directory, not a feature under the nesting test.
4. **Three policy features have no owner-action row at all** (navigation,
   window-order, control-loop). Their blockers live in the epic ledger or in the
   review findings instead, so a reader of the feature cannot see that the
   motion-backed acceptance has never run.
5. **Optional files are sparse and mostly unremarked.** No scene feature has a
   `verification.md`, and the scene ledger turns that into a rule
   (`simulation/scene/todo.md:7`: "A scene feature has no `verification.md`"),
   which contradicts the acceptance-by-run requirement for a feature that a
   person can see. The conventions already leave this open
   (`docs-conventions.md` open question: is `behaviour.md` part of the set?).

## The unbuilt set, in one place

The same features appear in every area: the model-backed policy, the counted
job attempt and its report, the articulated robot, the MuJoCo backend, and
scene content. `docs/development-context.md` already says most of this; the
audit adds that four of those gaps are also claimed as built in the same
document or in a feature's "What is proven": counted job attempts
([ROOT-3](../areas/root.md#root-3--development-context-claims-counted-job-attempts-are-built-the-ledgers-say-they-have-no-producer)),
the job-record `counted` field ([EVAL-6](evaluation.md#eval-6--the-job-records-counting-fields-are-contradictory-and-attempt_id-is-untracked)),
the sealed-run separator ([EVAL-11](evaluation.md#eval-11--the-sealed-split-test-proves-a-default-flag-not-a-computed-separator)),
and the stability input freshness ([RT-9](runtime.md#rt-9--two-documents-state-different-safety-input-freshness-rules)).
