# Hardware research

Design studies that inform the machine without becoming requirements. A study
keeps its revision, every assumption, the sources or arithmetic behind its
claims, and the files that reproduce them, so a later reader can see which
numbers came from measurement, which from a source, and which from a guess.

A study never changes a product requirement or a safety invariant. When its
result contradicts one, that contradiction is a finding: the requirement is
revised deliberately, or the design changes.

A study is one of two kinds. A computation study derives a number and keeps the
script that reproduces it under [`computation/`](computation/README.md). A
design study weighs published machines, papers, and measurements, and ends
with the experiments that would settle the question; it stays at this level
because its result is a finding, not a value.

## Read next

- [The adhesion cleaning head study](adhesion-cleaning-head/README.md): whether
  the head can hold itself to the pane, how many degrees of freedom the cleaning
  motion needs, and how the contact loop closes. Its frame-sensing half is
  [a policy study](../../policy/research/adhesion-head-perception/README.md).
- [Computation studies](computation/README.md): the studies whose result is a
  number, with the arithmetic that reproduces it.
  - [The base packaging and mass study](computation/base-internal-mass-layout/README.md):
    the package arrangement, battery cartridge arithmetic, centre of mass at
    each tank level, and the mass target it does not meet.
  - [The mast reach limits](computation/mast-reach-limits/README.md): the
    working elevation band, the stroke allowed at each angle, and the glass
    height at each stand-off.
