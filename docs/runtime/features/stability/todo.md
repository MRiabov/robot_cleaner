# Stability todo

The owner actions owned here. Part of [the todo index](../../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| The stability refusal event | Write the margin, the limiting support edge, and the parameter revision beside the stability refusal event, so a person can recompute the refusal from the episode trace. | The safety review |
| The stability maximum | `_maximum_safe` takes the largest passing sample rather than the largest contiguous one, and the elevation margin is not monotone by the gate's own calculation. Compute the contiguous safe interval and refuse above it. (hardware review, documents and code) | Stability policy qualification |
| The mast stability interlock | The manual mast path can extend and lower the mast until the machine tips. `ManualDriveLoop._safety_inputs` clamps the measured support loads with `max(load, 60.0)`, so the `50 N` minimum cannot fail, and `RuntimeSafetyGate.authorize_mast` never runs the support-polygon and overturning evaluator. Pass the measured loads and put `StabilityEvaluator` in the mast refusal path, so a refusal names the limiting support edge and its margin. | The safety review |
| The per-edge gate | The evaluator still uses `minimum_margin_nm`; [hardware ADR 13](../../../hardware/ADR.md#13-the-stability-gate-is-a-tipping-margin-per-support-edge) is the per-edge `a = g·d/h` margin. Implement it, report the limiting edge, and re-derive the stroke curve from it. | The working position; the stroke curve |
| The cleaning support-load clamp | `WindowCleaningExecutor` and the single-pane path also pass `max(load, 60.0)` into `SafetyInputs`, so the `50 N` minimum cannot fail in the cleaning path either. Pass the measured loads. | The safety review; cleaning acceptance |
| The brush reaction and base drift | Measure the base drift while the brush is in contact at the working elevation, and decide whether the gate needs a dynamic brush term. | The safety review; the station plan |
