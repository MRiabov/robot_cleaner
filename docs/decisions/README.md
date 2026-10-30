# Architecture Decision Records

Use decision records for consequential choices that affect multiple components
or later milestones, including contracts, coordinate frames, persisted formats,
numerical conventions, major dependencies, deployment boundaries, and
simulator/model integration.

Do not create a decision record for ordinary local implementation choices that
are adequately expressed by code and tests.

## Workflow

1. Copy [the template](./template.md) to `NNNN-short-decision-slug.md`.
2. Use the next available four-digit number, beginning with `0001`.
3. Set the status to `Proposed` while the decision is under review.
4. Record the selected outcome and change the status to `Accepted` when
   approved.
5. Do not rewrite accepted history to hide a later change. Add a new record and
   mark the old record `Superseded by NNNN`.
6. Link the decision from the owning architecture document and affected pull
   requests.

Decision records describe why a consequential choice was made. Canonical
architecture documents continue to describe the current system.

The proposed developer-compute decision is [0015: GitHub-Scheduled Salad
Compute](0015-github-scheduled-salad-compute.md). It supersedes ADR 0013 only
after its live acceptance gates pass.

The static-rendering transfer in
[0016: Blender Offline Rendering Authority](0016-blender-offline-rendering-authority.md)
was proposed and **rejected**. [0019](0019-blender-optional-renderer.md) keeps
the renderer-neutral lifecycle and makes Blender one optional implementation.

[0018: Replace Genesis With MuJoCo As The P0 Simulation
Backend](0018-mujoco-simulation-backend.md) is accepted. It partially supersedes
0001, 0006, and 0009: their model choices stand, while their Genesis-specific
mechanisms move to MuJoCo. Genesis is frozen and is removed after the MuJoCo
migration reaches M5/M7 rerun parity.

[0020: Keep The R2 Development Asset Store; CI Uses GitHub Caches](0020-r2-development-asset-store.md)
is accepted. It keeps the asset store and deletes only its CI transport.
