# Architecture Decision Records

Use decision records for consequential choices that affect multiple components or later milestones, including contracts, coordinate frames, persisted formats, numerical conventions, major dependencies, deployment boundaries, and simulator/model integration.

Do not create a decision record for ordinary local implementation choices that are adequately expressed by code and tests.

## Workflow

1. Copy [the template](./template.md) to `NNNN-short-decision-slug.md`.
2. Use the next available four-digit number, beginning with `0001`.
3. Set the status to `Proposed` while the decision is under review.
4. Record the selected outcome and change the status to `Accepted` when approved.
5. Do not rewrite accepted history to hide a later change. Add a new record and mark the old record `Superseded by NNNN`.
6. Link the decision from the owning architecture document and affected pull requests.

Decision records describe why a consequential choice was made. Canonical architecture documents continue to describe the current system.

Current developer-compute decisions include [0012: Unified OVH And Hetzner
Developer Compute](0012-unified-developer-compute-provider.md) and the stacked
[0013: Experimental Salad Native-Queue Developer
Compute](0013-experimental-salad-developer-compute.md).
