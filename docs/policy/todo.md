# Policy todo

The owner actions owned here. Part of [the todo index](../todo/README.md).

| Item | Owner action | Blocks |
| --- | --- | --- |
| Prediction request probes | Validate [policy ADR 01](ADR.md#01-prediction-requests-share-one-envelope-and-one-typed-task) against real model-backed origins: input history length, input media, task variants, latency, and output limits. Revise the entry if an origin cannot use detached input or a task needs unrelated optional fields. | The prediction request contract |
| The data-adequacy audit over real samples | Replace the hand-written empty catalogue with a scan that builds samples by seed or an exhaustive condition grid, filters to the consumer's set, and fails `SOURCE_UNVERIFIABLE`. (review `POL-1`) | The model-backed probe programme |
