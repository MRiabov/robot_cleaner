# Hardware definition todo

The owner actions owned here. Part of [the todo index](../../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| MuJoCo mechanism proof | Prove the robot on MuJoCo, where the mechanism results now come from: geometry review, wheel drive, mast articulation, mast compliance against the `0.1127 m` analytic reference, the brush as one bounded compliant contact volume, and runtime binding. The brush measurement settles tuft array against flexible body. ([hardware ADR 09](../../hardware/ADR.md#09-the-robots-mechanism-proof-comes-from-the-p0-backend)) | The motion-backed reruns |
| P1: skid-steer wheel appearance | Keep the front wheels visually fixed like the product skid steer while the simulated drive uses passive casters. The caster swing, the `0.63 m` front track, and the rounded tread contact are simulation provisions, not a product mechanism claim. | The mechanism review |
| The bed's arc span | The `130` degree span and the `0.36 m` width are read from the head's size, not measured on the brush. Measure the real bed and replace them; the engaged band follows from the tip radius alone. ([hardware ADR 12](../../hardware/ADR.md#12-the-brush-tips-lie-on-a-convex-bed-not-a-flat-face)) | The brush-contact case |
| The measured inertia table | The `5.0` to `64.4 kg·m²` figures are measured on the built mechanism at three elevations and four strokes. Write the table beside the articulation parameters so a gain or force-ceiling change is checked against it. | The articulation acceptance |
