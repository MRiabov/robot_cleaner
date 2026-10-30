# Navigation decisions

Numbered decisions owned by the navigation feature. The entry format is in [the
docs conventions](../../../docs-conventions.md#decisions).

### 01. Job site geometry uses the job site frame

**Decided:** `Point2D` values are metres in the job site frame: a right-handed
plane whose origin and alignment are chosen by whoever produces the geometry.
`SiteGeometry`, `LocalizationEstimate`, and `WindowApproachPose` carry one
shared `frame_id` for a single navigation check, and `Trajectory2D` carries its
start and target points in that frame. The check never transforms, infers, or
silently remaps a frame; a mismatch rejects the trajectory.

**Why:** polygon and segment checks then need no simulator, and every source of
job site geometry, from oracle truth to a later estimated map, uses the same
frame record.

**Rejected:** simulator world coordinates, which leak backend indices into
policy; global GNSS coordinates, which are not precise enough near residential
property lines to be the only source.

2026-07-11
