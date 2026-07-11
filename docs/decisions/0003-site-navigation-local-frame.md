# 0003: Use a Local XY Metre Frame for Site Navigation

Status: Accepted
Date: 2026-07-11
Owner: Maksym Riabov
Related requirements: MOB-008, MOB-014, MOB-015
Related architecture: [Robot Runtime Architecture](../software/robot-runtime/architecture.md#73-semantic-site-boundary)
Related pull requests: M7 `feature/p0-site-navigation`

## Context

M7 must validate site-boundary geometry, no-go geometry, localization, window
approach poses, and proposed trajectories outside Genesis. Simulator body
indexes and a simulator-specific world frame cannot become policy contracts,
while global GNSS does not provide sufficiently trustworthy boundary detail near
residential properties.

## Decision Drivers

- Preserve simulator-neutral deterministic enforcement.
- Make every geometry evaluation auditable and unambiguous.
- Allow oracle, replay, reconstruction, and future model providers to use one
  bounded contract.

## Considered Options

### Option 1: Genesis world coordinates

Use Genesis body positions and local indexes directly in policy. This would
reduce initial adapter work but violates the simulator boundary and cannot be
reused by replay or physical providers.

### Option 2: Global GNSS coordinates

Use a global geodetic datum for all site geometry. This is useful for later map
integration but is not reliable enough as the only P0 boundary source and adds
unneeded datum and projection choices.

### Option 3: Named local planar site frame

Use a right-handed local XY frame measured in metres. The provider owns the
origin and alignment, while every contract carries a stable `frame_id` and the
gate rejects mismatches. This keeps P0 geometry compact and simulator-neutral.

## Decision

Select Option 3. `Point2D` values represent metres in a named, right-handed
local planar site frame. A `SiteGeometry`, `LocalizationEstimate`, and
`WindowApproachPose` must share `frame_id` for one gate evaluation. `Trajectory2D`
contains the explicit local start and target points. The gate never transforms,
infers, or silently remaps frames.

## Consequences

### Positive

- Exact polygon/segment enforcement has no Genesis dependency.
- Oracle and future semantic-reconstruction providers share the same contract.
- Frame mismatches fail closed before a drive command reaches the runtime.

### Negative Or Cost

- Each provider must establish and maintain a consistent local frame.
- Genesis and later physical adapters need explicit mapping into that frame.

### Follow-Up Work

- M8 providers must include the same frame identifier with reconstructed output.
- A later physical-localization decision may define site-map persistence or a
  global datum, without changing M7 enforcement semantics.

## Validation And Revisit Trigger

The M7 acceptance tests reject a mismatched frame and validate all trajectory
segments against the named local-frame polygons. Revisit if measured
reconstruction/localization requires a non-planar or multi-frame representation
within one safety evaluation.
