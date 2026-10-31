# House structure decisions

Numbered decisions owned by the house-structure feature. The entry format is in
[the docs conventions](../../../../docs-conventions.md#decisions).

### 01. The property owner's house uses a 300 mm exterior wall assembly

**Decided:** exterior walls of the property owner's house are `300 mm` deep.
Sills, reveals, and recessed frames are sized against that depth rather than
against a nominal thin wall.

**Why:** a shallow wall left a strip of wall visible below a recessed frame in
oblique views, and a sill could not both bear on the wall and project past it.

**Rejected:** keeping a thinner wall and stretching the sill outward, which
moves the obstacle the brush has to clear without changing the frame it belongs
to.

2026-10-30

### 02. Extensions and adjoining houses own their own apertures

**Decided:** a rear or side extension compiles its windows and glazed door as
part of the extension, validated together for containment and overlap. An
adjoining house compiles its own front and rear apertures and entrance under its
own ownership.

**Why:** an extension with one hard-coded window and a blank adjoining house are
the two defects review found first, and both were caused by treating the added
volume as decoration on the main shell.

**Rejected:** reusing the main house aperture list for extensions, which cannot
express a different wall run or a different storey count.

2026-10-30

## Open questions

- [01](#01-the-property-owners-house-uses-a-300-mm-exterior-wall-assembly) uses
  one wall depth. Do older Irish terraces need a second, shallower assembly for
  the reveal and sill geometry to stay honest?
