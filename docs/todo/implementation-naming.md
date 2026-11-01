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
| Milestone-coded paths | Rename the non-Python paths that still encode a milestone — `src/robot_cleaner/simulation/hardware_definition/p0_robot.urdf`, `tests/fixtures/m10/`, scene id `"p1-fixture"`, and job id `"p0.multi-window-demo"` — once the rename map carries a `path` row for each. The CLI subcommands need no rename: they are deleted with the console script ([general architecture ADR 08](../general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)). | A milestone-free tree |
| Whole-name compound keeps | Done in the naming sweep: the 550 `keep` rows that cited the whole-name rule are re-decided — 175 carry the rename this sweep applied, 266 keep a permitted phrase, 277 carry no banned segment at all, and 6 are a library's name — and the ratchet fell from 3,077 findings to 43. ([general architecture ADR 07](../general-architecture/ADR.md#07-a-banned-word-matches-every-segment-of-a-name)) | A vocabulary that outlives its delivery order |
| Path segments | Rename the directory and module names the code scan still reports as a banned segment: the settings directory (20 findings), the policy-qualification script directory and its test tier (4), the generated-scene test tier (2), the hardware research structure directory (3), and the package-layout check module (1). The settings directory is decided by the parallel path change; the composition-root package went with the console script ([general architecture ADR 08](../general-architecture/ADR.md#08-the-composition-root-package-and-the-console-script-are-deleted)); the rest move with their importers and the documents that name them. | A tree whose paths are the glossary's words |
| Pinned derivation salts | The scene generator salts three seeds with a string that contains a banned word — `m8-o5-boundary-height`, `facade-finish`, `m8-site-topology` (3 findings). The salt is a recorded input: renaming it re-rolls every generated scene at that seed, which the 25 scene contracts that read them pin. Rename one only together with a derivation revision and the regenerated scenes. | Scene content that survives a rename |
