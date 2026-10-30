# Reference

The external sources this repository's architecture answers to. A reference here
is what the code has to agree with when it uses a word or reproduces a real
street.

## Background, not requirements

**The Dublin and Tralee residential typology research is background. It is a
source of terms, not a product requirements document, and not a source of
requirements.**

It describes what Irish and UK residential streets actually contain — frontage
grades, zero and shallow setbacks, canted and box bays, reveal depths, sash and
casement windows, dormers, garden walls, driveways, street trees, and the
external clutter that makes a scene legible. It exists so the generator and the
glossary use the words the construction trade uses, and so a scene can be
reviewed against a real street rather than against an opinion.

Read it for vocabulary, coverage, and review criteria. Do not read it as a
specification, and do not turn a sentence in it into an acceptance criterion:

- A **term** it uses belongs in [the glossary](../glossary.md), where it is
  defined once. If the code needs a word that is not there, the word is added to
  the glossary first.
- A **requirement** belongs in the [product requirements](../product/prd.md),
  and only there. Nothing in this tree is a requirement by virtue of appearing
  here.
- A **measurement** belongs in an experiment document owned by the area that
  asked the question, with its date, its parameters, and its reproduction.

## What lives here

The typology research currently sits at
[../research/procedural-environments/](../research/procedural-environments/) and
moves here as the tree is reorganised. It covers:

- **Dublin residential frontages** — supplied street-level reference images,
  per-image decomposition, generator primitives, and the policy challenges each
  one raises.
- **Tralee residential frontages** — detached houses, bungalows, deep gardens,
  wide drives, glazed extensions, mature vegetation, suburban context.
- **Dublin and Tralee residential streets** — local streets, closes, marked and
  bus corridors, public-green edges, utilities, parking, traffic calming, mature
  street trees, and bounded external context.
- **Window configuration** — opening shape, pane topology, operating style,
  projection and reveal, glazing treatment, obstruction, and semantic identity.
- **Backyard configuration** — rear access, topology, ground materials,
  structures and glazing, vegetation, clutter, and recovery routes.
- **Terrain and ground stability** — height fields, residential uneven-ground
  grammar, conservative soft-ground approximation, and resolution validation.
- **Realistic rendering** — simulator-neutral visual requirements,
  low-resolution render meshes, material and texture expectations, and
  performance budgets.

The internal mass study for the chassis lives with the hardware area, because
the question it answers is a hardware question.

## Evidence boundary

A typology reference is evidence that a configuration exists and is common. It
is not calibrated geometry, not a validated measurement, and not proof that the
machine can work on it. A claim that the machine works rests on the acceptance
evidence of the area that makes the claim, never on a reference image.

External media carries its own usage terms. Check the source and licence note in
each reference set before copying or publishing an image, and never publish a
catalogue mirror, a signed URL, or a credential.

## Rules

- One home per reference set. A second copy becomes a second answer.
- A reference set states where its images came from, under what licence, and at
  what revision.
- A term used by a reference set and adopted by the code is defined in
  [the glossary](../glossary.md). This tree defines nothing of its own.
- A decision that a reference set constrains belongs in the `ADR.md` of the area
  it constrains.
