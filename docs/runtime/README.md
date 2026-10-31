# Runtime

The runtime owns whether and how an
[actuator command](../glossary.md#actuator-command) runs. It keeps the
[workflow state](../glossary.md#workflow-state) and the
[physical mode](../glossary.md#physical-mode) as two separate dimensions, checks
every actuator command against a current
[runtime state snapshot](../glossary.md#runtime-state-snapshot) before an
adapter sees it, refuses with a
[command rejection reason](../glossary.md#command-rejection-reason) and a
record, runs the fixed-rate mechanism and safety loop, and hands the policy a
[policy observation](../glossary.md#policy-observation) that never carries the
exact simulated pose.

It does not decide what to clean or where to drive next. A policy proposal is
an input; the runtime decides only whether it may move the machine.

## Closes when

No [counted job attempt](../glossary.md#counted-job-attempts) in the sealed
[qualification](../glossary.md#qualification), at the P0 tier and every higher
tier, fails because of the runtime: no safety violation, no runtime fault, and
no actuator command accepted that should have been rejected.

## Read next

- [Architecture](architecture.md): the two dimensions, the actuator command
  lifecycle, the authority order, the two rates, and the adapter port.
- [Safety review](safety-review.md): what a refusal records and how a person
  reads one.
- [Features](features/README.md): command authorization, control loop, and
  stability.
- [Experiments](experiments/README.md): the loop cadence and what it costs.
- [Decisions](ADR.md)
