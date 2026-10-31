# Residential typology research

The reference sets this repository's residential vocabulary and the range of
scene conditions answer to. They are background: a source of terms,
configurations, and review criteria, never a requirement.

## The sets

| Set | Covers |
| --- | --- |
| [Dublin residential frontages](dublin-residential-frontages/README.md) | 14 street-level images: zero and shallow setbacks, raised ground floors, bays, railings, gates, and hedge-enclosed frontages |
| [Tralee residential frontages](tralee-residential-frontages/README.md) | 12 images: detached and semi-detached lots, bungalows, deep gardens, wide drives, glazed extensions, and mature vegetation |
| [Dublin residential streets](dublin-residential-streets/README.md) | 10 images: local streets, closes, bus corridors, public greens, utilities, parking, traffic calming, and street trees |
| [Tralee residential streets](tralee-residential-streets/README.md) | 10 images: estate courts, curved and terminal streets, public greens, open-land edges, and mature avenues |
| [Backyard requirements](backyard-requirements.md) | rear access, topology, ground, structures and glazing, vegetation, clutter, utilities, recovery |
| [Window configuration](window-configuration-requirements.md) | opening shape, pane topology, operating style, projection and reveal, glazing, obstruction, semantic identity |
| [Terrain and ground stability](terrain-and-stability-requirements.md) | height fields, uneven-ground grammar, conservative soft-ground approximation, resolution |
| [Realistic rendering](realistic-rendering-pipeline-requirements.md) | low-resolution render meshes, detail levels, materials and textures, render profiles, budgets |

## How to read a set

- A term the set uses belongs in [the glossary](../../../../glossary.md), where
  it is defined once.
- A requirement drawn from a set belongs in
  [the product requirements](../../../../prd.md) or in the owning scene
  feature's `requirements.md`, never here.
- A measurement belongs in an experiment record with its date, parameters, and
  reproduction.
- An image shows that a configuration exists and is common. It is not
  calibrated geometry, and it does not show that the machine can work on it.

## Media and licence

Each set notes where its images came from and under what terms. Check that note
before copying, publishing, or reusing an image outside this repository. Never
publish a catalogue mirror, a signed URL, or a credential.

The scene content decisions that these sets inform are in
[scene ADR 01](../../ADR.md#01-scenes-are-built-from-generated-families-and-imported-assets)
and the imported-asset decision.

## Read next

- [Scene reference](../README.md): why these sets are background
- [Scene features](../../features/README.md): the features that draw
  requirements from these sets
- [Scene decisions](../../ADR.md): the choices these sets inform
