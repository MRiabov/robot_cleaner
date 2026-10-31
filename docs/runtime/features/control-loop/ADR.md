# Control loop decisions

Numbered decisions owned by the control-loop feature. The entry format is in
[the docs conventions](../../../docs-conventions.md#decisions).

### 01. One fixed mechanism rate, and a declared rate for simulator-only diagnostics

**Decided:** physics, controller target preparation, and the safety check run on
every step at 100 Hz. The simulator-only elastic-mast diagnostic is transferred
and reconciled on 10 of every 100 steps in the `development` profile and on
every step in `production`. The profile is selected explicitly by the workflow
that runs the scene and is never inferred from an ambient variable. A fault is
confirmed from simulated duration, not from a count of samples.

**Why:** the measured cost is the mechanism-state transfer, about 44 ms of the
48 ms per simulated second, not the reconciliation. Sampling the diagnostic
slower removes that cost while every actuator command and every safety decision
still sees the current step, and a 10 Hz sample still bounds detection of a new
condition to 0.1 simulated seconds.

**Rejected:** lowering the physics or safety rate, which changes what the
runtime can see; and disabling the diagnostic in ordinary runs, which would
leave a fault unseen in every development run while the same code path carries
policy qualification.

2026-10-30

## Open questions

- The `100 Hz` mechanism rate
  ([01](#01-one-fixed-mechanism-rate-and-a-declared-rate-for-simulator-only-diagnostics))
  was chosen on Genesis. Does it stay on MuJoCo, or is it re-derived from the
  new step cost and the wheel control loop?
- An unchanged persistent target is not resent
  ([requirements](requirements.md)), and the keepalive is refreshed only by an
  accepted actuator command
  ([command authorization](../command-authorization/requirements.md)), so the
  target expires after `0.5 s` unless the policy resends it. Does the mechanism
  loop refresh the keepalive while the target is non-zero, or does freshness
  become the age of the actuator command that set the target? The answer changes
  both requirements.
