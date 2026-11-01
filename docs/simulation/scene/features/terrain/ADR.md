# Terrain decisions

Numbered decisions owned by the terrain feature. The entry format is in [the
docs conventions](../../../../docs-conventions.md#decisions).

### 01. The frontage run snaps to the terrain grid in the scene compiler

**Decided:** the run between the road datum and the house pad is rounded to a
whole multiple of the `0.25 m` terrain grid before any property-owner geometry
is generated, and the adjustment is written into the profile and the scene
digest. The adapter neither resizes the patch nor moves the house afterwards.

**Why:** a built-in terrain patch needs dimensions that are whole multiples of
its horizontal scale, and an adapter-side repair would move geometry after the
job specification and the review cameras had already been derived from it.

**Rejected:** letting the adapter round the patch and shift the house, which
makes the manifest describe a scene that was never built.

2026-10-30

### 02. Soft ground stays a semantic label on rigid terrain

**Decided:** grass, soil, gravel, and mud risk are `SurfaceMaterial` values and
support-confidence inputs on the rigid height map. The scene does not carry a
soft-body ground, and no custom ground physics is written.

**Why:** the pinned soft-body solvers cannot be paired with the height-field
terrain, so a soft body would be a second ground description. Conservative
support semantics keep the safety answer honest without a second owner.

**Rejected:** a localised soft-body composition per grass region, which adds a
solver, a second ground body, and a tuning parameter before any measurement
shows it changes a support decision.

2026-10-30

### 03. The scene declares which objects are regions of the height map

**Decided:** a scene object declares its terrain-region membership, and the
exporter, the physics builder, the loader, and the validator read it. A scene
object with a ground material that is neither a declared region nor an explicit
structure is refused. The three exporter-local terrain id sets are deleted.

**Why:** the exporter modules decided this with frozensets, and two builders
already disagreed: `garden.rear-ground` was a region of the one terrain on the
load path and a separate collidable slab on the interactive path. Under
[simulation ADR 07](../../../ADR.md#07-the-specification-is-the-physics-input-the-openusd-stage-is-the-render)
the specification is the physics input, so a fact the physics builder needs
cannot live in an exporter, or MuJoCo becomes the third copy.

**Rejected:** a validation rule alone, which cannot tell a house inside the
footprint from a second ground slab; one shared constant with a cross-builder
test, which keeps the authority outside the scene.

2026-10-31

### 04. The height map carries the frontage grade, and the house is placed on it

**Decided:** a graded scene samples one `FrontageGroundProfile` into the height
map — level apron, then the recorded climb to the house pad, then the flat pad —
and the house, the hardscape, and the garden components read that same profile.
A severe request uses a shortened structural run so the stairs and terraces, not
a driveable ramp, carry the difference and level ground remains on both sides.

**Why:** the height map is the only ground the backend collides with and the
robot supports on. Grading every scene object while leaving the samples on the
job-site datum put the house either above the ground it should rest on or below
the height map; a draw was accepted because no check compared the two.

**Rejected:** keeping the frontage grade out of the samples and translating the
scene above them, which makes the manifest and the physics disagree, and keeping
the old house-local flat rectangles, which matched one profile's shell and drive
and let relief rise through every other house wall.

2026-11-01

## Open questions

- [01](#01-the-frontage-run-snaps-to-the-terrain-grid-in-the-scene-compiler)
  rounds the run to a whole `0.25 m` step. Does that hold on the steep cases,
  where the run is short and the round is a large fraction of the grade?
