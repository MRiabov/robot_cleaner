# Implementation naming

Debt that no single feature, epic, or area owns: names in the implementation
tree that still carry a delivery milestone instead of the capability they hold.
Part of [the todo index](README.md).

This is not a documentation rule. The glossary's `## Don't say` table already
binds identifiers and paths through the rename track, and
`scripts/development/checks/folder_structure/check_package_layout.py` already
refuses a Python filename that encodes a milestone. What remains is the rest
of the vocabulary, and it cannot be renamed in one pass because part of it is a
stored contract.

| Item | Owner action | Blocks |
| --- | --- | --- |
| Milestone-coded symbols | Rename the classes and constants that name a delivery milestone instead of their capability — `M8EvaluationExitCode`, `M8SuiteResult`, `M8ExecutionStage`, `M4CleaningSafetyGate`, and the rest of the group — through the rename track's symbol tier, with the glossary entry that replaces each one. No stored data changes. | A vocabulary that outlives its delivery order |
| Milestone-coded stored values | Rename the reason codes, exit-code strings, and revision strings that are written into recorded results — `"M8_RUNTIME_..."`, `"M8_INCOMPLETE"`, `"m9-training-truth-v1"`, `"m9-policy-observation-v2"`, `"m10-evid1-v2"`, `"m3-r4-pbd-brush-v1"` — as `serialized` rows of the rename map, with the clean break and no aliases that [the code restructure plan](../../plans/oct-29/code-restructure.plan.md) already decided, and every fixture and derivation revision regenerated. | A stable reason-code vocabulary |
| Milestone-coded paths and invocation names | Rename the non-Python paths and the CLI subcommand names that still encode a milestone — `src/robot_cleaner/simulation/hardware_definition/p0_robot.urdf`, `tests/fixtures/m10/`, scene id `"p1-fixture"`, job id `"p0.multi-window-demo"`, and the `render-m8-*` and `check-m8-*` subcommands — once the rename map carries a `path` row for each. The CLI names are what a person types to run one, so they move in one commit with the documentation that invokes them. | A milestone-free tree |
| Whole-name compound keeps | Re-decide the 550 `keep` rows in `scripts/development/checks/folder_structure/move-map.json` that cite the whole-name rule: rename the bare segment, keep the row only when its segments form a permitted phrase, and lower the 3,077-finding ratchet as each file is cleaned. ([general architecture ADR 07](../general-architecture/ADR.md#07-a-banned-word-matches-every-segment-of-a-name)) | A vocabulary that outlives its delivery order |
