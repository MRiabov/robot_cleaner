# Agent Task: Add Professional Residential Textures To M8 Environments

Status: In progress
Owner: Maksym Riabov
Branch: `feature/m8-environment-textures`
Base: `origin/feature/m8-o8-ordinary-assets-completion` (PR #153)

## Outcome

Fixed-seed M8 residential environments render their procedural architecture and
site surfaces with hash-pinned, correctly scaled Poly Haven CC0 texture sets
instead of flat debug colours. The same neutral scene retains separate physical
material, collision, interaction-role, and cleanability truth.

The O5 front-garden portfolio resolves `SurfaceMaterial.GRASS` to the curated
Poly Haven `leafy_grass` set and dresses the front lawn with the requested
Poly Haven [`grass_medium_01`](https://polyhaven.com/a/grass_medium_01) 3D model.
The model path verifies the glTF, binary, diffuse, ARM, normal and separate
alpha-map pins, derives a deterministic dense tile from the imported tuft
variants, and retains cutout blade geometry and authored UVs. The original lawn
remains the only collidable/support surface; all grass-model instances are
collision-disabled `KINEMATIC_VISUAL` entities.

## Source Requirements

- Product requirement: PRD realistic-rendering requirement and `ENV-005`,
  `ENV-009`, and `ENV-010`.
- Implementation milestone: software implementation plan Milestone 8 realistic
  rendering pipeline.
- Owning architecture: simulation architecture section 5.1.6.
- Related decisions: Decisions 0004 and 0005.

## Dependencies

- PR #143 (O3), PR #147 (O4), PR #151 (O5/O6), PR #152 (O7), and PR #153
  (O8 catalog boundary), in that merge order.

## In Scope

- A curated 19-family Poly Haven catalog covering concrete, tarmac, paving,
  stone, compact and loose gravel, dirt, mud-risk ground, grass, soil, decking,
  brick, smooth render, roughcast, clean and weathered painted masonry, slate,
  timber, and metal.
- Exact upstream channel hashes, author/license/source metadata, and physical
  texture dimensions.
- Selective acquisition and deterministic `review`/`ci_fast` preparation of
  diffuse, roughness, OpenGL-normal, and displacement channels.
- Per-face metric tiled UVs and shared Genesis PBR surfaces applied to the existing
  O2 and O5 review scenes, without a parallel scene renderer.
- Bounded material-specific visual relief derived from Poly Haven displacement
  because Genesis 1.2.2 cannot consume a height channel directly.
- Deterministic preparation and lawn placement of the CC0 `grass_medium_01`
  imported model, including its separate alpha cutout map and a bounded visual
  triangle ceiling.
- Offline tests and an executable review artifact.

## Out Of Scope

- Publishing the derived pack to the owner-controlled Hugging Face namespace.
- Ray-traced HDRI lighting, wet-weather simulation, decals, geometry
  displacement, collidable grass blades, or calibrated sim-to-real appearance.
- Re-authoring imported O8 GLB materials; imported assets keep their authored
  material slots and texture payloads.
- M8 final acceptance or any model-backed policy qualification claim.

## Contracts And Invariants

- Poly Haven downloads are limited to the 19 manifest-named 1K texture sets and
  the diffuse, roughness, OpenGL-normal, and displacement JPG channels.
- Every upstream response and derived file is verified before it can enter a
  render profile. Missing, changed, unsupported, duplicate, or unlicensed
  entries fail with stable `M8_TEXTURE_*` reasons.
- Diffuse is sRGB; roughness, normal, and displacement are linear. Review derivatives are at
  most 1024 px and `ci_fast` derivatives are at most 512 px.
- UV scale is computed independently for every box face from the source
  texture's declared real-world dimensions. Independent face vertices carry
  those six scales through the existing review-scene geometry without baking a
  per-object texture copy.
  Seeded quarter-turn/offset variation may change appearance but never geometry,
  task truth, physical material, collision, or cleanability.
- Source capture dimensions remain immutable provenance. A bounded, explicit
  visual-scale multiplier may calibrate large wall features for their use on a
  whole facade; the prepared manifest records both values, and displacement-
  derived normal strength uses the calibrated pixel scale.
- Glass and uPVC use dedicated Genesis surface parameters because an image
  texture is not an appropriate substitute for those material responses.
  Ordinary panes remain clear and translucent. Seeded procedural generation
  assigns one plausible rear/side bathroom aperture and independently treats
  most exterior-door glazing as privacy glass. Those panes remain semantically
  `GLASS` and keep their cleaning/task truth, while a `privacy-glazing` tag
  selects a milkier, rougher, semi-transparent review surface. Bathroom
  apertures do not receive ordinary curtains.
- Downloaded and derived texture binaries remain under ignored `data/` or
  `artifacts/` paths and are not committed to Git.
- `grass_medium_01` preparation verifies every upstream MD5 before deriving a
  reusable 1.15 m tile. Each scene instance references the prepared mesh, keeps
  the authored cutout material, and must materialize as `KinematicEntity` with
  collision disabled. The static lawn remains responsible for support and
  navigation.

## Acceptance Scenarios

### Scenario: Render a professionally textured fixed scene

- Given: the checked-in 19-family catalog and fixed seed/profile.
- When: the explicit preparation and textured-environment render commands run.
- Then: Genesis renders the established O2 review geometry with Poly Haven
  diffuse, roughness, normal, and displacement-derived relief; the prepared
  manifest records hashes and metric relief scale; and
  the scene's physical/collision truth is unchanged.

### Scenario: Reject changed upstream content

- Given: a channel descriptor or downloaded file whose MD5 differs from the
  checked-in pin.
- When: preparation validates the source.
- Then: it fails before producing a prepared catalog with
  `M8_TEXTURE_SOURCE_PIN_MISMATCH` or `M8_TEXTURE_DOWNLOAD_HASH_MISMATCH`.

### Scenario: Preserve the accepted review scene

- Given: the fixed O2 review USD stage and camera/pass portfolio.
- When: professional materials are enabled.
- Then: only visual-only cube materialization changes to an equivalent UV box;
  rigid entities, scene geometry, cameras, diagnostic passes, and task truth do
  not change.

### Scenario: Show real grass blades without physical intersections

- Given: the pinned `grass_medium_01` source and fixed O5 seed/profile.
- When: model preparation and the O5 review command run.
- Then: the shaded close-up shows imported tuft/blade geometry, the manifest
  records every grass instance as `KinematicEntity`, and every corresponding
  sidecar entry has `collision_enabled=false` while the lawn collider remains.

## Model And Data Work

Not applicable. This task adds deterministic visual assets and rendering
contracts; no model is trained, prompted, evaluated, or given policy authority.

## Required Verification

```bash
just check
just file-size
just check-genesis-lifecycle
uv run --locked pytest -q tests/general/test_residential_texture_catalog.py
uv run --locked pytest -q tests/general/test_front_garden_access.py tests/general/test_front_garden_access_stage.py tests/general/test_grass_model_catalog.py
just prepare-m8-residential-textures
just prepare-m8-grass-model
just render-dispatch render-m8-textured-environment artifacts/milestone-8/residential-textures
```

The affected general and Genesis suites must also pass before the branch is
published. The inherited PR #153 qualification-result digest failure is updated
only if this branch's neutral visual contract changes that digest.

## Demonstration Or Evaluation Artifacts

`just render-dispatch render-m8-textured-environment ...` writes the fixed-seed
existing O2 actual-Genesis RGB portfolio and its digest-bound manifest under
`artifacts/milestone-8/residential-textures/`. The implementing agent inspects
the full-resolution output for texture scale, orientation, seams, stretching,
missing materials, and physically incoherent assignments. Its verdict remains
pending independent visual acceptance.

The O5 follow-up command writes
`artifacts/milestone-8/o5-front-garden-access/o5-runtime-review-manifest.json`.
At seed 0 it records the exact `grass_medium_01` source nodes, CC0 authors,
scatter seed, prepared GLB/USD hashes, tile/source triangle counts and all lawn
instance runtime types. Original-resolution inspection uses the dedicated
`grass-model-closeup` shaded, semantic-ID and collision-role passes. This is
`FAST_KINEMATIC_VISUAL` appearance evidence only; collision, contact, support,
dynamics, navigation and policy remain `NOT_EVALUATED`.

## Documentation Impact

- This task records its delivery boundary here.
- The M8 tracker gains an implementation-progress entry but no acceptance claim.
- The simulation architecture records the concrete catalog/profile revisions
  only if implementation changes the currently documented contract.

## Open Decisions And Escalation Points

- Hugging Face dataset namespace/revision remains an owner-authority blocker and
  is not guessed in this branch.
- Geometry displacement or a resolution above the Decision 0005 ceiling needs
  measured visual evidence and a separate decision. The checked-in height scale
  affects the visual normal only and never collision or support truth.

## Completion Checklist

- [x] Observable outcome is implemented.
- [x] Success and meaningful failure paths are tested.
- [x] `just check` passes.
- [x] Required demonstration or evaluation evidence is reproducible.
- [x] Structured faults and rejection reasons are used where applicable.
- [x] Canonical documentation remains accurate.
- [x] No unrelated refactoring or deferred P2 work is included.
- [ ] PR description identifies validation, artifacts, deferred work, and reviewer focus.
