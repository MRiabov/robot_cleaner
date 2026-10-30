# Imported assets data models

## Models

### `RuntimeAssetRequest`

The local source and the explicit runtime policy for one asset: `asset_id`,
`source_glb`, `source_sha256`, `license_id` (`CC0-1.0` or `PROJECT-OWNED`),
`source_uri`, `source_revision`, `target_triangles`, `texture_max_px` (at most
`1024`), `units` in metres, `up_axis` (`Y` or `Z`), and `origin_m`.

Invariants: the source hash matches the file; the licence is one of the two
allowed values; the up axis is kept in the runtime GLB rather than baked away
([02](ADR.md#02-the-runtime-glb-keeps-its-source-up-axis-the-usd-layer-is-z-up)).

### `PreparedRuntimeAsset` and its components

The prepared output records the source facts, the runtime GLB and derived
OpenUSD layer paths and hashes, the triangle and vertex counts, and one
component per source material slot. A component records its id, its prepared
base-colour texture, its source and prepared triangle counts, and its vertex
count.

Invariants: the component counts sum to the prepared total; each component keeps
its own texture and UVs; the prepared total never exceeds the target.

### Asset family contract and catalog entry

The per-family budget and one prepared entry.

| Field | Unit | Meaning |
| --- | --- | --- |
| `family` | — | one of the ordinary-object families |
| `size_m` | metres | nominal size `x`, `y`, `z` |
| `triangle_ceiling` | triangles | the family ceiling |
| `texture_max_px` | pixels | the family texture ceiling, at most `512` |
| `origin` | — | imported CC0, or a project-authored fixture |
| `prepared`, `path_base` | — | the prepared output, and whether its paths are working-directory or catalog-relative |

Invariants: an accepted consumer selects only an imported CC0 entry, and a
catalog root rebases prepared paths before the hash is verified.

### `MaterialCatalogEntry` and `RuntimeProfileManifest`

A material entry records its id, its family (front elevation, roof, glass, hard
ground, soft ground, or neutral), its base colour, and its texture ceiling. A
profile manifest records the render profile, resolution, texture ceiling,
diagnostic passes, and the materials it selects. Every profile selects the same
accepted families, and a diagnostic pass may override materials but never
geometry.

### `PolyHavenTextureSelection` and `PreparedTextureSet`

One curated texture set and its prepared derivative.

| Field | Unit | Meaning |
| --- | --- | --- |
| `surface_material` | — | the material the set dresses |
| `texture_set_id`, `polyhaven_id`, `name` | — | the reviewed identity |
| `source_page`, `authors`, `license_id` | — | where it came from |
| `physical_size_m` | metres | the real-world size the image covers |
| `visual_scale_multiplier`, `height_scale_m` | factor, metres | `0.5` to `4.0` whole-elevation calibration, and relief strength at most `0.1` |
| `channels` | — | one pin per channel: diffuse, roughness, normal, displacement |

A prepared set adds one channel record per channel, with its path, hash,
source pin, source URL, pixel size, and `srgb` or `linear` encoding.

Invariants: the source page matches the upstream id; the catalogue covers every
declared material exactly once; the prepared pixel size stays inside the profile
ceiling; the source size is never overwritten by the calibrated size.

### `AssetClosure` and `AssetClosureEntry`

The closed dependency set of one OpenUSD stage: a resolver-context digest and
one entry per reached file with its `artifact_id`, authored reference, resolved
location, and hash. A reference maps to exactly one file, and a member that no
reference reaches is not in the closure.

## Enums

`CollisionRepresentation` — `runtime_mesh`, `bounded_proxy`, `none`.

Asset origin — imported CC0, or a project-authored fixture.

Catalog profile — three development consumers (fixture, quick review,
synthetic training) and four accepted consumers (runtime, review, perception
evaluation, corpus). Only the review profile is acceptance-eligible.

Asset family — sedan, van, bicycle, wheelie-bin, shovel, tyre, bench,
patio-table, patio-chair, toy-ball, hose-reel, storage-crate, watering-can,
planter-pot, garden-gloves.

`TextureChannel` — `diffuse`, `roughness`, `normal`, `displacement`.

## Invariants

- One prepared file, one hash, one owner in the catalogue.
- A family is selected by profile, never by an ambient setting.
- A collision declaration follows the interaction role, never the family name.
- The closure is written once per OpenUSD stage and travels with it.
