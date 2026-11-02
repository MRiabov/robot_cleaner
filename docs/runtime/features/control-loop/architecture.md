# Control loop architecture

## Context

The loop is where the runtime meets simulation time. The simulator backend owns
reset, stepping, and the clock; the runtime only reads
`SimulationClock.now_s` and never advances time itself. That keeps one clock in
the system, and it means a loop iteration is bounded by the backend's step, not
by anything the runtime schedules in wall time.

One iteration reads the machine, decides, applies what changed, and leaves a
runtime event. In the measured backend the cost is dominated by the
mechanism-state transfer from the simulator to the process, which is why the
loop has two rates and why the elastic-mast diagnostic — the most expensive read
— is the read that runs slower.

## Flow

One iteration, at the fixed mechanism rate:

1. The backend applies the actuator targets accepted in the previous iteration
   and advances physics by one timestep.
2. The adapter returns one `SimulationObservation`: measured joint positions,
   chassis velocity, contact flags, and the fault list, addressed by semantic
   identifier. Nothing in it is a simulator index — those stay inside the
   adapter. A binding test asserts that no exact chassis transform and no job
   specification reach the policy.
3. The loop builds one `RuntimeObservation` for the step. It carries the
   monotonic revision, the simulation time, the workflow state, the physical
   mode, and whether the emergency stop is active. The same runtime state
   snapshot answers the safety check, the runtime event, and the policy
   observation identity, so those three cannot disagree about which step they
   describe.
4. The loop reconciles safety from that snapshot and the current `SafetyInputs`.
   An expired safety input, an expired keepalive, and an adapter rejection take
   the same halt path a pause takes, and the halt happens before any new target
   is applied.
5. The loop applies only changed targets. A persistent wheel or mast target that
   did not change is not resent, because resending it costs a write and adds no
   information.
6. On a step where the policy is invoked, the adapter's policy observation
   binding produces one `PolicyObservation` from the same sample. Every channel
   is either `AVAILABLE` with a reference and a timestamp, or one of `MISSING`,
   `OCCLUDED`, `UNSUPPORTED`, `STALE`, or `FAILED` with no value; a failed
   channel also carries an `ObservationChannelReason`.
7. Events, telemetry, diagnostics, and the episode trace are written after the
   step, at simulation time. They never decide what the step does.

The rates:

| Rate | Applies to | Why |
| --- | --- | --- |
| The mechanism rate, 100 Hz in the residential scene | physics, controller target preparation, the safety reconciliation that reads the measured mechanism values, and the policy's fast path | every actuator command and every mechanism safety decision sees the current step |
| Slower and event-driven | the policy's slow decision path, the job workflow, telemetry, and the episode trace | none of them may delay the mechanism path |

A decision is a chunk of steps, not one step. The slow path produces the chunk;
the fast path turns it into a reference every mechanism tick, interpolating and
smoothing between its steps, and it never waits for the next decision before
tracking the one it holds. A step is where the measurement happens, not the
control: the reference is sent as a target on every tick, and the head is held
still only where a bounded result has to be taken. The chunk and the cadence it
is measured at are the
[policy architecture](../../../policy/architecture.md#fast-responsibility)'s.

The simulator-only elastic-mast diagnostic follows the run's execution profile:
sampled below the mechanism rate in `development`, at it in `production`. The
profile table, the presentation rate, and what may run inside a step are
[simulation timing](../../../simulation/simulation-loop/timing.md)'s. What this
feature requires from it is that the profile is selected explicitly and never
inferred from an ambient variable, so a policy qualification run cannot silently
inherit the development cadence.

## Failure behaviour

- **A stale sample stops the step's motion.** A safety input older than 0.5 s,
  or one dated after the snapshot, halts and pauses before any new target is
  applied.
- **A missing channel is named, never filled.** The policy receives the channel
  state and, for a failure, the reason code. The loop does not substitute a
  previous frame, a default calibration, or a guessed value.
- **A desynchronised frame is refused.** When an available channel's timestamp
  differs from the policy observation's simulation time, or the localization
  frame differs from the calibration's job site frame, the binding refuses to
  produce the policy observation rather than emitting a frame nobody can align.
- **Wall time decides nothing.** A slow host produces fewer steps in a wall
  second, not a different result. Pacing a viewer or sleeping between steps
  cannot change which actuator command the runtime accepts.
- **A slower diagnostic cannot hide a fault.** The development profile samples
  the elastic-mast diagnostic below the mechanism rate, and a fault is confirmed
  from simulated duration rather than from a count of samples, so the gap is a
  bounded delay rather than a missed condition.
