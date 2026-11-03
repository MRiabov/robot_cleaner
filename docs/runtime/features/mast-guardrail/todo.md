# Mast guardrail todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The obstruction exception | A tree in front of a window can block the only safe escape or make the window unworkable. Decide whether the workability decision refuses the window and how the machine retreats when every escape passes through an obstruction. The mast guardrail never chooses to tolerate a contact. | The workability decision; the retreat path |
| The off-simulator scene object map | Decide where the non-target scene objects come from off the simulator (a stored job site map or a sensor), how fresh they are, and what `UNKNOWN` does. The simulator's scene is the complete set; the real machine has no map yet. | `AUT-010` off the simulator; the mast guardrail keep-out check's off-simulator case |
| The touch-probe signature | Characterize the head inertial unit's first-contact transient against approach speed, contact face, and preload; measure the depth error; decide whether the head unit alone or a brush-mounted unit is needed. The probe is a depth assist, not a force channel. | The second-floor pane-depth estimate; `MG-016` |
| The P2 press measurement | Measure the real brush stiffness (force per metre of compression) and the force that risks the glass, seal, or frame, and replace the `PROVISIONAL` `10 N`/`20 N` pair. The published guidance gives a cleaning rule, not a glass-fracture force. Also choose the commodity 3-axis contact sensor for the brush mount: stiffness, sealing, calibration, weight, and the tip-mass effect on the mast description. | `ARM-014`; the `MEASURED` status of `MastGuardrailParameters`; the real-machine press channel |
