# Scene reference decisions

Numbered decisions owned by the scene's reference area. The entry format is in
[the docs conventions](../../../docs-conventions.md#decisions).

### 01. A reference set never becomes an acceptance criterion

**Decided:** a typology reference set is background. A term it uses is defined
in [the glossary](../../../glossary.md); a requirement it suggests is written in
[the product requirements](../../../prd.md) or in the owning scene feature's
`requirements.md`; a measurement it supports is recorded in an experiment. The
set itself is never cited as what acceptance means.

**Why:** a photograph shows that a configuration exists and is common. It says
nothing about dimensions, tolerance, or whether this machine can work on it, and
an acceptance check that points at one is unfalsifiable.

**Rejected:** treating the typology checklists as requirements in place, which
would have made a review of a scene depend on a picture rather than on the
compiled geometry and the job specification.

2026-10-30

## Open questions

- The four requirement checklists under `procedural-environments/` now restate
  conditions that the scene features also require. Do they stay as background,
  or are they deleted once the scene requirements are reviewed, leaving only the
  image sets?
