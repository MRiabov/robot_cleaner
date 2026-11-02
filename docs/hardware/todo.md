# Hardware todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Mast elevation and stroke limits | Bind the stability gate to the mast tilt and the working band: rename the elevation field to tilt, add the lower elevation bound, set the extension maximum to `5 m`, and enforce the stroke limit at each angle. Add the structural stop at each end and re-limit the joint travel to `0.18` to `1.047 rad` (`30` to `80` degrees above the ground), set the mobility pose to `0.26 rad` (`75` degrees), and rerun the robot geometry and motion review, because a description change invalidates the earlier one. ([hardware ADR 07](ADR.md#07-the-working-elevation-band-is-30-to-80-degrees-above-the-ground), [08](ADR.md#08-full-stroke-is-available-only-at-the-top-of-the-band), [15](ADR.md#15-the-elevation-stop-is-structural-at-each-end-of-the-band)) | Cleaning and stability policy qualification; the robot review |
| The wind scenario pair | Replace the `20 N` nominal and `340 N` unsafe cases in `config/stability/p0-review-scenarios-v1.json` with the stated envelope: `6 m/s` mean and `9 m/s` gust at full extension, a reduced-reach `6` to `10 m/s` band, refusal above `10 m/s`, and a `12/18 m/s` unsafe case. ([hardware ADR 10](ADR.md#10-the-wind-envelope-is-stated-and-reach-trades-against-it)) | Stability policy qualification |
| The simulated mass and centre of mass | `config/stability/p0-feasibility-v1.json` holds `10 kg` at `0.2 m` while the URDF sums to `22.56 kg` and the study is `21.8 kg` at `83` to `89 mm`. Set one mass and one centre of mass, taken from the study, once the mass question in [the decisions](ADR.md#open-questions) is answered. (review `HW-2`) | Stability verdicts; the wind envelope |
