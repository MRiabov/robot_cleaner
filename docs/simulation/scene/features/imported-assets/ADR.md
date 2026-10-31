# Imported assets decisions

Numbered decisions owned by the imported-assets feature. The entry format is in
[the docs conventions](../../../../docs-conventions.md#decisions).

### 01. Imported assets are curated CC0, prepared once, stored in R2

**Decided:** imported assets come from a small curated set of individually
reviewed CC0 sources. Poly Haven is the primary source and ambientCG the
supplement for material textures. A BlendKit or Sketchfab asset is validated
only when that asset is itself CC0, with its author, page, and source hash
recorded.
Stylized low-poly packs such as Kenney and Quaternius are excluded from every
accepted scene. Preparation runs offline and produces a decimated GLB, a derived
USD layer, and an optional collision proxy, within [the
budgets](requirements.md#requirements); the simulator never loads a source mesh.
Prepared files live in the project R2 store under content-addressed keys and are
fetched by a Git-tracked lock manifest, and nothing fetches them implicitly.

**Why:** a small coherent set keeps review renders credible and cheap, and
pinned hashes stop an upstream change from altering a fixed result.

**Rejected:** fetching from upstream on every build; an unofficial mirror;
committing the full set to Git.

2026-07-12, R2 selected 2026-07-18

### 02. The runtime GLB keeps its source up axis; the USD layer is Z-up

**Decided:** the prepared runtime GLB keeps whichever up axis its source uses,
`Y` or `Z`, and is the only mesh the simulator loads; the derived USD layer is a
separate Z-up copy in the job site frame. No code works out runtime GLB
coordinates from job site bounds. Each mesh and material component of a source
is decimated on its own and keeps its own texture and UVs.

**Why:** rotating the GLB before load made the backend apply the glTF convention
a second time, and the review renders came out wrongly oriented.

**Rejected:** baking a Y-to-Z rotation into the runtime GLB; merging a
multi-material source into one component.

2026-07-14

## Open questions

- [02](#02-the-runtime-glb-keeps-its-source-up-axis-the-usd-layer-is-z-up) makes
  every consumer read the up axis from the file. Now that the OpenUSD copy is
  separate, is one prepared orientation cheaper than a convention every reader
  has to honour?
