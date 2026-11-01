# Front garden decisions

Numbered decisions owned by the front-garden feature. The entry format is in
[the docs conventions](../../../../docs-conventions.md#decisions).

### 01. The pedestrian and side-passage panels are separate assemblies

**Decided:** a front pedestrian opening panel and a side-passage opening panel
are distinct assemblies with their own ids, hinges, patterns, and infill. The
pedestrian panel serves a path beside the driveway, and the side panel spans the
passage with fixed infill for the remaining width.

**Why:** reusing one panel for both left an unguarded opening beside the drive
and a freestanding panel at a narrowed passage, which review found twice.

**Rejected:** one generic job site edge opening that is placed at whichever edge
the compiler finds first.

2026-10-30

### 02. The side panel span comes from the house-to-lot-edge distance

**Decided:** the transverse span of the side-passage panel and its fixed infill
is derived from the physical distance between the house wall and the lot edge,
not from the traversable path box.

**Why:** a path box may be narrower than the passage, so a span derived from it
leaves an unmodelled strip and an open panel that looks free-standing.

**Rejected:** sizing the panel from the route width, which makes access geometry
depend on how the robot happens to drive.

2026-10-30

### 03. A driveway names exactly two independently hinged panels

**Decided:** a topology that names a driveway compiles exactly two independently
hinged vehicle panels spanning the opening, with at least `0.20 m` clearance
each side of the selected vehicle. A missing panel, a narrow opening, or a
topology and placement that disagree is refused.

**Why:** a half-open drive is a visible access failure, and a vehicle-width gate
is the first thing a reviewer checks on a wide frontage.

**Rejected:** one wide sliding panel, which cannot be represented by the bounded
hinged motion contract the scene already has.

2026-10-30

### 04. A shared west wall is the lot edge, not a west verge

**Decided:** a house that shares its west party wall owns no verge on that side.
The lot's west edge is the shared wall, the front wall starts there, and the
side masonry closes the front and rear gardens on that line, stopping at the
house faces where the party wall takes over. A driveway or a rear structure that
would cross that line is shaved and slid east rather than left on the
neighbour's frontage.

**Why:** the sampled west verge belonged to nobody. It put the front wall and
the side wall in front of the adjoining house's elevation, left the garden open
to the neighbour once those walls were removed, and produced the review finding
"no side fence". A party wall is the property line in the reference morphology,
so the enclosure belongs on it.

**Rejected:** keeping the sampled verge and drawing a second, short wall at the
sampled edge. That wall stood in the neighbour's front garden and ended in their
front window.

2026-11-01

## Open questions

- [03](#03-a-driveway-names-exactly-two-independently-hinged-panels) refuses a
  wide driveway with a sliding or one-piece gate. Is that form out of scope, or
  does the scene need a second gate contract?
