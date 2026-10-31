# Control loop todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The keepalive owner | The keepalive is set only by an accepted command, so a persistent target dies after `0.5 s` unless the policy resends, which the no-resend rule forbids. Refresh it in the mechanism loop while the target is non-zero, or replace it with command age. (review `RT-6`) | Persistent targets; communication loss |
