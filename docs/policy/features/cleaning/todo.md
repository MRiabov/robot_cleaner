# Cleaning todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The runoff strip in counted pane coverage | Treat the lowest `0.25 m` as best-effort in the job specification and in the counted pane coverage: required when the pose allows, excused when it does not, and recorded either way. | Cleaning acceptance; the counted job attempts |
| The second-pass box | Implement the bounded re-clean box of CLN-008 and its refusal cases. It is required behaviour with a planned test and no implementation. | Cleaning acceptance |
| The fake safety gate yaw | `FakeCleaningSafetyGate.maximum_yaw_rad` is `3.14` against the machine's `±1.57`, so the fake is more permissive than the machine. Take the limit from the parameter set. | Test fidelity |
| Cleaning policy carried from July 2026 | Port the simulator-neutral part of `archive/2026-07/pr-233-m5-ground-floor` when pane cleaning resumes on MuJoCo: `policy/features/cleaning/base_standoff.py`, `mounted_clearance.py`, `window_coverage.py`, and the cleaning contracts. Add the reach-feasibility gate that no attempt contained, so an unreachable window is refused instead of swept. ([July 2026 triage](../../../../plans/oct-29/abandoned-pr-triage-2026-07.md)) | Pane cleaning acceptance on MuJoCo |
