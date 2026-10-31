# Street base decisions

Numbered decisions owned by the street-base feature. The entry format is in [the
docs conventions](../../../../docs-conventions.md#decisions).

### 01. A driveway substitutes a crossing and never deletes the footpath

**Decided:** every topology keeps a public footpath along the frontage to the
entrance. A driveway adds a crossing that interrupts the kerb and the footpath
for its width; the kerb is compiled as segments on either side. A topology
without a drive keeps one continuous footpath and one continuous kerb.

**Why:** the entrance has to stay reachable from the street, and a footpath that
disappears with the drive makes a generated scene report an access failure that
belongs to the generator rather than to the job site.

**Rejected:** removing the footpath where a drive exists, which leaves the
entrance path meeting the road at grade with no public ground to cross.

2026-10-30

### 02. The public road is drawn, never collidable

**Decided:** the road region is `KINEMATIC_VISUAL` and carries no collision. The
kerb, footpath, verge, drain, crossing, and entrance path are collidable, and
they are what the robot may drive on.

**Why:** leaving the property owner's lot onto the public road is refused by the
navigation contract, so a collidable road would only add solver cost for a
motion the runtime never authorises.

**Rejected:** colliding the road so the robot could recover onto it, which
contradicts the job site edge and would let a fault envelope design the road
contract.

2026-10-30

## Open questions

- [02](#02-the-public-road-is-drawn-never-collidable) leaves the road without
  collision, so a robot that ever reached it would fall through. Is that
  acceptable given the job site edge refusal, or should the road be a collidable
  recovery floor?
