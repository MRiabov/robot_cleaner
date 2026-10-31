# Hardware todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Mast elevation and stroke limits | Bind the stability gate to the mast tilt and the working band: rename the elevation field to tilt, add the lower elevation bound, set the extension maximum to `5 m`, and enforce the stroke limit at each angle. Re-limit the joint travel to `30` to `90` degrees above the ground and rerun the robot geometry and motion review, because a description change invalidates the earlier one. ([hardware ADR 07](ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground), [08](ADR.md#08-full-stroke-is-available-only-at-the-top-of-the-band)) | Cleaning and stability qualification; the robot review |
| The brush swivel | Give the head a passive swivel so its face stays on the glass across the `30` to `80` degree band, and record the retained angle tolerance. A fixed mounting covers about `20` degrees, so the current rigid head works only near the top of the band. ([hardware ADR 07](ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground)) | Cleaning acceptance; the mast architecture decision |
| The dry chassis mass | Decide what meets PHY-001. The packaging study reaches `21.8 kg` dry against a sub-`10 kg` target: removable tank, cartridge exchange, less reserve water, a heavier base with defined handling, lower power, or different actuators. | The bench prototype |
| The mast extension architecture | Choose among the four complete extension cases, starting from a stage-by-stage mass breakdown of the quoted `5 kg` mast and the `8 kg` case. | The bench prototype |
| The brush pose limits | Preregister the error, latency, age, stopping, and fault-detection limits for brush pose sensing before the marker experiment. | The brush pose experiment |
| The wind scenario pair | Replace the `20 N` nominal and `340 N` unsafe cases in `config/stability/p0-review-scenarios-v1.json` with the stated envelope: `6 m/s` mean and `9 m/s` gust at full extension, a reduced-reach `6` to `10 m/s` band, refusal above `10 m/s`, and a `12/18 m/s` unsafe case. ([hardware ADR 10](ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)) | Stability qualification |
| The simulated mass and centre of mass | `config/stability/p0-feasibility-v1.json` holds `10 kg` at `0.2 m` while the URDF sums to `22.56 kg` and the study is `21.8 kg` at `83` to `89 mm`. Set one mass and one centre of mass, taken from the study. (review `HW-2`) | Stability verdicts; the wind envelope |
