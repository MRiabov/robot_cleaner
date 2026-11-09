# Cleaning todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The runoff strip in counted pane coverage | Treat the lowest `0.25 m` as best-effort in the job specification and in the counted pane coverage: required when the pose allows, excused when it does not, and recorded either way. | Cleaning acceptance; the counted job attempts |
| The plastic bottom rail below the reachable floor | Decide the working position or the elevation lower stop that lets the bottom rail be seated, or accept it as best-effort and amend the frame acceptance. At seed `801` the rail lane is at `-0.055 m` against a reachable floor of `0.262 m`, so no bottom-rail stroke is planned. | Frame acceptance; `frame_pass_complete` |
| The second-pass box | Implement the bounded re-clean box of CLN-008 and its refusal cases. It is required behaviour with a planned test and no implementation. | Cleaning acceptance |
| The fake safety gate yaw | `FakeCleaningSafetyGate.maximum_yaw_rad` is `3.14` against the machine's `±1.57`, so the fake is more permissive than the machine. Take the limit from the parameter set. | Test fidelity |
