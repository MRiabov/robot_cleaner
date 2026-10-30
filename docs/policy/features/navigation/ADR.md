# Navigation decisions

Numbered decisions owned by the navigation feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 0001. Job site geometry is in a named local XY metre frame

**Decided:** `Point2D` values are metres in a named right-handed local planar
job site frame. The job site geometry, the localization estimate, and the window
approach pose share one `frame_id` for each check, and `Trajectory2D` carries
explicit local start and target points. The navigation check never transforms,
infers, or remaps a frame; a mismatch rejects the trajectory.

**Why:** polygon and segment checks need no simulator, and every source of job
site geometry, from oracle truth to a later estimated map, uses the same frame
record.

**Rejected:** simulator world coordinates, which leak backend indices into
policy; global GNSS coordinates, which are not precise enough near residential
property lines to be the only source.

2026-07-11
