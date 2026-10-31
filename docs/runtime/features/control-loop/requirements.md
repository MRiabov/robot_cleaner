# Control loop requirements

## Outcome

The machine advances at a fixed mechanism rate, every step has one runtime state
snapshot that the safety check and the runtime event both read, and the policy
receives one policy observation per invocation that names every channel it could
not use.

## Requirements

| # | Requirement | Product requirement |
| --- | --- | --- |
| 1 | Physics and controller target preparation run on every step at the mechanism rate, and the safety reconciliation that reads the measured mechanism values runs on every step except the elastic-mast diagnostic. | — |
| 2 | One `RuntimeObservation` is built per step and reused by the safety check, the runtime event, and the policy observation identity. | — |
| 3 | A safety input is current for 0.5 s of simulation time; an older or future-dated one halts and pauses before a new target is applied. | AUT-002 |
| 4 | The simulator-only elastic-mast diagnostic follows the run's execution profile, and the profile is selected explicitly rather than from an ambient variable. | — |
| 5 | Only changed actuator targets are applied; an unchanged persistent target is not resent. | — |
| 6 | A `PolicyObservation` carries no exact chassis transform, no spawn truth, and no job specification. | CLN-005 |
| 7 | Every policy observation channel is `AVAILABLE` with a reference and a timestamp, or unavailable with its channel state and, when failed, a reason code. | AUT-006 |
| 8 | Channels available in one policy observation share its simulation timestamp, and the localization estimate is expressed in the calibration's job site frame. | — |
| 9 | Wall-clock time never decides a simulation result, a policy decision, or a refusal. | — |
| 10 | Every runtime event carries the simulation time of the step it describes. | LOG-001 |

## Acceptance

### Development steps keep two separate rates

- Given the `development` profile and a 0.01-second timestep.
- When 100 steps run.
- Then physics and controller preparation ran 100 times, and the elastic-mast
  diagnostic was transferred and reconciled exactly 10 times.

### Production samples the diagnostic on every step

- Given the `production` profile and the same timestep.
- When 100 steps run.
- Then the diagnostic was transferred and reconciled 100 times.

### A missing channel is named in the policy observation

- Given a capture in which the depth channel failed with a capture timeout.
- When the binding produces the policy observation.
- Then the depth channel is `FAILED` with `OBS_CAPTURE_TIMEOUT` and no
  reference, and the other channels are unaffected.

### A desynchronised frame is refused

- Given a capture whose available colour channel was taken at a different
  simulation time than the policy observation.
- When the binding runs.
- Then it refuses to produce the policy observation and the policy receives
  nothing, rather than a frame it cannot align. A binding that dropped the
  channel instead would leave the policy believing it saw the current step.

### Job specification in a policy observation is refused

- Given a policy observation built for a scene with a known target pane.
- When the exact simulated pose or the target's oracle truth is added to it.
- Then the data model refuses the data.

## Out of scope

- The rates themselves, the profile table, and what may run inside a step. Those
  are [simulation timing](../../../simulation/simulation-loop/timing.md)'s.
- The policy invocation rate. The policy epic owns when the policy runs; this
  feature guarantees the policy observation for the step it is handed.
- Rendering and presentation cadence, which the simulation epic owns. A viewer
  frame cannot change which step the runtime accepts.
- Persisting the policy observation. The episode trace is the evaluation
  epic's.
