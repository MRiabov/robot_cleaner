# 0007: M8 Runtime GLB And OpenUSD Axis Boundary

Status: Accepted
Date: 2026-07-14
Owner: Maksym Riabov
Related requirements: PRD `ENV-005`, `ENV-009`, `ENV-010`
Related architecture: [Simulation architecture](../software/simulation/architecture.md), [Decision 0005](0005-m8-cc0-asset-sourcing-and-distribution.md)

## Context

Common authored glTF/GLB vegetation uses the glTF Y-up convention.  Genesis
materializes such a runtime GLB using that convention.  OpenUSD scene geometry
and all neutral M8 spatial contracts use Z-up.  Applying a Y-to-Z rotation to a
GLB before passing it to Genesis caused Genesis to apply the convention again,
which produced incorrectly oriented asset review renders.

## Decision

The source `up_axis` is recorded and may be `Y` or `Z` for metre-based assets.
The prepared runtime GLB preserves the source coordinates and is the only mesh
Genesis loads.  The derived USD asset layer is a separate Z-up copy; its bounds
and the `PreparedRuntimeAsset` spatial facts are therefore in site coordinates.
No code may infer the runtime-GLB coordinate values from site bounds.

An authored source may contain several mesh/material components. Preparation
decimates every component independently, preserves its base-colour texture and
UVs in the exact runtime GLB, and derives one USD mesh/material binding per
component. It must never combine a multi-material source and silently retain
only one component's texture. Visual review materializes these assets as
Kinematic entities; rigid collision evidence remains a separate explicit tier.

The preparation test must prove both sides: a Y-up source remains Y-up in the
runtime GLB and is Z-up in the derived USD mesh.  A changed preparation revision
invalidates earlier visual review digests for that asset.

## Consequences

- Authored glTF vegetation can enter the reviewed M8 pipeline without a
  procedural substitute or a misleading baked rotation.
- Genesis runtime review remains an actual render of the exact prepared GLB;
  the compiled USD side remains coherent with M8's Z-up spatial rules.
- Each imported asset still requires its complete Genesis portfolio and an
  independent review.  This decision does not accept existing asset attempts.
