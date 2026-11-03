# Command authorization todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The freshness-bound reason code | Return `WATCHDOG_EXPIRED` from the actuator-command check, or change the glossary and the check to the reason it actually logs. The check currently logs `runtime.watchdog_timeout` with `timeout_s` and no reason code. | The safety review |
| Uncovered refusal reasons | Add tests for `DRIVE_PRECONDITION_FAILED`, `MAST_PRECONDITION_FAILED`, and `SEQUENCE_OUT_OF_ORDER`. | The command-authorization check |
| The actuator-command sequence per operator | One `last_accepted_sequence_id` serves every operator, so a local override is refused after a remote actuator command reached a higher number. Keep one counter per `CommandAuthority` and check the active operator's next actuator command against its own. (review `RT-2`) | Local override and recovery |
| The outrigger retraction precondition | [Hardware ADR 14](../../../hardware/ADR.md#14-a-deployed-outrigger-locks-and-carries-its-own-load) refuses outrigger retraction while the mast is not parked; the mast precondition checks deployment for mast actuator commands but not mast-parked for retraction. Add the retraction precondition and a refusal test. | The safety review; the outrigger lock |
