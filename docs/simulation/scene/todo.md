# Scene todo

The owner actions owned here. Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The scene test paths | Move the scene tests to the mirrored `tests/simulation/scene/features/<feature>/` paths. A scene feature has no `verification.md`, so it owns no `scripts/verification/` entry point; its manual acceptance is the recorded geometry review that `robot-cleaner evaluate-procedural-environments` closes. | The scene acceptance checks |
| The scene generator | Owner iteration: the ordinal-467 placement failure, a clean control that no seed can produce, panes selected from tags rather than `PaneSurface`, soiling fields no consumer reads, and ground slabs that float above the terrain instead of being regions of it. (reviews `SC-2`, `SC-3`, `SC-7`, `SC-8`) | Scene acceptance; the policy qualification corpus |
